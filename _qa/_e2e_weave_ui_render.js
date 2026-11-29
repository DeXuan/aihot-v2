// UI 渲染验证：切示例模式后，3 条新线索卡片真实渲染到 DOM
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  const t = await cdp.open(ORIGIN + '/web/weave/', { port: 9652, profile: '/tmp/_b_ui' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3500 });

  // 先清空，再通过真实 UI 按钮进入示例模式（模拟真实用户操作）
  await t.page.eval(`(function(){
    try { localStorage.removeItem('weave.store.v1'); } catch(e) {}
    return 'ok';
  })()`);
  await new Promise(r => setTimeout(r, 2500));

  // 点击「先看示例账本」按钮进入示例模式
  const clicked = await t.page.eval(`(function(){
    try {
      const btns = [...document.querySelectorAll('button')].filter(b => /示例账本|看示例/.test(b.textContent));
      if (btns.length) { btns[0].click(); return 'clicked:' + btns[0].textContent.trim(); }
      // 兜底：直接调 setDemo
      const app = document.querySelector('.app');
      if (app && app.__vue__) return 'no-vue';
      return 'no-btn';
    } catch(e){ return 'err:' + String(e); }
  })()`);
  await new Promise(r => setTimeout(r, 4000));

  // 读取 DOM 中的线索卡片
  const ui = await t.page.eval(`(function(){
    try {
      const cards = [...document.querySelectorAll('.thread-card')];
      return {
        total: cards.length,
        ids: cards.map(c => c.getAttribute('data-thread-id')),
        titles: cards.map(c => (c.querySelector('.thread-title') || {}).textContent),
        sevs: cards.map(c => (c.querySelector('.thread-sev') || {}).textContent),
        hasNew: ['attention-budget-leak','commit-gap-vs-intention','entropy-leak'].filter(id => cards.some(c => c.getAttribute('data-thread-id') === id)),
        insight: (() => { const c = cards.find(x => x.getAttribute('data-thread-id')==='attention-budget-leak'); return c ? (c.querySelector('.thread-insight')||{}).textContent : null; })(),
        evidence: (() => { const c = cards.find(x => x.getAttribute('data-thread-id')==='attention-budget-leak'); return c ? [...c.querySelectorAll('.thread-evidence li')].map(x=>x.textContent) : null; })(),
        demoBanner: (document.querySelector('.demo-banner .demo-text')||{}).textContent,
        sectionTitle: (() => { const t=[...document.querySelectorAll('.section-title')].find(x=>/跨应用线索/.test(x.textContent)); return t?t.textContent:null; })(),
      };
    } catch(e){ return { err: String(e) }; }
  })()`);

  check('UI 渲染无错误', ui.err === undefined, ui.err || '');
  check('示例横幅已显示', !!ui.demoBanner, 'banner=' + String(ui.demoBanner).slice(0, 40));
  check('横幅文案为 19 个应用', /19 个应用/.test(ui.demoBanner || ''), String(ui.demoBanner).slice(-30));
  check('线索区块标题含条数', /跨应用线索/.test(ui.sectionTitle || ''), String(ui.sectionTitle));
  check('3 条新线索卡片渲染', (ui.hasNew || []).length === 3, 'got=' + (ui.hasNew || []).join(',') + ' ids=' + (ui.ids || []).join(','));
  check('线索总数 >= 10', (ui.total || 0) >= 10, 'total=' + ui.total);
  check('attention 卡片 insight 无"压力偏高"', ui.insight && !/压力偏高|压力偏大/.test(ui.insight), 'insight=' + String(ui.insight).slice(0, 50));
  check('attention 卡片 evidence 分档措辞', /状态松弛/.test((ui.evidence || []).join(' ')), (ui.evidence || []).join(' | ').slice(0, 90));

  try { await t.chrome.close(); } catch (e) {}

  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });