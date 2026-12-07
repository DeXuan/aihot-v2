// 验收：AI 晨报首页 DIY 专栏里的「上海地铁 9 号线」卡片
import { spawn } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const URL = 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/';
const OUT = 'C:/Users/gdx/WorkBuddy/2026-08-21-14-24-17/_metro3d';
const PORT = 9334;

const profile = mkdtempSync(join(tmpdir(), 'diychk-'));
const chrome = spawn(CHROME, [
  '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
  '--remote-debugging-port=' + PORT, '--window-size=1440,900',
  '--user-data-dir=' + profile, 'about:blank'
], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function wsUrl() {
  for (let i = 0; i < 60; i++) {
    try {
      const j = await (await fetch('http://127.0.0.1:' + PORT + '/json/list')).json();
      const p = j.find(t => t.type === 'page' && t.webSocketDebuggerUrl);
      if (p) return p.webSocketDebuggerUrl;
    } catch {}
    await sleep(200);
  }
  throw new Error('CDP 未就绪');
}

const ws = new WebSocket(await wsUrl());
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let id = 0; const pending = new Map();
ws.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) {
    const { res, rej } = pending.get(m.id);
    pending.delete(m.id);
    m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result);
  }
};
const send = (method, params = {}) => new Promise((res, rej) => {
  const mid = ++id; pending.set(mid, { res, rej });
  ws.send(JSON.stringify({ id: mid, method, params }));
});
const js = async expr => {
  const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails.exception));
  return r.result.value;
};

try {
  await send('Page.enable');
  await send('Runtime.enable');
  const nav0 = await send('Page.navigate', { url: URL });
  console.log('navigate:', JSON.stringify(nav0));
  await sleep(3000);
  console.log('docURL:', await js('location.href'));
  await sleep(9000);
  console.log('ready:', await js('document.readyState + " " + document.body.innerHTML.length'));
  // 激活 DIY 专栏 pane（首屏懒加载，卡片可能在 <template> 内）
  await js(`(() => {
    const nav = [...document.querySelectorAll('a,button')].find(e => /DIY/.test(e.textContent) && e.offsetParent);
    if (nav) nav.click();
  })()`);
  await sleep(2200);

  const info = await js(`(() => {
    let a = document.querySelector('a[href="/web/metro3d/"]');
    let inTpl = false;
    if (!a) {
      for (const t of document.querySelectorAll('template')) {
        const hit = t.content.querySelector('a[href="/web/metro3d/"]');
        if (hit) { a = hit; inTpl = true; break; }
      }
    }
    if (!a) return { found: false };
    const card = a.closest('article');
    const pane = a.closest('[data-pane], section');
    // 懒加载 pane：若卡片在 template 内，需先激活
    return {
      found: true,
      title: a.textContent.trim(),
      chip: card ? (card.querySelector('.v2-chip') || {}).textContent : null,
      hasIcon: !!(card && card.querySelector('.v2-app-ico svg')),
      desc: card ? (card.querySelector('.v2-sum') || {}).textContent.slice(0, 30) : null,
      inTemplate: inTpl,
      paneId: pane ? (pane.id || pane.getAttribute('data-pane')) : null,
      visible: !!(card && card.getBoundingClientRect().width > 0)
    };
  })()`);
  console.log('卡片信息:', JSON.stringify(info, null, 1));

  // 滚到卡片并截图
  await js(`(() => {
    const a = document.querySelector('a[href="/web/metro3d/"]');
    if (a) { const c = a.closest('article'); c.scrollIntoView({ behavior: 'instant', block: 'center' }); }
  })()`);
  await sleep(900);
  const shot = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(OUT, 'shot-diy-card.png'), Buffer.from(shot.data, 'base64'));
  console.log('截图: shot-diy-card.png');

  // 点进去验证可访问
  const nav = await js(`(async () => {
    const r = await fetch(location.origin + '/web/metro3d/', { method: 'HEAD' });
    return { status: r.status, type: r.headers.get('content-type') };
  })()`);
  console.log('HEAD /web/metro3d/ :', JSON.stringify(nav));
} catch (e) {
  console.log('ERROR', e.message);
} finally {
  try { ws.close(); } catch {}
  chrome.kill();
  setTimeout(() => process.exit(0), 300);
}
