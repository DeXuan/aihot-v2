// chk_chips3.js — 验证各 pane 下的 subnav 点击行为（首页默认/分类浏览/其他 pane）
const cdp = (() => {
  const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const x of c) { try { return require(x); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

async function testPane(hash, label) {
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html' + hash, {
      port: 9997 + (label === 'cats' ? 0 : 1),
      profile: '/tmp/_chk3_' + label + '_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2500,
    });
    const page = t.page;
    await page.goto(ORIGIN + '/web/index.html' + hash, 3500);
    await new Promise(r => setTimeout(r, 3000));

    const info = await page.eval(`(function(){
      var sn = document.getElementById('v2subnav');
      var anchors = sn ? sn.querySelectorAll('a') : [];
      var out = { label: ${JSON.stringify(label)}, anchors: anchors.length, display: sn ? getComputedStyle(sn).display : 'none' };
      // 检查各锚点 target 是否可见
      var visTargets = 0, hiddenTargets = 0;
      var samples = [];
      for (var i = 0; i < anchors.length && i < 6; i++) {
        var id = anchors[i].getAttribute('href').slice(1);
        var t = document.getElementById(id);
        if (!t) { samples.push({ id: id, exists: false }); continue; }
        var r = t.getBoundingClientRect();
        var cs = getComputedStyle(t);
        var vis = cs.display !== 'none' && r.width > 0;
        if (vis) visTargets++; else hiddenTargets++;
        samples.push({ id: id, exists: true, vis: vis, display: cs.display, y: Math.round(r.top) });
      }
      out.visTargets = visTargets;
      out.hiddenInFirst6 = hiddenTargets;
      out.samples = samples;
      // 当前激活 pane
      var on = document.querySelector('.v2-pane:not([hidden]) .v2-pane.is-on, .v2-pane.is-on');
      out.activePane = on ? (on.id || on.className.slice(0, 30)) : null;
      return out;
    })()`);
    console.log(label + ':', JSON.stringify(info, null, 2));

    // 点击第一个锚点，看是否滚到可见目标
    const click = await page.eval(`(function(){
      var sn = document.getElementById('v2subnav');
      var a = sn ? sn.querySelector('a') : null;
      if (!a) return { err: 'no anchor' };
      var before = window.pageYOffset;
      var href = a.getAttribute('href');
      var id = href.slice(1);
      var target = document.getElementById(id);
      var targetVis = target ? (getComputedStyle(target).display !== 'none') : false;
      a.click();
      return { href: href, targetExists: !!target, targetVis: targetVis, beforeScroll: before };
    })()`);
    await new Promise(r => setTimeout(r, 1500));
    const after = await page.eval(`(function(){
      return { scrollY: Math.round(window.pageYOffset), hash: location.hash };
    })()`);
    console.log('  点击结果:', JSON.stringify(click), '→ 1.5s后:', JSON.stringify(after));
  } catch (e) { console.log(label + ' ERR:', String(e && e.stack || e).slice(0, 200)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
}

(async () => {
  await testPane('#pane=cats', 'cats分类浏览');
  await testPane('', '首页默认');
})();