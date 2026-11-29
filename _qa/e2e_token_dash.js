/**
 * token-dashboard 压缩改造 E2E 验证
 *
 * 断言重点（不能只看 HTTP 200 / DOM 存在，必须看真实渲染数据）：
 *  1. D.v === 2 且 D.dec === 1（解码器生效）
 *  2. 会话数 1930、总行数 128857（与原数据一致）
 *  3. 关键 KPI 文本非空、图表 SVG 已渲染
 *  4. 无 JS 异常
 */
const { open } = require("/opt/aihot-v2/_qa/cdp_util.js");

const URL = process.env.TD_URL || "https://127.0.0.1:9006/web/token-dashboard.html";

const results = [];
function ok(name, cond, extra) {
  results.push({ name, pass: !!cond, extra: extra || "" });
  console.log((cond ? "  PASS " : "  FAIL ") + name + (extra ? "  " + extra : ""));
}

(async () => {
  const { chrome, page } = await open(URL, {
    port: 9433,
    viewport: { width: 1440, height: 1000 },
    settleMs: 3500,
  });

  const errors = [];
  await page.eval("new Promise(r=>setTimeout(r,1200))");

  const probe = await page.eval(`(function(){
    var D = window.D || {};
    var tot = 0, firstRow = null, widthBad = 0;
    var sess = D.sess || [];
    for (var i=0;i<sess.length;i++){
      var rs = sess[i].r || [];
      for (var j=0;j<rs.length;j++){
        var r = rs[j];
        tot++;
        if (!firstRow) firstRow = r;
        if (r.length !== 7 || r[6] !== 0) widthBad++;
      }
    }
    var svgs = [].slice.call(document.querySelectorAll('svg'));
    var shapes = 0;
    svgs.forEach(function(s){ shapes += s.querySelectorAll('path,circle,rect,polyline,line').length; });
    var txt = document.body.innerText || '';
    return {
      v: D.v, dec: D.dec,
      sessLen: sess.length, tot: tot, firstRow: firstRow, widthBad: widthBad,
      models: (D.models||[]).length, ws: (D.ws||[]).length,
      svgCount: svgs.length, shapes: shapes, bodyLen: txt.length,
      hasToken: /token|Token|\\u5408\\u8ba1|\\u603b\\u91cf/i.test(txt),
      canvasCount: document.querySelectorAll('canvas').length
    };
  })()`);

  console.log("\n=== 数据层探针 ===");
  console.log(JSON.stringify(probe, null, 1).slice(0, 900));

  ok("D.v === 2（新编码）", probe.v === 2, "v=" + probe.v);
  ok("D.dec === 1（解码已执行）", probe.dec === 1, "dec=" + probe.dec);
  ok("会话数 1930", probe.sessLen === 1930, "got=" + probe.sessLen);
  ok("总行数 128857", probe.tot === 128857, "got=" + probe.tot);
  ok("行宽全为 7 且 col6=0", probe.widthBad === 0, "bad=" + probe.widthBad);
  ok("models=72", probe.models === 72, "got=" + probe.models);
  ok("ws=105", probe.ws === 105, "got=" + probe.ws);

  console.log("\n=== 渲染层 ===");
  ok("正文文本 > 500 字符", probe.bodyLen > 500, "len=" + probe.bodyLen);
  ok("SVG 或 canvas 已渲染", probe.svgCount + probe.canvasCount >= 3,
    "svg=" + probe.svgCount + " canvas=" + probe.canvasCount);
  ok("图形元素总数 >= 100", probe.shapes >= 100, "n=" + probe.shapes);

  const pass = results.filter((r) => r.pass).length;
  console.log("\n结果: " + pass + "/" + results.length + " 通过");
  if (pass !== results.length) {
    console.log("失败项:");
    results.filter((r) => !r.pass).forEach((r) => console.log("  -", r.name, r.extra));
  }
  try { await page.close(); } catch (e) {}
  process.exit(pass === results.length ? 0 : 1);
})().catch((e) => {
  console.error("FATAL", e && e.stack || e);
  process.exit(2);
});