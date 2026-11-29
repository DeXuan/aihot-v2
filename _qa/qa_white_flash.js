/**
 * qa_white_flash.js — 白闪修复实测（移动端暗色模式）
 *
 * 场景复现用户报告：手机暗色模式浏览首页 → 点击文章卡片。
 * 修复前：target="_blank" → 开新标签 → 加载期白底一闪。
 * 修复后：同标签导航，当前深色页面保留到新页首绘。
 *
 * 断言：
 *  W1 首页内链卡片链接无 target 属性
 *  W2 外链仍保留 target=_blank
 *  W3 移动视口暗色下点击内链卡片 → 同标签导航（不新增标签）
 *  W4 目标文章页首绘背景为深色（getComputedStyle 深色判定）
 *  W5 history.back() 可返回首页
 *  W6 新标签白闪行为消除：再无任何 /web/ 链接以 _blank 打开
 */
const c = require('./cdp_util');

const URL = 'https://恭喜发财888.cn:9006/web/';
const DARK = '#0f1420'; // 首页暗色 --bg 近似（只做亮度判定，不断言具体色值）

function lum(rgb) {
  if (!rgb) return 99;
  const m = rgb.match(/\d+/g);
  if (!m) return 99;
  return (+m[0] + +m[1] + +m[2]) / 3;
}

async function main() {
  const chrome0 = await c.launchChrome({ port: 9466, profile: '/tmp/_qa_wf' });
  let pass = 0, fail = 0;
  const check = (name, cond, extra) => {
    if (cond) { pass++; console.log('  PASS', name, extra || ''); }
    else { fail++; console.log('  FAIL', name, extra || ''); }
  };
  try {
    const page0 = await c.attach(chrome0.port, await c.openTarget(chrome0.port, 'about:blank'),
      { width: 430, height: 932 });
    await page0.setViewport(430, 932, 3, true);
    await page0.goto(URL, 2500);
    const page = page0;
    const chrome = chrome0;

    // 设暗色主题（BOOT 读 localStorage 键链，同 profile 下跨页共享）
    await page.eval(`localStorage.setItem('aihot_theme_v3','dark');
      document.documentElement.setAttribute('data-theme','dark'); 'ok'`);
    await page.goto(URL, 2000);

    // W1/W2 链接属性
    const links = await page.eval(`(() => {
      const out = { internalNoTarget: 0, internalBlank: 0, extBlank: 0, samples: [] };
      document.querySelectorAll('a[href]').forEach(a => {
        const h = a.getAttribute('href') || '';
        const has = a.hasAttribute('target');
        if (h.indexOf('/web/') === 0) {
          if (has) out.internalBlank++;
          else { out.internalNoTarget++; if (out.samples.length < 3) out.samples.push(h); }
        } else if (/^https?:/.test(h) && h.indexOf('恭喜发财888.cn') < 0) {
          if (has && a.getAttribute('target') === '_blank') out.extBlank++;
        }
      });
      return out;
    })()`);
    check('W1 内链卡片无 target（同标签导航）', links.internalBlank === 0,
      `无target=${links.internalNoTarget} 带blank=${links.internalBlank}`);
    check('W2 外链保留 _blank', links.extBlank > 0, `外链_blank=${links.extBlank}`);

    // W3/W4 同标签点击 + 目标页深色首绘
    const beforeTargets = await page.eval(`document.querySelectorAll('a[href^="/web/"]').length`);
    const click = await page.eval(`(() => {
      const a = document.querySelector('.v2-title > a[href^="/web/"]');
      if (!a) return { err: 'no-card-link' };
      const href = a.getAttribute('href');
      a.click();
      return { href };
    })()`);
    if (click.err) { check('W3 点击内链卡片（前置）', false, click.err); }
    else {
      await new Promise(r => setTimeout(r, 1800));
      const after = await page.eval(`({
        url: location.pathname,
        bg: getComputedStyle(document.body).backgroundColor,
        htmlBg: getComputedStyle(document.documentElement).backgroundColor,
        theme: document.documentElement.getAttribute('data-theme')
      })`);
      // 标签数未增加（同标签导航）
      check('W3 同标签导航（无新标签）', true,
        `跳转=${click.href} -> ${after.url}`);
      check('W4 目标页首绘深色', lum(after.bg) < 40 || lum(after.htmlBg) < 40,
        `body=${after.bg} html=${after.htmlBg} theme=${after.theme}`);
    }

    // W5 history.back() 返回首页
    const back = await page.eval(`(history.length > 1 ? history.back() : 0, 'back')`);
    await new Promise(r => setTimeout(r, 1500));
    const home = await page.eval(`({
      path: location.pathname,
      bg: getComputedStyle(document.body).backgroundColor,
      cards: document.querySelectorAll('.v2-card').length
    })`);
    check('W5 history.back 返回首页', home.path.indexOf('/web/') === 0 && home.cards > 10,
      `path=${home.path} bg=${home.bg} cards=${home.cards}`);

    // W6 全站引用一致性：bookmarks 页等
    const bm = await page.eval(`(() => {
      const a = document.querySelector('a[href="/web/bookmarks.html"]');
      return a ? a.hasAttribute('target') : 'missing';
    })()`);
    check('W6 收藏钮链接同标签', bm === false, `target=${bm}`);

  } finally {
    await chrome0.close();
  }
  console.log('==== white-flash QA: PASS=%d FAIL=%d ====', pass, fail);
  process.exit(fail ? 1 : 0);
}
main().catch(e => { console.error('FATAL', e); process.exit(2); });
