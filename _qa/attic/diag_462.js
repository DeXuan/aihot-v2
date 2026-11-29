// 诊断 verify_460_3 三项 FAIL：折叠计数/初始隐藏/列表模式
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

(async () => {
  const b = await cdp.open(BASE, { width: 1440, height: 900 });
  const r = await b.page.eval(`(async () => {
    const S = ms => new Promise(s => setTimeout(s, ms));
    const out = {};
    const seg = document.querySelector('.v2-seg-btn[data-pane="archive"]');
    seg.click();
    await S(1200);
    const pane = document.querySelector('.v2-pane[data-pane="archive"]');
    out.paneCls = pane.className;
    out.paneDataView = pane.getAttribute('data-view');
    out.paneAttrs = [...pane.attributes].map(a => a.name + '=' + a.value).join(' ');
    const cards = pane.querySelectorAll('.v2-card');
    out.cards = cards.length;
    const det = pane.querySelector('details.v2-fold');
    out.hasDet = !!det;
    if (det) {
      out.detOpen = det.open;
      out.detCls = det.className;
      out.detAttrs = [...det.attributes].map(a => a.name + '=' + a.value).join(' ');
      const sum = det.querySelector('summary');
      out.sumText = sum ? sum.textContent.trim() : null;
      const items = [...det.querySelectorAll('.v2-fold-item')];
      out.itemTotal = items.length;
      out.itemVisibleByRect = items.filter(li => li.getBoundingClientRect().height > 0).length;
      out.itemVisibleByCheck = items.filter(li => li.checkVisibility()).length;
      // 折叠项与完整卡是否重复（抽前3个链接对比）
      out.foldLinks = items.slice(0, 3).map(li => { const a = li.querySelector('a'); return a && a.getAttribute('href'); });
      out.cardLinks = [...cards].slice(0, 3).map(c => { const a = c.querySelector('a'); return a && a.getAttribute('href'); });
    }
    // 列表模式按钮实测
    const listBtn = pane.querySelector('.v2-mode-btn[data-mode="list"]');
    out.hasListBtn = !!listBtn;
    if (listBtn) {
      out.listBtnHtml = listBtn.outerHTML.slice(0, 200);
      listBtn.click();
      await S(500);
      out.afterClickPaneCls = pane.className;
      out.afterClickDataView = pane.getAttribute('data-view');
      out.afterClickSs = sessionStorage.getItem('v2_view') || sessionStorage.getItem('v2-view') || null;
      const lsKeys = Object.keys(localStorage).filter(k => /view|mode/i.test(k));
      out.lsViewKeys = lsKeys.map(k => k + '=' + localStorage.getItem(k));
      const anyView = [...document.querySelectorAll('[data-view]')].map(e => e.tagName + '.' + e.className.split(' ')[0] + '=' + e.getAttribute('data-view'));
      out.anyDataView = anyView.slice(0, 10);
      const listVisible = [...pane.querySelectorAll('.v2-card')].filter(c => c.getBoundingClientRect().height > 0).length;
      out.cardsVisibleAfterList = listVisible;
    }
    return out;
  })()`);
  console.log(JSON.stringify(r, null, 1));
  await b.chrome.close();
})().catch((e) => { console.error('FATAL', e); process.exit(1); });
