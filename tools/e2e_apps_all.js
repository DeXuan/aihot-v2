#!/usr/bin/env node
/** E2E for /web/apps-all.html: 74 cards, categories, search, favorites, recents, status. */
'use strict';
const c = require('../_qa/cdp_util');
const URL = 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/apps-all.html';

(async () => {
  const { chrome, page } = await c.open('about:blank', {
    port: 9457, profile: '/tmp/cdp-appsall-e2e-' + Date.now(), viewport: { width: 1280, height: 900 },
  });
  try {
    await page.goto(URL, 3500);
    const r = await page.eval(`(async () => {
      const wait = (ms) => new Promise((r) => setTimeout(r, ms));
      const cards = [...document.querySelectorAll('.card')];
      const visible = () => cards.filter((x) => x.style.display !== 'none').length;
      const chips = [...document.querySelectorAll('.chip[data-cat]')];
      const q = document.getElementById('q');
      const out = { h1: document.querySelectorAll('h1').length, cards: cards.length, chips: chips.length, initial: visible() };

      q.value = 'metro'; q.dispatchEvent(new Event('input', { bubbles: true })); await wait(80);
      out.search = visible();
      q.value = ''; q.dispatchEvent(new Event('input', { bubbles: true })); await wait(80);

      const viz = chips.find((b) => b.getAttribute('data-cat') === '可视化');
      viz.click(); await wait(80);
      out.cat = visible();
      out.catOk = cards.filter((x) => x.style.display !== 'none').every((x) => x.getAttribute('data-cat') === '可视化');
      chips.find((b) => b.getAttribute('data-cat') === '全部').click(); await wait(80);

      const first = cards[0], fav = first.querySelector('.fav');
      fav.click(); await wait(60);
      out.favPressed = fav.getAttribute('aria-pressed');
      document.getElementById('favonly').click(); await wait(80);
      out.favOnly = visible();
      document.getElementById('favonly').click(); await wait(80);

      document.dispatchEvent(new KeyboardEvent('keydown', { key: '/', bubbles: true }));
      out.slashFocus = document.activeElement === q;
      q.blur();

      await wait(900);
      out.status = document.getElementById('statusline').textContent;
      out.aistatus = document.getElementById('aistatus').textContent;
      out.dotsOn = document.querySelectorAll('.dot.on').length;
      return out;
    })()`);
    // Recents: click a card link, return, check the recent row.
    await page.eval('document.querySelector(".card h2 a").click()');
    await new Promise((r) => setTimeout(r, 600));
    await page.goto(URL, 3000);
    const rec = await page.eval('({on:document.getElementById("recent").classList.contains("is-on"),items:document.querySelectorAll("#recent-list a").length})');
    const h = page.harvest();
    const errors = h.pageErrors.filter((x) => !/favicon|ERR_ABORTED/.test(x));
    const result = { ...r, recents: rec, pageErrors: errors.slice(0, 3), consoleErrors: h.consoleErrors.slice(0, 3) };
    const ok = r.h1 === 1 && r.cards === 74 && r.chips >= 5 && r.initial === 74 &&
      r.search >= 1 && r.cat > 0 && r.catOk && r.favPressed === 'true' && r.favOnly === 1 &&
      r.slashFocus && r.dotsOn === 74 && r.aistatus && r.aistatus.indexOf('检查中') < 0 && rec.on && rec.items >= 1 && errors.length === 0;
    console.log(JSON.stringify({ ok, ...result }));
    process.exit(ok ? 0 : 1);
  } finally {
    try { await page.close(); } catch (e) {}
    try { await chrome.close(); } catch (e) {}
  }
})().catch((e) => { console.error(e); process.exit(2); });