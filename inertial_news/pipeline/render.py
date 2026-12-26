"""日报/周报渲染：Markdown 与自包含 HTML。"""
from __future__ import annotations

from html import escape

from .. import config
from ..assets import COMPANY_MODAL_JS
from .report import GROUP_ORDER

KICKER = {
    "daily": "INERTIAL NAVIGATION INTELLIGENCE · DAILY",
    "weekly": "INERTIAL NAVIGATION INTELLIGENCE · WEEKLY",
}
COMPANY_BASE = "../companies"


def _is_demo_url(url: str | None) -> bool:
    return "example.com" in (url or "")


def _entity_link(cluster: dict, company_slugs: dict[str, str] | None) -> tuple[str | None, str | None]:
    entity = cluster.get("entity")
    if not entity or not company_slugs:
        return None, None
    slug = company_slugs.get(entity)
    return (entity, slug) if slug else (None, None)


def fmt_time(iso: str) -> str:
    return iso[:16].replace("T", " ")


def esc(s) -> str:
    return escape(str(s), quote=True)


# ---------------------------------------------------------------- markdown

def md_entry(c: dict, n: int, company_slugs: dict[str, str] | None = None) -> str:
    p, m = c["primary"], c["primary"]["_meta"]
    lines = [
        f"### {n}. 〔{m['tier']}〕{p['title']}",
        "",
        f"- **事件摘要**：{p.get('summary') or '（来源未提供摘要）'}",
        f"- **分类**：{m['event_type']}　·　**公开时间**：{fmt_time(p['published_at'])}　·　**级别**：{m['tier']}（优先级 {m['score']} 分）",
    ]
    entity, slug = _entity_link(c, company_slugs)
    if slug:
        lines.append(f"- **相关企业**：{entity}（[企业详情]({COMPANY_BASE}/{slug}.html)）")
    src_tail = "示例占位链接（演示数据）" if _is_demo_url(p["url"]) else f"<{p['url']}>"
    lines.append(f"- **主来源**：{m['source_name']}（{m['source_category']}）— {src_tail}")
    for s in c["supporters"]:
        sm = s["_meta"]
        tail = "示例占位链接（演示数据）" if _is_demo_url(s["url"]) else f"<{s['url']}>"
        lines.append(f"- **佐证来源**：{sm['source_name']}（{sm['source_category']}）— {tail}")
    lines.append("")
    return "\n".join(lines)


def md_footer(rep: dict, heading: str) -> str:
    st = rep["stats"]
    lines = [f"## {heading}", ""]
    if rep["sources_used"]:
        lines.append(f"- **本期引用来源**：{'、'.join(rep['sources_used'])}")
    lines.append("- **内容原则**：仅呈现事实摘要并附原文链接，不全文转载、不摘编受版权保护内容；全部来源均来自白名单内合法公开渠道。")
    if st["skipped_c"]:
        lines.append(f"- **未入选说明**：C 级条目 {st['skipped_c']} 条（来源级别或影响不足，含自媒体线索，仅作备查，不进入聚类与佐证）。")
    lines.append(f"- **免责声明**：{config.DISCLAIMER}")
    lines.append("")
    return "\n".join(lines)


def overview_text(rep: dict) -> str:
    st = rep["stats"]
    t = st["tiers"]
    text = (
        f"本期（{rep['period_label']}）共扫描窗口内条目 {st['scanned']} 条，"
        f"领域相关 {st['relevant']} 条，去重后 {st['clusters']} 起事件；"
        f"入选 {st['selected']} 条（S 级 {t['S']} / A 级 {t['A']} / B 级 {t['B']}）。"
    )
    if rep["kind"] == "weekly" and st["already_covered"]:
        text += f"另有 {st['already_covered']} 起事件已由日报覆盖，未重复计入。"
    if st["selected"] == 0:
        text += "本期无达到发布门槛的重大更新。"
    return text


def trend_bullets(rep: dict) -> list[str]:
    st = rep["stats"]
    bullets: list[str] = []
    ev = st["event_counts"]
    if ev:
        parts = "、".join(f"{k} {v} 起" for k, v in sorted(ev.items(), key=lambda kv: (-kv[1], kv[0])))
        bullets.append(f"事件类型分布（共 {sum(ev.values())} 起）：{parts}。")
    entities = [(k, v) for k, v in sorted(st["entity_counts"].items(), key=lambda kv: -kv[1]) if k != "未识别主体"]
    if entities:
        bullets.append("活跃主体：" + "、".join(f"{k}（{v} 起）" for k, v in entities[:3]) + "。")
    bullets.append(
        f"去重与覆盖：窗口内去重后共 {st['clusters']} 起事件；"
        f"{st['already_covered']} 起已由日报发布未重复计入；{st['skipped_c']} 条 C 级条目（含自媒体线索）未入选。"
    )
    if st["truncated"]:
        bullets.append(f"超出周报条目上限未展示：{st['truncated']} 起。")
    return bullets


def render_markdown(rep: dict, company_slugs: dict[str, str] | None = None) -> str:
    st = rep["stats"]
    t = st["tiers"]
    out: list[str] = [f"# {rep['title']}", ""]
    out.append(
        f"**期号**：{rep['issue_id']}　|　**覆盖时段**：{rep['period_label']}"
        f"　|　**生成时间**：{fmt_time(rep['generated_at'])}"
    )
    out.append("")
    n = 1

    if rep["kind"] == "daily":
        out.append(f"> {overview_text(rep)}")
        out.append("")
        out += ["## 一、今日要闻（S / A 级）", ""]
        if rep["headline"]:
            for c in rep["headline"]:
                out.append(md_entry(c, n, company_slugs)); n += 1
        else:
            out += ["本期无达到 S / A 级的要闻。", ""]
        out += ["## 二、其他重要动态（B 级）", ""]
        any_other = False
        for g in GROUP_ORDER:
            entries = rep["groups"].get(g) or []
            if not entries:
                continue
            any_other = True
            out += [f"**{g}**", ""]
            for c in entries:
                out.append(md_entry(c, n, company_slugs)); n += 1
        if not any_other:
            out += ["本期无其他重要动态。", ""]
        out += ["## 三、本期统计", ""]
        out.append(f"- 窗口内候选条目：{st['scanned']} 条")
        out.append(f"- 领域相关条目：{st['relevant']} 条")
        out.append(f"- 去重后事件：{st['clusters']} 起")
        out.append(f"- 入选条目：{st['selected']} 条（S 级 {t['S']} / A 级 {t['A']} / B 级 {t['B']}）")
        for reason, cnt in st["excluded"].items():
            out.append(f"- {reason}：{cnt} 条")
        if st["truncated"]:
            out.append(f"- 超出条目上限未展示：{st['truncated']} 起")
        out.append("")
        out.append(md_footer(rep, "四、来源与免责声明"))
        return "\n".join(out).rstrip() + "\n"

    # weekly
    out += ["## 一、本周概览", "", overview_text(rep), ""]
    out += ["## 二、重点事件回顾（S / A 级）", ""]
    if rep["headline"]:
        for c in rep["headline"]:
            out.append(md_entry(c, n, company_slugs)); n += 1
    else:
        out += ["本期无 S / A 级重点事件。", ""]
    out += ["## 三、分类板块（B 级动态）", ""]
    any_other = False
    for g in GROUP_ORDER:
        entries = rep["groups"].get(g) or []
        if not entries:
            continue
        any_other = True
        out += [f"**{g}**", ""]
        for c in entries:
            out.append(md_entry(c, n, company_slugs)); n += 1
    if not any_other:
        out += ["本期无 B 级动态。", ""]
    out += ["## 四、趋势观察", ""]
    for b in trend_bullets(rep):
        out.append(f"- {b}")
    out.append("")
    out += ["## 五、下周关注提示", "", "暂无公开确定事项（可由编辑人工补充）。", ""]
    out.append(md_footer(rep, "六、来源与免责声明"))
    return "\n".join(out).rstrip() + "\n"


# ---------------------------------------------------------------- html

CSS = """
:root{--bg:#f3f5f8;--card:#fff;--ink:#1b2430;--muted:#5d6b7a;--line:#e2e8ef;--accent:#0f5c8c;--s:#c0392b;--a:#c2760e;--b:#2563eb;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"PingFang SC","Microsoft YaHei","Noto Sans SC",system-ui,-apple-system,"Segoe UI",sans-serif;line-height:1.7;-webkit-font-smoothing:antialiased}
.page{max-width:920px;margin:0 auto;padding:34px 18px 56px}
.hero{background:linear-gradient(135deg,#0f2237 0%,#1a4a72 100%);color:#fff;border-radius:16px;padding:28px 30px;margin-bottom:16px}
.kicker{margin:0 0 8px;font-size:11px;letter-spacing:.2em;color:#9cc4e4;text-transform:uppercase}
.hero h1{margin:0 0 12px;font-size:25px;line-height:1.35;font-weight:700}
.meta-line{display:flex;flex-wrap:wrap;gap:6px 20px;font-size:13px;color:#d6e5f1}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:16px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.stat b{display:block;font-size:22px;line-height:1.25;color:#10243a}
.stat span{font-size:12px;color:var(--muted)}
.block{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px 22px;margin-bottom:16px}
.block h2{font-size:17px;margin:0 0 14px;display:flex;align-items:center;gap:9px;line-height:1.4}
.block h2::before{content:"";flex:none;width:4px;height:17px;border-radius:2px;background:var(--accent)}
.hint{font-size:12px;color:var(--muted);font-weight:400;margin-left:2px}
.entry{border:1px solid var(--line);border-left:4px solid #b8c4d0;border-radius:10px;padding:13px 16px;margin-bottom:11px;background:#fcfdfe}
.entry:last-child{margin-bottom:0}
.entry.t-S{border-left-color:var(--s);background:#fffbfa}
.entry.t-A{border-left-color:var(--a);background:#fffdf8}
.entry.t-B{border-left-color:var(--b)}
.entry-top{display:flex;gap:9px;align-items:flex-start;margin-bottom:5px}
.entry h3{font-size:15.5px;margin:0;line-height:1.55;font-weight:650}
.tier{flex:none;font-size:12px;font-weight:700;padding:2px 8px;border-radius:6px;color:#fff;background:#64748b;margin-top:3px;line-height:1.5}
.t-S .tier{background:var(--s)}.t-A .tier{background:var(--a)}.t-B .tier{background:var(--b)}
.summary{margin:0 0 8px;color:#2b3a4a;font-size:14px}
.meta{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:12.5px;color:var(--muted);margin-bottom:7px;align-items:center}
.chip{background:#eef3f8;color:#2c587a;border-radius:999px;padding:1px 10px;font-size:12px}
.chip.entity{background:#e6f0fa;color:#0f5c8c;font-weight:600;border:none;cursor:pointer;font-family:inherit;line-height:1.6}
.chip.entity:hover{background:#d6e7f6;text-decoration:none}
.src{font-size:13px;margin-top:3px}
.src-label{display:inline-block;min-width:62px;color:var(--muted);font-size:12.5px}
a{color:var(--accent);text-decoration:none;word-break:break-all}
a:hover{text-decoration:underline}
.group-title{font-size:13px;color:var(--muted);margin:15px 0 8px;font-weight:600;letter-spacing:.02em}
.group-title:first-of-type{margin-top:4px}
.note{font-size:14px;color:#33475b;margin:0 0 10px}
ul.plain{margin:0;padding-left:20px;font-size:14px}
ul.plain li{margin-bottom:5px}
.empty{font-size:14px;color:var(--muted);margin:2px 0}
.footer{font-size:12.5px;color:var(--muted);background:#eaeef3}
.footer h2{font-size:14px;color:#3d4d5e}
.footer h2::before{background:#8a97a6}
.footer p{margin:0 0 6px}
@media (max-width:640px){.stats{grid-template-columns:repeat(2,1fr)}.hero{padding:22px 20px}.hero h1{font-size:21px}.block{padding:17px 15px}}
@media print{body{background:#fff}.block,.entry{break-inside:avoid}}
.products{display:grid;gap:10px}
.product{border:1px solid var(--line);border-radius:10px;padding:12px 14px;background:#fcfdfe}
.product-head{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:4px}
.product h3{margin:0;font-size:15px;padding-left:0;border-left:none}
.product p{margin:0 0 4px;font-size:14px;color:#2b3a4a}
.product .status{font-size:12.5px;color:var(--muted);margin:0}
.tags{display:flex;flex-wrap:wrap;gap:8px}
.tag{background:#eef3f8;color:#2c587a;border-radius:999px;padding:3px 12px;font-size:13px}
.feed-list{list-style:none;margin:0;padding:0}
.feed{display:flex;gap:14px;padding:10px 0;border-bottom:1px dashed var(--line)}
.feed:first-child{padding-top:0}
.feed:last-child{border-bottom:none;padding-bottom:0}
.feed-date{flex:none;width:92px;font-size:12.5px;color:var(--muted);padding-top:2px;font-variant-numeric:tabular-nums}
.feed-body{min-width:0}
.feed a.title{font-size:14.5px;font-weight:600}
.feed .title-text{font-size:14.5px;font-weight:600;color:var(--ink)}
.feed-summary{margin:3px 0 0;font-size:13px;color:#3a4b5d}
.demo-badge{display:inline-block;font-size:11px;color:#8a5a12;background:#fdf1dc;border-radius:999px;padding:0 8px;line-height:1.7;margin-left:4px;vertical-align:1px}
.feed-meta{font-size:12.5px;color:var(--muted);margin-top:3px}
body.modal-open{overflow:hidden}
.modal{position:fixed;inset:0;z-index:1000;display:flex;align-items:flex-start;justify-content:center;padding:44px 16px}
.modal[hidden]{display:none}
.modal-backdrop{position:absolute;inset:0;background:rgba(10,22,36,.55)}
.modal-panel{position:relative;background:var(--card);border-radius:16px;max-width:760px;width:100%;max-height:calc(100vh - 88px);overflow:auto;padding:26px 28px 24px;box-shadow:0 24px 60px rgba(8,24,42,.28)}
.modal-close{position:sticky;top:0;float:right;border:none;background:#eef2f6;color:#36485b;width:32px;height:32px;border-radius:50%;font-size:20px;line-height:1;cursor:pointer;margin:-6px -8px 0 12px;z-index:1}
.modal-close:hover{background:#e1e8f0}
.modal-head{padding-right:30px}
.modal .kicker{margin:0 0 4px;font-size:11px;letter-spacing:.18em;color:#5c7c9b}
.modal h2{font-size:23px;margin:0 0 6px;color:#10243a}
.modal .tagline{margin:0 0 10px;font-size:14px;color:#41576d}
.modal .meta-line{color:var(--muted);font-size:13px;margin-bottom:14px}
.modal .section-title{font-size:14.5px;margin:18px 0 8px;padding-left:9px;border-left:3px solid var(--accent);line-height:1.3}
.modal .note{margin:0 0 6px;font-size:14px;color:#2b3a4a}
.modal .product h3{font-size:15px;margin:0;padding-left:0;border-left:none}
.modal .demo-tip{margin:16px 0 0;font-size:12px;color:var(--muted);border-top:1px dashed var(--line);padding-top:10px}
@media (max-width:640px){.modal{padding:18px 10px}.modal-panel{padding:20px 16px;max-height:calc(100vh - 36px)}}
.hero-actions{margin-top:14px}
.dir-btn{border:1px solid rgba(255,255,255,.34);background:rgba(255,255,255,.12);color:#fff;border-radius:999px;padding:6px 16px;font-size:13px;font-family:inherit;cursor:pointer;line-height:1.6}
.dir-btn:hover{background:rgba(255,255,255,.22)}
.dir-head{margin-bottom:10px}
.dir-sub{font-size:13px;color:var(--muted);margin:4px 0 10px}
.dir-search{width:100%;padding:9px 12px;border:1px solid #cfd9e4;border-radius:10px;font-size:14px;font-family:inherit;background:#fff;color:var(--ink);outline:none}
.dir-search:focus{border-color:#7fa8ca;box-shadow:0 0 0 3px rgba(15,92,140,.12)}
.letter-nav{display:flex;flex-wrap:wrap;gap:5px;margin-top:10px}
.letter-chip{border:1px solid var(--line);background:#f4f7fa;color:#36536d;border-radius:6px;min-width:26px;padding:2px 6px;font-size:12px;cursor:pointer;font-family:inherit;font-weight:600}
.letter-chip:hover{background:#e3eef8;border-color:#a9c4d9}
.dir-group{padding-top:2px}
.dir-letter{font-size:15px;font-weight:800;color:#0f5c8c;margin:14px 0 8px;padding-bottom:4px;border-bottom:2px solid #e3ecf4;letter-spacing:.04em}
.dir-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
.dir-card{display:flex;flex-wrap:wrap;align-items:center;gap:5px 8px;text-align:left;width:100%;background:#fcfdfe;border:1px solid var(--line);border-radius:10px;padding:9px 12px;cursor:pointer;font-family:inherit;color:var(--ink)}
.dir-card:hover{border-color:#9fbcd4;background:#f6fafd}
.dir-card-name{font-size:14px;font-weight:650;line-height:1.45}
.dir-card-country{font-size:12px;color:var(--muted);margin-left:auto;flex:none}
.dir-card-foot{flex-basis:100%;display:flex;align-items:center;gap:8px;margin-top:1px}
.dir-card-tags{display:flex;gap:6px;flex-wrap:wrap;flex:1;min-width:0}
.dir-card-more{flex:none;font-size:11.5px;color:#0f5c8c;font-weight:600;opacity:.85}
.mini-tag{font-size:11px;color:#2c587a;background:#eef3f8;border-radius:999px;padding:0 8px;line-height:1.8}
.dir-count{font-size:12.5px;color:var(--muted);margin:10px 0 0}
.dir-demo-note{font-size:12px;color:var(--muted);margin:6px 0 0}
.back-btn{border:none;background:#eef3f8;color:#1d4e75;border-radius:999px;padding:4px 12px;font-size:12.5px;cursor:pointer;font-family:inherit;margin-bottom:12px}
.crumb{margin:0 0 12px;font-size:13px}
.crumb a{color:var(--accent);text-decoration:none}
.crumb a:hover{text-decoration:underline}
.back-btn:hover{background:#e0ebf5}
.en-name{margin:-2px 0 8px;font-size:12.5px;color:var(--muted);letter-spacing:.01em}
@media (max-width:640px){.dir-grid{grid-template-columns:1fr}}
"""


def html_entry(c: dict, n: int, company_slugs: dict[str, str] | None = None) -> str:
    p, m = c["primary"], c["primary"]["_meta"]
    tier = m["tier"]
    entity, slug = _entity_link(c, company_slugs)
    parts = [
        f'<article class="entry t-{tier}">',
        '<div class="entry-top">',
        f'<span class="tier">{tier} 级</span>',
        f'<h3>{n}. {esc(p["title"])}</h3>',
        "</div>",
        f'<p class="summary">{esc(p.get("summary") or "（来源未提供摘要）")}</p>',
        '<div class="meta">',
        f'<span class="chip">{esc(m["event_type"])}</span>',
    ]
    if slug:
        parts.append(
            f'<button type="button" class="chip entity" data-company="{esc(slug)}">{esc(entity)} · 企业详情 →</button>'
        )
    parts += [
        f'<span>公开时间 {esc(fmt_time(p["published_at"]))}</span>',
        f'<span>优先级 {m["score"]} 分</span>',
        "</div>",
    ]
    if _is_demo_url(p["url"]):
        parts.append(
            f'<div class="src"><span class="src-label">主来源</span>{esc(m["source_name"])}（{esc(m["source_category"])}）'
            '<span class="demo-badge">示例占位</span></div>'
        )
    else:
        parts.append(
            f'<div class="src"><span class="src-label">主来源</span><a href="{esc(p["url"])}" target="_blank" rel="noopener noreferrer">{esc(m["source_name"])}（{esc(m["source_category"])}）</a></div>'
        )
    for s in c["supporters"]:
        sm = s["_meta"]
        if _is_demo_url(s["url"]):
            parts.append(
                f'<div class="src"><span class="src-label">佐证来源</span>{esc(sm["source_name"])}（{esc(sm["source_category"])}）'
                '<span class="demo-badge">示例占位</span></div>'
            )
        else:
            parts.append(
                f'<div class="src"><span class="src-label">佐证来源</span>'
                f'<a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">{esc(sm["source_name"])}（{esc(sm["source_category"])}）</a></div>'
            )
    parts.append("</article>")
    return "\n".join(parts)


def stats_tiles(rep: dict) -> str:
    st = rep["stats"]
    if rep["kind"] == "daily":
        tiles = [(st["scanned"], "窗口内条目"), (st["clusters"], "去重后事件"), (st["selected"], "入选条目"), (st["skipped_c"], "C 级剔除")]
    else:
        tiles = [(st["scanned"], "窗口内条目"), (st["clusters"], "去重后事件"), (st["selected"], "入选条目"), (st["already_covered"], "日报已覆盖")]
    return '<section class="stats">' + "".join(f'<div class="stat"><b>{v}</b><span>{esc(label)}</span></div>' for v, label in tiles) + "</section>"


def render_company_modal(company_data: dict | None) -> str:
    """内嵌企业详情弹层：报告/名录为单文件，不依赖跨文件相对路径即可打开。"""
    if not company_data:
        return ""
    import json

    payload = json.dumps(company_data, ensure_ascii=False).replace("</", "<\\/")
    return (
        '<div class="modal" id="companyModal" hidden>\n'
        '<div class="modal-backdrop" data-company-close></div>\n'
        '<div class="modal-panel" role="dialog" aria-modal="true" aria-labelledby="cmTitle">\n'
        '<button type="button" class="modal-close" data-company-close aria-label="关闭">×</button>\n'
        '<div id="cmBody"></div>\n'
        "</div>\n</div>\n"
        f'<script id="companyData" type="application/json">{payload}</script>\n'
        f"<script>{COMPANY_MODAL_JS}</script>\n"
    )


def _build_report_body(rep: dict, company_slugs: dict[str, str] | None = None,
                       company_data: dict | None = None) -> list[str]:
    st = rep["stats"]
    t = st["tiers"]
    body: list[str] = [
        '<header class="hero">',
        f'<p class="kicker">{KICKER[rep["kind"]]}</p>',
        f"<h1>{esc(rep['title'])}</h1>",
        '<div class="meta-line">',
        f"<span>期号 {esc(rep['issue_id'])}</span>",
        f"<span>覆盖 {esc(rep['period_label'])}</span>",
        f"<span>生成 {esc(fmt_time(rep['generated_at']))}</span>",
        "</div>",
        "</header>",
        stats_tiles(rep),
    ]
    if company_data:
        real_count = sum(1 for c in company_data.values() if not c.get("demo"))
        action = (
            '<div class="hero-actions">'
            f'<button type="button" class="dir-btn" data-directory>企业名录 · {real_count} 家 →</button>'
            "</div>"
        )
        body.insert(body.index("</header>"), action)
    n = 1

    if rep["kind"] == "daily":
        body.append(f'<section class="block"><h2>今日要闻<span class="hint">S / A 级</span></h2>')
        if rep["headline"]:
            for c in rep["headline"]:
                body.append(html_entry(c, n, company_slugs)); n += 1
        else:
            body.append('<p class="empty">本期无达到 S / A 级的要闻。</p>')
        body.append("</section>")

        body.append('<section class="block"><h2>其他重要动态<span class="hint">B 级</span></h2>')
        any_other = False
        for g in GROUP_ORDER:
            entries = rep["groups"].get(g) or []
            if not entries:
                continue
            any_other = True
            body.append(f'<p class="group-title">{esc(g)}</p>')
            for c in entries:
                body.append(html_entry(c, n, company_slugs)); n += 1
        if not any_other:
            body.append('<p class="empty">本期无其他重要动态。</p>')
        body.append("</section>")

        rows = [
            ("窗口内候选条目", f"{st['scanned']} 条"),
            ("领域相关条目", f"{st['relevant']} 条"),
            ("去重后事件", f"{st['clusters']} 起"),
            ("入选条目", f"{st['selected']} 条（S 级 {t['S']} / A 级 {t['A']} / B 级 {t['B']}）"),
        ]
        for reason, cnt in st["excluded"].items():
            rows.append((reason, f"{cnt} 条"))
        if st["truncated"]:
            rows.append(("超出条目上限未展示", f"{st['truncated']} 起"))
        body.append('<section class="block"><h2>本期统计</h2><ul class="plain">')
        for k, v in rows:
            body.append(f"<li>{esc(k)}：{esc(v)}</li>")
        body.append("</ul></section>")
        footer_heading = "来源与免责声明"
    else:
        body.append('<section class="block"><h2>本周概览</h2>')
        body.append(f'<p class="note">{esc(overview_text(rep))}</p></section>')

        body.append('<section class="block"><h2>重点事件回顾<span class="hint">S / A 级</span></h2>')
        if rep["headline"]:
            for c in rep["headline"]:
                body.append(html_entry(c, n, company_slugs)); n += 1
        else:
            body.append('<p class="empty">本期无 S / A 级重点事件。</p>')
        body.append("</section>")

        body.append('<section class="block"><h2>分类板块<span class="hint">B 级动态</span></h2>')
        any_other = False
        for g in GROUP_ORDER:
            entries = rep["groups"].get(g) or []
            if not entries:
                continue
            any_other = True
            body.append(f'<p class="group-title">{esc(g)}</p>')
            for c in entries:
                body.append(html_entry(c, n, company_slugs)); n += 1
        if not any_other:
            body.append('<p class="empty">本期无 B 级动态。</p>')
        body.append("</section>")

        body.append('<section class="block"><h2>趋势观察</h2><ul class="plain">')
        for b in trend_bullets(rep):
            body.append(f"<li>{esc(b)}</li>")
        body.append("</ul></section>")

        body.append('<section class="block"><h2>下周关注提示</h2><p class="empty">暂无公开确定事项（可由编辑人工补充）。</p></section>')
        footer_heading = "来源与免责声明"

    body.append(f'<footer class="block footer"><h2>{footer_heading}</h2>')
    if rep["sources_used"]:
        body.append(f"<p><strong>本期引用来源：</strong>{esc('、'.join(rep['sources_used']))}</p>")
    body.append("<p><strong>内容原则：</strong>仅呈现事实摘要并附原文链接，不全文转载、不摘编受版权保护内容；全部来源均来自白名单内合法公开渠道。</p>")
    if st["skipped_c"]:
        body.append(f"<p><strong>未入选说明：</strong>C 级条目 {st['skipped_c']} 条（来源级别或影响不足，含自媒体线索，仅作备查，不进入聚类与佐证）。</p>")
    body.append(f"<p><strong>免责声明：</strong>{esc(config.DISCLAIMER)}</p>")
    body.append("</footer>")
    return body


def render_report_fragment(rep: dict, company_slugs: dict[str, str] | None = None,
                           company_data: dict | None = None) -> str:
    """报告正文 HTML 片段（供单文件站点 SPA 内嵌使用）。"""
    return "\n".join(_build_report_body(rep, company_slugs, company_data))


def render_html(rep: dict, company_slugs: dict[str, str] | None = None,
                company_data: dict | None = None) -> str:
    body = _build_report_body(rep, company_slugs, company_data)
    crumb = '<nav class="crumb"><a href="../index.html">← 站点首页</a></nav>'
    return (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{esc(rep['title'])}</title>\n<style>{CSS}</style>\n</head>\n<body>\n"
        '<main class="page">\n' + crumb + "\n" + "\n".join(body) + "\n</main>\n"
        + render_company_modal(company_data)
        + "</body>\n</html>\n"
    )
