const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/", {
    port: 9916, profile: "/tmp/_pfl6_" + Date.now(),
    viewport: { width: 1440, height: 900, deviceScaleFactor: 1 }, settleMs: 2000 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 800));
  const before = await page.eval(`(function(){
    var as = document.querySelectorAll(".v2-foot-nav a");
    return { cnt: as.length, hasFL: !!document.getElementById("friendlinks") };
  })()`);
  const clicked = await page.eval(`(function(){
    var as = document.querySelectorAll(".v2-foot-nav a");
    for (var i=0;i<as.length;i++){
      if ((as[i].getAttribute("href")||"").indexOf("pane=more") >= 0) { as[i].click(); return "CLICKED"; }
    }
    return "NO_LINK";
  })()`);
  await new Promise(r => setTimeout(r, 1500));
  const after = await page.eval(`(function(){
    var el = document.getElementById("friendlinks");
    var grid = el ? el.querySelector(".v2-links") : null;
    var cols = grid ? getComputedStyle(grid).gridTemplateColumns.split(" ").length : 0;
    return { flExists: !!el, flLinks: el ? el.querySelectorAll("a[href]").length : 0,
      cols: cols, scrollY: Math.round(window.pageYOffset),
      flTop: el ? Math.round(el.getBoundingClientRect().top) : null,
      overflowX: document.documentElement.scrollWidth > window.innerWidth + 2 };
  })()`);
  console.log("before:", JSON.stringify(before), "| click:", clicked);
  console.log("after:", JSON.stringify(after));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
