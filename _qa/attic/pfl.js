const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/", {
    port: 9911, profile: "/tmp/_pfl_" + Date.now(),
    viewport: { width: 390, height: 900, deviceScaleFactor: 2 }, settleMs: 2500 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 800));
  const d = await page.eval(`(function(){
    var el = document.getElementById("friendlinks");
    if (!el) return {found:false};
    var cs = getComputedStyle(el), r = el.getBoundingClientRect();
    var links = el.querySelectorAll("a[href]");
    var parentPane = el.closest("[id^=pane], .v2-pane, details");
    return {found:true, display:cs.display, visibility:cs.visibility, opacity:cs.opacity,
      height:Math.round(r.height), top:Math.round(r.top), links:links.length,
      hiddenAttr:el.hasAttribute("hidden"),
      parentPane: parentPane ? (parentPane.id || parentPane.className) : null,
      parentHidden: parentPane ? parentPane.hasAttribute("hidden") : null,
      checkVis: el.checkVisibility ? el.checkVisibility() : null,
      bodyScrollH: document.body.scrollHeight};
  })()`);
  console.log(JSON.stringify(d, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
