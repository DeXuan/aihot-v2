// sandbox_rules2.js — 第二轮：抓取 CAND 规则后仍存在的残留元素明细
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const THEME = 'dark';
const W = 360;

const CANDIDATE = fs.readFileSync(process.env.CAND_FILE || '/tmp/cand.css', 'utf8');

const PAGES = (process.env.PAGES || '').split(',').map(s => s.trim()).filter(Boolean);

(async () => {
  const out = [];
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9891, profile: '/tmp/_sb2_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1200,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3', ${JSON.stringify(THEME)}); }catch(e){} })()`);

    for (const p of PAGES) {
      try {
        await page.goto(ORIGIN + p, 1300);
        await page.eval(`(function(){
          document.documentElement.setAttribute('data-theme', ${JSON.stringify(THEME)});
          var s = document.createElement('style');
          s.id = '__cand__';
          s.textContent = ${JSON.stringify(CANDIDATE)};
          document.head.appendChild(s);
        })()`);
        await new Promise(r => setTimeout(r, 450));
        const d = await page.eval(`(function(){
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
            return parts.join(' > ');
          }
          function clipped(el){
            var e = el.parentElement;
            while (e && e !== document.body){
              var o = getComputedStyle(e).overflowX;
              if (o==='hidden'||o==='auto'||o==='scroll') return true;
              e = e.parentElement;
            }
            return false;
          }
          var tiny=[], small=[], overs=[];
          var cl = document.querySelectorAll('a[href],button,[role="button"],input,select');
          for (var j=0;j<cl.length;j++){
            var c3=cl[j], s3=getComputedStyle(c3);
            if (s3.display==='none'||s3.visibility==='hidden'||s3.position==='fixed'||s3.display==='inline') continue;
            if (c3.classList && c3.classList.contains('sr-only')) continue;
            var _inBody = c3.closest && c3.closest('p, article, .article, .v2-art, .content, blockquote');
            var _inNav = c3.closest && c3.closest('nav, aside, .sidebar, .toc, .mnav, ul, ol');
            if (_inBody && !_inNav && c3.tagName === 'A' && (s3.display === 'inline' || s3.display === 'inline-block')) continue;
            var r3=c3.getBoundingClientRect();
            if (r3.width<=0||r3.height<=0) continue;
            var dense = c3.closest('.nav, .v2-sects-row');
            var minHot = dense ? 40 : 44;
            if (r3.width<minHot||r3.height<minHot){
              if (tiny.length<12) tiny.push({sel: path(c3), w:Math.round(r3.width), h:Math.round(r3.height),
                disp:s3.display, txt:(c3.textContent||'').trim().slice(0,24)});
            }
          }
          var all = document.querySelectorAll('body *');
          for (var i=0;i<all.length;i++){
            var el = all[i], cs = getComputedStyle(el);
            if (cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed') continue;
            var r = el.getBoundingClientRect();
            if (r.width<=0||r.height<=0) continue;
            if ((r.right > vw+2 || r.left < -2) && !clipped(el) && overs.length<8){
              overs.push({sel: path(el), w:Math.round(r.width), rt:Math.round(r.right),
                ws:cs.whiteSpace, minw:cs.minWidth, txt:(el.textContent||'').trim().slice(0,34)});
            }
            var fs2 = parseFloat(cs.fontSize);
            if (fs2 < 12){
              var hasT=false;
              for (var n=0;n<el.childNodes.length;n++){
                if (el.childNodes[n].nodeType===3 && el.childNodes[n].textContent.trim()) hasT=true;
              }
              if (hasT && (el.textContent||'').trim() && small.length<12){
                small.push({sel: path(el), fs: fs2, txt:(el.textContent||'').trim().slice(0,26)});
              }
            }
          }
          return {tiny:tiny, small:small, overs:overs};
        })()`);
        out.push({ p: p, ...d });
      } catch (e) {
        out.push({ p: p, err: String(e && e.message || e).slice(0, 120) });
      }
    }
  } catch (e) {
    out.push({ fatal: String(e && e.stack || e) });
  } finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/sandbox_rules2.json', JSON.stringify(out, null, 1));
    console.log('wrote /tmp/sandbox_rules2.json pages=' + out.length);
    process.exit(0);
  }
})();
