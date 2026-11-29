#!/usr/bin/env node
/**
 * ai-fallback-proxy.mjs — 主 AI 上游失败时的本地回退代理。
 *
 * - 监听 127.0.0.1:3068（仅 nginx 内网访问）。
 * - 主上游: PRIMARY_URL（Agent2API），Authorization 由 nginx 注入后原样转发。
 * - 回退: FALLBACK_URL（9router），使用 FALLBACK_TOKEN，模型重写为 FALLBACK_MODEL。
 * - 主上游成功时不改模型；失败（网络/超时/非 2xx）才回退。
 * - 支持 SSE 流式透传；回退响应带 X-AI-Fallback: 1。
 */
import http from 'node:http';
import net from 'node:net';
import { Readable } from 'node:stream';

const PORT = Number(process.env.PORT || 3068);
const PRIMARY = (process.env.PRIMARY_URL || 'http://<YOUR_TAILSCALE_IP_B>:3067/v1').replace(/\/$/, '');
const FALLBACK = (process.env.FALLBACK_URL || 'http://127.0.0.1:20129/v1').replace(/\/$/, '');
const FALLBACK_TOKEN = process.env.FALLBACK_TOKEN || '';
const FALLBACK_MODEL = process.env.FALLBACK_MODEL || 'nice';
const PRIMARY_TIMEOUT = Number(process.env.PRIMARY_TIMEOUT_MS || 120000);
const PRIMARY_CONNECT_TIMEOUT = Number(process.env.PRIMARY_CONNECT_TIMEOUT_MS || 1500);
const P = new URL(PRIMARY);
let primaryHealth = { at: 0, ok: false };

if (!FALLBACK_TOKEN) {
  console.error('[ai-fallback] FALLBACK_TOKEN is required');
  process.exit(1);
}

const log = (...a) => console.log(new Date().toISOString(), ...a);

async function primaryReachable() {
  if (Date.now() - primaryHealth.at < 15000) return primaryHealth.ok;
  primaryHealth.ok = await new Promise((resolve) => {
    const socket = net.createConnection({ host: P.hostname, port: Number(P.port || 80) });
    const timer = setTimeout(() => { socket.destroy(); resolve(false); }, PRIMARY_CONNECT_TIMEOUT);
    socket.once('connect', () => { clearTimeout(timer); socket.destroy(); resolve(true); });
    socket.once('error', () => { clearTimeout(timer); resolve(false); });
  });
  primaryHealth.at = Date.now();
  log('primary-reachable', primaryHealth.ok);
  return primaryHealth.ok;
}

async function fetchUpstream(base, path, token, body, timeoutMs) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const headers = { 'content-type': 'application/json' };
    if (token) headers.authorization = token;
    return await fetch(base + path, { method: 'POST', headers, body, signal: ctrl.signal });
  } finally {
    clearTimeout(timer);
  }
}

async function pipe(res, upstream, fallback) {
  res.statusCode = upstream.status;
  const ct = upstream.headers.get('content-type') || 'application/json';
  res.setHeader('content-type', ct);
  res.setHeader('cache-control', 'no-cache');
  res.setHeader('x-accel-buffering', 'no');
  if (fallback) res.setHeader('x-ai-fallback', '1');
  if (upstream.body) Readable.fromWeb(upstream.body).pipe(res);
  else res.end();
}

async function handle(req, res) {
  if (req.url === '/health') {
    res.writeHead(200, { 'content-type': 'application/json' });
    return res.end(JSON.stringify({ ok: true, primary: PRIMARY, fallback: FALLBACK, model: FALLBACK_MODEL }));
  }

  const chunks = [];
  for await (const c of req) chunks.push(c);
  const raw = Buffer.concat(chunks);
  const path = req.url.replace(/^\/v1/, '') || '/';

  // 1) 主上游（先 TCP 探测，避免离线时干等；可达时给足生成时间）
  try {
    if (await primaryReachable()) {
      const primary = await fetchUpstream(PRIMARY, path, req.headers.authorization || '', raw, PRIMARY_TIMEOUT);
    if (primary.ok) {
        log('primary', req.method, path, primary.status);
        return pipe(res, primary, false);
      }
      log('primary-fail', req.method, path, primary.status);
      // 丢弃主上游错误体，避免双写
      try { await primary.arrayBuffer(); } catch (e) {}
    }
  } catch (e) {
    log('primary-error', req.method, path, e && e.name);
  }

  // 2) 回退 9router；仅 chat 请求重写 model
  let body = raw;
  if (path.includes('/chat/completions') && raw.length) {
    try {
      const j = JSON.parse(raw.toString('utf8'));
      j.model = FALLBACK_MODEL;
      body = Buffer.from(JSON.stringify(j));
    } catch (e) { /* 非 JSON 原样转发 */ }
  }
  try {
    const fb = await fetchUpstream(FALLBACK, path, 'Bearer ' + FALLBACK_TOKEN, body, 120000);
    log('fallback', req.method, path, fb.status);
    if (fb.ok) return pipe(res, fb, true);
    const text = await fb.text();
    res.writeHead(503, { 'content-type': 'application/json', 'x-ai-fallback': '1' });
    return res.end(JSON.stringify({ error: { message: 'AI 上游暂不可用', type: 'upstream_unavailable', detail: text.slice(0, 300) } }));
  } catch (e) {
    log('fallback-error', req.method, path, e && e.name);
    res.writeHead(503, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ error: { message: 'AI 上游暂不可用，请稍后重试', type: 'upstream_unavailable' } }));
  }
}

http.createServer((req, res) => {
  handle(req, res).catch((e) => {
    log('fatal', e && e.stack || e);
    if (!res.headersSent) res.writeHead(500, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ error: { message: 'proxy error' } }));
  });
}).listen(PORT, '127.0.0.1', () => log('listening', PORT, '->', PRIMARY, 'fallback', FALLBACK));