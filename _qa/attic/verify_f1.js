// verify_f1.js — #F1 搜索历史 + 热门词快捷搜索 验证
//
// 场景：
//   S1 首次打开（无历史）：显示 5 个热门 chips，无「最近搜索」区块
//   S2 点热门词「AI」→ 输入框填充 + 出结果 + localStorage 写入
//   S3 关闭重开 → 「最近搜索」出现该词，热门搜索仍显示
//   S4 再搜「基金」→ 最近搜索 2 条且最近优先
//   S5 点单条 ✕ → 只删该条，其余保留
//   S6 点「清空」→ 最近搜索区块消失，热门搜索仍在，localStorage 清空
//   S7 空结果态 → 「没找到」+ 可点 chips
//   S8 430px 移动端 → chips 容器无横向溢出
const cdp = (() => {
  const candidates = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of candidates) { try { return require(c); } catch (e) {} }
  throw new Error('找不到 cdp_util.js');
})();

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';
const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function J(page, expr) {
  const r = await page.eval(expr);
  if (r && r.__exc) return { __exc: r.__exc };
  return r;
}

(async () => {
  const { chrome, page } = await cdp.open(BASE, {
    port: 9860 + (process.pid % 80),
    profile: __dirname + '/_chrome_vf1_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 3500,
  });

  try {
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });

    // 清空历史 + 重新载入，保证 S1 是真正的「首访」
    await J(page, `(function(){ try{localStorage.removeItem('aihot_search_recent_v1');}catch(e){} return 1 })()`);
    await J(page, `(function(){ location.reload(); return 1 })()`);
    await wait(2200);
    await J(page, `(async function(){
      var t0=Date.now();
      while(Date.now()-t0<15000){
        if(document.querySelector('#v2searchbtn') && document.querySelector('.v2-card')) break;
        await new Promise(function(r){setTimeout(r,250)});
      }
      return 1;
    })()`);
    await wait(400);

    // ── S1 首开空态：热门 chips，无最近搜索 ──
    await J(page, `(function(){ var b=document.querySelector('#v2searchbtn'); if(b) b.click(); return 1 })()`);
    await wait(350);
    {
      const s = await J(page, `(function(){
        var panel=document.querySelector('#v2searchpanel');
        var foot=document.querySelector('#v2searchfoot');
        var chips=foot?foot.querySelectorAll('.v2-search-chip[data-q]'):[];
        var words=[]; for(var i=0;i<chips.length;i++){words.push(chips[i].getAttribute('data-q'))}
        var lbl=foot?foot.querySelector('.v2-search-hot-label'):null;
        return {
          open: !!(panel && !panel.hidden),
          hasRecent: !!document.querySelector('#v2searchrecent'),
          chipCount: chips.length,
          words: words.join('|'),
          label: lbl?lbl.textContent.trim():''
        };
      })()`);
      rec('S1', '首次打开：热门 chips 5 个、无最近搜索区块',
        s.open && s.hasRecent === false && s.chipCount === 5 && s.label.length > 0,
        JSON.stringify(s));
    }

    // ── S2 点热门词「AI」→ 填充 + 出结果 + 落库 ──
    await J(page, `(function(){
      var c=document.querySelector('#v2searchfoot .v2-search-chip[data-q="AI"]');
      if(c) c.click(); return 1;
    })()`);
    await wait(1100);
    {
      const s = await J(page, `(function(){
        var input=document.querySelector('#v2searchinput');
        var items=document.querySelectorAll('#v2searchlist .v2-search-item');
        var stored=[]; try{stored=JSON.parse(localStorage.getItem('aihot_search_recent_v1')||'[]')}catch(e){}
        return { val: input?input.value:'', hits: items.length, stored: stored.join('|') };
      })()`);
      rec('S2', '点热门词：输入框填充 + 有结果 + localStorage 记录',
        s.val === 'AI' && s.hits > 0 && s.stored.split('|')[0] === 'AI',
        JSON.stringify(s));
    }

    // ── S3 关闭重开：最近搜索出现 ──
    await J(page, `(function(){ var c=document.querySelector('#v2searchclose'); if(c) c.click(); return 1 })()`);
    await wait(250);
    await J(page, `(function(){ var b=document.querySelector('#v2searchbtn'); if(b) b.click(); return 1 })()`);
    await wait(350);
    {
      const s = await J(page, `(function(){
        var recent=document.querySelector('#v2searchrecent');
        var recChips=recent?recent.querySelectorAll('.v2-search-chip'):[];
        var hotChips=document.querySelectorAll('#v2searchfoot .v2-search-chip.is-hot');
        var lbl=document.querySelector('#v2searchfoot .v2-search-hot-label');
        return {
          hasRecent: !!recent,
          recentCount: recChips.length,
          recentWords: recChips.length?recChips[0].getAttribute('data-q'):'',
          hotCount: hotChips.length,
          label: lbl?lbl.textContent.trim():''
        };
      })()`);
      rec('S3', '重开面板：最近搜索出现且热门搜索并存',
        s.hasRecent && s.recentCount === 1 && s.recentWords === 'AI' && s.hotCount === 5 && s.label === '热门搜索',
        JSON.stringify(s));
    }

    // ── S4 再搜「基金」→ 最近优先 ──
    await J(page, `(async function(){
      var i=document.querySelector('#v2searchinput');
      i.value='基金'; i.dispatchEvent(new Event('input',{bubbles:true}));
      await new Promise(function(r){setTimeout(r,900)});
      return 1;
    })()`);
    {
      const s = await J(page, `(async function(){
        var i=document.querySelector('#v2searchinput');
        i.value=''; i.dispatchEvent(new Event('input',{bubbles:true}));
        await new Promise(function(r){setTimeout(r,250)});
        var stored=[]; try{stored=JSON.parse(localStorage.getItem('aihot_search_recent_v1')||'[]')}catch(e){}
        return { stored: stored.join('|'), n: stored.length };
      })()`);
      rec('S4', '第二次搜索：最近搜索 2 条且最近优先',
        s.n === 2 && s.stored.split('|')[0] === '基金' && s.stored.split('|')[1] === 'AI',
        JSON.stringify(s));
    }

    // ── S5 单条删除 ──
    {
      const s = await J(page, `(async function(){
        var x=document.querySelector('#v2searchrecent .v2-search-chip-x[data-del="AI"]');
        if(x) x.click();
        await new Promise(function(r){setTimeout(r,250)});
        var stored=[]; try{stored=JSON.parse(localStorage.getItem('aihot_search_recent_v1')||'[]')}catch(e){}
        var chips=document.querySelectorAll('#v2searchrecent .v2-search-chip');
        return { stored: stored.join('|'), chips: chips.length, hasAI: !!document.querySelector('#v2searchrecent .v2-search-chip[data-q="AI"]') };
      })()`);
      rec('S5', '单条 ✕ 删除：只删该条，其余保留',
        s.stored === '基金' && s.chips === 1 && s.hasAI === false,
        JSON.stringify(s));
    }

    // ── S6 清空全部 ──
    {
      const s = await J(page, `(async function(){
        var c=document.querySelector('#v2searchrecentclear');
        if(c) c.click();
        await new Promise(function(r){setTimeout(r,250)});
        var stored=[]; try{stored=JSON.parse(localStorage.getItem('aihot_search_recent_v1')||'[]')}catch(e){}
        return {
          hasRecent: !!document.querySelector('#v2searchrecent'),
          storedN: stored.length,
          hotCount: document.querySelectorAll('#v2searchfoot .v2-search-chip.is-hot').length
        };
      })()`);
      rec('S6', '清空按钮：最近搜索区块消失 + 热门仍在 + 存储清空',
        s.hasRecent === false && s.storedN === 0 && s.hotCount === 5,
        JSON.stringify(s));
    }

    // ── S7 空结果态：友好提示 + 可点 chips ──
    {
      const s = await J(page, `(async function(){
        var i=document.querySelector('#v2searchinput');
        i.value='zzzz不存在的词zzzz'; i.dispatchEvent(new Event('input',{bubbles:true}));
        await new Promise(function(r){setTimeout(r,900)});
        var empty=document.querySelector('#v2searchfoot .v2-search-empty');
        var chips=document.querySelectorAll('#v2searchfoot .v2-search-empty-hint .v2-search-chip');
        var stored=[]; try{stored=JSON.parse(localStorage.getItem('aihot_search_recent_v1')||'[]')}catch(e){}
        return {
          hasEmpty: !!empty,
          text: empty?empty.textContent.replace(/\\s+/g,' ').trim().slice(0,60):'',
          chips: chips.length,
          storedN: stored.length
        };
      })()`);
      rec('S7', '空结果态：没找到提示 + 5 个可点 chips + 不污染历史',
        s.hasEmpty && s.text.indexOf('没找到') >= 0 && s.chips === 5 && s.storedN === 0,
        JSON.stringify(s));
    }

    // ── S8 430px 移动端：chips 不横向溢出 ──
    {
      await page.cdp('Emulation.setDeviceMetricsOverride', {
        width: 430, height: 932, deviceScaleFactor: 3, mobile: true,
      });
      await J(page, `(async function(){
        var b=document.querySelector('#v2searchbtn');
        var p=document.querySelector('#v2searchpanel');
        if(p && p.hidden && b) b.click();
        var i=document.querySelector('#v2searchinput');
        if(i){ i.value=''; i.dispatchEvent(new Event('input',{bubbles:true})); }
        await new Promise(function(r){setTimeout(r,400)});
        return 1;
      })()`);
      const s = await J(page, `(function(){
        var foot=document.querySelector('#v2searchfoot');
        var p=document.querySelector('#v2searchpanel');
        var chips=document.querySelectorAll('#v2searchfoot .v2-search-chip');
        var minH=999;
        for(var k=0;k<chips.length;k++){
          var h=chips[k].getBoundingClientRect().height;
          if(h>0 && h<minH) minH=h;
        }
        return {
          footOverflow: foot?(foot.scrollWidth-foot.clientWidth):-1,
          panelOverflow: p?(p.scrollWidth-p.clientWidth):-1,
          chips: chips.length,
          minChipH: Math.round(minH),
          panelW: p?Math.round(p.getBoundingClientRect().width):0
        };
      })()`);
      rec('S8', '430px：chips 无横向溢出且触控高度达标',
        s.footOverflow <= 0 && s.panelOverflow <= 0 && s.chips >= 5 && s.minChipH >= 32,
        JSON.stringify(s));
    }

    const pass = results.filter((r) => r.pass).length;
    const out = { ts: new Date().toISOString(), pass, total: results.length, results };
    require('fs').writeFileSync(__dirname + '/verify_f1_report.json', JSON.stringify(out, null, 2));
    console.log('VERIFY-F1 TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
  } catch (e) {
    console.log('EXCEPTION: ' + (e && e.stack || e));
  } finally {
    try { await chrome.close(); } catch (e2) {}
  }
})();
