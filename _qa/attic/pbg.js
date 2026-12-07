const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/05-上海周末行动清单.html", {
    port: 9905, profile: "/tmp/_pbg_" + Date.now(),
    viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 2500 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await page.eval(`(function(){ try{ localStorage.setItem("aihot_theme_v3","dark"); }catch(e){}
    document.documentElement.setAttribute("data-theme","dark"); })()`);
  await new Promise(r => setTimeout(r, 1200));
  const d = await page.eval(`(function(){
    function bg(sel){ var e=document.querySelector(sel); if(!e) return "NOEL";
      var cs=getComputedStyle(e); return cs.backgroundColor + " | " + (cs.backgroundImage||"").slice(0,40); }
    var td=document.querySelector("td");
    var tdcs=td?getComputedStyle(td):null;
    return { body: bg("body"), table: bg("table"), td: tdcs? tdcs.backgroundColor : "NONE",
      theme: document.documentElement.getAttribute("data-theme"),
      darkfix: typeof window.__v2DarkFixInited !== "undefined" };
  })()`);
  console.log(JSON.stringify(d, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
