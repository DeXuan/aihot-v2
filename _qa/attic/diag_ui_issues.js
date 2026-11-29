// diag_ui_issues.js — 定位 52 个问题页的具体元素（选择器 + 尺寸）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const W = 360;

// 从审计报告里取问题页
const rep = JSON.parse(fs.readFileSync('/opt/aihot-v2/_qa/audit_all_pages_report.json', 'utf8'));
const pages = (rep.issues || []).map(x => x.p);

(async () => {
  const t = await cdp.open(ORIGIN + '/web/index.html', {
    port: 9886, profile: '/tmp/_diag_' + Date.now(),
    viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1200,
  });
  const page = t.page;
  await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
  await page.goto(ORIGIN + '/web/index.html', 1200);
  await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){} })()`);

  const out = [];
  for (const p of pages) {
    try {
      await page.goto(ORIGIN + p, 1100);
      await page.eval(`(function(){
        try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){}
        document.documentElement.setAttribute('data-theme','dark');
      })()`);
      await new Promise(r => setTimeout(r, 300));
      const d = await page.eval(`(function(){
        var de=document.documentElement, vw=de.clientWidth;
        function clipped(el){var e=el.parentElement;while(e&&e!==document.body){var o=getComputedStyle(e).overflowX;if(o==='hidden'||o==='auto'||o==='scroll')return true;e=e.parentElement;}return false;}
        function sel(el){
          if(!el) return '';
          var s = el.tagName.toLowerCase();
          if(el.id) return s+'#'+el.id;
          if(el.className && typeof el.className==='string'){
            s += '.' + el.className.trim().split(/\\s+/).slice(0,2).join('.');
          }
          var par = el.parentElement;
          if(par){ var ps=par.tagName.toLowerCase(); if(par.id) ps+='#'+par.id; else if(par.className&&typeof par.className==='string') ps+='.'+par.className.trim().split(/\\s+/)[0]; s = ps+' > '+s; }
          return s;
        }
        var res={tiny:[],small:[],overs:[]};
        var all=document.querySelectorAll('body *');
        for(var i=0;i<all.length;i++){
          var el=all[i],cs=getComputedStyle(el);
          if(cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed')continue;
          var r=el.getBoundingClientRect();
          if(r.width<=0||r.height<=0)continue;
          if((r.right>vw+2||r.left<-2)&&!clipped(el)&&res.overs.length<4){
            res.overs.push({s:sel(el),rt:Math.round(r.right),w:Math.round(r.width)});
          }
          var fs2=parseFloat(cs.fontSize);
          if(fs2<12){
            var hasT=false;
            for(var n=0;n<el.childNodes.length;n++){if(el.childNodes[n].nodeType===3&&el.childNodes[n].textContent.trim())hasT=true;}
            if(hasT&&(el.textContent||'').trim()&&res.small.length<6){
              res.small.push({s:sel(el),fs:cs.fontSize,txt:(el.textContent||'').trim().slice(0,20)});
            }
          }
        }
        // touch targets
        var cl=document.querySelectorAll('a[href],button,[role="button"],input,select');
        for(var j=0;j<cl.length;j++){
          var c3=cl[j],s3=getComputedStyle(c3);
          if(s3.display==='none'||s3.visibility==='hidden'||s3.position==='fixed'||s3.display==='inline')continue;
          if(c3.classList&&c3.classList.contains('sr-only'))continue;
          var _inBody=c3.closest&&c3.closest('p, article, .article, .v2-art, .content, blockquote');
          var _inNav=c3.closest&&c3.closest('nav, aside, .sidebar, .toc, .mnav, ul, ol');
          if(_inBody&&!_inNav&&c3.tagName==='A'&&(s3.display==='inline'||s3.display==='inline-block'))continue;
          var r3=c3.getBoundingClientRect();
          if(r3.width<=0||r3.height<=0)continue;
          var dense=c3.closest('.nav, .v2-sects-row');
          var minHot=dense?40:44;
          if((r3.width<minHot||r3.height<minHot)&&res.tiny.length<6){
            res.tiny.push({s:sel(c3),w:Math.round(r3.width),h:Math.round(r3.height),txt:(c3.textContent||'').trim().slice(0,16)});
          }
        }
        return JSON.stringify({ovf:de.scrollWidth-de.clientWidth,tiny:res.tiny,small:res.small,overs:res.overs});
      })()`);
      const o = JSON.parse(d);
      if (o.tiny.length || o.small.length || o.overs.length) {
        out.push({p, ...o});
      }
    } catch (e) { out.push({p, err: String(e).slice(0,80)}); }
    if (out.length % 10 === 0) process.stderr.write('.');
  }
  fs.writeFileSync('/tmp/diag_ui_issues.json', JSON.stringify(out, null, 1));
  console.log('pages with detail:', out.length);
  await cdp.close(t);
})();
