// audit_mobile_theme.js — 移动端与主题样式全量审计（只读，不改任何文件）
//
// 覆盖：代表性页面 × 宽度(360/390/430) × 主题(dark/light)
// 检测：
//   A 横向溢出（文档级 + 逐元素）
//   B 过小文字（<12px 的可见文本）
//   C 过小点击区（<44×44 的可交互元素）
//   D 深色模式白底 / 浅色模式黑底（背景与主题不符）
//   E 文字与背景对比度（WCAG 相对亮度算法）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';

// 各类型代表页（覆盖：首页 / 公众号长文 / 周报 / 议题专题 / 主题归档 /
// 子目录报告 / 收藏页 / 404 / 游戏页(跳过注入) / 工具页）
const PAGES = [
  ['首页', '/web/index.html'],
  ['公众号长文', '/web/mp-20261018-driving-points-recover.html'],
  ['长文2', '/web/mp-20261018-tech-embodied-data.html'],
  ['周报', '/web/ai-news-weekly-20261018.html'],
  ['议题专题', '/web/topic-d11.html'],
  ['主题归档', '/web/section-ai-tools.html'],
  ['子目录报告', '/web/server-diy/phone-cluster-report.html'],
  ['收藏页', '/web/bookmarks.html'],
  ['404', '/web/404.html'],
  ['游戏页(跳过注入)', '/web/mole-game.html'],
  ['工具页', '/web/token-dashboard.html'],
];
const WIDTHS = [360, 390, 430];
const THEMES = ['dark', 'light'];

const rows = [];

function lum(r, g, b) {
  const f = (c) => {
    c /= 255;
    return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}
function parseRGB(s) {
  const m = /rgba?\(([^)]+)\)/.exec(s || '');
  if (!m) return null;
  const p = m[1].split(',').map((x) => parseFloat(x));
  return { r: p[0] || 0, g: p[1] || 0, b: p[2] || 0, a: p.length > 3 ? p[3] : 1 };
}

(async () => {
  let portSeed = 9915 + (process.pid % 20);
  for (const [label, path] of PAGES) {
    for (const w of WIDTHS) {
      for (const theme of THEMES) {
        let t = null;
        try {
          t = await cdp.open(ORIGIN + path, {
            port: portSeed++, profile: '/tmp/_amt_' + Date.now() + '_' + Math.floor(Math.random() * 1e6),
            viewport: { width: w, height: 900, deviceScaleFactor: 2 }, settleMs: 2600,
          });
          const d = await t.page.eval(`(async function(){
            var theme = ${JSON.stringify(theme)};
            try { localStorage.setItem('aihot_theme_v3', theme); } catch(e){}
            document.documentElement.setAttribute('data-theme', theme);
            await new Promise(function(r){setTimeout(r,500)});
            var de = document.documentElement;
            var vw = de.clientWidth;

            // A 溢出
            var docOverflow = de.scrollWidth - de.clientWidth;
            var over = [];
            var all = document.querySelectorAll('body *');
            for (var i=0;i<all.length;i++){
              var el = all[i];
              var cs = getComputedStyle(el);
              if (cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed') continue;
              var r = el.getBoundingClientRect();
              if (r.width<=0||r.height<=0) continue;
              if (r.right > vw + 2 || r.left < -2) {
                over.push({tag:el.tagName, cls:(el.className||'').toString().slice(0,26),
                  right:Math.round(r.right), w:Math.round(r.width)});
              }
            }
            over.sort(function(a,b){return b.right-a.right});
            over = over.slice(0,4);

            // B 小文字
            var small = [];
            for (var j=0;j<all.length;j++){
              var e2 = all[j];
              var c2 = getComputedStyle(e2);
              if (c2.display==='none'||c2.visibility==='hidden') continue;
              var txt = (e2.textContent||'').trim();
              if (!txt) continue;
              // 只看直接文本
              var direct = false;
              for (var k=0;k<e2.childNodes;k++){}
              var hasTextChild = false;
              for (var n=0;n<e2.childNodes.length;n++){
                if (e2.childNodes[n].nodeType===3 && e2.childNodes[n].textContent.trim()) hasTextChild = true;
              }
              if (!hasTextChild) continue;
              var fs2 = parseFloat(c2.fontSize);
              if (fs2 < 12) small.push({tag:e2.tagName, cls:(e2.className||'').toString().slice(0,24),
                size:fs2, txt:txt.slice(0,18)});
            }
            small = small.slice(0,4);

            // C 小点击区
            var tiny = [];
            var clickable = document.querySelectorAll('a[href],button,[role="button"],input,select');
            for (var m2=0;m2<clickable.length;m2++){
              var c3 = clickable[m2];
              var cs3 = getComputedStyle(c3);
              if (cs3.display==='none'||cs3.visibility==='hidden'||cs3.position==='fixed'||cs3.display==='inline') continue;
              // 2026-10-20：正文行内链接（铁律：行内文本链接不改）免特，与 audit_all_pages 判据对齐
              var _inBody = c3.closest && c3.closest('article, .article, .v2-art, .content, main, p, li, td');
              if (_inBody && cs3.display.indexOf('inline') >= 0) continue;
              var r3 = c3.getBoundingClientRect();
              if (r3.width<=0||r3.height<=0) continue;
              // 2026-10-20：密集横排 chips 容器内取 40px 折中（铁律：密集控件 40px 折中）
              var _dense = c3.closest && c3.closest('.nav, .v2-sects-row');
              var _minHot = _dense ? 40 : 44;
              if (r3.width < _minHot || r3.height < _minHot) {
                tiny.push({tag:c3.tagName, cls:(c3.className||'').toString().slice(0,24),
                  w:Math.round(r3.width), h:Math.round(r3.height)});
              }
            }
            tiny = tiny.slice(0,4);

            // D 背景与主题不符 + E 对比度
            function bgOf(el){
              var e = el;
              while (e && e !== document.documentElement){
                var c = getComputedStyle(e).backgroundColor;
                var m = /rgba?\\(([^)]+)\\)/.exec(c||'');
                if (m){
                  var p = m[1].split(',').map(Number);
                  var a = p.length>3?p[3]:1;
                  if (a > 0.5) return {r:p[0],g:p[1],b:p[2]};
                }
                e = e.parentElement;
              }
              return {r:255,g:255,b:255};
            }
            var whiteBgDark = 0, contrastBad = [];
            var texts = document.querySelectorAll('p,li,h1,h2,h3,h4,span,a,td,th,label,button');
            for (var q=0;q<texts.length;q++){
              var el = texts[q];
              var cs = getComputedStyle(el);
              if (cs.display==='none'||cs.visibility==='hidden') continue;
              var txt = (el.textContent||'').trim();
              if (!txt) continue;
              var hasT = false;
              for (var nn=0;nn<el.childNodes.length;nn++){
                if (el.childNodes[nn].nodeType===3 && el.childNodes[nn].textContent.trim()) hasT=true;
              }
              if (!hasT) continue;
              var rect = el.getBoundingClientRect();
              if (rect.width<=0||rect.height<=0) continue;
              var col = /rgba?\\(([^)]+)\\)/.exec(cs.color||'');
              if (!col) continue;
              var cp = col[1].split(',').map(Number);
              var bg = bgOf(el);
              // 渐变背景：backgroundColor 为 transparent，算出的对比度是假的。
              // 实测 .v2-seg-btn.is-on 报 1.06:1，实际蓝紫渐变(#2563eb)+白字约 5.2:1，合格。
              var _grad = false, _pe = el;
              while (_pe && _pe !== document.documentElement){
                var _pc = getComputedStyle(_pe);
                if (_pc.backgroundImage && _pc.backgroundImage.indexOf('gradient') >= 0){ _grad = true; break; }
                var _pm = /rgba?\(([^)]+)\)/.exec(_pc.backgroundColor||'');
                if (_pm){ var _pa = _pm[1].split(',').map(Number); if ((_pa.length>3?_pa[3]:1) > 0.5) break; }
                _pe = _pe.parentElement;
              }
              if (_grad) continue;
              var L1 = (function(r,g,b){
                function f(c){c/=255;return c<=0.03928?c/12.92:Math.pow((c+0.055)/1.055,2.4);}
                return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b);
              })(cp[0],cp[1],cp[2]);
              var L2 = (function(r,g,b){
                function f(c){c/=255;return c<=0.03928?c/12.92:Math.pow((c+0.055)/1.055,2.4);}
                return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b);
              })(bg.r,bg.g,bg.b);
              var ratio = (Math.max(L1,L2)+0.05)/(Math.min(L1,L2)+0.05);
              var bgLum = (bg.r*0.299+bg.g*0.587+bg.b*0.114);
              if (theme==='dark' && bgLum > 200) whiteBgDark++;
              if (theme==='light' && bgLum < 55) whiteBgDark++;
              // 2026-10-20：WCAG 1.4.3 大文本（≥24px 或 ≥18.66px 且 bold）阈值 3:1，其余 4.5:1
              // 实测 mp 页 H1 32px ratio 4.36 被统一 4.5 误报
              var _fz = parseFloat(cs.fontSize) || 0;
              var _fw = parseInt(cs.fontWeight) || 400;
              var _minRatio = (_fz >= 24 || (_fz >= 18.66 && _fw >= 700)) ? 3 : 4.5;
              if (ratio < _minRatio && contrastBad.length < 5){
                contrastBad.push({tag:el.tagName, cls:(el.className||'').toString().slice(0,22),
                  ratio:Math.round(ratio*100)/100, txt:txt.slice(0,20)});
              }
            }

            return {vw:vw, docOverflow:docOverflow, over:over, small:small, tiny:tiny,
              whiteBgDark:whiteBgDark, contrastBad:contrastBad,
              bgBody:getComputedStyle(document.body).backgroundColor,
              colBody:getComputedStyle(document.body).color};
          })()`);
          rows.push({ page: label, path: path, w: w, theme: theme,
            overflow: d.docOverflow, over: d.over, small: d.small, tiny: d.tiny,
            bgIssue: d.whiteBgDark, contrast: d.contrastBad,
            bgBody: d.bgBody, colBody: d.colBody });
        } catch (e) {
          rows.push({ page: label, path: path, w: w, theme: theme, error: String(e && e.message || e).slice(0, 80) });
        } finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
      }
    }
  }

  // 汇总
  console.log('\n===== 移动端与主题审计汇总 =====\n');
  console.log('| 页面 | 宽 | 主题 | 溢出px | 溢出元素 | 小文字 | 小点击区 | 背景异常 | 对比度<4.5 |');
  console.log('|---|---|---|---|---|---|---|---|---|');
  for (const r of rows) {
    if (r.error) { console.log(`| ${r.page} | ${r.w} | ${r.theme} | ERR | ${r.error} | | | | |`); continue; }
    console.log(`| ${r.page} | ${r.w} | ${r.theme} | ${r.overflow} | ${r.over.length} | ${r.small.length} | ${r.tiny.length} | ${r.bgIssue} | ${r.contrast.length} |`);
  }

  console.log('\n===== 明细：横向溢出元素 =====');
  for (const r of rows) {
    if (r.over && r.over.length) {
      console.log(`\n${r.page} @${r.w}px ${r.theme}:`);
      for (const o of r.over) console.log(`   <${o.tag} class="${o.cls}"> right=${o.right} (vw=${r.vw || o.right}) w=${o.w}`);
    }
  }
  console.log('\n===== 明细：过小文字 =====');
  for (const r of rows) {
    if (r.small && r.small.length) {
      console.log(`\n${r.page} @${r.w}px ${r.theme}:`);
      for (const s of r.small) console.log(`   <${s.tag} class="${s.cls}"> ${s.size}px "${s.txt}"`);
    }
  }
  console.log('\n===== 明细：过小点击区 =====');
  for (const r of rows) {
    if (r.tiny && r.tiny.length) {
      console.log(`\n${r.page} @${r.w}px ${r.theme}:`);
      for (const s of r.tiny) console.log(`   <${s.tag} class="${s.cls}"> ${s.w}×${s.h}`);
    }
  }
  console.log('\n===== 明细：对比度不足 =====');
  for (const r of rows) {
    if (r.contrast && r.contrast.length) {
      console.log(`\n${r.page} @${r.w}px ${r.theme}:`);
      for (const c of r.contrast) console.log(`   <${c.tag} class="${c.cls}"> ${c.ratio}:1 "${c.txt}"`);
    }
  }

  fs.writeFileSync(__dirname + '/audit_mobile_theme_report.json',
    JSON.stringify({ ts: new Date().toISOString(), rows }, null, 2));
  console.log('\n明细已写 _qa/audit_mobile_theme_report.json');
})();
