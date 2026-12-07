#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Patch aihot-v2.js: add archive pane lazy mount (mirrors more pane pattern).
"""
import io

path = "/opt/aihot-v2/web/aihot-v2.js"
with io.open(path, "r", encoding="utf-8") as f:
    src = f.read()

# 1) Add archiveMounted flag + mountArchivePane next to mountMorePane
old_more = """    var moreMounted = false;
    function mountMorePane() {"""

new_more = """    var moreMounted = false;
    // 2026-10-20 (A-2): archive pane 首帧只挂 <template>（254KB 内联归档列表）。
    // 首次切到「全量归档」才克隆挂载，与 more pane 语义一致，DOM 减 ~1140 卡片。
    var archiveMounted = false;
    function mountArchivePane() {
      var tpl = document.getElementById('v2-archive-tpl');
      if (!tpl) return;
      var pane = $('.v2-pane[data-pane="archive"]');
      if (!pane) return;
      var frag = tpl.content.cloneNode(true);
      pane.appendChild(frag);
      tpl.remove();
      archiveMounted = true;
      initCopyLinks(pane);
    }

    function mountMorePane() {"""

if old_more in src:
    src = src.replace(old_more, new_more, 1)
    print("OK: added mountArchivePane")
else:
    print("WARN: mountMorePane anchor not matched")

# 2) Call mountArchivePane in setPane
old_setpane = """    function setPane(pane, doScroll) {
      // #466：切到 more 且未挂载 → 先克隆挂载（懒渲染）
      if (pane === 'more' && !moreMounted) mountMorePane();"""

new_setpane = """    function setPane(pane, doScroll) {
      // #466：切到 more 且未挂载 → 先克隆挂载（懒渲染）
      if (pane === 'more' && !moreMounted) mountMorePane();
      // 2026-10-20 (A-2)：archive 同理（254KB 内联归档，首帧不建 DOM）
      if (pane === 'archive' && !archiveMounted) mountArchivePane();"""

if old_setpane in src:
    src = src.replace(old_setpane, new_setpane, 1)
    print("OK: setPane now mounts archive pane lazily")
else:
    print("WARN: setPane anchor not matched")

with io.open(path, "w", encoding="utf-8") as f:
    f.write(src)
print("PATCH COMPLETE")
