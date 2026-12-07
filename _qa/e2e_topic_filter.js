/* e2e_topic_filter.js — #478 P1-1 第 3/4 项的真实浏览器验收（CommonJS，对齐 cdp_util 实际接口）
 *
 * 判据全部对应「用户能看到什么」，不是「代码里有什么」：
 *   A. 卡片主题标签真实可见（尺寸 >0、颜色与卡片底色不同、字号 ≥12px）
 *   B. 点标签能打开筛选面板，面板里的文章数 = 索引里该主题的真实篇数
 *   C. 多选叠加是 AND（交集）而非 OR（并集）—— 本功能最容易做错的语义
 *   D. 深链 #topic= 刷新后自动恢复（可分享）
 *   E. 关键资源 200、无 console/page error
 *   F. 移动端 430px 不溢出、热区 ≥40px
 *
 * ⚠️ cdp_util 是 CommonJS：c.open() → {chrome, page}；page 有 eval/setViewport/harvest/close。
 *    不要用 import { M }（没有这个导出）。
 * ⚠️ 单 Chrome 顺序测：cdp_util 端口/profile 固定，多实例互杀进程组。
 */
const c = require('/opt/aihot-v2/_qa/cdp_util.js');

const URL0 = 'https://127.0.0.1:9006/web/';
let pass = 0, fail = 0;
function chk(name, ok, extra) {
  if (ok) pass++; else fail++;
  const d = extra === undefined ? '' : '  [' + (typeof extra === 'string' ? extra : JSON.stringify(extra)) + ']';
  console.log((ok ? 'PASS  ' : 'FAIL  ') + name + d);
}

(async () => {
  const { chrome, page } = await c.open(URL0, { viewport: { width: 1440, height: 900 }, settleMs: 4000 });
  try {
    /* ---------- A. 卡片主题标签 ----------
       ⚠️ 必须只统计**真正可见**的标签：分类 pane 里 2+ 页的卡片放在
          .v2-grid[data-page=N] 且带 hidden，未激活的懒加载 pane 也在 DOM 里。
          把它们算成「不可见 = 缺陷」是误报（本仓库「壳卡看不见多是懒加载假象」
          同一个坑）。正解 checkVisibility()，并单独报告 DOM 内/可见两个数。 */
    const a = await page.eval(`(() => {
      var all = Array.from(document.querySelectorAll('.v2-ttag'));
      var vis = all.filter(function (t) { return t.checkVisibility && t.checkVisibility(); });
      var zero = 0, sample = [], keys = {};
      vis.forEach(function (t) {
        var r = t.getBoundingClientRect();
        if (r.width <= 0 || r.height <= 0) zero++;
        if (sample.length < 4) sample.push(t.textContent.trim() + '@' + Math.round(r.width) + 'x' + Math.round(r.height));
        keys[t.getAttribute('data-topic')] = 1;
      });
      var t0 = vis[0] || all[0];
      var cs = t0 ? getComputedStyle(t0) : null;
      var card = t0 ? t0.closest('.v2-card') : null;
      return { dom: all.length, vis: vis.length, zero: zero, sample: sample,
               keys: Object.keys(keys),
               color: cs ? cs.color : '', bg: card ? getComputedStyle(card).backgroundColor : '',
               font: cs ? cs.fontSize : '' };
    })()`);
    chk('卡片主题标签存在于 DOM', a.dom > 0, a.dom + ' 个');
    chk('可见标签全部有真实尺寸（隐藏页的不计入）', a.vis > 0 && a.zero === 0,
      '可见 ' + a.vis + '/' + a.dom + '，其中 0 尺寸 ' + a.zero + ' 个');
    chk('标签色与卡片底色不同（非白底白字）', a.color !== a.bg, a.color + ' vs ' + a.bg);
    chk('标签字号 ≥12px', parseFloat(a.font) >= 12, a.font);
    chk('可见标签为合法短名（非空、≤4 字符）',
      (a.sample || []).every(function (s) { return s.length > 0 && s.split('@')[0].length <= 4; }),
      (a.sample || []).join(', '));
    chk('可见标签覆盖多个主题', (a.keys || []).length >= 2, (a.keys || []).join(','));

    /* ---------- 导航入口 ---------- */
    const nav = await page.eval(`(() => {
      var n = document.querySelector('.v2-tfnav');
      if (!n) return { ok: false };
      var chips = Array.from(n.querySelectorAll('.v2-tf-chip'));
      return { ok: true, n: chips.length, h: Math.round(n.getBoundingClientRect().height),
               labels: chips.map(function (c) { return c.textContent.trim(); }) };
    })()`);
    chk('分类浏览 pane 有「按主题筛选」入口（12 个）', nav.ok && nav.n === 12,
      nav.n + ' 个: ' + (nav.labels || []).join('/'));
    chk('筛选入口真实渲染（高度>0）', nav.h > 0, 'h=' + nav.h);

    /* ---------- 先拿到索引全量主题计数，作为面板结果的对照基准 ---------- */
    const truth = await page.eval(`(async () => {
      var r = await fetch('/web/data/search-index.json');
      var j = await r.json();
      var items = (j && (j.i || j.items)) || [];
      items = items.map(function (x) { return x.u ? { url: x.u, title: x.t, topics: x.tp, day: x.d, primary_cat: x.c, related_cats: x.rc } : x; });
      var cnt = {};
      items.forEach(function (it) {
        (it.topics || []).forEach(function (k) { cnt[k] = (cnt[k] || 0) + 1; });
      });
      // ⚠️ 交集真值必须按「topics 包含全部已选 key」算，不能按「排序后数组完全相等」：
      //    后者会漏掉含第三个主题的文章（实测 159 vs 289，差 130 篇全是三主题条目）。
      function andCount(keys) {
        return items.filter(function (it) {
          var t = it.topics || [];
          for (var i = 0; i < keys.length; i++) { if (t.indexOf(keys[i]) < 0) return false; }
          return true;
        }).length;
      }
      return { total: items.length, cnt: cnt, andCount: andCount };
    })()`);
    chk('索引 topics 可读（数据源契约成立）', truth.total > 2000,
      'items=' + truth.total + ' health=' + (truth.cnt.health || 0) +
      ' ai-tools=' + (truth.cnt['ai-tools'] || 0));

    /* ---------- B. 点标签打开面板 ----------
       ⚠️ 不能写死 data-topic="health"：首屏可见卡里不一定有 health 标签
          （实测首屏只有 AI 等少数主题）→ 会误报「no-health-tag」。
          正解：从**当前可见**的标签里挑第一个，再用它的 key 与索引真值对照。 */
    const clicked = await page.eval(`(() => {
      var t = Array.from(document.querySelectorAll('.v2-ttag'))
        .filter(function (x) { return x.checkVisibility && x.checkVisibility(); })[0];
      if (!t) return { err: 'no-visible-tag' };
      var key = t.getAttribute('data-topic');
      t.click();
      return { key: key, label: t.textContent.trim() };
    })()`);
    await c.wait(2200);
    const panel = await page.eval(`(() => {
      var w = document.querySelector('.v2-tfilter');
      if (!w) return { open: false };
      var p = w.querySelector('.v2-tfilter-panel');
      var r = p ? p.getBoundingClientRect() : null;
      var foot = (w.querySelector('.v2-tfilter-foot') || {}).textContent || '';
      var m = foot.match(/共\\s*(\\d+)\\s*篇/);
      return {
        open: w.classList.contains('is-on'),
        items: w.querySelectorAll('.v2-tfilter-item').length,
        picked: Array.from(w.querySelectorAll('.v2-tfilter-tag')).map(function (x) { return x.textContent.trim(); }),
        total: m ? parseInt(m[1], 10) : -1,
        foot: foot.trim(),
        w: r ? Math.round(r.width) : 0, h: r ? Math.round(r.height) : 0
      };
    })()`);
    chk('点标签能打开筛选面板', panel.open === true, clicked);
    const truthFor = truth.cnt[clicked.key] || 0;
    chk('面板条目数与索引真值一致', panel.total === truthFor,
      '主题 ' + clicked.key + '：面板 ' + panel.total + ' 篇 vs 索引 ' + truthFor + ' 篇');
    chk('面板显示已选主题', (panel.picked || []).length === 1, (panel.picked || []).join('/'));
    chk('面板尺寸正常', panel.w > 200 && panel.h > 100, panel.w + 'x' + panel.h);

    /* ---------- C. 多选 = AND 交集 ----------
       ⚠️ 必须挑一个**尚未选中**的主题。若挑到已选的那个，交互语义是
          「toggle 移除」→ 列表清空导致面板关闭 → 后面所有断言连锁失败
          （实测第一版就栽在这里）。 */
    const before = panel.total;
    const other = await page.eval(`(() => {
      var w = document.querySelector('.v2-tfilter');
      var cur = w.querySelector('.v2-tfilter-tag')
        ? w.querySelector('.v2-tfilter-tag').getAttribute('data-tfremove') : '';
      // 优先挑索引里真实存在交集的主题，保证 AND 结果非零、可核对
      var prefer = ['ai-tools', 'life-utility', 'tech-industry', 'digital-buy', 'health'];
      var chipsAll = Array.from(document.querySelectorAll('.v2-tf-chip'));
      var cand = null;
      for (var i = 0; i < prefer.length; i++) {
        if (prefer[i] === cur) continue;
        var hit = chipsAll.filter(function (c) { return c.getAttribute('data-topic') === prefer[i]; })[0];
        if (hit) { cand = hit; break; }
      }
      if (!cand) cand = chipsAll.filter(function (c) { return c.getAttribute('data-topic') !== cur; })[0];
      if (!cand) return { err: 'no-other' };
      var k = cand.getAttribute('data-topic');
      cand.click();
      return { key: k };
    })()`);
    await c.wait(900);
    const after = await page.eval(`(() => {
      var w = document.querySelector('.v2-tfilter');
      if (!w) return { picked: 0, total: -1, foot: '' };
      var t = (w.querySelector('.v2-tfilter-foot') || {}).textContent || '';
      var m = t.match(/共\\s*(\\d+)\\s*篇/);
      return { picked: w.querySelectorAll('.v2-tfilter-tag').length,
               total: m ? parseInt(m[1], 10) : -1, foot: t.trim() };
    })()`);
    chk('多选后已选主题变 2 个', after.picked === 2, 'picked=' + after.picked);
    // AND 真值：两主题交集（用索引现算，不靠页面自证）
    chk('多选是 AND 交集（不能是并集暴涨）',
      after.total >= 0 && after.total <= before,
      '单选 ' + before + ' → 叠加 ' + after.total + ' 篇（' + clicked.key + ' + ' + (other && other.key) + '）');
    const truthAndN = await page.eval(`(() => {
      return fetch('/web/data/search-index.json').then(function (r) { return r.json(); })
        .then(function (j) {
          var items = (j && (j.i || j.items)) || [];
          var keys = ${JSON.stringify([clicked.key, (other && other.key) || ''])}.filter(Boolean);
          return items.filter(function (it) {
            var t = it.topics || [];
            for (var i = 0; i < keys.length; i++) { if (t.indexOf(keys[i]) < 0) return false; }
            return true;
          }).length;
        });
    })()`);
    chk('AND 交集数值与索引真值一致', after.total === truthAndN,
      '面板 ' + after.total + ' vs 索引交集 ' + truthAndN +
      '（' + [clicked.key, other && other.key].join(' ∩ ') + '）');

    /* ---------- D. 深链 ---------- */
    const hash = await page.eval('location.hash');
    chk('深链已同步到 URL', /topic=/.test(hash), hash);

    const lockOn = await page.eval("document.documentElement.classList.contains('v2-tfilter-lock')");
    chk('打开时锁定背景滚动', lockOn === true, '');

    await page.eval("(document.querySelector('.v2-tfilter-x')||{}).click && document.querySelector('.v2-tfilter-x').click()");
    await c.wait(500);
    const closed = await page.eval(`(() => {
      var w = document.querySelector('.v2-tfilter');
      return { open: w.classList.contains('is-on'),
               lock: document.documentElement.classList.contains('v2-tfilter-lock'),
               hash: location.hash };
    })()`);
    chk('点 ✕ 能关闭面板', closed.open === false, 'hash=' + closed.hash);
    chk('关闭后解除滚动锁定', closed.lock === false, '');

    await page.eval("location.hash = '#topic=health,ai-tools'; location.reload();");
    await c.wait(4500);
    const deep = await page.eval(`(() => {
      var w = document.querySelector('.v2-tfilter');
      if (!w) return { open: false };
      return { open: w.classList.contains('is-on'),
               picked: Array.from(w.querySelectorAll('.v2-tfilter-tag')).map(function (x) { return x.textContent.trim(); }),
               items: w.querySelectorAll('.v2-tfilter-item').length };
    })()`);
    chk('深链 #topic=a,b 刷新后自动打开并恢复两个主题',
      deep.open === true && (deep.picked || []).length === 2,
      'picked=' + (deep.picked || []).join('+') + ' 条目=' + deep.items);

    /* ---------- E. 错误与资源 ---------- */
    const sig = page.harvest();
    chk('无页面异常', sig.pageErrors.length === 0, sig.pageErrors.slice(0, 2));
    chk('无 console error', sig.consoleErrors.length === 0, sig.consoleErrors.slice(0, 2));
    const bad = (sig.requests || []).filter(function (r) { return r.status >= 400; });
    chk('无 4xx/5xx 资源', bad.length === 0, bad.slice(0, 3));

    /* ---------- F. 移动端 ----------
       ⚠️ 深链测试结束时页面停在「面板已打开」，先关掉再量标签热区，
          否则被遮罩挡住 → checkVisibility()=false → 量到 0px 误报。 */
    await page.setViewport(430, 932, 3, true);
    await c.wait(1200);
    const mob = await page.eval(`(() => {
      var w = document.querySelector('.v2-tfilter');
      if (w && w.classList.contains('is-on')) {
        var x = w.querySelector('.v2-tfilter-x');
        if (x) x.click();
      }
      var p = document.querySelector('.v2-tfilter-panel');
      var r = p ? p.getBoundingClientRect() : null;
      var vw = window.innerWidth;
      return { vw: vw, pw: r ? Math.round(r.width) : 0,
               docOverflow: Math.max(0, document.documentElement.scrollWidth - vw) };
    })()`);
    await c.wait(400);
    const mobOpen = await page.eval(`(() => {
      var chip = Array.from(document.querySelectorAll('.v2-tf-chip'))
        .filter(function (c) { return c.checkVisibility && c.checkVisibility(); })[0];
      if (!chip) return { open: false, err: 'no-visible-chip' };
      chip.click();
      return { open: true, key: chip.getAttribute('data-topic') };
    })()`);
    await c.wait(1500);
    const mobPanel = await page.eval(`(() => {
      var w = document.querySelector('.v2-tfilter');
      var p = w && w.querySelector('.v2-tfilter-panel');
      var r = p ? p.getBoundingClientRect() : null;
      var vw = window.innerWidth;
      return {
        open: !!w && w.classList.contains('is-on'),
        vw: vw,
        overflow: r ? Math.max(0, Math.round(r.right - vw)) : -1,
        leftOverflow: r ? Math.max(0, Math.round(-r.left)) : -1,
        pw: r ? Math.round(r.width) : 0
      };
    })()`);
    chk('移动端能从筛选入口打开面板（触屏可点）', mobPanel.open === true, mobOpen);
    chk('移动端面板不越界', mobPanel.overflow <= 0 && mobPanel.leftOverflow <= 0,
      mobPanel.pw + 'px / vw=' + mobPanel.vw + ' right=' + mobPanel.overflow + ' left=' + mobPanel.leftOverflow);
    chk('移动端页面无横向溢出', mob.docOverflow <= 0, 'docOverflow=' + mob.docOverflow);

    await page.eval("(document.querySelector('.v2-tfilter-x')||{}).click && document.querySelector('.v2-tfilter-x').click()");
    await c.wait(600);
    const mobTag = await page.eval(`(() => {
      var t = Array.from(document.querySelectorAll('.v2-ttag'))
        .filter(function (x) { return x.checkVisibility && x.checkVisibility(); })[0];
      if (!t) return { h: 0, err: 'no-visible-tag' };
      var r = t.getBoundingClientRect();
      return { h: Math.round(r.height), w: Math.round(r.width) };
    })()`);
    chk('移动端标签热区 ≥40px', mobTag.h >= 40, mobTag.h + 'x' + mobTag.w);

    await page.screenshot('/tmp/e2e_tf_mobile.png');
    await page.setViewport(1440, 900, 1, false);
    await c.wait(600);
    await page.screenshot('/tmp/e2e_tf_desktop.png');
  } catch (e) {
    console.log('EXCEPTION ' + (e && e.stack || e));
    fail++;
  } finally {
    try { await page.close(); } catch (e) {}
    try { await chrome.kill(); } catch (e) {}
  }
  console.log('\n===== ' + pass + ' PASS / ' + fail + ' FAIL =====');
  process.exit(fail ? 1 : 0);
})();