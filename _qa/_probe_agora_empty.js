// 探针：把 AGORA 置为空框架，逐个路由实测是否崩 / 是否输出假结论
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const ROUTES = ['#/', '#/floor', '#/claims', '#/contest', '#/cycles', '#/rescue', '#/load', '#/log', '#/method'];

(async () => {
  const t = await cdp.open(ORIGIN + '/web/agora/', { port: 9500, profile: '/tmp/_b_agora_probe', viewport: { width: 1440, height: 900 }, settleMs: 3000 });
  // 置空框架
  await t.page.eval(`(function(){
    localStorage.setItem('agora.v1', JSON.stringify({
      schema: 1, frameworkKey: 'blank', title: '', args: [], attacks: [], supports: [], log: [], note: '',
      updatedAt: Date.now()
    }));
    location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 3200));

  for (const r of ROUTES) {
    const out = await t.page.eval(`(function(){
      location.hash = '${r}';
      return new Promise(function(res){
        setTimeout(function(){
          var m = document.querySelector('#main');
          var txt = (m ? m.innerText : '').replace(/\\s+/g,' ').trim();
          res({ hash: '${r}', len: txt.length, head: txt.slice(0, 180),
            err: !!(window.__agoraErr) });
        }, 700);
      });
    })()`);
    console.log('── ' + out.hash + ' | len=' + out.len);
    console.log('   ' + out.head);
  }
  try { await t.chrome.close(); } catch (e) {}
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });
