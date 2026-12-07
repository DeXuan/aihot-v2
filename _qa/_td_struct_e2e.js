const { open } = require("/opt/aihot-v2/_qa/cdp_util.js");
const URL = "https://127.0.0.1:9006/web/token-dashboard.html";

(async () => {
  const { page } = await open(URL, {
    port: 9435,
    viewport: { width: 1440, height: 1000 },
    settleMs: 3500,
  });
  await page.eval("new Promise(r=>setTimeout(r,1200))");

  // 逐区块结构体检
  const rep = await page.eval(`(function(){
    var out = {};
    // 1) 空白检测：所有 .card / section 的可见高度
    var cards = [].slice.call(document.querySelectorAll('.card, section, .kpi, .panel'));
    var zeroH = 0, list = [];
    cards.forEach(function(c){
      var b = c.getBoundingClientRect();
      if (b.height < 2){ zeroH++; if(list.length<8) list.push((c.className||c.tagName)+' h='+b.height.toFixed(1)); }
    });
    out.cards = cards.length; out.zeroHeight = zeroH; out.zeroList = list;

    // 2) SVG 内部形状统计（按 svg 分类）
    var svgs = [].slice.call(document.querySelectorAll('svg'));
    out.svgDetail = svgs.map(function(s){
      var id = s.id || s.parentElement && (s.parentElement.id || s.parentElement.className) || '?';
      return { id: String(id).slice(0,32),
               w: +s.getAttribute('width') || Math.round(s.getBoundingClientRect().width),
               h: +s.getAttribute('height') || Math.round(s.getBoundingClientRect().height),
               n: s.querySelectorAll('path,circle,rect,polyline,line,text').length };
    });

    // 3) 是否有 NaN / undefined / [object 出现在可见文本
    var t = document.body.innerText || '';
    out.badText = [];
    ['NaN','undefined','[object','Infinity','null'].forEach(function(k){
      var i = t.indexOf(k);
      if (i >= 0) out.badText.push(k + ' @' + i + ':' + t.slice(Math.max(0,i-40), i+40).replace(/\\n/g,' '));
    });

    // 4) 横向溢出
    out.scrollW = document.documentElement.scrollWidth;
    out.clientW = document.documentElement.clientWidth;
    out.overflowX = out.scrollW - out.clientW;

    // 5) 表格行数
    out.tableRows = document.querySelectorAll('table.rt tbody tr').length;

    // 6) 内存中的 D 结构
    var D = window.D || {};
    out.Dkeys = Object.keys(D);
    out.hasPayload = !!D.p;
    return out;
  })()`);

  console.log("=== 结构体检 ===");
  console.log(JSON.stringify(rep, null, 1).slice(0, 2500));

  await page.setViewport(430, 932, 2, true);
  await page.eval("new Promise(r=>setTimeout(r,900))");
  const m = await page.eval(`(function(){
    return { scrollW: document.documentElement.scrollWidth,
             clientW: document.documentElement.clientWidth,
             overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
             bodyLen: (document.body.innerText||'').length };
  })()`);
  console.log("\n=== 移动端 430px ===");
  console.log(JSON.stringify(m));

  try { await page.close(); } catch (e) {}
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(2); });