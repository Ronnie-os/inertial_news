"""命令行入口：check-sources / fetch / import / daily / weekly / status。"""
from __future__ import annotations

import argparse
from datetime import datetime

from . import ai as ai_enrich
from . import company as company_pages
from . import config
from . import site as site_pages
from .ingest.manual import import_manual_items
from .ingest.rss import CST, fetch_feed, to_cst
from .pipeline import build_report
from .pipeline import render
from .store import Store, item_id


def _as_of(value: str | None) -> datetime:
    if not value:
        return datetime.now(CST)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CST)
    return dt.astimezone(CST)


def _new_item(raw: dict) -> dict:
    return {
        "id": item_id(raw["source_id"], raw["url"]),
        "source_id": raw["source_id"],
        "title": raw["title"],
        "summary": raw["summary"],
        "url": raw["url"],
        "published_at": raw["published_at"],
        "fetched_at": to_cst(datetime.now(tz=CST)),
        "published_in": [],
    }


def cmd_check_sources(_args) -> int:
    sources = config.load_sources()
    bad = 0
    for s in sources:
        probs = config.source_problems(s)
        fetch_state = config.fetch_block_reason(s) or "可拉取"
        status = "通过" if not probs else "不通过"
        print(f"[{status}] {s['id']} | {s['name']} | 权威 {s.get('authority')} | {fetch_state}")
        if probs:
            bad += 1
            print(f"        问题：{'；'.join(probs)}")
    print(f"共 {len(sources)} 个来源，{bad} 个未通过合规校验。")
    return 1 if bad else 0


def cmd_fetch(_args) -> int:
    sources = config.load_sources()
    store = Store()
    attempted = 0
    for s in sources:
        reason = config.fetch_block_reason(s)
        if reason:
            print(f"跳过 {s['id']}：{reason}")
            continue
        attempted += 1
        try:
            raw_items = fetch_feed(s)
        except Exception as exc:  # 网络/解析失败不重试，不绕过
            print(f"失败 {s['id']}：{exc}")
            continue
        added, skipped = store.add_items([_new_item(r) for r in raw_items])
        print(f"拉取 {s['id']}：{len(raw_items)} 条，新增 {added}，已存在 {skipped}")
    if attempted == 0:
        print("没有已启用且通过合规校验的订阅源（示例白名单均为 enabled=false）。")
    store.save()
    return 0


def cmd_import(args) -> int:
    sources = config.load_sources()
    source_ids = {s["id"] for s in sources}
    accepted, rejected = import_manual_items(args.path, source_ids)
    store = Store()
    added, skipped = store.add_items(accepted)
    store.save()
    print(f"导入 {args.path}：接受 {len(accepted)} 条，新增 {added}，已存在 {skipped}，拒绝 {len(rejected)}")
    for line in rejected:
        print(f"  拒绝：{line}")
    return 0


def _generate(args) -> int:
    kind = args.kind
    sources = config.load_sources()
    store = Store()
    rep = build_report(kind, _as_of(args.as_of), store.all_items(), sources,
                       config.load_keywords(), config.load_entities())
    subdir = config.REPORTS_DIR / ("daily" if kind == "daily" else "weekly")
    subdir.mkdir(parents=True, exist_ok=True)
    md_path = subdir / f"{rep['issue_id']}.md"
    html_path = subdir / f"{rep['issue_id']}.html"

    if kind == "daily":
        store.mark_published([it["id"] for c in rep["selected"] for it in c["items"]], rep["issue_id"])

    st = rep["stats"]
    t = st["tiers"]
    slugs = company_pages.slug_map()
    company_data = company_pages.build_company_data(store)
    fragment = render.render_report_fragment(rep, slugs, company_data)
    store.record_issue({
        "issue_id": rep["issue_id"], "kind": kind, "as_of": rep["as_of"],
        "title": rep["title"], "period_label": rep["period_label"],
        "generated_at": rep["generated_at"], "selected": st["selected"],
        "md": str(md_path), "html": str(html_path), "fragment": fragment,
    })
    md_path.write_text(render.render_markdown(rep, slugs), encoding="utf-8")
    html_path.write_text(render.render_html(rep, slugs, company_data), encoding="utf-8")
    store.save()
    pages = company_pages.write_company_pages(store)
    site_pages.write_site_index(store)
    print(f"期号：{rep['issue_id']} | 覆盖：{rep['period_label']}")
    print(f"窗口内 {st['scanned']} 条 → 领域相关 {st['relevant']} 条 → 去重 {st['clusters']} 起 → "
          f"入选 {st['selected']} 条（S {t['S']} / A {t['A']} / B {t['B']}）")
    if st["already_covered"]:
        print(f"已由日报覆盖、不重复计入：{st['already_covered']} 起")
    print(f"已生成：{md_path}")
    print(f"已生成：{html_path}")
    print(f"已更新企业详情页 {len(pages) - 1} 个 + 名录索引：{pages[-1].parent}")
    return 0


def cmd_enrich(args) -> int:
    if not ai_enrich.available():
        print("未配置 DEEPSEEK_API_KEY，跳过 AI 摘要增强。")
        return 0
    store = Store()
    stats = ai_enrich.enrich_items(store.all_items(), limit=args.limit)
    store.save()
    print(f"DeepSeek 摘要增强：候选 {stats['candidates']} 条，成功 {stats['done']} 条，"
          f"失败 {stats['failed']} 条，tokens {stats['tokens']}")
    return 0


def cmd_companies(_args) -> int:
    store = Store()
    paths = company_pages.write_company_pages(store)
    site_path = site_pages.write_site_index(store)
    print(f"已生成企业详情页 {len(paths) - 1} 个 + 名录索引 1 个：{paths[-1].parent}")
    print(f"已更新站点首页：{site_path}")
    for p in paths:
        print(f"  {p.name}")
    return 0


def cmd_status(_args) -> int:
    store = Store()
    print(f"条目总数：{len(store.items)}；期次总数：{len(store.issues)}")
    for issue in store.issues:
        print(f"  {issue['issue_id']} | {issue['kind']} | 入选 {issue['selected']} 条")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="inertial_news", description="惯性导航产业情报监测（合法公开来源版）")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("check-sources", help="校验数据源白名单合规状态").set_defaults(func=cmd_check_sources)
    sub.add_parser("fetch", help="仅拉取已启用且通过合规校验的公开订阅源").set_defaults(func=cmd_fetch)

    p_import = sub.add_parser("import", help="导入人工整理/演示条目 JSON")
    p_import.add_argument("path", help="条目 JSON 路径")
    p_import.set_defaults(func=cmd_import)

    for kind in ("daily", "weekly"):
        sp = sub.add_parser(kind, help=f"生成{'日报' if kind == 'daily' else '周报'}")
        sp.add_argument("--as-of", dest="as_of", default=None, help="截止时间 ISO8601，如 2026-12-26T12:00:00+08:00")
        sp.set_defaults(func=_generate, kind=kind)

    p_enrich = sub.add_parser("enrich", help="用 DeepSeek 为已入库条目生成事实型摘要（需 DEEPSEEK_API_KEY）")
    p_enrich.add_argument("--limit", type=int, default=20, help="本次最多处理条数")
    p_enrich.set_defaults(func=cmd_enrich)

    sub.add_parser("companies", help="生成企业详情页与企业名录").set_defaults(func=cmd_companies)
    sub.add_parser("status", help="查看本地条目与期次").set_defaults(func=cmd_status)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
