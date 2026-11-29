const { open } = require("/opt/aihot-v2/_qa/cdp_util.js");
const URL = "https://127.0.0.1:9006/web/token-dashboard.html";

(async () => {
  const { page } = await open(URL, {
    port: 9434,
    viewport: { width: 1440, height: 1000 },
    settleMs: 3500,
  });
  await page.eval("new Promise(r=>setTimeout(r,1200))");
  await page.screenshot("/tmp/td_after_desktop.png");

  // 移动端
  await page.setViewport(430, 932, 2, true);
  await page.eval("new Promise(r=>setTimeout(r,900))");
  await page.screenshot("/tmp/td_after_mobile.png");

  // 收集关键 KPI 文本
  const kpi = await page.eval(`(function(){
    var t = document.body.innerText || '';
    return t.slice(0, 1200);
  })()`);
  console.log("=== 页面文本前 1200 字 ===");
  console.log(kpi);
  try { await page.close(); } catch (e) {}
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(2); });