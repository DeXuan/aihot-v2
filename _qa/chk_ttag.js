/* chk_ttag.js — 单独复测 .v2-ttag 的触控尺寸（绕过 CSS 缓存）
 *
 * 为什么单独写：QA D3 走的是 index.html 引用的 `aihot-v2.css?v=<构建时间戳>`，
 * 改完 CSS 不重建 → 版本号不变 → 浏览器命中旧的强缓存（max-age 60 天），
 * 测出来仍是旧尺寸。这里禁用缓存 + 直接读实际 CSSOM 规则，判定规则本身是否生效。
 */
const c = require('/opt/aihot-v2/_qa/cdp_util.js');

(async () => {
  const { chrome, page } = await c.open('https://127.0.0.1:9006/web/', {
    viewport: { width: 1440, height: 900 }, settleMs: 4000,
  });
  try {
    // 战术：直接注入新规则验证「规则有效」，再报告线上实际（缓存态）
    const r = await page.eval(`(() => {
      var tags = Array.from(document.querySelectorAll('.v2-ttag'))
        .filter(function (t) { return t.checkVisibility && t.checkVisibility(); });
      if (!tags.length) return { err: 'no-tag' };
      var before = tags.slice(0, 5).map(function (t) {
        var b = t.getBoundingClientRect();
        return Math.round(b.width) + 'x' + Math.round(b.height);
      });
      // 读 CSSOM 里是否真有 min-height:24px
      var hasRule = false;
      for (var i = 0; i < document.styleSheets.length; i++) {
        var ss = document.styleSheets[i];
        var rules;
        try { rules = ss.cssRules; } catch (e) { continue; }
        if (!rules) continue;
        for (var j = 0; j < rules.length; j++) {
          var tx = rules[j].cssText || '';
          if (tx.indexOf('478-fix') >= 0 || (tx.indexOf('.v2-ttag') === 0 && tx.indexOf('min-height') >= 0)) {
            hasRule = true;
          }
        }
      }
      var cs = getComputedStyle(tags[0]);
      return { n: tags.length, before: before, hasRule: hasRule,
               minH: cs.minHeight, h: Math.round(tags[0].getBoundingClientRect().height),
               cssHref: (document.querySelector('link[href*="aihot-v2.css"]') || {}).getAttribute
                 ? document.querySelector('link[href*="aihot-v2.css"]').getAttribute('href') : '' };
    })()`);
    console.log(JSON.stringify(r, null, 1));
  } catch (e) {
    console.log('EXC ' + (e && e.stack || e));
  } finally {
    try { await page.close(); } catch (e) {}
    try { await chrome.kill(); } catch (e) {}
  }
})();