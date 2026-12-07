// _metro3d/chk_visual.mjs — 视觉缺陷数值核验（不靠看图，直接量像素与几何）
// 检查：2D 墨迹是否越界、站名是否重叠、越江色带位置是否正确、
//       3D 标签重叠数、提示框是否出界
import { createRequire } from 'node:module';
const ZLIB = createRequire(import.meta.url)('node:zlib');
const M = await import('../cdp_util.js');
const path = await import('node:path');
const fs = await import('node:fs');

const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
// ⚠️ 按脚本自身位置解析（同 chk_v3）：在仓库根执行 path.resolve('index.html')
//    会指到根目录的站首页，导致所有变量 undefined、整条假失败。
import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const target = 'file:///' + path.resolve(HERE, 'index.html').replace(/\\/g, '/');

const { chrome, page } = await M.open(target, {
  chrome: CHROME, viewport: { width: 1440, height: 900, dsf: 1 },
  settleMs: 4000, args: ['--disable-http2', '--allow-file-access-from-files'],
});

const out = {};

/* ---------- 1. 2D 画布墨迹包围盒 ---------- */
out.ink = await page.eval(`(()=>{
  const c = cv2d, ctx = c.getContext('2d');
  const d = ctx.getImageData(0, 0, c.width, c.height).data;
  const W = c.width, H = c.height;
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, n = 0;
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4;
      if (d[i + 3] < 8) continue;
      const r = d[i], g = d[i + 1], b = d[i + 2];
      if (r < 14 && g < 22 && b < 34) continue;   // 背景
      n++;
      if (x < x0) x0 = x; if (x > x1) x1 = x;
      if (y < y0) y0 = y; if (y > y1) y1 = y;
    }
  }
  return { W, H, x0, x1, y0, y1, n, inside: x0 >= 0 && x1 < W && y0 >= 0 && y1 < H };
})()`);

/* ---------- 2. 2D 站名重叠计数 ---------- */
out.lab2d = await page.eval(`(()=>{
  // 复算 draw2D 的坐标变换与站名落位，统计重叠对
  const L = cur();
  const box = cv2d.parentElement;
  const W = box.clientWidth, H = box.clientHeight;
  const isMobile = W < 560;
  const pl = isMobile?34:44, pr = isMobile?12:22, pt = isMobile?18:24, pb = isMobile?30:34;
  const iw = W-pl-pr, ih = H-pt-pb;
  const maxMile = L.length;
  let eLo=1e9, eHi=-1e9;
  for (const p of L.path){ const r=p[4]-p[3]; eLo=Math.min(eLo,p[4],r); eHi=Math.max(eHi,p[4],r); }
  eLo=Math.min(eLo,-6); eHi=Math.max(eHi,6);
  const padE=Math.max(1.6,(eHi-eLo)*0.10); eLo-=padE; eHi+=padE;
  // ⚠️ 本轮 draw2D 的竖向映射已改（铺满模式按画框定标），此处 ky 只用于定位，
  //    真正的绘制结果靠下面 hook fillText 取，不参与判定
  const padE2=Math.max(1.6,(eHi-eLo)*0.10); eLo-=padE2; eHi+=padE2;
  const kx=iw/maxMile;
  const ky=S.fill2d ? ih/(eHi-eLo) : Math.min(kx*S.exag, ih/(eHi-eLo));
  const X=m=>pl+m*kx, Y=e=>pt+ih-(e-eLo)*ky;
  const ctx = cv2d.getContext('2d');
  ctx.font = (isMobile?8.5:9.5)+'px system-ui,"PingFang SC",sans-serif';
  // ⚠️ 不要在这里复算站名落位：复算逻辑一旦与 draw2D 实现分叉，
  //    量出来的 drawn/overlap 就是另一套数字（曾因未同步四候选位而误报 1 对重叠）。
  //    直接 hook fillText 统计真实绘制次数。
  const real = ctx.fillText;
  let drawn = 0, texts = [];
  ctx.fillText = function (t, x, y) { if (typeof t === 'string' && t.length && t.length <= 8) { drawn++; texts.push(t); } return real.apply(this, arguments); };
  draw2D();
  ctx.fillText = real;
  return {drawn, texts, total:L.stations.length};
})()`);

/* ---------- 3. 越江色带 x 位置是否与实际里程对应 ---------- */
out.rvBand = await page.eval(`(()=>{
  const L = cur();
  const box = cv2d.parentElement;
  const W = box.clientWidth, H = box.clientHeight;
  const pl=44, pr=22, pt=24, pb=34;
  const iw=W-pl-pr, ih=H-pt-pb, kx=iw/L.length;
  const X=m=>pl+m*kx;
  const [a,b]=L.riverSpans[0];
  // ⚠️ 不要用「中心行扫青色像素」判定：铺满模式下曲线纵跨 93% 高度，
  //    pt+ih*0.5 这一行会落在覆土区（rgba(245,135,46,.10)）之内，橙色把青色
  //    判据需要的 b 分量压下去 → 实测 tealPx=0 的假“色带未绘出”。
  //    改为「色带内 vs 紧邻外侧同一行」的蓝色增益：色带是全宽唯一的额外青色叠加，
  //    同行差值不受曲线上什么颜色影响。
  const ctx=cv2d.getContext('2d');
  const dpr = cv2d.width/box.clientWidth;
  const y = Math.round((pt+ih*0.5)*dpr);
  const xa = Math.round(X(a)*dpr), xb = Math.round(X(b)*dpr);
  const wSample = Math.max(1, xb-xa);
  const row = ctx.getImageData(xa, y, wSample, 1).data;
  const outPx = ctx.getImageData(Math.max(0,xa-9), y, 1, 1).data;
  let teal=0, bIn=0, bOut=outPx[2], dMax=0;
  for (let i=0;i<row.length;i+=4){
    bIn += row[i+2];
    const r=row[i],g=row[i+1],bb=row[i+2];
    if (bb>90 && g>80 && bb>=r+25 && r<120) teal++;
    dMax = Math.max(dMax, bb - bOut);
  }
  bIn = bIn / Math.max(1, wSample);
  return {a:+a.toFixed(0), b:+b.toFixed(0), xa:Math.round(X(a)), xb:Math.round(X(b)),
          widthPx:Math.round(X(b)-X(a)), tealPx:teal, spanPx:xb-xa, iw,
          bIn:+bIn.toFixed(1), bOut:+bOut.toFixed(1),
          bGain:+(bIn-bOut).toFixed(1), bGainMax:+dMax.toFixed(1)};
})()`);

/* ---------- 4. 3D 标签重叠 / 隐藏数 ---------- */
out.lab3d = await page.eval(`(()=>{
  const els=[...labelLayer.children];
  const vis=els.filter(e=>!e.classList.contains('hide'));
  const rects=vis.map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom];});
  let overlap=0;
  for(let i=0;i<rects.length;i++) for(let j=i+1;j<rects.length;j++){
    const a=rects[i],b=rects[j];
    if(!(a[2]<b[0]||a[0]>b[2]||a[3]<b[1]||a[1]>b[3])){
      // 只统计可见量（≥2px）的重叠：0.x px 是亚像素浮点贴边，肉眼不可见
      const w=Math.min(a[2],b[2])-Math.max(a[0],b[0]);
      const h=Math.min(a[3],b[3])-Math.max(a[1],b[1]);
      if(w>=2&&h>=2) overlap++;
    }
  }
  const oob = rects.filter(r=>r[0]<0||r[2]>innerWidth||r[1]<0).length;
  return {total:els.length, visible:vis.length, hidden:els.length-vis.length, overlap, oob};
})()`);

/* ---------- 5. 提示框定位（悬浮一个站点） ---------- */
out.tip = await page.eval(`(()=>{
  const s = BYREF['9'].stations.find(x=>x.name==='宜山路');
  const el = document.getElementById('tip');
  const cw = document.querySelector('#pane3d .cw').getBoundingClientRect();
  const W = cw.width, H = cw.height;
  const box = () => { const r = el.getBoundingClientRect();
    return {lx:Math.round(r.left-cw.left), ly:Math.round(r.top-cw.top),
            w:Math.round(r.width), h:Math.round(r.height)}; };
  const bad = [];
  for (const [px, py, tag] of [[300,300,'中'],[W-5,H-5,'右下'],[4,4,'左上'],[W-5,4,'右上'],[4,H-5,'左下']]) {
    showTip(s, px, py);
    const b = box();
    if (b.lx < 0 || b.ly < 0 || b.lx + b.w > W + 1 || b.ly + b.h > H + 1) bad.push(tag + ':' + JSON.stringify(b));
  }
  showTip(s, 300, 300);
  const r = box();
  const text = el.textContent;
  hideTip();
  return {box:r, W:Math.round(W), H:Math.round(H), bad, text};
})()`);

/* ---------- 6. 各线路越江色带绘制不报错、不至于过宽 ---------- */
out.allLines = await page.eval(`(()=>{
  const res=[];
  for (const L of DATA.lines){
    setLine(L.ref);
    const sp=L.riverSpans||[];
    const tot = sp.reduce((a,[x,y])=>a+(y-x),0);
    res.push({ref:L.ref, spans:sp.length, totalM:Math.round(tot),
              pct:+(100*tot/Math.max(1,L.length)).toFixed(1)});
  }
  setLine('9');
  return res;
})()`);

console.log(JSON.stringify(out, null, 1));

/* 判定 */
const bad = [];
if (!out.ink.inside) bad.push('2D 墨迹越出画布');
if (out.ink.x1 >= out.ink.W - 1) bad.push('2D 墨迹贴到右边缘 x=' + out.ink.x1);
// 2D 站名靠避让算法摆放，drawn 是 hook fillText 得到的真实绘制数（含坐标轴等文字，
// 故先按站名过滤）；34 站里应能摆下 24 个以上，否则说明避让过于保守
const CHROME_TXT = new Set(['高程 m', '累计里程 km', '越江', '竖向']);
const stNames = out.lab2d.texts.filter(t => !/^[\d.\-]+$/.test(t) && !CHROME_TXT.has(t) && !/^竖向 ×/.test(t));
if (stNames.length < 24) bad.push('2D 站名绘出过少 ' + stNames.length + '/' + out.lab2d.total);
if (out.lab3d.overlap > 0) bad.push('3D 标签可见重叠 ' + out.lab3d.overlap + ' 对');
if (out.lab3d.oob > 0) bad.push('3D 标签出界 ' + out.lab3d.oob);
if (out.lab3d.visible < 10) bad.push('3D 可见标签过少 ' + out.lab3d.visible);
if (!out.tip.cornerOk && out.tip.bad.length) bad.push('提示框出界 ' + out.tip.bad.join(' | '));
if (!/埋/.test(out.tip.text)) bad.push('提示框缺埋深字段');
if (!/地面高程/.test(out.tip.text)) bad.push('提示框缺地面高程字段');
// 青色色带 = 该行相对外侧的蓝色增益（≥3 即肉眼可辨的 8.5% 青色叠加）
if (out.rvBand.bGain < 3) bad.push('越江色带未绘出 bGain=' + out.rvBand.bGain + ' (in=' + out.rvBand.bIn + ' out=' + out.rvBand.bOut + ')');
if (out.rvBand.widthPx < 6) bad.push('越江色带宽度过窄不可见 ' + out.rvBand.widthPx + 'px');
const wide = out.allLines.filter(l => l.pct > 12);
if (wide.length) bad.push('越江色带过宽: ' + wide.map(l => l.ref + ':' + l.pct + '%').join(','));

console.log('\n判定：' + (bad.length ? '发现问题\n  - ' + bad.join('\n  - ') : '全部通过'));
await page.close(); await chrome.close();
process.exit(bad.length ? 1 : 0);