// a3_recheck_desktop.js — 修复页桌面视口(1440/1366)溢出回归 + 核心元素复核
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '/opt/aihot-v2/_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const PAGES = process.argv.slice(2).length ? process.argv.slice(2) : ['/web/token-dashboard.html', '/web/mandate.html'];
const OVF = `(function(){
  var de=document.documentElement,b=document.body,vw=de.clientWidth;
  return {ovf:Math.max(de.scrollWidth,b.scrollWidth)-vw, vw:vw, sw:Math.max(de.scrollWidth,b.scrollWidth)};
})()`;

(async () => {
  let s = null;
  try {
    for (const w of [1440, 1366]) {
      s = await cdp.open(ORIGIN + PAGES[0], {
        port: 9431, profile: '/tmp/_a3desk_' + Date.now(),
        viewport: { width: w, height: 900, deviceScaleFactor: 1 }, settleMs: 1200,
      });
      const page = s.page;
      for (const p of PAGES) {
        await page.setViewport(w, 900, 1, false);
        await page.goto(ORIGIN + p, 2000);
        await new Promise((r) => setTimeout(r, 1200));
        const h = page.harvest();
        const m = await page.eval(OVF);
        const ui = await page.eval(`({t:document.title,b:document.querySelectorAll('button').length,e:window.__errs?window.__errs.length:-1})`);
        console.log(`[${m.ovf<=0&&h.pageErrors.length===0?'OK':'BAD'}] ${w}px ${p} ovf=${m.ovf} scrollW=${m.sw} pageErrs=${h.pageErrors.length} winErrs=${ui.e} title="${ui.t}"`);
      }
      await s.chrome.close(); s = null;
    }
  } catch (e) { console.log('FATAL', e && e.message); }
  finally { if (s) try { await s.chrome.close(); } catch (e) {} }
})();
