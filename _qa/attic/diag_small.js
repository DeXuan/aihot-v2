// diag_small.js — 任务B：小文字(390页)与小点击区(249页)元素构成分析
// 判据与 audit_all_pages.js 对齐：fontSize<12 且含直接文本节点 = 小文字；
//   可点击元素 rect 非全 >=44 = 小点击区（已排除 inline/fixed，含 40px 密集折中判定）
// 输出每个命中元素的 tag/cls/fontSize/rect/text/href/是否真实控件，用于区分：
//   ① 真实控件（按钮/导航/FAB/输入）→ 必须修
//   ② 正文行内链接（正文中的外链/引用）→ 判定是否豁免
//   ③ 装饰小字（页脚版权/时间戳/标签）→ 可接受或统一抬升
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const LIST = process.env.PAGE_LIST || '/tmp/small_sample.txt';
const W = parseInt(process.env.WIDTH || '360', 10);

let paths = fs.readFileSync(LIST, 'utf8').split('\n').map(x => x.trim()).filter(Boolean);

(async () => {
  const t0 = Date.now();
  let t = null;
  const report = [];
  try {
    t = await cdp.open(ORIGIN + paths[0], {
      port: 9888, profile: '/tmp/_diagsm_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1500,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(ORIGIN + '/web/index.html', 1500);
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){} })()`);

    for (let i = 0; i < paths.length; i++) {
      const p = paths[i];
      try {
        await page.goto(ORIGIN + p, 1200);
        await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){}
          document.documentElement.setAttribute('data-theme','dark'); })()`);
        await new Promise(function(r){ setTimeout(r, 300); });
        const d = await page.eval(`(function(){
          function hasDirectText(el){
            for (var n=0;n<el.childNodes.length;n++){
              if (el.childNodes[n].nodeType===3 && (el.childNodes[n].textContent||'').trim()) return true;
            }
            return false;
          }
          function isVisible(el, cs){
            if (cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)===0) return false;
            var r = el.getBoundingClientRect();
            return r.width>0 && r.height>0;
          }
          function isFixed(el){
            var e = el;
            while (e && e !== document.body){
              var cs = getComputedStyle(e);
              if (cs.position==='fixed' || cs.position==='sticky') return true;
              e = e.parentElement;
            }
            return false;
          }
          function near(el, sel){
            return !!(el.closest && el.closest(sel));
          }
          var small = [], tiny = [];
          var all = document.querySelectorAll('*');
          for (var k=0;k<all.length;k++){
            var el = all[k], cs = getComputedStyle(el);
            if (!isVisible(el, cs)) continue;
            var rect = el.getBoundingClientRect();
            var txt = (el.textContent||'').trim();
            var fs2 = parseFloat(cs.fontSize)||0;
            // ---- 小文字：含直接文本节点且字号 <12px ----
            if (hasDirectText(el) && fs2>0 && fs2<12){
              small.push({
                tag: el.tagName,
                cls: (el.className||'').toString().slice(0,50),
                fontSize: fs2,
                rect: [Math.round(rect.width), Math.round(rect.height)],
                text: txt.slice(0,40),
                inArticle: !!el.closest('article, .article, .v2-art, .content, main'),
                inFooter: !!el.closest('footer, .footer, .v2-foot'),
                isInline: cs.display.indexOf('inline')>=0,
                pos: cs.position
              });
            }
            // ---- 小点击区：可点击且尺寸不足（排除 inline/fixed） ----
            var clickable = (el.tagName==='A' && el.hasAttribute('href'))
              || el.tagName==='BUTTON'
              || (el.hasAttribute && (el.hasAttribute('onclick') || el.getAttribute('role')==='button' || el.getAttribute('tabindex')==='0'));
            if (clickable && cs.display.indexOf('inline')<0 && !isFixed(el) && !(el.classList && el.classList.contains('sr-only'))){
              // 2026-10-20：sr-only 跳转链免特
              var rw = rect.width, rh = rect.height;
              // 2026-10-20：密集横排 chips 容器内取 40px 折中
              var dense = near(el, '.nav, .v2-sects-row');
              var minHot = dense ? 40 : 44;
              if (rw>0 && rh>0 && (rw<minHot || rh<minHot)){
                // 判定「真实控件」vs「正文行内链接」
                var inBody = near(el, 'article, .article, .v2-art, .content, main, p, td, li');
                var isNavLike = near(el, 'nav, .nav, header, .header, .v2-top, .v2-drawer, .v2-subnav, .v2-fab, .v2-read, .v2-toc');
                var kind = isNavLike ? 'control' : (inBody ? 'inline-link' : 'other');
                tiny.push({
                  tag: el.tagName,
                  cls: (el.className||'').toString().slice(0,50),
                  w: Math.round(rw), h: Math.round(rh),
                  href: (el.getAttribute && el.getAttribute('href')||'').slice(0,60),
                  text: txt.slice(0,40),
                  kind: kind,
                  inFooter: !!el.closest('footer, .footer, .v2-foot'),
                  isImgOnly: el.children.length===1 && el.children[0].tagName==='IMG' || !!el.querySelector('img,svg')
                });
              }
            }
          }
          return { small: small, tiny: tiny };
        })()`);
        report.push({ p: p, small: d.small, tiny: d.tiny });
      } catch (e) {
        report.push({ p: p, err: String(e && e.message || e).slice(0, 100) });
      }
      if ((i + 1) % 10 === 0) console.log('  ...' + (i + 1) + '/' + paths.length + ' ' + ((Date.now() - t0) / 1000).toFixed(0) + 's');
    }
  } catch (e) {
    console.log('FATAL ' + (e && e.stack || e));
  } finally {
    if (t) { try { await t.chrome.close(); } catch (e2) {} }
  }

  fs.writeFileSync(__dirname + '/diag_small.json', JSON.stringify(report, null, 2));

  // ---- 汇总 ----
  const smallCls = {}, tinyCls = {}, tinyKind = { control:0, 'inline-link':0, other:0 };
  const smallFs = {};
  let nSmall=0, nTiny=0, pSmall=0, pTiny=0;
  for (const r of report) {
    if (r.small && r.small.length) { pSmall++; for (const e of r.small){ nSmall++; smallCls[e.cls||'(no class)']=(smallCls[e.cls||'(no class)']||0)+1; smallFs[e.fontSize]=(smallFs[e.fontSize]||0)+1; } }
    if (r.tiny && r.tiny.length) { pTiny++; for (const e of r.tiny){ nTiny++; tinyCls[e.cls||'(no class)']=(tinyCls[e.cls||'(no class)']||0)+1; tinyKind[e.kind]++; } }
  }
  console.log('\n===== 任务B：小文字/小点击区构成（' + paths.length + ' 页样本）=====');
  console.log('小文字：' + pSmall + ' 页命中，元素 ' + nSmall + ' 个');
  console.log('  字号分布 TOP10：');
  Object.entries(smallFs).sort((a,b)=>b[1]-a[1]).slice(0,10).forEach(([k,v])=>console.log('    ' + k + 'px × ' + v));
  console.log('  元素 class TOP15：');
  Object.entries(smallCls).sort((a,b)=>b[1]-a[1]).slice(0,15).forEach(([k,v])=>console.log('    ' + v + ' × ' + k));
  console.log('\n小点击区：' + pTiny + ' 页命中，元素 ' + nTiny + ' 个');
  console.log('  类型分布：真实控件=' + tinyKind.control + ' 正文行内链接=' + tinyKind['inline-link'] + ' 其他=' + tinyKind.other);
  console.log('  元素 class TOP15：');
  Object.entries(tinyCls).sort((a,b)=>b[1]-a[1]).slice(0,15).forEach(([k,v])=>console.log('    ' + v + ' × ' + k));

  // 正文行内链接明细（判定豁免 vs 修复的关键样本）
  console.log('\n正文行内链接样本（前 25 个）：');
  let shown = 0;
  for (const r of report) {
    if (!r.tiny) continue;
    for (const e of r.tiny) {
      if (e.kind !== 'inline-link' || shown >= 25) continue;
      console.log('  [' + r.p + '] <' + e.tag + ' class="' + e.cls + '"> ' + e.w + 'x' + e.h + ' "' + e.text + '" href=' + e.href);
      shown++;
    }
  }
})();
