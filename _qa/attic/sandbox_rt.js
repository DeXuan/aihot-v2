// sandbox_rt.js — 验证「运行时 grid 溢出检测」能否替代类名白名单
// 思路：页面加载后扫描所有 display:grid 容器，若其子项最小宽度之和 > 容器可用宽度，
// 则给容器打 data-v2gf="1"，由 CSS 强制单列。
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const THEME = 'dark', W = 360;
const PAGES = (process.env.PAGES || '').split(',').map(s => s.trim()).filter(Boolean);

const RT_JS = `(function(){
  var de=document.documentElement, vw=de.clientWidth, n=0;
  function isGrid(el){
    var d = getComputedStyle(el).display;
    return d.indexOf('grid')===0 && d.indexOf('inline')<0;
  }
  var all=[];
  (function walk(e){
    for(var i=0;i<e.children.length;i++){
      var c=e.children[i];
      if(c.tagName==='STYLE'||c.tagName==='SCRIPT'||c.tagName==='TEMPLATE') continue;
      if(isGrid(c)) all.push(c);
      walk(c);
    }
  })(document.body);
  all.forEach(function(g){
    var cs=getComputedStyle(g);
    // 已单列的跳过
    var gtc=cs.gridTemplateColumns;
    if(!gtc||gtc==='none') return;
    var cols=gtc.split(/\\s+/).filter(Boolean).length;
    if(cols<=1) return;
    var gr=g.getBoundingClientRect();
    if(gr.width<=0) return;
    // 子项最小需要宽度之和
    var need=0, cnt=0;
    for(var k=0;k<g.children.length;k++){
      var ch=g.children[k], ccs=getComputedStyle(ch);
      if(ccs.display==='none'||ccs.position==='absolute'||ccs.position==='fixed') continue;
      var r=ch.getBoundingClientRect();
      if(r.width<=0&&r.height<=0) continue;
      // 子项 scrollWidth 表达其内容最小宽度
      need += Math.max(ch.scrollWidth||0, Math.ceil(r.width));
      cnt++;
      if(cnt>=cols) break;
    }
    if(cnt>=2 && need > gr.width + 4){
      g.setAttribute('data-v2gf','1');
      n++;
    }
  });
  return n;
})()`;

const CSS_RT = `
@media (max-width:719px){
  [data-v2gf="1"]{grid-template-columns:minmax(0,1fr)!important;
    max-width:100%!important;overflow-x:visible!important}
  [data-v2gf="1"]>*{min-width:0!important;max-width:100%!important}
}
`;

const MEASURE = `(function(){
  var de=document.documentElement, vw=de.clientWidth;
  var out={ovf:de.scrollWidth-de.clientWidth, small:0, tiny:0, overs:[]};
  function clipped(el){var e=el.parentElement;
    while(e&&e!==document.body){var o=getComputedStyle(e).overflowX;
      if(o==='hidden'||o==='auto'||o==='scroll')return true;e=e.parentElement;}return false;}
  var all=document.querySelectorAll('body *');
  for(var i=0;i<all.length;i++){
    var el=all[i],cs=getComputedStyle(el);
    if(cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed')continue;
    var r=el.getBoundingClientRect();
    if(r.width<=0||r.height<=0)continue;
    if((r.right>vw+2||r.left<-2)&&!clipped(el)&&out.overs.length<6){
      out.overs.push({s:el.tagName.toLowerCase()+(el.id?'#'+el.id:''),w:Math.round(r.width),rt:Math.round(r.right)});}
    var fs2=parseFloat(cs.fontSize);
    if(fs2<12){var hasT=false;
      for(var n=0;n<el.childNodes.length;n++){if(el.childNodes[n].nodeType===3&&el.childNodes[n].textContent.trim())hasT=true;}
      if(hasT&&(el.textContent||'').trim())out.small++;}
  }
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
    var dense=c3.closest('.nav, .v2-sects-row');var minHot=dense?40:44;
    if(r3.width<minHot||r3.height<minHot)out.tiny++;
  }
  return out;
})()`;

(async () => {
  const rows = [];
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9897, profile: '/tmp/_rt_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1200,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','${THEME}'); }catch(e){} })()`);

    for (const p of PAGES) {
      try {
        await page.goto(ORIGIN + p, 1400);
        await page.eval(`(function(){ document.documentElement.setAttribute('data-theme','${THEME}');
          var s=document.createElement('style'); s.id='__rtcss__'; s.textContent=${JSON.stringify(CSS_RT)};
          document.head.appendChild(s); })()`);
        await new Promise(r => setTimeout(r, 400));
        const marked = await page.eval(RT_JS);
        await new Promise(r => setTimeout(r, 400));
        const after = await page.eval(MEASURE);
        // 再标记一次（第一轮改布局后可能暴露新的）
        await page.eval(RT_JS);
        await new Promise(r => setTimeout(r, 350));
        const after2 = await page.eval(MEASURE);
        rows.push({ p, marked, after, after2 });
      } catch (e) {
        rows.push({ p, err: String(e && e.message || e).slice(0, 130) });
      }
    }
  } catch (e) { rows.push({ fatal: String(e && e.stack || e) }); }
  finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/sandbox_rt.json', JSON.stringify(rows, null, 1));
    console.log('wrote /tmp/sandbox_rt.json');
    process.exit(0);
  }
})();
