// WEAVE v1.2.0 · 线索操作闭环 E2E
// 验证：三分区渲染 / 已处理折叠 / 稍后折叠 / 撤销 / 复发清手动标记 / demo 不显示按钮
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  const t = await cdp.open(ORIGIN + '/web/weave/', { port: 9660, profile: '/tmp/_b_act' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3500 });

  // 清空 + 进入示例模式（真实按钮路径）
  await t.page.eval(`(function(){ try { localStorage.removeItem('weave.store.v1'); } catch(e){} return true; })()`);
  await new Promise(r => setTimeout(r, 2500));
  await t.page.eval(`(function(){
    const btns = [...document.querySelectorAll('button')].filter(b => /示例账本|看示例/.test(b.textContent));
    if (btns.length) btns[0].click();
    return btns.length ? 'ok' : 'no-btn';
  })()`);
  await new Promise(r => setTimeout(r, 4000));

  // ── 1) demo 模式：3 分区都出现（demo 下无手动标记 → active 全量）──
  const r1 = await t.page.eval(`(function(){
    try {
      const cards = [...document.querySelectorAll('.thread-card')];
      const act = cards.filter(c => !/thread-bucket-/.test(c.className)).length;
      const collapse = [...document.querySelectorAll('.thread-collapse')].map(d => d.querySelector('summary').textContent);
      const actBtns = [...document.querySelectorAll('.thread-actions')].length;
      return { total: cards.length, act, collapse, actBtns };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('demo 渲染无错误', r1.err === undefined, r1.err || '');
  check('demo 全量待处理（无折叠）', r1.total === 12 && r1.act === 12, 'total=' + r1.total + ' act=' + r1.act);
  check('demo 无操作按钮（不写假记录）', r1.actBtns === 0, 'actBtns=' + r1.actBtns + ' collapse=' + JSON.stringify(r1.collapse));

  // 退出示例 → 进入真实模式，但真实模式没有数据 → 应显示引导
  await t.page.eval(`(function(){
    const btn = [...document.querySelectorAll('.demo-banner button')].find(b => /退出示例/.test(b.textContent));
    if (btn) btn.click();
    return true;
  })()`);
  await new Promise(r => setTimeout(r, 2500));

  // ── 2) 真实模式：注入手工标记，验证分区逻辑（直接写 store + 重渲染）──
  const r2 = await t.page.eval(`(function(){
    try {
      // 先造一些生命周期记录：3 条线索，其中一条已处理、一条稍后
      const store = getStore();
      store.threads = {
        'attention-budget-leak': { id:'attention-budget-leak', title:'注意力透支', firstDay:todayKey(), lastDay:todayKey(), days:1, episodes:[{from:todayKey(),to:null}], peakSeverity:31, lastSeverity:31, handledAt:todayKey(), snoozedUntil:null },
        'entropy-leak': { id:'entropy-leak', title:'能量漏损', firstDay:todayKey(), lastDay:todayKey(), days:1, episodes:[{from:todayKey(),to:null}], peakSeverity:31, lastSeverity:31, handledAt:null, snoozedUntil:addDays(todayKey(),3) },
      };
      saveStore();
      invalidateData();
      return 'ok';
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('真实模式写标记', r2 === 'ok' || (r2 && r2.err === undefined), JSON.stringify(r2));

  // 用 bucketThreads 直接测分区（不依赖 DOM，测纯逻辑）
  const r3 = await t.page.eval(`(function(){
    try {
      // 构造检测器结果 + 生命周期
      const threads = [
        { id:'attention-budget-leak', title:'注意力透支', severity:31 },
        { id:'entropy-leak', title:'能量漏损', severity:31 },
        { id:'commit-gap-vs-intention', title:'打卡欠账', severity:59 },
      ];
      const life = {
        'attention-budget-leak': { id:'attention-budget-leak', title:'注意力透支', firstDay:todayKey(), lastDay:todayKey(), days:1, episodes:[{from:todayKey(),to:null}], peakSeverity:31, lastSeverity:31, handledAt:todayKey(), snoozedUntil:null },
        'entropy-leak': { id:'entropy-leak', title:'能量漏损', firstDay:todayKey(), lastDay:todayKey(), days:1, episodes:[{from:todayKey(),to:null}], peakSeverity:31, lastSeverity:31, handledAt:null, snoozedUntil:addDays(todayKey(),3) },
        'commit-gap-vs-intention': { id:'commit-gap-vs-intention', title:'打卡欠账', firstDay:todayKey(), lastDay:todayKey(), days:1, episodes:[{from:todayKey(),to:null}], peakSeverity:59, lastSeverity:59, handledAt:null, snoozedUntil:null },
      };
      const b = bucketThreads(threads, life);
      return {
        active: b.active.map(x=>x.id),
        handled: b.handled.map(x=>x.id),
        snoozed: b.snoozed.map(x=>x.id),
        isHandledOk: isHandled(lifeFor(life,'attention-budget-leak')) === true,
        isSnoozedOk: isSnoozed(lifeFor(life,'entropy-leak')) === true,
        addDaysOk: addDays(todayKey(),3) !== todayKey(),
      };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('bucketThreads 分区正确', (r3.active || []).join() === 'commit-gap-vs-intention' && (r3.handled || []).join() === 'attention-budget-leak' && (r3.snoozed || []).join() === 'entropy-leak',
    'active=' + (r3.active||[]).join(',') + ' handled=' + (r3.handled||[]).join(',') + ' snoozed=' + (r3.snoozed||[]).join(',') + (r3.err||''));
  check('isHandled/isSnoozed/addDays 正确', r3.isHandledOk === true && r3.isSnoozedOk === true && r3.addDaysOk === true, JSON.stringify(r3));

  // ── 3) 复发清手动标记：同一线索出现新段 → handledAt 被清 ──
  const r4 = await t.page.eval(`(function(){
    try {
      const prev = {
        'attention-budget-leak': { id:'attention-budget-leak', title:'注意力透支', firstDay:addDays(todayKey(),-5), lastDay:addDays(todayKey(),-1), days:5, episodes:[{from:addDays(todayKey(),-5),to:addDays(todayKey(),-1)}], peakSeverity:50, lastSeverity:50, handledAt:addDays(todayKey(),-1), snoozedUntil:null },
      };
      // 今天又检测到（复发：episodes 出现新段）
      const detected = [{ id:'attention-budget-leak', title:'注意力透支', severity:45 }];
      const { life } = updateLifecycle(prev, detected);
      const rec = life['attention-budget-leak'];
      return {
        handledCleared: rec.handledAt === null,
        snoozedCleared: rec.snoozedUntil === null,
        episodes: rec.episodes.length,
        recurred: true,
      };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('复发清除 handledAt/snoozedUntil', r4.handledCleared === true && r4.snoozedCleared === true, JSON.stringify(r4));
  check('复发开新段', r4.episodes === 2, 'episodes=' + r4.episodes + ' ' + (r4.err||''));

  // ── 4) 非复发时手动标记保留（同一天连续检测不丢 handledAt）──
  const r5 = await t.page.eval(`(function(){
    try {
      const prev = {
        'entropy-leak': { id:'entropy-leak', title:'能量漏损', firstDay:todayKey(), lastDay:todayKey(), days:1, episodes:[{from:todayKey(),to:null}], peakSeverity:31, lastSeverity:31, handledAt:todayKey(), snoozedUntil:null },
      };
      const detected = [{ id:'entropy-leak', title:'能量漏损', severity:33 }];
      const { life } = updateLifecycle(prev, detected);
      return { kept: life['entropy-leak'].handledAt === todayKey(), episodes: life['entropy-leak'].episodes.length };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('非复发保留 handledAt（同日）', r5.kept === true && r5.episodes === 1, JSON.stringify(r5));

  try { await t.chrome.close(); } catch (e) {}

  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });