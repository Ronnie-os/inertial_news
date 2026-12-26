"""企业名录与企业详情：名录索引页、独立企业页，以及报告内嵌弹层所需数据。"""
from __future__ import annotations

import pathlib
import re

from . import config
from .pipeline.render import CSS, esc, fmt_time, render_company_modal

EXTRA_CSS = """
.backlink{display:inline-block;font-size:13px;color:var(--accent);margin-bottom:12px}
.hero.company .tagline{margin:0 0 12px;font-size:15px;color:#cfe2f1}
.hero.company .meta-line a{color:#d6e5f1;text-decoration:underline}
.hero.company .kicker{letter-spacing:.18em}
"""

DEFAULT_NOTE = "企业信息为公开资料整理的企业索引，仅作行业参考，最新情况以企业官方发布为准。"


def _profiles() -> list[dict]:
    return config.load_companies()


def slug_map() -> dict[str, str]:
    """主体名称/别名 → 企业详情的 slug。"""
    mapping: dict[str, str] = {}
    for c in _profiles():
        mapping[c["name"]] = c["slug"]
        for alias in c.get("aliases", []):
            mapping.setdefault(alias, c["slug"])
    return mapping


_SUFFIX_TOKENS = {
    "inc", "incorporated", "corp", "corporation", "co", "ltd", "limited", "llc", "gmbh", "ag", "ab", "as",
    "nv", "sa", "sas", "plc", "group", "holdings", "holding", "technologies", "technology", "electronics",
    "systems", "international", "company", "pte", "pty", "kk", "communications", "industries", "devices",
    "the",
}
_GENERIC_TOKENS = {
    "advanced", "analog", "silicon", "sensing", "navigation", "inertial", "sensor", "sensors", "energy", "micro",
    "united", "israel", "general", "american", "precision", "universal", "applied", "digital", "global",
    "standard", "technology", "electronics", "systems", "beijing", "shanghai", "shenzhen", "chengdu", "wuhan",
    "xian", "hangzhou", "guangzhou", "zhuhai", "suzhou", "nanjing", "tianjin", "changsha", "wuxi", "hebei",
    "anhui", "hunan", "shandong", "china", "robert", "parker", "oxford", "aviation", "automation", "sciences",
    "defense", "defence", "optical", "optics", "photoelectricity", "microsystems", "gyro", "limited",
}


def _aliases(profile: dict) -> list[str]:
    """企业名/别名/英文名/括号译名 → 用于匹配新闻标题与摘要的别名集合。"""
    name = profile.get("name", "")
    cands: list[str] = list(profile.get("aliases", []))
    cands.append(name)
    cands.append(re.sub(r"（[^）]*）", "", name).strip())
    for m in re.findall(r"（([^）]+)）", name):
        if any(x in m for x in ("旗下", "示例")):
            continue
        cleaned_cn = m.replace("原", "").strip()
        if cleaned_cn:
            cands.append(cleaned_cn)
    for part in re.split(r"[/,;]", profile.get("en", "")):
        tokens: list[str] = []
        for raw in part.split():
            t = raw.strip(".,&()\u2019'")
            if not t:
                continue
            low = t.lower().rstrip(".")
            if low in _SUFFIX_TOKENS:
                continue
            tokens.append(t)
        if not tokens:
            continue
        joined = " ".join(tokens)
        if len(joined) >= 3:
            cands.append(joined)
        for t in tokens:
            t_clean = t.strip(".,&")
            if len(t_clean) >= 4 and t_clean.lower() not in _GENERIC_TOKENS:
                cands.append(t_clean)
        if len(tokens) >= 2:
            cands.append(" ".join(tokens[:2]))
    out: list[str] = []
    for a in cands:
        a = re.sub(r"\s+", " ", a).strip(" .,&")
        if len(a) < 3:
            continue
        if a.lower().rstrip(".") in _SUFFIX_TOKENS:
            continue
        if a not in out:
            out.append(a)
    return out

def related_items_for(profile: dict, items: list[dict], sources: dict[str, dict]) -> list[dict]:
    """匹配企业相关动态：标题/摘要出现企业名或别名；自媒体（权威 1）不进入企业页。"""
    aliases = _aliases(profile)
    related = []
    for it in items:
        src = sources.get(it["source_id"])
        if not src or src.get("authority", 0) <= 1:
            continue
        text = it["title"] + " " + it.get("summary", "")
        if any(a in text for a in aliases):
            related.append(it)
    related.sort(key=lambda x: x["published_at"], reverse=True)
    return related



def _page(title: str, body: list[str], extra: str = "") -> str:
    tail = f"\n{extra}" if extra else ""
    return (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        f"<title>{esc(title)}</title>\n<style>{CSS}{EXTRA_CSS}</style>\n</head>\n<body>\n"
        f'<main class="page">\n{chr(10).join(body)}\n</main>{tail}\n</body>\n</html>\n'
    )


def build_company_data(store) -> dict:
    """名录/弹层使用的企业数据（全部档案 + 相关动态），内嵌到报告与名录页中。"""
    profiles = _profiles()
    sources = {s["id"]: s for s in config.load_sources()}
    data: dict = {}
    for prof in profiles:
        related = related_items_for(prof, store.all_items(), sources)
        data[prof["slug"]] = {
            "name": prof["name"],
            "en": prof.get("en", ""),
            "initial": prof.get("initial", ""),
            "country": prof.get("country", ""),
            "tagline": prof.get("tagline", ""),
            "founded": prof.get("founded", ""),
            "location": prof.get("location", ""),
            "website": prof.get("website", ""),
            "focus": prof.get("focus", []),
            "intro": [x.strip() for x in str(prof.get("intro", "")).split("\n") if x.strip()],
            "products": prof.get("products", []),
            "note": prof.get("note", ""),
            "demo": bool(prof.get("demo")),
            "related": _sorted_related(prof, related, sources),
        }
    return data


def _sorted_related(profile: dict, related: list[dict], sources: dict[str, dict]) -> list[dict]:
    entries = [
        {
            "date": it["published_at"][:10],
            "title": it["title"],
            "url": "" if "example.com" in it["url"] else it["url"],
            "source": sources.get(it["source_id"], {}).get("name", "未知来源"),
            "published_at": fmt_time(it["published_at"]),
            "issues": list(it.get("published_in", [])),
            "type": "",
            "summary": it.get("summary_ai") or it.get("summary", ""),
            "demo": "example.com" in it["url"],
        }
        for it in related[:12]
    ]
    entries.sort(key=lambda e: e["published_at"], reverse=True)
    return entries[:12]


def render_company_page(profile: dict, items: list[dict], sources: dict[str, dict],
                        issue_index: dict[str, str]) -> str:
    """独立企业页（静态托管/直接打开使用）。"""
    name = profile["name"]
    related = related_items_for(profile, items, sources)
    body: list[str] = [
        '<a class="backlink" href="../index.html#/companies">← 返回企业名录</a>',
        '<header class="hero company">',
        '<p class="kicker">COMPANY PROFILE</p>',
        f"<h1>{esc(name)}</h1>",
    ]
    if profile.get("en"):
        body.append(f'<p class="tagline" style="font-size:13px;opacity:.85;margin-bottom:6px">{esc(profile["en"])}</p>')
    if profile.get("tagline"):
        body.append(f'<p class="tagline">{esc(profile["tagline"])}</p>')
    body.append('<div class="meta-line">')
    if profile.get("country"):
        body.append(f"<span>国家/地区 {esc(profile['country'])}</span>")
    if profile.get("founded"):
        body.append(f"<span>成立时间 {esc(profile['founded'])}</span>")
    if profile.get("location"):
        body.append(f"<span>所在地 {esc(profile['location'])}</span>")
    if profile.get("website"):
        body.append(
            f'<span>官网 <a href="{esc(profile["website"])}" target="_blank" rel="noopener noreferrer">{esc(profile["website"])}</a></span>'
        )
    body += ["</div>", "</header>"]

    paragraphs = [p.strip() for p in str(profile.get("intro", "")).split("\n") if p.strip()]
    if paragraphs:
        body.append('<section class="block"><h2>公司简介</h2>')
        for p in paragraphs:
            body.append(f'<p class="note">{esc(p)}</p>')
        body.append("</section>")

    products = profile.get("products", [])
    if products:
        body.append(f'<section class="block"><h2>主要产品<span class="hint">{len(products)} 项</span></h2><div class="products">')
        for prod in products:
            body.append('<div class="product"><div class="product-head">')
            body.append(f"<h3>{esc(prod.get('name', ''))}</h3>")
            if prod.get("category"):
                body.append(f'<span class="chip">{esc(prod["category"])}</span>')
            body.append("</div>")
            if prod.get("description"):
                body.append(f"<p>{esc(prod['description'])}</p>")
            if prod.get("status"):
                body.append(f'<p class="status">状态：{esc(prod["status"])}</p>')
            body.append("</div>")
        body.append("</div></section>")

    focus = profile.get("focus", [])
    if focus:
        body.append('<section class="block"><h2>业务领域</h2><div class="tags">')
        for tag in focus:
            body.append(f'<span class="tag">{esc(tag)}</span>')
        body.append("</div></section>")

    entries = _sorted_related(profile, related, sources)
    if entries:
        body.append(f'<section class="block"><h2>相关动态<span class="hint">共 {len(entries)} 条</span></h2><ul class="feed-list">')
        for e in entries:
            meta = f"来源：{esc(e['source'])}"
            if e.get("type"):
                meta += f" · {esc(e['type'])}"
            meta += f" · 公开时间 {esc(e['published_at'])}"
            issue_links = "".join(
                f' · <a href="../index.html#/{"weekly/" if issue_index[iid].startswith("weekly") else "daily/"}{esc(iid)}">见 {esc(iid)} 报告</a>'
                for iid in e.get("issues", []) if iid in issue_index
            )
            if e.get("demo"):
                issue_links += ' <span class="demo-badge">演示样例</span>'
            if e.get("url"):
                title_html = f'<a class="title" href="{esc(e["url"])}" target="_blank" rel="noopener noreferrer">{esc(e["title"])}</a>'
            else:
                title_html = f'<span class="title-text">{esc(e["title"])}</span>'
            summary_html = f'<p class="feed-summary">{esc(e["summary"])}</p>' if e.get("summary") else ""
            body.append(
                '<li class="feed">'
                f'<span class="feed-date">{esc(e["date"])}</span>'
                '<div class="feed-body">'
                f"{title_html}{summary_html}"
                f'<div class="feed-meta">{meta}{issue_links}</div>'
                "</div></li>"
            )
        body.append("</ul></section>")
    else:
        body.append('<section class="block"><h2>相关动态</h2><p class="empty">暂无已收录的相关动态。后续监测到该企业的公开报道时，将自动关联到这里。</p></section>')

    body.append('<footer class="block footer">')
    body.append(f"<p><strong>资料说明：</strong>{esc(profile.get('note') or DEFAULT_NOTE)}</p>")
    body.append("<p>本页企业资料来自配置维护的企业档案，相关动态来自白名单内合法公开渠道收录条目，仅呈现标题摘要与原文链接，不转载全文。</p>")
    body.append(f"<p><strong>免责声明：</strong>{esc(config.DISCLAIMER)}</p>")
    body.append("</footer>")
    return _page(f"{name} · 企业详情", body)


def render_company_index(profiles: list[dict], data: dict | None = None) -> str:
    """企业名录页：A–Z 分组、首字母跳转与搜索由内联脚本渲染。"""
    real_count = sum(1 for p in profiles if not p.get("demo"))
    demo_count = len(profiles) - real_count
    body: list[str] = [
        '<a class="backlink" href="../index.html">← 站点首页</a>',
        '<header class="hero">',
        '<p class="kicker">COMPANY DIRECTORY</p>',
        "<h1>相关企业名录</h1>",
        '<div class="meta-line">',
        f"<span>国内外企业 {real_count} 家</span>",
        *([f"<span>示例企业 {demo_count} 家</span>"] if demo_count else []),
        "<span>按企业名称首字母 A–Z 排序</span>",
        "</div>",
        "</header>",
        '<section class="block"><div id="companyDirectory"><p class="empty">正在加载企业名录…</p></div></section>',
        '<footer class="block footer">'
        f"<p><strong>资料说明：</strong>名录中 {real_count} 家国内外企业为公开资料整理的行业索引，仅作参考，最新情况以企业官方发布为准"
        + (f"；末尾 {demo_count} 家为虚构演示企业。" if demo_count else "。")
        + "</p>"
        f"<p><strong>免责声明：</strong>{esc(config.DISCLAIMER)}</p>"
        "</footer>",
    ]
    return _page("相关企业名录", body, render_company_modal(data))


def write_company_pages(store) -> list[pathlib.Path]:
    """生成 reports/companies/index.html 与各企业独立页。返回写入路径列表（末项为 index）。"""
    profiles = _profiles()
    sources = {s["id"]: s for s in config.load_sources()}
    out_dir = config.REPORTS_DIR / "companies"
    out_dir.mkdir(parents=True, exist_ok=True)
    issue_index: dict[str, str] = {}
    for issue in store.issues:
        p = pathlib.Path(issue["html"])
        issue_index[issue["issue_id"]] = f"{p.parent.name}/{p.name}"
    data = build_company_data(store)
    written: list[pathlib.Path] = []
    for prof in profiles:
        path = out_dir / f"{prof['slug']}.html"
        path.write_text(render_company_page(prof, store.all_items(), sources, issue_index), encoding="utf-8")
        written.append(path)
    index_path = out_dir / "index.html"
    index_path.write_text(render_company_index(profiles, data), encoding="utf-8")
    written.append(index_path)
    return written
