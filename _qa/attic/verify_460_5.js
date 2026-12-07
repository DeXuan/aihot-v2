// #460-5 验收：#pane= 深链 E2E
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

(async () => {
  const out = { checks: [] };
  const ok = (name, cond, detail) => out.checks.push({ name, pass: !!cond, detail: detail === undefined ? '' : String(detail) });

  // 1) 直开 #pane=archive（先用 sessionStorage 设一个别的 pane，验证 hash 优先）
  {
    const b = await cdp.open(BASE, { width: 1440, height: 900 });
    await b.page.eval(`(() => { try { sessionStorage.setItem('aihot_v2_pane', 'rank'); } catch (e) {} return 1; })()`);
    await b.page.goto(BASE + '#pane=archive', 2000);
    const r = await b.page.eval(`(async () => {
      const S = ms => new Promise(s => setTimeout(s, ms));
      await S(600);
      const on = document.querySelector('.v2-pane[data-pane].is-on');
      return { active: on ? on.getAttribute('data-pane') : null, hash: location.hash,
               segOn: (document.querySelector('.v2-seg-btn.is-on') || {}).getAttribute ? document.querySelector('.v2-seg-btn.is-on').getAttribute('data-pane') : null };
    })()`);
    ok('直开 #pane=archive → archive 激活（覆盖 sessionStorage）', r.active === 'archive', JSON.stringify(r));
    await b.chrome.close();
  }
  // 2) 直开 #pane=rank
  {
    const b = await cdp.open(BASE + '#pane=rank', { width: 1440, height: 900 });
    const r = await b.page.eval(`(async () => {
      const S = ms => new Promise(s => setTimeout(s, ms));
      await S(600);
      const on = document.querySelector('.v2-pane[data-pane].is-on');
      return { active: on ? on.getAttribute('data-pane') : null };
    })()`);
    ok('直开 #pane=rank → rank 激活', r.active === 'rank', JSON.stringify(r));
    await b.chrome.close();
  }
  // 3) 点击 seg 切 pane → URL hash 同步
  {
    const b = await cdp.open(BASE, { width: 1440, height: 900 });
    const r = await b.page.eval(`(async () => {
      const S = ms => new Promise(s => setTimeout(s, ms));
      await S(800);
      document.querySelector('.v2-seg-btn[data-pane="more"]').click();
      await S(600);
      return { hash: location.hash, active: (document.querySelector('.v2-pane[data-pane].is-on') || {}).getAttribute ? document.querySelector('.v2-pane[data-pane].is-on').getAttribute('data-pane') : null };
    })()`);
    ok('点击 seg 切到 more → hash 变 #pane=more', r.hash === '#pane=more' && r.active === 'more', JSON.stringify(r));
    await b.chrome.close();
  }
  // 4) 非法 pane 值回落不炸
  {
    const b = await cdp.open(BASE + '#pane=notexist', { width: 1440, height: 900 });
    const r = await b.page.eval(`(async () => {
      const S = ms => new Promise(s => setTimeout(s, ms));
      await S(700);
      const on = document.querySelector('.v2-pane[data-pane].is-on');
      const errs = window.__errs || 0;
      return { active: on ? on.getAttribute('data-pane') : null, hash: location.hash };
    })()`);
    ok('非法 #pane=notexist → 回落默认 pane 且无崩溃', !!r.active, JSON.stringify(r));
    await b.chrome.close();
  }
  // 5) hashchange 外部驱动：页面内改 hash → 分区同步
  {
    const b = await cdp.open(BASE, { width: 1440, height: 900 });
    const r = await b.page.eval(`(async () => {
      const S = ms => new Promise(s => setTimeout(s, ms));
      await S(800);
      location.hash = '#pane=timeline';
      await S(700);
      const on = document.querySelector('.v2-pane[data-pane].is-on');
      return { active: on ? on.getAttribute('data-pane') : null };
    })()`);
    ok('外部改 hash 为 #pane=timeline → 分区同步', r.active === 'timeline', JSON.stringify(r));
    await b.chrome.close();
  }
  // 6) #rank- 深链不被破坏（rank.js syncPane 依赖）
  {
    const b = await cdp.open(BASE + '#rank=week-pick', { width: 1440, height: 900 });
    const r = await b.page.eval(`(async () => {
      const S = ms => new Promise(s => setTimeout(s, ms));
      await S(1200);
      return { hash: location.hash,
               rankOn: (() => { const b = document.querySelector('[data-rank-board].is-on'); return b ? b.getAttribute('data-rank-board') : null; })() };
    })()`);
    ok('#rank=week-pick 深链保持（hash 未被 #pane= 覆盖）', /rank=week-pick/.test(r.hash), JSON.stringify(r));
    await b.chrome.close();
  }
  // 7) 锚点路由仍工作：#cat-news 点击 → cats 激活 + hash=#cat-news
  {
    const b = await cdp.open(BASE, { width: 1440, height: 900 });
    const r = await b.page.eval(`(async () => {
      const S = ms => new Promise(s => setTimeout(s, ms));
      await S(800);
      // 先切到 rank，再点 #cat-news 锚点（跨分区路由）
      document.querySelector('.v2-seg-btn[data-pane="rank"]').click();
      await S(500);
      const a = document.querySelector('a[href="#cat-news"]');
      if (a) a.click();
      await S(900);
      const on = document.querySelector('.v2-pane[data-pane].is-on');
      return { active: on ? on.getAttribute('data-pane') : null, hash: location.hash };
    })()`);
    ok('锚点路由仍工作：#cat-news → cats 激活', r.active === 'cats' && /#cat-news/.test(r.hash), JSON.stringify(r));
    await b.chrome.close();
  }

  out.pass = out.checks.every((c) => c.pass);
  console.log(JSON.stringify(out, null, 1));
  await new Promise((r) => setTimeout(r, 300));
  process.exit(out.pass ? 0 : 1);
})().catch((e) => { console.error('FATAL', e); process.exit(1); });
