const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/", {
    port: 9915, profile: "/tmp/_pfl5_" + Date.now(),
    viewport: { width: 390, height: 900, deviceScaleFactor: 2 }, settleMs: 2000 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 800));

  const before = await page.eval(`(function(){
    var as = document.querySelectorAll(".v2-foot-nav a");
    var out = [];
    for (var i=0;i<as.length;i++) out.push({txt:(as[i].textContent||"").trim(), href:as[i].getAttribute("href")});
    return {footerLinks: out, hasFL: !!document.getElementById("friendlinks")};
  })()`);
  console.log("before:", JSON.stringify(before));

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
    var pane = document.querySelector("[data-pane=more]");
    return { href: location.href,
      paneDisplay: pane ? getComputedStyle(pane).display : null,
      flExists: !!el,
      flVisible: el ? (el.checkVisibility ? el.checkVisibility() : null) : null,
      flLinks: el ? el.querySelectorAll("a[href]").length : 0,
      firstLink: el && el.querySelector("a[href]") ? (el.querySelector("a[href]").textContent||"").trim().slice(0,20) : null,
      scrollY: Math.round(window.pageYOffset),
      flTop: el ? Math.round(el.getBoundingClientRect().top) : null };
  })()`);
  console.log("click:", clicked);
  console.log("after:", JSON.stringify(after, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
