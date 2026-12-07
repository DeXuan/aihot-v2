// #460-6 验收：抽屉内所有可点击元素热区 ≥44px + 抽屉仍可正常开关
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://恭喜发财888.cn:9006/web/index.html';
const S = ms => new Promise(s => setTimeout(s, ms));

(async () => {
  const out = { checks: [] };
  const ok = (name, cond, detail) => out.checks.push({ name, pass: !!cond, detail: detail === undefined ? '' : String(detail) });

  // ---- 430px 移动端：抽屉内全部链接/按钮 ≥44px ----
  {
    const b = await cdp.open(BASE, { viewport: { width: 430, height: 932, mobile: true } });
    await S(2500);
    const opened = await b.page.eval(`(function(){ var t=document.getElementById('v2navtoggle'); var dr=document.getElementById('v2navdrawer'); if(!t||!dr) return {err:'no-toggle-or-drawer'}; var before=dr.hidden; t.click(); return {before:before}; })()`);
    await S(900);
    const r = await b.page.eval(`(function(){
      var dr = document.getElementById('v2navdrawer');
      if (!dr || dr.hidden) return { err: 'drawer not open' };
      dr.scrollTop = 0;
      var items = [].slice.call(dr.querySelectorAll('a[href], button')).filter(function(el){
        return el.checkVisibility ? el.checkVisibility() : true;
      });
      var rows = items.map(function(el){
        var r = el.getBoundingClientRect();
        return { tag: el.tagName, cls: (el.className||'').toString().slice(0,40),
                 text: (el.textContent||'').trim().replace(/\\s+/g,' ').slice(0,14),
                 h: Math.round(r.height*10)/10, w: Math.round(r.width*10)/10 };
      });
      var small = rows.filter(function(x){ return x.h < 44; });
      var narrow = rows.filter(function(x){ return x.w < 44; });
      return { total: rows.length, smallCount: small.length, narrowCount: narrow.length,
               minH: rows.length ? Math.min.apply(null, rows.map(function(x){return x.h;})) : -1,
               small: small.slice(0,20), narrow: narrow.slice(0,20) };
    })()`);
    ok('抽屉内全部可点击元素高度 ≥44px', r && r.smallCount === 0 && r.total > 0, JSON.stringify(r));
    // 抽屉仍可关闭
    const closed = await b.page.eval(`(function(){ var t=document.getElementById('v2navtoggle'); var dr=document.getElementById('v2navdrawer'); t.click(); return {after: dr.hidden}; })()`);
    await S(600);
    ok('抽屉仍可正常关闭', closed && closed.after === true, JSON.stringify(closed));
    await b.chrome.close();
  }

  // ---- 桌面 1440px：侧栏导航同样达标（同一 CSS 规则） ----
  {
    const b = await cdp.open(BASE, { viewport: { width: 1440, height: 900 } });
    await S(2500);
    const r = await b.page.eval(`(function(){
      var side = document.querySelector('.v2-side');
      if (!side) return { err: 'no side' };
      var items = [].slice.call(side.querySelectorAll('a[href], button')).filter(function(el){
        return el.checkVisibility ? el.checkVisibility() : true;
      });
      var rows = items.map(function(el){
        var r = el.getBoundingClientRect();
        return { cls: (el.className||'').toString().slice(0,30), h: Math.round(r.height*10)/10 };
      });
      var small = rows.filter(function(x){ return x.h < 44; });
      return { total: rows.length, smallCount: small.length,
               minH: rows.length ? Math.min.apply(null, rows.map(function(x){return x.h;})) : -1,
               small: small.slice(0,10) };
    })()`);
    ok('桌面侧栏导航链接 ≥44px', r && r.smallCount === 0 && r.total > 0, JSON.stringify(r));
    await b.chrome.close();
  }

  out.pass = out.checks.every(c => c.pass);
  console.log(JSON.stringify(out, null, 1));
  process.exit(out.pass ? 0 : 2);
})().catch(e => { console.error('FATAL', e.stack || e.message); process.exit(1); });
