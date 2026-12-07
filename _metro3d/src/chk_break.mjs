// _metro3d/chk_break.mjs — 管线渲染连续性正式断言（回答「轨道线在地下就断了」）
//
// ── 判据演化史（三条都是血泪，勿轻易改回）──
// ① **绝不能按 screenshot 的投影坐标去取像素**。截图是「整页」像素（含 header 87px
//    偏移、DSF 缩放、滚动位置），而 WebGL 绘制缓冲区是 canvas 独立坐标；两者叠加后
//    实测系统性偏差恒为 8~9px（正好等于搜索半径上限）→ 15 项「失败」全是假阳性。
//    正解：`renderer.render()` 后**同帧** `gl.readPixels()` 直读，坐标天然一致。
//    （`preserveDrawingBuffer:false` 时必须 render 完立刻读，不能等 rAF。）
// ② **必须隐藏地面高程细线（opacity<1）**。它有 20m 高差（屏幕上 ~9px），会在
//    ±窗口内冒充「最亮墨迹」，把偏移量污染成常数。只保留主隧道管（opacity===1）。
// ③ **必须按管自身 curve 采样，不能用 pointAtMile 折线插值**。渲染走的是
//    `TubeGeometry.parameters.path`（CatmullRomCurve3），两者偏差 0.1~1.26px，
//    管子只有 1~3px 时这点偏差足以把「在」判成「不在」。
// ④ 判据是**最长连续 miss 段**，不是 miss 比率。单点 miss 是抗锯齿噪声（±1px
//    抖动），不代表断线；真正的「断」是屏幕上连续一段都没墨迹。
//
// 阈值（实测基线：全网透视 1.00%、单线透视 ≤2.3%、侧视 0%）：
//   最长连续段 ≤ 60 采样点（N=400，约 15% 线长）且 miss 率 ≤ 25% → 通过
//
// 用法：
//   CHROME_BIN="/c/Program Files/Google/Chrome/Application/chrome.exe" node _metro3d/chk_break.mjs
//   PROD_URL='https://恭喜发财888.cn:9006/web/metro3d/' node _metro3d/chk_break.mjs
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
const M = await import('../cdp_util.js');

const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const target = process.env.PROD_URL ||
  ('file:///' + path.resolve(HERE, 'index.html').replace(/\\/g, '/'));
const OUT = path.resolve(HERE, 'shots');
fs.mkdirSync(OUT, { recursive: true });

const MAX_GAP_PTS = 60;     // 最长连续 miss 采样点数上限（N=400）
const MAX_MISS_PCT = 25;    // miss 率上限 %

const { chrome, page } = await M.open(target, {
  chrome: CHROME, viewport: { width: 1440, height: 900, dsf: 1 },
  settleMs: 4500, args: ['--disable-http2', '--allow-file-access-from-files'],
});

/* 一次 eval 内完成：切视图 → 隐藏干扰物 → 同帧 render+readPixels → 逐点判据 */
const RUN = (mode, view) => `(()=>{
  setLine(${JSON.stringify(mode)}); setView(${JSON.stringify(view)});

  /* ② 只留主隧道管（opacity<1 的是地面高程细线，会在窗口内冒充墨迹） */
  let hiddenGround = 0;
  for (const m of gTube.children){
    if (m.material && m.material.opacity < 1){ m.visible = false; hiddenGround++; }
    else m.visible = true;
  }
  /* 站名标签、站点球、网格、地层、江面都会挡住管子，连续性只看管子本身 */
  gSite.visible = false; gGrid.visible = false; gStrata.visible = false; gRiver.visible = false;
  if (typeof labelLayer !== 'undefined' && labelLayer) labelLayer.style.display = 'none';

  /* ① 同帧 render + readPixels，坐标与绘制缓冲区完全一致 */
  const gl = renderer.getContext();
  const W = gl.drawingBufferWidth, H = gl.drawingBufferHeight;
  renderer.render(scene, activeCam);
  const buf = new Uint8Array(W * H * 4);
  gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, buf);
  const lum = new Float32Array(W * H);
  for (let y = 0; y < H; y++){          // readPixels 原点在左下，翻成左上
    const sy = H - 1 - y;
    for (let x = 0; x < W; x++){
      const i = (sy * W + x) * 4;
      lum[y * W + x] = 0.2126 * buf[i] + 0.7152 * buf[i+1] + 0.0722 * buf[i+2];
    }
  }
  const at = (x, y) => (x < 0 || y < 0 || x >= W || y >= H) ? -1 : lum[y * W + x];

  const cam = activeCam;
  const proj = v3 => { const q = v3.clone().project(cam);
    return { x:(q.x*0.5+0.5)*W, y:(-q.y*0.5+0.5)*H,
             inView: q.x>-1 && q.x<1 && q.y>-1 && q.y<1 && q.z<1 }; };

  const refs = isAll() ? ALL_LINES.map(L => L.ref) : [cur().ref];
  const mains = gTube.children.filter(m => m.material && m.material.opacity === 1);
  const rows = [];

  for (let mi = 0; mi < mains.length; mi++){
    const prm = mains[mi].geometry.parameters;
    if (!prm || !prm.path) continue;      // ③ 用管自身 curve，不用折线插值
    const curve = prm.path, rad = prm.radius, N = 400;
    const pts = [];
    for (let i = 0; i < N; i++){
      const t = i / (N - 1), P = curve.getPointAt(t);
      const d = cam.position.distanceTo(P);
      const ppu = S.view === 'persp'
        ? H / (2 * Math.max(1e-6, d) * Math.tan(cam.fov * Math.PI / 360))
        : H / (2 * orthoSize);
      const s = proj(P);
      pts.push({ x:s.x, y:s.y, inView:s.inView, radPx: rad * ppu });
    }
    const vis = pts.filter(p => p.inView
      && p.x >= 12 && p.y >= 12 && p.x <= W - 12 && p.y <= H - 12);
    if (!vis.length) { rows.push({ ref: refs[mi] || ('#'+mi), n:0, miss:0, maxGapPts:0 }); continue; }

    /* 窗口按实际管径自适应：半管径 + 1px 抗锯齿余量，最少 2px */
    const RW = Math.max(2, Math.round(Math.max(...vis.map(p => p.radPx)) / 2) + 1);
    const missArr = new Array(N).fill(false);
    let miss = 0;
    for (const p of vis){
      const X = Math.round(p.x), Y = Math.round(p.y);
      let peak = 0;
      for (let dy = -RW; dy <= RW; dy++) for (let dx = -RW; dx <= RW; dx++){
        const v = at(X + dx, Y + dy); if (v > peak) peak = v;
      }
      /* 局部背景环取中位数，避免深色主题下写死阈值造成假阳性 */
      const ring = [];
      for (let a = 0; a < 24; a++){
        const th = a * Math.PI * 2 / 24;
        for (const rr of [RW + 4, RW + 6]){
          const v = at(Math.round(X + Math.cos(th) * rr), Math.round(Y + Math.sin(th) * rr));
          if (v >= 0) ring.push(v);
        }
      }
      ring.sort((a, b) => a - b);
      const bg = ring.length ? ring[ring.length >> 1] : 0;
      if (peak < bg + 22){
        miss++;
        const idx = pts.indexOf(p);
        if (idx >= 0) missArr[idx] = true;
      }
    }
    /* ④ 最长连续 miss 段（按曲线参数序，连续即画面上连续） */
    let best = 0, cur = 0;
    for (let i = 0; i < N; i++){
      if (missArr[i]) { cur++; if (cur > best) best = cur; }
      else cur = 0;
    }
    rows.push({
      ref: refs[mi] || ('#'+mi), n: vis.length, miss, maxGapPts: best,
      radMin: +Math.min(...vis.map(p => p.radPx)).toFixed(2),
      radMax: +Math.max(...vis.map(p => p.radPx)).toFixed(2), RW,
    });
  }
  return { W, H, hiddenGround, rows };
})()`;

const results = [];
let pass = 0, fail = 0;

async function measure(mode, view) {
  const r = await page.eval(RUN(mode, view));
  if (!r || !r.rows) { console.log(`  ${mode}/${view} 取数失败`); fail++; return; }
  console.log(`\n--- ${mode} / ${view} ---  drawingBuffer ${r.W}x${r.H}  已隐地面线 ${r.hiddenGround}`);
  let tm = 0, tn = 0;
  for (const row of r.rows) {
    tm += row.miss || 0; tn += row.n || 0;
    const pct = row.n ? 100 * row.miss / row.n : 0;
    const ok = row.n > 20 && pct <= MAX_MISS_PCT && row.maxGapPts <= MAX_GAP_PTS;
    const rec = { mode, view, ...row, missPct: +pct.toFixed(1), ok };
    results.push(rec);
    if (ok) pass++; else fail++;
    if (row.miss || !ok) {
      console.log(`  ${ok ? '✓' : '✗'} ${String(row.ref).padEnd(9)} n=${String(row.n).padStart(3)}`
        + ` 管径 ${row.radMin}~${row.radMax}px 窗±${row.RW}`
        + ` miss ${String(row.miss).padStart(3)}(${pct.toFixed(1)}%)`
        + ` 最长连续 ${row.maxGapPts} 点` + (ok ? '' : '  ← 超限'));
    }
  }
  console.log(`  合计 miss ${tm}/${tn} = ${tn ? (100 * tm / tn).toFixed(2) : 0}%`);
}

try {
  console.log('=== 管线连续性断言（gl.readPixels 同帧直读）===');
  console.log(`判据：最长连续 miss ≤ ${MAX_GAP_PTS}/${400} 采样点 且 miss 率 ≤ ${MAX_MISS_PCT}%`);

  await measure('__ALL__', 'persp');
  const refs = await page.eval(`(()=>ALL_LINES.map(L=>L.ref))()`);
  for (const ref of refs) {
    for (const v of ['persp', 'side']) await measure(String(ref), v);
  }
} finally {
  fs.writeFileSync(path.join(OUT, 'chk_break.json'), JSON.stringify(results, null, 1));
  console.log(`\n=== 汇总：通过 ${pass} / 失败 ${fail} / 共 ${pass + fail} ===`);
  if (fail) {
    console.log('失败项：');
    for (const b of results.filter(r => !r.ok))
      console.log(`  ${b.mode} ${b.view} ${b.ref}  miss ${b.missPct}%  最长连续 ${b.maxGapPts} 点`);
  }
  try { await page.close(); } catch (e) {}
  try { chrome.kill(); } catch (e) {}
}
process.exit(fail ? 1 : 0);
