// 验收探针：#476 第 2 项「外观入口只占 1 个位置」+ 面板内两套设置互不影响
// 用法: CHROME_BIN=/usr/bin/google-chrome node _qa/probe_appearance_accept.js
const cdp = (() => { const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util']; for (const x of c) { try { return require(x); } catch (e) {} } throw new Error('no cdp_util'); })();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
let fail = 0;
function ok(tag, name, cond, extra) {
  console.log((cond ? 'PASS' : 'FAIL') + ' | ' + tag + ' ' + name + (extra ? ' | ' + extra : ''));
  if (!cond) fail++;
}

(async () => {
  const t = await cdp.open(ORIGIN + '/web/', { port: 9933, profile: '/tmp/_b_acc_' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2500 });
  const page = t.page;
  await new Promise(r => setTimeout(r, 2000));

  // A. 可见外观入口计数（桌面）
  const A = JSON.parse(await page.eval(`JSON.stringify((function(){
    function vis(e){ var cs=getComputedStyle(e); if(cs.display==='none'||cs.visibility==='hidden') return false;
      var b=e.getBoundingClientRect(); return b.width>0 && b.height>0; }
    var all=Array.prototype.slice.call(document.querySelectorAll('[data-v2-appearance-btn]'));
    return {total:all.length, visible:all.filter(vis).length,
      labels:all.map(function(e){var b=e.getBoundingClientRect();return {cls:e.className,w:Math.round(b.width),x:Math.round(b.x),vis:vis(e)};})};
  })())`));
  ok('A1', '外观入口可见位置 = 1（桌面）', A.visible === 1, JSON.stringify(A.labels));
  ok('A2', '旧 #v2theme / #v2style 已不存在',
    await page.eval(`!document.getElementById('v2theme') && !document.getElementById('v2style')`) === true);

  // B. 点开外观 → 面板展开 → 内含两行
  const B = JSON.parse(await page.eval(`JSON.stringify((function(){
    var a=document.querySelector('.v2-head-tools > [data-v2-appearance-btn]');
    a.click();
    var p=document.querySelector('.v2-appearance-panel:not([hidden])');
    if(!p) return {expanded:a.getAttribute('aria-expanded'), panel:false};
    var tb=p.querySelector('[data-v2-theme-btn]'), sb=p.querySelector('[data-v2-style-btn]');
    return {expanded:a.getAttribute('aria-expanded'), panel:true,
      themeRow:!!tb, styleRow:!!sb,
      themeText: tb?tb.textContent.trim():null, styleText: sb?sb.textContent.trim():null,
      // 叠字检测：emoji 图标只应出现一次
      themeInner: tb?tb.innerHTML:null
    };
  })())`));
  ok('B1', '外观入口 aria-expanded 展开', B.expanded === 'true', JSON.stringify(B));
  ok('B2', '面板内有深浅色行 + 主题风格行', B.themeRow === true && B.styleRow === true, JSON.stringify({t: B.themeText, s: B.styleText}));
  // 叠字检测：统计 emoji 出现次数
  const emojiCount = (B.themeInner || '').match(/🌗|☀️|🌙/g);
  ok('B3', '深浅色行无「🌗🌗」叠字', !emojiCount || emojiCount.length <= 1,
    'innerHTML=' + JSON.stringify(B.themeInner) + ' emoji数=' + (emojiCount ? emojiCount.length : 0));

  // C. 深浅色行点三次循环（能力必须保住）
  const C = JSON.parse(await page.eval(`JSON.stringify((function(){
    var b=document.querySelector('.v2-appearance-panel:not([hidden]) [data-v2-theme-btn]');
    var seq=[];
    for(var i=0;i<3;i++){ b.click(); seq.push(document.documentElement.getAttribute('data-theme-mode')); }
    return {seq:seq, themes:Array.from(new Set(seq)), ls:localStorage.getItem('aihot_theme_v3')};
  })())`));
  ok('C1', '深浅色点三次循环出 3 种模式', C.themes.length === 3, JSON.stringify(C.seq));
  ok('C2', '深浅色持久化到 aihot_theme_v3', !!C.ls, 'ls=' + C.ls);

  // D. 两套设置互不影响：改深浅色不应动 data-style；改风格不应动 data-theme
  const D = JSON.parse(await page.eval(`JSON.stringify((function(){
    var p=document.querySelector('.v2-appearance-panel:not([hidden])');
    var tb=p.querySelector('[data-v2-theme-btn]');
    var styleBefore=document.documentElement.getAttribute('data-style');
    tb.click();
    var styleAfter=document.documentElement.getAttribute('data-style');
    var themeNow=document.documentElement.getAttribute('data-theme');
    // 再改风格
    var sb=p.querySelector('[data-v2-style-btn]');
    sb.click();
    var opt=document.querySelector('.v2-appearance-panel:not([hidden]) [data-style-opt="warm"]')
      || document.querySelector('[data-style-opt="warm"]');
    if(opt) opt.click();
    return {styleBefore:styleBefore, styleAfterThemeClick:styleAfter, styleUnaffected:styleBefore===styleAfter,
      themeNow:themeNow, themeAfterStyle:document.documentElement.getAttribute('data-theme'),
      styleAfterWarm:document.documentElement.getAttribute('data-style'),
      styleLs:localStorage.getItem('aihot_style_v1')};
  })())`));
  ok('D1', '改深浅色不影响主题风格', D.styleUnaffected === true, JSON.stringify(D));
  ok('D2', '改主题风格不影响深浅色', D.themeNow === D.themeAfterStyle, 'theme=' + D.themeNow + '/' + D.themeAfterStyle);
  ok('D3', '风格切换到 warm 生效', D.styleAfterWarm === 'warm' && D.styleLs === 'warm', JSON.stringify({s: D.styleAfterWarm, ls: D.styleLs}));

  // E. Esc 收起 + 点外部收起
  const E = JSON.parse(await page.eval(`JSON.stringify((function(){
    var a=document.querySelector('.v2-head-tools > [data-v2-appearance-btn]');
    document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape'}));
    var afterEsc=a.getAttribute('aria-expanded');
    a.click();
    var afterOpen=a.getAttribute('aria-expanded');
    document.body.click();
    var afterOutside=a.getAttribute('aria-expanded');
    return {afterEsc:afterEsc, afterOpen:afterOpen, afterOutside:afterOutside};
  })())`));
  ok('E1', 'Esc 收起 / 再点展开 / 点外部收起',
    E.afterEsc === 'false' && E.afterOpen === 'true' && E.afterOutside === 'false', JSON.stringify(E));

  // F. 恢复默认，避免污染后续 E2E
  await page.eval(`(function(){ try{localStorage.setItem('aihot_style_v1','tech');localStorage.setItem('aihot_theme_v3','auto');}catch(e){} })()`);

  try { await t.close(); } catch (e) {}

  // G. 移动端：抽屉外观入口只占 1 个可见位置
  const mo = await cdp.open(ORIGIN + '/web/', { port: 9934, profile: '/tmp/_b_acc2_' + Date.now(), viewport: { width: 430, height: 932 }, settleMs: 2500 });
  await new Promise(r => setTimeout(r, 2000));
  const G = JSON.parse(await mo.page.eval(`JSON.stringify((function(){
    document.getElementById('v2navtoggle').click();
    var rows=Array.prototype.slice.call(document.querySelectorAll('.v2-drawer-settings .v2-drawer-row'));
    function vis(e){var cs=getComputedStyle(e);if(cs.display==='none')return false;var b=e.getBoundingClientRect();return b.width>0&&b.height>0;}
    var appr=rows.filter(function(r){return r.hasAttribute('data-v2-appearance-btn');});
    return {rowCount:rows.length, apprInDrawer:appr.length, apprVisible:appr.filter(vis).length,
      headApprVisible:Array.prototype.slice.call(document.querySelectorAll('.v2-head-tools > [data-v2-appearance-btn]')).filter(vis).length,
      rows:rows.map(function(r){return (r.textContent||'').trim().slice(0,14);})};
  })())`));
  ok('G1', '抽屉外观入口 1 行（不重复）', G.apprInDrawer === 1, JSON.stringify(G.rows));
  ok('G2', '移动端可见外观入口 = 1（头部隐藏、抽屉 1）',
    G.apprVisible === 1 && G.headApprVisible === 0, JSON.stringify({d: G.apprVisible, h: G.headApprVisible}));

  // H. 移动端点抽屉外观 → 内联展开两行
  const H = JSON.parse(await mo.page.eval(`JSON.stringify((function(){
    var a=document.querySelector('.v2-drawer-settings [data-v2-appearance-btn]');
    a.click();
    var p=document.querySelector('.v2-drawer-settings .v2-appearance-panel:not([hidden])');
    if(!p) return {panel:false, expanded:a.getAttribute('aria-expanded')};
    var cs=getComputedStyle(p);
    return {panel:true, expanded:a.getAttribute('aria-expanded'),
      position:cs.position, hasTheme:!!p.querySelector('[data-v2-theme-btn]'),
      hasStyle:!!p.querySelector('[data-v2-style-btn]'),
      width:Math.round(p.getBoundingClientRect().width)};
  })())`));
  ok('H1', '移动端外观展开为内联双行', H.panel === true && H.hasTheme === true && H.hasStyle === true && H.position === 'static', JSON.stringify(H));
  const Hw = JSON.parse(await mo.page.eval(`JSON.stringify((function(){
    var de=document.documentElement; return {sw:de.scrollWidth, cw:de.clientWidth, over:de.scrollWidth>de.clientWidth};})())`));
  ok('H2', '移动端 430 无横向溢出', Hw.over === false, JSON.stringify(Hw));

  try { await mo.close(); } catch (e) {}

  console.log('---');
  console.log(fail === 0 ? 'ALL PASS' : (fail + ' FAILED'));
  process.exit(fail === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });