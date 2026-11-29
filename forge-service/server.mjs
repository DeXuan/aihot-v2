/**
 * FORGE · 本地服务
 *
 * 三件事：
 *   1. 静态服务（开发用 src/，生产用 dist/）
 *   2. /api/llm —— 转发到本机模型网关。浏览器直连网关没有 CORS 头，必须由服务端转发。
 *   3. /api/workspace —— 工具库持久化到磁盘文件。文件是权威源：可备份、可 git、可手改。
 *
 * 零外部依赖。默认只监听回环地址，不对外暴露。
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.env.PORT || 8099);
const HOST = process.env.HOST || '127.0.0.1';
const DATA_DIR = process.env.FORGE_DATA || path.join(ROOT, 'data');
const LLM_UPSTREAM = process.env.FORGE_LLM || 'http://127.0.0.1:3066';
const LLM_TOKEN = process.env.FORGE_LLM_TOKEN || '';
if (!LLM_TOKEN) {
  console.error('[forge] FORGE_LLM_TOKEN is required (see forge-service/.env.example)');
  process.exit(1);
}
const SERVE_DIST = fs.existsSync(path.join(ROOT, 'dist', 'forge.html')) && process.env.FORGE_DEV !== '1';

// /api/models 的进程内缓存（60s）；实测网关尾延迟到 30s，不能每开一次设置就等一次
let modelsCache = { at: 0, body: null };

fs.mkdirSync(path.join(DATA_DIR, 'tools'), { recursive: true });

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.woff2': 'font/woff2',
  '.txt': 'text/plain; charset=utf-8',
};

// 页面级 CSP。connect-src 'self' 是关键：即使工具代码逃回宿主，
// 也无法把用户数据发到这台机器以外。
const CSP = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  // data: 是内嵌字体（theme.css 里的 MiSans 子集以 base64 进页面），
  // 不是外链：页面依然发不出任何网络请求。
  "font-src 'self' data:",
  "connect-src 'self'",
  "worker-src 'self' blob:",
  "form-action 'none'",
  "base-uri 'none'",
  "object-src 'none'",
].join('; ');

function send(res, code, body, headers = {}) {
  const h = Object.assign({ 'cache-control': 'no-store' }, headers);
  if (typeof body === 'string' || Buffer.isBuffer(body)) {
    h['content-type'] = h['content-type'] || 'text/plain; charset=utf-8';
    res.writeHead(code, h);
    res.end(body);
  } else {
    h['content-type'] = 'application/json; charset=utf-8';
    res.writeHead(code, h);
    res.end(JSON.stringify(body));
  }
}

function readBody(req, limit = 8 * 1024 * 1024) {
  return new Promise((resolve, reject) => {
    let n = 0;
    const chunks = [];
    req.on('data', (c) => {
      n += c.length;
      if (n > limit) {
        reject(new Error('请求体过大'));
        req.destroy();
        return;
      }
      chunks.push(c);
    });
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

function safeId(id) {
  return /^[A-Za-z0-9_-]{1,64}$/.test(id) ? id : null;
}

function toolPath(id) {
  return path.join(DATA_DIR, 'tools', id + '.json');
}

/* ───────────────────────── 路由 ───────────────────────── */

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  const p = url.pathname;

  try {
    if (p === '/api/health') {
      return send(res, 200, { forge: true, version: '1.0.0', data: DATA_DIR, upstream: LLM_UPSTREAM, mode: SERVE_DIST ? 'dist' : 'dev' });
    }

    /* 模型代理：解 CORS，并把令牌留在服务端 */
    if (p === '/api/llm' && req.method === 'POST') {
      const body = await readBody(req);
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 240000);
      try {
        let upstream = await fetch(LLM_UPSTREAM + '/v1/chat/completions', {
          method: 'POST',
          headers: { 'content-type': 'application/json', authorization: 'Bearer ' + LLM_TOKEN },
          body: body,
          signal: ctrl.signal,
        });
        let text = await upstream.text();
        // 有些网关不认 response_format，静默降级重试一次
        if (!upstream.ok && /response_format|json_object/i.test(text)) {
          const retryBody = JSON.parse(body);
          delete retryBody.response_format;
          upstream = await fetch(LLM_UPSTREAM + '/v1/chat/completions', {
            method: 'POST',
            headers: { 'content-type': 'application/json', authorization: 'Bearer ' + LLM_TOKEN },
            body: JSON.stringify(retryBody),
            signal: ctrl.signal,
          });
          text = await upstream.text();
        }
        return send(res, upstream.status, text, { 'content-type': 'application/json; charset=utf-8' });
      } finally {
        clearTimeout(timer);
      }
    }

    if (p === '/api/models' && req.method === 'GET') {
      // 网关 /v1/models 尾延迟实测可达 30s（291 个模型、130KB）。
      // 缓存放服务端：60 秒内直接回缓存；过期后拉新，拉失败或超时就用旧值兜底——
      // 前端设置弹窗打开就能立刻有东西可选，而不是盯着"正在读取…"。
      const now = Date.now();
      if (modelsCache.body && now - modelsCache.at < 60000) {
        return send(res, 200, modelsCache.body, { 'content-type': 'application/json; charset=utf-8', 'x-models-cache': 'hit' });
      }
      let got = null;
      try {
        const ctrl = new AbortController();
        const t = setTimeout(() => ctrl.abort(), 12000);
        try {
          const r = await fetch(LLM_UPSTREAM + '/v1/models', { headers: { authorization: 'Bearer ' + LLM_TOKEN }, signal: ctrl.signal });
          if (r.ok) got = await r.text();
        } finally {
          clearTimeout(t);
        }
      } catch (e) {
        /* 上游慢/挂：下面用旧缓存兜底 */
      }
      if (got) {
        modelsCache = { at: now, body: got };
        return send(res, 200, got, { 'content-type': 'application/json; charset=utf-8', 'x-models-cache': 'miss' });
      }
      if (modelsCache.body) {
        return send(res, 200, modelsCache.body, { 'content-type': 'application/json; charset=utf-8', 'x-models-cache': 'stale' });
      }
      return send(res, 502, { error: 'models upstream unavailable' });
    }

    /* 工作区 */
    if (p === '/api/workspace' && req.method === 'GET') {
      const dir = path.join(DATA_DIR, 'tools');
      const files = fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => f.endsWith('.json')) : [];
      const tools = [];
      for (const f of files) {
        try {
          tools.push(JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')));
        } catch (e) {
          /* 单个坏文件不应拖垮整个库 */
        }
      }
      tools.sort((a, b) => String(a.createdAt).localeCompare(String(b.createdAt)));
      return send(res, 200, { tools: tools });
    }

    const mTool = p.match(/^\/api\/tools\/([^/]+)$/);
    if (mTool) {
      const id = safeId(mTool[1]);
      if (!id) return send(res, 400, { error: 'bad id' });
      if (req.method === 'PUT') {
        const body = JSON.parse(await readBody(req));
        const existing = fs.existsSync(toolPath(id)) ? JSON.parse(fs.readFileSync(toolPath(id), 'utf8')) : null;
        // 状态以磁盘上更新的那份为准，避免旧标签页把新数据盖掉
        const merged = Object.assign(existing || {}, body);
        if (existing && existing.updatedAt && body.updatedAt && existing.updatedAt > body.updatedAt) {
          merged.state = existing.state;
        }
        fs.writeFileSync(toolPath(id), JSON.stringify(merged, null, 1));
        return send(res, 200, { ok: true });
      }
      if (req.method === 'DELETE') {
        if (fs.existsSync(toolPath(id))) fs.unlinkSync(toolPath(id));
        return send(res, 200, { ok: true });
      }
      if (req.method === 'GET') {
        if (!fs.existsSync(toolPath(id))) return send(res, 404, { error: 'not found' });
        return send(res, 200, fs.readFileSync(toolPath(id), 'utf8'), { 'content-type': 'application/json; charset=utf-8' });
      }
    }

    const mState = p.match(/^\/api\/tools\/([^/]+)\/state$/);
    if (mState && req.method === 'PUT') {
      const id = safeId(mState[1]);
      if (!id) return send(res, 400, { error: 'bad id' });
      const body = JSON.parse(await readBody(req));
      const file = toolPath(id);
      if (fs.existsSync(file)) {
        const t = JSON.parse(fs.readFileSync(file, 'utf8'));
        t.state = body.state;
        t.updatedAt = new Date().toISOString();
        fs.writeFileSync(file, JSON.stringify(t));
      }
      return send(res, 200, { ok: true });
    }

    /* 静态资源 */
    if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, { error: 'method not allowed' });

    let rel = p === '/' ? '/index.html' : p;
    if (SERVE_DIST) {
      // 生产：所有路径都交给单文件
      rel = '/forge.html';
    }
    const base = SERVE_DIST ? path.join(ROOT, 'dist') : path.join(ROOT, 'src');
    const file = path.normalize(path.join(base, rel));
    if (!file.startsWith(base)) return send(res, 403, 'forbidden');
    if (!fs.existsSync(file) || fs.statSync(file).isDirectory()) return send(res, 404, 'not found');
    const ext = path.extname(file);
    const headers = { 'content-type': MIME[ext] || 'application/octet-stream' };
    if (ext === '.html') headers['content-security-policy'] = CSP;
    return send(res, 200, fs.readFileSync(file), headers);
  } catch (e) {
    return send(res, 500, { error: e.message });
  }
});

server.listen(PORT, HOST, () => {
  const addr = `http://${HOST}:${PORT}`;
  console.log(`FORGE · 铸  →  ${addr}`);
  console.log(`  模式    ${SERVE_DIST ? 'dist 单文件（生产）' : 'src 模块（开发）'}`);
  console.log(`  数据    ${DATA_DIR}`);
  console.log(`  模型    ${LLM_UPSTREAM}`);
});

/* /api/models 缓存预热：启动拉一次，之后每 55s 链式续拉（<60s 的 TTL，命中永远新鲜）。
   失败不中断——下一轮还会再试，期间请求走 stale 兜底。 */
async function refreshModelsCache() {
  try {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 20000);
    try {
      const r = await fetch(LLM_UPSTREAM + '/v1/models', { headers: { authorization: 'Bearer ' + LLM_TOKEN }, signal: ctrl.signal });
      if (r.ok) modelsCache = { at: Date.now(), body: await r.text() };
    } finally {
      clearTimeout(t);
    }
  } catch (e) {
    console.log('models cache refresh failed: ' + e.message);
  }
  setTimeout(refreshModelsCache, 55000);
}
setTimeout(refreshModelsCache, 1000);
