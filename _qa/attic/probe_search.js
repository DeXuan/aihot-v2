const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const chrome = await c.launchChrome({ port: 9460, profile: '/opt/aihot-v2/_qa/_c_search_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(1440, 900, 1, false);
  await page.goto('https://localhost:9006/web/', 4000);
  await new Promise(r => setTimeout(r, 1500));
  await page.eval("document.getElementById('v2searchbtn').click()");
  await new Promise(r => setTimeout(r, 400));
  await page.eval("(function(){var inp=document.getElementById('v2searchinput');inp.value='hermes';inp.dispatchEvent(new Event('input',{bubbles:true}));})()");
  await new Promise(r => setTimeout(r, 1200));
  const r = await page.eval(`JSON.stringify({
    btnExists: !!document.getElementById('v2searchbtn'),
    panelHidden: document.getElementById('v2searchpanel').hidden,
    inputVal: document.getElementById('v2searchinput').value,
    listItems: document.querySelectorAll('#v2searchlist .v2-search-item').length,
    footText: document.getElementById('v2searchfoot').innerText.slice(0,120),
    firstItem: (function(){var a=document.querySelector('#v2searchlist .v2-search-item a');if(!a)return null;return {href:a.getAttribute('href'),title:a.querySelector('h4')?a.querySelector('h4').innerText.slice(0,80):null};})(),
    initFlag: (window.__v2SearchInited === true) ? 'inited' : 'not-init',
    vw: innerWidth, vh: innerHeight
  })`);
  process.stdout.write("RESULT " + r + "\n");
  await chrome.close();
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
