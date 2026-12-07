// chk_grid_cols2.js — 精确定位「卡片模式单列+右侧空白」触发场景
// 覆盖：首页(列表→卡片切换) / topic-d11.html / section-digital.html / 分类 pane 切换
const cdp = (() => {
  const cands = ['./cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();

const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';

async function measure(page, label) {
  const r = await page.eval(`(function(){
    var out = { label: ${JSON.stringify(label)}, vw: innerWidth, vh: innerHeight };
    var html = document.documentElement;
    out.dataView = html.getAttribute('data-view') || '(none)';
    out.dataTheme = html.getAttribute('data-theme') || '(none)';
    out.cssColW = getComputedStyle(html).getPropertyValue('--v2-col-w').trim();
    var grids = document.querySelectorAll('.v2-grid, .v2-cards');
    out.grids = [];
    for (var i = 0; i < grids.length; i++) {
      var g = grids[i];
      var cs = getComputedStyle(g);
      var rct = g.getBoundingClientRect();
      if (cs.display === 'none' || rct.width <= 0) continue;
      var cols = cs.gridTemplateColumns.trim().split(/\\s+/).filter(Boolean).length;
      var cards = g.querySelectorAll('.v2-card').length;
      var ancs = [];
      var p = g;
      for (var d = 0; d < 3 && p; d++) {
        p = p.parentElement;
        if (p && p.id) ancs.push('#' + p.id);
        else if (p && p.className) ancs.push('.' + String(p.className).split(' ')[0]);
      }
      out.grids.push({
        cls: String(g.className).slice(0, 40),
        cols: cols,
        styleCols: cs.gridTemplateColumns.slice(0, 80),
        cards: cards,
        w: Math.round(rct.width),
        anc: ancs.join('<'),
        gf: g.getAttribute('data-v2gf') || ''
      });
    }
    // 所有 data-v2gf
    out.gfCount = document.querySelectorAll('[data-v2gf="1"]').length;
    out.gfClasses = {};
    document.querySelectorAll('[data-v2gf="1"]').forEach(function(e){
      var k = e.tagName + '.' + String(e.className||'').split(' ')[0];
      out.gfClasses[k] = (out.gfClasses[k]||0) + 1;
    });
    return out;
  })()`);
  console.log('== ' + label + ' ==');
  console.log(JSON.stringify(r, null, 1));
  return r;
}

(async () => {
  const pages = [
    { label: '首页-PC1440', url: '/web/', w: 1440, h: 900 },
    { label: '首页-MOB430', url: '/web/', w: 430, h: 1200 },
    { label: 'topic-d11-PC1440', url: '/web/topic-d11.html', w: 1440, h: 900 },
    { label: 'section-digital-PC1440', url: '/web/section-digital.html', w: 1440, h: 900 },
    { label: 'mp-d11-guide-PC1440', url: '/web/mp-20261014-d11-complete-guide.html', w: 1440, h: 900 },
  ];
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/', {
      port: 9893, profile: '/tmp/_gcols2_' + Date.now(),
      viewport: { width: 1440, height: 900, dsf: 1 }, settleMs: 2500,
    });
    const page = t.page;
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){} })()`);

    for (const p of pages) {
      await page.goto(ORIGIN + p.url, 2200);
      await new Promise(r => setTimeout(r, 600));
      await measure(page, p.label);
      if (p.label.indexOf('首页') === 0) {
        // 首页：试切列表再切回卡片
        await page.eval(`(function(){
          var btn = document.querySelector('.v2-mode-btn[data-mode="list"]');
          if (btn) btn.click();
        })()`);
        await new Promise(r => setTimeout(r, 500));
        await measure(page, p.label + ' →切列表');
        await page.eval(`(function(){
          var btn = document.querySelector('.v2-mode-btn[data-mode="grid"]');
          if (btn) btn.click();
        })()`);
        await new Promise(r => setTimeout(r, 500));
        await measure(page, p.label + ' →切回卡片');
        // 切 shopping pane
        await page.eval(`(function(){
          var nav = document.querySelector('a.v2-nav-link[href="#cat-shopping"]');
          if (nav) nav.click();
        })()`);
        await new Promise(r => setTimeout(r, 2000));
        await measure(page, p.label + ' →购物pane');
        // 点双11 tab
        await page.eval(`(function(){
          var tab = document.querySelector('button[data-sub="d11"]');
          if (tab) tab.click();
        })()`);
        await new Promise(r => setTimeout(r, 1200));
        await measure(page, p.label + ' →双11tab');
      }
    }
  } catch (e) {
    console.error('FATAL:', e.stack || e);
  } finally {
    if (t && t.chrome) { try { await t.chrome.close(); } catch (e) {} }
  }
  process.exit(0);
})().catch(e => { console.error('FATAL:', e.stack || e); process.exit(1); });