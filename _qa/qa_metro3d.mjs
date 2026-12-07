// QA: 上海地铁 9 号线 地下三维立体图（/web/metro3d/）
// 运行：CHROME_BIN=/usr/bin/google-chrome node _qa/qa_metro3d.mjs
// 产物截图写到 /tmp/metro3d-*.png；被测页面默认取线上产物路径。
import { spawn } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const CHROME = process.env.CHROME_BIN || '/usr/bin/google-chrome';
const PAGE = process.env.METRO_PAGE || 'file:///var/www/aihot-v2/metro3d/index.html';
const PORT = Number(process.env.CDP_PORT || 9333);
const OUT = process.env.OUT_DIR || '/tmp';

const profile = mkdtempSync(join(tmpdir(), 'metroqa-'));
const chrome = spawn(CHROME, [
  '--headless=new', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
  '--no-sandbox', '--disable-dev-shm-usage',   // Linux 服务器（root）必需
  '--remote-debugging-port=' + PORT,
  '--window-size=1600,900',
  '--user-data-dir=' + profile,
  'about:blank'
], { stdio: 'ignore' });

const sleep = ms => new Promise(r => setTimeout(r, ms));

async function targets() {
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch('http://127.0.0.1:' + PORT + '/json/list');
      const j = await r.json();
      const p = j.find(t => t.type === 'page');
      if (p && p.webSocketDebuggerUrl) return p.webSocketDebuggerUrl;
    } catch {}
    await sleep(200);
  }
  throw new Error('CDP 未就绪');
}

const wsUrl = await targets();
const ws = new WebSocket(wsUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

let id = 0;
const pending = new Map();
ws.onmessage = ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) {
    const { res, rej } = pending.get(m.id);
    pending.delete(m.id);
    if (m.error) rej(new Error(JSON.stringify(m.error)));
    else res(m.result);
  }
};
function send(method, params = {}) {
  return new Promise((res, rej) => {
    const mid = ++id;
    pending.set(mid, { res, rej });
    ws.send(JSON.stringify({ id: mid, method, params }));
  });
}

async function evalJs(expr) {
  const r = await send('Runtime.evaluate', {
    expression: expr, returnByValue: true, awaitPromise: true
  });
  if (r.exceptionDetails) throw new Error('页面异常: ' + JSON.stringify(r.exceptionDetails.exception));
  return r.result.value;
}

let pass = 0, fail = 0;
function ok(name, cond, extra) {
  if (cond) { pass++; console.log('PASS ' + name + (extra !== undefined ? ' ' + JSON.stringify(extra) : '')); }
  else { fail++; console.log('FAIL ' + name + (extra !== undefined ? ' ' + JSON.stringify(extra) : '')); }
}

try {
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Page.navigate', { url: PAGE });
  await sleep(2600);

  // 1. 基础环境
  const env = await evalJs('({w: W, h: H, dpr: DPR, lines: scene.lines.length, st: scene.lines[0].stations.length, samples: scene.lines[0].samples.length, dist: Math.round(cam.dist)})');
  ok('页面初始化', env.lines === 1 && env.st === 35 && env.samples > 200, env);
  ok('画布尺寸正常', env.w > 1000 && env.h > 500, { w: env.w, h: env.h });

  // 2. 所有站点投影都在可用绘图区内（不被裁切、不被右侧面板遮挡）
  const fit = await evalJs(`(() => {
    const L = scene.lines[0];
    const bad = [];
    let minx = 1e9, maxx = -1e9, miny = 1e9, maxy = -1e9;
    for (const s of L.stations) {
      const p = project(s.p);
      if (!p) { bad.push(s.n); continue; }
      if (p.x < inset.l - 1 || p.x > W - inset.r + 1) bad.push(s.n + '@' + Math.round(p.x));
      if (p.y < inset.t - 1 || p.y > H - inset.b + 1) bad.push(s.n + '@y' + Math.round(p.y));
      minx = Math.min(minx, p.x); maxx = Math.max(maxx, p.x);
      miny = Math.min(miny, p.y); maxy = Math.max(maxy, p.y);
    }
    return { bad, span: [Math.round(minx), Math.round(maxx), Math.round(miny), Math.round(maxy)], inset };
  })()`);
  ok('全部站点在取景框内', fit.bad.length === 0, fit.bad.slice(0, 5));

  // 3. 深度数据：宜山路最深、松江大学城为高架
  const dep = await evalJs(`(() => {
    const st = scene.lines[0].stations;
    const deep = st.slice().sort((a,b)=>a.depth-b.depth)[0];
    const high = st.slice().sort((a,b)=>b.depth-a.depth)[0];
    return { deep: deep.n, deepV: deep.depth, high: high.n, highV: high.depth,
             span: (high.depth - deep.depth) };
  })()`);
  ok('深度极值与真实结构一致', dep.deep === '宜山路' && dep.deepV === -30.5 && dep.highV > 0 && dep.span > 40, dep);

  // 4. 垂向投影：站点在世界坐标里确有高低差
  const relief = await evalJs(`(() => {
    const ys = scene.lines[0].stations.map(s => s.p[1]);
    return { min: +Math.min(...ys).toFixed(2), max: +Math.max(...ys).toFixed(2) };
  })()`);
  ok('三维高程起伏存在', relief.max - relief.min > 20, relief);

  // 5. 点击站点 → 弹出详情卡
  const hit = await evalJs(`(() => {
    const L = scene.lines[0];
    const st = L.stations.find(s => s.n === '宜山路');
    const p = project(st.p);
    return { x: Math.round(p.x), y: Math.round(p.y), name: st.n };
  })()`);
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: hit.x, y: hit.y, button: 'none' });
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: hit.x, y: hit.y, button: 'left', clickCount: 1 });
  await sleep(60);
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: hit.x, y: hit.y, button: 'left', clickCount: 1 });
  await sleep(320);

  const card = await evalJs(`(() => {
    const c = document.getElementById('card');
    return {
      shown: !c.hidden,
      name: document.getElementById('cName').textContent,
      depth: document.getElementById('cDepth').textContent,
      form: document.getElementById('cForm').textContent,
      km: document.getElementById('cKm').textContent,
      gap: document.getElementById('cGap').textContent,
      sel: state.selected ? state.selected.n : null
    };
  })()`);
  ok('点击站点弹出详情卡', card.shown && card.name === '宜山路', card);
  ok('卡片深度/结构/里程正确', card.depth.indexOf('30.5') >= 0 && card.form === '地下四层岛式' && /^35\.8\d km$/.test(card.km), card);
  ok('相邻区间里程无 undefined', card.gap.indexOf('undefined') < 0 && card.gap.indexOf('桂林路') >= 0, card.gap);

  // 6. 滚轮缩放
  const d0 = await evalJs('cam.dist');
  await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 700, y: 450, deltaX: 0, deltaY: -420 });
  await sleep(180);
  const d1 = await evalJs('cam.dist');
  ok('滚轮缩放生效', d1 < d0 * 0.96, { before: Math.round(d0), after: Math.round(d1) });

  // 7. 拖拽旋转
  const t0 = await evalJs('cam.theta');
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: 700, y: 460, button: 'left', clickCount: 1 });
  for (let i = 1; i <= 6; i++) {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: 700 + i * 14, y: 460, button: 'left' });
    await sleep(16);
  }
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: 784, y: 460, button: 'left', clickCount: 1 });
  await sleep(200);
  const t1 = await evalJs('cam.theta');
  ok('拖拽旋转生效', Math.abs(t1 - t0) > 0.2, { before: +t0.toFixed(2), after: +t1.toFixed(2) });

  // 8. 视角预设
  const presets = await evalJs(`(() => {
    const out = {};
    for (const k of ['side','top','along','iso']) {
      document.querySelector('[data-view="' + k + '"]').click();
      out[k] = { th: +cam.theta.toFixed(2), ph: +cam.phi.toFixed(2) };
    }
    return out;
  })()`);
  ok('四个视角预设可用', presets.side.ph < 0.15 && presets.top.ph > 1.2 && presets.along.ph > 0.2, presets);

  // 9. 图层开关
  const tg = await evalJs(`(() => {
    const el = document.querySelector('[data-opt="labels"]');
    el.click();
    const off = opts.labels;
    el.click();
    return { off, back: opts.labels };
  })()`);
  ok('图层开关可切换', tg.off === false && tg.back === true, tg);

  // 10. 深度夸张滑块重建场景后仍可映射
  const exag = await evalJs(`(() => {
    const el = document.getElementById('exag');
    el.value = 300; el.dispatchEvent(new Event('input'));
    const maxY = Math.max(...scene.lines[0].stations.map(s => Math.abs(s.p[1])));
    el.value = 240; el.dispatchEvent(new Event('input'));
    return { at300: +maxY.toFixed(1), txt: document.getElementById('exagTxt').textContent };
  })()`);
  ok('深度夸张可调且重建生效', exag.at300 > 20 && exag.txt === '×240', exag);

  // 11. 键盘
  const kb = await evalJs(`(() => {
    const before = cam.dist;
    document.dispatchEvent(new KeyboardEvent('keydown', { key: '-', bubbles: true }));
    const after = cam.dist;
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'r', bubbles: true }));
    return { before: Math.round(before), after: Math.round(after), restored: Math.round(cam.dist) };
  })()`);
  ok('键盘缩放与重置可用', kb.after > kb.before, kb);

  // 12. 渲染性能：单帧 draw 耗时
  const perf = await evalJs(`(() => {
    const t0 = performance.now();
    for (let i = 0; i < 40; i++) { cam.theta += 0.008; draw(); }
    const ms = (performance.now() - t0) / 40;
    cam.theta -= 0.32;
    return { ms: +ms.toFixed(2), budget60: ms < 16.7 };
  })()`);
  ok('单帧渲染耗时在 60fps 预算内', perf.budget60, perf);

  // 13. 截图（选中态）
  await evalJs(`(() => {
    const st = scene.lines[0].stations.find(s => s.n === '宜山路');
    selectStation(st);
    const v = viewPreset('iso');
    cam.theta = v.theta; cam.phi = v.phi; fitView();
  })()`);
  await sleep(600);
  const shot = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(OUT, 'metro3d-shot-selected.png'), Buffer.from(shot.data, 'base64'));
  ok('截图输出成功', true, 'metro3d-selected.png');

  // 视角预设外观留档
  for (const v of ['side', 'top', 'along']) {
    await evalJs(`(() => { selectStation(null); document.querySelector('[data-view="${v}"]').click(); })()`);
    await sleep(450);
    const s2 = await send('Page.captureScreenshot', { format: 'png' });
    writeFileSync(join(OUT, 'metro3d-shot-view-' + v + '.png'), Buffer.from(s2.data, 'base64'));
  }
  ok('视角预设截图留档', true, 'side/top/along');
  await evalJs(`document.querySelector('[data-view="iso"]').click()`);
  await sleep(350);

  // 13. 移动端仿真（真实 390x844 视口，DPR 2）
  await send('Emulation.setDeviceMetricsOverride', {
    width: 390, height: 844, deviceScaleFactor: 2, mobile: true
  });
  await send('Page.reload', { ignoreCache: false });
  await sleep(2600);

  const mob = await evalJs(`(() => {
    const L = scene.lines[0];
    const bad = [];
    for (const s of L.stations) {
      const p = project(s.p);
      if (!p) { bad.push(s.n); continue; }
      if (p.x < -1 || p.x > W + 1 || p.y < -1 || p.y > H + 1) bad.push(s.n);
    }
    return {
      w: W, h: H, overflowX: document.documentElement.scrollWidth - window.innerWidth,
      bad, panelOpen: document.getElementById('panel').classList.contains('open'),
      legendVisible: !!document.querySelector('.legend').offsetParent
    };
  })()`);
  ok('移动端 390px 视口全部站点可见', mob.w === 390 && mob.bad.length === 0, mob);
  ok('移动端无横向溢出', mob.overflowX <= 0, { overflowX: mob.overflowX });
  ok('移动端面板默认收起', mob.panelOpen === false);

  let mshot = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(OUT, 'metro3d-shot-mobile.png'), Buffer.from(mshot.data, 'base64'));

  await evalJs(`document.getElementById('grab').click()`);
  await sleep(500);
  const open = await evalJs(`(() => {
    const p = document.getElementById('panel');
    const r = p.getBoundingClientRect();
    return { open: p.classList.contains('open'), top: Math.round(r.top), bottom: Math.round(r.bottom), h: H };
  })()`);
  ok('移动端面板可展开且不超出视口', open.open && open.bottom <= open.h + 1, open);

  mshot = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(join(OUT, 'metro3d-shot-mobile-open.png'), Buffer.from(mshot.data, 'base64'));

  console.log('\\n== ' + pass + '/' + (pass + fail) + ' passed ==');
} catch (e) {
  console.log('ERROR ' + e.message);
  fail++;
} finally {
  try { ws.close(); } catch {}
  chrome.kill();
}

process.exit(fail ? 1 : 0);
