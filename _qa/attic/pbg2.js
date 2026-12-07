const cdp = require("./cdp_util");
const ORIGIN = "https://xn--888-vw3e05fxyzc07e.cn:9006";
(async () => {
  const t = await cdp.open(ORIGIN + "/web/05-上海周末行动清单.html", {
    port: 9906, profile: "/tmp/_pbg2_" + Date.now(),
    viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 2500 });
  const page = t.page;
  await page.cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await page.eval(`(function(){ try{ localStorage.setItem("aihot_theme_v3","dark"); }catch(e){}
    document.documentElement.setAttribute("data-theme","dark"); })()`);
  await new Promise(r => setTimeout(r, 1200));
  const d = await page.eval(`(function(){
    var _bodyBg=(function(){var c=getComputedStyle(document.body).backgroundColor;var m=/rgba?\\(([^)]+)\\)/.exec(c||"");if(m){var q=m[1].split(",").map(Number);return {r:q[0],g:q[1],b:q[2]};}return {r:255,g:255,b:255};})();
    function bgOf(el){var e=el;while(e&&e!==document.body){var c=getComputedStyle(e).backgroundColor;var m=/rgba?\\(([^)]+)\\)/.exec(c||"");if(m){var q=m[1].split(",").map(Number);if((q.length>3?q[3]:1)>0.5)return {r:q[0],g:q[1],b:q[2],src:e.tagName+"."+((e.className||"").toString().slice(0,14))};}e=e.parentElement;}return {r:_bodyBg.r,g:_bodyBg.g,b:_bodyBg.b,src:"BODY"};}
    var out=[], n=0;
    var tx=document.querySelectorAll("p,li,h1,h2,h3,h4,span,a,td,th,label,button");
    for(var k=0;k<tx.length;k++){
      var te=tx[k],tc=getComputedStyle(te);
      if(tc.display==="none"||tc.visibility==="hidden")continue;
      if(!(te.textContent||"").trim())continue;
      var rect=te.getBoundingClientRect();
      if(rect.width<=0||rect.height<=0)continue;
      var bg=bgOf(te); var lum=bg.r*0.299+bg.g*0.587+bg.b*0.114;
      if(lum>200){ n++; if(out.length<6) out.push({tag:te.tagName, src:bg.src, rgb:[bg.r,bg.g,bg.b], lum:Math.round(lum), txt:(te.textContent||"").trim().slice(0,12)}); }
    }
    return {n:n, sample:out, bodyBg:_bodyBg};
  })()`);
  console.log(JSON.stringify(d, null, 1));
  await t.chrome.close();
})().catch(e => { console.log("FATAL", e.message); process.exit(1); });
