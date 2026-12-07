// 最终视觉验证：版本号渲染 + 截图
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  const t = await cdp.open(ORIGIN + '/web/weave/', { port: 9667, profile: '/tmp/_b_fin' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3500 });

  const r = await t.page.eval(`(function(){
    try {
      const v = document.querySelector('.hero-version');
      const sub = document.querySelector('.hero-subtitle');
      const eyebrow = document.querySelector('.hero-eyebrow');
      const vr = v ? v.getBoundingClientRect() : null;
      return {
        version: v ? v.textContent : null,
        versionVisible: v ? v.offsetHeight > 0 : false,
        versionH: vr ? Math.round(vr.height) : 0,
        subtitleHasThreads: /跨应用线索/.test(sub ? sub.textContent : ''),
        eyebrow: eyebrow ? eyebrow.textContent.trim().slice(0,40) : null,
      };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('版本号渲染', r.version === 'v1.2.0', 'version=' + r.version);
  check('版本号可见', r.versionVisible === true, 'h=' + r.versionH);
  check('副标题提及跨应用线索', r.subtitleHasThreads === true, '');
  check('eyebrow 完整', /WEAVE · 织 — 人生叙事机/.test(r.eyebrow || ''), r.eyebrow);

  const shot = await t.page.screenshot('/tmp/weave_final_hero.png');
  check('截图成功', !!shot, shot || '');

  try { await t.chrome.close(); } catch (e) {}

  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });