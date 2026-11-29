const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";

(async () => {
  const t = await cdp.open(ORIGIN + "/web/", {
    port: 9924, profile: "/tmp/_psrch_" + Date.now(),
    viewport: { width: 390, height: 900, deviceScaleFactor: 2 }, settleMs: 2200 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 700));

  const dom = await page.eval(`(function(){
    var btns = document.querySelectorAll("[class*=search]");
    var out = [];
    for (var i=0;i<btns.length;i++){
      var e = btns[i], r = e.getBoundingClientRect();
      out.push({ tag:e.tagName, cls:(e.className||"").toString().slice(0,30),
        vis: e.checkVisibility ? e.checkVisibility() : null,
        w: Math.round(r.width), h: Math.round(r.height),
        txt:(e.textContent||"").trim().slice(0,10) });
    }
    return { count: btns.length, items: out.slice(0,8),
      searchJsLoaded: Array.prototype.some.call(document.scripts, function(s){return (s.src||"").indexOf("search.js")>=0}),
      statsJsLoaded: Array.prototype.some.call(document.scripts, function(s){return (s.src||"").indexOf("stats.js")>=0}) };
  })()`);
  console.log("搜索相关 DOM:", JSON.stringify(dom, null, 1));

  // 试 Ctrl+K
  const keyed = await page.eval(`(function(){
    try{
      var ev = new KeyboardEvent("keydown", {key:"k", code:"KeyK", ctrlKey:true, metaKey:true, bubbles:true});
      document.dispatchEvent(ev);
      window.dispatchEvent(ev);
      return "dispatched";
    }catch(e){ return "ERR:" + e.message; }
  })()`);
  await new Promise(r => setTimeout(r, 900));
  const after = await page.eval(`(function(){
    var ov = document.querySelector("#v2-search-overlay, .v2-search-overlay, [class*=search-overlay], [class*=search-modal]");
    var inp = document.querySelector("input[type=search], [class*=search] input");
    return { overlay: !!ov, overlayVisible: ov ? (ov.checkVisibility ? ov.checkVisibility() : null) : null,
      input: !!inp, inputVisible: inp ? inp.getBoundingClientRect().height > 4 : null };
  })()`);
  console.log("Ctrl+K:", keyed, "| 结果:", JSON.stringify(after));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
