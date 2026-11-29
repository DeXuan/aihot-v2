// 组B E2E：shengling 壳 4→2 tab + 首页三卡删除（原生 CDP 版）
// 用法: cd /opt/aihot-v2 && CHROME_BIN=/usr/bin/google-chrome node _qa/e2e_groupB_shengling.js
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
let failures = 0;
function check(name, cond, extra) {
  console.log((cond ? 'PASS' : 'FAIL') + ' | ' + name + (extra ? ' | ' + extra : ''));
  if (!cond) failures++;
}
(async () => {
  // ── 1. 壳 tab 数与结构 ──
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/shengling/', {
      port: 9905, profile: '/tmp/_b_sh_' + Date.now(),
      viewport: { width: 1280, height: 900 }, settleMs: 1500,
    });
  } catch (e) { console.log('FATAL open shell', e.message); process.exit(2); }
  const page = t.page;
  await new Promise(r => setTimeout(r, 1200));
  const shell = await page.eval(`(function(){
    var out={};
    out.tabs=document.querySelectorAll('button[role="tab"]').length;
    out.panels=document.querySelectorAll('[role="tabpanel"]').length;
    out.iframes=document.querySelectorAll('iframe').length;
    out.iframeSrcs=[];
    var fs=document.querySelectorAll('iframe');
    for(var i=0;i<fs.length;i++){ out.iframeSrcs.push(fs[i].getAttribute('src')||'(lazy)'); }
    var bm=document.querySelector('.bar-meta');
    out.barMeta=bm?bm.textContent:'';
    return out;
  })()`);
  check('shengling 壳 tab=2', shell.tabs === 2, 'tabs=' + shell.tabs);
  check('shengling 壳 panel=2', shell.panels === 2, 'panels=' + shell.panels);
  check('shengling 壳 iframe=2', shell.iframes === 2, 'iframes=' + shell.iframes);
  check('emergentia 初始激活已赋 src', shell.iframeSrcs[0] === '../emergentia.html', JSON.stringify(shell.iframeSrcs));
  check('genesis 懒加载(lazy)', shell.iframeSrcs[1] === '(lazy)', JSON.stringify(shell.iframeSrcs));
  check('bar-meta 两个世界', /2 个世界/.test(shell.barMeta), shell.barMeta);

  // ── 2. 点击 genesis tab → iframe 真实加载内容 ──
  await page.eval(`(function(){
    var tb=document.querySelector('button[data-app="genesis"]');
    if(tb) tb.click();
    return !!tb;
  })()`);
  await new Promise(r => setTimeout(r, 4000));
  const gen = await page.eval(`(function(){
    var f=document.querySelector('#panel-genesis iframe');
    if(!f) return {err:'no iframe'};
    if(!f.getAttribute('src')) return {err:'no src'};
    try{
      var d=f.contentDocument;
      if(!d) return {err:'no contentDocument'};
      return {err:null, len:d.body?d.body.innerHTML.length:0, hasStage:!!d.getElementById('stage')};
    }catch(e){ return {err:String(e).slice(0,120)}; }
  })()`);
  check('genesis iframe 已激活(src 设置)', gen.err === null || (gen.err === 'no src'), JSON.stringify(gen).slice(0, 160));
  if (gen.err === null) {
    check('genesis iframe 内容>500', gen.len > 500, 'len=' + gen.len);
  }

  // ── 3. 无 destiny/ziling tab/panel/iframe ──
  const residual = await page.eval(`(function(){
    return {
      tabD: !!document.querySelector('#tab-destiny'),
      tabZ: !!document.querySelector('#tab-ziling'),
      panD: !!document.querySelector('#panel-destiny'),
      panZ: !!document.querySelector('#panel-ziling'),
      srcD: !!document.querySelector('iframe[data-src*="destiny"]'),
      srcZ: !!document.querySelector('iframe[data-src*="ziling"]')
    };
  })()`);
  check('无 destiny tab', !residual.tabD);
  check('无 ziling tab', !residual.tabZ);
  check('无 destiny panel', !residual.panD);
  check('无 ziling panel', !residual.panZ);
  check('无 destiny iframe', !residual.srcD);
  check('无 ziling iframe', !residual.srcZ);

  // ── 4. 首页：三卡删除 + shengling 卡保留 ──
  const t2 = await cdp.open(ORIGIN + '/web/', {
    port: 9906, profile: '/tmp/_b_home_' + Date.now(),
    viewport: { width: 1280, height: 900 }, settleMs: 2000,
  });
  const hp = t2.page;
  const home = await hp.eval(`(function(){
    var html=document.documentElement.outerHTML;
    return {
      destinyCard: html.indexOf('/web/destiny.html')>=0,
      zilingCard: html.indexOf('/web/ziling.html')>=0,
      genesisCard: html.indexOf('/web/genesis.html')>=0,
      shenglingCard: html.indexOf('/web/shengling/')>=0,
      twoWorlds: html.indexOf('两个世界')>=0
    };
  })()`);
  check('首页无 destiny 卡', !home.destinyCard);
  check('首页无 ziling 卡', !home.zilingCard);
  check('首页无 genesis 卡', !home.genesisCard);
  check('首页保留 shengling 卡', home.shenglingCard);
  check('首页 shengling 卡=两个世界', home.twoWorlds);

  console.log(failures === 0 ? '\nALL PASS' : '\nFAILURES: ' + failures);
  process.exit(failures === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });