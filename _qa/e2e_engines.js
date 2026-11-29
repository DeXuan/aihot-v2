// 组C/D/E E2E：三份共享引擎在浏览器环境加载 + 函数调用实测（原生 CDP 版）
// 用法: cd /opt/aihot-v2 && CHROME_BIN=/usr/bin/google-chrome node _qa/e2e_engines.js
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
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/echo.html', {
      port: 9910, profile: '/tmp/_b_eng_' + Date.now(),
      viewport: { width: 1280, height: 900 }, settleMs: 1500,
    });
  } catch (e) { console.log('FATAL open', e.message); process.exit(2); }
  const page = t.page;
  await new Promise(r => setTimeout(r, 1000));

  // ── 1. 注入三个 <script> 并等待加载 ──
  const loadRes = await page.eval(`(async function(){
    var urls = ['/web/calibration-engine.js', '/web/wuxing-engine.js', '/web/diy-skel.js'];
    function load(u){
      return new Promise(function(res){
        var s=document.createElement('script');
        s.src=u; s.onload=function(){res({ok:true});}; s.onerror=function(){res({ok:false,src:u});};
        document.head.appendChild(s);
        setTimeout(function(){res({ok:false,src:u,timeout:true});}, 8000);
      });
    }
    var out={};
    for (var i=0;i<urls.length;i++){ out[urls[i]]=await load(urls[i]); }
    return out;
  })()`);
  check('calibration-engine.js 加载', loadRes['/web/calibration-engine.js'].ok, JSON.stringify(loadRes['/web/calibration-engine.js']));
  check('wuxing-engine.js 加载', loadRes['/web/wuxing-engine.js'].ok, JSON.stringify(loadRes['/web/wuxing-engine.js']));
  check('diy-skel.js 加载', loadRes['/web/diy-skel.js'].ok, JSON.stringify(loadRes['/web/diy-skel.js']));

  // ── 2. 全局命名空间存在 ──
  const globals = await page.eval(`(function(){
    return {
      CE: typeof window.CalibrationEngine === 'object',
      WX: typeof window.WuxingEngine === 'object',
      SK: typeof window.DiySkel === 'object',
      ceKeys: window.CalibrationEngine ? Object.keys(window.CalibrationEngine).length : 0,
      wxKeys: window.WuxingEngine ? Object.keys(window.WuxingEngine).length : 0,
      skKeys: window.DiySkel ? Object.keys(window.DiySkel).length : 0,
    };
  })()`);
  check('CalibrationEngine 全局对象', globals.CE, 'keys=' + globals.ceKeys);
  check('WuxingEngine 全局对象', globals.WX, 'keys=' + globals.wxKeys);
  check('DiySkel 全局对象', globals.SK, 'keys=' + globals.skKeys);

  // ── 3. 关键函数输出（浏览器内实算）──
  const out = await page.eval(`(function(){
    var CE=window.CalibrationEngine, WX=window.WuxingEngine, SK=window.DiySkel;
    var r={};
    r.brier = CE.brierScore([{p:0.5,o:true},{p:0.5,o:false}]);
    r.skill = CE.skillScore(0.25);
    r.brierPercent = CE.brierPercent([[50,true],[50,false]]);
    r.ece = CE.ece([{p:0.7,o:true},{p:0.7,o:false}]);
    r.pool = CE.poolLogOdds({a:0.7},{a:1});
    r.note = WX.noteForElement('wood');
    r.freq = WX.freqForNote('宫',4);
    r.affinity = WX.elementAffinity('wood','fire');
    r.elementOf = WX.elementOf(220);
    r.scaleLen = WX.scaleOf('pentatonic',110).length;
    r.ratio = WX.frequencyRatio(220,440).reduced;
    r.esc = SK.esc('<b>x</b>');
    r.days = SK.daysDiff('2026-01-01','2026-01-11');
    r.uid = SK.uid('evt-').slice(0,4);
    return r;
  })()`);
  check('CE.brierScore=0.25', Math.abs(out.brier - 0.25) < 1e-9, 'brier=' + out.brier);
  check('CE.skillScore(0.25)=0', Math.abs(out.skill) < 1e-9, 'skill=' + out.skill);
  check('CE.brierPercent=0.25', Math.abs(out.brierPercent - 0.25) < 1e-9, 'brierPercent=' + out.brierPercent);
  check('CE.ece≈0.2', Math.abs(out.ece - 0.2) < 1e-9, 'ece=' + out.ece);
  check('CE.poolLogOdds=0.7', Math.abs(out.pool - 0.7) < 1e-9, 'pool=' + out.pool);
  check('WX.noteForElement(wood)=角', out.note === '角', 'note=' + out.note);
  check('WX.freqForNote(宫,4)≈261.63', Math.abs(out.freq - 261.6255653005986) < 1e-6, 'freq=' + out.freq);
  check('WX.elementAffinity gen', out.affinity.kind === 'gen' && out.affinity.force === 0.12, JSON.stringify(out.affinity));
  check('WX.elementOf(220)=earth', out.elementOf === 'earth', 'elementOf=' + out.elementOf);
  check('WX.scaleOf pentatonic 30音', out.scaleLen === 30, 'scaleLen=' + out.scaleLen);
  check('WX.frequencyRatio(220,440)=2:1', out.ratio === '2:1', 'ratio=' + out.ratio);
  check('SK.esc XSS', out.esc === '&lt;b&gt;x&lt;/b&gt;', 'esc=' + out.esc);
  check('SK.daysDiff=10', out.days === 10, 'days=' + out.days);
  check('SK.uid 前缀', out.uid === 'evt-', 'uid=' + out.uid);

  try { await t.close(); } catch (e) {}
  console.log('---');
  console.log(failures === 0 ? 'ALL PASS' : (failures + ' FAILED'));
  process.exit(failures === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });
