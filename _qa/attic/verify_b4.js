// verify_b4.js — 恢复的 47 份历史日报/周报抽检
// 检查：READ 层注入生效、无 JS 报错、FAB/目录/进度条/分享在位、主题层可切换
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const PAGES = [
  '/web/ai-news-daily-20260811.html',
  '/web/ai-news-daily-20260915.html',
  '/web/ai-news-daily-20260927.html',
  '/web/ai-news-weekly-20260821.html',
  '/web/ai-news-weekly-20260925.html',
];
const fs = require('fs');
const results = [];
let portSeed = 9950 + (process.pid % 30);

(async () => {
  for (const path of PAGES) {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + path, {
        port: portSeed++, profile: '/tmp/_vb4_' + Date.now() + '_' + Math.floor(Math.random() * 1e6),
        viewport: { width: 1280, height: 800 }, settleMs: 2600,
      });
      const d = await t.page.eval(`(function(){
        return {
          read: !!window.__v2ReadInited,
          bar: !!document.getElementById('v2-progress'),
          chip: !!document.getElementById('v2-resume'),
          share: !!document.getElementById('v2-share-fab'),
          homeFab: !!document.getElementById('v2-home-fab'),
          styleFab: !!(document.querySelector('#v2-style-fab,.v2-style-fab') || document.getElementById('styleBtn')),
          theme: document.documentElement.getAttribute('data-theme')||'',
          style: document.documentElement.getAttribute('data-style')||'',
          title: (document.title||'').slice(0,40),
          bodyLen: (document.body.innerText||'').length,
          hasToc: !!document.querySelector('.v2-toc')
        };
      })()`);
      const ok = d.read && d.bar && d.chip && d.share && d.homeFab && d.styleFab &&
        !!d.theme && !!d.style && d.bodyLen > 500;
      results.push({ path, ok, detail: d });
      console.log((ok ? '  OK   ' : '  BAD  ') + path + '  ' + JSON.stringify(d));
    } catch (e) {
      results.push({ path, ok: false, detail: String(e && e.message || e).slice(0, 120) });
      console.log('  EXC  ' + path + '  ' + String(e && e.message || e).slice(0, 120));
    } finally {
      if (t) { try { await t.chrome.close(); } catch (e2) {} }
    }
  }
  const pass = results.filter((r) => r.ok).length;
  fs.writeFileSync(__dirname + '/verify_b4_report.json',
    JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results }, null, 2));
  console.log('VERIFY-B4 TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
})();
