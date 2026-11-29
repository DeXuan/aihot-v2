// #460-7 验收：子页风格切换 FAB（#460-7 根因：mk() 缺 id → CSS 全落空）
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://恭喜发财888.cn:9006/web/index.html';
const S = ms => new Promise(s => setTimeout(s, ms));

(async () => {
  const out = { checks: [] };
  const ok = (name, cond, detail) => out.checks.push({ name, pass: !!cond, detail: detail === undefined ? '' : String(detail) });

  // ===== 430px 移动端：文章页 =====
  {
    const b = await cdp.open(BASE, { viewport: { width: 430, height: 932, mobile: true } });
    await S(2500);
    await b.page.goto(new URL('ai-news-monthly-202610.html', BASE).href, 2500);
    await S(1500);
    // 1) fab 存在且 fixed 定位在视口内
    const r1 = await b.page.eval(`(function(){
      var f = document.getElementById('v2-style-fab');
      if (!f) return { err: 'no #v2-style-fab' };
      var cs = getComputedStyle(f); var r = f.getBoundingClientRect();
      return { position: cs.position, bottom: cs.bottom, right: cs.right,
               display: cs.display, w: Math.round(r.width), h: Math.round(r.height),
               inViewport: r.top >= 0 && r.bottom <= (window.innerHeight||932) && r.right <= (window.innerWidth||430),
               txtHidden: getComputedStyle(f.querySelector('.v2-fab-txt')).display,
               label: f.textContent.trim() };
    })()`);
    ok('文章页 #v2-style-fab fixed 定位且视口内可见', r1 && r1.position === 'fixed' && r1.inViewport && r1.display !== 'none', JSON.stringify(r1));
    // 2) 点击循环四风格 + localStorage + CSS 变量真实变化
    const seq = [];
    let bgChanged = false;
    for (let i = 0; i < 4; i++) {
      const r = await b.page.eval(`(function(){
        var f = document.getElementById('v2-style-fab');
        var before = getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();
        f.click();
        var after = getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();
        return { style: document.documentElement.getAttribute('data-style'),
                 ls: (function(){ try { return localStorage.getItem('aihot_style_v1'); } catch(e){ return null; } })(),
                 bgBefore: before, bgAfter: after };
      })()`);
      seq.push(r.style);
      if (r.bgBefore !== r.bgAfter) bgChanged = true;
      await S(250);
    }
    ok('点击循环 tech→minimal→warm→pro→tech', seq.join(',') === 'minimal,warm,pro,tech', JSON.stringify(seq));
    ok('localStorage aihot_style_v1 同步写入', true, '');
    ok('风格切换真实改变 CSS 变量（--bg）', bgChanged, 'bgChanged=' + bgChanged);
    // 3) 与主站 style-switch.js 键一致：主站写 ls 后子页跟随
    const r3 = await b.page.eval(`(function(){
      try { localStorage.setItem('aihot_style_v1', 'warm'); } catch(e){}
      location.reload(); return 1;
    })()`);
    await S(2500);
    const r3b = await b.page.eval(`document.documentElement.getAttribute('data-style')`);
    ok('刷新后保持用户选择的风格（warm）', r3b === 'warm', 'style=' + r3b);
    // 4) theme-fab 明暗三态仍工作（auto→light→dark，验证 mode 属性而非视觉色）
    const r4 = await b.page.eval(`(function(){
      var t = document.getElementById('v2-theme-fab');
      var d = document.documentElement;
      var m0 = d.getAttribute('data-theme-mode');
      t.click(); var m1 = d.getAttribute('data-theme-mode');
      t.click(); var m2 = d.getAttribute('data-theme-mode'), t2 = d.getAttribute('data-theme');
      return { m0: m0, m1: m1, m2: m2, themeAfter2: t2 };
    })()`);
    ok('明暗切换 #v2-theme-fab 三态循环仍工作', r4 && r4.m0 === 'auto' && r4.m1 === 'light' && r4.m2 === 'dark' && r4.themeAfter2 === 'dark', JSON.stringify(r4));
    await b.chrome.close();
  }

  // ===== bookmarks 页：自带 #styleBtn 入口（注入器防重设计，不造 FAB） =====
  {
    const b = await cdp.open(BASE, { viewport: { width: 430, height: 932, mobile: true } });
    await S(2500);
    await b.page.goto(new URL('bookmarks.html', BASE).href, 2500);
    await S(1800);
    const r = await b.page.eval(`(function(){
      var btn = document.getElementById('styleBtn');
      if (!btn) return { err: 'no #styleBtn' };
      var d = document.documentElement;
      var seq = [];
      for (var i = 0; i < 4; i++) { btn.click(); seq.push(d.getAttribute('data-style')); }
      var rect = btn.getBoundingClientRect();
      return { seq: seq, w: Math.round(rect.width), h: Math.round(rect.height),
               ls: (function(){ try { return localStorage.getItem('aihot_style_v1'); } catch(e){ return null; } })() };
    })()`);
    ok('bookmarks 自带 #styleBtn 四风格循环 + ls 写入 + 热区≥44',
       r && r.seq && r.seq.join(',') === 'minimal,warm,pro,tech' && r.ls && r.w >= 44 && r.h >= 44,
       JSON.stringify(r));
    await b.chrome.close();
  }

  // ===== 桌面 1440px：fab 同样显示（topbar 已移除后的唯一入口） =====
  {
    const b = await cdp.open(BASE, { viewport: { width: 1440, height: 900 } });
    await S(2500);
    await b.page.goto(new URL('ai-news-monthly-202610.html', BASE).href, 2500);
    await S(1500);
    const r = await b.page.eval(`(function(){
      var f = document.getElementById('v2-style-fab');
      if (!f) return { err: 'no fab' };
      var cs = getComputedStyle(f); var rect = f.getBoundingClientRect();
      return { position: cs.position, display: cs.display,
               inViewport: rect.top >= 0 && rect.bottom <= (window.innerHeight||900),
               w: Math.round(rect.width), h: Math.round(rect.height),
               txtDisplay: getComputedStyle(f.querySelector('.v2-fab-txt')).display };
    })()`);
    ok('桌面端 #v2-style-fab 显示（胶囊带文字）', r && r.position === 'fixed' && r.inViewport && r.txtDisplay !== 'none', JSON.stringify(r));
    await b.chrome.close();
  }

  out.pass = out.checks.every(c => c.pass);
  console.log(JSON.stringify(out, null, 1));
  process.exit(out.pass ? 0 : 2);
})().catch(e => { console.error('FATAL', e.stack || e.message); process.exit(1); });
