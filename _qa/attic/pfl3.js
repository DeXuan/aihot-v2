const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/#pane=more", {
    port: 9913, profile: "/tmp/_pfl3_" + Date.now(),
    viewport: { width: 390, height: 900, deviceScaleFactor: 2 }, settleMs: 2500 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 900));
  const d = await page.eval(`(function(){
    var el = document.getElementById("friendlinks");
    var pane = document.querySelector("[data-pane=more]");
    return { href: location.href,
      paneExists: !!pane,
      paneHidden: pane ? pane.hasAttribute("hidden") : null,
      paneDisplay: pane ? getComputedStyle(pane).display : null,
      flExists: !!el,
      flVisible: el ? (el.checkVisibility ? el.checkVisibility() : null) : null,
      flLinks: el ? el.querySelectorAll("a[href]").length : 0,
      exp: el ? el.getBoundingClientRect().height : null,
      navTexts: Array.prototype.map.call(document.querySelectorAll("nav a, .v2-tab, [role=tab]"), function(a){return (a.textContent||"").trim().slice(0,8)}).slice(0,12)
    };
  })()`);
  console.log(JSON.stringify(d, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
