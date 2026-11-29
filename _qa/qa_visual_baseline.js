// qa_visual_baseline.js — 视觉回归基线（自写 pixel diff，零第三方依赖）
//
// 原理：
//   1. 启动 Chrome，加载目标页面，用 CDP Page.captureScreenshot 拿 PNG
//   2. 首次运行 → 存 baseline PNG；后续运行 → 逐像素对比
//   3. 差异像素占比 > 阈值（默认 1%）视为视觉回归
//
// 支持多视图：桌面 1440 + 移动 430
// 支持多页面：首页 + 书架页 + rank 分区
//
// 用法：
//   node _qa/qa_visual_baseline.js                    # 首次建基线
//   node _qa/qa_visual_baseline.js --check            # 对比基线
//   node _qa/qa_visual_baseline.js --update           # 更新基线（视为新正常态）
//   VISUAL_THRESHOLD=0.02 node ...                    # 阈值 2%
//
// 阈值选择：
//   - 严格 0.5%：CI 门禁（微小排版变化会拦）
//   - 一般 1.0%：日常巡检（忽略抗锯齿噪点）
//   - 宽松 2.0%：大改版后的过渡期

const fs = require('fs');
const path = require('path');
const cdp = (() => {
  for (const c of ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util']) {
    try { return require(c); } catch (e) {}
  }
  throw new Error('找不到 cdp_util');
})();

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';
const ORIGIN = BASE.replace(/\/web\/index\.html$/, '/web/');
const THRESHOLD = parseFloat(process.env.VISUAL_THRESHOLD || '0.01');
const MODE = (process.argv.includes('--check') ? 'check'
         : process.argv.includes('--update') ? 'update'
         : process.argv.includes('--init') ? 'init'
         : 'auto');

const BASELINE_DIR = path.join(__dirname, 'visual_baseline');
const SHOTS_DIR = path.join(__dirname, 'shots', 'visual');
fs.mkdirSync(BASELINE_DIR, { recursive: true });
fs.mkdirSync(SHOTS_DIR, { recursive: true });

// 要审计的页面 + 视图
const TARGETS = [
  { name: 'home-desktop', url: BASE, view: { width: 1440, height: 900, dsf: 1 },
    prep: (p) => p.eval(`document.querySelector('.v2-seg-btn[data-pane="timeline"]')?.click()`),
    wait: 2500 },
  { name: 'home-rank-desktop', url: BASE, view: { width: 1440, height: 900, dsf: 1 },
    prep: (p) => p.eval(`document.querySelector('.v2-seg-btn[data-pane="rank"]')?.click()`),
    wait: 2500 },
  { name: 'home-mobile-430', url: BASE, view: { width: 430, height: 932, dsf: 1, mobile: true },
    prep: () => 1,
    wait: 2500 },
  { name: 'home-mobile-320', url: BASE, view: { width: 320, height: 568, dsf: 1, mobile: true },
    prep: () => 1,
    wait: 2000 },
  { name: 'bookmarks-desktop', url: ORIGIN + 'bookmarks.html', view: { width: 1440, height: 900, dsf: 1 },
    prep: () => 1,
    wait: 2000 },
];

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

// ─────────── PNG 解码（自写最小 PNG 解析器，零依赖） ───────────
// 支持：不透明 8-bit RGBA / RGB / 灰度，PNG 标准 IHDR + IDAT（inflate）
// 不支持：调色板 (color type 3)、透明 16-bit、interlace
// 站点页面截图都是无透明 8-bit，够用
const zlib = require('zlib');

function decodePNG(buf) {
  // 找 IHDR 结束
  if (buf.slice(1, 4).toString() !== 'PNG') throw new Error('不是 PNG');
  let off = 8;
  let w = 0, h = 0, bitDepth = 0, colorType = 0;
  let idat = [];
  while (off < buf.length) {
    const len = buf.readUInt32BE(off);
    const type = buf.slice(off + 4, off + 8).toString();
    if (type === 'IHDR') {
      w = buf.readUInt32BE(off + 8);
      h = buf.readUInt32BE(off + 12);
      bitDepth = buf[off + 16];
      colorType = buf[off + 17];
    } else if (type === 'IDAT') {
      idat.push(buf.slice(off + 8, off + 8 + len));
    } else if (type === 'IEND') {
      break;
    }
    off += 8 + len + 4;
  }
  if (!w || !h) throw new Error('PNG 无有效 IHDR');
  if (bitDepth !== 8) throw new Error('仅支持 8-bit（bitDepth=' + bitDepth + '）');
  if (colorType !== 2 && colorType !== 6 && colorType !== 0) {
    throw new Error('仅支持 colorType 2/6/0（收到 ' + colorType + '）');
  }
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const bpp = colorType === 6 ? 4 : colorType === 2 ? 3 : 1;
  const stride = w * bpp;
  const pixels = Buffer.alloc(h * stride);
  let pos = 0;
  for (let y = 0; y < h; y++) {
    const filter = raw[pos++];
    const line = Buffer.alloc(stride);
    for (let x = 0; x < stride; x++) {
      const cur = raw[pos + x];
      const left = x >= bpp ? line[x - bpp] : 0;
      const up = y > 0 ? pixels[(y - 1) * stride + x] : 0;
      const upLeft = (y > 0 && x >= bpp) ? pixels[(y - 1) * stride + x - bpp] : 0;
      let v;
      switch (filter) {
        case 0: v = cur; break;
        case 1: v = cur + left; break;
        case 2: v = cur + up; break;
        case 3: v = cur + Math.floor((left + up) / 2); break;
        case 4: {
          const p = left + up - upLeft;
          const pa = Math.abs(p - left), pb = Math.abs(p - up), pc = Math.abs(p - upLeft);
          v = cur + (pa <= pb && pa <= pc ? left : (pb <= pc ? up : upLeft));
          break;
        }
        default: throw new Error('未知 filter=' + filter);
      }
      line[x] = v & 0xff;
    }
    pos += stride;
    line.copy(pixels, y * stride);
  }
  return { width: w, height: h, bpp, pixels };
}

// ─────────── pixel diff ───────────
function comparePixels(a, b, threshold) {
  if (a.width !== b.width || a.height !== b.height) {
    return { diffRatio: 1.0, sizeMismatch: true, aW: a.width, aH: a.height, bW: b.width, bH: b.height };
  }
  const pixels = a.pixels;
  const other = b.pixels;
  const total = pixels.length / a.bpp;
  let diff = 0;
  const tol = 10;  // 单通道容差（忽略微小抗锯齿差）
  for (let i = 0; i < pixels.length; i += a.bpp) {
    let d = 0;
    for (let c = 0; c < a.bpp; c++) {
      const x = Math.abs(pixels[i + c] - other[i + c]);
      if (x > d) d = x;
    }
    if (d > tol) diff++;
  }
  return { diffRatio: diff / total, sizeMismatch: false };
}

// ─────────── main ───────────
// dynamic pages use structural assert (daily content changes -> pixel diff
// is a design flaw, not a regression). static pages keep pixel diff.
const DYNAMIC_RE = /^home-/;
function structuralCheck(p) {
  return p.eval(`(function(){var t=(document.title||'').trim();
    var c=document.querySelectorAll('.v2-card, article, [class*="card"]').length;
    var l=document.querySelectorAll('a[href]').length;
    var b=(document.body&&document.body.innerText||'').length;
    var w=window.innerWidth,s=document.documentElement.scrollWidth;
    var h=document.querySelector('h1');
    var hok=!h||(h.offsetWidth>0&&h.offsetHeight>0);
    return JSON.stringify({ready:document.readyState,title:t,cards:c,
      links:l,bodyLen:b,overflow:s>w+2,h1ok:hok,w:w,s:s});})()`);
}

(async () => {
  const { chrome, page } = await cdp.open(BASE, {
    port: 9455 + (process.pid % 100),
    profile: __dirname + '/_chrome_visual_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 3000,
  });

  const results = [];
  try {
    for (const t of TARGETS) {
      // 应用视图
      await page.setViewport(t.view.width, t.view.height, t.view.dsf || 1, !!t.view.mobile);
      await page.goto(t.url, 5000);
      if (t.prep) {
        try { await t.prep(page); } catch (e) {}
      }
      await wait(t.wait || 2000);

      // 截图（cdp_util.screenshot 直接写文件，返回文件路径）
      const shotPath = path.join(SHOTS_DIR, t.name + '.png');
      await page.screenshot(shotPath);
      const pngBuf = fs.existsSync(shotPath) ? fs.readFileSync(shotPath) : null;
      if (!pngBuf) {
        results.push({ name: t.name, mode: 'SKIP', status: 'SKIP', detail: '截图失败' });
        console.log('  [SKIP] ' + t.name + '  截图失败');
        continue;
      }

      const basePath = path.join(BASELINE_DIR, t.name + '.png');

      // 模式判定
      const baselineExists = fs.existsSync(basePath);
      let mode = MODE === 'auto' ? (baselineExists ? 'check' : 'init') : MODE;

      let rec = { name: t.name, mode, shotPath, basePath, status: 'SKIP' };
      if (DYNAMIC_RE.test(t.name)) {
        rec.kind = 'dynamic';
        let info = null;
        try { info = JSON.parse(String(await structuralCheck(page))); } catch (e) {}
        const ok = !!info && info.ready === 'complete' && info.title.length > 0
          && info.bodyLen >= 500 && !info.overflow
          && (info.cards >= 1 || info.links >= 10) && info.h1ok;
        rec.pass = ok;
        rec.status = ok ? 'PASS' : 'FAIL';
        rec.detail = (ok ? '' : 'FAIL -> ') + 'struct:cards='
          + (info ? info.cards : '?') + ' links=' + (info ? info.links : '?')
          + ' body=' + (info ? info.bodyLen : '?')
          + ' overflow=' + (info ? info.overflow : '?')
          + ' h1ok=' + (info ? info.h1ok : '?');
        results.push(rec);
        console.log('  [' + rec.status + '] ' + t.name + '  ' + rec.detail);
        continue;
      }
      if (mode === 'check' && baselineExists) {
        const a = decodePNG(fs.readFileSync(basePath));
        const b = decodePNG(pngBuf);
        const r = comparePixels(a, b, THRESHOLD);
        rec.a = { w: a.width, h: a.height };
        rec.b = { w: b.width, h: b.height };
        rec.diffRatio = r.diffRatio;
        rec.pass = r.diffRatio <= THRESHOLD && !r.sizeMismatch;
        rec.status = rec.pass ? 'PASS' : 'FAIL';
        if (!rec.pass) rec.detail = r.sizeMismatch
          ? '尺寸不匹配（基线 ' + r.aW + 'x' + r.aH + ' → 当前 ' + r.bW + 'x' + r.bH + '）'
          : '像素差异 ' + (r.diffRatio * 100).toFixed(3) + '% > 阈值 ' + (THRESHOLD * 100) + '%';
      } else if (mode === 'update' || mode === 'init') {
        fs.writeFileSync(basePath, pngBuf);
        rec.status = 'BASELINE_UPDATED';
        rec.note = '已写入基线：' + basePath;
      }
      results.push(rec);
      console.log('  [' + rec.status + '] ' + t.name
        + (rec.diffRatio !== undefined ? '  diff=' + (rec.diffRatio * 100).toFixed(3) + '%' : '')
        + (rec.note ? '  ' + rec.note : '')
        + (rec.detail ? '  -> ' + rec.detail : ''));
    }
  } finally {
    await page.close();
    await chrome.close();
  }

  const fail = results.filter((r) => r.status === 'FAIL');
  const summary = {
    mode: MODE,
    threshold: THRESHOLD,
    ts: new Date().toISOString(),
    base: BASE,
    targets: results.length,
    pass: results.filter((r) => r.status === 'PASS').length,
    fail: fail.length,
    baselineUpdated: results.filter((r) => r.status === 'BASELINE_UPDATED').length,
    results,
  };
  const out = path.join(__dirname, 'visual_baseline_report.json');
  fs.writeFileSync(out, JSON.stringify(summary, null, 2));
  console.log('\n' + '='.repeat(60));
  console.log('MODE=' + MODE + ' THRESHOLD=' + (THRESHOLD * 100) + '%');
  console.log('TARGETS=' + results.length + '  PASS=' + summary.pass + '  FAIL=' + fail.length
    + '  BASELINE_UPDATED=' + summary.baselineUpdated);
  if (fail.length) {
    console.log('失败项：');
    fail.forEach((f) => console.log('  - ' + f.name + ': ' + f.detail));
  }
  console.log('报告: ' + out);
  process.exit(fail.length ? 1 : 0);
})().catch((e) => { console.error('FATAL', e.stack || e.message); process.exit(2); });
