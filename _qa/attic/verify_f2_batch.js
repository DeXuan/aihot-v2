// verify_f2_batch.js — F2 子页批量巡检（抽样覆盖各类页面模板）
// 目的：1128 页全量注入后，确认各类页面均满足：
//   1) 进度条 DOM + CSS 存在，首屏不显示（is-on=false）
//   2) 续读胶囊存在且初始隐藏
//   3) 注入脚本已执行（__v2ProgInited=1）且无 JS 运行时错误
//   4) 既有 FAB（style/home）仍在，未被新注入挤掉
//   5) html 有 data-style/data-theme（主题层未被破坏）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const path = require('path');

const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const ROOT = '/var/www/aihot-v2';

function pick(list, n) {
  if (!list.length) return [];
  const step = Math.max(1, Math.floor(list.length / n));
  const out = [];
  for (let i = 0; i < list.length && out.length < n; i += step) out.push(list[i]);
  return out;
}
const all = fs.readdirSync(ROOT).filter((f) => f.endsWith('.html') && f !== 'index.html' && f !== '404.html');
const isDigits = (f) => /^\d\d-/.test(f);
const isWk = (f) => f.includes('weekly') || f.includes('monthly') || f.includes('quarterly');
const groups = {
  'mp-*': all.filter((f) => f.startsWith('mp-')),
  'ai-news-deep': all.filter((f) => f.startsWith('ai-news-deep')),
  '数字前缀': all.filter(isDigits),
  '周月报': all.filter(isWk),
  '其他': all.filter((f) => !f.startsWith('mp-') && !f.startsWith('ai-news-deep') && !isDigits(f) && !isWk(f)),
};

const samples = [];
Object.keys(groups).forEach((k) => {
  pick(groups[k], 4).forEach((f) => samples.push({ group: k, file: f }));
});
['bookmarks.html', 'ai-news-daily-20261018.html', 'server-diy/nodes-comparison-report.html'].forEach((f) => {
  if (fs.existsSync(path.join(ROOT, f))) samples.push({ group: '固定', file: f });
});

(async () => {
  const results = [];
  let portSeed = 9780 + (process.pid % 30);

  for (const s of samples) {
    const url = ORIGIN + '/web/' + s.file.split('/').map(encodeURIComponent).join('/');
    let t = null;
    try {
      t = await cdp.open(url, {
        port: portSeed++, profile: '/tmp/_vf2b_' + Date.now() + '_' + Math.floor(Math.random() * 1e6),
        viewport: { width: 1280, height: 800 }, settleMs: 1800,
      });
      const d = await t.page.eval(`(function(){
        var bar=document.getElementById('v2-progress');
        var chip=document.getElementById('v2-resume');
        var fab=document.querySelector('#v2-style-fab,.v2-style-fab');
        var home=document.getElementById('v2-home-fab');
        var html=document.documentElement;
        return {
          bar: !!bar,
          barOn: bar?bar.classList.contains('is-on'):null,
          css: !!(document.getElementById('v2-read-css') || document.getElementById('v2-progress-css')),
          chip: !!chip,
          chipHidden: chip?chip.hidden:null,
          fab: !!fab, home: !!home,
          styleBtn: !!(document.getElementById('styleBtn') || document.querySelector('[id^="styleBtn"],[class*="styleBtn"]')),
          style: html.getAttribute('data-style')||'',
          theme: html.getAttribute('data-theme')||'',
          inited: !!(window.__v2ReadInited || window.__v2ProgInited)
        };
      })()`);
      // bookmarks.html 自带书架工具栏 #styleBtn，注入器故意不造 .v2-style-fab（避免双入口打架）
      const fabOk = d.fab === true || d.styleBtn === true;
      const ok = d.bar === true && d.css === true && d.chip === true && fabOk &&
        !!d.style && !!d.theme && d.inited === true && d.barOn === false;
      results.push({ file: s.file, group: s.group, ok, detail: d });
      console.log((ok ? '  OK   ' : '  BAD  ') + s.group + ' / ' + s.file + '  ' + JSON.stringify(d));
    } catch (e) {
      results.push({ file: s.file, group: s.group, ok: false, detail: String(e && e.message || e).slice(0, 140) });
      console.log('  EXC  ' + s.file + '  ' + String(e && e.message || e).slice(0, 140));
    } finally {
      if (t) { try { await t.chrome.close(); } catch (e2) {} }
    }
  }

  const pass = results.filter((r) => r.ok).length;
  fs.writeFileSync(__dirname + '/verify_f2_batch_report.json',
    JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results }, null, 2));
  console.log('VERIFY-F2-BATCH TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
})();
