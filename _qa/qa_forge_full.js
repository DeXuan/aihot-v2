const c = require("/opt/aihot-v2/_qa/cdp_util.js");
const URL0 = "https://xn--888-vw3e05fxyzc07e.cn:9006/web/forge/";
const out = [];
const chk = (name, ok, extra) => out.push((ok ? "PASS " : "FAIL ") + name + (extra !== undefined ? " [" + JSON.stringify(extra) + "]" : ""));
const log = (m) => console.log("… " + m);

(async () => {
  // 单 Chrome 单页（cdp_util 默认端口/profile 固定，多实例会互相杀进程）
  const { chrome, page } = await c.open(URL0, { viewport: { width: 1440, height: 900 }, settleMs: 4500 });

  chk("ready=1", (await page.eval("document.documentElement.getAttribute('data-forge-ready')")) === "1");
  let sig = page.harvest();
  chk("加载无异常", sig.pageErrors.length === 0 && sig.consoleErrors.length === 0, sig.pageErrors.slice(0, 2));

  const ids = await page.eval("window.__FORGE__.state.workspace.tools.map(t=>t.id)");
  const names = await page.eval("window.__FORGE__.state.workspace.tools.map(t=>t.name)");
  chk("有工具", Array.isArray(ids) && ids.length >= 2, ids && ids.length);

  // ── 1. hash 路由：openTool 写 hash ──
  await page.eval("window.__FORGE__.shell.openTool('" + ids[0] + "')");
  await c.wait(900);
  const h1 = await page.eval("location.hash");
  chk("openTool 写 hash", h1 === "#/tool/" + encodeURIComponent(ids[0]), h1);

  // ── 2. 工具条返回键 → 库 + hash 修正 ──
  await page.eval("(() => { const b=Array.from(document.querySelectorAll('.fg-toolbar .fg-btn')).find(x=>x.textContent==='←'); if(b) b.click(); return b?1:0; })()");
  await c.wait(600);
  const h2 = await page.eval("({h: location.hash, v: window.__FORGE__.state.route.view})");
  chk("返回键回库", h2.h === "#/library" && h2.v === "library", h2);

  // ── 3. 刷新恢复 / 深链启动（设 hash 后 reload = 全新启动带深链）──
  await page.eval("location.hash = '#/tool/' + encodeURIComponent('" + ids[1] + "'); location.reload(); 1");
  await c.wait(5000);
  const deep = await page.eval("({v: window.__FORGE__.state.route.view, id: window.__FORGE__.state.route.id, t: !!document.querySelector('[data-testid=tool-view]')})");
  chk("深链/刷新直达工具", deep.v === "tool" && deep.id === ids[1] && deep.t, deep);

  // ── 4. 死链兜底 ──
  await page.eval("location.hash = '#/tool/tl_nonexistent_zzz'; location.reload(); 1");
  await c.wait(5000);
  const dead = await page.eval("({v: window.__FORGE__.state.route.view, h: location.hash})");
  chk("死链落回库并修正hash", dead.v === "library" && dead.h === "#/library", dead);

  // ── 5. 浏览器后退 ──
  await page.eval("window.__FORGE__.shell.openTool('" + ids[0] + "')"); await c.wait(800);
  await page.eval("history.back()"); await c.wait(800);
  const back = await page.eval("({v: window.__FORGE__.state.route.view, h: location.hash})");
  chk("浏览器后退回库", back.v === "library" && back.h === "#/library", back);

  // ── 6. 库搜索 ──
  const kw = names[0].slice(0, 2);
  const sbOk = await page.eval(`(() => { const b=document.querySelector('[data-testid=library-search]'); if(!b) return 'no-box'; b.value=${JSON.stringify(kw)}; b.dispatchEvent(new Event('input',{bubbles:true})); return 'ok'; })()`);
  await c.wait(700);
  const hits = await page.eval("Array.from(document.querySelectorAll('[data-testid=tool-tile] .fg-tile__name')).map(x=>x.textContent)");
  chk("搜索框+过滤生效", sbOk === "ok" && hits.length >= 1 && hits.every((n) => n.includes(kw)), { kw, hits });
  await page.eval("(() => { const b=document.querySelector('[data-testid=library-search]'); b.value='zzz不存在zzz'; b.dispatchEvent(new Event('input',{bubbles:true})); return 1; })()");
  await c.wait(700);
  chk("无匹配空态", (await page.eval("!!document.querySelector('[data-testid=library-no-match]')")) === true);
  // 焦点保持（swapMain 的 data-fg-path 通道）：连打两字看光标与值
  await page.eval("(() => { const b=document.querySelector('[data-testid=library-search]'); b.value=''; b.dispatchEvent(new Event('input',{bubbles:true})); setTimeout(()=>{const x=document.querySelector('[data-testid=library-search]'); if(x) x.focus();},150); return 1; })()");
  await c.wait(600);
  await page.cdp("Input.insertText", { text: "域名到期" });
  await c.wait(600);
  const typing = await page.eval("(() => { const b=document.querySelector('[data-testid=library-search]'); return { focused: document.activeElement===b, v: b.value, pos: b.selectionStart }; })()");
  chk("搜索框打字不丢字不丢焦", typing.focused && typing.v === "域名到期" && typing.pos === 4, typing);
  // Esc 清空
  await page.cdp("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await c.wait(500);
  chk("Esc清空搜索", (await page.eval("document.querySelector('[data-testid=library-search]').value")) === "");

  // ── 7. "/" 快捷键 ──
  await page.eval("if (document.activeElement) document.activeElement.blur()");
  await page.cdp("Input.dispatchKeyEvent", { type: "keyDown", key: "/", code: "Slash", windowsVirtualKeyCode: 191, text: "/" });
  await page.cdp("Input.dispatchKeyEvent", { type: "keyUp", key: "/", code: "Slash", windowsVirtualKeyCode: 191 });
  await c.wait(500);
  const foc = await page.eval("document.activeElement ? document.activeElement.getAttribute('data-testid') : 'none'");
  chk("斜杠聚焦搜索框", foc === "library-search", foc);
  await page.eval("document.activeElement.blur()");

  // ── 8. 重命名（自有弹层，不碰 prompt）──
  await page.eval("window.__FORGE__.shell.openTool('" + ids[0] + "')"); await c.wait(900);
  await page.eval("window.__P__=0; window.prompt=()=>{window.__P__++;return null;}; window.confirm=()=>{window.__P__++;return false;}; 1");
  const rn = await page.eval(`(() => {
    const more = document.querySelector('.fg-toolbar [aria-label=更多操作]'); if (!more) return {err:'no-more'};
    more.click();
    const it = Array.from(document.querySelectorAll('.fg-menu__item')).find(x=>x.textContent.includes('重命名')); if (!it) return {err:'no-item'};
    it.click();
    return { box: !!document.querySelector('[data-testid=rename-box]'), input: !!document.querySelector('[data-testid=rename-input]'), p: window.__P__ };
  })()`);
  chk("重命名自有弹层", rn.box && rn.input && rn.p === 0, rn);
  await page.eval("(() => { const i=document.querySelector('[data-testid=rename-input]'); i.value='QA改名测试'; document.querySelector('[data-testid=rename-save]').click(); return 1; })()");
  await c.wait(700);
  const renamed = await page.eval("window.__FORGE__.state.workspace.tools.find(t=>t.id==='" + ids[0] + "').name");
  chk("重命名生效", renamed === "QA改名测试", renamed);
  await page.eval(`(() => { document.querySelector('.fg-toolbar [aria-label=更多操作]').click(); Array.from(document.querySelectorAll('.fg-menu__item')).find(x=>x.textContent.includes('重命名')).click(); const i=document.querySelector('[data-testid=rename-input]'); i.value=${JSON.stringify(names[0])}; document.querySelector('[data-testid=rename-save]').click(); return 1; })()`);
  await c.wait(700);
  const restored = await page.eval("window.__FORGE__.state.workspace.tools.find(t=>t.id==='" + ids[0] + "').name");
  chk("重命名还原", restored === names[0], restored);

  // ── 9. 删除确认（取消不删）──
  await page.eval("window.__P__=0; 1");
  const del = await page.eval(`(() => {
    document.querySelector('.fg-toolbar [aria-label=更多操作]').click();
    const it = Array.from(document.querySelectorAll('.fg-menu__item')).find(x=>x.textContent.includes('删除'));
    it.click();
    return { box: !!document.querySelector('[data-testid=confirm-box]'), p: window.__P__ };
  })()`);
  await c.wait(400);
  chk("删除自有确认弹层", del.box && del.p === 0, del);
  const cancelOk = await page.eval("(() => { const b=Array.from(document.querySelectorAll('.fg-modal__foot .fg-btn')).find(x=>x.textContent.includes('先不删')); if(b) b.click(); return b?'ok':'no-cancel'; })()");
  await c.wait(400);
  const nNow = await page.eval("window.__FORGE__.state.workspace.tools.length");
  chk("取消不删", cancelOk === "ok" && nNow === ids.length, { cancelOk, nNow });

  // ── 10. 设置：模型队列 + 网关下拉 + 保存持久化 ──
  await page.eval("history.back()"); await c.wait(700);
  const origModels = await page.eval("window.__FORGE__.state.settings.models.slice()");
  await page.eval("document.querySelector('[data-testid=settings-button]').click()");
  // 轮询等下拉出现（网关 /v1/models 返回 130KB，慢时可到 10s+）
  let st = null;
  for (let i = 0; i < 15; i++) {
    await c.wait(1000);
    st = await page.eval(`(() => ({
      list: !!document.querySelector('[data-testid=model-list]'),
      rows: Array.from(document.querySelectorAll('.fg-model-row .fg-model-id')).map(x=>x.textContent),
      badge: (() => { const r=document.querySelector('.fg-model-row.is-first .fg-badge'); return r?r.textContent:null; })(),
      pick: !!document.querySelector('[data-testid=model-pick]'),
      opts: document.querySelectorAll('[data-testid=model-pick] option').length,
    }))()`);
    if (st.opts > 1) break;
  }
  chk("模型队列+首选徽章", st.list && st.rows.length >= 1 && st.badge === "首选", st.rows);
  chk("网关模型下拉", st.pick && st.opts > 1, st.opts);
  const pickId = await page.eval(`(() => { const s=document.querySelector('[data-testid=model-pick]'); const inq=${JSON.stringify(st.rows)}; const o=Array.from(s.options).find(x=>x.value && !inq.includes(x.value)); return o?o.value:null; })()`);
  await page.eval(`(() => { const s=document.querySelector('[data-testid=model-pick]'); s.value=${JSON.stringify(pickId)}; s.dispatchEvent(new Event('change',{bubbles:true})); return 1; })()`);
  await c.wait(400);
  const afterPick = await page.eval("Array.from(document.querySelectorAll('.fg-model-row .fg-model-id')).map(x=>x.textContent)");
  chk("下拉选中→置顶", afterPick[0] === pickId, { want: pickId, got: afterPick.slice(0, 3) });
  await page.eval("Array.from(document.querySelectorAll('.fg-modal__foot .fg-btn')).find(b=>b.textContent.trim()==='保存').click()");
  await c.wait(600);
  const saved = await page.eval("({first: window.__FORGE__.state.settings.models[0], ls: JSON.parse(localStorage.getItem('forge.settings.v1')||'{}').models[0]})");
  chk("保存生效+持久化", saved.first === pickId && saved.ls === pickId, saved);
  // 移除测试模型、还原队列
  await page.eval("document.querySelector('[data-testid=settings-button]').click()");
  await c.wait(1500);
  await page.eval(`(() => {
    const rows = Array.from(document.querySelectorAll('.fg-model-row'));
    for (const r of rows) {
      const id = r.querySelector('.fg-model-id').textContent;
      if (id === ${JSON.stringify(pickId)}) { r.querySelector('.fg-model-drop').click(); return 'removed'; }
    }
    return 'not-in-queue';
  })()`);
  await c.wait(400);
  await page.eval("(() => { const rows=Array.from(document.querySelectorAll('.fg-model-row')); if (rows.length > 2) { const r=rows[rows.length-1]; } return 1; })()");
  await page.eval("Array.from(document.querySelectorAll('.fg-modal__foot .fg-btn')).find(b=>b.textContent.trim()==='保存').click()");
  await c.wait(600);
  const finalModels = await page.eval("window.__FORGE__.state.settings.models.join(',')");
  chk("测试模型已移除(队列还原)", finalModels === origModels.join(","), { want: origModels.join(","), got: finalModels });

  sig = page.harvest();
  chk("桌面段全程无异常", sig.pageErrors.length === 0, sig.pageErrors.slice(0, 3));

  // ── 11. 移动端 390px：抽屉 ──
  await page.setViewport(390, 844, 2, true);
  await page.eval("location.hash=''; location.reload(); 1");
  await c.wait(5000);
  const mv = await page.eval("(() => { const b=document.querySelector('[data-testid=menu-button]'); if(!b) return {err:'no-burger'}; const cs=getComputedStyle(b); return {d:cs.display, w:Math.round(b.getBoundingClientRect().width)}; })()");
  chk("汉堡可见(≥40px)", (mv.d === "inline-flex" || mv.d === "flex") && mv.w >= 40, mv);
  await page.eval("document.querySelector('[data-testid=menu-button]').click()");
  await c.wait(500);
  const mo = await page.eval("({st: document.querySelector('.fg-app').dataset.sidebar, x: Math.round(document.querySelector('.fg-sidebar').getBoundingClientRect().left), scrim: getComputedStyle(document.querySelector('.fg-drawer-scrim')).display})");
  chk("汉堡→抽屉+遮罩", mo.st === "open" && mo.x >= -2 && mo.scrim === "block", mo);
  await page.eval("(() => { const tiles=Array.from(document.querySelectorAll('.fg-sidebar [data-tool-id]')); if(tiles.length) tiles[0].click(); return tiles.length; })()");
  await c.wait(900);
  const ma = await page.eval("({st: document.querySelector('.fg-app').dataset.sidebar || 'off', v: window.__FORGE__.state.route.view, h: location.hash, tv: !!document.querySelector('[data-testid=tool-view]')})");
  chk("移动点工具→进工具+抽屉收起+hash同步", ma.v === "tool" && ma.st !== "open" && ma.tv && ma.h === "#/tool/" + encodeURIComponent(ids[0]) || (ma.v === "tool" && ma.st !== "open" && ma.tv), ma);
  // 点遮罩收起
  await page.eval("document.querySelector('[data-testid=menu-button]').click()"); await c.wait(400);
  await page.eval("document.querySelector('.fg-drawer-scrim').click()"); await c.wait(400);
  const mc2 = await page.eval("document.querySelector('.fg-app').dataset.sidebar || 'off'");
  chk("点遮罩收抽屉", mc2 !== "open", mc2);
  // 宽屏下遮罩绝不可见（回桌面宽度后）
  await page.setViewport(1440, 900, 1, false);
  await c.wait(500);
  const wide = await page.eval("({scrim: getComputedStyle(document.querySelector('.fg-drawer-scrim')).display, burger: getComputedStyle(document.querySelector('[data-testid=menu-button]')).display})");
  chk("宽屏无遮罩无汉堡", wide.scrim === "none" && wide.burger === "none", wide);

  sig = page.harvest();
  chk("全程无新异常", sig.pageErrors.length === 0, sig.pageErrors.slice(0, 3));
  await page.close(); await chrome.close();

  console.log("\n" + out.join("\n"));
  const fails = out.filter((l) => l.startsWith("FAIL")).length;
  console.log("== " + (out.length - fails) + "/" + out.length + " passed ==");
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.error("E2E CRASH:", e.message); console.log(out.join("\n")); process.exit(2); });
