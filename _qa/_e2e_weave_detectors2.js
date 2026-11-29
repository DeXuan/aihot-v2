// 验证 WEAVE 12 个检测器 v2：3 条新线索全部触发 + 措辞诚实性 + 空数据不产假线索
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  const t = await cdp.open(ORIGIN + '/web/weave/', { port: 9651, profile: '/tmp/_b_det2' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3500 });
  await t.page.eval(`(function(){ localStorage.clear(); location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 4000));

  // 1) DETECTORS 数量
  const dc = await t.page.eval(`(function(){ try { return { n: DETECTORS.length, names: DETECTORS.map(f=>f.name) }; } catch(e){ return { err: String(e) }; } })()`);
  check('DETECTORS=12', dc.n === 12, 'n=' + (dc.n ?? dc.err) + ' ' + (dc.names || []).join(','));

  // 2) demo 数据：3 条新线索必须全部触发
  const demo = await t.page.eval(`(function(){
    try {
      const all = buildDemoStores();
      const data = extractAllData(all);
      const res = detectThreads(data.sources);
      const threads = res.threads;
      return {
        total: threads.length,
        entries: threads.map(x => ({ id: x.id, sev: Math.round(x.severity), title: x.title })),
        hasNew: ['attention-budget-leak','commit-gap-vs-intention','entropy-leak'].filter(id => threads.some(t => t.id === id)),
      };
    } catch(e){ return { err: String(e) }; }
  })()`);
  const newIds = demo.hasNew || [];
  check('demo 下产出线索', demo.total > 0, 'total=' + demo.total + ' ' + (demo.err||''));
  check('3 条新线索全部触发', newIds.length === 3, 'got=' + newIds.join(',') + ' want=attention-budget-leak,commit-gap-vs-intention,entropy-leak | entries=' + JSON.stringify((demo.entries||[]).filter(e => ['attention-budget-leak','commit-gap-vs-intention','entropy-leak'].includes(e.id))));

  // 3) 措辞诚实性：demo 的 ATTRACTOR st=92（高压松弛），attention 线索不得出现「压力偏高」
  const wording = await t.page.eval(`(function(){
    try {
      const all = buildDemoStores();
      const data = extractAllData(all);
      const att = detectAttentionBudgetLeak(data.sources);
      if (!att) return { err: 'attention 未触发' };
      const txt = (att.insight + ' ' + att.evidence.join(' '));
      return {
        hasStressHigh: /压力偏高|压力偏大|压力大/.test(txt),
        hasFocusLow: /专注偏低|专注只有/.test(txt),
        insight: att.insight,
        evidence: att.evidence,
      };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('措辞诚实：st=92 时不说"压力偏高"', wording.hasStressHigh === false, 'hasStressHigh=' + wording.hasStressHigh + (wording.err ? ' | ' + wording.err : ''));
  check('措辞诚实：focus=46 时如实说专注低', wording.hasFocusLow === true, 'hasFocusLow=' + wording.hasFocusLow);
  check('措辞含对照句（focus 低分支）', /ATTRACTOR 同期也记着专注只有/.test(wording.insight || ''), 'insight=' + String(wording.insight).slice(0, 80));

  // 4) 空数据不产假线索
  const empty = await t.page.eval(`(function(){
    try {
      const data = extractAllData();
      const res = detectThreads(data.sources);
      return { total: res.threads.length, ids: res.threads.map(x => x.id) };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('空数据不产假线索', empty.total === 0, 'total=' + empty.total + ' ' + (empty.err||''));

  // 5) 只给 4 个新源时检测器不崩
  const partial = await t.page.eval(`(function(){
    try {
      const all = buildDemoStores();
      const only = {};
      for (const k of ['attention','commit','entropy','omen']) only[k] = all[k];
      const data = extractAllData(only);
      const res = detectThreads(data.sources);
      return { active: data.summary.activeApps, total: res.threads.length, ids: res.threads.map(x => x.id) };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('仅 4 新源时检测器不崩', partial.err === undefined && partial.total >= 2, 'active=' + partial.active + ' threads=' + partial.total + ' ids=' + (partial.ids||[]).join(',') + ' ' + (partial.err||''));

  try { await t.chrome.close(); } catch (e) {}

  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });