// #354 截图生成：8 套主题（4 风格 × 2 明暗）首页截图 → docs/theme-screenshots/
// 用法: cd /opt/aihot-v2 && CHROME_BIN=/usr/bin/google-chrome node _qa/shot_themes.js
const cdp = (() => { const c= ['./cdp_util','../tests/cdp_util','../_qa/cdp_util']; for (const x of c) { try { return require(x); } catch(e){} } throw new Error('no cdp_util'); })();
const fs = require('fs');
const path = require('path');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const OUT_DIR = '/opt/aihot-v2/docs/theme-screenshots';

(async () => {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const combos = [
    ['tech','light'], ['tech','dark'],
    ['minimal','light'], ['minimal','dark'],
    ['warm','light'], ['warm','dark'],
    ['pro','light'], ['pro','dark'],
  ];
  for (const [style, theme] of combos) {
    const t = await cdp.open(ORIGIN + '/web/', {
      port: 9820 + (combos.indexOf([style,theme])),
      profile: '/tmp/_b_shot_' + Date.now(),
      viewport: { width: 1440, height: 900, dsf: 1 },
      settleMs: 3000,
    });
    await new Promise(r => setTimeout(r, 2500));
    // 应用目标主题（默认 tech/light，强制覆盖）
    await t.page.eval(`(function(){
      document.documentElement.setAttribute('data-style','${style}');
      document.documentElement.setAttribute('data-theme','${theme}');
      // 同步持久化，避免 THEME_BOOT 回调覆盖
      try { localStorage.setItem('aihot_style_v1','${style}'); localStorage.setItem('aihot_theme_v3','${theme}'); } catch(e){}
      return true;
    })()`);
    await new Promise(r => setTimeout(r, 1200));
    const file = path.join(OUT_DIR, `home-${style}-${theme}.png`);
    await t.page.screenshot(file, { fullPage: false });
    console.log('saved', file);
    try { await t.chrome.close(); } catch(e){}
  }
  console.log('DONE', combos.length, 'screenshots');
  process.exit(0);
})().catch(e=>{ console.log('FATAL', e.message); process.exit(2); });