// 探针：头部外观控件当前真实状态（#476 第 2 项实施前基线）
// 用法: CHROME_BIN=/usr/bin/google-chrome node _qa/probe_head_appearance.js
const cdp = (() => { const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util']; for (const x of c) { try { return require(x); } catch (e) {} } throw new Error('no cdp_util'); })();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  const t = await cdp.open(ORIGIN + '/web/', { port: 9931, profile: '/tmp/_b_appr_' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2500 });
  const page = t.page;
  await new Promise(r => setTimeout(r, 2000));

  const r1 = await page.eval(`JSON.stringify((function(){
    var tools = document.querySelector('.v2-head-tools');
    var out = {toolsHtml: tools ? tools.innerHTML.replace(/\\s+/g,' ').slice(0,900) : null};
    var th = document.getElementById('v2theme');
    var st = document.getElementById('v2style');
    out.theme = th ? {
      text: JSON.stringify(th.textContent),
      innerHTML: th.innerHTML.replace(/\\s+/g,' '),
      rect: (function(){var b=th.getBoundingClientRect();return {x:Math.round(b.x),w:Math.round(b.width),h:Math.round(b.height)};})(),
      visible: getComputedStyle(th).display !== 'none'
    } : null;
    out.style = st ? {
      text: JSON.stringify(st.textContent),
      innerHTML: st.innerHTML.replace(/\\s+/g,' '),
      rect: (function(){var b=st.getBoundingClientRect();return {x:Math.round(b.x),w:Math.round(b.width),h:Math.round(b.height)};})(),
      visible: getComputedStyle(st).display !== 'none'
    } : null;
    out.counts = {
      themeBtns: document.querySelectorAll('[data-v2-theme-btn]').length,
      styleBtns: document.querySelectorAll('[data-v2-style-btn]').length,
      appearanceBtns: document.querySelectorAll('[data-v2-appearance-btn]').length,
      stylePanels: document.querySelectorAll('.v2-style-panel').length
    };
    return out;
  })())`);
  console.log('=== 桌面 1440 头部 ===');
  console.log(r1);

  // 移动端 430：头部是否隐藏两个按钮、抽屉里各几份
  const mo = await cdp.open(ORIGIN + '/web/', { port: 9932, profile: '/tmp/_b_appr2_' + Date.now(), viewport: { width: 430, height: 932 }, settleMs: 2500 });
  await new Promise(r => setTimeout(r, 2000));
  const r2 = await mo.page.eval(`JSON.stringify((function(){
    var open = document.getElementById('v2navtoggle');
    if (open) open.click();
    var out = {drawerOpen: !document.getElementById('v2navdrawer').hidden};
    out.headBtns = Array.prototype.map.call(
      document.querySelectorAll('.v2-head-tools > *'),
      function(e){ var cs=getComputedStyle(e); return {cls:e.className, id:e.id, disp:cs.display, x:Math.round(e.getBoundingClientRect().x)}; });
    out.drawerRows = Array.prototype.map.call(
      document.querySelectorAll('.v2-drawer-settings .v2-drawer-row'),
      function(e){ return {txt:(e.textContent||'').trim().slice(0,12), themeAttr:e.hasAttribute('data-v2-theme-btn'), styleAttr:e.hasAttribute('data-v2-style-btn'), pane:e.getAttribute('data-v2-drawer-pane')||''}; });
    out.counts = {themeBtns: document.querySelectorAll('[data-v2-theme-btn]').length, styleBtns: document.querySelectorAll('[data-v2-style-btn]').length};
    var de=document.documentElement;
    out.overflow = {sw: de.scrollWidth, cw: de.clientWidth, over: de.scrollWidth > de.clientWidth};
    return out;
  })())`);
  console.log('=== 移动 430 头部+抽屉 ===');
  console.log(r2);

  try { await t.close(); } catch (e) {}
  try { await mo.close(); } catch (e) {}
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });
