// #510 核实 #358：「我的DIY专栏」移动端不显示 — 浏览器实测（区分懒加载假象与真实隐藏）
// 要点：data-lazy + <template> 未激活时 rect=0 是假象；须先点击 tab 激活再测可见性
// 用法: cd /opt/aihot-v2 && CHROME_BIN=/usr/bin/google-chrome node _qa/e2e_diy_mobile.js
const cdp = (() => { const c= ['./cdp_util','../tests/cdp_util','../_qa/cdp_util']; for (const x of c) { try { return require(x); } catch(e){} } throw new Error('no cdp_util'); })();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
let failures = 0;
function check(name, cond, extra) { console.log((cond?'PASS':'FAIL')+' | '+name+(extra?' | '+extra:'')); if(!cond) failures++; }

(async () => {
  const WIDTHS=[320,375,430];
  for (const w of WIDTHS) {
    const t = await cdp.open(ORIGIN + '/web/', { port: 9860 + (w%100), profile: '/tmp/_b_diy_' + w + '_' + Date.now(), viewport: { width: w, height: 900, mobile: true }, settleMs: 2500 });
    const page = t.page;
    await new Promise(r => setTimeout(r, 2000));

    // 1. 激活前：定位 DIY 专栏 tab 与 pane 初始状态
    const pre = await page.eval(`(function(){
      var tab=document.querySelector('[role="tab"][data-pane="server-diy"]');
      var pane=document.querySelector('#pane-server-diy, [data-pane="server-diy"]:not([role])');
      var tabR = tab ? tab.getBoundingClientRect() : null;
      var cards = document.querySelectorAll('[data-pane="server-diy"] article, #server-diy-all article');
      var visCards=0;
      for(var i=0;i<cards.length;i++){ var r=cards[i].getBoundingClientRect(); if(r.width>0&&r.height>0) visCards++; }
      return { tabExists: !!tab, tabRect: tabR? {w:tabR.width,h:tabR.height,top:tabR.top}:null,
        tabVisible: tab? (tabR.width>0&&tabR.height>0):false,
        cardTotal: cards.length, cardVisible: visCards,
        paneDisplay: pane? getComputedStyle(pane).display : 'N/A',
        paneHasContent: pane? (pane.textContent.trim().length>50) : false };
    })()`);
    check('DIY tab 存在于DOM('+w+'px)', pre.tabExists);
    check('DIY tab 可见可点('+w+'px)', pre.tabVisible, JSON.stringify(pre.tabRect));

    // 2. 点击激活 DIY 专栏 pane
    const clicked = await page.eval(`(function(){
      var tab=document.querySelector('[role="tab"][data-pane="server-diy"]');
      if(!tab) return {ok:false};
      tab.click();
      return {ok:true, aria:tab.getAttribute('aria-selected'), cls:tab.className};
    })()`);
    await new Promise(r => setTimeout(r, 2500));

    // 3. 激活后：卡片可见性 + 溢出 + 懒加载是否被唤醒
    const post = await page.eval(`(function(){
      var de=document.documentElement;
      var sw=de.scrollWidth, cw=de.clientWidth;
      var cards=document.querySelectorAll('#server-diy-all article, [data-pane="server-diy"] article');
      var vis=0, oc=0, firstRect=null;
      for(var i=0;i<cards.length;i++){
        var r=cards[i].getBoundingClientRect();
        if(r.width>0&&r.height>0){
          vis++;
          if(r.right>cw+2||r.left<-2) oc++;
          if(!firstRect) firstRect={w:Math.round(r.width),h:Math.round(r.height),top:Math.round(r.top)};
        }
      }
      // 卡片容器是否在视口内
      var sec=document.querySelector('#server-diy-all');
      var secR=sec? sec.getBoundingClientRect():null;
      return { cardTotal: cards.length, cardVisible: vis, overflowCards: oc,
        firstRect: firstRect, sw:sw, cw:cw, overflow: sw>cw,
        secVisible: secR? (secR.width>0&&secR.height>0):false,
        secTop: secR? Math.round(secR.top):null,
        secTitle: sec? (sec.querySelector('.v2-block-head, h2')||{}).textContent : null };
    })()`);
    check('DIY pane 卡片已渲染('+w+'px)', post.cardTotal>0, 'total='+post.cardTotal);
    check('DIY pane 卡片激活后可见('+w+'px)', post.cardVisible>0, 'visible='+post.cardVisible+'/'+post.cardTotal);
    check('DIY pane 无卡片横向溢出('+w+'px)', post.overflowCards===0, 'oc='+post.overflowCards);
    check('DIY pane 无整页横向溢出('+w+'px)', !post.overflow, 'sw='+post.sw+' cw='+post.cw);
    check('DIY pane 区块可见('+w+'px)', post.secVisible, 'top='+post.secTop+' title='+post.secTitle);
    if(post.firstRect) console.log('    首卡 rect='+JSON.stringify(post.firstRect));

    try { await t.chrome.close(); } catch(e){}
  }

  console.log('---');
  console.log(failures===0 ? 'ALL PASS' : (failures+' FAILED'));
  process.exit(failures===0?0:1);
})().catch(e=>{ console.log('FATAL', e.message); process.exit(2); });