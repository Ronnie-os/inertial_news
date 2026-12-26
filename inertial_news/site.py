"""站点首页（reports/index.html）：汇总最新日报、周报与企业名录入口。"""
from __future__ import annotations

from . import config
from .pipeline.render import CSS, esc, fmt_time


def render_site_index(store) -> str:
    issues = sorted(store.issues, key=lambda x: (x.get("generated_at", ""), x["issue_id"]), reverse=True)
    latest_daily = next((i for i in issues if i["kind"] == "daily"), None)
    latest_weekly = next((i for i in issues if i["kind"] == "weekly"), None)
    companies = config.load_companies()
    real_count = sum(1 for c in companies if not c.get("demo"))

    parts: list[str] = [
        '<header class="hero">',
        '<p class="kicker">INERTIAL NAVIGATION INTELLIGENCE</p>',
        "<h1>惯性导航产业情报监测</h1>",
        '<div class="meta-line">',
        f"<span>收录企业 {real_count} 家（另附示例 {len(companies) - real_count} 家）</span>",
        f"<span>期次记录 {len(issues)} 条</span>",
        "<span>仅基于白名单内合法公开渠道</span>",
        "</div>",
        "</header>",
        '<section class="block"><h2>最新报告</h2><div class="home-cards">',
    ]

    def card(href: str, title: str, desc: str) -> str:
        return (
            f'<a class="home-card" href="{esc(href)}">'
            f"<h3>{esc(title)}</h3><p>{esc(desc)}</p>"
            '<span class="home-more">查看 →</span></a>'
        )

    if latest_daily:
        parts.append(card(
            f"daily/{latest_daily['issue_id']}.html",
            f"日报 · {latest_daily['issue_id']}",
            f"生成于 {fmt_time(latest_daily['generated_at'])}，入选 {latest_daily.get('selected', 0)} 条",
        ))
    else:
        parts.append(card("daily/D2026-12-26.html", "日报", "尚未生成日报"))
    if latest_weekly:
        parts.append(card(
            f"weekly/{latest_weekly['issue_id']}.html",
            f"周报 · {latest_weekly['issue_id']}",
            f"生成于 {fmt_time(latest_weekly['generated_at'])}，入选 {latest_weekly.get('selected', 0)} 条",
        ))
    else:
        parts.append(card("weekly/W2026-W52.html", "周报", "尚未生成周报"))
    parts.append(card("companies/index.html", "相关企业名录", f"国内外 {real_count} 家惯性导航相关企业，按首字母 A–Z 排序，支持搜索"))
    parts.append("</div></section>")

    if issues:
        parts.append('<section class="block"><h2>历史期次</h2><ul class="plain">')
        for iss in issues:
            kind_label = "日报" if iss["kind"] == "daily" else "周报"
            href = f"{'daily' if iss['kind'] == 'daily' else 'weekly'}/{iss['issue_id']}.html"
            parts.append(
                f'<li><a href="{esc(href)}">{esc(kind_label)} {esc(iss["issue_id"])}</a>'
                f'<span class="home-muted">（入选 {esc(str(iss.get("selected", 0)))} 条 · 生成 {esc(fmt_time(iss.get("generated_at", "")))}）</span></li>'
            )
        parts.append("</ul></section>")

    parts.append(
        '<footer class="block footer">'
        "<p><strong>更新说明：</strong>本站由定时任务每周一自动抓取白名单内合法公开订阅源（RSS/Atom）并重新生成；内容仅作事实摘要与原文链接，不全文转载。示例企业为虚构演示数据。</p>"
        f"<p><strong>免责声明：</strong>{esc(config.DISCLAIMER)}</p>"
        "</footer>"
    )
    extra_css = """
.home-cards{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.home-card{display:block;border:1px solid var(--line);border-radius:12px;padding:15px 16px;background:#fcfdfe;color:inherit}
.home-card:hover{border-color:#9fbcd4;text-decoration:none;box-shadow:0 4px 14px rgba(15,44,72,.07)}
.home-card h3{margin:0 0 4px;font-size:15.5px;color:var(--ink)}
.home-card p{margin:0 0 9px;font-size:13px;color:var(--muted)}
.home-more{font-size:12.5px;color:var(--accent);font-weight:600}
.home-muted{color:var(--muted);font-size:12.5px}
@media (max-width:720px){.home-cards{grid-template-columns:1fr}}
"""
    return (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>惯性导航产业情报监测</title>\n"
        f"<style>{CSS}{extra_css}</style>\n</head>\n<body>\n<main class=\"page\">\n"
        + "\n".join(parts)
        + "\n</main>\n</body>\n</html>\n"
    )


def write_site_index(store, path=None):
    out = path or (config.REPORTS_DIR / "index.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_site_index(store), encoding="utf-8")
    return out
