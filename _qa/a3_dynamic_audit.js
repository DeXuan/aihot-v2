// a3_dynamic_audit.js — A3 动态巡检：console 错误/未捕获异常/核心交互元素/320px 横向溢出
// 复用 cdp_util.js，单 Chrome 实例逐页检查。
// 用法: CHROME_BIN=/usr/bin/google-chrome node a3_dynamic_audit.js
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '/opt/aihot-v2/_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');

const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const OUT = '/opt/aihot-v2/_qa/a3_dynamic_report.json';

// 抽样清单：覆盖全部 9 个 JSON URL 分类 + html-extra 组；每类 2-4 个代表页
const SAMPLES = [
  ['AI Agent 平台与工作台', '/web/token-dashboard.html'],
  ['自研 · AI 生成与生态沙盒', '/web/wanxiang/wanxiang.html'],
  ['自研 · AI 生成与生态沙盒', '/web/emergentia.html'],
  ['自研 · AI 生成与生态沙盒', '/web/forge/'],
  ['自研 · AI 生成与生态沙盒', '/web/loom/'],
  ['自研 · 生活事务 AI 工具', '/web/contract-review.html'],
  ['自研 · 生活事务 AI 工具', '/web/med-reminder.html'],
  ['自研 · 生活事务 AI 工具', '/web/morncard/'],
  ['量化套件 · 预测与校准', '/web/agora/'],
  ['量化套件 · 预测与校准', '/web/fate/'],
  ['量化套件 · 时间·精力·能量', '/web/chrono/'],
  ['量化套件 · 时间·精力·能量', '/web/tide/'],
  ['量化套件 · 决策·风险·AI 治理', '/web/stakes/'],
  ['量化套件 · 决策·风险·AI 治理', '/web/mandate.html'],
  ['量化套件 · 叙事·记忆·梦境', '/web/dream/'],
  ['量化套件 · 叙事·记忆·梦境', '/web/relive.html'],
  ['量化套件 · 价值观·关系·治理·习惯', '/web/game/'],
  ['量化套件 · 价值观·关系·治理·习惯', '/web/plumb/'],
  ['自研 · 运维与活动分析看板', '/web/vb-board/'],
  ['自研 · 运维与活动分析看板', '/web/server-diy/jianlou-daily.html'],
  ['html-extra (ai-apps.html 独有)', '/web/audit/'],
  ['html-extra (ai-apps.html 独有)', '/web/spectrum/'],
];

const UI_PROBE = `(function(){
  function vis(el){
    if(!el) return false;
    var cs=getComputedStyle(el);
    if(cs.display==='none'||cs.visibility==='hidden'||cs.opacity==='0') return false;
    var r=el.getBoundingClientRect();
    return r.width>0 && r.height>0;
  }
  var btns=[].filter.call(document.querySelectorAll('button,[role="button"]'),vis).length;
  var links=[].filter.call(document.querySelectorAll('a[href]'),vis).length;
  var inputs=[].filter.call(document.querySelectorAll('input:not([type=hidden]),select,textarea'),vis).length;
  var canvas=[].filter.call(document.querySelectorAll('canvas,svg'),vis).length;
  var h1=document.querySelector('h1,h2,.title,[class*="title"]');
  var de=document.documentElement, body=document.body;
  var txt=(body.innerText||'').replace(/\\s+/g,' ').trim();
  var head=[].filter.call(document.querySelectorAll('h1,h2,h3'),vis).length;
  return {
    title: document.title,
    buttons: btns, links: links, inputs: inputs, canvasSvg: canvas, heads: head,
    bodyText: txt.length,
    textSample: txt.slice(0, 120),
    docH: Math.max(body.scrollHeight, de.scrollHeight),
    ready: document.readyState,
    interactive: btns + links + inputs
  };
})()`;

const OVF_PROBE = `(function(){
  var de=document.documentElement, body=document.body;
  var vw=de.clientWidth;
  var ovf=Math.max(de.scrollWidth, body ? body.scrollWidth : 0) - vw;
  var bad=[];
  var all=document.querySelectorAll('body *');
  for(var i=0;i<all.length && bad.length<5;i++){
    var el=all[i];
    var cs=getComputedStyle(el);
    if(cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed') continue;
    var r=el.getBoundingClientRect();
    if(r.width<=0||r.height<=0) continue;
    // 排除被 overflow 裁剪容器的
    var e=el.parentElement, clipped=false;
    while(e && e!==document.body){
      var o=getComputedStyle(e).overflowX;
      if(o==='hidden'||o==='auto'||o==='scroll'){clipped=true;break;}
      e=e.parentElement;
    }
    if(clipped) continue;
    if(r.right>vw+2||r.left<-2){
      bad.push({t:el.tagName, c:String(el.className||'').slice(0,40), right:Math.round(r.right), left:Math.round(r.left)});
    }
  }
  return {vw:vw, scrollW:Math.max(de.scrollWidth, body?body.scrollWidth:0), ovf:ovf, bad:bad};
})()`;

function harvestPage(page) {
  return page.harvest();
}

function classifyStatic(counts) {
  const issues = [];
  if (!counts.title || !counts.title.trim()) issues.push('no-title');
  if (counts.interactive === 0 && counts.canvasSvg === 0) issues.push('no-interactive-ui');
  if (counts.bodyText < 30) issues.push('thin-content');
  if (counts.heads === 0) issues.push('no-heading');
  return issues;
}

(async () => {
  const results = [];
  // 支持命令行指定页面（回归复验用）：node a3_dynamic_audit.js /web/xxx.html ...
  const list = process.argv.length > 2
    ? process.argv.slice(2).map((p) => ['recheck', p])
    : SAMPLES;
  let session = null;
  try {
    session = await cdp.open(ORIGIN + list[0][1], {
      port: 9427,
      profile: '/tmp/_a3dyn_' + Date.now(),
      viewport: { width: 1440, height: 900, deviceScaleFactor: 1 },
      settleMs: 1500,
    });
    const page = session.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });

    for (const [cat, p] of list) {
      const rec = { cat, path: p };
      try {
        // ── 桌面视口加载 ──
        await page.setViewport(1440, 900, 1, false);
        await page.goto(ORIGIN + p, 2800);
        await new Promise((r) => setTimeout(r, 1800));
        const h = harvestPage(page);
        rec.consoleErrors = h.consoleErrors.slice(0, 10);
        rec.pageErrors = h.pageErrors.slice(0, 10);
        rec.badRequests = h.requests
          .filter((x) => x.status >= 400)
          .map((x) => x.status + ' ' + x.url)
          .slice(0, 10);
        rec.failedNetwork = h.failedReqs.slice(0, 6).map((x) => x.type + ':' + x.text);
        rec.ui = await page.eval(UI_PROBE);
        rec.uiIssues = classifyStatic(rec.ui);

        // ── 320px 视口重新加载 ──
        await page.setViewport(320, 700, 2, true);
        await page.goto(ORIGIN + p, 2200);
        await new Promise((r) => setTimeout(r, 1200));
        rec.mobile = await page.eval(OVF_PROBE);
        const h2 = harvestPage(page);
        rec.pageErrorsMobile = h2.pageErrors.slice(0, 5);
        rec.ok = rec.uiIssues.length === 0 && rec.mobile.ovf <= 0
          && rec.pageErrors.length === 0 && rec.pageErrorsMobile.length === 0
          && (rec.badRequests.length === 0);
      } catch (e) {
        rec.ok = false;
        rec.err = String(e && e.message || e).slice(0, 200);
      }
      results.push(rec);
      const flag = rec.ok ? 'OK ' : 'BAD';
      console.log(`[${flag}] ${p} :: ui=${JSON.stringify(rec.uiIssues || [])} ovf=${(rec.mobile || {}).ovf} errs=${(rec.pageErrors || []).length}/${(rec.pageErrorsMobile || []).length} badReq=${(rec.badRequests || []).length} console=${(rec.consoleErrors || []).length} ${rec.err || ''}`);
    }
  } catch (e) {
    console.log('FATAL', e && e.stack || e);
  } finally {
    if (session) { try { await session.chrome.close(); } catch (e2) {} }
  }
  fs.writeFileSync(OUT, JSON.stringify({ ts: '2026-11-29', samples: results }, null, 1));
  console.log('report ->', OUT);
  const ok = results.filter((r) => r.ok).length;
  console.log(`DONE ${ok}/${results.length} OK`);
})();
