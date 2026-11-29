const cdp = require('./cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
(async () => {
  const t = await cdp.open(ORIGIN + '/web/index.html', {
    port: 9896, profile: '/tmp/_probeT2_' + Date.now(),
    viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 1500 });
  const page = t.page;
  await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
  await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){} })()`);
  // 复刻 diag：goto 1200 + 设主题 + 300ms
  await page.goto(ORIGIN + '/web/server-diy/nodes-comparison-report.html', 1200);
  await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){}
    document.documentElement.setAttribute('data-theme','dark'); })()`);
  await new Promise(r => setTimeout(r, 300));
  const d = await page.eval(`(function(){
    var out = [];
    var all = document.querySelectorAll('*');
    for (var i = 0; i < all.length; i++) {
      var el = all[i], cs = getComputedStyle(el);
      var fs2 = parseFloat(cs.fontSize) || 0;
      var hasT = false;
      for (var n = 0; n < el.childNodes.length; n++)
        if (el.childNodes[n].nodeType === 3 && el.childNodes[n].textContent.trim()) hasT = true;
      if (hasT && fs2 > 0 && fs2 < 12) {
        out.push({ tag: el.tagName, cls: (el.className||'').toString().slice(0,24), fs: fs2,
          txt: (el.textContent||'').trim().slice(0,20),
          parentFs: el.parentElement ? parseFloat(getComputedStyle(el.parentElement).fontSize) : -1,
          inline: (el.getAttribute('style')||'').slice(0,70) });
        if (out.length >= 8) break;
      }
    }
    return { n: out.length, sample: out };
  })()`);
  console.log(JSON.stringify(d, null, 1));
  await t.chrome.close();
})().catch(e => { console.log('FATAL', e.message); process.exit(1); });
