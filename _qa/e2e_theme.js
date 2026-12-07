// 组F E2E：#351-353 主题令牌层（8套）实测 v2（首页变量名 --v2-*）
// 用法: cd /opt/aihot-v2 && CHROME_BIN=/usr/bin/google-chrome node _qa/e2e_theme.js
const cdp = (() => { const c= ['./cdp_util','../tests/cdp_util','../_qa/cdp_util']; for (const x of c) { try { return require(x); } catch(e){} } throw new Error('no cdp_util'); })();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
let failures = 0;
function check(name, cond, extra) { console.log((cond?'PASS':'FAIL')+' | '+name+(extra?' | '+extra:'')); if(!cond) failures++; }
function lum(rgb){ const c=rgb.map(v=>{v/=255; return v<=0.03928? v/12.92 : Math.pow((v+0.055)/1.055,2.4);}); return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]; }
function contrast(a,b){ const l1=lum(a),l2=lum(b); const x=Math.max(l1,l2),y=Math.min(l1,l2); return (x+0.05)/(y+0.05); }
(async () => {
  let t = await cdp.open(ORIGIN + '/web/', { port: 9920, profile: '/tmp/_b_thm_' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2500 });
  const page = t.page;
  await new Promise(r => setTimeout(r, 2500));

  // 1. 面板展开
  const panel = await page.eval(`(function(){
    var b=document.querySelector('[data-v2-style-btn]');
    if(!b) return {btn:false};
    b.click();
    var opts=document.querySelectorAll('[data-style-opt]');
    return {btn:true, opts:Array.from(opts).map(o=>o.getAttribute('data-style-opt')), expanded:b.getAttribute('aria-expanded')};
  })()`);
  check('切换按钮存在', panel.btn);
  check('四选项 tech/minimal/warm/pro', JSON.stringify(panel.opts)===JSON.stringify(['tech','minimal','warm','pro']), JSON.stringify(panel.opts));
  check('面板已展开', panel.expanded==='true', 'expanded='+panel.expanded);

  // 2. 逐风格切换
  const styles=['minimal','warm','pro','tech'];
  const sw={};
  for (const k of styles) {
    sw[k] = await page.eval(`(function(){
      var o=document.querySelector('[data-style-opt="${k}"]');
      if(!o) return {ok:false};
      o.click();
      return {ok:true, dataStyle:document.documentElement.getAttribute('data-style'), isOn:o.classList.contains('is-on'), aria:o.getAttribute('aria-checked'), ls:localStorage.getItem('aihot_style_v1')};
    })()`);
  }
  check('minimal 应用', sw.minimal.dataStyle==='minimal'&&sw.minimal.ls==='minimal', JSON.stringify(sw.minimal));
  check('warm 应用', sw.warm.dataStyle==='warm'&&sw.warm.ls==='warm', JSON.stringify(sw.warm));
  check('pro 应用', sw.pro.dataStyle==='pro'&&sw.pro.ls==='pro', JSON.stringify(sw.pro));
  check('tech 应用(恢复)', sw.tech.dataStyle==='tech'&&sw.tech.ls==='tech', JSON.stringify(sw.tech));
  check('选项 is-on 选中态', sw.warm.isOn===true, 'warm isOn='+sw.warm.isOn);
  check('选项 aria-checked', sw.pro.aria==='true', 'pro aria='+sw.pro.aria);

  // 3. 持久化（刷新后保持）
  await page.eval(`(function(){ localStorage.setItem('aihot_style_v1','warm'); location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 3000));
  const persisted = await page.eval(`(function(){ return {dataStyle:document.documentElement.getAttribute('data-style'), ls:localStorage.getItem('aihot_style_v1')}; })()`);
  check('刷新后 warm 保持', persisted.dataStyle==='warm', JSON.stringify(persisted));

  // 4. 8 套令牌对比度（首页变量 --v2-bg vs --v2-ink）
  const combos=[['tech','light'],['tech','dark'],['minimal','light'],['minimal','dark'],['warm','light'],['warm','dark'],['pro','light'],['pro','dark']];
  // #476 2026-11-12：原实现只认 rgba(...)，而主题令牌实际给的是 hex（#f7f8fa 等）
  // → 8 套令牌全部「无法解析」→ 判据恒 FAIL（min=99 是因为一个都没算进去）。
  // 这是脚本自身缺陷、不是主题退化；补 hex 三/六位解析后与 e2e_bookmarks.js 的
  // parseColor 口径对齐。
  function rgb(s){
    if(!s) return null;
    s=String(s).trim();
    let m=s.match(/rgba?\(([^)]+)\)/);
    if(m){ const p=m[1].split(',').map(x=>parseFloat(x)); return [p[0],p[1],p[2]]; }
    m=s.match(/#([0-9a-f]{6})/i);
    if(m){ const h=m[1]; return [parseInt(h.slice(0,2),16),parseInt(h.slice(2,4),16),parseInt(h.slice(4,6),16)]; }
    m=s.match(/#([0-9a-f]{3})/i);
    if(m){ const h=m[1]; return [parseInt(h[0]+h[0],16),parseInt(h[1]+h[1],16),parseInt(h[2]+h[2],16)]; }
    return null;
  }
  let allOk=true, minCr=99, minName='';
  for (const [st,th] of combos) {
    const v = await page.eval(`(function(){
      document.documentElement.setAttribute('data-style','${st}');
      document.documentElement.setAttribute('data-theme','${th}');
      var cs=getComputedStyle(document.documentElement);
      return { bg:cs.getPropertyValue('--v2-bg').trim(), ink:cs.getPropertyValue('--v2-ink').trim(), card:cs.getPropertyValue('--v2-card').trim(), accent:cs.getPropertyValue('--v2-accent').trim() };
    })()`);
    const bg=rgb(v.bg), ink=rgb(v.ink);
    if(!bg||!ink){ console.log('  ['+st+'/'+th+'] 无法解析 bg='+v.bg+' ink='+v.ink); allOk=false; continue; }
    const c=contrast(bg,ink);
    if(c<minCr){ minCr=c; minName=st+'/'+th; }
    if(c<4.5) allOk=false;
    console.log('  对比度 '+st.padEnd(8)+th.padEnd(6)+' bg='+v.bg+' ink='+v.ink+' → '+c.toFixed(2)+(c>=4.5?' ✓':' ✗'));
  }
  check('8套令牌文字对比度≥4.5(AA)', allOk, 'min='+minCr.toFixed(2)+' @'+minName);

  // 5. 移动端 430 无横向溢出（4 风格×浅色）
  const mo = await cdp.open(ORIGIN + '/web/', { port: 9922, profile: '/tmp/_b_thm3_' + Date.now(), viewport: { width: 430, height: 900 }, settleMs: 2500 });
  await new Promise(r=>setTimeout(r, 2500));
  const mob = await mo.page.eval(`(function(){
    document.documentElement.setAttribute('data-style','warm');
    var sw=document.documentElement.scrollWidth, cw=document.documentElement.clientWidth;
    return { scrollW: sw, clientW: cw, overflow: sw>cw };
  })()`);
  check('移动端430 warm 无横向溢出', !mob.overflow, 'scrollW='+mob.scrollW+' clientW='+mob.clientW);

  try { await t.close(); } catch(e){}
  console.log('---');
  console.log(failures===0 ? 'ALL PASS' : (failures+' FAILED'));
  process.exit(failures===0?0:1);
})().catch(e=>{ console.log('FATAL', e.message); process.exit(2); });
