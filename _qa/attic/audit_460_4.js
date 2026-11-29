// #460-4 验收：全站字号 >=12px 审计（桌面+移动，全 pane 激活扫描）
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

(async () => {
  const out = {};
  for (const vp of [{ width: 1440, height: 900 }, { viewport: { width: 430, height: 932, mobile: true } }]) {
    const b = await cdp.open(BASE, vp);
    const r = await b.page.eval(`(async () => {
      const S = ms => new Promise(s => setTimeout(s, ms));
      const res = { panes: {} };
      // 依次激活每个一级 pane，统计可见文本元素的最小字号
      const segs = [...document.querySelectorAll('.v2-seg-btn[data-pane]')];
      for (const seg of segs) {
        const key = seg.getAttribute('data-pane');
        seg.click();
        await S(500);
        const pane = document.querySelector('.v2-pane[data-pane="' + key + '"]');
        if (!pane) continue;
        const small = [];
        let minFs = 99, total = 0;
        pane.querySelectorAll('*').forEach(e => {
          const txt = (e.textContent || '').trim();
          if (!txt) return;
          // 只统计叶子文本节点元素
          const hasTextChild = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
          if (!hasTextChild) return;
          const fs = parseFloat(getComputedStyle(e).fontSize);
          total++;
          if (fs < minFs) minFs = fs;
          if (fs < 12) {
            const k = e.tagName.toLowerCase() + '.' + ((e.className || '').toString().split(' ')[0] || '');
            small.push(k + '@' + fs);
          }
        });
        // 折叠项也要算（archive fold）
        res.panes[key] = { total, minFs, smallCount: small.length, smallSample: [...new Set(small)].slice(0, 8) };
      }
      // 展开 archive 折叠后再测一次
      const segA = document.querySelector('.v2-seg-btn[data-pane="archive"]');
      if (segA) {
        segA.click();
        await S(500);
        const det = document.querySelector('.v2-pane[data-pane="archive"] details.v2-fold');
        if (det && !det.open) det.querySelector('summary').click();
        await S(500);
        const pane = document.querySelector('.v2-pane[data-pane="archive"]');
        const small = [];
        pane.querySelectorAll('.v2-fold-item, .v2-fold-item *').forEach(e => {
          const txt = (e.textContent || '').trim();
          if (!txt) return;
          const hasTextChild = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
          if (!hasTextChild) return;
          const fs = parseFloat(getComputedStyle(e).fontSize);
          if (fs < 12) {
            const k = e.tagName.toLowerCase() + '.' + ((e.className || '').toString().split(' ')[0] || '');
            small.push(k + '@' + fs);
          }
        });
        res.archiveFoldExpanded = { smallCount: small.length, smallSample: [...new Set(small)].slice(0, 8) };
      }
      return res;
    })()`);
    out[vp.viewport ? 'mobile430' : 'desktop'] = r;
    await b.chrome.close();
  }
  // 汇总
  let allOk = true;
  for (const vp of ['desktop', 'mobile430']) {
    for (const [pane, d] of Object.entries(out[vp].panes || {})) {
      if (d.smallCount > 0) allOk = false;
      console.log(`${vp} ${pane}: total=${d.total} min=${d.minFs} small=${d.smallCount} ${d.smallSample.join(',')}`);
    }
    if (out[vp].archiveFoldExpanded && out[vp].archiveFoldExpanded.smallCount > 0) {
      allOk = false;
      console.log(`${vp} archiveFoldExpanded small=${out[vp].archiveFoldExpanded.smallCount} ${out[vp].archiveFoldExpanded.smallSample.join(',')}`);
    }
  }
  console.log(allOk ? 'FONT_AUDIT_PASS' : 'FONT_AUDIT_FAIL');
  process.exit(allOk ? 0 : 1);
})().catch((e) => { console.error('FATAL', e); process.exit(1); });
