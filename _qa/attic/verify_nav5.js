// verify_nav5.js — P2-1a 主导航 7→5 验证
//
// 场景：
//   S1 主导航按钮 5 个（今日/分类/归档/推荐榜/DIY），stats/more 不在其中
//   S2 pane 容器仍 7 个（结构保留，只降级入口）
//   S3 深链 #pane=stats 可激活（不再依赖按钮）
//   S4 深链 #pane=more 可激活
//   S5 抽屉点「工具与签到」能切到 more（且不弹「入口缺失」错误）
//   S6 抽屉点「站点统计」能切到 stats
//   S7 430px：5 个按钮不溢出
//   S8 切回分类浏览仍正常（cats 未受影响）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function J(page, expr) { const r = await page.eval(expr); return (r && r.__exc) ? { __exc: r.__exc } : r; }

(async () => {
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9980 + (process.pid % 15), profile: '/tmp/_vn5_' + Date.now(),
      viewport: { width: 1440, height: 900 }, settleMs: 3200,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await wait(600);

    // S1 + S2
    const s1 = await J(page, `(function(){
      var btns=[].map.call(document.querySelectorAll('.v2-seg-btn'),function(b){return b.getAttribute('data-pane')});
      var panes=[].map.call(document.querySelectorAll('.v2-pane[data-pane]'),function(p){return p.getAttribute('data-pane')});
      return {btns:btns, btnCount:btns.length, panes:panes, paneCount:panes.length};
    })()`);
    rec('S1', '主导航 5 个按钮，且不含 stats/more',
      s1.btnCount === 5 && s1.btns.indexOf('stats') < 0 && s1.btns.indexOf('more') < 0,
      JSON.stringify(s1.btns));
    rec('S2', 'pane 容器仍 7 个（结构保留，只降级入口）',
      s1.paneCount === 7 && s1.panes.indexOf('stats') >= 0 && s1.panes.indexOf('more') >= 0,
      JSON.stringify(s1.panes));

    // S3 深链 stats
    const s3 = await J(page, `(async function(){
      location.hash='#pane=stats';
      window.dispatchEvent(new HashChangeEvent('hashchange'));
      await new Promise(function(r){setTimeout(r,700)});
      var on=document.querySelector('.v2-pane[data-pane].is-on');
      return {active: on?on.getAttribute('data-pane'):null, hash: location.hash,
        textLen: (document.querySelector('.v2-pane[data-pane="stats"]').innerText||'').length};
    })()`);
    rec('S3', '深链 #pane=stats 可激活（不依赖按钮）', s3.active === 'stats', JSON.stringify(s3));

    // S4 深链 more
    const s4 = await J(page, `(async function(){
      location.hash='#pane=more';
      window.dispatchEvent(new HashChangeEvent('hashchange'));
      await new Promise(function(r){setTimeout(r,900)});
      var on=document.querySelector('.v2-pane[data-pane].is-on');
      var mp=document.querySelector('.v2-pane[data-pane="more"]');
      return {active: on?on.getAttribute('data-pane'):null, moreText:(mp.innerText||'').length};
    })()`);
    rec('S4', '深链 #pane=more 可激活（含懒挂载）', s4.active === 'more', JSON.stringify(s4));

    // S5 + S6 抽屉入口
    const s5 = await J(page, `(async function(){
      function openDrawer(){
        var db=document.getElementById('v2drawerbtn')||document.querySelector('[data-v2-drawer-btn],#v2-drawer-btn');
        if(db){ db.click(); return true; }
        return false;
      }
      function clickPane(p){
        var r=document.querySelector('[data-v2-drawer-pane="'+p+'"]');
        if(!r) return false;
        r.click();
        return true;
      }
      var opened=openDrawer();
      await new Promise(function(r){setTimeout(r,500)});
      var out={opened:opened};
      // 工具与签到
      out.clickedMore=clickPane('more');
      await new Promise(function(r){setTimeout(r,800)});
      var on1=document.querySelector('.v2-pane[data-pane].is-on');
      out.afterMore=on1?on1.getAttribute('data-pane'):null;
      // 站点统计
      out.clickedStats=clickPane('stats');
      await new Promise(function(r){setTimeout(r,700)});
      var on2=document.querySelector('.v2-pane[data-pane].is-on');
      out.afterStats=on2?on2.getAttribute('data-pane'):null;
      // 是否有错误 toast（notify error）
      var errs=[].map.call(document.querySelectorAll('.v2-toast,.v2-notify'),function(x){return (x.textContent||'').trim()});
      out.errToasts=errs.filter(function(t){return /缺失|错误/.test(t)});
      return out;
    })()`);
    rec('S5', '抽屉点「工具与签到」可切到 more 且无「入口缺失」错误',
      s5.afterMore === 'more' && (s5.errToasts || []).length === 0, JSON.stringify(s5));
    rec('S6', '抽屉点「站点统计」可切到 stats', s5.afterStats === 'stats', JSON.stringify(s5));

    // S8 切回分类
    const s8 = await J(page, `(async function(){
      var b=document.querySelector('.v2-seg-btn[data-pane="cats"]');
      if(!b) return {err:'no-btn'};
      b.click();
      await new Promise(function(r){setTimeout(r,700)});
      var on=document.querySelector('.v2-pane[data-pane].is-on');
      return {active: on?on.getAttribute('data-pane'):null,
        cards: document.querySelectorAll('.v2-pane[data-pane="cats"] .v2-card').length,
        topics: document.querySelectorAll('.v2-topic-card').length};
    })()`);
    rec('S8', '切回分类浏览正常（卡片与专题入口都在）',
      s8.active === 'cats' && s8.cards > 100 && s8.topics === 6, JSON.stringify(s8));

    // S7 430px
    await page.cdp('Emulation.setDeviceMetricsOverride', {
      width: 430, height: 932, deviceScaleFactor: 3, mobile: true,
    });
    await wait(700);
    const s7 = await J(page, `(function(){
      var seg=document.querySelector('.v2-seg');
      var de=document.documentElement;
      var btns=document.querySelectorAll('.v2-seg-btn');
      var last=btns[btns.length-1];
      return {
        docOverflow: de.scrollWidth-de.clientWidth,
        segScrollW: seg?seg.scrollWidth:-1, segClientW: seg?seg.clientWidth:-1,
        btnCount: btns.length,
        lastRight: last?Math.round(last.getBoundingClientRect().right):-1,
        vw: de.clientWidth
      };
    })()`);
    rec('S7', '430px：5 个按钮在一条滚动条内、无整页横向溢出',
      s7.docOverflow <= 0 && s7.btnCount === 5 && s7.segScrollW > 0,
      JSON.stringify(s7));

    const pass = results.filter((r) => r.pass).length;
    require('fs').writeFileSync(__dirname + '/verify_nav5_report.json',
      JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results }, null, 2));
    console.log('VERIFY-NAV5 TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
  } catch (e) {
    console.log('EXCEPTION: ' + (e && e.stack || e));
  } finally {
    if (t) { try { await t.chrome.close(); } catch (e2) {} }
  }
})();
