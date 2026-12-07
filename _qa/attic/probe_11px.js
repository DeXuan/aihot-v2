const cdp = require('./cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
(async () => {
  const t = await cdp.open(ORIGIN + '/web/server-diy/nodes-comparison-report.html', {
    port: 9895, profile: '/tmp/_probe11_' + Date.now(),
    viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 2000 });
  const page = t.page;
  await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){}
    document.documentElement.setAttribute('data-theme','dark'); })()`);
  await new Promise(r => setTimeout(r, 500));
  const d = await page.eval(`(function(){
    var out = [];
    var all = document.querySelectorAll('body *');
    for (var i = 0; i < all.length; i++) {
      var el = all[i], cs = getComputedStyle(el);
      var fs = parseFloat(cs.fontSize) || 0;
      var hasT = false;
      for (var n = 0; n < el.childNodes.length; n++)
        if (el.childNodes[n].nodeType === 3 && el.childNodes[n].textContent.trim()) hasT = true;
      if (hasT && fs > 0 && fs < 12) {
        out.push({ tag: el.tagName, cls: (el.className||'').toString().slice(0,30),
          fs: fs, inline: (el.getAttribute('style')||'').slice(0,90),
          html: el.outerHTML.slice(0, 110) });
        if (out.length >= 6) break;
      }
    }
    return out;
  })()`);
  d.forEach(x => console.log(JSON.stringify(x)));
  await t.chrome.close();
})().catch(e => { console.log('FATAL', e.message); process.exit(1); });
