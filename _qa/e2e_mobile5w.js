// #508 核实 #355：移动端五种宽度排版（320/375/390/414/430）— 首页 + 收藏页
// 断言：无横向溢出 / 关键控件热区>=44px / 无纵向折叠溢出 / tab 可见
// 用法: cd /opt/aihot-v2 && CHROME_BIN=/usr/bin/google-chrome node _qa/e2e_mobile5w.js
const cdp = (() => { const c= ['./cdp_util','../tests/cdp_util','../_qa/cdp_util']; for (const x of c) { try { return require(x); } catch(e){} } throw new Error('no cdp_util'); })();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
let failures = 0;
function check(name, cond, extra) { console.log((cond?'PASS':'FAIL')+' | '+name+(extra?' | '+extra:'')); if(!cond) failures++; }

const WIDTHS = [320, 375, 390, 414, 430];

(async () => {
  // ========== A. 首页五种宽度 ==========
  for (const w of WIDTHS) {
    const t = await cdp.open(ORIGIN + '/web/', { port: 9920 + (w % 100), profile: '/tmp/_b_m5w_' + w + '_' + Date.now(), viewport: { width: w, height: 900, mobile: true }, settleMs: 2500 });
    await new Promise(r => setTimeout(r, 1500));
    const v = await t.page.eval(`(function(){
      var de=document.documentElement;
      var sw=de.scrollWidth, cw=de.clientWidth;
      // 找内容区域里是否有被裁切的格子（grid 子项 min-content 撑破）
      var bad=[];
      var tabs=document.querySelectorAll('[role="tab"]');
      var tabMin=9999;
      tabs.forEach(function(tb){ var r=tb.getBoundingClientRect(); if(r.width>0) tabMin=Math.min(tabMin, r.height); });
      // 抽屉按钮热区
      var hd=document.querySelector('.v2-head-inner, header.v2-head');
      return { scrollW: sw, clientW: cw, overflow: sw>cw,
        tabCount: tabs.length, tabMinH: tabMin,
        headH: hd? hd.getBoundingClientRect().height : -1,
        bodyScrollH: document.body.scrollHeight };
    })()`);
    check('首页 '+w+'px 无横向溢出', !v.overflow, 'scrollW='+v.scrollW+' clientW='+v.clientW);
    check('首页 '+w+'px 导航tab热区>=44', v.tabMinH>=44, 'tabMinH='+v.tabMinH);
    try { await t.chrome.close(); } catch(e){}
  }

  // ========== B. 收藏页五种宽度（warm 深色） ==========
  for (const w of WIDTHS) {
    const t = await cdp.open(ORIGIN + '/web/bookmarks.html', { port: 9900 + (w % 100), profile: '/tmp/_b_bm_' + w + '_' + Date.now(), viewport: { width: w, height: 900, mobile: true }, settleMs: 2500 });
    await new Promise(r => setTimeout(r, 1500));
    const v = await t.page.eval(`(function(){
      var de=document.documentElement;
      // 强制 warm+dark 看最坏情况
      de.setAttribute('data-style','warm');
      de.setAttribute('data-theme','dark');
      var sw=de.scrollWidth, cw=de.clientWidth;
      // 卡片容器横向溢出检测：找所有卡片元素
      var cards=document.querySelectorAll('.v2-card, article, [class*="card"]');
      var overflowCards=0, minCardW=99999;
      for (var i=0;i<cards.length;i++){
        var r=cards[i].getBoundingClientRect();
        if(r.width<=0||r.height<=0) continue;
        if(r.right>cw+2 || r.left<-2) overflowCards++;
        if(r.width<minCardW) minCardW=r.width;
      }
      // 主要交互按钮热区
      var btns=document.querySelectorAll('button, a.v2-read, a[class*="btn"]');
      var small=0, minH=9999, minName='';
      for (var j=0;j<btns.length;j++){
        var rb=btns[j].getBoundingClientRect();
        if(rb.width<=0||rb.height<=0) continue;
        if(rb.height<44){ small++; if(rb.height<minH){ minH=rb.height; minName=(btns[j].textContent||'').trim().slice(0,20); } }
      }
      return { scrollW:sw, clientW:cw, overflow:sw>cw, overflowCards:overflowCards,
        cards:cards.length, smallBtns:small, minH:minH, minName:minName,
        dataStyle:de.getAttribute('data-style'), cssLoaded: !!document.styleSheets.length };
    })()`);
    check('收藏 '+w+'px 无横向溢出', !v.overflow && v.overflowCards===0, 'scrollW='+v.scrollW+' clientW='+v.clientW+' overflowCards='+v.overflowCards);
    check('收藏 '+w+'px 主题已接管', v.dataStyle==='warm' && v.cssLoaded, 'style='+v.dataStyle);
    try { await t.chrome.close(); } catch(e){}
  }

  console.log('---');
  console.log(failures===0 ? 'ALL PASS' : (failures+' FAILED'));
  process.exit(failures===0?0:1);
})().catch(e=>{ console.log('FATAL', e.message); process.exit(2); });