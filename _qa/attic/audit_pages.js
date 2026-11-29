/* audit_pages.js — 批量扫描多个页面的浅/深色对比度（用独立 probe_contrast.js） */
const c = require('/opt/aihot-v2/_qa/cdp_util.js');
const fs = require('fs');

const PAGES = [
  ['bookmarks.html', '收藏页'],
  ['token-dashboard.html', 'Token看板'],
  ['ai-news-daily-20261013.html', 'AI日报文章'],
  ['mp-20261013-ai-pc-build-list.html', '公众号文章'],
  ['starry-music.html', '游戏页'],
  ['server-diy/nodes-comparison-report.html', 'DIY报告'],
  ['fund-daily-20261012.html', '基金日报'],
  ['side-income-plan.html', '副业专题'],
];

const PROBE = fs.readFileSync('/opt/aihot-v2/_qa/probe_contrast.js', 'utf8');
if (PROBE.length < 1000) { process.stdout.write('probe 读取异常 len=' + PROBE.length + '\n'); process.exit(1); }

(async () => {
  for (const [path, label] of PAGES) {
    for (const theme of ['light', 'dark']) {
      let chrome;
      try {
        chrome = await c.launchChrome({ port: 9800 + Math.floor(Math.random() * 40), profile: '/opt/aihot-v2/_qa/_c_pg_' + Date.now() });
        const t = await c.openTarget(chrome.port, 'about:blank');
        const page = await c.attach(chrome.port, t);
        await page.setViewport(1440, 900, 1, false);
        await page.goto('https://localhost:9006/web/' + path, 4500);
        await new Promise(r => setTimeout(r, 1500));
        await page.eval(`document.documentElement.setAttribute('data-theme','${theme}')`);
        await new Promise(r => setTimeout(r, 600));
        const res = await page.eval(PROBE);
        if (res && res.__exc) { process.stdout.write("[" + label + "|" + theme + "] EXC " + String(res.__exc).slice(0, 160) + "\n"); continue; }
        const fails = res.filter(x => !x.pass).sort((a, b) => a.ratio - b.ratio);
        process.stdout.write("[" + label + "|" + theme + "] 检查 " + res.length + " · 失败 " + fails.length + "\n");
        fails.slice(0, 8).forEach(f => {
          process.stdout.write("    " + f.ratio.toFixed(2) + "(需" + f.need + ")[" + f.fs + "px" + (f.bold ? "B" : "") + "] "
            + f.sel.slice(0, 40) + " | " + JSON.stringify(f.txt) + " | fg=" + f.fg + " bg=" + f.bg + "\n");
        });
        if (fails.length > 8) process.stdout.write("    ...另有 " + (fails.length - 8) + " 个\n");
      } catch (e) {
        process.stdout.write("[" + label + "|" + theme + "] ERR " + e.message + "\n");
      } finally {
        if (chrome) await chrome.close();
      }
    }
  }
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
