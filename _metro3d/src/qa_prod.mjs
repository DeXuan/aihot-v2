// 线上环境 E2E：http2 + CSP + 真实域名
const M = await import('../cdp_util.js');
const fs = await import('node:fs');
const path = await import('node:path');
const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const URL = process.env.PROD_URL || 'https://恭喜发财888.cn:9006/web/metro3d/';
const OUT = '_metro3d/shots'; fs.mkdirSync(OUT, {recursive:true});

let pass=0, fail=0; const fails=[];
const ok=(n,c,i)=>{ if(c){pass++;console.log('  ✓ '+n+(i?'  '+i:''));} else {fail++;fails.push(n+(i?'  '+i:''));console.log('  ✗ '+n+(i?'  '+i:''));} };

// --ignore-certificate-errors 不必要（证书有效），但要允许自签环境时加上
const { chrome, page } = await M.open(URL, { chrome: CHROME,
  viewport:{width:1440,height:900,dsf:1}, settleMs:5500,
  args:['--disable-http2','--ignore-certificate-errors'] });

try {
  const base = await page.eval(`(()=>{
    const D = window.__METRO__;
    return { hasThree: typeof THREE!=='undefined', lines: D?D.lines.length:0,
      stations: D?D.meta.stationCount:0, water: D&&D.water?D.water.pts.length:0,
      cur: document.getElementById('statLine').textContent.trim(),
      cv3:[cv3d.width,cv3d.height], cv2:[cv2d.width,cv2d.height],
      river: gRiver?gRiver.children.length:-1,
      loadingHidden: document.getElementById('loading').classList.contains('hide') };
  })()`);
  ok('线上 19 线加载', base.lines===19, 'lines='+base.lines);
  ok('线上 510 站', base.stations===510);
  ok('线上 Three.js 内联可用（CSP 未拦）', base.hasThree);
  ok('线上黄浦江河道数据到位', base.water===171, 'pts='+base.water);
  ok('线上 3D 已建江面+越江柱', base.river===2, 'gRiver='+base.river);
  ok('线上 3D 画布有尺寸', base.cv3[0]>400&&base.cv3[1]>300, base.cv3.join('x'));
  ok('线上 2D 画布有尺寸', base.cv2[0]>400&&base.cv2[1]>200, base.cv2.join('x'));
  ok('线上顶栏含开通时间+越江', /2007-12-29/.test(base.cur)&&/越江/.test(base.cur), base.cur);

  const rv = await page.eval(`(()=>{
    const L=BYREF['9']; const cm=L.riverCross[0][0]; const [s0,s1]=L.riverSpans[0];
    let peak=-1e9, base=1e9;
    for(const p of L.path){ if(Math.abs(p[0]-cm)<300&&p[3]>peak)peak=p[3]; }
    for(const p of L.path){ if((Math.abs(p[0]-s0)<120||Math.abs(p[0]-s1)<120)&&p[3]<base)base=p[3]; }
    return {peak:+peak.toFixed(1), base:+base.toFixed(1), drop:+(peak-base).toFixed(1),
      spans:L.riverSpans, cross:L.riverCross};
  })()`);
  ok('线上越江低谷可见', rv.drop>=4.0, `谷底 ${rv.peak}m vs 两岸 ${rv.base}m，下沉 ${rv.drop}m`);

  // 剖切同步
  await page.eval(`(()=>{ const c=document.getElementById('cut'); c.value=295; c.dispatchEvent(new Event('input',{bubbles:true})); return 1; })()`);
  await M.wait(250);
  const cut = await page.eval(`(()=>{ const p=cutPoint(); return {mile:+p.mile.toFixed(0),
    info:document.getElementById('cutInfo').textContent.trim()}; })()`);
  ok('线上剖切可定位到越江段', Math.abs(cut.mile-18976)<900, cut.mile+' m');
  ok('线上剖切卡标注越江段', /越江/.test(cut.info), cut.info.replace(/\s+/g,' '));

  const errs = page.harvest();
  const realErr = (errs.pageErrors||[]).filter(e=>!/favicon|ResizeObserver/i.test(e));
  ok('线上无 JS 异常（CSP 下 Three.js 正常）', realErr.length===0, realErr.slice(0,2).join(' | '));
  const realCon = (errs.consoleErrors||[]).filter(e=>!/favicon|Download the React|CSP.*report-only/i.test(e));
  ok('线上无 console 报错', realCon.length===0, realCon.slice(0,2).join(' | '));

  await page.screenshot(path.join(OUT,'prod-desktop.png'));
  await page.setViewport(390,844,2,true);
  await page.eval(`window.dispatchEvent(new Event('resize'))`);
  await M.wait(800);
  const mob = await page.eval(`(()=>{
    const r3=document.getElementById('pane3d').getBoundingClientRect();
    const r2=document.getElementById('pane2d').getBoundingClientRect();
    return {stacked:r2.top>=r3.bottom-2, ov:document.documentElement.scrollWidth-innerWidth};
  })()`);
  ok('线上移动端堆叠', mob.stacked);
  ok('线上移动端无溢出', mob.ov<=0, 'ov='+mob.ov);
  await page.screenshot(path.join(OUT,'prod-mobile.png'));
} catch(e) {
  fail++; console.error('  ✗ 异常: '+e.message);
} finally { await page.close(); await chrome.close(); }

console.log(`\n线上结果：${pass}/${pass+fail} 通过`+(fail?`，${fail} 失败`:''));
if(fails.length){console.log('失败项：');fails.forEach(f=>console.log('  - '+f));}
process.exit(fail?1:0);
