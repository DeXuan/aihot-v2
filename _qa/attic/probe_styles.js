const cdp = require('./cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
(async () => {
  const t = await cdp.open(ORIGIN + '/web/section-ai-tools.html', {
    port: 9891, profile: '/tmp/_probe_' + Date.now(),
    viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 1200 });
  const page = t.page;
  await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){}
    document.documentElement.setAttribute('data-theme','dark'); })()`);
  const d = await page.eval(`(function(){
    function info(sel, label){
      var el = document.querySelector(sel);
      if (!el) return label + ': NOT FOUND';
      var cs = getComputedStyle(el), r = el.getBoundingClientRect();
      return label + ': display=' + cs.display + ' padding=' + cs.padding + ' minH=' + cs.minHeight + ' rect=' + Math.round(r.width) + 'x' + Math.round(r.height) + ' lineH=' + cs.lineHeight + ' fontSize=' + cs.fontSize;
    }
    var out = [];
    out.push(info('.top a', 'top-a'));
    out.push(info('.nav a', 'nav-a'));
    out.push(info('.nav', 'nav-container'));
    return out.join('\\n');
  })()`);
  console.log('--- section-ai-tools ---\n' + d);
  await page.goto(ORIGIN + '/web/topic-ai-office.html', 1500);
  await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){}
    document.documentElement.setAttribute('data-theme','dark'); })()`);
  const d2 = await page.eval(`(function(){
    function info(sel, label){
      var el = document.querySelector(sel);
      if (!el) return label + ': NOT FOUND';
      var cs = getComputedStyle(el), r = el.getBoundingClientRect();
      return label + ': display=' + cs.display + ' padding=' + cs.padding + ' minH=' + cs.minHeight + ' rect=' + Math.round(r.width) + 'x' + Math.round(r.height);
    }
    return [info('.list li a', 'list-a'), info('.thread li a', 'thread-a'), info('.list li', 'list-li')].join('\\n');
  })()`);
  console.log('--- topic-ai-office ---\n' + d2);
  await page.goto(ORIGIN + '/web/ai-news-daily-20260925.html', 1500);
  await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){}
    document.documentElement.setAttribute('data-theme','dark'); })()`);
  const d3 = await page.eval(`(function(){
    function info(sel, label){
      var el = document.querySelector(sel);
      if (!el) return label + ': NOT FOUND';
      var cs = getComputedStyle(el), r = el.getBoundingClientRect();
      return label + ': display=' + cs.display + ' padding=' + cs.padding + ' rect=' + Math.round(r.width) + 'x' + Math.round(r.height);
    }
    return [info('.v2-related li a', 'v2related-a'), info('.v2-related li', 'v2related-li'), info('.pill', 'pill')].join('\\n');
  })()`);
  console.log('--- daily-20260925 ---\n' + d3);
  await t.chrome.close();
})().catch(e => { console.log('FATAL', e.message); process.exit(1); });
