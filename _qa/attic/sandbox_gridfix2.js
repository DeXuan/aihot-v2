// sandbox_gridfix2.js — GRIDFIX v2：深层后代溢出检测
// v1 只看直接子项的 scrollWidth，漏掉「子项本身不超宽、但子项内部大字号文本溢出」的情况
// （实测 .kpis > article.card > .metric{font-size:43px} 场景）。
// v2 改为：扫描网格容器内最多 4 层后代的实际边界，任一右边缘超容器内容右边界即标记。
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const THEME = 'dark', W = 360;
const PAGES = (process.env.PAGES || '').split(',').map(s => s.trim()).filter(Boolean);

// GRIDFIX v2 逻辑（待验证）
const GF2 = `(function(){
  var vw = document.documentElement.clientWidth;
  var marked = [];
  function isGrid(el){
    var d = getComputedStyle(el).display;
    return d.indexOf('grid')===0 && d.indexOf('inline')<0;
  }
  var grids=[];
  (function walk(e){
    for(var i=0;i<e.children.length;i++){
      var c=e.children[i];
      if(c.tagName==='STYLE'||c.tagName==='SCRIPT'||c.tagName==='TEMPLATE') continue;
      if(isGrid(c)) grids.push(c);
      walk(c);
    }
  })(document.body);

  grids.forEach(function(g){
    if(g.getAttribute('data-v2gf')==='1') return;
    var cs=getComputedStyle(g);
    var gtc=cs.gridTemplateColumns;
    if(!gtc||gtc==='none') return;
    if(gtc.split(/\\s+/).filter(Boolean).length<=1) return;
    var gr=g.getBoundingClientRect();
    if(gr.width<=0) return;
    // 内容右边界（去掉 padding）
    var padR=parseFloat(cs.paddingRight)||0;
    var limit=gr.right-padR+2;
    var over=false, deep=0;
    (function scan(e,d){
      if(over||d>4) return;
      for(var i=0;i<e.children.length;i++){
        var ch=e.children[i];
        if(ch.tagName==='STYLE'||ch.tagName==='SCRIPT'||ch.tagName==='TEMPLATE') continue;
        var ccs=getComputedStyle(ch);
        if(ccs.display==='none'||ccs.visibility==='hidden') continue;
        if(ccs.position==='fixed') continue;
        var r=ch.getBoundingClientRect();
        if(r.width>0&&r.height>0){
          // 该元素自身右边缘超出容器内容区
          if(r.right>limit){
            // 排除被祖先裁剪的（滚动容器内不算）
            var anc=ch.parentElement, clipped=false;
            while(anc&&anc!==g){var o=getComputedStyle(anc).overflowX;
              if(o==='hidden'||o==='auto'||o==='scroll'){clipped=true;break;} anc=anc.parentElement;}
            if(!clipped){ over=true; deep=d; return; }
          }
        }
        scan(ch,d+1);
        if(over) return;
      }
    })(g,0);
    if(over){ g.setAttribute('data-v2gf','1'); marked.push({gtc:gtc.slice(0,30), deep:deep}); }
  });
  return {vw:vw, n:marked.length, marked:marked.slice(0,5)};
})()`;

const CSS = `
@media (max-width:719px){
  [data-v2gf="1"]{grid-template-columns:minmax(0,1fr)!important;
    max-width:100%!important;overflow-x:visible!important}
  [data-v2gf="1"]>*{min-width:0!important;max-width:100%!important}
}
`;

const MEASURE = `(function(){
  var de=document.documentElement, vw=de.clientWidth;
  var out={overs:[]};
  function clipped(el){var e=el.parentElement;
    while(e&&e!==document.body){var o=getComputedStyle(e).overflowX;
      if(o==='hidden'||o==='auto'||o==='scroll')return true;e=e.parentElement;}return false;}
  var all=document.querySelectorAll('body *');
  for(var i=0;i<all.length;i++){
    var el=all[i],cs=getComputedStyle(el);
    if(cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed')continue;
    var r=el.getBoundingClientRect();
    if(r.width<=0||r.height<=0)continue;
    if((r.right>vw+2||r.left<-2)&&!clipped(el)&&out.overs.length<8){
      out.overs.push({s:(el.tagName.toLowerCase())+(el.id?'#'+el.id:'')+((el.className||'').toString().trim().split(/\\s+/)[0]?'.'+(el.className||'').toString().trim().split(/\\s+/)[0]:''),
        rt:Math.round(r.right)});
    }
  }
  return out;
})()`;

(async () => {
  const rows = [];
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9899, profile: '/tmp/_gf2_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1200,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','${THEME}'); }catch(e){} })()`);

    for (const p of PAGES) {
      try {
        await page.goto(ORIGIN + p, 1400);
        // 先移除页面自带的 gridfix 标记，避免与 v2 混淆
        await page.eval(`(function(){ document.documentElement.setAttribute('data-theme','${THEME}');
          var m=document.querySelectorAll('[data-v2gf]');
          for(var i=0;i<m.length;i++) m[i].removeAttribute('data-v2gf');
          var s=document.createElement('style'); s.id='__gfcss__'; s.textContent=${JSON.stringify(CSS)};
          document.head.appendChild(s);
          window.__v2gf=1; })()`);
        await new Promise(r => setTimeout(r, 350));
        const before = await page.eval(MEASURE);
        const r1 = await page.eval(GF2);
        await new Promise(r => setTimeout(r, 400));
        const after = await page.eval(MEASURE);
        const r2 = await page.eval(GF2);
        await new Promise(r => setTimeout(r, 400));
        const after2 = await page.eval(MEASURE);
        rows.push({ p, r1, r2, before, after, after2 });
      } catch (e) {
        rows.push({ p, err: String(e && e.message || e).slice(0, 130) });
      }
    }
  } catch (e) { rows.push({ fatal: String(e && e.stack || e) }); }
  finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/sandbox_gf2.json', JSON.stringify(rows, null, 1));
    console.log('wrote /tmp/sandbox_gf2.json');
    process.exit(0);
  }
})();
