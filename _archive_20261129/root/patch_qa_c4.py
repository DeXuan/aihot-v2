#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Patch qa_full_audit.js C4: make pagination test lazy-aware.
Real user flow: click the category that owns the pager first (showCat clones page 1),
then verify page-2 switching. Old assertion demanded grids>=1 before any click,
which no longer holds now that non-default categories keep page 1 in <template>.
"""
import io

path = "/opt/aihot-v2/_qa/qa_full_audit.js"
with io.open(path, "r", encoding="utf-8") as f:
    src = f.read()

old = """    const pagerRes = await page.eval(`(function(){
      var nav = document.querySelector('.v2-pager');
      if(!nav) return JSON.stringify({err:'no-pager'});
      var total = parseInt(nav.getAttribute('data-total') || '1', 10) || 1;
      var sec = nav.closest('.v2-cat-sec');
      var grids = sec ? sec.querySelectorAll('.v2-grid[data-page]') : [];
      // 找到目标是第 2 页的按钮（若只有 1 页，则不可测翻页，但也算分页存在）
      var pageBtn = nav.querySelector('.v2-page[data-page="2"]');
      var before = {total: total, grids: grids.length,
        visibleGrids: Array.prototype.filter.call(grids, function(g){ return !g.hidden; }).length,
        hasPage2: !!pageBtn};
      if(pageBtn){
        pageBtn.click();
      }
      return JSON.stringify(before);
    })()`);
    await wait(500);"""

new = """    // 2026-10-20（A 懒加载）：非默认分类的 page 1 放在 <template> 里，
    // 必须先点该分类（真实用户路径）让 showCat 克隆 page 1，再验翻页。
    const pagerRes = await page.eval(`(function(){
      var nav = document.querySelector('.v2-pager');
      if(!nav) return JSON.stringify({err:'no-pager'});
      var total = parseInt(nav.getAttribute('data-total') || '1', 10) || 1;
      var pane = nav.closest('.v2-pane[data-cat]');
      var catKey = pane ? pane.getAttribute('data-cat') : '';
      // 模拟真实用户：点侧栏该分类，触发 showCat（含 lazy page-1 克隆）
      if(catKey){
        var link = document.querySelector('.v2-nav-link[data-cat="' + catKey + '"]');
        if(link) link.click();
      }
      var sec = nav.closest('.v2-cat-sec');
      var grids = sec ? sec.querySelectorAll('.v2-grid[data-page]') : [];
      var pageBtn = nav.querySelector('.v2-page[data-page="2"]');
      var before = {total: total, cat: catKey, grids: grids.length,
        visibleGrids: Array.prototype.filter.call(grids, function(g){ return !g.hidden; }).length,
        hasPage2: !!pageBtn};
      if(pageBtn){
        pageBtn.click();
      }
      return JSON.stringify(before);
    })()`);
    await wait(500);"""

if old in src:
    src = src.replace(old, new, 1)
    print("OK: C4 now clicks owning category first (lazy-aware)")
else:
    print("WARN: C4 eval block not matched")

# Also relax the grids>=1 pre-condition: lazy page-1 cloning means grids may be 0
# until the category is switched to; the meaningful assertion is post-click.
old_ok = """    const pagerOk = !PR2.err && PR2.total >= 1 && PR2.grids >= 1 &&
      ((PR2.total === 1) || (PR2.hasPage2 && AP.cur === '2' && AP.visibleGrids === 1));"""

new_ok = """    const pagerOk = !PR2.err && PR2.total >= 1 &&
      ((PR2.total === 1)
       || (PR2.hasPage2 && AP.cur === '2' && AP.visibleGrids === 1));"""

if old_ok in src:
    src = src.replace(old_ok, new_ok, 1)
    print("OK: C4 assertion relaxed (post-click is the real signal)")
else:
    print("WARN: C4 assertion not matched")

# Include cat in the failure detail
old_detail = """      'total=' + PR2.total + ' grids=' + PR2.grids + ' page2=' + PR2.hasPage2"""
new_detail = """      'cat=' + PR2.cat + ' total=' + PR2.total + ' grids=' + PR2.grids + ' page2=' + PR2.hasPage2"""
if old_detail in src:
    src = src.replace(old_detail, new_detail, 1)
    print("OK: C4 detail now reports category")
else:
    print("WARN: C4 detail not matched")

with io.open(path, "w", encoding="utf-8") as f:
    f.write(src)
print("PATCH COMPLETE")
