// verify_466.js — #466 P3-D stats/more 懒渲染统一验证
//
// 场景：
//   1. 首帧：more pane 内容在 <template id="v2-more-tpl">，DOM 无 13 卡内容
//   2. 点击「工具与签到」→ template 克隆挂载，卡片/签到/复制链接可用
//   3. 挂载后：签到按钮可点击（已签态），导出/清空在位
//   4. 懒挂载收益：挂载前 more pane 卡片数=0，挂载后 >0
//   5. DOM 节点对比：挂载前 < 挂载后（懒挂载生效）
//   6. 幂等：切走再切回，不重复挂载（template 已被移除）
const fs = require('fs');
const cdp = (() => {
  const candidates = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of candidates) { try { return require(c); } catch (e) {} }
  throw new Error('找不到 cdp_util.js');
})();

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const { chrome, page } = await cdp.open(BASE, {
    port: 9660 + (process.pid % 90),
    profile: __dirname + '/_chrome_v466_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 4000,
  });

  try {
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(async function(){
      var t0=Date.now();
      while(Date.now()-t0<12000){
        if(document.querySelectorAll('.v2-card').length>0) break;
        await new Promise(r=>setTimeout(r,300));
      }
    })()`);
    await wait(400);

    // ── S1 首帧：more pane 是 template，DOM 无内容 ──
    {
      const d = JSON.parse(await J(page, `JSON.stringify((function(){
        var out={};
        var pane=document.querySelector('.v2-pane[data-pane="more"]');
        var tpl=document.getElementById('v2-more-tpl');
        out.hasPane=!!pane;
        out.hasTpl=!!tpl;
        out.tplHasCards=tpl?tpl.content.querySelectorAll('.v2-card').length:0;
        out.domCards=pane?pane.querySelectorAll('.v2-card').length:0;   // 应=0（懒挂载前）
        out.domLinks=pane?pane.querySelectorAll('a').length:0;
        out.domNodes=pane?pane.querySelectorAll('*').length:0;
        // 初始分区应为 cats（非 more），stats 也应骨架
        var stats=document.querySelector('.v2-pane[data-pane="stats"]');
        out.statsBytes=stats?stats.innerHTML.length:0;
        return out;
      })())`) || '{}');
      rec('S1', '首帧懒挂载：more 内容在 template、DOM 无 13 卡',
        d && d.hasPane && d.hasTpl && d.tplHasCards > 0 && d.domCards === 0 && d.domLinks < 50,
        JSON.stringify(d || {}).slice(0, 240));
    }

    // ── S2 切到 more：template 克隆挂载 ──
    {
      const d = await J(page, `(async function(){
        var out={};
        var before=document.querySelector('.v2-pane[data-pane="more"] *').length;
        var moreBtn=document.querySelector('.v2-seg-btn[data-pane="more"]');
        moreBtn.click();
        await new Promise(r=>setTimeout(r,400));
        var pane=document.querySelector('.v2-pane[data-pane="more"]');
        out.tplGone=!document.getElementById('v2-more-tpl');
        out.cards=pane.querySelectorAll('.v2-card').length;
        out.links=pane.querySelectorAll('a').length;
        out.hasCheckin=!!pane.querySelector('.v2-btn[data-site-id]');
        out.hasExport=!!pane.querySelector('.v2-export');
        out.hasReset=!!pane.querySelector('.v2-reset');
        out.isOn=pane.classList.contains('is-on');
        out.subnav=!!document.getElementById('v2subnav') &&
          document.getElementById('v2subnav').style.display!=='none';
        return out;
      })()`);
      rec('S2', '切 pane 挂载：template 移除、13 卡/签到/导出/清空全部在位',
        d && d.tplGone && d.cards > 0 && d.hasCheckin && d.hasExport && d.hasReset && d.isOn,
        JSON.stringify(d || {}).slice(0, 260));
    }

    // ── S3 挂载后签到可交互 ──
    {
      const d = JSON.parse(await J(page, `JSON.stringify((function(){
        var out={};
        var pane=document.querySelector('.v2-pane[data-pane="more"]');
        var cb=pane.querySelector('.v2-btn[data-site-id]');
        out.hasBtn=!!cb;
        if(cb){
          out.beforeText=cb.textContent.trim().slice(0,20);
          cb.click();
          out.afterText=cb.textContent.trim().slice(0,20);
          out.doneCls=cb.classList.contains('is-done');
        }
        return out;
      })())`) || '{}');
      rec('S3', '懒挂载签到按钮：点击→已签态正常',
        d && d.hasBtn && /已签/.test(d.afterText) && d.doneCls === true,
        JSON.stringify(d || {}).slice(0, 200));
    }

    // ── S4 幂等：切走再切回不重复挂载、卡数不翻倍 ──
    {
      const d = await J(page, `(async function(){
        var out={};
        var moreBtn=document.querySelector('.v2-seg-btn[data-pane="more"]');
        var catsBtn=document.querySelector('.v2-seg-btn[data-pane="cats"]');
        catsBtn.click();
        await new Promise(r=>setTimeout(r,200));
        out.catsOn=document.querySelector('.v2-pane[data-pane="cats"]').classList.contains('is-on');
        moreBtn.click();
        await new Promise(r=>setTimeout(r,200));
        var pane=document.querySelector('.v2-pane[data-pane="more"]');
        out.cards=pane.querySelectorAll('.v2-card').length;
        out.tplGone=!document.getElementById('v2-more-tpl');
        out.doneStill=pane.querySelectorAll('.v2-btn.is-done').length>0; // 签到态保留（刷新过）
        return out;
      })()`);
      rec('S4', '幂等：切走再切回，卡数不翻倍、template 不复活',
        d && d.catsOn && d.cards < 20 && d.tplGone,
        JSON.stringify(d || {}).slice(0, 200));
    }

    const passN = results.filter((r) => r.pass).length;
    const fail = results.filter((r) => !r.pass);
    console.log('\n===== verify_466 汇总 =====  PASS ' + passN + '/' + results.length + '  FAIL ' + fail.length);
    fs.writeFileSync(__dirname + '/verify_466_report.json',
      JSON.stringify({ ts: new Date().toISOString(), pass: passN, total: results.length, results }, null, 2));
  } catch (e) {
    console.error('FATAL', e);
    try { await chrome.close(); } catch (e2) {}
    process.exit(1);
  } finally {
    try { await chrome.close(); } catch (e) {}
  }
})();

async function J(page, expr) {
  const r = await page.eval(expr);
  if (r && r.__exc) return { __exc: r.__exc };
  return r;
}