const cdp = require('./cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
(async () => {
  const t = await cdp.open(ORIGIN + '/web/index.html', {
    port: 9892, profile: '/tmp/_probeT_' + Date.now(),
    viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 1000 });
  const page = t.page;
  await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
  await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){} })()`);
  for (const wait of [0, 300, 1200]) {
    await page.goto(ORIGIN + '/web/ai-news-daily-20260925.html', 1500);
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){}
      document.documentElement.setAttribute('data-theme','dark'); })()`);
    if (wait > 0) await new Promise(r => setTimeout(r, wait));
    const d = await page.eval(`(function(){
      var els = document.querySelectorAll('.v2-related li a');
      var out = [];
      for (var i = 0; i < Math.min(els.length, 4); i++) {
        var r = els[i].getBoundingClientRect();
        out.push(Math.round(r.width) + 'x' + Math.round(r.height));
      }
      var nav = document.querySelector('.v2-related');
      return 'nav存在=' + !!nav + ' A数=' + els.length + ' 尺寸=' + out.join(',');
    })()`);
    console.log('wait=' + wait + 'ms -> ' + d);
  }
  // 同时测 section 页 .nav a 时序
  for (const wait of [0, 300]) {
    await page.goto(ORIGIN + '/web/section-ai-tools.html', 1500);
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){}
      document.documentElement.setAttribute('data-theme','dark'); })()`);
    if (wait > 0) await new Promise(r => setTimeout(r, wait));
    const d = await page.eval(`(function(){
      var els = document.querySelectorAll('.nav a');
      var out = [];
      for (var i = 0; i < Math.min(els.length, 3); i++) {
        var r = els[i].getBoundingClientRect();
        out.push(Math.round(r.width) + 'x' + Math.round(r.height));
      }
      return 'navA数=' + els.length + ' 尺寸=' + out.join(',');
    })()`);
    console.log('section wait=' + wait + 'ms -> ' + d);
  }
  await t.chrome.close();
})().catch(e => { console.log('FATAL', e.message); process.exit(1); });
