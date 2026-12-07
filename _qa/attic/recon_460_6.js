// #460-6 抽屉热区测量：所有可点击元素高度 + 命中测试
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://恭喜发财888.cn:9006/web/index.html';
const S = ms => new Promise(s => setTimeout(s, ms));

(async () => {
  console.log('STEP open');
  const { chrome, page } = await cdp.open(BASE, { viewport: { width: 430, height: 932, mobile: true } });
  await S(2500);
  console.log('STEP click-toggle');
  const clicked = await page.eval(`(function(){ var t=document.getElementById('v2navtoggle'); if(!t) return 'no-toggle'; t.click(); return 'clicked'; })()`);
  console.log('  clicked=' + clicked);
  await S(900);
  console.log('STEP measure');
  const r = await page.eval(`(function(){
    var dr = document.getElementById('v2navdrawer');
    if (!dr) return { err: 'no drawer' };
    // 抽屉滚到顶，保证首批行在视口内
    dr.scrollTop = 0;
    var drCs = getComputedStyle(dr);
    var drInfo = {
      hidden: dr.hidden,
      pos: drCs.position,
      overflowY: drCs.overflowY,
      scrollH: dr.scrollHeight, clientH: dr.clientHeight,
      transform: drCs.transform, visibility: drCs.visibility, display: drCs.display
    };
    var items = [].slice.call(dr.querySelectorAll('a[href], button')).filter(function(el){
      return el.checkVisibility ? el.checkVisibility() : true;
    });
    var rows = items.map(function(el){
      var r = el.getBoundingClientRect();
      var cs = getComputedStyle(el);
      var row = {
        tag: el.tagName,
        cls: (el.className || '').toString().slice(0, 46),
        text: (el.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 16),
        h: Math.round(r.height*10)/10,
        w: Math.round(r.width*10)/10,
        top: Math.round(r.top),
        fs: cs.fontSize, lh: cs.lineHeight,
        pad: cs.paddingTop + '/' + cs.paddingBottom,
        minH: cs.minHeight, disp: cs.display, pos: cs.position
      };
      return row;
    });
    var small = rows.filter(function(x){ return x.h < 44; });
    return {
      drInfo: drInfo,
      total: rows.length,
      smallCount: small.length,
      minH: rows.length ? Math.min.apply(null, rows.map(function(x){return x.h;})) : -1,
      heights: rows.map(function(x){return x.h;}).sort(function(a,b){return a-b;}).slice(0, 14),
      belowFold: rows.filter(function(x){ return x.top > 932; }).length,
      small: small
    };
  })()`);
  console.log(JSON.stringify(r, null, 1));
  await chrome.close();
  console.log('DONE');
})().catch(e => { console.error('FATAL', e.stack || e.message); process.exit(1); });
