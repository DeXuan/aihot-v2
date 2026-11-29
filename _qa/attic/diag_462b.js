// 深查：折叠941项与60完整卡是否重复 + html data-view CSS 是否生效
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
    const cards = [...pane.querySelectorAll('.v2-card')];
    const cardLinks = cards.map(c => { const a = c.querySelector('a[href]'); return a ? a.getAttribute('href') : null; }).filter(Boolean);
    const det = pane.querySelector('details.v2-fold');
    const foldLinks = [...det.querySelectorAll('.v2-fold-item a')].map(a => a.getAttribute('href')).filter(Boolean);
    const cardSet = new Set(cardLinks);
    const dup = foldLinks.filter(h => cardSet.has(h));
    out.cardCount = cardLinks.length;
    out.foldCount = foldLinks.length;
    out.dupInFold = dup.length;
    out.dupSample = dup.slice(0, 5);
    // 归档总数口径
    const cnt = pane.querySelector('.v2-cat-cnt');
    out.cntText = cnt && cnt.textContent;
    // 切 list 后 CSS 是否真生效（html data-view + 计算样式变化）
    const firstCard = cards[0];
    const before = getComputedStyle(firstCard);
    const beforeDir = before.flexDirection;
    const beforeW = firstCard.getBoundingClientRect().width;
    const listBtn = pane.querySelector('.v2-mode-btn[data-mode="list"]');
    listBtn.click();
    await S(400);
    out.htmlDataView = document.documentElement.getAttribute('data-view');
    const after = getComputedStyle(firstCard);
    out.before = { flexDir: beforeDir, w: Math.round(beforeW), gridCols: before.gridTemplateColumns };
    out.after = { flexDir: after.flexDirection, w: Math.round(firstCard.getBoundingClientRect().width), gridCols: after.gridTemplateColumns };
    // 找控制 data-view 的 CSS 规则
    const rules = [];
    for (const ss of document.styleSheets) {
      let rs; try { rs = ss.cssRules; } catch (e) { continue; }
      for (const rule of rs) {
        if (rule.selectorText && /data-view/.test(rule.selectorText)) rules.push(rule.selectorText + ' { ' + rule.style.cssText.slice(0, 120) + ' }');
      }
    }
    out.viewRules = rules.slice(0, 8);
    return out;
  })()`);
  console.log(JSON.stringify(r, null, 1));
  await b.chrome.close();
})().catch((e) => { console.error('FATAL', e); process.exit(1); });
