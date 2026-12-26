"""前端内联脚本：企业名录与企业详情弹层（无外部依赖，单文件可用）。"""

COMPANY_MODAL_JS = """
(function () {
  var node = document.getElementById('companyData');
  if (!node) return;
  var data = {};
  try { data = JSON.parse(node.textContent || '{}'); } catch (err) { data = {}; }

  var modal = document.getElementById('companyModal');
  var body = document.getElementById('cmBody');
  var panel = modal ? modal.querySelector('.modal-panel') : null;
  var inline = document.getElementById('companyDirectory');
  var keys = Object.keys(data);
  var realKeys = [], demoKeys = [];
  keys.forEach(function (k) { (data[k].demo ? demoKeys : realKeys).push(k); });

  var groups = {}, letters = [];
  realKeys.forEach(function (k) {
    var L = String(data[k].initial || '#').toUpperCase();
    if (!groups[L]) { groups[L] = []; letters.push(L); }
    groups[L].push(k);
  });
  letters.sort();

  var view = 'none';
  var query = '';

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }

  function matches(c, q) {
    if (!q) return true;
    var hay = [c.name, c.en, c.country, c.tagline || '', (c.focus || []).join(' ')].join(' ').toLowerCase();
    return hay.indexOf(q) !== -1;
  }

  function cardHtml(slug) {
    var c = data[slug];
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
    var h = '<div class="dir-head"><p class="kicker">COMPANY DIRECTORY</p>';
    h += '<h2 id="cmTitle">相关企业名录</h2>';
    h += '<p class="dir-sub">按名称首字母 A–Z 排列：共 ' + realKeys.length + ' 家国内外惯性导航相关企业'
      + (demoKeys.length ? '，文末附 ' + demoKeys.length + ' 家虚构示例企业' : '')
      + '。可输入企业名称、国家或关键词筛选。</p>';
    h += '<input class="dir-search" id="dirSearch" type="search" autocomplete="off" placeholder="搜索：企业名称 / 国家 / 关键词，如 Honeywell、光纤陀螺" value="' + esc(query) + '">';
    h += '<div class="letter-nav">';
    var shown = 0;
    letters.forEach(function (L) {
      var cnt = groups[L].filter(function (k) { return matches(data[k], q); }).length;
      if (cnt) {
        shown += cnt;
        h += '<button type="button" class="letter-chip" data-letter="' + esc(L) + '">' + esc(L) + '</button>';
      }
    });
    h += '</div></div>';
    letters.forEach(function (L) {
      var ks = groups[L].filter(function (k) { return matches(data[k], q); });
      if (!ks.length) return;
      h += '<div class="dir-group" id="letter-' + esc(L) + '"><div class="dir-letter">' + esc(L) + '</div><div class="dir-grid">';
      ks.forEach(function (k) { h += cardHtml(k); });
      h += '</div></div>';
    });
    if (q) h += '<p class="dir-count">匹配 ' + shown + ' 家企业</p>';
    else if (!shown) h += '<p class="empty">未找到匹配的企业。</p>';
    var ds = demoKeys.filter(function (k) { return matches(data[k], q); });
    if (ds.length) {
      h += '<div class="dir-group" id="letter-demo"><div class="dir-letter">示例</div><div class="dir-grid">';
      ds.forEach(function (k) { h += cardHtml(k); });
      h += '</div><p class="dir-demo-note">以上为虚构的演示企业，仅用于报告条目示例，非真实公司。</p></div>';
    }
    return h;
  }

  function profileHtml(c, slug) {
    var h = '<div class="modal-head"><p class="kicker">COMPANY PROFILE</p>';
    h += '<h2 id="cmTitle">' + esc(c.name) + '</h2>';
    if (c.en) h += '<p class="en-name">' + esc(c.en) + '</p>';
    if (c.tagline) h += '<p class="tagline">' + esc(c.tagline) + '</p>';
    h += '<div class="meta-line">';
    if (c.country) h += '<span>国家/地区 ' + esc(c.country) + '</span>';
    if (c.founded) h += '<span>成立时间 ' + esc(c.founded) + '</span>';
    if (c.location) h += '<span>所在地 ' + esc(c.location) + '</span>';
    h += '</div></div>';
    var intro = c.intro || [];
    if (intro.length) {
      h += '<h3 class="section-title">公司简介</h3>';
      intro.forEach(function (p) { h += '<p class="note">' + esc(p) + '</p>'; });
    }
    var products = c.products || [];
    h += '<h3 class="section-title">主要产品' + (products.length ? '（' + products.length + ' 项）' : '') + '</h3>';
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
    if ((c.focus || []).length) {
      h += '<h3 class="section-title">业务领域</h3><div class="tags">';
      c.focus.forEach(function (t) { h += '<span class="tag">' + esc(t) + '</span>'; });
      h += '</div>';
    }
    var rel = c.related || [];
    h += '<h3 class="section-title">相关动态' + (rel.length ? '（已收录 ' + rel.length + ' 条）' : '') + '</h3>';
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
        if ((e.issues || []).length) h += ' · 已收录于 ' + esc(e.issues.join('、')) + ' 报告';
        if (e.demo) h += ' <span class="demo-badge">演示样例</span>';
        h += '</div></div></li>';
      });
      h += '</ul>';
    } else {
      h += '<p class="empty">暂无已收录的相关动态。后续监测到该企业的公开报道时，将自动关联到这里。</p>';
    }
    if (c.note) h += '<p class="demo-tip">资料说明：' + esc(c.note) + '</p>';
    else h += '<p class="demo-tip">资料说明：企业信息为公开资料整理的企业索引，仅作行业参考，最新情况以企业官方发布为准。</p>';
    return h;
  }

  function refocus() {
    var scope = inline || body;
    if (!scope) return;
    var input = scope.querySelector('#dirSearch');
    if (input) {
      try {
        input.focus({ preventScroll: true });
        input.setSelectionRange(input.value.length, input.value.length);
      } catch (e) {}
    }
  }

  function refreshDirectory() {
    if (inline) {
      inline.innerHTML = directoryHtml();
      refocus();
      return;
    }
    if (view === 'directory' && modal && !modal.hidden) {
      var top = panel ? panel.scrollTop : 0;
      body.innerHTML = directoryHtml();
      if (panel) panel.scrollTop = top;
      refocus();
    }
  }

  function openDirectory() {
    if (!modal || !body) return;
    view = 'directory';
    body.innerHTML = directoryHtml();
    modal.hidden = false;
    document.body.classList.add('modal-open');
    if (panel) panel.scrollTop = 0;
    refocus();
  }

  function openProfile(slug) {
    var c = data[slug];
    if (!c || !modal || !body) return;
    view = 'profile';
    body.innerHTML = '<button type="button" class="back-btn" data-directory-back>← 返回企业名录</button>' + profileHtml(c, slug);
    modal.hidden = false;
    document.body.classList.add('modal-open');
    if (panel) panel.scrollTop = 0;
  }

  function closeModal() {
    if (!modal) return;
    modal.hidden = true;
    document.body.classList.remove('modal-open');
    view = inline ? 'inline' : 'none';
  }

  function scrollLetter(L) {
    var scope = (modal && !modal.hidden) ? body : document;
    var el = scope ? scope.querySelector('#letter-' + L) : null;
    if (!el) return;
    if (modal && !modal.hidden && panel) {
      panel.scrollTop = el.offsetTop - 10;
    } else {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  document.addEventListener('input', function (e) {
    if (e.target && e.target.id === 'dirSearch') {
      query = e.target.value || '';
      refreshDirectory();
    }
  });

  document.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || !t.closest) return;
    if (t.closest('[data-directory]')) { e.preventDefault(); openDirectory(); return; }
    if (t.closest('[data-directory-back]')) { e.preventDefault(); if (inline) closeModal(); else openDirectory(); return; }
    if (t.closest('[data-company-close]')) { e.preventDefault(); closeModal(); return; }
    var letterBtn = t.closest('[data-letter]');
    if (letterBtn) { e.preventDefault(); scrollLetter(letterBtn.getAttribute('data-letter')); return; }
    var companyBtn = t.closest('[data-company]');
    if (companyBtn) { e.preventDefault(); openProfile(companyBtn.getAttribute('data-company')); return; }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && modal && !modal.hidden) closeModal();
  });

  if (inline) {
    view = 'inline';
    inline.innerHTML = directoryHtml();
  }
})();
"""
