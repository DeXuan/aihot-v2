const c = require('/opt/aihot-v2/_qa/cdp_util.js');
async function test(label, w, h, mobile, q) {
  const chrome = await c.launchChrome({ port: 9480 + Math.floor(Math.random() * 40), profile: '/opt/aihot-v2/_qa/_c_ns_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(w, h, mobile ? 2 : 1, mobile);
  await page.goto('https://localhost:9006/web/', 4000);
  await new Promise(r => setTimeout(r, 1500));
  const before = await page.eval(`JSON.stringify({
    inputCount: document.querySelectorAll('.v2-head-tools input').length,
    oldV2Search: !!document.getElementById('v2search'),
    legacyClassEls: document.querySelectorAll('#v2head .v2-search').length,
    globalBtn: !!document.getElementById('v2searchbtn'),
    headOverflow: (function(){var h=document.querySelector('.v2-head-inner');return h?h.scrollWidth>h.clientWidth:null})()
  })`);
  process.stdout.write("[" + label + "] BEFORE " + before + "\n");
  if (q) {
    await page.eval("document.getElementById('v2searchbtn').click()");
    await new Promise(r => setTimeout(r, 400));
    await page.eval("(function(){var i=document.getElementById('v2searchinput');i.value=" + JSON.stringify(q) + ";i.dispatchEvent(new Event('input',{bubbles:true}));})()");
    await new Promise(r => setTimeout(r, 1200));
    const after = await page.eval(`JSON.stringify({
      q:document.getElementById('v2searchinput').value,
      items:document.querySelectorAll('#v2searchlist .v2-search-item').length,
      panelRect:(function(){var p=document.getElementById('v2searchpanel');var r=p.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)];})(),
      btnRect:(function(){var b=document.getElementById('v2searchbtn');var r=b.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)];})(),
      docOverflow: document.documentElement.scrollWidth > innerWidth,
      vw: innerWidth
    })`);
    process.stdout.write("[" + label + "] AFTER  " + after + "\n");
  }
  await chrome.close();
}
(async () => {
  await test('Desktop 1440', 1440, 900, false, 'hermes');
  await test('iPhone 430',   430,  932, true,  'codex');
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
