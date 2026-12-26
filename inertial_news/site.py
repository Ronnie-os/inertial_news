"""单文件站点入口（reports/index.html）：hash 路由 SPA。

内嵌最新及历史日报/周报正文、企业名录与企业详情，所有页面跳转均在单文件内完成
（首页 ↔ 日报/周报 ↔ 企业名录 ↔ 企业详情），不依赖跨文件相对路径，因此在
GitHub Pages、本地 file:// 以及只支持单文件预览的环境里都能正常点击跳转。
"""
from __future__ import annotations

import json

from . import config
from .pipeline.render import CSS

SITE_CSS = """
body{background:var(--bg)}
.topbar{position:sticky;top:0;z-index:900;background:rgba(255,255,255,.95);border-bottom:1px solid var(--line);backdrop-filter:blur(8px)}
.topbar-inner{max-width:920px;margin:0 auto;padding:10px 18px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.brand{font-weight:800;color:#10243a;font-size:16px;text-decoration:none;letter-spacing:.02em}
.nav{display:flex;gap:4px;margin-left:auto;flex-wrap:wrap}
.nav a{font-size:13.5px;color:#3d5266;padding:5px 12px;border-radius:999px;text-decoration:none;line-height:1.6}
.nav a:hover{background:#eef3f8;text-decoration:none}
.nav a.active{background:#0f5c8c;color:#fff}
.page{padding-top:22px}
.crumb{margin:0 0 12px;font-size:13px;color:var(--muted)}
.crumb a{color:var(--accent);text-decoration:none}
.crumb a:hover{text-decoration:underline}
.home-cards{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.home-card{display:block;border:1px solid var(--line);border-radius:12px;padding:15px 16px;background:#fcfdfe;color:inherit}
.home-card:hover{border-color:#9fbcd4;text-decoration:none;box-shadow:0 4px 14px rgba(15,44,72,.07)}
.home-card h3{margin:0 0 4px;font-size:15.5px;color:var(--ink)}
.home-card p{margin:0 0 9px;font-size:13px;color:var(--muted)}
.home-more{font-size:12.5px;color:var(--accent);font-weight:600}
.home-muted{color:var(--muted);font-size:12.5px}
.dir-group{scroll-margin-top:64px}
.hero.company .en-name{color:#cfe2f1;margin:-4px 0 8px}
.hero .meta-line a{color:#d6e5f1}
@media (max-width:720px){.home-cards{grid-template-columns:1fr}.topbar-inner{padding:8px 14px}.nav a{padding:4px 9px;font-size:13px}}
"""

SITE_JS = """
(function () {
  var dataNode = document.getElementById('siteData');
  var app = document.getElementById('app');
  if (!dataNode || !app) return;
  var site = {};
  try { site = JSON.parse(dataNode.textContent || '{}'); } catch (err) { site = {}; }
  var reports = site.reports || {};
  var issues = site.issues || [];
  var companies = site.companies || {};
  var keys = Object.keys(companies);
  var realKeys = [], demoKeys = [];
  keys.forEach(function (k) { (companies[k].demo ? demoKeys : realKeys).push(k); });
  var groups = {}, letters = [];
  realKeys.forEach(function (k) {
    var L = String(companies[k].initial || '#').toUpperCase();
    if (!groups[L]) { groups[L] = []; letters.push(L); }
    groups[L].push(k);
  });
  letters.sort();
  var query = '';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function fmt(iso) {
    return String(iso || '').slice(0, 16).replace('T', ' ');
  }
  function issueMeta(id) {
    for (var i = 0; i < issues.length; i++) { if (issues[i].issue_id === id) return issues[i]; }
    return null;
  }
  function latest(kind) {
    for (var i = 0; i < issues.length; i++) {
      if (issues[i].kind === kind && reports[issues[i].issue_id]) return issues[i].issue_id;
    }
    return '';
  }
  function issueHref(id) {
    var m = issueMeta(id);
    if (!m) return '';
    return (m.kind === 'weekly' ? '#/weekly/' : '#/daily/') + id;
  }
  function matches(c, q) {
    if (!q) return true;
    var hay = [c.name, c.en, c.country, c.tagline || '', (c.focus || []).join(' ')].join(' ').toLowerCase();
    return hay.indexOf(q) !== -1;
  }
  function footerHtml() {
    return '<footer class="block footer">'
      + '<p><strong>更新说明：</strong>本站由定时任务每周一抓取白名单内合法公开订阅源并重新生成；内容仅作事实摘要与原文链接，不全文转载。</p>'
      + '<p><strong>免责声明：</strong>' + esc(site.disclaimer || '') + '</p>'
      + '</footer>';
  }
  function homeCard(href, title, desc) {
    return '<a class="home-card" href="' + href + '"><h3>' + esc(title) + '</h3><p>' + esc(desc) + '</p><span class="home-more">查看 →</span></a>';
  }

  function homeHtml() {
    var h = '<header class="hero"><p class="kicker">INERTIAL NAVIGATION INTELLIGENCE</p><h1>惯性导航产业情报监测</h1>';
    h += '<div class="meta-line"><span>收录企业 ' + realKeys.length + ' 家' + (demoKeys.length ? '（另附示例 ' + demoKeys.length + ' 家）' : '') + '</span>';
    h += '<span>期次记录 ' + issues.length + ' 条</span><span>仅基于白名单内合法公开渠道</span></div></header>';
    h += '<section class="block"><h2>最新报告</h2><div class="home-cards">';
    var d = latest('daily'), w = latest('weekly');
    var dm = d ? issueMeta(d) : null, wm = w ? issueMeta(w) : null;
    h += homeCard(d ? '#/daily/' + esc(d) : '#/daily', '日报' + (d ? ' · ' + esc(d) : ''), dm ? '覆盖 ' + esc(dm.period_label || '') + ' · 入选 ' + esc(String(dm.selected || 0)) + ' 条' : '暂无日报');
    h += homeCard(w ? '#/weekly/' + esc(w) : '#/weekly', '周报' + (w ? ' · ' + esc(w) : ''), wm ? '覆盖 ' + esc(wm.period_label || '') + ' · 入选 ' + esc(String(wm.selected || 0)) + ' 条' : '暂无周报');
    h += homeCard('#/companies', '相关企业名录', '国内外 ' + realKeys.length + ' 家企业，按首字母 A–Z 排序，支持搜索');
    h += '</div></section>';
    if (issues.length) {
      h += '<section class="block"><h2>历史期次</h2><ul class="plain">';
      issues.forEach(function (i) {
        var kind = i.kind === 'daily' ? '日报' : '周报';
        var href = (i.kind === 'daily' ? '#/daily/' : '#/weekly/') + esc(i.issue_id);
        h += '<li><a href="' + esc(href) + '">' + esc(kind + ' ' + i.issue_id) + '</a><span class="home-muted">（入选 ' + esc(String(i.selected || 0)) + ' 条 · 生成 ' + esc(fmt(i.generated_at)) + '）</span></li>';
      });
      h += '</ul></section>';
    }
    return h + footerHtml();
  }

  function cardHtml(slug) {
    var c = companies[slug] || {};
    var tags = (c.focus || []).slice(0, 2).map(function (t) {
      return '<span class="mini-tag">' + esc(t) + '</span>';
    }).join('');
    return '<button type="button" class="dir-card" data-company="' + esc(slug) + '" title="查看 ' + esc(c.name) + ' 企业详情">'
      + '<span class="dir-card-name">' + esc(c.name) + '</span>'
      + (c.country ? '<span class="dir-card-country">' + esc(c.country) + '</span>' : '')
      + '<span class="dir-card-foot"><span class="dir-card-tags">' + tags + '</span><span class="dir-card-more">详情 →</span></span>'
      + '</button>';
  }

  function directoryHtml() {
    var q = query.trim().toLowerCase();
    var h = '<div class="crumb"><a href="#/">← 站点首页</a></div>';
    h += '<section class="block"><div class="dir-head"><p class="kicker">COMPANY DIRECTORY</p><h2 id="cmTitle">相关企业名录</h2>';
    h += '<p class="dir-sub">按名称首字母 A–Z 排列：共 ' + realKeys.length + ' 家国内外惯性导航相关企业'
      + (demoKeys.length ? '，文末附 ' + demoKeys.length + ' 家虚构示例企业' : '') + '。可输入企业名称、国家或关键词筛选。</p>';
    h += '<input class="dir-search" id="dirSearch" type="search" autocomplete="off" placeholder="搜索：企业名称 / 国家 / 关键词，如 Honeywell、光纤陀螺" value="' + esc(query) + '">';
    h += '<div class="letter-nav">';
    var shown = 0;
    letters.forEach(function (L) {
      var cnt = groups[L].filter(function (k) { return matches(companies[k], q); }).length;
      if (cnt) { shown += cnt; h += '<button type="button" class="letter-chip" data-letter="' + esc(L) + '">' + esc(L) + '</button>'; }
    });
    h += '</div></div>';
    letters.forEach(function (L) {
      var ks = groups[L].filter(function (k) { return matches(companies[k], q); });
      if (!ks.length) return;
      h += '<div class="dir-group" id="letter-' + esc(L) + '"><div class="dir-letter">' + esc(L) + '</div><div class="dir-grid">';
      ks.forEach(function (k) { h += cardHtml(k); });
      h += '</div></div>';
    });
    if (q) h += '<p class="dir-count">匹配 ' + shown + ' 家企业</p>';
    else if (!shown) h += '<p class="empty">未找到匹配的企业。</p>';
    var ds = demoKeys.filter(function (k) { return matches(companies[k], q); });
    if (ds.length) {
      h += '<div class="dir-group" id="letter-demo"><div class="dir-letter">示例</div><div class="dir-grid">';
      ds.forEach(function (k) { h += cardHtml(k); });
      h += '</div><p class="dir-demo-note">以上为虚构的演示企业，仅用于报告条目示例，非真实公司。</p></div>';
    }
    return h + '</section>' + footerHtml();
  }

  function renderDirectoryView(refocus) {
    var y = window.scrollY || 0;
    app.innerHTML = directoryHtml();
    var input = app.querySelector('#dirSearch');
    if (input) {
      input.addEventListener('input', function () {
        query = input.value || '';
        renderDirectoryView(true);
      });
      if (refocus) {
        input.focus();
        try { input.setSelectionRange(input.value.length, input.value.length); } catch (e) {}
        window.scrollTo(0, y);
      }
    }
  }

  function profileHtml(slug) {
    var c = companies[slug];
    if (!c) return '<div class="block"><p class="empty">未找到该企业。</p><p><a href="#/companies">返回企业名录</a></p></div>';
    var h = '<div class="crumb"><a href="#/">← 站点首页</a>　·　<a href="#/companies">← 返回企业名录</a></div>';
    h += '<header class="hero company"><p class="kicker">COMPANY PROFILE</p>';
    h += '<h1>' + esc(c.name) + '</h1>';
    if (c.en) h += '<p class="en-name">' + esc(c.en) + '</p>';
    if (c.tagline) h += '<p class="tagline">' + esc(c.tagline) + '</p>';
    h += '<div class="meta-line">';
    if (c.country) h += '<span>国家/地区 ' + esc(c.country) + '</span>';
    if (c.founded) h += '<span>成立时间 ' + esc(c.founded) + '</span>';
    if (c.location) h += '<span>所在地 ' + esc(c.location) + '</span>';
    h += '</div></header>';
    if ((c.intro || []).length) {
      h += '<section class="block"><h2>公司简介</h2>';
      c.intro.forEach(function (p) { h += '<p class="note">' + esc(p) + '</p>'; });
      h += '</section>';
    }
    var products = c.products || [];
    h += '<section class="block"><h2>主要产品' + (products.length ? '<span class="hint">' + products.length + ' 项</span>' : '') + '</h2>';
    if (products.length) {
      h += '<div class="products">';
      products.forEach(function (p) {
        h += '<div class="product"><div class="product-head"><h3>' + esc(p.name) + '</h3>';
        if (p.category) h += '<span class="chip">' + esc(p.category) + '</span>';
        h += '</div>';
        if (p.description) h += '<p>' + esc(p.description) + '</p>';
        if (p.status) h += '<p class="status">状态：' + esc(p.status) + '</p>';
        h += '</div>';
      });
      h += '</div>';
    } else {
      h += '<p class="empty">暂未收录该企业的产品资料（当前为行业索引条目，最新产品以企业官方发布为准）。</p>';
    }
    h += '</section>';
    if ((c.focus || []).length) {
      h += '<section class="block"><h2>业务领域</h2><div class="tags">';
      c.focus.forEach(function (t) { h += '<span class="tag">' + esc(t) + '</span>'; });
      h += '</div></section>';
    }
    var rel = c.related || [];
    h += '<section class="block"><h2>相关动态' + (rel.length ? '<span class="hint">已收录 ' + rel.length + ' 条</span>' : '') + '</h2>';
    if (rel.length) {
      h += '<ul class="feed-list">';
      rel.forEach(function (e) {
        h += '<li class="feed"><span class="feed-date">' + esc(e.date) + '</span><div class="feed-body">';
        if (e.url) {
          h += '<a class="title" href="' + esc(e.url) + '" target="_blank" rel="noopener noreferrer">' + esc(e.title) + '</a>';
        } else {
          h += '<span class="title-text">' + esc(e.title) + '</span>';
        }
        if (e.summary) h += '<p class="feed-summary">' + esc(e.summary) + '</p>';
        h += '<div class="feed-meta">来源：' + esc(e.source);
        if (e.type) h += ' · ' + esc(e.type);
        h += ' · 公开时间 ' + esc(e.published_at);
        (e.issues || []).forEach(function (iid) {
          var href = issueHref(iid);
          if (href) h += ' · <a href="' + esc(href) + '">见 ' + esc(iid) + ' 报告</a>';
          else h += ' · 已收录于 ' + esc(iid) + ' 报告';
        });
        if (e.demo) h += ' <span class="demo-badge">演示样例</span>';
        h += '</div></div></li>';
      });
      h += '</ul>';
    } else {
      h += '<p class="empty">暂无已收录的相关动态。后续监测到该企业的公开报道时，将自动关联到这里。</p>';
    }
    h += '</section>';
    h += '<footer class="block footer">';
    h += '<p><strong>资料说明：</strong>' + esc(c.note || '企业信息为公开资料整理的企业索引，仅作行业参考，最新情况以企业官方发布为准。') + '</p>';
    h += '<p><strong>免责声明：</strong>' + esc(site.disclaimer || '') + '</p></footer>';
    return h;
  }

  function parseHash() {
    var raw = (location.hash || '#/').replace(/^#/, '');
    if (!raw || raw === '/') return { name: 'home' };
    var parts = raw.replace(/^\\/+/, '').split('/');
    if (parts[0] === 'daily') return { name: 'report', kind: 'daily', id: parts[1] || latest('daily') };
    if (parts[0] === 'weekly') return { name: 'report', kind: 'weekly', id: parts[1] || latest('weekly') };
    if (parts[0] === 'companies') return { name: 'companies' };
    if (parts[0] === 'company') return { name: 'company', slug: parts[1] || '' };
    return { name: 'home' };
  }

  function setNav(name) {
    var links = document.querySelectorAll('[data-nav]');
    for (var i = 0; i < links.length; i++) {
      links[i].className = (links[i].getAttribute('data-nav') === name) ? 'active' : '';
    }
  }

  function render() {
    var r = parseHash();
    query = '';
    if (r.name === 'home') {
      app.innerHTML = homeHtml();
      setNav('home');
    } else if (r.name === 'report') {
      if (!r.id) {
        app.innerHTML = '<div class="block"><p class="empty">暂无已生成的报告。</p><p><a href="#/">返回首页</a></p></div>';
      } else if (!reports[r.id]) {
        app.innerHTML = '<div class="block"><p class="empty">未找到该期报告。</p><p><a href="#/">返回首页</a></p></div>';
      } else {
        app.innerHTML = '<div class="crumb"><a href="#/">← 站点首页</a></div>' + reports[r.id].html;
      }
      setNav(r.kind || '');
    } else if (r.name === 'companies') {
      setNav('companies');
      window.scrollTo(0, 0);
      renderDirectoryView(false);
      return;
    } else if (r.name === 'company') {
      app.innerHTML = profileHtml(r.slug);
      setNav('companies');
    }
    window.scrollTo(0, 0);
  }

  document.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || !t.closest) return;
    if (t.closest('[data-directory]')) { e.preventDefault(); location.hash = '#/companies'; return; }
    var letter = t.closest('[data-letter]');
    if (letter) {
      var el = document.getElementById('letter-' + letter.getAttribute('data-letter'));
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
    var comp = t.closest('[data-company]');
    if (comp) { e.preventDefault(); location.hash = '#/company/' + comp.getAttribute('data-company'); return; }
  });
  window.addEventListener('hashchange', render);
  render();
})();
"""


def _build_site_data(store) -> dict:
    from .company import build_company_data

    issues_sorted = sorted(
        store.issues,
        key=lambda x: (x.get("generated_at", ""), x["issue_id"]),
        reverse=True,
    )
    reports = {}
    issues = []
    for iss in issues_sorted:
        frag = iss.get("fragment")
        if frag:
            reports[iss["issue_id"]] = {
                "kind": iss["kind"],
                "title": iss.get("title", iss["issue_id"]),
                "html": frag,
            }
        issues.append({
            "issue_id": iss["issue_id"],
            "kind": iss["kind"],
            "title": iss.get("title", iss["issue_id"]),
            "period_label": iss.get("period_label", ""),
            "generated_at": iss.get("generated_at", ""),
            "selected": iss.get("selected", 0),
            "has_fragment": bool(frag),
        })
    return {
        "issues": issues,
        "reports": reports,
        "companies": build_company_data(store),
        "disclaimer": config.DISCLAIMER,
    }


def render_site_index(store) -> str:
    data = _build_site_data(store)
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
        "<title>惯性导航产业情报监测</title>\n"
        f"<style>{CSS}{SITE_CSS}</style>\n</head>\n<body>\n"
        '<header class="topbar"><div class="topbar-inner">'
        '<a class="brand" href="#/">惯性导航情报</a>'
        '<nav class="nav">'
        '<a href="#/" data-nav="home">首页</a>'
        '<a href="#/daily" data-nav="daily">日报</a>'
        '<a href="#/weekly" data-nav="weekly">周报</a>'
        '<a href="#/companies" data-nav="companies">企业名录</a>'
        "</nav></div></header>\n"
        '<main id="app" class="page"></main>\n'
        f'<script id="siteData" type="application/json">{payload}</script>\n'
        f"<script>{SITE_JS}</script>\n"
        "</body>\n</html>\n"
    )


def write_site_index(store, path=None):
    out = path or (config.REPORTS_DIR / "index.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_site_index(store), encoding="utf-8")
    return out
