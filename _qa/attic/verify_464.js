// verify_464.js — #464 P1-A 搜索索引就绪窗口验证
//
// 场景（全部冷态：新 profile、无索引缓存，模拟首访用户）：
//   1. 打开面板即输入 → 不再返空：要么出现「索引加载中」spinner/提示，
//      要么索引就绪后自动出结果（队列化查询）
//   2. aria-busy 状态流转：打开时 panel aria-busy=true（未就绪）→ 就绪后 false
//   3. 就绪后正常搜索出结果、空态、清空
//   4. 输入「加载中」后 12s 内必出结果（队列化查询生效）
//
// 判定：全部 PASS = 修复闭环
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
    port: 9560 + (process.pid % 90),
    profile: __dirname + '/_chrome_v464_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 4000,
  });

  try {
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });

    // 等页面主内容渲染（不触发搜索索引预取——冷态）
    await page.eval(`(async function(){
      var t0=Date.now();
      while(Date.now()-t0<12000){
        if(document.querySelectorAll('.v2-card').length>0) break;
        await new Promise(r=>setTimeout(r,300));
      }
    })()`);
    await wait(400);

    // ── S1 打开即输入（冷态 + 慢网限速：恒定复现 loading 态） ──
    {
      // 限速：800ms 延迟 + 磁盘级下行，确保索引 364KB 加载期间可观测 loading UI
      await page.cdp('Network.emulateNetworkConditions', {
        offline: false, latency: 800,
        downloadThroughput: 300 * 1024, uploadThroughput: 150 * 1024,
      });
      // 强制冷态：清空缓存后重载
      await page.cdp('Network.clearBrowserCache', {});
      await page.goto(BASE, 5000);
      await page.eval(`(async function(){
        var t0=Date.now();
        while(Date.now()-t0<12000){
          if(document.querySelectorAll('.v2-card').length>0) break;
          await new Promise(r=>setTimeout(r,300));
        }
      })()`);
      await wait(300);

      const d = await J(page, `(async function(){
        var out={};
        var btn=document.querySelector('.v2-search-btn');
        var panel=document.querySelector('.v2-search-panel');
        var input=document.querySelector('.v2-search-panel input');
        out.hasBtn=!!btn; out.hasPanel=!!panel; out.hasInput=!!input;
        // 打开面板（慢网 → 未就绪）
        btn.click();
        await new Promise(r=>setTimeout(r,150));
        out.busyOnOpen=panel.getAttribute('aria-busy');           // 期望 "true"（未就绪）
        out.placeholderOnOpen=input.placeholder;                    // 期望「索引加载中…」
        // 立即输入（不等索引）
        input.value='AI 新闻';
        input.dispatchEvent(new Event('input',{bubbles:true}));
        await new Promise(r=>setTimeout(r,300));
        out.tipDuringLoading=(document.querySelector('.v2-search-panel .v2-search-tip')||{}).textContent||'';
        out.hasSpinner=!!document.querySelector('.v2-search-panel .v2-search-spin');
        out.busyDuringLoad=panel.getAttribute('aria-busy');        // 期望 "true"
        out.loadingUI=out.hasSpinner===true || /索引加载中/.test(out.tipDuringLoading||'');
        return out;
      })()`);
      rec('S1a', '慢网冷态打开：busy=true + 加载提示/spinner 可观测',
        d && d.hasBtn && d.hasPanel && d.hasInput &&
          d.busyOnOpen === 'true' &&
          (/索引加载中/.test(d.placeholderOnOpen||'')) &&
          d.loadingUI === true && d.busyDuringLoad === 'true',
        JSON.stringify(d || {}).slice(0, 300));

      // 恢复网络，等队列化查询自动出结果
      await page.cdp('Network.emulateNetworkConditions', {
        offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1,
      });
      const d2 = await J(page, `(async function(){
        var out={};
        var panel=document.querySelector('.v2-search-panel');
        var t0=Date.now(), hits=0;
        while(Date.now()-t0<15000){
          hits=document.querySelectorAll('.v2-search-panel .v2-search-item').length;
          if(hits>0) break;
          await new Promise(r=>setTimeout(r,300));
        }
        out.hitsAfterReady=hits;
        out.busyAfterReady=panel.getAttribute('aria-busy');        // 期望 "false"
        out.waitMs=Date.now()-t0;
        return out;
      })()`);
      rec('S1b', '队列化查询：恢复网络后自动出结果、busy 归位',
        d2 && d2.hitsAfterReady > 0 && d2.busyAfterReady === 'false',
        JSON.stringify(d2 || {}).slice(0, 200));
    }

    // ── S2 就绪后正常搜索：命中/空态/清空 ──
    {
      const d = await J(page, `(async function(){
        var out={};
        var input=document.querySelector('.v2-search-panel input');
        // 命中
        input.value='AI 新闻';
        input.dispatchEvent(new Event('input',{bubbles:true}));
        await new Promise(r=>setTimeout(r,600));
        out.hits=document.querySelectorAll('.v2-search-panel .v2-search-item').length;
        out.tip=(document.querySelector('.v2-search-panel .v2-search-tip')||{}).textContent||'';
        // 空态
        input.value='zzz不存在的词zzz';
        input.dispatchEvent(new Event('input',{bubbles:true}));
        await new Promise(r=>setTimeout(r,600));
        out.emptyItems=document.querySelectorAll('.v2-search-panel .v2-search-item').length;
        out.empty=(document.querySelector('.v2-search-panel .v2-search-empty')||{}).textContent||'';
        // 清空
        input.value='';
        input.dispatchEvent(new Event('input',{bubbles:true}));
        await new Promise(r=>setTimeout(r,600));
        out.cleared=document.querySelectorAll('.v2-search-panel .v2-search-item').length;
        return out;
      })()`);
      rec('S2', '就绪后四态：命中/提示/空态/清空',
        d && d.hits > 0 && /共\s*\d+\s*条/.test(d.tip||'') && d.emptyItems === 0 &&
          /没找到/.test(d.empty||'') && d.cleared === 0,
        JSON.stringify(d || {}).slice(0, 300));
    }

    // ── S3 关闭后重开：不再冷态（索引已缓存，busy 直接 false） ──
    {
      const d = await J(page, `(async function(){
        var out={};
        var btn=document.querySelector('.v2-search-btn');
        var panel=document.querySelector('.v2-search-panel');
        document.querySelector('.v2-search-close').click();
        await new Promise(r=>setTimeout(r,120));
        out.closed=panel.hidden===true;
        btn.click();
        await new Promise(r=>setTimeout(r,120));
        out.busyReopen=panel.getAttribute('aria-busy');   // 期望 "false"（已就绪）
        out.open=!panel.hidden;
        return out;
      })()`);
      rec('S3', '重开面板：索引已就绪 → busy=false、直接可用',
        d && d.closed && d.open && d.busyReopen === 'false',
        JSON.stringify(d || {}).slice(0, 200));
    }

    const passN = results.filter((r) => r.pass).length;
    const fail = results.filter((r) => !r.pass);
    console.log('\n===== verify_464 汇总 =====  PASS ' + passN + '/' + results.length + '  FAIL ' + fail.length);
    fs.writeFileSync(__dirname + '/verify_464_report.json',
      JSON.stringify({ ts: new Date().toISOString(), pass: passN, total: results.length, results }, null, 2));
  } catch (e) {
    console.error('FATAL', e);
    try { await chrome.close(); } catch (e2) {}
    process.exit(1);
  } finally {
    try { await chrome.close(); } catch (e) {}
  }
})();

// J：页面表达式 evaluate
async function J(page, expr) {
  const r = await page.eval(expr);
  if (r && r.__exc) return { __exc: r.__exc };
  return r;
}
