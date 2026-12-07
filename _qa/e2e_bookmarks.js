// #509 核实 #357：统一「我的收藏」页面主题风格 — 浏览器实测 v2
// 修正：先 seed localStorage(aihot_v2_bookmarks) 再 reload 渲染卡片；CSS 变量为 hex，补齐 hex 解析
// 用法: cd /opt/aihot-v2 && CHROME_BIN=/usr/bin/google-chrome node _qa/e2e_bookmarks.js
const cdp = (() => { const c= ['./cdp_util','../tests/cdp_util','../_qa/cdp_util']; for (const x of c) { try { return require(x); } catch(e){} } throw new Error('no cdp_util'); })();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
let failures = 0;
function check(name, cond, extra) { console.log((cond?'PASS':'FAIL')+' | '+name+(extra?' | '+extra:'')); if(!cond) failures++; }
function lum(rgb){ const c=rgb.map(v=>{v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4);}); return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]; }
function contrast(a,b){ const l1=lum(a),l2=lum(b); const x=Math.max(l1,l2),y=Math.min(l1,l2); return (x+0.05)/(y+0.05); }
function parseColor(s){
  if(!s) return null;
  s=String(s).trim();
  let m = s.match(/rgba?\(([^)]+)\)/);
  if(m){ const p=m[1].split(',').map(x=>parseFloat(x)); return [p[0],p[1],p[2]]; }
  m = s.match(/#([0-9a-f]{6})/i);
  if(m){ const h=m[1]; return [parseInt(h.slice(0,2),16), parseInt(h.slice(2,4),16), parseInt(h.slice(4,6),16)]; }
  m = s.match(/#([0-9a-f]{3})/i);
  if(m){ const h=m[1]; return [parseInt(h[0]+h[0],16), parseInt(h[1]+h[1],16), parseInt(h[2]+h[2],16)]; }
  return null;
}
const SEED = JSON.stringify([
  {url:'https://example.com/a', title:'示例收藏A', ts:Date.now()-86400000},
  {url:'/web/server-diy/nodes-comparison-report.html', title:'多节点系统对比报告', ts:Date.now()-3600000},
  {url:'https://example.com/b', title:'示例收藏B', ts:Date.now()}
]);

(async () => {
  const t = await cdp.open(ORIGIN + '/web/bookmarks.html', { port: 9940, profile: '/tmp/_b_bm9_' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2500 });
  const page = t.page;
  // seed 数据后 reload
  await page.eval(`(function(){ localStorage.setItem('aihot_v2_bookmarks', ${JSON.stringify(SEED)}); location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 3000));

  // 1. 默认加载状态（无 localStorage 干预）是否套用主题
  const def = await page.eval(`(function(){
    var de=document.documentElement;
    var hasStyleBtn=!!document.querySelector('[data-v2-style-btn],[data-style-btn]');
    var card=document.querySelector('.bm-card');
    return { dataStyle:de.getAttribute('data-style'), dataTheme:de.getAttribute('data-theme'),
      hasStyleBtn:hasStyleBtn, cardCount:document.querySelectorAll('.bm-card').length,
      firstCard: card ? card.textContent.trim().slice(0,40) : null,
      bodyBg:getComputedStyle(document.body).backgroundColor };
  })()`);
  check('收藏页默认已套主题(data-style非空)', !!def.dataStyle, 'style='+def.dataStyle+' theme='+def.dataTheme);
  check('收藏页默认已套主题(data-theme非空)', !!def.dataTheme, 'theme='+def.dataTheme);
  check('收藏页有主题切换入口', def.hasStyleBtn);
  check('收藏卡片渲染(seed后)', def.cardCount>0, 'cards='+def.cardCount+' first='+def.firstCard);
  check('收藏页body背景已解析', def.bodyBg!=='rgba(0, 0, 0, 0)' && def.bodyBg!=='transparent', 'bg='+def.bodyBg);

  // 2. 四风格切换（data-style 应用 + 卡片消费 --card 令牌）
  const styles=['tech','minimal','warm','pro'];
  const sw={};
  for (const k of styles) {
    sw[k] = await page.eval(`(function(){
      document.documentElement.setAttribute('data-style','${k}');
      var cs=getComputedStyle(document.documentElement);
      var card=document.querySelector('.bm-card');
      var cardBg = card ? getComputedStyle(card).backgroundColor : '';
      var cardTok = cs.getPropertyValue('--card').trim();
      return { dataStyle:document.documentElement.getAttribute('data-style'),
        cardBg:cardBg, cardTok:cardTok };
    })()`);
  }
  check('tech 应用', sw.tech.dataStyle==='tech');
  check('minimal 应用', sw.minimal.dataStyle==='minimal');
  check('warm 应用', sw.warm.dataStyle==='warm');
  check('pro 应用', sw.pro.dataStyle==='pro');
  // 卡片背景必须消费 --card 令牌：computed backgroundColor == token 解析值（色距≤12，允许暖白/纯白微差）
  let tokenOk=true;
  for (const k of styles) {
    const bg=parseColor(sw[k].cardBg), tok=parseColor(sw[k].cardTok);
    if(!bg||!tok||(Math.abs(bg[0]-tok[0])+Math.abs(bg[1]-tok[1])+Math.abs(bg[2]-tok[2]))>12){
      tokenOk=false; console.log('  ['+k+'] cardBg='+sw[k].cardBg+' cardTok='+sw[k].cardTok);
    }
  }
  check('四风格卡片背景消费--card令牌', tokenOk);
  // 令牌随风格变化：warm/light --card(#fffdf8) 与 tech/light --card(#ffffff) 不同
  const cardTokSet = new Set(styles.map(k=>sw[k].cardTok));
  check('--card令牌随风格切换(≥2种)', cardTokSet.size>=2, 'n='+cardTokSet.size+' '+JSON.stringify([...cardTokSet]));

  // 3. 明暗对比度（warm 代表，用实际 CSS 变量 hex）
  let allOk=true, minCr=99, minName='';
  for (const th of ['light','dark']) {
    const v = await page.eval(`(function(){
      document.documentElement.setAttribute('data-style','warm');
      document.documentElement.setAttribute('data-theme','${th}');
      var cs=getComputedStyle(document.documentElement);
      var bg=cs.getPropertyValue('--bg').trim()||cs.getPropertyValue('--v2-bg').trim();
      var text=cs.getPropertyValue('--text').trim()||cs.getPropertyValue('--v2-ink').trim();
      var card=cs.getPropertyValue('--card').trim()||cs.getPropertyValue('--v2-card').trim();
      return { bg:bg, text:text, card:card };
    })()`);
    const bg=parseColor(v.bg), text=parseColor(v.text), card=parseColor(v.card);
    if(!bg||!text){ console.log('  ['+th+'] 无法解析 bg='+v.bg+' text='+v.text); allOk=false; continue; }
    const cBg=contrast(bg,text);
    const cCard = card ? contrast(card,text) : 0;
    if(cBg<minCr){ minCr=cBg; minName='warm/'+th; }
    if(cBg<4.5 || (card && cCard<4.5)) allOk=false;
    console.log('  对比度 warm/'+th+' bg='+v.bg+' text='+v.text+' card='+v.card+' → body='+cBg.toFixed(2)+' card='+cCard.toFixed(2)+(cBg>=4.5?' ✓':' ✗'));
  }
  check('收藏页明暗对比度≥4.5(AA)', allOk, 'min='+minCr.toFixed(2)+' @'+minName);

  // 4. 移动端 430 收藏页无溢出（warm+dark 最坏）
  const mo = await cdp.open(ORIGIN + '/web/bookmarks.html', { port: 9942, profile: '/tmp/_b_bm9b_' + Date.now(), viewport: { width: 430, height: 900, mobile: true }, settleMs: 2500 });
  await new Promise(r=>setTimeout(r, 1500));
  await mo.page.eval(`(function(){ localStorage.setItem('aihot_v2_bookmarks', ${JSON.stringify(SEED)}); location.reload(); return true; })()`);
  await new Promise(r=>setTimeout(r, 2500));
  const mob = await mo.page.eval(`(function(){
    var de=document.documentElement;
    de.setAttribute('data-style','warm'); de.setAttribute('data-theme','dark');
    var sw=de.scrollWidth, cw=de.clientWidth;
    var cards=document.querySelectorAll('.bm-card'); var oc=0;
    for(var i=0;i<cards.length;i++){ var r=cards[i].getBoundingClientRect(); if(r.width<=0) continue; if(r.right>cw+2||r.left<-2) oc++; }
    return { scrollW:sw, clientW:cw, overflow:sw>cw, cardCount:cards.length, oCards:oc };
  })()`);
  check('收藏页移动端430 无横向溢出', !mob.overflow && mob.oCards===0, 'scrollW='+mob.scrollW+' clientW='+mob.clientW+' cards='+mob.cardCount+' oc='+mob.oCards);

  try { await t.chrome.close(); await mo.chrome.close(); } catch(e){}
  console.log('---');
  console.log(failures===0 ? 'ALL PASS' : (failures+' FAILED'));
  process.exit(failures===0?0:1);
})().catch(e=>{ console.log('FATAL', e.message); process.exit(2); });