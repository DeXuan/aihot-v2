// audit_all_pages.js — 全站逐页移动端审计（360px + 深色模式）
//
// 与 audit_mobile_theme.js 的区别：
//   · 那个是「代表页 × 3 宽 × 2 主题」的深度矩阵（66 组合），用于定位问题类型
//   · 这个是「全站 1228 页 × 1 宽 × 1 主题」的广度扫描，用于确认没有漏网之鱼
//
// 性能关键：**复用同一个浏览器实例**，逐页 page.goto，而不是每页 cdp.open
// （每页启动一次 Chrome 会让 1228 页跑几小时）。
// 深色模式比浅色更容易暴露「硬编码白底」，所以广度扫描先跑深色。
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const LIST = process.env.PAGE_LIST || '/tmp/all_pages.txt';
const LIMIT = parseInt(process.env.LIMIT || '0', 10);
const OFFSET = parseInt(process.env.OFFSET || '0', 10);
const THEME = process.env.THEME || 'dark';
const W = parseInt(process.env.WIDTH || '360', 10);

let paths = fs.readFileSync(LIST, 'utf8').split('\n').map((x) => x.trim()).filter(Boolean);
if (OFFSET) paths = paths.slice(OFFSET);
if (LIMIT) paths = paths.slice(0, LIMIT);

const issues = [];   // 只记录有问题的页
let ok = 0, fail = 0;

(async () => {
  const t0 = Date.now();
  let t = null;
  try {
    t = await cdp.open(ORIGIN + paths[0], {
      port: 9885, profile: '/tmp/_aap_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1500,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });

    // ⚠️ 主题必须在页面加载前用 localStorage 预设，而不是加载后再改 data-theme。
    // 注入层的深色兜底 JS 在 DOMContentLoaded 时跑一次，若在加载后才设主题，
    // 它已经执行完并跳过了 —— 测出来的「未修复」是测量方式导致的假象。
    await page.goto(ORIGIN + '/web/index.html', 1500);
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3', ${JSON.stringify(THEME)}); }catch(e){} })()`);

    for (let i = 0; i < paths.length; i++) {
      const p = paths[i];
      try {
        await page.goto(ORIGIN + p, 1200);
        // 2026-10-19: theme set and measurement must be separated. .card has
        // transition:.18s; reading getComputedStyle in the same eval right after
        // setAttribute catches the mid-transition color (white->dark) which
        // falsely flagged 1153 pages as "dark mode white background".
        // DARKFIX MutationObserver also runs as a microtask and needs a moment.
        await page.eval(`(function(){
          try { localStorage.setItem('aihot_theme_v3', ${JSON.stringify(THEME)}); } catch(e){}
          document.documentElement.setAttribute('data-theme', ${JSON.stringify(THEME)});
        })()`);
        await new Promise(function(r){ setTimeout(r, 350); });
        const d = await page.eval(`(function(){
          var de = document.documentElement;
          var vw = de.clientWidth;
          var out = {ovf: de.scrollWidth - de.clientWidth, small:0, tiny:0, bg:0, overs:[]};

          function clipped(el){
            var e = el.parentElement;
            while (e && e !== document.body){
              var o = getComputedStyle(e).overflowX;
              if (o==='hidden'||o==='auto'||o==='scroll') return true;
              e = e.parentElement;
            }
            return false;
          }
          // ⚠️ 回退必须是 body 的实际背景，不能写死白色：元素及其祖先都透明时，
          // 实际渲染的是 body 背景（深色模式下是深色），回退成白色会把大量
          // 正常页面误判为「深色模式白底」——实测这一种误报就占了绝大多数。
          var _bodyBg = (function(){
            var c = getComputedStyle(document.body).backgroundColor;
            var m = /rgba?\\(([^)]+)\\)/.exec(c||'');
            if (m){ var q=m[1].split(',').map(Number); return {r:q[0],g:q[1],b:q[2]}; }
            return {r:255,g:255,b:255};
          })();
          function bgOf(el){
            var e = el;
            while (e && e !== document.body){
              var c = getComputedStyle(e).backgroundColor;
              var m = /rgba?\\(([^)]+)\\)/.exec(c||'');
              if (m){ var q=m[1].split(',').map(Number); if ((q.length>3?q[3]:1)>0.5) return {r:q[0],g:q[1],b:q[2]}; }
              e = e.parentElement;
            }
            return _bodyBg;
          }
          var all = document.querySelectorAll('body *');
          for (var i=0;i<all.length;i++){
            var el = all[i], cs = getComputedStyle(el);
            if (cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed') continue;
            var r = el.getBoundingClientRect();
            if (r.width<=0||r.height<=0) continue;
            // 真溢出（排除被 overflow 容器裁剪的）
            if ((r.right > vw+2 || r.left < -2) && !clipped(el) && out.overs.length<3){
              out.overs.push({t:el.tagName, c:(el.className||'').toString().slice(0,18), rt:Math.round(r.right)});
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
            // 2026-10-20：sr-only 跳转链（屏幕阅读器专用，视觉 1x1 隐藏）为 WCAG 标准模式，免特
            if (c3.classList && c3.classList.contains('sr-only')) continue;
            // 2026-10-20 对齐既定豁免（与 audit_mobile_theme.js 一致）：正文流内的行内/行内块链接属文本流一部分，撑 44px 会破坏排版（铁律豁免）；inline-flex 等真实按钮不豁免。
            var _inBody = c3.closest && c3.closest('p, article, .article, .v2-art, .content, blockquote');
            // 侧栏/目录/列表导航里的 A 是真实控件，不豁免（与 diag_small 同口径）
            var _inNav = c3.closest && c3.closest('nav, aside, .sidebar, .toc, .mnav, ul, ol');
            if (_inBody && !_inNav && c3.tagName === 'A' && (s3.display === 'inline' || s3.display === 'inline-block')) continue;
            var r3=c3.getBoundingClientRect();
            if (r3.width<=0||r3.height<=0) continue;
            // 2026-10-20：密集横排 chips 容器内取 40px 折中（铁律：热区 ≥44×44，密集控件 40px 折中）
            // .nav = section 页主题存档 chips（12 个横排）；.v2-sects-row = index 分区 chips 横排
            var dense = c3.closest('.nav, .v2-sects-row');
            var minHot = dense ? 40 : 44;
            if (r3.width<minHot||r3.height<minHot) out.tiny++;
          }
          var tx = document.querySelectorAll('p,li,h1,h2,h3,h4,span,a,td,th,label,button');
          for (var k=0;k<tx.length;k++){
            var te=tx[k], tc=getComputedStyle(te);
            if (tc.display==='none'||tc.visibility==='hidden') continue;
            if (!(te.textContent||'').trim()) continue;
            var rect=te.getBoundingClientRect();
            if (rect.width<=0||rect.height<=0) continue;
            var bg=bgOf(te);
            var lum=bg.r*0.299+bg.g*0.587+bg.b*0.114;
            if (${JSON.stringify(THEME)}==='dark' && lum>200) out.bg++;
            if (${JSON.stringify(THEME)}==='light' && lum<55) out.bg++;
          }
          return out;
        })()`);
        const bad = d.ovf > 0 || d.small > 0 || d.tiny > 0 || d.bg > 0 || d.overs.length > 0;
        if (bad) issues.push({ p: p, ovf: d.ovf, small: d.small, tiny: d.tiny, bg: d.bg, overs: d.overs });
        else ok++;
      } catch (e) {
        fail++;
        if (fail <= 5) console.log('  ERR ' + p + ' : ' + String(e && e.message || e).slice(0, 70));
      }
      if ((i + 1) % 100 === 0) {
        const el = ((Date.now() - t0) / 1000).toFixed(0);
        console.log('  ...' + (i + 1) + '/' + paths.length + ' 已用' + el + 's 问题页=' + issues.length + ' 正常=' + ok + ' 失败=' + fail);
      }
    }
  } catch (e) {
    console.log('FATAL ' + (e && e.stack || e));
  } finally {
    if (t) { try { await t.chrome.close(); } catch (e2) {} }
  }

  const secs = ((Date.now() - t0) / 1000).toFixed(0);
  console.log('\n===== 全站逐页审计（' + W + 'px / ' + THEME + '）=====');
  console.log('扫描 ' + paths.length + ' 页，耗时 ' + secs + 's');
  console.log('正常 ' + ok + ' | 有问题 ' + issues.length + ' | 失败 ' + fail);

  // 按问题类型汇总
  const byType = { ovf: 0, small: 0, tiny: 0, bg: 0, overs: 0 };
  for (const x of issues) {
    if (x.ovf > 0) byType.ovf++;
    if (x.small > 0) byType.small++;
    if (x.tiny > 0) byType.tiny++;
    if (x.bg > 0) byType.bg++;
    if (x.overs.length) byType.overs++;
  }
  console.log('\n问题页分布：横向溢出=' + byType.ovf + ' 溢出元素=' + byType.overs +
    ' 小文字=' + byType.small + ' 小点击区=' + byType.tiny + ' 背景异常=' + byType.bg);

  console.log('\n===== 前 25 个问题页明细 =====');
  for (const x of issues.slice(0, 25)) {
    console.log('  ' + x.p.replace('/web/', '') +
      ' | 溢出' + x.ovf + 'px 元素' + x.overs.length +
      ' 小字' + x.small + ' 小点' + x.tiny + ' 背景' + x.bg);
  }

  fs.writeFileSync(__dirname + '/audit_all_pages_report.json',
    JSON.stringify({ ts: new Date().toISOString(), width: W, theme: THEME,
      scanned: paths.length, ok: ok, bad: issues.length, fail: fail,
      byType: byType, issues: issues }, null, 2));
  console.log('\n完整明细已写 _qa/audit_all_pages_report.json');
})();
