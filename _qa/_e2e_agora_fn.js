// AGORA 功能回归：空态 → 载入示例框架 → 裁决正常；空态 → 新建论点 → 计算正常
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let fails = 0;
  function check(n, c, e) { console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  const t = await cdp.open(ORIGIN + '/web/agora/', { port: 9520, profile: '/tmp/_b_agora_fn' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3000 });
  await t.page.eval(`(function(){ try{ localStorage.clear(); }catch(e){} location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 3200));

  // A. 空态
  const a = await t.page.eval(`(function(){ var x=(document.querySelector('#main').innerText||'').replace(/\\s+/g,' ').trim(); return {head:x.slice(0,200), hasEmpty:/还没有任何论点/.test(x), has13:/13 条论点/.test(x), hasCta:/写下第一条论点/.test(x)}; })()`);
  check('A1 空态诚实（无 13 条论点）', a.hasEmpty && !a.has13, a.head.slice(0, 90));
  check('A2 空态首屏有 CTA', a.hasCta);

  // B. 载入示例框架
  const seedClick = await t.page.eval(`(function(){
    var els=[].slice.call(document.querySelectorAll('button'));
    for(var i=0;i<els.length;i++){ if((els[i].innerText||'').trim()==='载入示例框架'){ els[i].click(); return true; } }
    return false; })()`);
  await new Promise(r => setTimeout(r, 900));
  const seedModal = await t.page.eval(`(function(){ var w=document.querySelector('.modal-backdrop'); return {open:!!w, txt:(w?w.innerText:'').replace(/\\s+/g,' ').trim().slice(0,160)}; })()`);
  check('B1 载入示例框架打开选择框', seedClick && seedModal.open, seedModal.txt);

  const picked = await t.page.eval(`(function(){
    var bs=[].slice.call(document.querySelectorAll('.modal-backdrop [data-seed]'));
    if(!bs.length) return {ok:false};
    bs[0].click(); return {ok:true, n:bs.length}; })()`);
  await new Promise(r => setTimeout(r, 1600));
  const loaded = await t.page.eval(`(function(){ var x=(document.querySelector('#main').innerText||'').replace(/\\s+/g,' ').trim(); return {head:x.slice(0,150), hasArgs:/13 条论点/.test(x)||/条论点中/.test(x), hasEmpty:/还没有任何论点/.test(x)}; })()`);
  check('B2 选中示例后有真实论点', picked.ok && loaded.hasArgs && !loaded.hasEmpty, loaded.head.slice(0, 110));

  // C. 清空 → 首页 CTA 新建论点 → 裁决运转
  const cleared = await t.page.eval(`(function(){
    var st=JSON.parse(localStorage.getItem('agora.v1'));
    var n = st ? st.args.length : -1;
    return {n:n}; })()`);
  check('C1 示例已持久化（13 条）', cleared.n === 13, 'args=' + cleared.n);

  // 回到空框架，走真实新用户路径：空态 CTA → 写下第一条
  await t.page.eval(`(function(){
    localStorage.setItem('agora.v1', JSON.stringify({schema:1,frameworkKey:'blank',title:'',args:[],attacks:[],supports:[],log:[],note:'',updatedAt:Date.now()}));
    location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 3000));

  const addBtn = await t.page.eval(`(function(){
    var els=[].slice.call(document.querySelectorAll('button[data-act="new-claim"]'));
    if(els.length){ els[0].click(); return {ok:true, label:(els[0].innerText||'').trim()}; }
    return {ok:false}; })()`);
  await new Promise(r => setTimeout(r, 800));
  const modal2 = await t.page.eval(`(function(){ return !!document.querySelector('.modal-backdrop #m-text'); })()`);
  check('C2 空态 CTA 打开新论点弹窗', addBtn.ok && modal2, addBtn.label);

  const added = await t.page.eval(`(function(){
    var ta=document.querySelector('#m-text'); if(!ta) return {ok:false};
    ta.value='测试：只要足够投入，大多数技能都能练到很高水平。';
    ta.dispatchEvent(new Event('input',{bubbles:true}));
    document.querySelector('#m-save').click();
    return {ok:true}; })()`);
  await new Promise(r => setTimeout(r, 1500));
  const afterAdd = await t.page.eval(`(function(){
    var st=JSON.parse(localStorage.getItem('agora.v1')||'{}');
    var x=(document.querySelector('#main').innerText||'').replace(/\\s+/g,' ').trim();
    return {args:(st.args||[]).length, hasEmpty:/还没有任何论点/.test(x), head:x.slice(0,120)}; })()`);
  check('C3 新建论点后框架有 1 条', added.ok && afterAdd.args === 1, 'args=' + afterAdd.args);
  check('C4 脱离空态进入议事厅', !afterAdd.hasEmpty, afterAdd.head.slice(0, 100));

  // D. 回到空态：清空
  const cleared2 = await t.page.eval(`(function(){
    localStorage.setItem('agora.v1', JSON.stringify({schema:1,frameworkKey:'blank',title:'',args:[],attacks:[],supports:[],log:[],note:'',updatedAt:Date.now()}));
    location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 3000));
  const backEmpty = await t.page.eval(`(function(){ var x=(document.querySelector('#main').innerText||'').replace(/\\s+/g,' ').trim(); return {hasEmpty:/还没有任何论点/.test(x)}; })()`);
  check('D1 清空后回到诚实空态', backEmpty.hasEmpty);

  try { await t.chrome.close(); } catch (e) {}
  console.log('---');
  console.log(fails === 0 ? 'ALL PASS' : fails + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });
