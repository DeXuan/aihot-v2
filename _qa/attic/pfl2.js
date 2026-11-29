const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/", {
    port: 9912, profile: "/tmp/_pfl2_" + Date.now(),
    viewport: { width: 390, height: 900, deviceScaleFactor: 2 }, settleMs: 2500 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 600));
  const d = await page.eval(`(function(){
    return { href: location.href, title: document.title,
      htmlLen: document.documentElement.outerHTML.length,
      bodyLen: document.body ? document.body.innerHTML.length : 0,
      ids: Array.prototype.slice.call(document.querySelectorAll("[id]"),0,).length,
      hasFL: !!document.getElementById("friendlinks"),
      blocks: Array.prototype.map.call(document.querySelectorAll("[data-block-key]"), function(e){return e.getAttribute("data-block-key")}).slice(0,20)
    };
  })()`);
  console.log(JSON.stringify(d, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
