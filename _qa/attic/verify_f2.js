// verify_f2.js — 子页阅读进度条 + 续读位置胶囊 验证
//
// 场景（长文页 mp-20261018-ai-xianyu-2000-report.html）：
//   S1 注入生效：进度条 DOM + CSS 生效（position:fixed / 3px 高 / pointer-events:none）
//   S2 滚动中：进度条 is-on + 填充宽度随滚动增长
//   S3 滚到底：填充宽度 ≥95%（进度准确）
//   S4 位置持久化：滚动后 localStorage 写入 aihot_readpos_v1
//   S5 续读提示：reload 后胶囊自动出现（不自动跳转）
//   S6 点击胶囊：滚回上次位置并自我隐藏、记录清除
//   S7 与既有 FAB 不冲突：style-fab 仍在且可点
//   S8 430px 移动端：进度条无横向溢出、胶囊 44×44
const cdp = (() => {
  const candidates = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of candidates) { try { return require(c); } catch (e) {} }
  throw new Error('找不到 cdp_util.js');
})();

const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const PAGE = '/web/mp-20261018-ai-xianyu-2000-report.html';
const BASE = ORIGIN + PAGE;

const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function J(page, expr) {
  const r = await page.eval(expr);
  if (r && r.__exc) return { __exc: r.__exc };
  return r;
}

(async () => {
  const { chrome, page } = await cdp.open(BASE, {
    port: 9960 + (process.pid % 60),
    profile: __dirname + '/_chrome_vf2_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 3500,
  });

  try {
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    // 清掉本页历史位置，保证 S1 是干净起点
    await J(page, `(function(){
      try{ var o=JSON.parse(localStorage.getItem('aihot_readpos_v1')||'{}')||{};
        delete o[location.pathname]; localStorage.setItem('aihot_readpos_v1', JSON.stringify(o)); }catch(e){}
      return 1;
    })()`);
    await J(page, `(function(){ try{window.scrollTo({top:0,behavior:'instant'})}catch(e){window.scrollTo(0,0)} return 1 })()`);
    await wait(600);

    // ── S1 注入生效 + CSS 生效 ──
    {
      const s = await J(page, `(function(){
        var bar=document.getElementById('v2-progress');
        if(!bar) return {has:false};
        var cs=getComputedStyle(bar);
        var fill=bar.querySelector('i');
        return {
          has:true, pos:cs.position, h:cs.height, pe:cs.pointerEvents, z:cs.zIndex,
          hasFill: !!fill, width0: fill?Math.round(fill.getBoundingClientRect().width):-1,
          hasCss: !!(document.getElementById('v2-read-css') || document.getElementById('v2-progress-css')),
          hasChip: !!document.getElementById('v2-resume'),
          chipHidden: document.getElementById('v2-resume')?document.getElementById('v2-resume').hidden:null,
          maxY: Math.round((document.documentElement.scrollHeight||0)-window.innerHeight)
        };
      })()`);
      rec('S1', '注入生效：进度条 fixed 3px 不挡点击、初始宽度 0、胶囊初始隐藏',
        s.has && s.pos === 'fixed' && s.h === '3px' && s.pe === 'none' && s.hasFill &&
        s.width0 <= 0 && s.hasCss && s.hasChip && s.chipHidden === true && s.maxY > 1000,
        JSON.stringify(s));
    }

    // ── S2 滚动中：is-on + 宽度增长 ──
    {
      const s = await J(page, `(async function(){
        var bar=document.getElementById('v2-progress');
        var fill=bar.querySelector('i');
        var maxY=(document.documentElement.scrollHeight||0)-window.innerHeight;
        try{window.scrollTo({top:Math.round(maxY*0.5),behavior:'instant'})}catch(e){window.scrollTo(0,Math.round(maxY*0.5))}
        await new Promise(function(r){setTimeout(r,350)});
        var w50=fill.getBoundingClientRect().width;
        var on50=bar.classList.contains('is-on');
        try{window.scrollTo({top:Math.round(maxY*0.8),behavior:'instant'})}catch(e){window.scrollTo(0,Math.round(maxY*0.8))}
        await new Promise(function(r){setTimeout(r,350)});
        var w80=fill.getBoundingClientRect().width;
        return {on50:on50, w50:Math.round(w50), w80:Math.round(w80), grew: w80>w50};
      })()`);
      rec('S2', '滚动中：进度条显示且宽度随滚动增长',
        s.on50 === true && s.w50 > 0 && s.w80 > s.w50,
        JSON.stringify(s));
    }

    // ── S3 滚到底：接近 100% ──
    {
      const s = await J(page, `(async function(){
        var bar=document.getElementById('v2-progress');
        var fill=bar.querySelector('i');
        try{window.scrollTo({top:(document.documentElement.scrollHeight||0),behavior:'instant'})}catch(e){window.scrollTo(0,(document.documentElement.scrollHeight||0))}
        await new Promise(function(r){setTimeout(r,400)});
        var barW=bar.getBoundingClientRect().width;
        var w=fill.getBoundingClientRect().width;
        return {pct: barW>0?+(w/barW*100).toFixed(1):-1, barW:Math.round(barW), w:Math.round(w)};
      })()`);
      rec('S3', '滚到底：进度 ≥95%',
        s.pct >= 95, JSON.stringify(s));
    }

    // ── S4 位置持久化 ──
    {
      await J(page, `(async function(){
        var maxY=(document.documentElement.scrollHeight||0)-window.innerHeight;
        try{window.scrollTo({top:Math.round(maxY*0.55),behavior:'instant'})}catch(e){window.scrollTo(0,Math.round(maxY*0.55))}
        await new Promise(function(r){setTimeout(r,1400)});
        return 1;
      })()`);
      const s = await J(page, `(function(){
        var o={}; try{o=JSON.parse(localStorage.getItem('aihot_readpos_v1')||'{}')||{}}catch(e){}
        var rec=o[location.pathname];
        return {saved: !!rec, y: rec?rec.y:-1, p: rec?rec.p:-1, keys: Object.keys(o).length};
      })()`);
      rec('S4', '滚动停止后写入 localStorage（aihot_readpos_v1）',
        s.saved === true && s.y > 300 && s.p > 0.2, JSON.stringify(s));
    }

    // ── S5 reload 后胶囊自动出现（不自动跳转） ──
    await J(page, `(function(){ location.reload(); return 1 })()`);
    await wait(3000);
    {
      const s = await J(page, `(async function(){
        var t0=Date.now();
        while(Date.now()-t0<8000){
          var c=document.getElementById('v2-resume');
          if(c && !c.hidden) break;
          await new Promise(function(r){setTimeout(r,300)});
        }
        var chip=document.getElementById('v2-resume');
        var cs=chip?getComputedStyle(chip):null;
        return {
          hasChip: !!chip,
          hidden: chip?chip.hidden:null,
          display: cs?cs.display:'',
          scrollY: Math.round(window.pageYOffset||0),
          text: chip?chip.textContent.replace(/\s+/g,' ').trim():''
        };
      })()`);
      rec('S5', 'reload 后显示「继续阅读」胶囊且停在顶部（不自动跳转）',
        s.hasChip === true && s.hidden === false && s.display !== 'none' && s.scrollY < 100,
        JSON.stringify(s));
    }

    // ── S6 点击胶囊：滚回上次位置 + 自我隐藏 + 记录清除 ──
    {
      const s = await J(page, `(async function(){
        var chip=document.getElementById('v2-resume');
        var before=Math.round(window.pageYOffset||0);
        var saved={}; try{saved=JSON.parse(localStorage.getItem('aihot_readpos_v1')||'{}')||{}}catch(e){}
        var target=saved[location.pathname]?saved[location.pathname].y:-1;
        if(chip) chip.click();
        await new Promise(function(r){setTimeout(r,1800)});
        var after=Math.round(window.pageYOffset||0);
        var left={}; try{left=JSON.parse(localStorage.getItem('aihot_readpos_v1')||'{}')||{}}catch(e){}
        return {
          before: before, after: after, target: target,
          chipHidden: document.getElementById('v2-resume')?document.getElementById('v2-resume').hidden:null,
          stillSaved: !!left[location.pathname],
          near: target>0 ? Math.abs(after-target) < 400 : false
        };
      })()`);
      rec('S6', '点击胶囊：瞬跳到上次位置 + 胶囊隐藏 + 记录保留（可反复使用）',
        s.near === true && s.chipHidden === true && s.stillSaved === true,
        JSON.stringify(s));
    }

    // ── S7 与既有 FAB 不冲突 ──
    {
      const s = await J(page, `(function(){
        var fab=document.querySelector('#v2-style-fab')||document.querySelector('.v2-style-fab');
        var home=document.getElementById('v2-home-fab');
        var bar=document.getElementById('v2-progress');
        var cb=fab?fab.getBoundingClientRect():null;
        var bb=bar?bar.getBoundingClientRect():null;
        return {
          fab: !!fab, home: !!home,
          fabVisible: cb? (cb.width>0 && cb.height>0):false,
          fabZ: fab?getComputedStyle(fab).zIndex:'',
          barZ: bar?getComputedStyle(bar).zIndex:'',
          overlap: (cb && bb)? !(bb.bottom<=cb.top||bb.top>=cb.bottom||bb.right<=cb.left||bb.left>=cb.right) : null
        };
      })()`);
      rec('S7', '与既有 FAB 不冲突：style/home FAB 仍可见、进度条不与其重叠',
        s.fab === true && s.home === true && s.fabVisible === true && s.overlap === false,
        JSON.stringify(s));
    }

    // ── S8 430px 移动端 ──
    {
      await page.cdp('Emulation.setDeviceMetricsOverride', {
        width: 430, height: 932, deviceScaleFactor: 3, mobile: true,
      });
      await J(page, `(function(){ location.reload(); return 1 })()`);
      await wait(2600);
      await J(page, `(async function(){
        var t0=Date.now();
        while(Date.now()-t0<8000){
          var c=document.getElementById('v2-resume');
          if(c && !c.hidden) break;
          await new Promise(function(r){setTimeout(r,300)});
        }
        return 1;
      })()`);
      await wait(300);
      const s = await J(page, `(function(){
        var bar=document.getElementById('v2-progress');
        var chip=document.getElementById('v2-resume');
        var bw=bar?bar.getBoundingClientRect():null;
        var cw=chip?chip.getBoundingClientRect():null;
        var docOverflow=(document.documentElement.scrollWidth-document.documentElement.clientWidth);
        return {
          barW: bw?Math.round(bw.width):-1, clientW: document.documentElement.clientWidth,
          docOverflow: docOverflow,
          chipW: cw?Math.round(cw.width):-1, chipH: cw?Math.round(cw.height):-1,
          chipTxtDisplay: chip&&chip.querySelector('.v2-resume-t')?getComputedStyle(chip.querySelector('.v2-resume-t')).display:''
        };
      })()`);
      rec('S8', '430px：进度条满宽无溢出、胶囊 44×44（文字收起）',
        s.barW === s.clientW && s.docOverflow <= 0 && s.chipW >= 44 && s.chipH >= 44,
        JSON.stringify(s));
    }

    const pass = results.filter((r) => r.pass).length;
    const out = { ts: new Date().toISOString(), pass, total: results.length, results };
    require('fs').writeFileSync(__dirname + '/verify_f2_report.json', JSON.stringify(out, null, 2));
    console.log('VERIFY-F2 TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
  } catch (e) {
    console.log('EXCEPTION: ' + (e && e.stack || e));
  } finally {
    try { await chrome.close(); } catch (e2) {}
  }
})();
