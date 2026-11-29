// chk_grid_cols.js — PC 宽屏 vs 移动端 卡片模式列数实测
// 判定：PC(1440) 应 ≥3 列；若 1 列则为 bug
const cdp = (() => {
  const cands = ['./cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();

const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';

function probeLabel() {
  return `(function(){
    var out = { vw: innerWidth };
    var html = document.documentElement;
    out.dataView = html.getAttribute('data-view');
    out.dataTheme = html.getAttribute('data-theme');
    out.cssColW = getComputedStyle(html).getPropertyValue('--v2-col-w').trim();
    out.dataV2gfCount = document.querySelectorAll('[data-v2gf="1"]').length;
    var grid = document.querySelector('.v2-pane .v2-grid:not([hidden])');
    if (!grid) {
      // 取第一个可见 grid
      var all = document.querySelectorAll('.v2-grid, .v2-cards');
      for (var i = 0; i < all.length; i++) {
        if (all[i].offsetParent !== null || all[i].getBoundingClientRect().width > 0) { grid = all[i]; break; }
      }
    }
    if (!grid) { out.gridFound = false; return out; }
    var cs = getComputedStyle(grid);
    out.gridFound = true;
    out.gridClass = grid.className;
    out.gridStyleCols = cs.gridTemplateColumns;
    out.gridColsCount = cs.gridTemplateColumns.trim().split(/\\s+/).filter(Boolean).length;
    out.gridWidth = grid.getBoundingClientRect().width;
    var par = grid.parentElement;
    out.parClass = par ? par.className : null;
    out.parWidth = par ? par.getBoundingClientRect().width : null;
    // 找出所有 data-v2gf 命中元素的 className 汇总
    var gf = {};
    document.querySelectorAll('[data-v2gf="1"]').forEach(function(e){
      var k = e.tagName + '.' + (e.className || '');
      gf[k] = (gf[k] || 0) + 1;
    });
    out.gfClasses = gf;
    return out;
  })()`;
}

(async () => {
  const t0 = Date.now();
  const cases = [
    { label: 'PC-1440', w: 1440, h: 900 },
    { label: 'PC-1920', w: 1920, h: 950 },
    { label: 'PAD-820', w: 820, h: 1000 },
    { label: 'MOB-430', w: 430, h: 1000 },
  ];
  for (const c of cases) {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + '/web/', {
        port: 9889 + c.w % 100, profile: '/tmp/_gcols_' + c.w + '_' + Date.now(),
        viewport: { width: c.w, height: c.h, dsf: 1 }, settleMs: 2500,
      });
      const page = t.page;
      await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){} })()`);
      await page.goto(ORIGIN + '/web/', 2200);
      const r = await page.eval(probeLabel());
      console.log('[' + c.label + '] ' + JSON.stringify(r, null, 1));
    } catch (e) {
      console.log('[' + c.label + '] ERR ' + (e.message || e));
    } finally {
      if (t && t.chrome) { try { await t.chrome.close(); } catch (e) {} }
    }
  }
  console.log('耗时(s):', ((Date.now() - t0) / 1000).toFixed(1));
  process.exit(0);
})().catch(e => { console.error('FATAL:', e.stack || e); process.exit(1); });