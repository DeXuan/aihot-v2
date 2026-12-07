const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";

async function run(width, label) {
  const t = await cdp.open(ORIGIN + "/web/", {
    port: 9940 + width, profile: "/tmp/_tab" + width + "_" + Date.now(),
    viewport: { width: width, height: 900, deviceScaleFactor: 2 }, settleMs: 2200 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await new Promise(r => setTimeout(r, 700));

  const tabs = await page.eval(`(function(){
    var bs = document.querySelectorAll(".v2-seg-btn");
    var seg = document.querySelector(".v2-seg");
    var r = seg ? seg.getBoundingClientRect() : null;
    var over = seg ? (seg.scrollWidth > seg.clientWidth + 2) : null;
    return { count: bs.length,
      texts: Array.prototype.map.call(bs, function(b){return (b.textContent||"").trim()}),
      segW: r ? Math.round(r.width) : null, segScrollW: seg ? seg.scrollWidth : null,
      canScroll: over,
      pageOverflow: document.documentElement.scrollWidth > window.innerWidth + 2 };
  })()`);

  // 点「更多」
  const click = await page.eval(`(function(){
    var bs = document.querySelectorAll(".v2-seg-btn");
    for (var i=0;i<bs.length;i++){
      if (bs[i].getAttribute("data-pane") === "more") { bs[i].click(); return "CLICKED"; }
    }
    return "NO_BTN";
  })()`);
  await new Promise(r => setTimeout(r, 1400));

  const after = await page.eval(`(function(){
    var pane = document.querySelector("[data-pane=more]");
    var blocks = document.querySelectorAll("[data-pane=more] [data-block-key]");
    var vis = [];
    for (var i=0;i<blocks.length;i++){
      if (blocks[i].checkVisibility ? blocks[i].checkVisibility() : true) vis.push(blocks[i].getAttribute("data-block-key"));
    }
    var onBtn = document.querySelector(".v2-seg-btn.is-on");
    return { href: location.href,
      paneDisplay: pane ? getComputedStyle(pane).display : null,
      blocksVisible: vis,
      activeTab: onBtn ? (onBtn.textContent||"").trim() : null,
      ariaSel: onBtn ? onBtn.getAttribute("aria-selected") : null };
  })()`);

  console.log("===== " + label + " (" + width + "px) =====");
  console.log("tabs:", tabs.count, JSON.stringify(tabs.texts));
  console.log("seg 宽度:", tabs.segW, "scrollW:", tabs.segScrollW, "可横滑:", tabs.canScroll, "页面横向溢出:", tabs.pageOverflow);
  console.log("点击更多:", click, "->", JSON.stringify(after));
  console.log();
  await t.chrome.close();
}

(async () => {
  await run(390, "手机");
  await run(1440, "桌面");
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
