// diag_new2.js — 诊断 coremark-bench / jianlou-daily 在已注入 B8/B9 后仍报问题的成因
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const THEME = 'dark', W = 360;
const PAGES = (process.env.PAGES || '').split(',').map(s => s.trim()).filter(Boolean);

(async () => {
  const out = [];
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9895, profile: '/tmp/_dn2_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1200,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3', '${THEME}'); }catch(e){} })()`);

    for (const p of PAGES) {
      try {
        await page.goto(ORIGIN + p, 1400);
        await page.eval(`(function(){ document.documentElement.setAttribute('data-theme','${THEME}'); })()`);
        await new Promise(r => setTimeout(r, 400));
        const d = await page.eval(`(function(){
          var de=document.documentElement, vw=de.clientWidth;
          function path(el){
            var parts=[],e=el;
            for(var i=0;i<5&&e&&e!==document.body;i++){
              var s=e.tagName.toLowerCase();
              if(e.id) s+='#'+e.id;
              var cl=(e.className||'').toString().trim().split(/\\s+/).filter(Boolean);
              if(cl.length) s+='.'+cl.slice(0,2).join('.');
              parts.unshift(s); e=e.parentElement;
            }
            return parts.join('>');
          }
          function cs2(el){ var c=getComputedStyle(el); return {
            w:Math.round(el.getBoundingClientRect().width),
            rt:Math.round(el.getBoundingClientRect().right),
            gtc:c.gridTemplateColumns, disp:c.display, ws:c.whiteSpace,
            minw:c.minWidth, ovx:c.overflowX, pos:c.position }; }
          var res={overs:[],tiny:[],small:[]};
          // overs：找出所有 right>vw 且未被裁剪的
          var all=document.querySelectorAll('body *');
          for(var i=0;i<all.length;i++){
            var el=all[i], c=getComputedStyle(el);
            if(c.display==='none'||c.visibility==='hidden'||c.position==='fixed')continue;
            var r=el.getBoundingClientRect();
            if(r.width<=0||r.height<=0)continue;
            if(!(r.right>vw+2||r.left<-2))continue;
            var e2=el.parentElement,clip=false;
            while(e2&&e2!==document.body){var o=getComputedStyle(e2).overflowX;
              if(o==='hidden'||o==='auto'||o==='scroll'){clip=true;break;} e2=e2.parentElement;}
            if(clip)continue;
            if(res.overs.length<6){
              var chain=[]; var e3=el;
              for(var k=0;k<4&&e3&&e3!==document.body;k++){
                chain.push({s:path(e3), st:cs2(e3)}); e3=e3.parentElement;
              }
              res.overs.push({sel:path(el), txt:(el.textContent||'').trim().slice(0,30), chain:chain});
            }
          }
          // tiny
          var cl=document.querySelectorAll('a[href],button,[role="button"],input,select');
          for(var j=0;j<cl.length;j++){
            var c3=cl[j],s3=getComputedStyle(c3);
            if(s3.display==='none'||s3.visibility==='hidden'||s3.position==='fixed'||s3.display==='inline')continue;
            if(c3.classList&&c3.classList.contains('sr-only'))continue;
            var inBody=c3.closest&&c3.closest('p, article, .article, .v2-art, .content, blockquote');
            var inNav=c3.closest&&c3.closest('nav, aside, .sidebar, .toc, .mnav, ul, ol');
            if(inBody&&!inNav&&c3.tagName==='A'&&(s3.display==='inline'||s3.display==='inline-block'))continue;
            var r3=c3.getBoundingClientRect();
            if(r3.width<=0||r3.height<=0)continue;
            var dense=c3.closest('.nav, .v2-sects-row'); var minHot=dense?40:44;
            if(r3.width<minHot||r3.height<minHot){
              if(res.tiny.length<14) res.tiny.push({sel:path(c3), w:Math.round(r3.width), h:Math.round(r3.height),
                tag:c3.tagName, type:c3.getAttribute&&c3.getAttribute('type'),
                parentTag:c3.parentElement?c3.parentElement.tagName:'', txt:(c3.textContent||'').trim().slice(0,18)});
            }
          }
          return res;
        })()`);
        out.push({ p, ...d });
      } catch (e) {
        out.push({ p, err: String(e && e.message || e).slice(0, 130) });
      }
    }
  } catch (e) { out.push({ fatal: String(e && e.stack || e) }); }
  finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/diag_new2.json', JSON.stringify(out, null, 1));
    console.log('wrote /tmp/diag_new2.json');
    process.exit(0);
  }
})();
