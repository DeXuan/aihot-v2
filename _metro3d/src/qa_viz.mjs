// _metro3d/qa_viz.mjs — 纵断面工程图 E2E
// 覆盖：加载、19 线切换、双视图同步、夸张系数、剖切游标、图层开关、3D 渲染像素、移动端
import { createRequire } from 'node:module';
const ZLIB = createRequire(import.meta.url)('node:zlib');
const M = await import('../cdp_util.js');
const path = await import('node:path');
const fs = await import('node:fs');

const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
// ⚠️ 必须按脚本自身位置解析（同 chk_v3）：写死 'index.html' 在仓库根执行会指到站首页，
//    写死 '_metro3d/index.html' 在本目录执行就指向不存在的 _metro3d/_metro3d/index.html。
//    曾因此在串联跑回归时整条 0/6 假失败。
import { fileURLToPath } from 'node:url';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const target = process.env.METRO_PAGE || ('file:///' + path.resolve(HERE, 'index.html').replace(/\\/g, '/'));
const OUT = path.resolve(HERE, 'shots');
fs.mkdirSync(OUT, { recursive: true });

let pass = 0, fail = 0;
const fails = [];
function ok(name, cond, info) {
  if (cond) { pass++; console.log('  ✓ ' + name + (info ? '  ' + info : '')); }
  else { fail++; fails.push(name + (info ? '  ' + info : '')); console.log('  ✗ ' + name + (info ? '  ' + info : '')); }
}

const { chrome, page } = await M.open(target, {
  chrome: CHROME, viewport: { width: 1440, height: 900, dsf: 1 },
  settleMs: 4200, args: ['--disable-http2', '--allow-file-access-from-files'],
});

/* 用 PNG 直接分析像素（不依赖 readPixels / 视觉模型） */
function analyzePanes(file, splitX = 630) {
  const buf = fs.readFileSync(file);
  // 解析 PNG：只支持 8bit RGB/RGBA，Chrome 截图通常为 RGBA
  const { width, height, data } = decodePNG(buf);
  const px = (x, y) => {
    const i = (y * width + x) * 4;
    return [data[i], data[i + 1], data[i + 2], data[i + 3]];
  };
  function scan(x0, x1, y0, y1) {
    let tot = 0, nonbg = 0, cyan = 0, bright = 0, orange = 0, blue = 0;
    for (let y = y0; y < y1; y += 2) {
      for (let x = x0; x < x1; x += 2) {
        const [r, g, b] = px(x, y);
        tot++;
        const isBg = r < 14 && g < 20 && b < 32;
        if (!isBg) nonbg++;
        if (b > 165 && g > 135 && r < 170 && b >= g) cyan++;
        if (r > 195 && g > 195 && b > 195) bright++;
        if (r > 185 && g > 85 && g < 195 && b < 115) orange++;
        if (b > 115 && b > r + 35 && g > 85) blue++;
      }
    }
    return {
      nonbgPct: +(100 * nonbg / Math.max(1, tot)).toFixed(1),
      cyanPx: cyan, brightPx: bright, orangePx: orange, bluePx: blue, total: tot,
    };
  }
  return {
    w: width, h: height,
    p3: scan(0, splitX, 56, height - 36),
    p2: scan(splitX, Math.min(width, splitX + 560), 56, height - 36),
  };
}

try {
  /* ---------- 1. 基础加载 ---------- */
  const base = await page.eval(`(()=>{
    const D = window.__METRO__;
    return {
      hasThree: typeof THREE !== 'undefined',
      lines: D ? D.lines.length : 0,
      stations: D ? D.meta.stationCount : 0,
      cur: document.getElementById('statLine').textContent.trim(),
      cv3d: [cv3d.width, cv3d.height],
      cv2d: [cv2d.width, cv2d.height],
      loadingHidden: document.getElementById('loading').classList.contains('hide'),
    };
  })()`);
  ok('页面加载无异常', !base.__exc, base.__exc || '');
  ok('Three.js 可用', base.hasThree);
  ok('载入 19 条线路', base.lines === 19, 'lines=' + base.lines);
  ok('载入 510 站', base.stations === 510, 'stations=' + base.stations);
  ok('默认 9 号线', /9 号线/.test(base.cur), base.cur);
  ok('3D 画布已分配尺寸', base.cv3d[0] > 400 && base.cv3d[1] > 300, base.cv3d.join('x'));
  ok('2D 画布已分配尺寸', base.cv2d[0] > 300 && base.cv2d[1] > 200, base.cv2d.join('x'));
  ok('加载遮罩已隐藏', base.loadingHidden);

  /* ---------- 2. 3D 实际渲染出像素（截图后按区域分析；readPixels 在未开
       preserveDrawingBuffer 时读到空缓冲，是假阴性，不能作为判据） ---------- */
  const shot = path.join(OUT, 'viz-probe.png');
  await page.screenshot(shot);
  const render = analyzePanes(shot);
  ok('3D 区域已绘出内容', render.p3.nonbgPct > 8, `非背景 ${render.p3.nonbgPct}%`);
  ok('3D 出现线路主色（#71C5E8）', render.p3.cyanPx > 200, 'cyan=' + render.p3.cyanPx);
  ok('3D 出现白/红站点球', render.p3.brightPx > 60, 'bright=' + render.p3.brightPx);

  /* ---------- 3. 网格与地层图元存在 ---------- */
  const objs = await page.eval(`(()=>{
    let meshes=0, lines=0;
    scene.traverse(o=>{ if(o.isMesh) meshes++; if(o.isLineSegments||o.isLine) lines++; });
    return {meshes, lines, grid: gGrid.children.length, strata: gStrata.children.length,
            tube: gTube.children.length, site: gSite.children.length,
            cursor: gCursor.children.length, labels: labelEls.length};
  })()`);
  ok('场景含网格体', objs.meshes >= 3, 'meshes=' + objs.meshes);
  ok('地层参考面已生成', objs.strata >= 6, 'children=' + objs.strata);
  ok('地面网格已生成', objs.grid >= 1);
  ok('隧道+地面线已生成', objs.tube >= 2, 'children=' + objs.tube);
  ok('34 个站点球体', objs.site === 34, 'site=' + objs.site);
  ok('剖切游标存在', objs.cursor >= 1);
  ok('3D 标签渲染 34 个', objs.labels === 34, 'labels=' + objs.labels);

  /* ---------- 4. 2D 剖面绘出两条线 ---------- */
  const prof = await page.eval(`(()=>{
    const L = BYREF['9'];
    let lo=1e9, hi=-1e9;
    for (const p of L.path){ const r=p[4]-p[3]; lo=Math.min(lo,p[4],r); hi=Math.max(hi,p[4],r); }
    return {len:L.length, stations:L.stations.length, path:L.path.length,
            elevLo:+lo.toFixed(1), elevHi:+hi.toFixed(1),
            maxBurial:L.maxBurial, deepest:L.deepest,
            xp: L.stations.filter(s=>s.xp&&s.xp.length).map(s=>s.name)};
  })()`);
  ok('9 号线 64.1 km', Math.abs(prof.len - 64130) < 60, prof.len + ' m');
  ok('9 号线 34 站', prof.stations === 34);
  ok('最深站 = 宜山路', prof.deepest === '宜山路', `${prof.deepest} ${prof.maxBurial}m`);
  ok('宜山路埋深 30.5 m', Math.abs(prof.maxBurial - 30.5) < 0.2, prof.maxBurial + ' m');
  ok('识别出换乘站', prof.xp.length >= 9, prof.xp.length + ' 个: ' + prof.xp.slice(0,6).join(' '));

  /* ---------- 4b. 越江段与开通时间 ---------- */
  const rv = await page.eval(`(()=>{
    const L = BYREF['9'];
    const cm = L.riverCross[0][0];
    const [s0, s1] = L.riverSpans[0];
    // 谷底：越江中心 ±300 m 内最大埋深
    let peak = -1e9, peakMile = 0;
    for (const p of L.path){
      if (Math.abs(p[0]-cm) < 300 && p[3] > peak){ peak = p[3]; peakMile = p[0]; }
    }
    // 岸边基线：越江色带两端外沿（即江水两岸）的最小埋深
    let base = 1e9;
    for (const p of L.path){
      if ((Math.abs(p[0]-s0) < 120 || Math.abs(p[0]-s1) < 120) && p[3] < base) base = p[3];
    }
    const openCount = DATA.lines.filter(l=>!!l.opened).length;
    return {spans:L.riverSpans, cross:L.riverCross, peak:+peak.toFixed(1), peakMile:+peakMile.toFixed(0),
            base:+base.toFixed(1), drop:+(peak-base).toFixed(1), opened:L.opened, openCount,
            head:document.getElementById('statLine').textContent.trim()};
  })()`);
  ok('9 号线有且仅有一处越江', rv.spans.length === 1 && rv.cross.length === 1,
     JSON.stringify(rv.cross));
  /* 越江点归属区间：不能用硬编码里程。
     里程已统一到「首站=0」基准（此前 geom_cache 的 OSM 绝对里程差常数 base，
     9 号线 base=427.4 → 旧断言写死的 18976 实际对应新数轴 18549.1）。
     正解是按站点序列动态定位越江点落在哪两站之间 —— 更稳，且语义更明确：
     9 号线越江应发生在「商城路（浦东）→ 小南门（浦西）」之间。 */
  const rvSeg = await page.eval(`(()=>{
    const L = BYREF['9'];
    const cm = L.riverCross[0][0];
    const st = L.stations.map(s=>[s.mile, s.name]).sort((a,b)=>a[0]-b[0]);
    let lo = null, hi = null;
    for (let i = 1; i < st.length; i++){
      if (st[i-1][0] <= cm && cm <= st[i][0]) { lo = st[i-1]; hi = st[i]; break; }
    }
    return { cm:+cm.toFixed(1), lo: lo ? lo[1] : null, loM: lo ? +lo[0].toFixed(0) : null,
             hi: hi ? hi[1] : null, hiM: hi ? +hi[0].toFixed(0) : null };
  })()`);
  ok('越江点落在 商城路—小南门 之间',
     rvSeg.lo === '商城路' && rvSeg.hi === '小南门',
     `${rvSeg.cm}m 落在 ${rvSeg.lo}(${rvSeg.loM}m)—${rvSeg.hi}(${rvSeg.hiM}m)`);
  ok('越江段出现明显埋深低谷', rv.drop >= 4.0,
     `谷底 ${rv.peak} m @ ${rv.peakMile} m vs 两岸 ${rv.base} m，下沉 ${rv.drop} m`);
  ok('19 条线路均有开通时间', rv.openCount === 19, 'openCount=' + rv.openCount);
  ok('顶栏显示开通时间', /2007-12-29/.test(rv.head), rv.head);
  ok('顶栏显示越江处数', /越江/.test(rv.head), rv.head);

  const shot2 = path.join(OUT, 'viz-probe2d.png');
  await page.screenshot(shot2);
  const r2 = analyzePanes(shot2);
  ok('2D 绘出蓝色地面线', r2.p2.bluePx > 150, 'blue=' + r2.p2.bluePx);
  ok('2D 绘出橙色轨面线', r2.p2.orangePx > 100, 'orange=' + r2.p2.orangePx);

  // 越江段色带：指向黄浦江越江区间，检查该列区域出现青色底纹
  const bandHit = await page.eval(`(()=>{
    const c = cv2d.getContext('2d');
    const d = c.getImageData(0,0,cv2d.width,cv2d.height).data;
    const W = cv2d.width, H = cv2d.height;
    let teal = 0;
    for (let i=0;i<d.length;i+=4){
      const r=d[i], g=d[i+1], b=d[i+2], a=d[i+3];
      if (a<6) continue;
      if (b>90 && g>80 && b>=r+30 && g>=r+18 && r<110) teal++;
    }
    return teal;
  })()`);
  ok('2D 画出越江段青色色带', bandHit > 400, 'teal=' + bandHit);

  /* ---------- 4c. 3D 江面与越江标记 ---------- */
  const riv3 = await page.eval(`(()=>{
    const kids = gRiver.children.map(c=>({type:c.type,
      verts: c.geometry&&c.geometry.attributes ? c.geometry.attributes.position.count : 0,
      y:+c.position.y.toFixed(3)}));
    const L = cur();
    document.querySelector('[data-layer=river]').click();
    const off = gRiver.children.length;
    document.querySelector('[data-layer=river]').click();
    const on = gRiver.children.length;
    return {n:kids.length, kids, off, on, waterPts: DATA.water ? DATA.water.pts.length : 0,
            crosses: (L.riverCross||[]).length};
  })()`);
  ok('3D 绘出黄浦江江面（OSM 河道几何）', riv3.waterPts === 171 && riv3.kids[0].verts > 300,
     `水点 ${riv3.waterPts}，江面 ${riv3.kids[0].verts} 顶点`);
  ok('3D 越江点出现光柱', riv3.n === 1 + riv3.crosses, `children=${riv3.n} crosses=${riv3.crosses}`);
  ok('江面图层可开关', riv3.off === 0 && riv3.on === riv3.n, `${riv3.n}→${riv3.off}→${riv3.on}`);

  /* ---------- 5. 剖切滑块同步 ---------- */
  await page.eval(`(()=>{ const c=document.getElementById('cut'); c.value=500; c.dispatchEvent(new Event('input',{bubbles:true})); return 1; })()`);
  await M.wait(180);
  const cutMid = await page.eval(`(()=>{
    const p = cutPoint();
    const L = BYREF['9'];
    const mid = L.length/2;
    return {mile:+p.mile.toFixed(0), target:+mid.toFixed(0), burial:p.burial,
            info: document.getElementById('cutInfo').textContent.trim(),
            label: document.getElementById('cutVal').textContent,
            cursorY: +gCursor.children[0].position.y.toFixed(3)};
  })()`);
  ok('剖切定位到线路中点', Math.abs(cutMid.mile - cutMid.target) < 1200, `${cutMid.mile} vs ${cutMid.target}`);
  ok('剖切信息卡更新', /km/.test(cutMid.info) && /埋深/.test(cutMid.info), cutMid.info);
  ok('滑块百分比 = 50%', cutMid.label === '50.0%', cutMid.label);
  ok('3D 游标随之移动', Math.abs(cutMid.cursorY) > 0.01, 'y=' + cutMid.cursorY);

  // 0% 与 100%
  for (const [v, name] of [[0, '起点'], [1000, '终点']]) {
    await page.eval(`(()=>{ const c=document.getElementById('cut'); c.value=${v}; c.dispatchEvent(new Event('input',{bubbles:true})); return 1; })()`);
    await M.wait(120);
  }
  const cutEnd = await page.eval(`cutPoint().mile`);
  ok('剖切可达终点', Math.abs(cutEnd - 64130) < 1500, cutEnd + ' m');

  /* ---------- 6. 夸张系数 ---------- */
  await page.eval(`(()=>{ const c=document.getElementById('cut'); c.value=500; c.dispatchEvent(new Event('input',{bubbles:true}));
    const e=document.getElementById('exag'); e.value=300; e.dispatchEvent(new Event('input',{bubbles:true})); return 1; })()`);
  await M.wait(320);
  const ex1 = await page.eval(`(()=>({exag:S.exag, label:document.getElementById('exagVal').textContent,
    cursorY:+gCursor.children[0].position.y.toFixed(4), strataY:gStrata.children.map(c=>+c.position.y.toFixed(3))}))()`);
  await page.eval(`(()=>{ const e=document.getElementById('exag'); e.value=40; e.dispatchEvent(new Event('input',{bubbles:true})); return 1; })()`);
  await M.wait(320);
  const ex2 = await page.eval(`(()=>({exag:S.exag, cursorY:+gCursor.children[0].position.y.toFixed(4)}))()`);
  ok('夸张系数 300 生效', ex1.exag === 300 && ex1.label === '×300', ex1.label);
  ok('夸张 300 时游标纵向位移更大', Math.abs(ex1.cursorY) > Math.abs(ex2.cursorY) * 3,
     `300→${ex1.cursorY}  40→${ex2.cursorY}`);
  ok('地层参考面随夸张展开', Math.abs(ex1.strataY[2]) > 0.05, 'y=' + ex1.strataY.slice(0,4).join(','));

  /* ---------- 7. 图层开关 ---------- */
  const layerBefore = await page.eval(`({grid:gGrid.children.length, labels:labelEls.length})`);
  await page.eval(`(()=>{ document.querySelector('[data-layer=grid]').click(); return 1; })()`);
  await M.wait(220);
  const gridOff = await page.eval(`({grid:gGrid.children.length})`);
  await page.eval(`(()=>{ document.querySelector('[data-layer=grid]').click(); return 1; })()`);
  await M.wait(220);
  const gridOn = await page.eval(`({grid:gGrid.children.length})`);
  ok('关闭网格图层', gridBefore100(layerBefore) && gridOff.grid === 0, 'before=' + layerBefore.grid + ' after=' + gridOff.grid);
  ok('重开网格图层', gridOn.grid >= 1, 'grid=' + gridOn.grid);
  function gridBefore100(o) { return o.grid >= 1; }

  await page.eval(`(()=>{ document.querySelector('[data-layer=labels]').click(); return 1; })()`);
  await M.wait(200);
  const labOff = await page.eval(`labelEls.length`);
  await page.eval(`(()=>{ document.querySelector('[data-layer=labels]').click(); return 1; })()`);
  await M.wait(200);
  const labOn = await page.eval(`labelEls.length`);
  ok('关闭站点标注', labOff === 0, 'labels=' + labOff);
  ok('重开站点标注', labOn === 34, 'labels=' + labOn);

  /* ---------- 8. 视图切换 ---------- */
  await page.eval(`(()=>{ document.querySelector('[data-view=top]').click(); return 1; })()`);
  await M.wait(300);
  const topV = await page.eval(`({view:S.view, isOrtho: activeCam === camO, ph:+S.cam.ph.toFixed(2)})`);
  ok('切到正交俯视', topV.view === 'top' && topV.isOrtho, 'ph=' + topV.ph);
  await page.screenshot(path.join(OUT, 'viz-top.png'));

  await page.eval(`(()=>{ document.querySelector('[data-view=side]').click(); return 1; })()`);
  await M.wait(300);
  const sideV = await page.eval(`({view:S.view, isOrtho: activeCam === camO, ph:+S.cam.ph.toFixed(2)})`);
  ok('切到侧视纵断面', sideV.view === 'side' && sideV.isOrtho, 'ph=' + sideV.ph);
  await page.screenshot(path.join(OUT, 'viz-side.png'));

  await page.eval(`(()=>{ document.querySelector('[data-view=persp]').click(); return 1; })()`);
  await M.wait(300);
  const perV = await page.eval(`({view:S.view, isPersp: activeCam === camP})`);
  ok('切回透视漫游', perV.view === 'persp' && perV.isPersp);
  await page.screenshot(path.join(OUT, 'viz-persp.png'));

  /* ---------- 9. 线路切换 ---------- */
  const refs = ['1', '2', '11', '市域机场线'];
  for (const ref of refs) {
    // 线路选择已改为下拉：旧 .lbtn 按钮组已删除，断言必须走 select
    await page.eval(`(()=>{ const s=document.getElementById('lineSel'); s.value='${ref}'; s.dispatchEvent(new Event('change')); return 1; })()`);
    await M.wait(500);
    const st = await page.eval(`(()=>{ const L=cur(); return {ref:S.ref, name:L.name, km:+(L.length/1000).toFixed(1),
      st:L.stations.length, site:gSite.children.length, labels:labelEls.length, maxB:L.maxBurial,
      deepest:L.deepest, head:document.getElementById('statLine').textContent.trim()}; })()`);
    ok(`切换到 ${ref}`, st.ref === ref, `${st.name} ${st.km}km ${st.st}站 最深${st.deepest}${st.maxB}m`);
    ok(`${ref} 站点球体数一致`, st.site === st.st, `site=${st.site} st=${st.st}`);
  }
  await page.eval(`(()=>{ const s=document.getElementById('lineSel'); s.value='9'; s.dispatchEvent(new Event('change')); return 1; })()`);
  await M.wait(500);

  /* ---------- 10. 键盘/交互（3D 拖拽改变相机） ---------- */
  const camA = await page.eval(`({th:+S.cam.th.toFixed(4), ph:+S.cam.ph.toFixed(4)})`);
  await page.eval(`(()=>{ S.cam.th += 0.4; S.cam.ph += 0.1; applyCam(); return 1; })()`);
  await M.wait(150);
  const camB = await page.eval(`({th:+S.cam.th.toFixed(4), ph:+S.cam.ph.toFixed(4)})`);
  ok('相机参数可变更并生效', camB.th !== camA.th, `${camA.th} → ${camB.th}`);

  /* ---------- 11. 无 JS 错误 ---------- */
  const errs = page.harvest();
  const realErr = (errs.pageErrors || []).filter(e => !/favicon|ResizeObserver/i.test(e));
  ok('无未捕获 JS 异常', realErr.length === 0, realErr.slice(0, 2).join(' | '));
  const realCon = (errs.consoleErrors || []).filter(e => !/favicon|Download the React/i.test(e));
  ok('无 console 报错', realCon.length === 0, realCon.slice(0, 2).join(' | '));

  /* ---------- 12. 移动端 ---------- */
  await page.setViewport(390, 844, 2, true);
  await page.eval(`window.dispatchEvent(new Event('resize'))`);
  await M.wait(700);
  const mob = await page.eval(`(()=>{
    const p3=document.getElementById('pane3d'), p2=document.getElementById('pane2d');
    const r3=p3.getBoundingClientRect(), r2=p2.getBoundingClientRect();
    return {
      vw: innerWidth, vh: innerHeight,
      stacked: r2.top >= r3.bottom - 2,
      h3: Math.round(r3.height), h2: Math.round(r2.height),
      mtoggle: getComputedStyle(document.getElementById('mtoggle')).display,
      panelPos: getComputedStyle(document.getElementById('panel')).position,
      overflowX: document.documentElement.scrollWidth - innerWidth,
      cw3: [cv3d.width, cv3d.height], cw2: [cv2d.width, cv2d.height],
    };
  })()`);
  ok('移动端双视图上下堆叠', mob.stacked, `3D ${mob.h3}px / 2D ${mob.h2}px`);
  ok('移动端无横向溢出', mob.overflowX <= 0, 'overflow=' + mob.overflowX);
  ok('移动端出菜单按钮', mob.mtoggle !== 'none', mob.mtoggle);
  ok('移动端面板转底部抽屉', mob.panelPos === 'fixed', mob.panelPos);
  await page.screenshot(path.join(OUT, 'viz-mobile.png'));

  // 打开抽屉
  await page.eval(`document.getElementById('mtoggle').click()`);
  await M.wait(420);
  const drawer = await page.eval(`(()=>{ const p=document.getElementById('panel'); const r=p.getBoundingClientRect();
    return {open:p.classList.contains('open'), top:Math.round(r.top), h:Math.round(r.height), vh:innerHeight,
            covered: r.top < innerHeight - 80}; })()`);
  ok('抽屉可展开', drawer.open, `top=${drawer.top} h=${drawer.h}`);
  ok('抽屉在视口内', drawer.top > 0 && drawer.top < drawer.vh, `top=${drawer.top}/${drawer.vh}`);
  await page.screenshot(path.join(OUT, 'viz-mobile-drawer.png'));
  await page.eval(`document.getElementById('mtoggle').click()`);
  await M.wait(300);

  // 移动端 2D 剖面重绘
  const mob2d = await page.eval(`(()=>{
    const c=cv2d.getContext('2d');
    const d=c.getImageData(0,0,cv2d.width,cv2d.height).data;
    let o=0,b=0;
    for(let i=0;i<d.length;i+=4){const r=d[i],g=d[i+1],bb=d[i+2];
      if(d[i+3]<20)continue;
      if(r>190&&g>90&&g<190&&bb<110)o++;
      if(bb>120&&bb>r+40&&g>90) b++;}
    return {o,b};
  })()`);
  ok('移动端 2D 仍绘出双线', mob2d.o > 120 && mob2d.b > 120, `orange=${mob2d.o} blue=${mob2d.b}`);

  /* ---------- 13. 数据一致性 ---------- */
  const cons = await page.eval(`(()=>{
    const out=[];
    for (const L of DATA.lines){
      // 站序里程必须单调递增
      for (let i=1;i<L.stations.length;i++){
        if (L.stations[i].mile <= L.stations[i-1].mile) out.push(L.ref+' 里程非单调 @'+i);
      }
      // path 里程也不能倒退
      for (let i=1;i<L.path.length;i++){
        if (L.path[i][0] < L.path[i-1][0] - 1) out.push(L.ref+' path 倒退 @'+i);
      }
      // 每站必须有 groundElev 与 burial
      for (const s of L.stations){
        if (typeof s.groundElev!=='number'||typeof s.burial!=='number') out.push(L.ref+' 缺字段 '+s.name);
      }
    }
    return out;
  })()`);
  ok('全部线路里程单调递增', cons.length === 0, cons.slice(0, 3).join(' | '));

} catch (e) {
  fail++;
  console.error('  ✗ 运行异常: ' + e.message);
  console.error(e.stack);
} finally {
  await page.close();
  await chrome.close();
}

console.log(`\n结果：${pass}/${pass + fail} 通过` + (fail ? `，${fail} 失败` : ''));
if (fails.length) { console.log('失败项：'); fails.forEach(f => console.log('  - ' + f)); }
process.exit(fail ? 1 : 0);
/* ---- 极简 PNG 解码（zlib inflate + 反滤波），仅支持 8bit RGB/RGBA ---- */
function decodePNG(buf) {
  const zlib = ZLIB;
  let p = 8, width = 0, height = 0, bitDepth = 8, colorType = 6;
  const idat = [];
  while (p < buf.length) {
    const len = buf.readUInt32BE(p); p += 4;
    const type = buf.toString('ascii', p, p + 4); p += 4;
    const chunk = buf.subarray(p, p + len); p += len + 4;
    if (type === 'IHDR') {
      width = chunk.readUInt32BE(0); height = chunk.readUInt32BE(4);
      bitDepth = chunk[8]; colorType = chunk[9];
    } else if (type === 'IDAT') idat.push(chunk);
    else if (type === 'IEND') break;
  }
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const bpp = colorType === 6 ? 4 : 3;
  const stride = width * bpp;
  const out = Buffer.alloc(width * height * 4);
  let prev = Buffer.alloc(stride);
  let off = 0;
  for (let y = 0; y < height; y++) {
    const ft = raw[off++];
    const line = raw.subarray(off, off + stride); off += stride;
    const cur = Buffer.alloc(stride);
    for (let i = 0; i < stride; i++) {
      const a = i >= bpp ? cur[i - bpp] : 0;
      const b = prev[i];
      const c = i >= bpp ? prev[i - bpp] : 0;
      let v = line[i];
      if (ft === 1) v += a;
      else if (ft === 2) v += b;
      else if (ft === 3) v += ((a + b) >> 1);
      else if (ft === 4) {
        const pp = a + b - c;
        const pa = Math.abs(pp - a), pb = Math.abs(pp - b), pc = Math.abs(pp - c);
        v += (pa <= pb && pa <= pc) ? a : (pb <= pc ? b : c);
      }
      cur[i] = v & 255;
    }
    for (let x = 0; x < width; x++) {
      const o = (y * width + x) * 4, s = x * bpp;
      out[o] = cur[s]; out[o + 1] = cur[s + 1]; out[o + 2] = cur[s + 2];
      out[o + 3] = bpp === 4 ? cur[s + 3] : 255;
    }
    prev = cur;
  }
  return { width, height, data: out };
}
