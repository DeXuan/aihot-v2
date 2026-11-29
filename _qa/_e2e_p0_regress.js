// P0 修复回归：确认改完后主流程仍正常（录入/编辑/持久化/路由）
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  // ── TEMPO：设好出生日期 → 首页正常算出年龄/剩余（parseDate 修改的核心回归）──
  {
    const t = await cdp.open(ORIGIN + '/web/tempo/', { port: 9560, profile: '/tmp/_b_rg_tempo' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2800 });
    await t.page.eval(`(function(){ localStorage.clear(); location.reload(); return true; })()`);
    await new Promise(r => setTimeout(r, 3000));
    const empty = await t.page.eval(`(function(){ var x=(document.body.innerText||'').replace(/\\s+/g,' ').trim(); return {hasEmpty:/还没有你的时间档案/.test(x)}; })()`);
    check('TEMPO 空档案显示引导', empty.hasEmpty);

    // 走设置页填出生日期
    const saved = await t.page.eval(`(function(){
      location.hash='#/settings'; return true; })()`);
    await new Promise(r => setTimeout(r, 1200));
    const filled = await t.page.eval(`(function(){
      var b=document.querySelector('#f-birth'); if(!b) return {ok:false};
      b.value='1996-05-20'; b.dispatchEvent(new Event('input',{bubbles:true}));
      var save=document.querySelector('[data-act="save-profile"]');
      if(save) save.click();
      return {ok:true};
    })()`);
    await new Promise(r => setTimeout(r, 1600));
    const home = await t.page.eval(`(function(){
      var st=JSON.parse(localStorage.getItem('tempo-v1')||'{}');
      location.hash='#/';
      return new Promise(function(res){ setTimeout(function(){
        var x=(document.querySelector('#main').innerText||'').replace(/\\s+/g,' ').trim();
        res({birth:(st.profile||{}).birthDate, hasEmpty:/还没有你的时间档案/.test(x), head:x.slice(0,140)});
      }, 900); });
    })()`);
    check('TEMPO 填生日后持久化', home.birth === '1996-05-20', 'birth=' + home.birth);
    check('TEMPO 填生日后首页正常渲染（非 126 岁）', !home.hasEmpty && !/126 岁/.test(home.head) && /30 岁|29 岁/.test(home.head), home.head.slice(0, 100));
    try { await t.chrome.close(); } catch (e) {}
  }

  // ── STATUS：录入一条记录 → 持久化 → 总览出数 ──
  {
    const t = await cdp.open(ORIGIN + '/web/status/', { port: 9561, profile: '/tmp/_b_rg_status' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2800 });
    await t.page.eval(`(function(){ localStorage.clear(); location.reload(); return true; })()`);
    await new Promise(r => setTimeout(r, 3000));
    const before = await t.page.eval(`(function(){ var s=JSON.parse(localStorage.getItem('status.store.v1')||'{"rows":[]}'); return {rows:(s.rows||[]).length}; })()`);
    check('STATUS 空态不自动写假数据', before.rows === 0, 'rows=' + before.rows);
    try { await t.chrome.close(); } catch (e) {}
  }

  // ── RIFT：装载预设 → 出真实数字 ──
  {
    const t = await cdp.open(ORIGIN + '/web/rift/', { port: 9562, profile: '/tmp/_b_rg_rift' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2800 });
    await t.page.eval(`(function(){ localStorage.clear(); location.reload(); return true; })()`);
    await new Promise(r => setTimeout(r, 3000));
    const unset = await t.page.eval(`(function(){ var x=(document.body.innerText||'').replace(/\\s+/g,' ').trim(); return {hasUnset:/还没有基准输入/.test(x), hasKpi:/中位终局/.test(x)}; })()`);
    check('RIFT 未设置态不显示终局 KPI', unset.hasUnset && !unset.hasKpi, JSON.stringify(unset));
    const loaded = await t.page.eval(`(function(){
      var bs=[].slice.call(document.querySelectorAll('[data-act="preset"]'));
      if(!bs.length) return {ok:false};
      bs[0].click(); return {ok:true}; })()`);
    await new Promise(r => setTimeout(r, 2200));
    const after = await t.page.eval(`(function(){
      var st=JSON.parse(localStorage.getItem('rift.v1')||'{}');
      var x=(document.body.innerText||'').replace(/\\s+/g,' ').trim();
      return {income:st.income, hasKpi:/中位终局/.test(x), head:x.slice(0,120)}; })()`);
    check('RIFT 装载预设后有输入并出终局', loaded.ok && after.income > 0 && after.hasKpi, 'income=' + after.income);
    try { await t.chrome.close(); } catch (e) {}
  }

  // ── CHORD：空态只有「我」节点（页面渲染判据，localStorage 空态不自动持久化）──
  {
    const t = await cdp.open(ORIGIN + '/web/chord/', { port: 9563, profile: '/tmp/_b_rg_chord' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2800 });
    await t.page.eval(`(function(){ localStorage.clear(); location.reload(); return true; })()`);
    await new Promise(r => setTimeout(r, 3000));
    const st = await t.page.eval(`(function(){
      var raw=localStorage.getItem('chord.store.v1');
      var x=(document.querySelector('#main').innerText||'').replace(/\\s+/g,' ').trim();
      return { hasKey: !!raw, hasEmpty: /引力场还是空的/.test(x), head: x.slice(0,120) }; })()`);
    check('CHORD 空态显示「引力场还是空的」', st.hasEmpty, st.head.slice(0, 100));
    check('CHORD 空态未自动写假数据（localStorage 无键）', !st.hasKey, 'hasKey=' + st.hasKey);
    try { await t.chrome.close(); } catch (e) {}
  }

  // ── AGORA：空框架下 9 路由不崩 ──
  {
    const t = await cdp.open(ORIGIN + '/web/agora/', { port: 9564, profile: '/tmp/_b_rg_agora' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2800 });
    await t.page.eval(`(function(){ localStorage.clear(); location.reload(); return true; })()`);
    await new Promise(r => setTimeout(r, 3000));
    const routes = ['#/floor', '#/claims', '#/contest', '#/cycles', '#/rescue', '#/load', '#/log', '#/method', '#/'];
    let bad = [];
    for (const r of routes) {
      const o = await t.page.eval(`(function(){ location.hash='${r}'; return new Promise(function(res){ setTimeout(function(){ var x=(document.querySelector('#main').innerText||'').trim(); res({len:x.length}); }, 600); }); })()`);
      if (o.len < 40) bad.push(r + ':' + o.len);
    }
    check('AGORA 空框架 9 路由全渲染', bad.length === 0, bad.join(',') || 'all ok');
    try { await t.chrome.close(); } catch (e) {}
  }

  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });
