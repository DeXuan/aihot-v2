// chk_newtab_vis2.js — 深挖 stage 结构，看卡片渲染状态
const cdp = (() => {
  const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const x of c) { try { return require(x); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const HOME = ORIGIN + '/web/index.html';

(async () => {
  let t = null;
  try {
    t = await cdp.open(HOME, {
      port: 9972, profile: '/tmp/_ntv2_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(HOME, 3500);
    await new Promise(r => setTimeout(r, 2500));

    const diag = await page.eval(`(function(){
      var out = {};
      var stages = document.querySelectorAll('.v2-grid-stage');
      out.stageCount = stages.length;
      for (var i = 0; i < stages.length && i < 3; i++) {
        var s = stages[i];
        var kids = [];
        for (var j = 0; j < s.children.length && j < 5; j++) {
          var c = s.children[j];
          var r = c.getBoundingClientRect();
          var links = c.querySelectorAll ? c.querySelectorAll('a[href^="/web/mp-"]').length : 0;
          var cc = c.className || '';
          kids.push({ tag: c.tagName, cls: (cc.toString().slice(0, 50)), w: Math.round(r.width), h: Math.round(r.height), links: links, vis: r.width > 4 && r.height > 4 });
        }
        out['stage' + i] = { id: s.id || '', display: getComputedStyle(s).display, kids: kids };
      }
      // template 里有多少链接
      out.tplLinks = document.querySelectorAll('template a[href^="/web/mp-"]').length;
      // 非 template 的链接
      var all = document.querySelectorAll('a[href^="/web/mp-"]');
      var nonTpl = 0, nonTplVis = 0;
      for (var i = 0; i < all.length; i++) {
        var inTpl = !!all[i].closest('template');
        if (!inTpl) {
          nonTpl++;
          var r = all[i].getBoundingClientRect();
          if (r.width > 4 && r.height > 4) nonTplVis++;
        }
      }
      out.nonTpl = nonTpl; out.nonTplVis = nonTplVis;
      return out;
    })()`);
    console.log(JSON.stringify(diag, null, 2));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();