// 3D 江面与越江标记核验
const M = await import('../cdp_util.js');
const path = await import('node:path');
const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const target = 'file:///' + path.resolve('index.html').replace(/\\/g,'/');
const { chrome, page } = await M.open(target, { chrome: CHROME,
  viewport:{width:1440,height:900,dsf:1}, settleMs:4200,
  args:['--disable-http2','--allow-file-access-from-files']});
const r = await page.eval(`(()=>{
  const L = cur();
  const kids = gRiver.children.map(c=>({type:c.type,
    verts: c.geometry && c.geometry.attributes ? c.geometry.attributes.position.count : 0,
    y: +c.position.y.toFixed(3)}));
  const before = kids.length;
  // 关掉江面图层
  document.querySelector('[data-layer=river]').click();
  const off = gRiver.children.length;
  document.querySelector('[data-layer=river]').click();
  const on = gRiver.children.length;
  return {before, off, on, kids, riverCross:L.riverCross, waterPts: DATA.water.pts.length,
          layerState:S.layers.river};
})()`);
console.log(JSON.stringify(r,null,1));
await page.close(); await chrome.close();
