/**
 * cdp_util.js — 零第三方依赖的 Chrome DevTools Protocol 工具库
 *
 * 背景：本机未安装 playwright / puppeteer，且 winax / CDP 直连 sandbox 方案不可用。
 * 直接复用本机 Chrome + Node 22 内置全局 WebSocket 走 CDP，避免安装依赖。
 *
 * 用法：
 *   const c = require('./cdp_util');
 *   const chrome = await c.launchChrome({ port: 9410, profile: '.../_chrome_t' });
 *   const page = await c.newPage(chrome.port, url, { width: 1440, height: 900 });
 *   const v = await page.eval('1+1');
 *   await chrome.close();
 */
const { spawn } = require('child_process');
const http = require('http');
const fs = require('fs');
const path = require('path');

const CHROME = process.env.CHROME_BIN
  || 'C:/Program Files/Google/Chrome/Application/chrome.exe';

/** Node 22 起提供全局 WebSocket；低版本回退到 ws 模块 */
function WS() {
  if (typeof globalThis.WebSocket === 'function') return globalThis.WebSocket;
  try { return require('ws'); } catch (e) {
    throw new Error('需要 Node>=22 的全局 WebSocket，或安装 ws 模块');
  }
}

function httpReq(url, method = 'GET') {
  return new Promise((res, rej) => {
    const u = new URL(url);
    const r = http.request({
      hostname: u.hostname, port: u.port, path: u.pathname + u.search,
      method, headers: { Accept: 'application/json' },
    }, (x) => {
      let d = '';
      x.on('data', (c) => (d += c));
      x.on('end', () => { try { res(JSON.parse(d)); } catch (e) { rej(new Error('bad json: ' + d.slice(0, 120))); } });
    });
    r.on('error', rej);
    r.setTimeout(15000, () => { r.destroy(new Error('http timeout ' + url)); });
    r.end();
  });
}

function httpJson(url) { return httpReq(url, 'GET'); }

async function openTarget(port, url) {
  // 直接复用启动时的首个 page 标签：/json/new 在不同 Chrome 版本要求 PUT/POST，兼容性差
  const list = await httpJson('http://127.0.0.1:' + port + '/json/list');
  const t = (list || []).find((x) => x.type === 'page');
  if (!t) throw new Error('无可用 page 标签');
  if (url) t.__nav = url;
  return t;
}

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

/** 启动 Chrome（headless + 远程调试端口）。返回句柄含 port 与 close() */
async function launchChrome(opts = {}) {
  const port = opts.port || 9410;
  const profile = opts.profile || path.join(__dirname, '_chrome_profile');
  fs.mkdirSync(profile, { recursive: true });
  const args = [
    '--headless=new',
    '--disable-gpu',
    '--no-first-run',
    '--no-default-browser-check',
    '--disable-extensions',
    '--hide-scrollbars',
    '--mute-audio',
    '--no-proxy-server',           // 绕开本机 HTTP_PROXY=127.0.0.1:29244（会把请求劫持成 502）
    '--proxy-bypass-list=*',
    '--ignore-certificate-errors', // 站点为自签证书
    '--allow-running-insecure-content',
    '--no-sandbox',                // Linux 服务器（systemd/root）必需
    '--disable-dev-shm-usage',     // 容器/服务器常见 /dev/shm 太小
    '--remote-debugging-port=' + port,
    '--user-data-dir=' + profile,
    'about:blank',
  ];
  // #460-2b（2026-10-18）：detached:true 让 Chrome 成为独立进程组组长，
  // 配合 _killChrome 的 process.kill(-pid) 实现整组击杀（zygote/renderer 不漏杀）。
  // unref() 避免 Node 因等待 detached 子进程而挂起。
  const child = spawn(CHROME, args, { stdio: 'ignore', detached: true });
  child.unref();

  /* ── 进程退出兜底（_CDP_LEAK_GUARD）─────────────────────────────────
     问题：QA 脚本抛异常时会 process.exit(2)，来不及调用 chrome.close()，
     Chrome 变成孤儿进程常驻。实测累积 27 个僵尸进程后，后续 QA 出现
     flaky 失败（C5 按钮挂载数恒为 0），清理后即恢复正常。
     方案：注册退出钩子，任何退出路径都确保 kill 掉 Chrome。 */
  let _cdpClosed = false;
  const _killChrome = () => {
    if (_cdpClosed) return;
    _cdpClosed = true;
    /* #460-2b：先杀整个进程组（-pid = 组长所在组），zygote/renderer 一并收；
       进程组不存在时（异常路径）回退直接 kill。 */
    try { process.kill(-child.pid, 'SIGKILL'); }
    catch (e) { try { child.kill('SIGKILL'); } catch (e2) { /* already gone */ } }
    /* #460-2（2026-10-18）：退出兜底同步清理 profile 目录，根治 QA profile 泄漏。
       process.on('exit') 钩子只允许同步操作 → 必须用 fs.rmSync（async 版无效）。
       并行误用同一固定 profile 本就会被 Chrome SingletonLock 拒绝，删除无副作用。 */
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) { /* best effort */ }
  };
  process.on('exit', _killChrome);
  process.on('SIGINT', () => { _killChrome(); process.exit(130); });
  process.on('SIGTERM', () => { _killChrome(); process.exit(143); });
  process.on('uncaughtException', (e) => {
    _killChrome();
    console.error('uncaughtException:', e && e.stack || e);
    process.exit(1);
  });
  process.on('unhandledRejection', (e) => {
    _killChrome();
    console.error('unhandledRejection:', e && e.stack || e);
    process.exit(1);
  });

  // 等待调试端口就绪
  let ok = false;
  for (let i = 0; i < 60; i++) {
    try { const v = await httpJson('http://127.0.0.1:' + port + '/json/version'); if (v && v.webSocketDebuggerUrl) { ok = true; break; } }
    catch (e) { /* not ready */ }
    await wait(300);
  }
  if (!ok) { _killChrome(); throw new Error('Chrome 调试端口未就绪: ' + port); }
  const _rmProfile = () => {
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) { /* best effort */ }
  };
  return {
    port, child,
    // #460-2b：kill 整组后等待 500ms 让孙进程死透，再二次清理 profile——
    // 只靠 _killChrome 里的同步 rmSync 存在竞态（孤儿 renderer 删后重建目录）。
    async close() { _killChrome(); await wait(500); _rmProfile(); },
  };
}

/** 连接一个标签页，返回带 eval/click/screenshot/collect 的 page 对象 */
async function attach(port, target, opts = {}) {
  const WSImpl = WS();
  const ws = new WSImpl(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('ws connect fail')); });

  let seq = 0;
  const pending = new Map();
  const events = [];
  ws.addEventListener('message', (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.id && pending.has(msg.id)) {
      const p = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? p.rej(new Error(msg.error.message || JSON.stringify(msg.error))) : p.res(msg.result);
    } else if (msg.method) {
      events.push(msg);
    }
  });

  function cdp(method, params = {}) {
    const id = ++seq;
    return new Promise((res, rej) => {
      pending.set(id, { res, rej });
      ws.send(JSON.stringify({ id, method, params }));
      setTimeout(() => { if (pending.has(id)) { pending.delete(id); rej(new Error('cdp timeout ' + method)); } }, 30000);
    });
  }

  const consoleErrors = [];
  const pageErrors = [];
  const failedReqs = [];
  const requests = [];

  await cdp('Page.enable');
  await cdp('Runtime.enable');
  await cdp('Network.enable');
  await cdp('Log.enable');

  // 注入 window.open 记录钩子：真实弹窗在 headless 下不可观测
  await cdp('Page.addScriptToEvaluateOnNewDocument', {
    source: `(function(){
      window.__opened = [];
      var _open = window.open;
      window.open = function(u, t, f){ try{ window.__opened.push({url:String(u), target:String(t||''), features:String(f||'')}); }catch(e){} return null; };
      window.__errs = [];
      window.addEventListener('error', function(e){ try{ window.__errs.push(String(e.message)); }catch(x){} });
      window.addEventListener('unhandledrejection', function(e){ try{ window.__errs.push('unhandledrejection: '+String(e.reason)); }catch(x){} });
    })();`,
  });

  const page = {
    port, target, cdp, events, consoleErrors, pageErrors, failedReqs, requests,
    async eval(expr) {
      const r = await cdp('Runtime.evaluate', {
        expression: expr, returnByValue: true, awaitPromise: true, userGesture: true,
      });
      if (r.exceptionDetails) {
        return { __exc: (r.exceptionDetails.exception && r.exceptionDetails.exception.description)
          || r.exceptionDetails.text || 'exception' };
      }
      return r.result ? r.result.value : undefined;
    },
    async goto(url, settleMs = 2500) {
      await cdp('Page.navigate', { url });
      await wait(settleMs);
    },
    async setViewport(width, height, dsf = 1, mobile = false) {
      await cdp('Emulation.setDeviceMetricsOverride', {
        width, height, deviceScaleFactor: dsf, mobile,
      });
      // CDP 要求 maxTouchPoints ∈ [1,16]，关闭时传 0 会报 "Touch points must be between 1 and 16"
      await cdp('Emulation.setTouchEmulationEnabled', { enabled: mobile, maxTouchPoints: mobile ? 5 : 1 });
    },
    /** 截图。默认只截视口 —— headless 下 captureBeyondViewport 在
     *  高 deviceScaleFactor + 长页面上极易超时挂住整条用例。 */
    async screenshot(file, opts = {}) {
      try {
        const params = { format: 'png', optimizeForSpeed: true };
        if (opts.full) params.captureBeyondViewport = true;
        const r = await Promise.race([
          cdp('Page.captureScreenshot', params),
          new Promise((_, rj) => setTimeout(() => rj(new Error('screenshot timeout')), 20000)),
        ]);
        fs.mkdirSync(path.dirname(file), { recursive: true });
        fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
        return file;
      } catch (e) {
        console.warn('    [warn] 截图失败: ' + file + ' — ' + e.message);
        return null;
      }
    },
    /** 提取本页累计的错误信号 */
    harvest() {
      for (const m of events) {
        if (m.method === 'Runtime.exceptionThrown') {
          const d = m.params.exceptionDetails || {};
          pageErrors.push(((d.exception && d.exception.description) || d.text || '').split('\n')[0].slice(0, 300));
        } else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') {
          const t = (m.params.args || []).map((a) => a.value !== undefined ? String(a.value)
            : (a.description || a.type)).join(' ');
          consoleErrors.push(t.slice(0, 300));
        } else if (m.method === 'Network.loadingFailed') {
          failedReqs.push({ type: m.params.type, text: m.params.errorText });
        } else if (m.method === 'Network.responseReceived') {
          const r = m.params.response;
          requests.push({ url: r.url, status: r.status, type: m.params.type });
        }
      }
      events.length = 0;
      return { consoleErrors, pageErrors, failedReqs, requests };
    },
    async close() {
      try { ws.close(); } catch (e) {}
      try { await httpJson('http://127.0.0.1:' + port + '/json/close/' + target.id); } catch (e) {}
    },
  };
  return page;
}

/** 一步到位：启动 chrome + 开页 + 设视口 */
async function open(url, opts = {}) {
  const chrome = await launchChrome(opts);
  const t = await openTarget(chrome.port, 'about:blank');
  const page = await attach(chrome.port, t, opts);
  if (opts.viewport) {
    await page.setViewport(opts.viewport.width, opts.viewport.height,
      opts.viewport.dsf || 1, !!opts.viewport.mobile);
  }
  if (url) await page.goto(url, opts.settleMs || 2500);
  return { chrome, page };
}

module.exports = { launchChrome, openTarget, attach, open, wait, httpJson, CHROME };

if (require.main === module) {
  console.log('cdp_util.js — 库文件，不直接运行。NODE_VERSION=' + process.version
    + '  全局WebSocket=' + (typeof globalThis.WebSocket === 'function'));
}
