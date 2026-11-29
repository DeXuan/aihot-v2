const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/", {
    port: 9914, profile: "/tmp/_pfl4_" + Date.now(),
    viewport: { width: 390, height: 900, deviceScaleFactor: 2 }, settleMs: 2000 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 800));
  // 点击页脚「友情链接」
  const clicked = await page.eval(`(function(){
    var a = document.querySelector(".v2-foot-nav a[href=\"#pane=more\"]");
    if (!a) return "NO_LINK";
    a.click(); return "CLICKED";
  })()`);
  await new Promise(r => setTimeout(r, 1200));
  const d = await page.eval(`(function(){
    var el = document.getElementById("friendlinks");
    var pane = document.querySelector("[data-pane=more]");
    return { href: location.href, clickedClicked: true,
      paneDisplay: pane ? getComputedStyle(pane).display : null,
      flExists: !!el, flVisible: el && el.checkVisibility ? el.checkVisibility() : null,
      flLinks: el ? el.querySelectorAll("a[href]").length : 0,
      firstLink: el ? (el.querySelector("a[href]")||{}).textContent : null,
      scrollY: Math.round(window.pageYOffset),
      flTop: el ? Math.round(el.getBoundingClientRect().top) : null };
  })()`);
  console.log("click:", clicked);
  console.log(JSON.stringify(d, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
