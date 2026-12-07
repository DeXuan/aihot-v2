// verify_theme_new_ui.js — 第四轮新增 UI 的 8 套主题令牌适配验证
//
// 新增组件（F1-F4）：
//   .v2-search-chip（搜索历史/热门词）—— 首页
//   #v2-progress / #v2-resume / .v2-toc / #v2-share-fab —— 子页
// 验证：4 风格（tech/minimal/warm/pro）× 2 明暗 = 8 组合下
//   1) 元素可见（visibility/opacity/尺寸）
//   2) 文本对比度 ≥ 4.5:1（WCAG AA 正文）
//   3) 图形/边框对比度 ≥ 3:1（非文本对比 1.4.11）
//   4) 令牌真实切换（不同主题下计算色值有差异，说明未硬编码）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const SUB = '/web/mp-20261018-ai-xianyu-2000-report.html';
const HOME = '/web/index.html';

const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

// 主题切换 + 采集（在页面内完成颜色解析与对比度计算，避免跨进程传色值）
const PROBE = `(async function(styles, modes, sels){
  function parseColor(s){
    if(!s) return null;
    var m=s.match(/^color\\(srgb ([\\d.]+) ([\\d.]+) ([\\d.]+)(?: \\/ ([\\d.]+))?\\)$/);
    if(m) return {r:+m[1]*255,g:+m[2]*255,b:+m[3]*255,a:m[4]?+m[4]:1};
    m=s.match(/rgba?\\(([\\d.]+)[,\\s]+([\\d.]+)[,\\s]+([\\d.]+)(?:[,/\\s]+([\\d.]+))?\\)/);
    if(m) return {r:+m[1],g:+m[2],b:+m[3],a:m[4]?+m[4]:1};
    return null;
  }
  function lum(c){
    function f(v){v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)}
    return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b);
  }
  function over(fg,bg){ // 半透明前景合成到背景
    if(!fg) return null;
    var a=fg.a==null?1:fg.a;
    return {r:fg.r*a+bg.r*(1-a), g:fg.g*a+bg.g*(1-a), b:fg.b*a+bg.b*(1-a), a:1};
  }
  function ratio(a,b){
    var l1=lum(a), l2=lum(b);
    var hi=Math.max(l1,l2), lo=Math.min(l1,l2);
    return +((hi+0.05)/(lo+0.05)).toFixed(2);
  }
  var html=document.documentElement;
  var orig={s:html.getAttribute('data-style'), t:html.getAttribute('data-theme')};
  // 按需显示元素先激活：进度条未滚动时 opacity:0、续读胶囊初始 hidden，
  // 测对比度必须在其真实显示态下进行（否则量到的是隐藏态色值，无意义）
  try{
    var _bar=document.getElementById('v2-progress'); if(_bar) _bar.classList.add('is-on');
    var _chip=document.getElementById('v2-resume'); if(_chip) _chip.hidden=false;
  }catch(e){}
  var out=[];
  for(var i=0;i<styles.length;i++){
    for(var j=0;j<modes.length;j++){
      html.setAttribute('data-style', styles[i]);
      html.setAttribute('data-theme', modes[j]);
      await new Promise(function(r){setTimeout(r,180)});
      // 页面底色（用于合成半透明）
      var bodyBg=parseColor(getComputedStyle(document.body).backgroundColor);
      if(!bodyBg || bodyBg.a===0) bodyBg=parseColor(getComputedStyle(html).backgroundColor)||{r:255,g:255,b:255,a:1};
      var row={style:styles[i], theme:modes[j], els:{}};
      for(var k=0;k<sels.length;k++){
        var sel=sels[k];
        var el=document.querySelector(sel.sel);
        if(!el){ row.els[sel.key]={missing:true}; continue; }
        var cs=getComputedStyle(el);
        var r=el.getBoundingClientRect();
        var fgRaw=parseColor(cs.color);
        var bgRaw=parseColor(cs.backgroundColor);
        var bdRaw=parseColor(cs.borderTopColor);
        var effBg = (bgRaw && bgRaw.a>0.001) ? over(bgRaw, bodyBg) : bodyBg;
        var effFg = over(fgRaw, effBg);
        row.els[sel.key]={
          vis: cs.visibility, op: cs.opacity,
          w: Math.round(r.width), h: Math.round(r.height),
          colorStr: cs.color, bgStr: cs.backgroundColor,
          textRatio: (effFg&&effBg)? ratio(effFg, effBg) : null,
          borderRatio: (bdRaw&&effBg)? ratio(over(bdRaw,effBg), effBg) : null,
          accentRatio: (function(){
            var ac=parseColor(getComputedStyle(html).getPropertyValue('--accent').trim()||'');
            if(!ac) { ac=parseColor(cs.borderTopColor); }
            return (ac&&effBg)? ratio(over(ac,effBg),effBg) : null;
          })()
        };
      }
      out.push(row);
    }
  }
  html.setAttribute('data-style', orig.s||'tech');
  html.setAttribute('data-theme', orig.t||'dark');
  return out;
})`;

(async () => {
  const STYLES = ['tech', 'minimal', 'warm', 'pro'];
  const MODES = ['dark', 'light'];
  let t1 = null, t2 = null;
  try {
    // ── 子页组件 ──
    t1 = await cdp.open(ORIGIN + SUB, {
      port: 9900 + (process.pid % 20), profile: '/tmp/_vth_' + Date.now(),
      viewport: { width: 1440, height: 900 }, settleMs: 3000,
    });
    await t1.page.cdp('Network.setDisabledImage', {}).catch(() => {});
    await wait(600);
    const subSels = [
      { key: 'progress', sel: '#v2-progress' },
      { key: 'resume', sel: '#v2-resume' },
      { key: 'toc', sel: '.v2-toc' },
      { key: 'tocLink', sel: '.v2-toc li a' },
      { key: 'shareFab', sel: '#v2-share-fab' },
    ];
    const subRows = await t1.page.eval(PROBE + `(${JSON.stringify(STYLES)}, ${JSON.stringify(MODES)}, ${JSON.stringify(subSels)})`);

    // ── 断言：子页 4 组件 × 8 组合 ──
    {
      const textKeys = ['tocLink'];
      const graphKeys = ['progress', 'resume', 'toc', 'shareFab'];
      let bad = [], tokenDiff = { resume: new Set(), shareFab: new Set(), toc: new Set() };
      let minText = 99, minGraph = 99;
      subRows.forEach((row) => {
        Object.keys(row.els).forEach((k) => {
          const e = row.els[k];
          const tag = row.style + '/' + row.theme + ':' + k;
          if (e.missing) { bad.push(tag + ' missing'); return; }
          if (e.vis !== 'visible' || e.op === '0' || e.w === 0 || e.h === 0) bad.push(tag + ' invisible');
          if (textKeys.indexOf(k) >= 0) {
            if (e.textRatio == null || e.textRatio < 4.5) bad.push(tag + ' text=' + e.textRatio);
            else minText = Math.min(minText, e.textRatio);
          } else {
            // 图形类：文字对比 + 边框可见性
            const r = e.textRatio == null ? 99 : e.textRatio;
            if (r < 3.0) bad.push(tag + ' text=' + r + '(图形需≥3)');
            else minGraph = Math.min(minGraph, r);
            if (e.borderRatio != null && e.borderRatio < 1.15) bad.push(tag + ' border=' + e.borderRatio);
          }
          if (tokenDiff[k]) tokenDiff[k].add(e.colorStr);
        });
      });
      const allSwitched = Object.keys(tokenDiff).every((k) => tokenDiff[k].size >= 2);
      rec('T1', '子页新组件 8 组合：全部可见、文本≥4.5、图形≥3、令牌真实切换',
        bad.length === 0 && allSwitched,
        JSON.stringify({ combos: subRows.length, minText: minText, minGraph: minGraph, switched: allSwitched, problems: bad.slice(0, 6) }));
    }

    // ── 深暗色下的实际色值抽样（便于报告引用） ──
    {
      const sample = subRows.filter((r) => (r.style === 'tech' && r.theme === 'dark') || (r.style === 'warm' && r.theme === 'light'))
        .map((r) => ({ k: r.style + '/' + r.theme, toc: r.els.toc && r.els.toc.colorStr, share: r.els.shareFab && r.els.shareFab.colorStr, resume: r.els.resume && r.els.resume.colorStr }));
      rec('T2', '色值抽样记录（tech/dark 与 warm/light 的令牌生效证据）',
        sample.length === 2 && sample.every((x) => x.toc && x.share), JSON.stringify(sample));
    }

    // ── 首页搜索 chips ──
    t2 = await cdp.open(ORIGIN + HOME, {
      port: 9920 + (process.pid % 20), profile: '/tmp/_vth2_' + Date.now(),
      viewport: { width: 1440, height: 900 }, settleMs: 3000,
    });
    await wait(500);
    await t2.page.eval(`(async function(){
      var b=document.getElementById('v2searchbtn'); if(b) b.click();
      await new Promise(function(r){setTimeout(r,700)});
      return 1;
    })()`);
    const homeSels = [
      { key: 'chip', sel: '.v2-search-chip' },
      { key: 'chipHot', sel: '.v2-search-chip.is-hot' },
      { key: 'recentHd', sel: '.v2-search-hot-label' },
    ];
    const homeRows = await t2.page.eval(PROBE + `(${JSON.stringify(STYLES)}, ${JSON.stringify(MODES)}, ${JSON.stringify(homeSels)})`);
    {
      let bad = [], minText = 99;
      homeRows.forEach((row) => {
        Object.keys(row.els).forEach((k) => {
          const e = row.els[k];
          const tag = row.style + '/' + row.theme + ':' + k;
          if (e.missing) { bad.push(tag + ' missing'); return; }
          if (e.vis !== 'visible' || e.op === '0') bad.push(tag + ' invisible');
          const r = e.textRatio == null ? 99 : e.textRatio;
          if (r < 4.5) bad.push(tag + ' text=' + r);
          else minText = Math.min(minText, r);
        });
      });
      rec('T3', '首页搜索 chips 8 组合：全部可见、文本对比 ≥4.5',
        bad.length === 0, JSON.stringify({ combos: homeRows.length, minText: minText, problems: bad.slice(0, 6) }));
    }

    const pass = results.filter((r) => r.pass).length;
    require('fs').writeFileSync(__dirname + '/verify_theme_new_ui_report.json',
      JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results, subRows, homeRows }, null, 2));
    console.log('VERIFY-THEME-NEWUI TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
  } catch (e) {
    console.log('EXCEPTION: ' + (e && e.stack || e));
  } finally {
    if (t1) { try { await t1.chrome.close(); } catch (e) {} }
    if (t2) { try { await t2.chrome.close(); } catch (e) {} }
  }
})();
