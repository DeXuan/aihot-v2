// #460-7 诊断2：style fab 真实形态与样式缺失情况
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://恭喜发财888.cn:9006/web/index.html';
const S = ms => new Promise(s => setTimeout(s, ms));

(async () => {
  const { chrome, page } = await cdp.open(BASE, { viewport: { width: 430, height: 932, mobile: true } });
  await S(2500);
  await page.goto(new URL('ai-news-monthly-202610.html', BASE).href, 2500);
  await S(1500);
  const r = await page.eval(`(function(){
    var out = {};
    var byClass = document.querySelectorAll('.v2-style-fab');
    var byId = document.getElementById('v2-style-fab');
    out.byClassCount = byClass.length;
    out.byIdExists = !!byId;
    if (byClass.length) {
      var el = byClass[0];
      var cs = getComputedStyle(el);
      var rect = el.getBoundingClientRect();
      out.el = {
        id: el.id || '(none)',
        className: el.className,
        text: el.textContent,
        inlineDisplay: el.style.display,
        position: cs.position, bottom: cs.bottom, right: cs.right,
        display: cs.display, w: Math.round(rect.width), h: Math.round(rect.height),
        top: Math.round(rect.top), left: Math.round(rect.left),
        inViewport: rect.top >= 0 && rect.bottom <= (window.innerHeight || 932),
        zIndex: cs.zIndex, visibility: cs.visibility
      };
    }
    // 对照：theme-fab / home-fab
    ['v2-theme-fab', 'v2-home-fab'].forEach(function(id){
      var e = document.getElementById(id);
      if (!e) { out[id] = null; return; }
      var cs2 = getComputedStyle(e); var r2 = e.getBoundingClientRect();
      out[id] = { position: cs2.position, bottom: cs2.bottom, right: cs2.right,
                  display: cs2.display, w: Math.round(r2.width), h: Math.round(r2.height),
                  top: Math.round(r2.top) };
    });
    out.docH = document.documentElement.scrollHeight;
    out.viewH = window.innerHeight;
    return out;
  })()`);
  console.log(JSON.stringify(r, null, 1));
  await chrome.close();
})().catch(e => { console.error('FATAL', e.stack || e.message); process.exit(1); });
