// probe_drawer_p0.js —— P0-1(#476)/P0-3(#477) 实测探针
// 目的：不靠任务描述，直接量出「抽屉入口是否重复」「外观按钮是否两个」「标签体系现状」
import { open } from './cdp_util.js';

const URL = 'https://127.0.0.1:9006/web/';

function log(t) { console.log(t); }

const { chrome, page } = await open(URL, { width: 430, height: 932, settleMs: 2500 });

// 1) 打开抽屉，量入口项
const drawer = await page.eval(`(function(){
  var t = document.getElementById('v2navtoggle');
  if (!t) return {err:'no toggle'};
  t.click();
  var d = document.getElementById('v2navdrawer');
  if (!d || d.hidden) return {err:'drawer not open'};
  var rows = Array.prototype.slice.call(d.querySelectorAll('.v2-drawer-row'));
  var panes = Array.prototype.slice.call(d.querySelectorAll('.v2-drawer-pane'));
  return {
    open: true,
    totalRows: rows.length,
    paneRows: panes.length,
    paneKeys: panes.map(function(r){return r.getAttribute('data-v2-drawer-pane')}),
    paneTexts: panes.map(function(r){return (r.querySelector('.v2-drawer-tx')||{}).textContent||''}),
    allTexts: rows.map(function(r){var x=r.querySelector('.v2-drawer-tx');return x?x.textContent:r.textContent.trim().slice(0,20)}),
    themeBtns: d.querySelectorAll('[data-v2-theme-btn]').length,
    styleBtns: d.querySelectorAll('[data-v2-style-btn]').length,
    caps: Array.prototype.slice.call(d.querySelectorAll('.v2-drawer-cap,.v2-drawer-sub')).map(function(e){return e.textContent})
  };
})()`);
log('=== 抽屉实测 (430x932) ===');
log(JSON.stringify(drawer, null, 2));

// 2) 头部工具区按钮
const head = await page.eval(`(function(){
  var tools = document.querySelector('.v2-head-tools');
  if (!tools) return {err:'no head-tools'};
  return {
    themeBtn: !!tools.querySelector('#v2theme'),
    styleBtn: !!tools.querySelector('#v2style'),
    themeAria: (tools.querySelector('#v2theme')||{}).getAttribute ? tools.querySelector('#v2theme').getAttribute('aria-label') : null,
    styleAria: (tools.querySelector('#v2style')||{}).getAttribute ? tools.querySelector('#v2style').getAttribute('aria-label') : null,
    bmLink: !!tools.querySelector('.v2-bm-link'),
    qrLink: !!tools.querySelector('.v2-qr-link'),
    upd: !!tools.querySelector('#v2upd')
  };
})()`);
log('=== 头部工具区 ===');
log(JSON.stringify(head, null, 2));

// 3) 分区条 tab 数
const seg = await page.eval(`(function(){
  var s = document.getElementById('v2seg');
  if (!s) return {err:'no seg'};
  var btns = s.querySelectorAll('button[role="tab"]');
  return {tabs: btns.length, keys: Array.prototype.map.call(btns, function(b){return b.getAttribute('data-pane')}),
          texts: Array.prototype.map.call(btns, function(b){return b.textContent.trim()})};
})()`);
log('=== 分区条 ===');
log(JSON.stringify(seg, null, 2));

// 4) 侧边栏分类项
const side = await page.eval(`(function(){
  var s = document.querySelector('.v2-side .v2-nav-list');
  if (!s) return {err:'no side list'};
  var items = s.querySelectorAll('.v2-nav-item');
  return {items: items.length, subs: s.querySelectorAll('.v2-nav-sub').length};
})()`);
log('=== 侧边栏 ===');
log(JSON.stringify(side, null, 2));

// 5) 标签体系现状：从搜索索引量 tags 分布
const tags = await page.eval(`(function(){
  return fetch('/web/search-index.json', {cache:'no-store'}).then(function(r){return r.json()}).then(function(j){
    var docs = j.docs || j.i || j.items || j;
    if (!Array.isArray(docs)) return {err:'unexpected shape', keys: Object.keys(j).slice(0,8)};
    var cnt = {}, total = 0, untagged = 0;
    docs.forEach(function(d){
      var t = d.tags || (d.t) || [];
      if (typeof t === 'string') t = t.split(/[,\\s]+/).filter(Boolean);
      if (!t || !t.length) { untagged++; return; }
      t.forEach(function(x){ cnt[x] = (cnt[x]||0)+1; total++; });
    });
    var ent = Object.keys(cnt).map(function(k){return [k, cnt[k]]}).sort(function(a,b){return b[1]-a[1]});
    return {docs: docs.length, tagKinds: ent.length, tagUses: total, untagged: untagged,
            top: ent.slice(0,25), singletons: ent.filter(function(e){return e[1]===1}).length,
            ge2: ent.filter(function(e){return e[1]>=2}).length};
  });
})()`);
log('=== 标签体系（search-index.json）===');
log(JSON.stringify(tags, null, 2));

await page.close();
await chrome.kill();