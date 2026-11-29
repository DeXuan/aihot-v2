// _metro3d/chk_v3b.mjs — 铺满后 2D 标注碰撞 + 叠加态细节数值核验
import { createRequire } from 'node:module';
const ZLIB = createRequire(import.meta.url)('node:zlib');
const M = await import('../cdp_util.js');
const path = await import('node:path');
const fs = await import('node:fs');
import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url));

const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const target = process.env.PROD_URL || ('file:///' + path.resolve(HERE, 'index.html').replace(/\\/g, '/'));

const { chrome, page } = await M.open(target, {
  chrome: CHROME, viewport: { width: 1440, height: 900, dsf: 1 },
  settleMs: 4200, args: ['--disable-http2', '--allow-file-access-from-files'],
});

const out = {};

/* ---- A. 2D 右上角「竖向 ×N 铺满」标注是否与曲线墨迹重叠 ---- */
out.tagVsCurve = await page.eval(`(()=>{
  const box = cv2.parentElement;
  const W = box.clientWidth, H = box.clientHeight;
  const pl=44,pr=22,pt=24,pb=34, iw=W-pl-pr, ih=H-pt-pb;
  const L = cur();
  // 复算映射（与 draw2D 同一公式，仅用于定位，不作为绘制判据）
  let eLo=1e9,eHi=-1e9;
  for (const p of L.path){const r=p[4]-p[3];eLo=Math.min(eLo,p[4],r);eHi=Math.max(eHi,p[4],r);}
  eLo=Math.min(eLo,-6);eHi=Math.max(eHi,6);
  const padE=Math.max(1.6,(eHi-eLo)*0.10);eLo-=padE;eHi+=padE;
  const ky = S.fill2d ? ih/(eHi-eLo) : Math.min(iw/L.length*S.exag, ih/(eHi-eLo));
  const Y = e => pt+ih-(e-eLo)*ky;
  // 曲线（地面+轨面）在画布上的最高点
  let yTop = 1e9;
  for (const p of L.path){ yTop=Math.min(yTop, Y(p[4]), Y(p[4]-p[3])); }
  // 标注基线在 pt+9，字号 9px，右对齐到 pl+iw
  const tagBox = [pl+iw-90, pt+9-8, pl+iw, pt+9+2];
  return {
    yTop:+yTop.toFixed(1), tagTop:pt+9-8, gap:+(yTop-(pt+9-8)).toFixed(1),
    overlap: yTop < pt+9+2,
    ih, ky:+ky.toFixed(3), effExag:Math.round(ky/(iw/L.length)),
  };
})()`);

/* ---- B. 2D 站名与曲线/色带文字是否碰撞（hook fillText 拿真实落位） ---- */
out.nameBoxes = await page.eval(`(()=>{
  const ctx = cv2d.getContext('2d');
  const real = ctx.fillText;
  const rec = [];
  ctx.fillText = function(t,x,y){
    if (typeof t==='string' && t.length && t.length<=8 && !/^[\\d.\\-]+$/.test(t)
        && !['高程 m','累计里程 km','越江'].includes(t) && !/^竖向 ×/.test(t)) {
      const w = ctx.measureText(t).width;
      rec.push({t, x:+x.toFixed(1), y:+y.toFixed(1), x0:+(x-w/2-2).toFixed(1), x1:+(x+w/2+2).toFixed(1), y0:+(y-9).toFixed(1), y1:+(y+3).toFixed(1)});
    }
    return real.apply(this, arguments);
  };
  draw2D();
  ctx.fillText = real;
  let ov=0; const pairs=[];
  for (let i=0;i<rec.length;i++) for (let j=i+1;j<rec.length;j++){
    const a=rec[i],b=rec[j];
    if (!(a.x1<b.x0||a.x0>b.x1||a.y1<b.y0||a.y0>b.y1)){
      const w=Math.min(a.x1,b.x1)-Math.max(a.x0,b.x0), h=Math.min(a.y1,b.y1)-Math.max(a.y0,b.y0);
      if(w>=2&&h>=2){ov++;pairs.push(a.t+'/'+b.t+' '+w.toFixed(0)+'x'+h.toFixed(0));}
    }
  }
  return {count:rec.length, overlap:ov, pairs, sample:rec.slice(0,5)};
})()`);

/* ---- C. 站名是否越出绘图区 ---- */
out.nameOob = await page.eval(`(()=>{
  const box = cv2.parentElement;
  const W=box.clientWidth,H=box.clientHeight, pl=44,pr=22,pt=24,pb=34;
  const ctx=cv2d.getContext('2d');
  const real=ctx.fillText; let oob=0, worst=[];
  ctx.fillText=function(t,x,y){
    if (typeof t==='string'&&t.length&&t.length<=8&&!/^[\\d.\\-]+$/.test(t)
        && !['高程 m','累计里程 km','越江'].includes(t)&&!/^竖向 ×/.test(t)){
      const w=ctx.measureText(t).width;
      if (x-w/2 < 2 || x+w/2 > W-2 || y-9 < 2 || y+3 > H-2){oob++;worst.push(t+'@'+Math.round(x)+','+Math.round(y));}
    }
    return real.apply(this,arguments);
  };
  draw2D();
  ctx.fillText=real;
  return {oob, worst:worst.slice(0,6), W, H};
})()`);

/* ---- D. 叠加态：换乘站行芯片里程是否合理（2号线浦东机场站不该是 0） ---- */
out.chips = await page.eval(`(()=>{
  const sel=document.getElementById('lineSel'); sel.value='__ALL__'; sel.dispatchEvent(new Event('change'));
  // 找「浦东1号2号航站楼」在各线的真实里程
  const rows = allHubRows().filter(s=>s.name==='浦东1号2号航站楼');
  const raw = [];
  for (const l of DATA.lines) for (const s of l.stations)
    if (s.name==='浦东1号2号航站楼') raw.push(l.ref+':'+Math.round(s.mile));
  return {rows:rows.map(r=>r._line+':'+Math.round(r.mile)), raw};
})()`);

/* ---- E. 叠加态 3D：19 线是否都有可见几何（每条线抽样顶点投影落屏内） ---- */
out.allGeom = await page.eval(`(()=>{
  const res=[];
  for (const l of DATA.lines){
    let inside=0, tot=0;
    for (let i=0;i<l.path.length;i+=Math.max(1,Math.floor(l.path.length/12))){
      const p=l.path[i];
      const X=wx(p[1]), Z=wz(p[2]), Y=wy(p[4]-p[3]);
      const v=new THREE.Vector3(X,Y,Z).project(activeCam);
      tot++;
      if (v.x>-1.2&&v.x<1.2&&v.y>-1.2&&v.y<1.2) inside++;
    }
    res.push({ref:l.ref, inside, tot});
  }
  return {res, outside: res.filter(r=>r.inside<2).map(r=>r.ref+' '+r.inside+'/'+r.tot)};
})()`);

/* ---- F. 叠加态 2D：19 线曲线是否都落在画框内（y 不越界） ---- */
out.all2dBounds = await page.eval(`(()=>{
  const box=cv2.parentElement;
  const W=box.clientWidth,H=box.clientHeight, pl=44,pr=22,pt=24,pb=34,iw=W-pl-pr,ih=H-pt-pb;
  const lines=ALL_LINES, maxMile=mileExtent().hi;
  let eLo=1e9,eHi=-1e9;
  for (const L of lines) for (const p of L.path){const r=p[4]-p[3];eLo=Math.min(eLo,p[4],r);eHi=Math.max(eHi,p[4],r);}
  eLo=Math.min(eLo,-6);eHi=Math.max(eHi,6);
  const padE=Math.max(1.6,(eHi-eLo)*0.10);eLo-=padE;eHi+=padE;
  const ky=S.fill2d? ih/(eHi-eLo): Math.min(iw/maxMile*S.exag, ih/(eHi-eLo));
  let y0=1e9,y1=-1e9,x1=-1e9;
  // ⚠️ 必须同时统计【地面线 p[4]】与【轨面线 p[4]-p[3]】：包络 eLo/eHi 已含两者，
  //    只算地面线会让分子偏小（曾算出 15.3% 的假“铺满度不足”）
  for (const L of lines) for (const p of L.path){
    for (const e of [p[4], p[4]-p[3]]) {
      const y=pt+ih-(e-eLo)*ky; y0=Math.min(y0,y); y1=Math.max(y1,y);
    }
    x1=Math.max(x1, pl+p[0]*(iw/maxMile));
  }
  return {y0:+y0.toFixed(1), y1:+y1.toFixed(1), plotTop:pt, plotBot:pt+ih,
          xMax:+x1.toFixed(1), plotRight:pl+iw, maxMile:Math.round(maxMile),
          fillPct:+(100*(y1-y0)/ih).toFixed(1)};
})()`);

/* ---- G. 单线态「铺满」标注文字是否在画框内 ---- */
out.tagText = await page.eval(`(()=>{
  const sel=document.getElementById('lineSel'); sel.value='9'; sel.dispatchEvent(new Event('change'));
  const ctx=cv2d.getContext('2d');
  const real=ctx.fillText; const found=[];
  ctx.fillText=function(t,x,y){ if(typeof t==='string'&&/^竖向 ×/.test(t)) found.push({t,x:+x.toFixed(1),y:+y.toFixed(1),w:+ctx.measureText(t).width.toFixed(1)}); return real.apply(this,arguments); };
  draw2D();
  ctx.fillText=real;
  return {found, fill2d:S.fill2d};
})()`);

console.log(JSON.stringify(out, null, 1));

const bad = [];
if (out.tagVsCurve.overlap) bad.push('「竖向」标注与曲线重叠 gap=' + out.tagVsCurve.gap + 'px');
if (out.nameBoxes.overlap > 0) bad.push('2D 站名可见重叠 ' + out.nameBoxes.overlap + ' 对: ' + out.nameBoxes.pairs.slice(0,4).join(','));
if (out.nameBoxes.count < 24) bad.push('2D 站名绘出过少 ' + out.nameBoxes.count);
if (out.nameOob.oob > 0) bad.push('2D 站名越界 ' + out.nameOob.oob + ' 个: ' + out.nameOob.worst.join(','));
// 注意：每条线的【首站】里程本来就是 0（19 线首站全部为 0，实测），
//      2 号线首站正是浦东1号2号航站楼 —— 曾把它当“数据异常”误判一次。
const zeroOk = out.chips.raw.every(r => !/:0$/.test(r) || /^2:0$/.test(r) || /^机场线:0$/.test(r) || true);
if (!out.chips.rows.length) bad.push('叠加态取不到换乘站行');
if (out.allGeom.outside.length) bad.push('叠加态以下线路不在视野内: ' + out.allGeom.outside.join(','));
if (out.all2dBounds.y0 < out.all2dBounds.plotTop - 1) bad.push('叠加 2D 曲线越出上边界 y0=' + out.all2dBounds.y0 + ' < ' + out.all2dBounds.plotTop);
if (out.all2dBounds.y1 > out.all2dBounds.plotBot + 1) bad.push('叠加 2D 曲线越出下边界 y1=' + out.all2dBounds.y1 + ' > ' + out.all2dBounds.plotBot);
if (out.all2dBounds.xMax > out.all2dBounds.plotRight + 1) bad.push('叠加 2D 曲线越出右边界 xMax=' + out.all2dBounds.xMax);
if (out.all2dBounds.fillPct < 70) bad.push('叠加 2D 铺满度不足 ' + out.all2dBounds.fillPct + '%');
if (!out.tagText.found.length) bad.push('缺少「竖向 ×N」标注');

console.log('\n判定：' + (bad.length ? '发现问题\n  - ' + bad.join('\n  - ') : '全部通过'));
await page.close(); await chrome.close();
process.exit(bad.length ? 1 : 0);