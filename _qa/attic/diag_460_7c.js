// #460-7 诊断3：bookmarks 页脚本执行情况
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://恭喜发财888.cn:9006/web/index.html';
const S = ms => new Promise(s => setTimeout(s, ms));

(async () => {
  const { chrome, page } = await cdp.open(BASE, { viewport: { width: 430, height: 932, mobile: true } });
  await S(2500);
  await page.goto(new URL('bookmarks.html', BASE).href, 3000);
  await S(2000);
  const r = await page.eval(`(function(){
    var scripts = [].slice.call(document.querySelectorAll('script'));
    var styleScripts = scripts.filter(function(s){ return /v2style/.test(s.textContent || ''); });
    return {
      totalScripts: scripts.length,
      styleScriptCount: styleScripts.length,
      styleScriptSnippet: styleScripts.length ? styleScripts[0].textContent.slice(0, 120) : null,
      styleScriptParent: styleScripts.length ? styleScripts[0].parentNode.tagName : null,
      fabById: !!document.getElementById('v2-style-fab'),
      fabByClass: document.querySelectorAll('.v2-style-fab').length,
      dataStyle: document.documentElement.getAttribute('data-style'),
      bodyChildren: document.body ? document.body.children.length : -1,
      lastBodyChild: document.body && document.body.lastElementChild ? document.body.lastElementChild.tagName + '.' + (document.body.lastElementChild.className || '').toString().slice(0,40) : null
    };
  })()`);
  console.log('PAGE:', JSON.stringify(r, null, 1));
  const errs = await page.collect();
  console.log('ERRORS:', JSON.stringify({ pageErrors: errs.pageErrors, consoleErrors: errs.consoleErrors }, null, 1));
  await chrome.close();
})().catch(e => { console.error('FATAL', e.stack || e.message); process.exit(1); });
