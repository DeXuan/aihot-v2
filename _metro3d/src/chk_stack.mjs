// 前端层叠验收：3D 层梯球数 / 层梯像素间距、2D 层梯徽标、面板层序芯片、提示框层位
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
const M = await import('../cdp_util.js');
const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const target = 'file:///' + path.resolve(HERE, 'index.html').replace(/\\/g, '/');
const OUT = path.resolve(HERE, 'shots');
fs.mkdirSync(OUT, { recursive: true });

let pass = 0, fail = 0; const fails = [];
function ok(n, c, i) {
  if (c) { pass++; console.log('  ✓ ' + n + (i ? '  ' + i : '')); }
  else { fail++; fails.push(n + (i ? '  ' + i : '')); console.log('  ✗ ' + n + (i ? '  ' + i : '')); }
}

const { chrome, page } = await M.open(target, {
  chrome: CHROME, viewport: { width: 1440, height: 900, dsf: 1 },
  settleMs: 4500, args: ['--disable-http2', '--allow-file-access-from-files'],
});

try {
  /* ===== A. 3D 全网叠加态：换乘枢纽必须是一簇 N 球 ===== */
  await page.eval(`(()=>{ setLine(REF_ALL); return 1; })()`);
  await M.wait(1800);

  const A = await page.eval(`(()=>{
    const byHub = new Map();
    for (const s of allHubRows()) {
      if(!byHub.has(s.name)) byHub.set(s.name, []);
      byHub.get(s.name).push(s);
    }
    const multi = [...byHub.values()].filter(v=>v.length>=2).length;
    const sj = byHub.get('世纪大道') || [];
    const sorted = [...sj].sort((a,b)=>b.tunnelElev-a.tunnelElev);
    let spheres = 0, cyl = 0, site = 0, gSpheres = 0, gCyls = 0, distinctColors = 0, cols = [];
    scene.traverse(o=>{
      if(o.isMesh && o.geometry){
        if(o.geometry.type==='SphereGeometry') spheres++;
        if(o.geometry.type==='CylinderGeometry') cyl++;
      }
    });
    site = siteMeshes.length;
    const colSet = new Set();
    for (const m of gSite.children) {
      const t = m.geometry ? m.geometry.type : '';
      if (t === 'SphereGeometry') {
        gSpheres++;
        if (m.material && m.material.color) colSet.add(m.material.color.getHexString());
      } else if (t === 'CylinderGeometry' && m.userData.stackHub) gCyls++;
    }
    distinctColors = colSet.size;
    cols = [...colSet];
    return {
      hubCount: byHub.size, multiHub: multi, spheres, cyl, site,
      gSpheres, gCyls, distinctColors, cols,
      sjN: sj.length,
      sjElevs: sorted.map(s=>+s.tunnelElev.toFixed(1)),
      sjSpan: [...new Set(sj.map(s=>s.layerSpan))],
      sjOrder: sorted.map(s=>s.layerOrder),
    };
  })()`);
  ok('gSite 球数 = 换乘枢纽数 90（每枢纽 1 球，不再按线铺色）', A.gSpheres === A.hubCount, 'gSpheres=' + A.gSpheres + ' hub=' + A.hubCount);
  ok('3D 叠加态球体仅有 1 种颜色（统一珊瑚红）', A.distinctColors === 1 && A.cols[0] === 'ff4d5a', 'colors=' + A.distinctColors + ' ' + A.cols.join(','));
  ok('层梯柱体数 = 多层枢纽数 × 2（柱 + 深端圆片）', A.gCyls === A.multiHub * 2, 'gCyls=' + A.gCyls + ' multiHub=' + A.multiHub);
  ok('世纪大道为 4 线枢纽', A.sjN === 4, 'n=' + A.sjN);
  ok('世纪大道 4 层轨面高程递减', A.sjElevs.length === 4 && A.sjElevs[0] > A.sjElevs[1] && A.sjElevs[1] > A.sjElevs[2] && A.sjElevs[2] > A.sjElevs[3], A.sjElevs.join(' > '));
  ok('世纪大道 layerSpan 全为 4', A.sjSpan.length === 1 && A.sjSpan[0] === 4, A.sjSpan.join(','));
  ok('世纪大道 layerOrder 覆盖 0..3', JSON.stringify([...A.sjOrder].sort()) === '[0,1,2,3]', A.sjOrder.join(','));
  ok('层梯竖杆已生成', A.cyl > 0, 'cyl=' + A.cyl);

  /* 层梯柱的屏幕像素长度：柱越长 = 叠落层数越多，且按 13 px/层 定标 */
  const B = await page.eval(`(()=>{
    const cv = renderer.domElement;
    const W = cv.clientWidth, H = cv.clientHeight;
    const proj = (v3)=>{ const q = v3.clone().project(activeCam);
      return { sx: (q.x*0.5+0.5)*W, sy: (-q.y*0.5+0.5)*H }; };
    const out = [];
    for (const m of gSite.children) {
      const hub = m.userData && m.userData.stackHub;
      if (!hub || m.geometry.type !== 'CylinderGeometry') continue;
      const g = m.geometry.parameters;
      // 只取「柱身」（细长那种），跳过深端圆片（半径大、极薄）
      if (!(g.radiusTop < 0.02 && g.height / (g.radiusTop * 2) > 3)) continue;
      const top = m.position.clone(); top.y += g.height / 2;
      const bot = m.position.clone(); bot.y -= g.height / 2;
      const nLayers = (window.__hubN || {})[hub] || 0;
      out.push({ hub, px: +Math.abs(proj(top).sy - proj(bot).sy).toFixed(1) });
    }
    // 每个枢纽的层数（从 allHubRows 反推）
    const byHub = new Map();
    for (const s of allHubRows()) { byHub.set(s.name, (byHub.get(s.name)||0)+1); }
    for (const o of out) o.n = byHub.get(o.hub) || 0;
    return out;
  })()`);
  const four = B.filter(o => o.n === 4);
  const two = B.filter(o => o.n === 2);
  ok('层梯柱长度随层数递增（4 层柱 > 2 层柱）', four.length && two.length && Math.min(...four.map(o=>o.px)) > Math.max(...two.map(o=>o.px)),
    four.length && two.length ? ('4层柱 ' + Math.min(...four.map(o=>o.px)) + 'px > 2层柱 ' + Math.max(...two.map(o=>o.px)) + 'px') : ('4层=' + four.length + ' 2层=' + two.length));
  ok('4 层枢纽柱长 ≈ 3 层格（每层 ≥8 px，合计 ≥24 px）', four.length > 0 && four.every(o => o.px >= 24), four.map(o=>o.hub+':'+o.px+'px').join(' '));

  /* ===== C. 面板层序芯片 ===== */
  const D = await page.eval(`(()=>{
    const sj = allHubRows().find(s=>s.name==='世纪大道');
    const hi = mileExtent().hi;
    S.cut = (sj.mile/hi)*1000;
    updateCutInfo();
    const el = document.getElementById('cutInfo');
    return { txt: el.innerText.replace(/\\n+/g,' | '), html: el.innerHTML.length };
  })()`);
  ok('剖切卡显示层间高差', /层间高差/.test(D.txt || ''), (D.txt || '').slice(0, 200));
  ok('剖切卡显示 1/4~4/4 层序', /1\/4/.test(D.txt || '') && /4\/4/.test(D.txt || ''), (D.txt || '').slice(0, 200));

  /* ===== D. 单线态 9 号线：2D 层梯徽标 + 3D 标签层位 + 提示框 ===== */
  await page.eval(`(()=>{ setLine('9'); return 1; })()`);
  await M.wait(2000);

  const E = await page.eval(`(()=>{
    const L0 = cur();
    const st = L0.stations.filter(s=>(s.layerSpan|0)>=2);
    // 2D 层梯徽标：hook moveTo 统计竖杆 + 横格笔数
    const ctx = cv2d.getContext('2d');
    const rm = ctx.moveTo;
    let moves = 0;
    ctx.moveTo = function(){ moves++; return rm.apply(this,arguments); };
    draw2D();
    ctx.moveTo = rm;
    const labs = labelEls.map(l=>l.el.textContent).filter(t=>/第\\d+\\/\\d+层/.test(t));
    return { stacked: st.length, stackedNames: st.map(s=>s.name), moves,
             labCount: labelEls.length, labsWithLayer: labs };
  })()`);
  ok('9 号线多层换乘站 ≥ 5', E.stacked >= 5, 'n=' + E.stacked + ' ' + E.stackedNames.slice(0, 6).join(','));
  ok('2D 层梯徽标已绘制', E.moves > 40, 'moves=' + E.moves);
  ok('3D 标签带层位文案', E.labsWithLayer.length > 0, 'n=' + E.labsWithLayer.length + ' ' + E.labsWithLayer.slice(0, 4).join(' / '));

  const F = await page.eval(`(()=>{
    const s = cur().stations.find(x=>x.name==='世纪大道');
    showTip(s, 400, 300);
    const t = document.getElementById('tip');
    return { cls: t.className, txt: t.innerText.replace(/\\n+/g,' | ') };
  })()`);
  ok('提示框显示换乘层位', /换乘层位/.test(F.txt || '') && /第\s*\d+\s*\/\s*\d+\s*层/.test(F.txt || ''), (F.txt || '').slice(0, 220));
  ok('提示框声明层梯为示意/放大显示', /层间距经放大|示意排布/.test(F.txt || ''), (F.txt || '').slice(0, 260));

  await page.screenshot(path.join(OUT, 'line9-stack.png'));
  await page.eval(`(()=>{ setLine(REF_ALL); return 1; })()`);
  await M.wait(1500);
  await page.screenshot(path.join(OUT, 'all-stack.png'));

  const h = page.harvest();
  ok('无未捕获 JS 异常', h.pageErrors.length === 0, h.pageErrors.slice(0, 2).join(' | '));
  ok('无 console 报错', h.consoleErrors.length === 0, h.consoleErrors.slice(0, 2).join(' | '));

  console.log('\n结果：' + pass + '/' + (pass + fail) + ' 通过');
  if (fails.length) { console.log('失败：'); for (const f of fails) console.log('  - ' + f); }
} catch (e) {
  console.error('运行异常: ' + e.message + '\n' + (e.stack || ''));
  process.exitCode = 1;
} finally {
  try { await page.close(); } catch (e) {}
  try { chrome.kill(); } catch (e) {}
}
process.exit(process.exitCode || 0);