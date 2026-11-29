#!/usr/bin/env node
/* 诊断 #452-#455：量化 index.html 各 pane 体积、archive 卡数、SW 状态、
 * HTTP 分块传输时间（第一块 / 总）、首屏资源水线。
 * 用法: CHROME_BIN=/usr/bin/google-chrome node _qa/cdp_util.js 模式见注释
 */
const path = require('path');
const fs = require('fs');

const CDP = require('/opt/aihot-v2/_qa/cdp_util.js');
const HOST = process.env.HOST || 'https://127.0.0.1:9006';
const CHROME_BIN = process.env.CHROME_BIN || '/usr/bin/google-chrome';

(async () => {
  let chromeH;
  try {
    const { chrome, page } = await CDP.open('about:blank', {
      port: 9419, profile: '/tmp/_diag_profile_452',
    });
    chromeH = chrome;
    // 慢网模拟？本次只做结构诊断，不压网速
    await page.cdp('Network.enable');
    await page.cdp('Page.enable');

    // 1. 直接 curl 拿 HTML 更可靠（绕过 SW/缓存），用 Node 同步抓
    const { execSync } = require('child_process');
    const html = execSync(
      `curl -s -H 'Host: 恭喜发财888.cn' -k https://127.0.0.1:9006/web/`,
      { maxBuffer: 16 * 1024 * 1024 }
    ).toString('utf8');

    const paneStarts = {};
    const paneRe = /<div class="v2-pane"[^>]*data-pane="([^"]+)"[^>]*>/g;
    let mtab = [], m;
    while ((m = paneRe.exec(html)) !== null) paneStarts[m[1]] = m.index;

    // 每个 pane 区间：从该 pane 起点到下一个 pane 起点
    const paneNames = Object.keys(paneStarts).sort((a, b) => paneStarts[a] - paneStarts[b]);
    const paneSizes = {};
    for (let i = 0; i < paneNames.length; i++) {
      const s = paneStarts[paneNames[i]];
      const e = i + 1 < paneNames.length ? paneStarts[paneNames[i + 1]] : html.length;
      paneSizes[paneNames[i]] = e - s;
    }
    console.log('=== pane 体积 (B) ===');
    console.log(JSON.stringify(paneSizes, null, 1));

    // 2. archive pane 内卡片统计
    const archS = paneStarts.archive || paneStarts['archive'];
    if (archS !== undefined) {
      const ae = paneNames.indexOf('archive') + 1 < paneNames.length
        ? paneStarts[paneNames[paneNames.indexOf('archive') + 1]] : html.length;
      const archSeg = html.slice(archS, ae);
      const cards = (archSeg.match(/<article class="v2-card"/g) || []).length;
      const folds = (archSeg.match(/class="v2-fold"/g) || []).length;
      const foldItems = (archSeg.match(/v2-fold-item/g) || []).length;
      console.log('=== archive pane ===');
      console.log({ cards, folds, foldItems, segLen: archSeg.length });
    }

    // 3. 缺 day 惩罚检查：list 视图需要 day 列，这里只记行数
    console.log('=== 总 HTML ===', html.length, 'B');

    // 4. HTTP 分块传输时间：首块(TTFB近似) vs 全量
    console.log('=== 传输时间（本地 loopback，看相对值）===');
    const timing = execSync(
      `curl -s -o /dev/null -w 'ttfb=%{time_starttransfer} total=%{time_total} size=%{size_download}' ` +
      `-H 'Host: 恭喜发财888.cn' -k https://127.0.0.1:9006/web/`,
      { encoding: 'utf8' }
    );
    console.log(timing.trim());

    // 5. SW 当前注册状态/缓存名（开一个真实页面）
    await page.goto(HOST + '/web/', { waitUntil: 'networkidle0', timeout: 30000 }).catch((e) => {
      console.log('goto warn:', e.message.split('\n')[0]);
    });
    await page.waitForTimeout(1500);
    const swState = await page.eval(`(async () => {
      try {
        const regs = await navigator.serviceWorker.getRegistrations();
        const out = [];
        for (const r of regs) {
          const k = await caches.keys();
          out.push({ scope: r.scope, active: !!r.active, caches: k });
        }
        return { regs: out, ok: true };
      } catch (e) { return { ok: false, err: String(e) }; }
    })()`);
    console.log('=== SW 状态 ===');
    console.log(JSON.stringify(swState, null, 1));

    await CDP.close(chromeH);
  } catch (e) {
    console.error('FATAL:', e);
    try { if (chromeH) await CDP.close(chromeH); } catch (_) {}
    process.exit(1);
  }
})();