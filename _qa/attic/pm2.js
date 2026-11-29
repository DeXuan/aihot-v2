const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";

(async () => {
  const t = await cdp.open(ORIGIN + "/web/#pane=more", {
    port: 9922, profile: "/tmp/_pm2_" + Date.now(),
    viewport: { width: 390, height: 900, deviceScaleFactor: 2 }, settleMs: 2400 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 900));

  const more = await page.eval(`(function(){
    var pane = document.querySelector("[data-pane=more]");
    if (!pane) return {err:"no pane"};
    var out = [];
    var blocks = pane.querySelectorAll("[data-block-key]");
    for (var i=0;i<blocks.length;i++){
      var b = blocks[i];
      var h2 = b.querySelector(".v2-h2, h2");
      var links = b.querySelectorAll("a[href]");
      var btns = b.querySelectorAll("button");
      out.push({ key: b.getAttribute("data-block-key"),
        title: h2 ? (h2.textContent||"").trim().slice(0,14) : "(无标题)",
        links: links.length, buttons: btns.length,
        visible: b.checkVisibility ? b.checkVisibility() : null,
        h: Math.round(b.getBoundingClientRect().height) });
    }
    return { blocks: out, paneH: Math.round(pane.getBoundingClientRect().height) };
  })()`);

  const stats = await page.eval(`(function(){
    var p = document.querySelector("[data-pane=stats]");
    if (!p) return {err:"no stats pane"};
    var h2s = p.querySelectorAll(".v2-h2, h2");
    return { blocks: p.querySelectorAll("[data-block-key]").length,
      titles: Array.prototype.map.call(h2s, function(h){return (h.textContent||"").trim().slice(0,16)}).slice(0,8),
      h: Math.round(p.getBoundingClientRect().height) };
  })()`);

  console.log("more pane:", JSON.stringify(more, null, 1));
  console.log("stats pane:", JSON.stringify(stats, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
