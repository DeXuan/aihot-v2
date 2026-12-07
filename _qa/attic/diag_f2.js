// diag_f2.js — 诊断子页真实可滚动范围 vs scrollHeight 虚高根因
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const BASE = (process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006') +
  '/web/mp-20261018-ai-xianyu-2000-report.html';

(async () => {
  const { chrome, page } = await cdp.open(BASE, {
    port: 9710 + (process.pid % 40),
    profile: __dirname + '/_chrome_dg2_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 3500,
  });
  try {
    const d = await page.eval(`(async function(){
      var de=document.documentElement, b=document.body;
      function snap(tag){
        return {tag:tag, y:Math.round(window.pageYOffset||0),
          deSH:de.scrollHeight, deCH:de.clientHeight, bSH:b.scrollHeight, bCH:b.clientHeight,
          se:(document.scrollingElement||{}).tagName||''};
      }
      var out=[snap('init')];
      window.scrollTo(0, 999999);
      await new Promise(function(r){setTimeout(r,700)});
      out.push(snap('afterToBottom'));
      window.scrollTo(0, 0);
      await new Promise(function(r){setTimeout(r,500)});
      out.push(snap('afterToTop'));
      // 找出撑高元素：遍历直接子元素的高 offsetTop
      var tall=[];
      var all=document.querySelectorAll('body *');
      for(var i=0;i<all.length;i++){
        var el=all[i];
        var cs=getComputedStyle(el);
        if(cs.position==='fixed'||cs.display==='none') continue;
        var r=el.getBoundingClientRect();
        var absTop=r.top+(window.pageYOffset||0);
        if(r.height>3000){ tall.push({t:el.tagName+'.'+String(el.className||'').slice(0,30),h:Math.round(r.height),top:Math.round(absTop),cv:cs.contentVisibility||'',ov:cs.overflowY}) }
        if(tall.length>=12) break;
      }
      // html / body 的 overflow 与 height
      var hcs=getComputedStyle(de), bcs=getComputedStyle(b);
      return {snaps:out, htmlOverflow:hcs.overflowY, htmlHeight:hcs.height, htmlPos:hcs.position,
        bodyOverflow:bcs.overflowY, bodyHeight:bcs.height, bodyPos:bcs.position,
        tall:tall, scrollRestoration:(history.scrollRestoration||'')};
    })()`);
    console.log(JSON.stringify(d, null, 1));
  } catch (e) { console.log('EXC ' + e); }
  finally { try { await chrome.close(); } catch (e2) {} }
})();
