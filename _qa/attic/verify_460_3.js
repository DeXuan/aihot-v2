// #460-3 验收：archive pane 浏览器功能级验证
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

(async () => {
  const b = await cdp.open(BASE, { width: 1440, height: 900 });
  const r = await b.page.eval(`(async () => {
    const S = ms => new Promise(s => setTimeout(s, ms));
    const out = { checks: [] };
    const ok = (name, cond, detail) => out.checks.push({ name, pass: !!cond, detail });
    // 激活 archive pane
    const seg = document.querySelector('.v2-seg-btn[data-pane="archive"]');
    ok('archive seg 存在', !!seg);
    seg.click();
    await S(1000);
    const pane = document.querySelector('.v2-pane[data-pane="archive"]');
    ok('pane is-on', pane.classList.contains('is-on'));
    const cards = pane.querySelectorAll('.v2-card');
    ok('完整卡=60', cards.length === 60, 'cards=' + cards.length);
    const visible = [...cards].filter(c => { const rc = c.getBoundingClientRect(); return rc.width > 0; });
    ok('完整卡可见', visible.length === 60, 'visible=' + visible.length);
    // 计数标签（动态口径：总数 = 完整卡 + 折叠项；内容每日增长，禁硬编码）
    const det0 = pane.querySelector('details.v2-fold');
    const foldTotal0 = det0 ? det0.querySelectorAll('.v2-fold-item').length : 0;
    const cnt = pane.querySelector('.v2-cat-cnt');
    const cntNum = cnt ? parseInt((cnt.textContent.match(/(\\d+)\\s*篇/) || [])[1], 10) : 0;
    ok('计数标签 = 完整卡 + 折叠项', cntNum === cards.length + foldTotal0, 'cnt=' + cntNum + ' cards=' + cards.length + ' fold=' + foldTotal0 + ' text=' + (cnt && cnt.textContent.trim()));
    // 文案不再承诺日报/周报
    const intro = pane.querySelector('.v2-intro');
    ok('intro 存在且无谎言文案', intro && !/继续归档在下面/.test(intro.textContent) && /全站内容/.test(intro.textContent), intro && intro.textContent.slice(0, 40));
    // 折叠 details
    const det = pane.querySelector('details.v2-fold');
    ok('折叠块存在', !!det);
    if (det) {
      const foldItems = det.querySelectorAll('.v2-fold-item').length;
      const sumNum = parseInt((det.querySelector('summary').textContent.match(/(\\d+)/) || [])[1], 10);
      ok('折叠摘要数 = 折叠项实际数', sumNum === foldItems, 'sum=' + sumNum + ' items=' + foldItems + ' text=' + det.querySelector('summary').textContent.trim());
      // rect 对 closed details 子树仍返回布局盒，必须用 checkVisibility
      const itemsBefore = [...det.querySelectorAll('.v2-fold-item')].filter(li => li.checkVisibility()).length;
      ok('折叠项初始隐藏', itemsBefore === 0 && det.open === false, 'visibleBefore=' + itemsBefore + ' open=' + det.open);
      det.querySelector('summary').click();
      await S(600);
      const itemsAfter = [...det.querySelectorAll('.v2-fold-item')].filter(li => li.checkVisibility()).length;
      ok('展开后折叠项可见', itemsAfter === foldItems, 'visibleAfter=' + itemsAfter + '/' + foldItems);
      // 折叠项链接可点（抽第一个）
      const firstA = det.querySelector('.v2-fold-item a');
      ok('折叠项链接有效', firstA && firstA.getAttribute('href'), firstA && firstA.getAttribute('href'));
      // 卡片链接全部有效
      const badLinks = [...cards].filter(c => { const a = c.querySelector('a[href]'); return !a || !a.getAttribute('href'); }).length;
      ok('60 卡链接齐全', badLinks === 0, 'bad=' + badLinks);
    }
    // 列表模式切换（契约在 html[data-view]，实测 CSS 生效：卡宽变大）
    const listBtn = pane.querySelector('.v2-mode-btn[data-mode="list"]');
    if (listBtn) {
      const firstCard = pane.querySelector('.v2-card');
      const wBefore = firstCard ? firstCard.getBoundingClientRect().width : 0;
      listBtn.click();
      await S(400);
      const wAfter = firstCard ? firstCard.getBoundingClientRect().width : 0;
      const dv = document.documentElement.getAttribute('data-view');
      ok('列表模式可切', dv === 'list' && wAfter > wBefore, 'view=' + dv + ' w:' + Math.round(wBefore) + '->' + Math.round(wAfter));
      // 还原网格态，避免影响后续检查
      const gridBtn = pane.querySelector('.v2-mode-btn[data-mode="grid"]');
      if (gridBtn) { gridBtn.click(); await S(300); }
    }
    out.pass = out.checks.every(c => c.pass);
    return out;
  })()`);
  console.log(JSON.stringify(r, null, 1));
  await b.chrome.close();
  process.exit(r.pass ? 0 : 1);
})().catch((e) => { console.error('FATAL', e); process.exit(1); });
