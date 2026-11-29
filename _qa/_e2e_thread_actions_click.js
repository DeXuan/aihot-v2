// WEAVE v1.2.0 · 真实模式点击验证（端到端）
// 在独立 profile 里写入真实 app localStorage 键 → 真实模式产出线索
// → 点击「已处理」→ 验证卡片移入折叠区 + store 落库
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  const t = await cdp.open(ORIGIN + '/web/weave/', { port: 9661, profile: '/tmp/_b_real' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3500 });

  // 写入真实 app 键（真实模式读这些，而非 demo 覆盖层）
  const seed = await t.page.eval(`(function(){
    try {
      const dk = (off) => { const d = new Date(); d.setDate(d.getDate() - off); return d.toISOString().slice(0,10); };
      // ATTENTION：焦虑+消耗占比高
      const attSources = [
        {id:'s1',name:'短视频',cat:'anxiety',intensity:4,emotion:2,love:2},
        {id:'s2',name:'资讯流',cat:'consume',intensity:3,emotion:2,love:2},
        {id:'s3',name:'文档',cat:'knowledge',intensity:3,emotion:3,love:4},
      ];
      const days = [];
      for (let i = 9; i >= 0; i--) {
        days.push({ date: dk(i), intakes: [
          {sid:'s1',min:70,out:10},{sid:'s2',min:50,out:5},{sid:'s3',min:40,out:0},
          {sid:'s1',min:25,out:0},{sid:'s2',min:20,out:0},
        ]});
      }
      localStorage.setItem('attention.v1', JSON.stringify({ sources: attSources, days, config:{budget:60} }));

      // COMMIT：健康/社交低分
      const rows = [];
      for (let i = 9; i >= 0; i--) rows.push({ date: dk(i), health:1, work:3, learn:2, social:1 });
      localStorage.setItem('commit.store.v1', JSON.stringify({ version:1, rows, tags:[] }));

      // ENTROPY：rest 舱投入不低但效率低
      const erows = [];
      for (let i = 9; i >= 0; i--) erows.push({ date: dk(i), hours:[13,3,1,1,1,1,1,3], value:[8,7,5,4,4,6,6,5] });
      localStorage.setItem('entropy.store.v1', JSON.stringify({ version:1, rows: erows }));

      // ATTRACTOR：压力状态好(st高)但专注低、睡眠低
      localStorage.setItem('attractor.store.v1', JSON.stringify({
        version:1,
        rows: [{ date: dk(0), e:28, f:46, m:28, s:40, sl:44, st:92, me:52, b:44 }],
      }));
      return { keys: Object.keys(localStorage).filter(k => /attention|commit|entropy|attractor/.test(k)) };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('写入真实 app 键', (seed.keys || []).length >= 4, 'keys=' + JSON.stringify(seed.keys) + (seed.err || ''));

  // reload 让真实模式重新读数据
  await t.page.eval(`(function(){ location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 5000));

  // 确认在真实模式（非 demo）
  const mode = await t.page.eval(`(function(){
    try { return { demo: isDemo(), cards: document.querySelectorAll('.thread-card').length,
      btns: document.querySelectorAll('.thread-actions').length }; } catch(e){ return { err: String(e) }; }
  })()`);
  check('真实模式产出线索', mode.demo === false && mode.cards > 0, 'demo=' + mode.demo + ' cards=' + mode.cards + ' ' + (mode.err || ''));
  check('真实模式显示操作按钮', mode.btns > 0, 'btns=' + mode.btns);

  // 点击第一条的「已处理」
  const click = await t.page.eval(`(function(){
    try {
      const card = document.querySelector('.thread-card:not([class*="thread-bucket-"])');
      if (!card) return { err: 'no active card' };
      const id = card.getAttribute('data-thread-id');
      const btn = [...card.querySelectorAll('.thread-actions button')].find(b => /已处理/.test(b.textContent));
      if (!btn) return { err: 'no handled btn in card', id };
      btn.click();
      return { clicked: true, id };
    } catch(e){ return { err: String(e) }; }
  })()`);
  await new Promise(r => setTimeout(r, 2500));

  const after = await t.page.eval(`(function(){
    try {
      const store = getStore();
      const collapse = [...document.querySelectorAll('.thread-collapse')].map(d => ({
        summary: d.querySelector('summary').textContent,
        cards: d.querySelectorAll('.thread-card').length,
      }));
      const handledCard = document.querySelector('.thread-bucket-handled');
      return {
        threadsKeys: store && store.threads ? Object.keys(store.threads).length : 0,
        handledCount: store && store.threads ? Object.values(store.threads).filter(r => r.handledAt).length : 0,
        collapse,
        handledCardId: handledCard ? handledCard.getAttribute('data-thread-id') : null,
        activeCards: document.querySelectorAll('.thread-card:not([class*="thread-bucket-"])').length,
      };
    } catch(e){ return { err: String(e) }; }
  })()`);

  check('点击成功', click.clicked === true, JSON.stringify(click));
  check('store 落库 handledAt', after.handledCount >= 1, 'handledCount=' + after.handledCount + ' threadsKeys=' + after.threadsKeys + ' ' + (after.err || ''));
  check('卡片移入已处理折叠区', after.handledCardId === click.id, 'handledCardId=' + after.handledCardId + ' expect=' + click.id);
  check('已处理折叠区出现', (after.collapse || []).some(c => /已处理/.test(c.summary)), JSON.stringify(after.collapse));

  // 撤销：展开折叠区点撤销
  const undo = await t.page.eval(`(function(){
    try {
      const det = [...document.querySelectorAll('.thread-collapse')].find(d => /已处理/.test(d.querySelector('summary').textContent));
      if (!det) return { err: 'no collapse' };
      det.open = true;
      const btn = [...det.querySelectorAll('button')].find(b => /撤销/.test(b.textContent));
      if (!btn) return { err: 'no undo btn' };
      btn.click();
      return { clicked: true };
    } catch(e){ return { err: String(e) }; }
  })()`);
  await new Promise(r => setTimeout(r, 2500));

  const afterUndo = await t.page.eval(`(function(){
    try {
      const store = getStore();
      return {
        handledCount: store && store.threads ? Object.values(store.threads).filter(r => r.handledAt).length : 0,
        activeCards: document.querySelectorAll('.thread-card:not([class*="thread-bucket-"])').length,
      };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('撤销已处理', undo.clicked === true && afterUndo.handledCount === 0, 'handledCount=' + afterUndo.handledCount + ' ' + JSON.stringify(undo));

  try { await t.chrome.close(); } catch (e) {}

  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });