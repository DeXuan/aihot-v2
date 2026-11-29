const M = await import('../cdp_util.js');
import path from 'node:path';
const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const target = 'file:///' + path.resolve('index.html').replace(/\\/g,'/');
const { chrome, page } = await M.open(target, { chrome: CHROME, viewport:{width:1440,height:900,dsf:1}, settleMs:3800, args:['--disable-http2','--allow-file-access-from-files']});
const r = await page.eval(`(()=>{
  const g=(sel)=>{const e=document.querySelector(sel); if(!e) return 'MISSING'; const b=e.getBoundingClientRect();return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height)};};
  return {
    pane3d:g('#pane3d'), pane2d:g('#pane2d'), panel:g('#panel'),
    cv2:g('#cv2d'), cw2:document.querySelectorAll('#pane2d .cw').length,
    cv3:g('#cv3d'), legend:g('#legend'), tip:g('#tip'),
    main:g('main'), nmain: document.querySelectorAll('main').length,
  };
})()`);
console.log(JSON.stringify(r,null,1));
await page.close(); await chrome.close();
