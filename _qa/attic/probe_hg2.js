const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/index.html", {
    port: 9898, profile: "/tmp/_p11c_" + Date.now(),
    viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 1500 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await page.eval(`(function(){ try{ localStorage.setItem("aihot_theme_v3","dark"); }catch(e){} })()`);
  await page.goto(ORIGIN + "/web/mp-20261013-xiaomi-pro-hackintosh-guide.html", 1200);
  await page.eval(`(function(){ try{ localStorage.setItem("aihot_theme_v3","dark"); }catch(e){}
    document.documentElement.setAttribute("data-theme","dark"); })()`);
  await new Promise(r => setTimeout(r, 300));
  const d = await page.eval(`(function(){
    var out = [];
    var all = document.querySelectorAll("*");
    for (var i = 0; i < all.length; i++) {
      var el = all[i], cs = getComputedStyle(el);
      var fs2 = parseFloat(cs.fontSize) || 0;
      var hasT = false;
      for (var n = 0; n < el.childNodes.length; n++)
        if (el.childNodes[n].nodeType === 3 && el.childNodes[n].textContent.trim()) hasT = true;
      if (hasT && fs2 > 0 && fs2 < 12) {
        out.push({ tag: el.tagName, cls: (el.className||"").toString().slice(0,26), fs: fs2,
          inline: (el.getAttribute("style")||"").slice(0,80),
          txt: (el.textContent||"").trim().slice(0,18) });
        if (out.length >= 5) break;
      }
    }
    return out;
  })()`);
  console.log("count:", d.length);
  d.forEach(x => console.log(JSON.stringify(x)));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
