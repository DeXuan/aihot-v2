// verify_467.js — #467 P3-E 分享二维码入口验证
//
// 场景：
//   1. header 存在扫码分享按钮 [data-scan-share]
//   2. 点击按钮 → 分享面板打开（role=dialog / aria-modal），含二维码 canvas
//   3. 二维码库加载后 canvas 有真实二维码图像（非空白）
//   4. 面板可关闭（Esc / ✕）
//   5. 移动端视口下按钮存在且可点（窄屏 header 可用性）
const fs = require('fs');
const cdp = (() => {
  const candidates = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of candidates) { try { return require(c); } catch (e) {} }
  throw new Error('找不到 cdp_util.js');
})();

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const { chrome, page } = await cdp.open(BASE, {
    port: 9760 + (process.pid % 90),
    profile: __dirname + '/_chrome_v467_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 4000,
  });

  try {
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(async function(){
      var t0=Date.now();
      while(Date.now()-t0<12000){
        if(document.querySelectorAll('.v2-card').length>0) break;
        await new Promise(r=>setTimeout(r,300));
      }
    })()`);
    await wait(400);

    // ── S1 桌面端：按钮存在且可见 ──
    {
      const raw = await J(page, `JSON.stringify((function(){
        var out={};
        var b=document.querySelector('[data-scan-share]');
        out.hasBtn=!!b;
        if(b){
          out.href=b.getAttribute('data-scan-share');
          out.label=b.getAttribute('aria-label');
          out.visible=(function(){ var r=b.getBoundingClientRect(); return r.width>0 && r.height>0 && getComputedStyle(b).display!=='none'; })();
        }
        return out;
      })())`);
      const d = typeof raw === 'string' ? JSON.parse(raw) : (raw || {});
      rec('S1', '桌面端 header 扫码入口：存在、可见、带 href/label',
        d.hasBtn && d.visible === true && !!d.href && /扫码/.test(d.label||''),
        JSON.stringify(d || {}).slice(0, 200));
    }

    // ── S2 点击 → 分享面板打开 + 二维码 canvas ──
    {
      const d = await J(page, `(async function(){
        var out={};
        var b=document.querySelector('[data-scan-share]');
        b.click();
        await new Promise(r=>setTimeout(r,1200));   // 等 qrcode-lite.js 按需加载
        var ov=document.querySelector('.v2-share-overlay');
        out.hasOverlay=!!ov;
        out.dialog=ov?ov.getAttribute('role'):'';
        out.ariaModal=ov?ov.getAttribute('aria-modal'):'';
        out.hasPanel=!!document.querySelector('.v2-share-panel');
        out.hasSave=!!document.querySelector('.v2-share-btn');
        out.hasClose=!!document.querySelector('.v2-share-close');
        var cv=document.querySelector('.v2-share-canvas');
        out.hasCanvas=!!cv;
        if(cv){
          try{
            var ctx=cv.getContext('2d');
            var d1=ctx.getImageData(0,0,cv.width,cv.height).data;
            var nonWhite=0;
            for(var i=0;i<d1.length;i+=997){ if(d1[i]<250) nonWhite++; }   // 抽查暗像素
            out.nonWhiteSamples=nonWhite;
            out.qrDrawn=nonWhite>50;    // 二维码暗模块足够多
          }catch(e){ out.canvasErr=String(e.message||e); }
        }
        return out;
      })()`);
      rec('S2', '点击入口：面板打开（dialog/aria-modal）+ 二维码真实绘制',
        d.hasOverlay && d.dialog === 'dialog' && d.ariaModal === 'true' &&
          d.hasPanel && d.hasSave && d.hasClose && d.hasCanvas && d.qrDrawn === true,
        JSON.stringify(d || {}).slice(0, 260));
    }

    // ── S3 面板可关闭（✕） ──
    {
      const d = await J(page, `(async function(){
        var out={};
        var cl=document.querySelector('.v2-share-close');
        out.hasClose=!!cl;
        if(cl) cl.click();
        await new Promise(r=>setTimeout(r,200));
        out.overlayGone=!document.querySelector('.v2-share-overlay');
        return out;
      })()`);
      rec('S3', '面板 ✕ 关闭：overlay 移除',
        d.hasClose && d.overlayGone === true,
        JSON.stringify(d || {}).slice(0, 160));
    }

    // ── S4 移动端：按钮存在、可点、面板适配视口 ──
    await page.cdp('Emulation.setDeviceMetricsOverride', {
      width: 430, height: 932, deviceScaleFactor: 3, mobile: true,
    });
    {
      const d = await J(page, `(async function(){
        var out={};
        await new Promise(r=>setTimeout(r,300));
        var b=document.querySelector('[data-scan-share]');
        out.hasBtn=!!b;
        var r=b?b.getBoundingClientRect():null;
        out.visible=r?r.width>0&&r.height>0:false;
        out.size=r?Math.round(r.width)+'x'+Math.round(r.height):'';
        b.click();
        await new Promise(r=>setTimeout(r,1000));
        var ov=document.querySelector('.v2-share-overlay');
        var pn=document.querySelector('.v2-share-panel');
        out.opened=!!ov;
        if(pn){ var pr=pn.getBoundingClientRect(); out.panelW=Math.round(pr.width); }
        out.withinViewport=pn ? (out.panelW <= 430) : false;
        document.querySelector('.v2-share-close').click();
        await new Promise(r=>setTimeout(r,150));
        out.closed=!document.querySelector('.v2-share-overlay');
        return out;
      })()`);
      rec('S4', '移动端 430px：按钮可见可点、面板不横向溢出',
        d.hasBtn && d.visible === true && d.opened === true && d.withinViewport === true && d.closed === true,
        JSON.stringify(d || {}).slice(0, 220));
    }

    const passN = results.filter((r) => r.pass).length;
    const fail = results.filter((r) => !r.pass);
    console.log('\n===== verify_467 汇总 =====  PASS ' + passN + '/' + results.length + '  FAIL ' + fail.length);
    fs.writeFileSync(__dirname + '/verify_467_report.json',
      JSON.stringify({ ts: new Date().toISOString(), pass: passN, total: results.length, results }, null, 2));
  } catch (e) {
    console.error('FATAL', e);
    try { await chrome.close(); } catch (e2) {}
    process.exit(1);
  } finally {
    try { await chrome.close(); } catch (e) {}
  }
})();

async function J(page, expr) {
  const r = await page.eval(expr);
  if (r && r.__exc) return { __exc: r.__exc };
  return r;
}