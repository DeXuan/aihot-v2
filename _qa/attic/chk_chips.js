// chk_chips.js — 定位「分类浏览页顶部一行文字」的真实容器与点击行为
const cdp = (() => {
  const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const x of c) { try { return require(x); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9995, profile: '/tmp/_chk_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2500,
    });
    const page = t.page;
    await page.goto(ORIGIN + '/web/index.html', 3500);
    await new Promise(r => setTimeout(r, 2500));

    // 1. 找顶部横向排列的分类文字行（含 日报/周报/宏观研判 的容器）
    const info = await page.eval(`(function(){
      var out = { containers: [] };
      // 找出包含 宏观研判 且可见的元素及其祖先
      var all = document.querySelectorAll('a,button,span,li');
      for (var i = 0; i < all.length; i++) {
        var el = all[i];
        var txt = (el.textContent || '').trim();
        if (txt.indexOf('宏观研判') >= 0 && txt.length < 30) {
          var r = el.getBoundingClientRect();
          var cs = getComputedStyle(el);
          if (r.width < 2 || r.height < 2) continue;
          var anc = [];
          var e = el;
          for (var k = 0; e && k < 6; k++, e = e.parentElement) {
            var rc = e.getBoundingClientRect();
            var ecs = getComputedStyle(e);
            anc.push({ tag: e.tagName, cls: (e.className || '').toString().slice(0, 30), disp: ecs.display, vis: ecs.visibility, x: Math.round(rc.x), y: Math.round(rc.y), w: Math.round(rc.width), h: Math.round(rc.height), txt: (e.textContent||'').trim().slice(0, 40) });
          }
          out.containers.push({ tag: el.tagName, cls: el.className, href: el.getAttribute('href'), txt: txt.slice(0, 20), x: Math.round(r.x), y: Math.round(r.y), anc: anc.slice(0, 5) });
          if (out.containers.length >= 4) break;
        }
      }
      return out;
    })()`);
    console.log('可见的 宏观研判 元素:');
    console.log(JSON.stringify(info, null, 2));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();