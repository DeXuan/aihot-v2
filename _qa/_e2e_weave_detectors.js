// 验证 WEAVE 12 个检测器：demo 数据下新 3 条能否产出线索 + 空数据不产假线索
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  const t = await cdp.open(ORIGIN + '/web/weave/', { port: 9650, profile: '/tmp/_b_det' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3500 });
  await t.page.eval(`(function(){ localStorage.clear(); location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 4000));

  // 1) DETECTORS 数量
  const dc = await t.page.eval(`(function(){ try { return { n: DETECTORS.length, names: DETECTORS.map(f=>f.name) }; } catch(e){ return { err: String(e) }; } })()`);
  check('DETECTORS=12', dc.n === 12, 'n=' + (dc.n ?? dc.err) + ' ' + (dc.names || []).join(','));

  // 2) demo 数据下线索产出
  const demo = await t.page.eval(`(function(){
    try {
      const all = buildDemoStores();
      const data = extractAllData(all);
      const res = detectThreads(data.sources);
      return {
        total: res.threads.length,
        ids: res.threads.map(x => x.id),
        sevs: res.threads.map(x => Math.round(x.severity)),
        hasNew: ['attention-budget-leak','commit-gap-vs-intention','entropy-leak'].filter(id => res.threads.some(t => t.id === id)),
      };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('demo 下产出线索', demo.total > 0, 'total=' + demo.total + ' ids=' + (demo.ids||[]).join(',') + (demo.err||''));
  check('新检测器至少产出 1 条线索', (demo.hasNew||[]).length >= 1, 'new=' + (demo.hasNew||[]).join(',') + ' / sevs=' + (demo.sevs||[]).join(','));

  // 3) 空数据不产假线索
  const empty = await t.page.eval(`(function(){
    try {
      const data = extractAllData();
      const res = detectThreads(data.sources);
      return { total: res.threads.length, ids: res.threads.map(x => x.id) };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('空数据不产假线索', empty.total === 0, 'total=' + empty.total + ' ids=' + (empty.ids||[]).join(',') + (empty.err||''));

  // 4) 只给新源数据（缺 attractor/entropy 等）时不应崩
  const partial = await t.page.eval(`(function(){
    try {
      const all = buildDemoStores();
      // 只留 4 个新源，其他全删 —— 测新检测器的降级路径
      const only = {};
      for (const k of ['attention','commit','entropy','omen']) only[k] = all[k];
      const data = extractAllData(only);
      const res = detectThreads(data.sources);
      return { active: data.summary.activeApps, total: res.threads.length, ids: res.threads.map(x => x.id) };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('仅 4 新源时检测器不崩', partial.err === undefined, 'active=' + partial.active + ' threads=' + partial.total + ' ' + (partial.err||''));

  try { await t.chrome.close(); } catch (e) {}

  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });