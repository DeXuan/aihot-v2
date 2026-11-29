// _metro3d/chk_v3.mjs — 本轮三需求专项核验
// 一：下拉选择线路；二：全网叠加；三：纵断面铺满（顶部空白）
import { createRequire } from 'node:module';
const ZLIB = createRequire(import.meta.url)('node:zlib');
const M = await import('../cdp_util.js');
const path = await import('node:path');
const fs = await import('node:fs');

const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
// ⚠️ 必须按脚本自身位置解析：在仓库根执行 path.resolve('index.html') 会指到根目录的
//    站首页（SPA），实测拿到全 null 元素 + 截图全白，误判「页面全坏」。
import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const target = process.env.PROD_URL || ('file:///' + path.resolve(HERE, 'index.html').replace(/\\/g, '/'));
const OUT = path.resolve(HERE, 'shots');
fs.mkdirSync(OUT, { recursive: true });

const { chrome, page } = await M.open(target, {
  chrome: CHROME, viewport: { width: 1440, height: 900, dsf: 1 },
  settleMs: 4200, args: ['--disable-http2', '--allow-file-access-from-files'],
});

const out = {};

/* ---- 需求一：下拉 ---- */
out.sel = await page.eval(`(()=>{
  const sel = document.getElementById('lineSel');
  const wrap = document.getElementById('selWrap');
  const opts = [...sel.options];
  const r = sel.getBoundingClientRect();
  const vis = getComputedStyle(sel).visibility !== 'hidden' && r.width > 40 && r.height > 10;
  return {
    optionCount: opts.length,
    firstValue: opts[0] && opts[0].value,
    firstText: opts[0] && opts[0].textContent,
    sample: opts.slice(0, 4).map(o => o.textContent),
    groups: [...sel.querySelectorAll('optgroup')].length,
    value: sel.value,
    visible: vis,
    rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
    // 顶栏不能因为下拉而溢出
    headerScroll: document.querySelector('header').scrollWidth - document.querySelector('header').clientWidth,
    swBg: getComputedStyle(document.getElementById('selSw')).backgroundImage.slice(0, 40),
    lbtnLeft: document.querySelectorAll('.lbtn').length,
  };
})()`);

/* ---- 需求三：2D 铺满（衡量曲线占可用高度比例） ---- */
out.fill = await page.eval(`(()=>{
  const L = cur();
  const box = cv2d.parentElement;
  const W = box.clientWidth, H = box.clientHeight;
  const isMobile = W < 560;
  const pl = isMobile?34:44, pr = isMobile?12:22, pt = isMobile?18:24, pb = isMobile?30:34;
  const iw = W-pl-pr, ih = H-pt-pb;
  let eLo=1e9, eHi=-1e9;
  for (const p of L.path){ const r=p[4]-p[3]; eLo=Math.min(eLo,p[4],r); eHi=Math.max(eHi,p[4],r); }
  eLo=Math.min(eLo,-6); eHi=Math.max(eHi,6);
  const padE=Math.max(1.6,(eHi-eLo)*0.10); eLo-=padE; eHi+=padE;
  const kx=iw/L.length;
  const ky=Math.min(kx*S.exag, ih/(eHi-eLo));
  // 用当前渲染的实际 ky 反推：扫描画布找出橙线（轨面）的 y 范围
  const dpr = cv2d.width/box.clientWidth;
  const ctx = cv2d.getContext('2d');
  const d = ctx.getImageData(0,0,cv2d.width,cv2d.height).data;
  const CW=cv2d.width, CH=cv2d.height;
  let y0=1e9,y1=-1e9;
  for (let y=0;y<CH;y++) for (let x=0;x<CW;x++){
    const i=(y*CW+x)*4, r=d[i],g=d[i+1],b=d[i+2];
    // 橙 #F5872E
    if (r>190 && g>100 && g<175 && b<90){ if(y<y0)y0=y; if(y>y1)y1=y; }
  }
  const railPx = (y1-y0)/dpr;
  return {W,H,ih,railPx:+railPx.toFixed(1), fillPct:+(100*railPx/ih).toFixed(1),
          isMobile, eLo:+eLo.toFixed(1), eHi:+eHi.toFixed(1)};
})()`);

/* ---- 需求三：关闭铺满后比例回落到严格夸张 ---- */
out.fillOff = await page.eval(`(()=>{
  document.getElementById('btnFill').click();
  const L = cur();
  const box = cv2d.parentElement;
  const W = box.clientWidth, H = box.clientHeight;
  const pl=44,pr=22,pt=24,pb=34, iw=W-pl-pr, ih=H-pt-pb;
  let eLo=1e9,eHi=-1e9;
  for (const p of L.path){ const r=p[4]-p[3]; eLo=Math.min(eLo,p[4],r); eHi=Math.max(eHi,p[4],r); }
  eLo=Math.min(eLo,-6); eHi=Math.max(eHi,6);
  const padE=Math.max(1.6,(eHi-eLo)*0.10); eLo-=padE; eHi+=padE;
  const kx=iw/L.length, ky=Math.min(kx*S.exag, ih/(eHi-eLo));
  const spanPx = (eHi-eLo)*ky;
  document.getElementById('btnFill').click();   // 复位
  return {fillPct:+(100*spanPx/ih).toFixed(1), effExag:Math.round(ky/kx), exag:S.exag};
})()`);

/* ---- 需求二：切到全网叠加 ---- */
out.allMode = await page.eval(`(()=>{
  const sel = document.getElementById('lineSel');
  sel.value = '__ALL__';
  sel.dispatchEvent(new Event('change'));
  return {
    ref: S.ref,
    isAll: isAll(),
    curNull: cur() === null,
    selVal: sel.value,
    wrapAllClass: document.getElementById('selWrap').classList.contains('all'),
    stat: document.getElementById('statLine').textContent.trim(),
    hd2d: document.getElementById('hd2d').textContent,
    hd3d: document.getElementById('hd3d').textContent,
    statStations: allStations().length,
    hubs: allHubs().length,
    hubRows: allHubRows().length,
    tubes: gTube.children.length,
    sites: gSite.children.length,
    labels: labelLayer.children.length,
    cursorPos: gCursor.children[0] ? [
      +gCursor.children[0].position.x.toFixed(2),
      +gCursor.children[0].position.y.toFixed(2),
      +gCursor.children[0].position.z.toFixed(2)] : null,
    bb: (()=>{const b=viewBBox();return {w:+b.w.toFixed(1),h:+b.h.toFixed(1)};})(),
    camDist: +S.cam.dist.toFixed(1),
    cutInfo: document.getElementById('cutInfo').textContent.replace(/\\s+/g,' ').trim().slice(0,90),
    rowAllDis: document.querySelector('[data-layer=allStations]').classList.contains('dis'),
    // 色块必须在【全网态】取样：单线态本来就该是线路纯色，之前在全网切换前取
    // 样导致「未切换」假失败
    swBgAll: getComputedStyle(document.getElementById('selSw')).backgroundImage.slice(0, 40),
    swBgBack: null,
  };
})()`);

/* ---- 叠加态：19 条线是否都在 2D 里画出来（按 19 种主色统计像素） ---- */
out.allColors = await page.eval(`(()=>{
  const ctx = cv2d.getContext('2d');
  const d = ctx.getImageData(0,0,cv2d.width,cv2d.height).data;
  const CW=cv2d.width, CH=cv2d.height;
  const hex = h => [parseInt(h.slice(1,3),16),parseInt(h.slice(3,5),16),parseInt(h.slice(5,7),16)];
  const hit = [];
  const miss = [];
  for (const l of DATA.lines){
    const [R,G,B] = hex(l.color);
    let n=0;
    for (let y=0;y<CH;y+=2) for (let x=0;x<CW;x+=2){
      const i=(y*CW+x)*4;
      if (Math.abs(d[i]-R)<26 && Math.abs(d[i+1]-G)<26 && Math.abs(d[i+2]-B)<26) n++;
    }
    (n>=6 ? hit : miss).push(l.ref + ':' + n);
  }
  return {hit, miss, lines: DATA.lines.length};
})()`);

/* ---- 叠加态渲染像素：3D 不能是空的 ---- */
await page.eval(`(()=>{ S.cut=0; document.getElementById('cut').value=0; updateCursor(); updateCutInfo(); draw2D(); renderer.render(scene, activeCam); })()`);
await M.wait(600);
const shotAll = path.join(OUT, 'v3-all.png');
await page.screenshot(shotAll);
out.pxAll = analyze(shotAll);

/* ---- 回到单线：下拉是否恢复、2D 是否正常 ---- */
out.backSingle = await page.eval(`(()=>{
  const sel = document.getElementById('lineSel');
  sel.value = '2';
  sel.dispatchEvent(new Event('change'));
  return {
    ref:S.ref, isAll:isAll(), selVal:sel.value,
    wrapAllClass: document.getElementById('selWrap').classList.contains('all'),
    stat:document.getElementById('statLine').textContent.trim().slice(0,80),
    hd2d:document.getElementById('hd2d').textContent,
    stations:cur().stations.length,
    tubes:gTube.children.length,
    labels:labelLayer.children.length,
    rowAllDis:document.querySelector('[data-layer=allStations]').classList.contains('dis'),
  };
})()`);
await M.wait(500);
const shot2 = path.join(OUT, 'v3-line2.png');
await page.screenshot(shot2);
out.px2 = analyze(shot2);

/* ---- 19 条线逐一切换不报错 + 2D 铺满比例都达标 ---- */
out.each = await page.eval(`(()=>{
  const res=[];
  for (const l of DATA.lines){
    const sel=document.getElementById('lineSel');
    sel.value=l.ref; sel.dispatchEvent(new Event('change'));
    const box=cv2d.parentElement;
    const W=box.clientWidth,H=box.clientHeight;
    const pl=44,pr=22,pt=24,pb=34,iw=W-pl-pr,ih=H-pt-pb;
    let eLo=1e9,eHi=-1e9;
    for (const p of cur().path){const r=p[4]-p[3];eLo=Math.min(eLo,p[4],r);eHi=Math.max(eHi,p[4],r);}
    eLo=Math.min(eLo,-6);eHi=Math.max(eHi,6);
    const padE=Math.max(1.6,(eHi-eLo)*0.10);eLo-=padE;eHi+=padE;
    const ky=(S.fill2d? ih/(eHi-eLo) : Math.min(iw/cur().length*S.exag, ih/(eHi-eLo)));
    res.push({ref:l.ref, fillPct:+(100*(eHi-eLo)*ky/ih).toFixed(0), labels:labelLayer.children.length});
  }
  return res;
})()`);

/* ---- 全网态深链再来一次（模拟 reload） ---- */
await page.eval(`(()=>{ const s=document.getElementById('lineSel'); s.value='__ALL__'; s.dispatchEvent(new Event('change')); })()`);
await M.wait(400);
out.allAgain = await page.eval(`(()=>({
  tubes:gTube.children.length, sites:gSite.children.length,
  labels:labelLayer.children.length, err: window.__lastErr||null
}))()`);

console.log(JSON.stringify(out, null, 1));

const bad = [];
/* 需求一 */
if (out.sel.optionCount !== 20) bad.push('下拉应有 20 项（全网+19线），实为 ' + out.sel.optionCount);
if (out.sel.firstValue !== '__ALL__') bad.push('首项不是全网叠加');
if (!out.sel.visible) bad.push('下拉不可见 rect=' + JSON.stringify(out.sel.rect));
if (out.sel.lbtnLeft !== 0) bad.push('旧 .lbtn 残留 ' + out.sel.lbtnLeft);
if (out.sel.headerScroll > 1) bad.push('顶栏横向溢出 ' + out.sel.headerScroll);
if (!/linear-gradient/.test(out.allMode.swBgAll)) bad.push('全网色块未切换成多色渐变: ' + out.allMode.swBgAll);
if (/linear-gradient/.test(out.sel.swBg)) bad.push('单线态色块不该是渐变: ' + out.sel.swBg);
/* 需求三 */
if (out.fill.fillPct < 70) bad.push('2D 铺满度不足 ' + out.fill.fillPct + '%（可用高 ' + out.fill.ih + 'px，曲线仅 ' + out.fill.railPx + 'px）');
if (out.fillOff.fillPct > out.fill.fillPct) bad.push('关闭铺满后反而更满，逻辑颠倒');
if (out.fillOff.fillPct < 5 || out.fillOff.fillPct > 40) bad.push('关闭铺满后应为严格夸张的窄幅 ' + out.fillOff.fillPct + '%');
/* 需求二 */
if (!out.allMode.isAll) bad.push('未进入全网叠加');
if (!out.allMode.curNull) bad.push('叠加态 cur() 应返回 null');
if (!out.allMode.wrapAllClass) bad.push('叠加态下拉描边未切换');
if (out.allMode.statStations !== 398) bad.push('唯一站应为 398，实为 ' + out.allMode.statStations);
if (out.allMode.hubs !== 90) bad.push('换乘枢纽应为 90，实为 ' + out.allMode.hubs);
if (out.allMode.hubRows !== 202) bad.push('换乘站行应为 202，实为 ' + out.allMode.hubRows);
if (out.allMode.tubes < 38) bad.push('叠加态隧道管应 ≥38（19线×(管+地线)），实为 ' + out.allMode.tubes);
if (out.allMode.sites < 80) bad.push('叠加态换乘站球应 ≥80，实为 ' + out.allMode.sites);
if (!/全网叠加/.test(out.allMode.stat)) bad.push('顶栏未显示全网统计: ' + out.allMode.stat);
if (!out.allMode.cursorPos) bad.push('叠加态无剖切游标');
if (!/换乘/.test(out.allMode.cutInfo)) bad.push('叠加态剖切信息缺换乘字段: ' + out.allMode.cutInfo);
if (out.allMode.rowAllDis) bad.push('全网普通站图层在叠加态应为可用');
if (out.allColors.miss.length) bad.push('2D 叠加缺线路颜色: ' + out.allColors.miss.join(' '));
if (out.pxAll.p3.nonbgPct < 4) bad.push('叠加态 3D 几乎空白 nonbg=' + out.pxAll.p3.nonbgPct + '%');
/* 回单线 */
if (out.backSingle.isAll) bad.push('未能退出叠加态');
if (out.backSingle.wrapAllClass) bad.push('退出叠加态后描边未复位');
if (!out.backSingle.rowAllDis) bad.push('单线态全网普通站图层应置灰');
if (out.backSingle.labels !== out.backSingle.stations) bad.push('单线态标签数应等于站数 ' + out.backSingle.labels + '/' + out.backSingle.stations);
if (out.px2.p3.nonbgPct < 4) bad.push('单线 3D 几乎空白 nonbg=' + out.px2.p3.nonbgPct + '%');
if (!out.px2.p2) bad.push('2D 无像素');
/* 逐线 */
const weak = out.each.filter(x => x.fillPct < 70);
if (weak.length) bad.push('以下线路铺满度不足: ' + weak.map(x => x.ref + ':' + x.fillPct + '%').join(','));
const noLab = out.each.filter(x => x.labels < 2);
if (noLab.length) bad.push('以下线路无标签: ' + noLab.map(x => x.ref).join(','));
if (out.allAgain.tubes !== out.allMode.tubes) bad.push('二次进入叠加态 tube 数不一致 ' + out.allAgain.tubes + ' vs ' + out.allMode.tubes);
if (out.allAgain.labels !== out.allMode.labels) bad.push('二次进入叠加态标签数不一致');
/* 叠加态站点图元必须 = 90 枢纽球 + 90 层梯柱 + 90 深端圆片 = 270。
   曾每线一球 = 382（202 球 + 180 柱）、19 种线路主色 → 用户反馈"一堆各种颜色小球"。 */
if (out.allMode.sites !== 270) bad.push('叠加态站点图元应为 270（90球+90柱+90片），实为 ' + out.allMode.sites);
if (out.allAgain.sites !== 270) bad.push('二次进入叠加态站点图元应为 270，实为 ' + out.allAgain.sites);

console.log('\n判定：' + (bad.length ? '发现问题\n  - ' + bad.join('\n  - ') : '全部通过'));
await page.close(); await chrome.close();
process.exit(bad.length ? 1 : 0);

function analyze(file) {
  const { width, height, data } = decodePNG(fs.readFileSync(file));
  const px = (x, y) => { const i = (y * width + x) * 4; return [data[i], data[i+1], data[i+2]]; };
  function scan(x0, x1, y0, y1) {
    let tot = 0, nonbg = 0;
    for (let y = y0; y < y1; y += 2) for (let x = x0; x < x1; x += 2) {
      const [r, g, b] = px(x, y); tot++;
      if (!(r < 14 && g < 20 && b < 32)) nonbg++;
    }
    return { nonbgPct: +(100 * nonbg / Math.max(1, tot)).toFixed(1), total: tot };
  }
  return { w: width, h: height, p3: scan(0, 630, 56, height - 36), p2: scan(630, width - 228, 56, height - 36) };
}

function decodePNG(buf) {
  let p = 8, width = 0, height = 0, bitDepth = 8, colorType = 6;
  const idat = [];
  while (p < buf.length) {
    const len = buf.readUInt32BE(p); p += 4;
    const type = buf.toString('ascii', p, p + 4); p += 4;
    const chunk = buf.subarray(p, p + len); p += len + 4;
    if (type === 'IHDR') { width = chunk.readUInt32BE(0); height = chunk.readUInt32BE(4); bitDepth = chunk[8]; colorType = chunk[9]; }
    else if (type === 'IDAT') idat.push(chunk);
    else if (type === 'IEND') break;
  }
  const raw = ZLIB.inflateSync(Buffer.concat(idat));
  const bpp = colorType === 6 ? 4 : 3;
  const stride = width * bpp;
  const out = Buffer.alloc(width * height * 4);
  let prev = Buffer.alloc(stride), off = 0;
  for (let y = 0; y < height; y++) {
    const ft = raw[off++];
    const line = raw.subarray(off, off + stride); off += stride;
    const cur = Buffer.alloc(stride);
    for (let i = 0; i < stride; i++) {
      const a = i >= bpp ? cur[i - bpp] : 0, b = prev[i], c = i >= bpp ? prev[i - bpp] : 0;
      let v = line[i];
      if (ft === 1) v += a; else if (ft === 2) v += b;
      else if (ft === 3) v += ((a + b) >> 1);
      else if (ft === 4) { const pp = a + b - c, pa = Math.abs(pp - a), pb = Math.abs(pp - b), pc = Math.abs(pp - c); v += (pa <= pb && pa <= pc) ? a : (pb <= pc ? b : c); }
      cur[i] = v & 255;
    }
    for (let x = 0; x < width; x++) { const o = (y * width + x) * 4, s = x * bpp; out[o] = cur[s]; out[o+1] = cur[s+1]; out[o+2] = cur[s+2]; out[o+3] = bpp === 4 ? cur[s+3] : 255; }
    prev = cur;
  }
  return { width, height, data: out };
}