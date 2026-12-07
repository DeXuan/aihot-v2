#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Patch renderers.py 2026-10-20 (A-2):
Move archive pane body into <template> (lazy mount, same as more pane).
The archive pane is 260KB inline — it's a non-default pane (default is cats),
so wrapping it in a template saves 260KB of first-paint DOM parsing.
JS mounts it on first switch to the archive pane (setPane already has mountMorePane pattern).
"""
import io

path = "/opt/aihot-v2/renderers.py"
with io.open(path, "r", encoding="utf-8") as f:
    src = f.read()

old = """  <div class="v2-pane" data-pane="archive">
    <div class="v2-cat-head">
      <div class="v2-cat-headmain">
        <h2 class="v2-cat-title">全量归档</h2>
        <p class="v2-cat-desc">全部内容按时间倒序平铺，不分类</p>
        <span class="v2-cat-cnt">{len(ctx.get("archive_items") or [])} 篇 · 按时间倒序</span>
      </div>
      {render_mode_switch()}
    </div>
    {ctx.get('archive_intro_html', '')}
    {archive_days}
  </div>"""

new = """  <div class="v2-pane" data-pane="archive">
    <template id="v2-archive-tpl">
    <div class="v2-cat-head">
      <div class="v2-cat-headmain">
        <h2 class="v2-cat-title">全量归档</h2>
        <p class="v2-cat-desc">全部内容按时间倒序平铺，不分类</p>
        <span class="v2-cat-cnt">{len(ctx.get("archive_items") or [])} 篇 · 按时间倒序</span>
      </div>
      {render_mode_switch()}
    </div>
    {ctx.get('archive_intro_html', '')}
    {archive_days}
    </template>
  </div>"""

if old in src:
    src = src.replace(old, new, 1)
    print("OK: archive pane body wrapped in <template id='v2-archive-tpl'>")
else:
    print("WARN: archive pane block not matched")

with io.open(path, "w", encoding="utf-8") as f:
    f.write(src)
print("PATCH COMPLETE")
