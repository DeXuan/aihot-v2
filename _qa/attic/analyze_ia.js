// analyze_ia.js — 采集首页 IA 结构实况（pane 内容量 / 抽屉入口 / 工具栏控件）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  const { chrome, page } = await cdp.open(ORIGIN + '/web/index.html', {
    port: 9930 + (process.pid % 30),
    profile: '/tmp/_ia_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 3500,
  });
  try {
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    const d = await page.eval(`(async function(){
      var t0=Date.now();
      while(Date.now()-t0<12000){
        if(document.querySelectorAll('.v2-card').length>0) break;
        await new Promise(function(r){setTimeout(r,300)});
      }
      // 1) pane 容器内容量：data-pane 属性同时出现在导航按钮与容器上，
      //    直接 querySelector 会取到按钮 → 改为遍历所有带该属性的节点，取内容最多的那个
      var panes=[];
      var all=document.querySelectorAll('[data-pane]');
      var best={};
      for(var i=0;i<all.length;i++){
        var el=all[i];
        var p=el.getAttribute('data-pane');
        var cards=el.querySelectorAll('.v2-card').length;
        var tl=(el.innerText||'').length;
        if(!best[p] || tl>best[p].tl){
          best[p]={el:el, tl:tl, cards:cards, links:el.querySelectorAll('a').length};
        }
      }
      Object.keys(best).forEach(function(p){
        var b=best[p];
        panes.push({
          pane:p, cards:b.cards, links:b.links, textLen:b.tl,
          hasHeading: !!(b.el.querySelector('h2,h3')),
          title: b.el.querySelector('h1,h2,h3')?(b.el.querySelector('h1,h2,h3').textContent||'').trim().slice(0,20):''
        });
      });
      // 2) 顶部工具栏（header 内可见控件）
      var tools=[];
      var hdr=document.querySelector('header,.v2-head,.v2-header')||document.body;
      var btns=hdr.querySelectorAll('button,a[role="button"],.v2-seg-btn');
      for(var j=0;j<btns.length && tools.length<25;j++){
        var b=btns[j];
        var r=b.getBoundingClientRect();
        if(r.width===0||r.height===0) continue;
        var label=(b.getAttribute('aria-label')||b.getAttribute('title')||b.textContent||'').replace(/\\s+/g,' ').trim().slice(0,18);
        tools.push({label:label, w:Math.round(r.width), h:Math.round(r.height)});
      }
      // 3) 抽屉入口
      var drawer=[];
      var dp=document.querySelectorAll('[data-v2-drawer-pane],[data-drawer-pane]');
      for(var k=0;k<dp.length;k++){
        drawer.push({kind:'pane', label:(dp[k].textContent||'').replace(/\\s+/g,' ').trim().slice(0,18)});
      }
      var dr=document.querySelectorAll('.v2-drawer-row,.v2-drawer-item,.v2-drow');
      for(var m=0;m<dr.length;m++){
        drawer.push({kind:'row', label:(dr[m].textContent||'').replace(/\\s+/g,' ').trim().slice(0,24)});
      }
      // 4) 分类 pane 里的分类 tab
      var catTabs=[];
      var ct=document.querySelectorAll('[data-cat]');
      var seenC={};
      for(var n=0;n<ct.length;n++){
        var c=ct[n].getAttribute('data-cat');
        if(seenC[c])continue; seenC[c]=1;
        catTabs.push(c);
      }
      return {panes:panes, tools:tools, drawer:drawer, catTabs:catTabs,
        totalCards: document.querySelectorAll('.v2-card').length,
        bodyLen: (document.body.innerText||'').length};
    })()`);
    console.log(JSON.stringify(d, null, 1));
  } catch (e) { console.log('EXC ' + e); }
  finally { try { await chrome.close(); } catch (e2) {} }
})();
