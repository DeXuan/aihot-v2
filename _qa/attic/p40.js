const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/index.html", {
    port: 9903, profile: "/tmp/_ph40_" + Date.now(),
    viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 1500 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await page.goto(ORIGIN + "/web/mp-20261013-xiaomi-pro-hackintosh-guide.html", 2000);
  await page.eval(`(function(){ try{ localStorage.setItem("aihot_theme_v3","dark"); }catch(e){}
    document.documentElement.setAttribute("data-theme","dark"); })()`);
  await new Promise(r => setTimeout(r, 500));
  const d = await page.eval(`(function(){
    var out = [], n = 0;
    var cl = document.querySelectorAll("a[href],button,[role=button],input,select");
    for (var j=0;j<cl.length;j++){
      var c3=cl[j], s3=getComputedStyle(c3);
      if (s3.display==="none"||s3.visibility==="hidden"||s3.position==="fixed"||s3.display==="inline") continue;
      if (c3.classList && c3.classList.contains("sr-only")) continue;
      var r3=c3.getBoundingClientRect();
      if (r3.width<=0||r3.height<=0) continue;
      var dense = c3.closest(".nav, .v2-sects-row");
      var minHot = dense ? 40 : 44;
      if (r3.width<minHot||r3.height<minHot) {
        n++;
        if (out.length<6) out.push({tag:c3.tagName, cls:(c3.className||"").toString().slice(0,18),
          w:Math.round(r3.width), h:Math.round(r3.height), disp:s3.display, mh:s3.minHeight,
          txt:(c3.textContent||"").trim().slice(0,14), minHot:minHot});
      }
    }
    return {n:n, sample:out};
  })()`);
  console.log(JSON.stringify(d, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
