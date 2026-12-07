const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";

(async () => {
  const t = await cdp.open(ORIGIN + "/web/", {
    port: 9921, profile: "/tmp/_pane_" + Date.now(),
    viewport: { width: 390, height: 900, deviceScaleFactor: 2 }, settleMs: 2200 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 600));

  // 1) UI 可点击的 pane 切换控件（导航按钮）
  const ui = await page.eval(`(function(){
    var btns = document.querySelectorAll("[data-pane]");
    var out = [];
    for (var i=0;i<btns.length;i++){
      var b = btns[i];
      if ((b.className||"").toString().indexOf("v2-pane") >= 0) continue;
      out.push({ pane: b.getAttribute("data-pane"),
        txt: (b.textContent||"").replace(/\\s+/g," ").trim().slice(0,12),
        tag: b.tagName });
    }
    return out;
  })()`);

  // 2) 逐个点击并收集可见 block
  const results = {};
  for (const item of ui) {
    const r = await page.eval(`(function(p){
      var btns = document.querySelectorAll("[data-pane]");
      for (var i=0;i<btns.length;i++){
        if ((btns[i].className||"").toString().indexOf("v2-pane") >= 0) continue;
        if (btns[i].getAttribute("data-pane") === p) { btns[i].click(); break; }
      }
      return "ok";
    })(${JSON.stringify(item.pane)})`);
    await new Promise(r2 => setTimeout(r2, 700));
    const vis = await page.eval(`(function(){
      var out = [];
      var blocks = document.querySelectorAll("[data-block-key]");
      for (var i=0;i<blocks.length;i++){
        var e = blocks[i];
        if (e.checkVisibility ? e.checkVisibility() : true) {
          var r = e.getBoundingClientRect();
          if (r.height > 1) out.push(e.getAttribute("data-block-key"));
        }
      }
      return out;
    })()`);
    results[item.pane] = vis;
  }

  // 3) 全部 block（含未渲染的）
  const allBlocks = await page.eval(`(function(){
    return Array.prototype.map.call(document.querySelectorAll("[data-block-key]"),
      function(e){return e.getAttribute("data-block-key")});
  })()`);

  console.log("UI 切换控件:", JSON.stringify(ui));
  console.log();
  Object.keys(results).forEach(k => {
    console.log("pane " + k + " -> 可见区块: " + (results[k].join(",") || "(无)"));
  });
  console.log();
  console.log("DOM 中全部区块:", (allBlocks || []).join(","));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
