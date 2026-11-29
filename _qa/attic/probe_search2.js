const c = require('/opt/aihot-v2/_qa/cdp_util.js');
async function test(label, w, h, mobile, q) {
  const chrome = await c.launchChrome({ port: 9470 + Math.floor(Math.random()*50), profile: '/opt/aihot-v2/_qa/_c_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(w, h, mobile ? 2 : 1, mobile);
  await page.goto('https://localhost:9006/web/', 4000);
  await new Promise(r => setTimeout(r, 1500));
  await page.eval("document.getElementById('v2searchbtn').click()");
  await new Promise(r => setTimeout(r, 400));
  await page.eval("(function(){var inp=document.getElementById('v2searchinput');inp.value="+JSON.stringify(q)+";inp.dispatchEvent(new Event('input',{bubbles:true}));})()");
  await new Promise(r => setTimeout(r, 1200));
  const r = await page.eval(`JSON.stringify({
    q:document.getElementById('v2searchinput').value,
    listItems:document.querySelectorAll('#v2searchlist .v2-search-item').length,
    footText:document.getElementById('v2searchfoot').innerText.slice(0,150),
    panelRect:(function(){var p=document.getElementById('v2searchpanel');var r=p.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)];})(),
    btnRect:(function(){var b=document.getElementById('v2searchbtn');var r=b.getBoundingClientRect();return [Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)];})(),
    vw:innerWidth,vh:innerHeight
  })`);
  process.stdout.write("[" + label + "] " + r + "\n");
  await chrome.close();
}
(async () => {
  await test('no-results (qwerty123)', 1440, 900, false, 'qwerty123xyz');
  await test('empty query',           1440, 900, false, '');
  await test('iPhone 430 hz',         430,  932, true,  '基金');
  await test('iPhone 430 hz (codex)', 430,  932, true,  'codex');
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
