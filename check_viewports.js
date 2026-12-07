// check_viewports.js — aihot-v2 多视口验收（P6·浏览器部分）
// 覆盖 重构方案-v3.md §6 验收基线中需要真实渲染的项：
//   1. 四视口 1500/1024/430/375 无横向溢出
//   2. 首屏：吸顶栏高度、hero 高度、能否露出 ≥2 条新闻卡
//   3. 浅/深两主题对比度（正文/次要文字/主色）
//   4. 移动端可点目标 ≥44px
//   5. 分段切换 / 主题三态 / 签到按钮 / 复制按钮 存在性
//
// 用法：
//   node check_viewports.js                      # 测线上 9006
//   node check_viewports.js file:///path/index.html   # 测本地文件
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');
const path = require('path');

const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const PROFILE = 'C:/Users/gdx/WorkBuddy/2026-08-21-14-24-17/aihot-v2/_chrome';
const OUT = 'C:/Users/gdx/WorkBuddy/2026-08-21-14-24-17/aihot-v2/_shots';
const PORT = 9250;
const TARGET = process.argv[2] || 'https://恭喜发财888.cn:9006/web';

fs.mkdirSync(PROFILE, { recursive: true });
fs.mkdirSync(OUT, { recursive: true });

function getJson(url) {
  return new Promise((res, rej) => {
    const r = http.get(url, (x) => { let d = ''; x.on('data', (c) => (d += c)); x.on('end', () => { try { res(JSON.parse(d)); } catch (e) { rej(e); } }); });
    r.on('error', rej);
  });
}
function connect(u) {
  return new Promise((res, rej) => {
    const w = new WebSocket(u);
    w.onopen = () => res(w);
    w.onerror = () => rej(new Error('ws error'));
  });
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
let seq = 0;
function cdp(ws, m, p = {}) {
  const id = ++seq;
  return new Promise((res, rej) => {
    const h = (ev) => {
      const msg = JSON.parse(ev.data);
      if (msg.id === id) { ws.removeEventListener('message', h); msg.error ? rej(new Error(msg.error.message)) : res(msg.result); }
    };
    ws.addEventListener('message', h);
    ws.send(JSON.stringify({ id, method: m, params: p }));
  });
}
async function evalJS(ws, e) {
  const r = await cdp(ws, 'Runtime.evaluate', { expression: e, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) return 'EXC:' + JSON.stringify(r.exceptionDetails.exception).slice(0, 160);
  return r.result ? r.result.value : undefined;
}
async function shot(ws, f) {
  const r = await cdp(ws, 'Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
  fs.writeFileSync(f, Buffer.from(r.data, 'base64'));
}

const PROBE = `JSON.stringify((()=>{
  const de = document.documentElement;
  function h(sel){ const e=document.querySelector(sel); return e ? Math.round(e.getBoundingClientRect().height) : -1; }
  function luminance(rgb){
    const m = rgb.match(/\\d+(\\.\\d+)?/g); if(!m) return null;
    const [r,g,b] = m.slice(0,3).map(v=>parseInt(v,10)/255);
    const f = v => v<=0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055,2.4);
    return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b);
  }
  function contrast(a,b){
    const l1=luminance(a), l2=luminance(b); if(l1===null||l2===null) return null;
    return +(((Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05)).toFixed(2));
  }
  const cs = getComputedStyle(de);
  const bg = cs.getPropertyValue('--v2-bg').trim() || getComputedStyle(document.body).backgroundColor;
  const ink = cs.getPropertyValue('--v2-ink').trim();
  const ink2 = cs.getPropertyValue('--v2-ink2').trim();
  const accent = cs.getPropertyValue('--v2-accent').trim();
  // 首屏能否露出 >=2 张卡
  const cards = document.querySelectorAll('.v2-card');
  let visible = 0;
  cards.forEach(c=>{ const r=c.getBoundingClientRect(); if(r.top < innerHeight && r.bottom > 0) visible++; });
  // 最小可点目标
  let minTap = 999, small = 0;
  document.querySelectorAll('.v2-seg-btn,.v2-btn,.v2-anchor,.v2-theme,.v2-top').forEach(el=>{
    const r = el.getBoundingClientRect();
    if (r.height > 0){ const v = Math.min(r.height, r.width); if (v < minTap) minTap = v; if (r.height < 44) small++; }
  });
  return {
    theme: de.getAttribute('data-theme'), mode: de.getAttribute('data-theme-mode'),
    overflowX: de.scrollWidth > de.clientWidth ? de.scrollWidth - de.clientWidth : 0,
    headH: h('.v2-head'), heroH: h('.v2-hero'),
    segCount: document.querySelectorAll('.v2-seg-btn').length,
    paneCount: document.querySelectorAll('.v2-pane').length,
    cards: cards.length, cardsVisibleFirstScreen: visible,
    sites: document.querySelectorAll('.v2-site').length,
    copyBtns: document.querySelectorAll('.copy-link').length,
    minTap: Math.round(minTap), tapsUnder44: small,
    contrast: { ink: ink?contrast(ink,bg):null, ink2: ink2?contrast(ink2,bg):null, accent: accent?contrast(accent,bg):null },
    tokens: { bg, ink, ink2, accent }
  };
})())`;

(async () => {
  const chrome = spawn(CHROME, [
    '--headless=new', `--remote-debugging-port=${PORT}`, '--ignore-certificate-errors',
    '--no-first-run', '--disable-gpu', '--window-size=1500,950', `--user-data-dir=${PROFILE}`,
    '--disable-background-networking', '--allow-file-access-from-files', 'about:blank',
  ], { stdio: 'ignore' });
  let ver = null;
  for (let i = 0; i < 40; i++) { try { ver = await getJson(`http://127.0.0.1:${PORT}/json/version`); break; } catch (e) { await wait(500); } }
  if (!ver) { chrome.kill(); throw new Error('CDP not ready'); }
  const t = await getJson(`http://127.0.0.1:${PORT}/json`);
  const page = t.find((x) => x.type === 'page');
  const ws = await connect(page.webSocketDebuggerUrl);
  await cdp(ws, 'Page.enable');
  await cdp(ws, 'Runtime.enable');

  const vps = [['desktop', 1500, 950, 1, false], ['tablet', 1024, 900, 2, false], ['mobile', 430, 932, 3, true], ['narrow', 375, 812, 3, true]];
  const report = {};
  for (const [name, w, hgt, dsf, mobile] of vps) {
    await cdp(ws, 'Emulation.setDeviceMetricsOverride', { width: w, height: hgt, deviceScaleFactor: dsf, mobile, isTouch: mobile });
    await cdp(ws, 'Page.navigate', { url: TARGET });
    await wait(4200);
    const r = await evalJS(ws, PROBE);
    report[name] = (() => { if (typeof r !== 'string') return r; try { return JSON.parse(r); } catch (e) { return { error: r }; } })();
    console.log(`--- ${name} ${w}x${hgt} ---`);
    console.log('   ', JSON.stringify(report[name]));
    await shot(ws, path.join(OUT, `v2-${name}.png`));
    // 浅色主题复查（仅 desktop）
    if (name === 'desktop') {
      await evalJS(ws, `document.getElementById('v2theme').click(); document.getElementById('v2theme').click();`);
      await wait(600);
      const r2 = await evalJS(ws, PROBE);
      report['desktop-light'] = typeof r2 === 'string' ? { error: r2 } : r2;
      console.log('--- desktop-light ---');
      console.log('   ', JSON.stringify(report['desktop-light']));
      await shot(ws, path.join(OUT, 'v2-desktop-light.png'));
    }
  }
  fs.writeFileSync(path.join(OUT, 'viewport-report.json'), JSON.stringify(report, null, 1), 'utf8');
  console.log('\nreport ->', path.join(OUT, 'viewport-report.json'));
  try { await cdp(ws, 'Browser.close'); } catch (e) {}
  chrome.kill();
  process.exit(0);
})().catch((e) => { console.error('ERR', e.message); process.exit(1); });
