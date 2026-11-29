/**
 * _qa_mobile.js — iPhone 16 Pro Max (430x932) 视觉审计
 */
const c = require('/opt/aihot-v2/_qa/cdp_util.js');
const fs = require('fs');
const path = require('path');

(async () => {
  const url = process.argv[2] || 'https://localhost:9006/web/token-dashboard.html';
  const outDir = '/opt/aihot-v2/_qa/shots';
  fs.mkdirSync(outDir, { recursive: true });

  const { chrome, page } = await c.open(url, {
    port: 9444,
    profile: '/opt/aihot-v2/_qa/_chrome_iphone_' + Date.now(),
    viewport: { width: 430, height: 932, dsf: 2, mobile: true },
    settleMs: 4000,
  });

  // 再等 2s 让 SVG 全部渲染
  await new Promise(r => setTimeout(r, 2500));

  // 截图
  const shot1 = path.join(outDir, 'iphone-430-full.png');
  await page.screenshot(shot1, { full: true });
  const shot2 = path.join(outDir, 'iphone-430-viewport.png');
  await page.screenshot(shot2);

  // 溢出扫描
  const overflow = await page.eval(`(() => {
    const vw = window.innerWidth;
    const docW = document.documentElement.scrollWidth;
    const docH = document.documentElement.scrollHeight;
    const out = [];
    const seen = new Set();
    document.querySelectorAll('*').forEach(el => {
      if (el.tagName === 'HTML' || el.tagName === 'BODY') return;
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) return;
      if (r.right > vw + 1) {
        const key = el.tagName + '|' + (el.className && el.className.toString ? el.className.toString().slice(0, 40) : '') + '|' + el.id;
        if (!seen.has(key)) { seen.add(key); out.push({
          sel: el.tagName + (el.id ? '#'+el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.slice(0,50) : ''),
          right: Math.round(r.right), vw, overflow_by: Math.round(r.right - vw), w: Math.round(r.width),
        }); }
      }
    });
    return { vw, docW, docH, horizontalScroll: docW > vw, overflow: out.slice(0, 60) };
  })()`);

  // 触摸目标
  const touch = await page.eval(`(() => {
    const bad = [];
    document.querySelectorAll('button, a, input, select, [role="button"], [role="tab"]').forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) return;
      if (r.width < 40 || r.height < 40) {
        bad.push({
          sel: el.tagName + (el.id ? '#'+el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.slice(0,50) : ''),
          w: Math.round(r.width), h: Math.round(r.height),
          txt: (el.innerText || el.getAttribute('title') || el.getAttribute('placeholder') || '').slice(0, 30),
        });
      }
    });
    return bad.slice(0, 60);
  })()`);

  // 主题层
  const theme = await page.eval(`({
    theme: document.documentElement.getAttribute('data-theme'),
    style: document.documentElement.getAttribute('data-style'),
    themeMode: document.documentElement.getAttribute('data-theme-mode'),
    topbar: !!document.querySelector('.v2-topbar'),
    homeFab: !!document.querySelector('#v2-home-fab'),
    themeFab: !!document.querySelector('#v2-theme-fab'),
    styleFab: !!document.querySelector('#v2-style-fab'),
  })()`);

  // header 布局
  const headerLayout = await page.eval(`(() => {
    const h = document.querySelector('header');
    const r = h ? h.getBoundingClientRect() : null;
    const flex = r ? getComputedStyle(h).flexDirection : null;
    const seg = document.querySelector('header .seg');
    const segR = seg ? seg.getBoundingClientRect() : null;
    const segFlex = seg ? getComputedStyle(seg).flexWrap : null;
    const pills = document.querySelectorAll('header .seg .pill');
    const pillInfo = [];
    pills.forEach(p => {
      const pr = p.getBoundingClientRect();
      pillInfo.push({ txt: p.innerText.trim(), w: Math.round(pr.width), h: Math.round(pr.height) });
    });
    const datepicks = document.querySelectorAll('header .datepick');
    const dInfo = [];
    datepicks.forEach(d => { const r = d.getBoundingClientRect(); dInfo.push({ w: Math.round(r.width), h: Math.round(r.height) }); });
    return {
      header: r && { w: Math.round(r.width), h: Math.round(r.height), flexDir: flex },
      seg: segR && { w: Math.round(segR.width), h: Math.round(segR.height), wrap: segFlex, count: pills.length, pills: pillInfo },
      datepicks: dInfo,
    };
  })()`);

  // KPI
  const kpis = await page.eval(`(() => {
    const r = {};
    ['.kpis:not(#top5)', '#top5'].forEach(sel => {
      const el = document.querySelector(sel);
      if (!el) return;
      const cr = el.getBoundingClientRect();
      const kids = el.children;
      r[sel] = {
        w: Math.round(cr.width),
        cols: getComputedStyle(el).gridTemplateColumns,
        count: kids.length,
        items: Array.from(kids).slice(0, 8).map(k => {
          const kr = k.getBoundingClientRect();
          return { w: Math.round(kr.width), txt: (k.innerText||'').slice(0, 40) };
        }),
      };
    });
    return r;
  })()`);

  // 收集错误
  const errs = page.harvest();

  console.log('=== OVERFLOW ===');
  console.log(JSON.stringify(overflow, null, 2));
  console.log('=== TOUCH TARGETS <44px ===');
  console.log(JSON.stringify(touch, null, 2));
  console.log('=== THEME STATE ===');
  console.log(JSON.stringify(theme, null, 2));
  console.log('=== HEADER LAYOUT ===');
  console.log(JSON.stringify(headerLayout, null, 2));
  console.log('=== KPIs ===');
  console.log(JSON.stringify(kpis, null, 2));
  console.log('=== ERRORS ===');
  console.log(JSON.stringify({ pageErrors: errs.pageErrors.slice(0,5), consoleErrors: errs.consoleErrors.slice(0,5), failedReqs: errs.failedReqs.slice(0,5) }, null, 2));
  console.log('=== SHOTS ===');
  console.log(shot1);
  console.log(shot2);

  await page.close();
  await chrome.close();
})().catch(e => { console.error('ERR', e); process.exit(1); });
