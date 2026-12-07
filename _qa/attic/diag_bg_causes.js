// diag_bg_causes.js — 定位深色模式浅底元素的具体成因
// 输入：PAGE_LIST（每行一个路径），输出每个页面的浅底元素明细：
//   tagName / id / className / 内联 style / backgroundImage 是否渐变 / 元素文本前 30 字
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const LIST = process.env.PAGE_LIST || '/tmp/all_pages.txt';
const THEME = 'dark';
const W = parseInt(process.env.WIDTH || '360', 10);

let paths = fs.readFileSync(LIST, 'utf8').split('\n').map(x => x.trim()).filter(Boolean);

(async () => {
  const t0 = Date.now();
  let t = null;
  const report = [];
  try {
    t = await cdp.open(ORIGIN + paths[0], {
      port: 9887, profile: '/tmp/_diagbg_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1500,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(ORIGIN + '/web/index.html', 1500);
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){} })()`);

    for (let i = 0; i < paths.length; i++) {
      const p = paths[i];
      try {
        await page.goto(ORIGIN + p, 1200);
        const d = await page.eval(`(function(){
          try { localStorage.setItem('aihot_theme_v3','dark'); } catch(e){}
          document.documentElement.setAttribute('data-theme','dark');
          function bgOf(el){
            var e = el;
            while (e && e !== document.body){
              var c = getComputedStyle(e).backgroundColor;
              var m = /rgba?\\(([^)]+)\\)/.exec(c||'');
              if (m){ var q=m[1].split(',').map(Number); if ((q.length>3?q[3]:1)>0.5) return {r:q[0],g:q[1],b:q[2],from:e}; }
              e = e.parentElement;
            }
            var bc = getComputedStyle(document.body).backgroundColor;
            var m2 = /rgba?\\(([^)]+)\\)/.exec(bc||'');
            var q2 = m2 ? m2[1].split(',').map(Number) : [255,255,255];
            return {r:q2[0],g:q2[1],b:q2[2],from:document.body};
          }
          var out = [];
          var tx = document.querySelectorAll('p,li,h1,h2,h3,h4,span,a,td,th,label,button');
          for (var k=0;k<tx.length;k++){
            var te=tx[k], tc=getComputedStyle(te);
            if (tc.display==='none'||tc.visibility==='hidden') continue;
            if (!(te.textContent||'').trim()) continue;
            var rect=te.getBoundingClientRect();
            if (rect.width<=0||rect.height<=0) continue;
            var bg=bgOf(te);
            var lum=bg.r*0.299+bg.g*0.587+bg.b*0.114;
            if (lum>200){
              var f = bg.from;
              var fcs = getComputedStyle(f);
              out.push({
                tag: te.tagName,
                cls: (te.className||'').toString().slice(0,40),
                txt: (te.textContent||'').trim().slice(0,25),
                bgTag: f.tagName,
                bgCls: (f.className||'').toString().slice(0,60),
                bgId: (f.id||'').toString().slice(0,30),
                bgInline: (f.getAttribute('style')||'').slice(0,80),
                bgColor: 'rgb('+bg.r+','+bg.g+','+bg.b+')',
                bgImage: (fcs.backgroundImage||'none').slice(0,50),
                isGradient: (fcs.backgroundImage||'').indexOf('gradient')>=0,
                isImg: (fcs.backgroundImage||'').indexOf('url(')>=0
              });
            }
          }
          return out;
        })()`);
        if (i < 3) console.log('DBG', p, 'typeof=', typeof d, 'isArr=', Array.isArray(d), 'keys=', d && typeof d === 'object' ? Object.keys(d).slice(0,5) : d);
        report.push({ p: p, els: d });
      } catch (e) {
        report.push({ p: p, err: String(e && e.message || e).slice(0, 100) });
      }
      if ((i + 1) % 20 === 0) console.log('  ...' + (i + 1) + '/' + paths.length + ' ' + ((Date.now() - t0) / 1000).toFixed(0) + 's');
    }
  } catch (e) {
    console.log('FATAL ' + (e && e.stack || e));
  } finally {
    if (t) { try { await t.chrome.close(); } catch (e2) {} }
  }

  fs.writeFileSync(__dirname + '/diag_bg_causes.json', JSON.stringify(report, null, 2));

  // 汇总统计
  const causeCount = { plain: 0, gradient: 0, img: 0 };
  const bgClsCount = {};
  const elClsCount = {};
  let totalEls = 0, pagesWithEls = 0;
  for (const r of report) {
    if (!r.els || !r.els.length) continue;
    pagesWithEls++;
    for (const e of r.els) {
      totalEls++;
      if (e.isImg) causeCount.img++;
      else if (e.isGradient) causeCount.gradient++;
      else causeCount.plain++;
      const bc = e.bgCls || '(no class)';
      bgClsCount[bc] = (bgClsCount[bc] || 0) + 1;
      const ec = e.cls || '(no class)';
      elClsCount[ec] = (elClsCount[ec] || 0) + 1;
    }
  }
  console.log('\n===== 深色浅底成因定位（' + paths.length + ' 页）=====');
  console.log('有浅底元素的页：' + pagesWithEls + '，元素总数：' + totalEls);
  console.log('成因分布：纯色背景=' + causeCount.plain + ' 渐变=' + causeCount.gradient + ' 图片=' + causeCount.img);
  console.log('\n背景来源 class TOP15：');
  Object.entries(bgClsCount).sort((a, b) => b[1] - a[1]).slice(0, 15).forEach(([k, v]) => console.log('  ' + v + ' × ' + k));
  console.log('\n被标记元素 class TOP15：');
  Object.entries(elClsCount).sort((a, b) => b[1] - a[1]).slice(0, 15).forEach(([k, v]) => console.log('  ' + v + ' × ' + k));
})();
