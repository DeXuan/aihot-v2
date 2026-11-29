const c = require('/opt/aihot-v2/_qa/cdp_util.js');
async function test(label, w, h, mobile, q) {
  const chrome = await c.launchChrome({ port: 9520 + Math.floor(Math.random() * 40), profile: '/opt/aihot-v2/_qa/_c_ns2_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(w, h, mobile ? 2 : 1, mobile);
  await page.goto('https://localhost:9006/web/', 4000);
  await new Promise(r => setTimeout(r, 1500));
  const b = await page.eval(`JSON.stringify({inputs:document.querySelectorAll('.v2-head-tools input').length,oldV2:!!document.getElementById('v2search'),btn:!!document.getElementById('v2searchbtn')})`);
  await page.eval("document.getElementById('v2searchbtn').click()");
  await new Promise(r => setTimeout(r, 400));
  await page.eval("(function(){var i=document.getElementById('v2searchinput');i.value=" + JSON.stringify(q) + ";i.dispatchEvent(new Event('input',{bubbles:true}));})()");
  await new Promise(r => setTimeout(r, 1200));
  const a = await page.eval(`JSON.stringify({
    items:document.querySelectorAll('#v2searchlist .v2-search-item').length,
    panel:(function(){var p=document.getElementById('v2searchpanel');var r=p.getBoundingClientRect();return {l:Math.round(r.left),t:Math.round(r.top),w:Math.round(r.width),r:Math.round(r.right),b:Math.round(r.bottom)};})(),
    btn:(function(){var x=document.getElementById('v2searchbtn').getBoundingClientRect();return {l:Math.round(x.left),r:Math.round(x.right)};})(),
    inView: (function(){var p=document.getElementById('v2searchpanel').getBoundingClientRect();return p.left>=-1 && p.right<=innerWidth+1 && p.top>=-1;})(),
    vw:innerWidth
  })`);
  process.stdout.write("[" + label + "] " + b + " => " + a + "\n");
  await chrome.close();
}
(async () => {
  await test('Desktop 1440 hermes', 1440, 900, false, 'hermes');
  await test('iPhone 430 codex',   430,  932, true,  'codex');
  await test('iPhone 430 基金',    430,  932, true,  '基金');
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
