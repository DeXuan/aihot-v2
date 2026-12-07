const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";

(async () => {
  const t = await cdp.open(ORIGIN + "/web/", {
    port: 9923, profile: "/tmp/_pfoot_" + Date.now(),
    viewport: { width: 390, height: 900, deviceScaleFactor: 2 }, settleMs: 2000 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 700));

  const links = await page.eval(`(function(){
    var as = document.querySelectorAll(".v2-foot-nav a");
    return Array.prototype.map.call(as, function(a){
      return { txt:(a.textContent||"").trim(), href:a.getAttribute("href"), jump:a.getAttribute("data-jump") }; });
  })()`);
  console.log("页脚入口:", links.length, "个");
  links.forEach(l => console.log("  " + l.txt + "  -> " + l.href + (l.jump ? "  [jump " + l.jump + "]" : "")));

  console.log();
  for (let i = 0; i < links.length; i++) {
    const l = links[i];
    await page.eval(`(function(idx){
      var as = document.querySelectorAll(".v2-foot-nav a");
      if (as[idx]) as[idx].click();
    })(${i})`);
    await new Promise(r => setTimeout(r, 1100));
    const r = await page.eval(`(function(jump){
      var pane = jump ? document.querySelector("[data-pane=more]") : document.querySelector("[data-pane=stats]");
      var paneVisible = pane ? (pane.checkVisibility ? pane.checkVisibility() : null) : null;
      var el = jump ? document.querySelector('[data-block-key="' + jump + '"]') : null;
      var h2 = el ? el.querySelector(".v2-h2, h2") : null;
      return { pane: jump ? "more" : "stats", paneVisible: paneVisible,
        block: jump || "(stats)", blockTitle: h2 ? (h2.textContent||"").trim().slice(0,12) : null,
        top: el ? Math.round(el.getBoundingClientRect().top) : null,
        scrollY: Math.round(window.pageYOffset) };
    })(${JSON.stringify(l.jump)})`);
    console.log("点击「" + l.txt + "」 -> pane=" + r.pane + " 可见=" + r.paneVisible +
      " | block=" + r.block + "(" + (r.blockTitle || "-") + ") top=" + r.top + " scrollY=" + r.scrollY);
    await page.eval(`(function(){ window.scrollTo(0,0); })()`);
    await new Promise(r2 => setTimeout(r2, 250));
  }
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
