// #460-7 侦察：子页主题切换入口现状（明暗三态 + 风格入口）
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://恭喜发财888.cn:9006/web/index.html';
const S = ms => new Promise(s => setTimeout(s, ms));

(async () => {
  const { chrome, page } = await cdp.open(BASE, { viewport: { width: 430, height: 932, mobile: true } });
  await S(2500);
  // 抽一个文章页链接
  const href = await page.eval(`(function(){ var a=document.querySelector('.v2-pane[data-pane].is-on a[href$=".html"]'); return a ? a.getAttribute('href') : null; })()`);
  console.log('sample subpage:', href);
  if (href) {
    const url = new URL(href, BASE).href;
    await page.goto(url, 2500);
    await S(1200);
    const r = await page.eval(`(function(){
      function vis(sel){ var el=document.querySelector(sel); if(!el) return null; var cs=getComputedStyle(el); var r=el.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height), display: cs.display, visibility: cs.visibility }; }
      return {
        url: location.pathname,
        hasThemeMarker: document.documentElement.outerHTML.indexOf('<!--v2themelayer-->') >= 0 || (document.querySelector('script') && document.querySelector('script').textContent.indexOf('v2theme') >= 0),
        dataTheme: document.documentElement.getAttribute('data-theme'),
        dataThemeMode: document.documentElement.getAttribute('data-theme-mode'),
        dataStyle: document.documentElement.getAttribute('data-style'),
        themeFab: vis('#v2-theme-fab'),
        styleFab: vis('#v2-style-fab'),
        homeFab: vis('#v2-home-fab'),
        topbar: vis('.v2-topbar'),
        topbarStyle: vis('.v2-topbar-style'),
        fabCount: document.querySelectorAll('[id^="v2-"][id$="-fab"]').length,
        fabIds: [].slice.call(document.querySelectorAll('[id^="v2-"]')).map(function(e){return e.id;}).slice(0,10)
      };
    })()`);
    console.log('SUBPAGE:', JSON.stringify(r, null, 1));
  }
  // bookmarks 页
  await page.goto(new URL('bookmarks.html', BASE).href, 2500);
  await S(1200);
  const rb = await page.eval(`(function(){
    function vis(sel){ var el=document.querySelector(sel); if(!el) return null; var cs=getComputedStyle(el); var r=el.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height), display: cs.display }; }
    return {
      url: location.pathname,
      dataTheme: document.documentElement.getAttribute('data-theme'),
      themeFab: vis('#v2-theme-fab'),
      styleFab: vis('#v2-style-fab'),
      homeFab: vis('#v2-home-fab'),
      topbar: vis('.v2-topbar'),
      topbarStyle: vis('.v2-topbar-style'),
      fabIds: [].slice.call(document.querySelectorAll('[id^="v2-"]')).map(function(e){return e.id;}).slice(0,12)
    };
  })()`);
  console.log('BOOKMARKS:', JSON.stringify(rb, null, 1));
  await chrome.close();
})().catch(e => { console.error('FATAL', e.stack || e.message); process.exit(1); });
