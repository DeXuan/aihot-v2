// probe_tiny_small.js — 严格复刻 audit_all_pages.js 的查询与判据，
// 输出 tiny/small 元素选择器明细，并对比注入候选 CSS 前后。
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const THEME = 'dark', W = 360;
const RULES = process.env.CAND_FILE ? fs.readFileSync(process.env.CAND_FILE, 'utf8') : '';
const PAGES = (process.env.PAGES || '').split(',').map(s => s.trim()).filter(Boolean);

// === 与 audit_all_pages.js 完全一致的查询 ===
const PROBE = `(function(){
  var de = document.documentElement, vw = de.clientWidth;
  function path(el){
    var parts=[], e=el;
    for(var i=0;i<4 && e && e!==document.body;i++){
      var s=e.tagName.toLowerCase();
      if(e.id) s+='#'+e.id;
      var cl=(e.className||'').toString().trim().split(/\\s+/).filter(Boolean);
      if(cl.length) s+='.'+cl.slice(0,2).join('.');
      parts.unshift(s); e=e.parentElement;
    }
    return parts.join('>');
  }
  var tiny=[], small=[];
  var cl = document.querySelectorAll('a[href],button,[role="button"],input,select');
  for (var j=0;j<cl.length;j++){
    var c3=cl[j], s3=getComputedStyle(c3);
    if (s3.display==='none'||s3.visibility==='hidden'||s3.position==='fixed'||s3.display==='inline') continue;
    if (c3.classList && c3.classList.contains('sr-only')) continue;
    var _inBody = c3.closest && c3.closest('p, article, .article, .v2-art, .content, blockquote');
    var _inNav = c3.closest && c3.closest('nav, aside, .sidebar, .toc, .mnav, ul, ol');
    var _exemptText = (_inBody && !_inNav && c3.tagName === 'A' && (s3.display === 'inline' || s3.display === 'inline-block'));
    if (_exemptText) continue;
    var r3=c3.getBoundingClientRect();
    if (r3.width<=0||r3.height<=0) continue;
    var dense = c3.closest('.nav, .v2-sects-row');
    var minHot = dense ? 40 : 44;
    if (r3.width<minHot||r3.height<minHot){
      tiny.push({sel:path(c3), w:Math.round(r3.width), h:Math.round(r3.height),
        tag:c3.tagName, type:c3.getAttribute&&c3.getAttribute('type'),
        disp:s3.display, inBody:!!_inBody, inNav:!!_inNav,
        txt:(c3.textContent||'').trim().slice(0,22)});
    }
  }
  // small：审计用的是有限标签集，且要求存在直接文本子节点
  var tx = document.querySelectorAll('p,li,h1,h2,h3,h4,span,a,td,th,label,button');
  for (var k=0;k<tx.length;k++){
    var te=tx[k], tc=getComputedStyle(te);
    if (tc.display==='none'||tc.visibility==='hidden') continue;
    if (!(te.textContent||'').trim()) continue;
    var rect=te.getBoundingClientRect();
    if (rect.width<=0||rect.height<=0) continue;
    var fs2=parseFloat(tc.fontSize);
    if (fs2>=12) continue;
    var hasT=false;
    for (var n=0;n<te.childNodes.length;n++){
      if (te.childNodes[n].nodeType===3 && te.childNodes[n].textContent.trim()) hasT=true;
    }
    if (!hasT) continue;
    small.push({sel:path(te), fs:fs2, txt:(te.textContent||'').trim().slice(0,26)});
  }
  return {tiny:tiny, small:small};
})()`;

(async () => {
  const out = [];
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9893, profile: '/tmp/_pts_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1200,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3', ${JSON.stringify(THEME)}); }catch(e){} })()`);

    for (const p of PAGES) {
      try {
        await page.goto(ORIGIN + p, 1300);
        await page.eval(`(function(){ document.documentElement.setAttribute('data-theme', ${JSON.stringify(THEME)}); })()`);
        await new Promise(r => setTimeout(r, 350));
        const before = await page.eval(PROBE);
        if (RULES) {
          await page.eval(`(function(){
            var s=document.createElement('style'); s.id='__cand__';
            s.textContent = ${JSON.stringify(RULES)};
            document.head.appendChild(s);
          })()`);
          await new Promise(r => setTimeout(r, 450));
        }
        const after = await page.eval(PROBE);
        out.push({ p, before, after });
      } catch (e) {
        out.push({ p, err: String(e && e.message || e).slice(0, 130) });
      }
    }
  } catch (e) {
    out.push({ fatal: String(e && e.stack || e) });
  } finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/probe_tiny_small.json', JSON.stringify(out, null, 1));
    console.log('wrote /tmp/probe_tiny_small.json pages=' + out.length);
    process.exit(0);
  }
})();
