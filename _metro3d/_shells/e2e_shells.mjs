// 3 个新聚合壳 E2E：逐 tab 点击激活后实测 iframe 内容（不能只看 HTTP 200）
//
// 血泪铁律（2026-11-02 治理壳全空白事故）：
//   nginx 缺 location → frame-ancestors 'none' 拦掉 → **HTTP 200、头全对、DOM 完整，
//   用户看到的是一片空白**。所以断言必须落到 `contentDocument.body.innerHTML.length`。
//   且必须**先逐 tab 点击激活**：懒加载 tab 未激活时 iframe 只有 data-src、没有 src，
//   contentDocument 是 about:blank，innerHTML 长度为 0 → 假失败。
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
const M = await import('../cdp_util.js');

const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const BASE = process.env.PROD_URL || 'https://127.0.0.1:9006';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(HERE, 'shots');
fs.mkdirSync(OUT, { recursive: true });

let pass = 0, fail = 0; const fails = [];
function ok(n, c, i) {
  if (c) { pass++; console.log('  ✓ ' + n + (i ? '  ' + i : '')); }
  else { fail++; fails.push(n + (i ? '  ' + i : '')); console.log('  ✗ ' + n + (i ? '  ' + i : '')); }
}

const SHELLS = [
  { slug: 'inquiry',   title: '假设检验场', tabs: ['probe', 'trial', 'heresy'] },
  { slug: 'audit',     title: '人生审计台', tabs: ['friction', 'drift', 'pacts', 'halo'] },
  { slug: 'chronicle', title: '叙事编年',   tabs: ['saga', 'fossil', 'idiom', 'proxy'] },
];

const { chrome, page } = await M.open(BASE + '/web/inquiry/', {
  chrome: CHROME, viewport: { width: 1440, height: 900, dsf: 1 },
  settleMs: 3500,
  args: ['--ignore-certificate-errors', '--disable-http2'],
});

try {
  for (const sh of SHELLS) {
    console.log('\n===== 壳 /web/' + sh.slug + '/ =====');

    // 深链等效全新启动（cdp_util 同端口多次 open 会互杀 Chrome，故用 hash + reload）
    await page.eval(`(()=>{ location.href = '${BASE}/web/${sh.slug}/'; return 1; })()`);
    await M.wait(2500);

    const meta = await page.eval(`(()=>{
      const h1 = document.querySelector('.brand-text');
      const tabs = [...document.querySelectorAll('button[role="tab"]')];
      const iframes = [...document.querySelectorAll('.panel iframe')];
      return {
        title: h1 ? h1.textContent.trim() : null,
        tabCount: tabs.length,
        tabApps: tabs.map(t => t.getAttribute('data-app')),
        iframeCount: iframes.length,
        // 懒加载态：未激活的 tab 只有 data-src
        withSrc: iframes.filter(f => f.getAttribute('src')).length,
        withDataSrc: iframes.filter(f => f.getAttribute('data-src')).length,
        hasSkip: !!document.getElementById('skip-link'),
        roleTablist: !!document.querySelector('[role="tablist"]'),
      };
    })()`);

    ok('标题正确', meta.title && meta.title.indexOf(sh.title) === 0, meta.title);
    ok('tab 数 = ' + sh.tabs.length, meta.tabCount === sh.tabs.length, '实际 ' + meta.tabCount);
    ok('tab 顺序正确', JSON.stringify(meta.tabApps) === JSON.stringify(sh.tabs), meta.tabApps.join(','));
    ok('iframe 数 = tab 数', meta.iframeCount === sh.tabs.length);
    ok('懒加载：初始仅 1 个有 src', meta.withSrc === 1, 'src=' + meta.withSrc + ' dataSrc=' + meta.withDataSrc);
    ok('skip-link 存在', meta.hasSkip);
    ok('role=tablist 存在', meta.roleTablist);

    // 逐 tab 点击激活 → 实测 iframe 内容
    for (let i = 0; i < sh.tabs.length; i++) {
      const app = sh.tabs[i];
      // 点击真实 tab 按钮（铁律：不能直接改 store/state，要走真实 UI）
      await page.eval(`(()=>{
        const t = document.getElementById('tab-${app}');
        if (t) t.click();
        return 1;
      })()`);
      await M.wait(2200);

      const r = await page.eval(`(()=>{
        const p = document.getElementById('panel-${app}');
        if (!p) return { err: 'panel 缺失' };
        const f = p.querySelector('iframe');
        if (!f) return { err: 'iframe 缺失' };
        const src = f.getAttribute('src');
        let len = -1, ready = null, title = null, err2 = null;
        try {
          const d = f.contentDocument;
          if (d) {
            ready = d.readyState;
            len = d.body ? d.body.innerHTML.length : 0;
            title = d.title || null;
          } else { err2 = 'contentDocument 为 null'; }
        } catch (e) { err2 = String(e).slice(0, 90); }
        return {
          src, len, ready, title, err: err2,
          panelActive: p.classList.contains('active'),
          hidden: p.hasAttribute('hidden'),
          selected: (document.getElementById('tab-${app}') || {}).getAttribute
            ? document.getElementById('tab-${app}').getAttribute('aria-selected') : null,
          openHref: (document.getElementById('open-standalone') || {}).getAttribute
            ? document.getElementById('open-standalone').getAttribute('href') : null,
        };
      })()`);

      if (r.err) { ok(app + ' iframe 可访问', false, r.err); continue; }

      // 断言组
      ok(app + ' 面板 active', r.panelActive === true);
      ok(app + ' 面板非 hidden', r.hidden === false);
      ok(app + ' tab 已选中', r.selected === 'true');
      ok(app + ' src 已设置', !!r.src && r.src.indexOf(app) !== -1, r.src || '(空)');
      // ★ 核心：内容实测 > 500 字符（空白的唯一可信判据）
      ok(app + ' iframe 内容非空', r.len > 500, 'len=' + r.len + ' title=' + (r.title || '').slice(0, 24));
      ok(app + ' 独立打开链接跟随', r.openHref && r.openHref.indexOf(app) !== -1, r.openHref || '(空)');
    }
  }

  // 截图（当前停在后一个壳的末 tab）
  const shot = path.join(OUT, 'shells_e2e.png');
  try { await page.screenshot(shot); console.log('\n截图: ' + shot); } catch (e) {}

} finally {
  try { await chrome.close(); } catch (e) {}
}

console.log('\n===== 结果 =====');
console.log(pass + '/' + (pass + fail) + ' 通过');
if (fail) { console.log('失败项：'); fails.forEach(f => console.log('  - ' + f)); }
const rep = path.join(OUT, 'shells_e2e.json');
fs.writeFileSync(rep, JSON.stringify({ pass, fail, fails }, null, 2));
console.log('报告: ' + rep);
process.exit(fail ? 1 : 0);