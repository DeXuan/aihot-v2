const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/05-上海周末行动清单.html", {
    port: 9907, profile: "/tmp/_pbg3_" + Date.now(),
    viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 2500 });
  const page = t.page;
  await page.eval(`(function(){ try{ localStorage.setItem("aihot_theme_v3","dark"); }catch(e){} })()`);
  await page.reload ? null : null;
  await new Promise(r => setTimeout(r, 800));
  const d = await page.eval(`(function(){
    var tds = document.querySelectorAll("td");
    var light = 0, styled = 0, sample = null;
    for (var i=0;i<tds.length;i++){
      var cs = getComputedStyle(tds[i]);
      var m=/rgba?\\(([^)]+)\\)/.exec(cs.backgroundColor||"");
      if (m){ var q=m[1].split(",").map(Number); var l=(q[0]||0)*0.299+(q[1]||0)*0.587+(q[2]||0)*0.114; if (l>200) light++; }
      if (tds[i].getAttribute("style")) styled++;
      if (i===1) sample = { bg: cs.backgroundColor, inline: (tds[i].getAttribute("style")||"").slice(0,80) };
    }
    return { darkfixFlag: window.__v2DarkFix || null, theme: document.documentElement.getAttribute("data-theme"),
      tdTotal: tds.length, tdLight: light, tdWithStyle: styled, sample: sample,
      hasDarkFixScript: Array.prototype.some.call(document.scripts, function(s){ return (s.textContent||"").indexOf("v2darkfix")>=0; }) };
  })()`);
  console.log(JSON.stringify(d, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
