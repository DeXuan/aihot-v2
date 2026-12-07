// chk_chips2.js — 实测顶部 subnav 锚点点击行为 + 找出重复「出行指南」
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
      port: 9996, profile: '/tmp/_chk2_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2500,
    });
    const page = t.page;
    await page.goto(ORIGIN + '/web/index.html', 3500);
    await new Promise(r => setTimeout(r, 3000));

    // 1. 检查 v2subnav 内容和重复项
    const subnav = await page.eval(`(function(){
      var sn = document.getElementById('v2subnav');
      if (!sn) return { err: 'no v2subnav' };
      var anchors = sn.querySelectorAll('a');
      var list = [];
      var seen = {};
      var dups = [];
      for (var i = 0; i < anchors.length; i++) {
        var a = anchors[i];
        var txt = (a.textContent || '').trim();
        var href = a.getAttribute('href');
        list.push({ txt: txt, href: href });
        if (seen[href]) dups.push({ href: href, txt: txt });
        seen[href] = 1;
      }
      return { count: anchors.length, list: list, dups: dups, display: getComputedStyle(sn).display, htmlHead: sn.innerHTML.slice(0, 200) };
    })()`);
    console.log('=== v2subnav 内容 ===');
    console.log(JSON.stringify(subnav, null, 2));

    // 2. 点击第一个 anchor，看滚动是否发生
    const click = await page.eval(`(function(){
      var sn = document.getElementById('v2subnav');
      var a = sn ? sn.querySelector('a') : null;
      if (!a) return { err: 'no anchor' };
      var before = window.pageYOffset;
      var href = a.getAttribute('href');
      var id = href.slice(1);
      var target = document.getElementById(id);
      var targetRect = target ? target.getBoundingClientRect().top : null;
      var hasListener = a.onclick !== null;
      a.click();
      return { href: href, targetExists: !!target, targetRectTop: targetRect, beforeScroll: before, hasListener: hasListener, afterScrollImmediate: window.pageYOffset };
    })()`);
    console.log('=== 点击第一个 anchor ===');
    console.log(JSON.stringify(click, null, 2));
    await new Promise(r => setTimeout(r, 1200));
    const after = await page.eval(`(function(){
      return { scrollY: window.pageYOffset, hash: location.hash };
    })()`);
    console.log('1.2s 后:', JSON.stringify(after));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();