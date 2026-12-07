// sandbox_rules.js — 候选注入规则沙箱验证
// 在浏览器里动态插入 <style> 候选规则，对比插入前后 overs/tiny/small 数，
// 一轮确认规则是否有效，再决定是否落盘到 patch_subpages_theme.py。
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const THEME = 'dark';
const W = 360;

const CANDIDATE = `
/* === CAND-A: grid 轨道 min-width 归零（修 1fr 被内容撑开） === */
@media (max-width:719px){
  .wrap,.layout,.container,.dev-grid,
  [style*="display:grid"],[style*="display: grid"],
  [class*="grid"]{
    grid-template-columns:minmax(0,1fr)!important;
  }
  .wrap>*,.layout>*,.container>*,.dev-grid>*{min-width:0!important}
}
/* === CAND-B: 表格 min-width 归零 + 容器内横滚 === */
@media (max-width:719px){
  table{min-width:0!important;table-layout:fixed!important;
    width:100%!important;max-width:100%!important}
  table th,table td{white-space:normal!important;
    word-break:break-word!important;overflow-wrap:anywhere!important}
}
/* === CAND-C: 行内 code 断行兜底（排除 pre 内）=== */
@media (max-width:719px){
  code:not(pre code){white-space:normal!important;
    overflow-wrap:anywhere!important;word-break:break-all!important}
  label.txt,label.txt code,li>strong,span.tagx,span.topo-bus-txt{
    white-space:normal!important;overflow-wrap:anywhere!important;
    word-break:break-word!important;max-width:100%!important}
}
/* === CAND-D: 触控热区 44px === */
@media (max-width:719px){
  .toc-inner a,nav.toc-inner a,.toc-item,.case-card a.case-link,
  .topbar-links a,.back-bar a,a.to,nav>a{
    min-height:44px!important;display:flex!important;
    align-items:center!important;box-sizing:border-box!important}
  select,input#searchInput,button#sortReset,#lb-view-btn{
    min-height:44px!important;box-sizing:border-box!important}
}
/* === CAND-E: 字号下限 12px === */
@media (max-width:719px){
  td.dname small,code sub,small{font-size:12px!important}
}
`;

const PAGES = (process.env.PAGES || '').split(',').map(s => s.trim()).filter(Boolean);
// 允许用 CAND_FILE 覆盖候选规则（否则用上面的 CANDIDATE 默认值）
const RULES = process.env.CAND_FILE
  ? fs.readFileSync(process.env.CAND_FILE, 'utf8')
  : CANDIDATE;

async function measure(page) {
  return await page.eval(`(function(){
    var de = document.documentElement, vw = de.clientWidth;
    var out = {ovf: de.scrollWidth - de.clientWidth, small:0, tiny:0, overs:[]};
    function clipped(el){
      var e = el.parentElement;
      while (e && e !== document.body){
        var o = getComputedStyle(e).overflowX;
        if (o==='hidden'||o==='auto'||o==='scroll') return true;
        e = e.parentElement;
      }
      return false;
    }
    var all = document.querySelectorAll('body *');
    for (var i=0;i<all.length;i++){
      var el = all[i], cs = getComputedStyle(el);
      if (cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed') continue;
      var r = el.getBoundingClientRect();
      if (r.width<=0||r.height<=0) continue;
      if ((r.right > vw+2 || r.left < -2) && !clipped(el) && out.overs.length<6){
        out.overs.push({s: el.tagName.toLowerCase() + (el.id?'#'+el.id:'') +
          ((el.className||'').toString().trim().split(/\\s+/)[0]?'.'+(el.className||'').toString().trim().split(/\\s+/)[0]:''),
          w: Math.round(r.width), rt: Math.round(r.right)});
      }
      var fs2 = parseFloat(cs.fontSize);
      if (fs2 < 12){
        var hasT=false;
        for (var n=0;n<el.childNodes.length;n++){
          if (el.childNodes[n].nodeType===3 && el.childNodes[n].textContent.trim()) hasT=true;
        }
        if (hasT && (el.textContent||'').trim()) out.small++;
      }
    }
    var cl = document.querySelectorAll('a[href],button,[role="button"],input,select');
    for (var j=0;j<cl.length;j++){
      var c3=cl[j], s3=getComputedStyle(c3);
      if (s3.display==='none'||s3.visibility==='hidden'||s3.position==='fixed'||s3.display==='inline') continue;
      if (c3.classList && c3.classList.contains('sr-only')) continue;
      var _inBody = c3.closest && c3.closest('p, article, .article, .v2-art, .content, blockquote');
      var _inNav = c3.closest && c3.closest('nav, aside, .sidebar, .toc, .mnav, ul, ol');
      if (_inBody && !_inNav && c3.tagName === 'A' && (s3.display === 'inline' || s3.display === 'inline-block')) continue;
      var r3=c3.getBoundingClientRect();
      if (r3.width<=0||r3.height<=0) continue;
      var dense = c3.closest('.nav, .v2-sects-row');
      var minHot = dense ? 40 : 44;
      if (r3.width<minHot||r3.height<minHot) out.tiny++;
    }
    return out;
  })()`);
}

(async () => {
  const rows = [];
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9889, profile: '/tmp/_sbr_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1200,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3', ${JSON.stringify(THEME)}); }catch(e){} })()`);

    for (const p of PAGES) {
      try {
        await page.goto(ORIGIN + p, 1300);
        await page.eval(`(function(){
          document.documentElement.setAttribute('data-theme', ${JSON.stringify(THEME)});
        })()`);
        await new Promise(r => setTimeout(r, 350));
        const before = await measure(page);
        // 注入候选规则
        await page.eval(`(function(){
          var s = document.createElement('style');
          s.id = '__cand__';
          s.textContent = ${JSON.stringify(RULES)};
          document.head.appendChild(s);
        })()`);
        await new Promise(r => setTimeout(r, 500));
        const after = await measure(page);
        rows.push({ p, before, after });
      } catch (e) {
        rows.push({ p, err: String(e && e.message || e).slice(0, 120) });
      }
    }
  } catch (e) {
    rows.push({ fatal: String(e && e.stack || e) });
  } finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/sandbox_rules.json', JSON.stringify(rows, null, 1));
    console.log('wrote /tmp/sandbox_rules.json pages=' + rows.length);
    process.exit(0);
  }
})();
