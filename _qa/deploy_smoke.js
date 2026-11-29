#!/usr/bin/env node
/**
 * deploy_smoke.js — 部署后轻量 smoke（R3 部署保险，RUNBOOK 7.8）
 *
 * 零依赖、无 Chrome：静态 HTTP 断言，与 _qa/qa_full_audit.js 的 K 类守卫同源同阈值。
 * 背景：2026-11-30 00:05 调度构建曾产出 cats 空壳版并上线，旧门禁未拦。
 * 本脚本是部署链上的快速止损断言（全量 QA 由 aihot-v2-qa-audit.service 照旧负责）。
 *
 * 检查项：
 *   S0     首页 HTTP 200 且正文 >10KB（防白屏/空响应）
 *   S1-K1  首页 v2-cat-sec >= 15        （cats 内容守卫，防空壳版上线）
 *   S2-K2  首页 window.AIHOT_RANK == 0  （AIHOT_RANK 内联回归守卫）
 *   S3-K3  首页 data-rank-board >= 20   （榜单预渲染守卫）
 *   S4     data/rank.json、data/stats.json、data/search-index.json 均 200 且 JSON 可解析
 *
 * 用法：
 *   node _qa/deploy_smoke.js                 # HTTP 模式（部署链 / guard 用）
 *   node _qa/deploy_smoke.js --file <path>   # 文件模式：仅对该文件跑 K 断言（演练用）
 *   node _qa/deploy_smoke.js --json <path>   # 结果 JSON 落盘（guard 会读它）
 *   AIHOT_SMOKE_BASE=... 覆盖 BASE（默认本机直连 https://127.0.0.1:9006/web/index.html，
 *   仍走 nginx，无外部 DNS 依赖，避免 DNS 抖动触发误回滚）
 *
 * 退出码：0 = 全部通过；1 = 存在失败（deploy_guard.py 据此自动回滚）
 */
'use strict';

const fs = require('fs');
const http = require('http');
const https = require('https');
const { URL } = require('url');

const BASE = process.env.AIHOT_SMOKE_BASE
  || process.env.AIHOT_BASE
  || 'https://127.0.0.1:9006/web/index.html';
const ORIGIN = BASE.replace(/\/web\/.*$/, '/web/');

// 与 qa_full_audit.js K1/K3 同源阈值（2026-11-30 固化）
const CAT_MIN = 15;      // K1: v2-cat-sec >= 15
const BOARD_MIN = 20;    // K3: data-rank-board >= 20
const DATA_PATHS = ['data/rank.json', 'data/stats.json', 'data/search-index.json'];
const REQ_TIMEOUT = 8000;

// ---- 参数 ----
let fileMode = null;
let jsonPath = null;
const argv = process.argv.slice(2);
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === '--file') fileMode = argv[++i];
  else if (argv[i] === '--json') jsonPath = argv[++i];
}

function httpReq(url, timeoutMs = REQ_TIMEOUT) {
  return new Promise((res, rej) => {
    const u = new URL(url);
    const lib = u.protocol === 'https:' ? https : http;
    const r = lib.request({
      hostname: u.hostname, port: u.port, path: u.pathname + u.search,
      method: 'GET',
      headers: { Accept: 'text/html,application/json,*/*', 'Cache-Control': 'no-cache' },
      rejectUnauthorized: false, // 本机自签证书，与 qa_full_audit.js 一致
    }, (x) => {
      let d = '';
      x.on('data', (c) => (d += c));
      x.on('end', () => res({ status: x.statusCode, body: d }));
    });
    r.on('error', rej);
    r.setTimeout(timeoutMs, () => r.destroy(new Error('timeout ' + url)));
    r.end();
  });
}

// K 类断言（与 qa_full_audit.js 850-864 行同源）
function kAsserts(body, src) {
  const catSecs = (body.match(/v2-cat-sec/g) || []).length;
  const rankBoards = (body.match(/data-rank-board/g) || []).length;
  const inlineRank = (body.match(/window\.AIHOT_RANK/g) || []).length;
  return [
    { id: 'S1-K1', name: 'cats 内容守卫（v2-cat-sec≥15，防空壳版上线）', pass: catSecs >= CAT_MIN, detail: 'catSecs=' + catSecs },
    { id: 'S2-K2', name: 'AIHOT_RANK 内联已移除（性能回归守卫）', pass: inlineRank === 0, detail: 'inlineRank=' + inlineRank },
    { id: 'S3-K3', name: '榜单预渲染守卫（data-rank-board≥20）', pass: rankBoards >= BOARD_MIN, detail: 'rankBoards=' + rankBoards },
  ];
}

(async () => {
  const t0 = Date.now();
  const results = [];

  if (fileMode) {
    // 演练模式：只对本地文件跑 K 断言（模拟 00:05 空壳版产物），不触碰网络
    let body = '';
    try { body = fs.readFileSync(fileMode, 'utf8'); }
    catch (e) {
      results.push({ id: 'S1-K1', name: '文件模式读取', pass: false, detail: String(e && e.message || e).slice(0, 120) });
    }
    if (body) results.push(...kAsserts(body, 'file:' + fileMode));
    results.push({ id: 'S0', name: '首页 HTTP 200', pass: true, detail: 'SKIPPED(file 模式)', skip: true });
    results.push({ id: 'S4', name: '数据端点 200', pass: true, detail: 'SKIPPED(file 模式)', skip: true });
  } else {
    // S0 首页
    let home = null;
    try {
      home = await httpReq(BASE);
      const bytes = (home.body || '').length;
      results.push({ id: 'S0', name: '首页 HTTP 200', pass: home.status === 200 && bytes > 10000, detail: 'status=' + home.status + ' bytes=' + bytes });
    } catch (e) {
      results.push({ id: 'S0', name: '首页 HTTP 200', pass: false, detail: String(e && e.message || e).slice(0, 120) });
    }
    results.push(...kAsserts((home && home.body) || '', 'http'));

    // S4 数据端点：200 + JSON 可解析 + 非空
    const dets = [];
    let dataOk = true;
    for (const p of DATA_PATHS) {
      let entry = p + '=';
      try {
        const r = await httpReq(ORIGIN + p);
        const bytes = (r.body || '').length;
        let jok = false;
        try { JSON.parse(r.body); jok = true; } catch (e) { /* fallthrough */ }
        entry += r.status + '/' + bytes + 'B' + (jok ? '/json-ok' : '/NOT-JSON');
        if (!(r.status === 200 && jok && bytes > 50)) dataOk = false;
      } catch (e) {
        entry += 'ERR(' + String(e && e.message || e).slice(0, 60) + ')';
        dataOk = false;
      }
      dets.push(entry);
    }
    results.push({ id: 'S4', name: '数据端点 200（rank/stats/search-index）', pass: dataOk, detail: dets.join(' ') });
  }

  const skip = results.filter((r) => r.skip).length;
  const fail = results.filter((r) => !r.pass && !r.skip).length;
  const elapsed = ((Date.now() - t0) / 1000).toFixed(2);

  console.log('[SMOKE] base=' + (fileMode ? 'file:' + fileMode : BASE) + ' ts=' + new Date().toISOString());
  for (const r of results) {
    console.log((r.skip ? 'SKIP' : r.pass ? 'PASS' : 'FAIL') + ' ' + r.id + ' ' + r.name + ' (' + r.detail + ')');
  }
  console.log('SMOKE RESULT: ' + (fail === 0 ? 'PASS' : 'FAIL') + ' total=' + results.length + ' fail=' + fail + ' skip=' + skip + ' elapsed=' + elapsed + 's');

  if (jsonPath) {
    try {
      fs.writeFileSync(jsonPath, JSON.stringify({
        ts: new Date().toISOString(), base: fileMode ? 'file:' + fileMode : BASE,
        total: results.length, fail, skip, pass: results.length - fail - skip,
        elapsed_s: Number(elapsed), results,
      }, null, 2));
    } catch (e) { console.error('[SMOKE] json write failed: ' + e.message); }
  }
  process.exit(fail === 0 ? 0 : 1);
})().catch((e) => {
  console.error('[SMOKE] fatal: ' + (e && e.message || e));
  console.log('SMOKE RESULT: FAIL total=0 fail=1 fatal');
  process.exit(1);
});
