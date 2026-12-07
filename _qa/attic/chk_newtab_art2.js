// chk_newtab_art2.js — 手动派发点击验证监听器是否生效
const cdp = (() => {
  const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const x of c) { try { return require(x); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const P = '/web/mp-20261014-d11-complete-guide.html';

(async () => {
  let t = null;
  try {
    t = await cdp.open(ORIGIN + P, {
      port: 9991, profile: '/tmp/_nta2_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2500,
    });
    const page = t.page;
    await page.goto(ORIGIN + P, 3500);
    await new Promise(r => setTimeout(r, 2000));
    // 手动派发 click 到推荐链接，看 target 是否被注入层设置
    const res = await page.eval(`(function(){
      var a = document.querySelector('a[href="/web/mp-20261013-xiaomi-pro-hackintosh-guide.html"]');
      if (!a) return { err: 'no link' };
      var before = a.getAttribute('target');
      a.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window }));
      var after = a.getAttribute('target');
      return { before: before, after: after, rel: a.getAttribute('rel') };
    })()`);
    console.log('手动派发结果:', JSON.stringify(res));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();