// verify_c3.js — 搜索分类筛选（C3）验证
//
// 场景：
//   S1 有结果时分类栏出现：含「全部」+ 至少 2 个分类 chip
//   S2 分类 chips 计数之和 = 「全部」计数（统计一致性）
//   S3 点某分类 → 提示显示「已筛选「X」」，列表项数 ≤ 全部
//   S4 点「全部」→ 提示恢复「共 N 条」
//   S5 该分类无命中 → 提示换分类（不白屏）
//   S6 关闭重开（输入为空）→ 分类栏隐藏
//   S7 430px：分类栏横向可滚且不撑破面板宽度
//   S8 索引 day 字段已修（monthly 页 day 形如 YYYY-MM，不再是纯年份）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const HOME = '/web/index.html';

const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function J(page, expr) { const r = await page.eval(expr); return (r && r.__exc) ? { __exc: r.__exc } : r; }

(async () => {
  let t = null;
  try {
    t = await cdp.open(ORIGIN + HOME, {
      port: 9890 + (process.pid % 30),
      profile: '/tmp/_vc3_' + Date.now(),
      viewport: { width: 1440, height: 900 }, settleMs: 3000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await wait(500);

    // 打开面板并搜索一个跨分类的词
    const s0 = await J(page, `(async function(){
      var b=document.getElementById('v2searchbtn'); if(b) b.click();
      await new Promise(function(r){setTimeout(r,400)});
      var i=document.getElementById('v2searchinput');
      if(!i) return {err:'no-input'};
      i.value='AI';
      i.dispatchEvent(new Event('input',{bubbles:true}));
      // 等索引加载 + 结果渲染
      var t0=Date.now();
      while(Date.now()-t0<15000){
        var chips=document.querySelectorAll('#v2searchcats .v2-cat-chip');
        if(chips.length>=2) break;
        await new Promise(function(r){setTimeout(r,300)});
      }
      await new Promise(function(r){setTimeout(r,400)});
      var cats=document.getElementById('v2searchcats');
      var all=document.querySelectorAll('#v2searchcats .v2-cat-chip');
      var nums=[];
      for(var k=0;k<all.length;k++){
        var m=(all[k].textContent||'').match(/(\\d+)\\s*$/);
        nums.push(m?parseInt(m[1],10):-1);
      }
      return {
        panelOpen: !document.getElementById('v2searchpanel').hidden,
        catsHidden: cats?cats.hidden:null,
        chipCount: all.length,
        labels: [].map.call(all,function(x){return x.textContent.replace(/\\s+/g,' ').trim()}).join('|'),
        nums: nums,
        listItems: document.querySelectorAll('#v2searchlist .v2-search-item').length
      };
    })()`);

    rec('S1', '有结果时分类栏出现：含「全部」+ ≥2 个分类 chip',
      s0.panelOpen && s0.catsHidden === false && s0.chipCount >= 3 && s0.listItems > 0,
      JSON.stringify(s0));

    rec('S2', '分类计数一致性：「全部」计数 = 各分类计数之和',
      (() => {
        if (!s0.nums || s0.nums.length < 2) return false;
        const total = s0.nums[0];
        const sum = s0.nums.slice(1).filter((n) => n > 0).reduce((a, b) => a + b, 0);
        return total > 0 && total === sum;
      })(),
      JSON.stringify({ nums: s0.nums }));

    // 点第一个真实分类（跳过「全部」）
    const s3 = await J(page, `(async function(){
      var all=document.querySelectorAll('#v2searchcats .v2-cat-chip');
      if(all.length<2) return {err:'no-cat'};
      var target=all[1];
      var catKey=target.getAttribute('data-cat');
      var catText=target.textContent.replace(/\\s+/g,' ').trim();
      target.click();
      await new Promise(function(r){setTimeout(r,500)});
      var tip=document.querySelector('#v2searchfoot .v2-search-tip');
      var on=document.querySelectorAll('#v2searchcats .v2-cat-chip.is-on');
      return {
        catKey: catKey, catText: catText,
        tip: tip?tip.textContent.trim():'',
        onCount: on.length,
        onText: on.length?on[0].textContent.replace(/\\s+/g,' ').trim():'',
        listItems: document.querySelectorAll('#v2searchlist .v2-search-item').length
      };
    })()`);

    rec('S3', '点分类：提示含「已筛选」+ 该 chip 高亮唯一 + 列表有结果',
      !s3.err && /已筛选/.test(s3.tip) && s3.onCount === 1 && s3.listItems > 0,
      JSON.stringify(s3));

    const s4 = await J(page, `(async function(){
      var allBtn=document.querySelector('#v2searchcats .v2-cat-chip[data-cat=""]');
      if(!allBtn) return {err:'no-all'};
      allBtn.click();
      await new Promise(function(r){setTimeout(r,500)});
      var tip=document.querySelector('#v2searchfoot .v2-search-tip');
      // 注意：renderCatBar 会重建分类栏 innerHTML，点击前的 allBtn 引用已脱离文档，
      // 必须重新查询新节点再判复用态（踩过：拿旧节点判 class 恒为 false）
      var allBtn2=document.querySelector('#v2searchcats .v2-cat-chip[data-cat=""]');
      return {
        tip: tip?tip.textContent.trim():'',
        onCount: document.querySelectorAll('#v2searchcats .v2-cat-chip.is-on').length,
        allOn: allBtn2?allBtn2.classList.contains('is-on'):false
      };
    })()`);

    rec('S4', '点「全部」：提示恢复「共 N 条」且「全部」高亮',
      !s4.err && /^共\s*\d+\s*条/.test(s4.tip) && s4.allOn === true && s4.onCount === 1,
      JSON.stringify(s4));

    // S5：窄查询词 + 各分类遍历，验证「0 命中」时给出换分类提示而非白屏
    const s5 = await J(page, `(async function(){
      var i=document.getElementById('v2searchinput');
      i.value='Codex'; i.dispatchEvent(new Event('input',{bubbles:true}));
      var t0=Date.now();
      while(Date.now()-t0<12000){
        if(document.querySelectorAll('#v2searchcats .v2-cat-chip').length>=2) break;
        await new Promise(function(r){setTimeout(r,300)});
      }
      await new Promise(function(r){setTimeout(r,400)});
      var chips=[].slice.call(document.querySelectorAll('#v2searchcats .v2-cat-chip'));
      var rows=[];
      for(var k=1;k<chips.length;k++){
        var cat=chips[k].getAttribute('data-cat');
        chips[k].click();
        await new Promise(function(r){setTimeout(r,320)});
        var tipEl=document.querySelector('#v2searchfoot .v2-search-tip');
        var tip=tipEl?tipEl.textContent.trim():'';
        var n=document.querySelectorAll('#v2searchlist .v2-search-item').length;
        rows.push({cat:cat, n:n, tip:tip.slice(0,40), hasFilterText:/已筛选/.test(tip), hasFallbackText:/换个分类/.test(tip)});
      }
      var allBtn=document.querySelector('#v2searchcats .v2-cat-chip[data-cat=""]');
      if(allBtn) allBtn.click();
      await new Promise(function(r){setTimeout(r,300)});
      return {rows:rows, zeroRows:rows.filter(function(x){return x.n===0}).length};
    })()`);

    rec('S5', '窄词下逐分类切换：有结果则「已筛选」，0 命中则提示「换个分类」（无白屏）',
      !s5.err && Array.isArray(s5.rows) && s5.rows.length > 0 &&
      s5.rows.every((r) => (r.n > 0 && r.hasFilterText) || (r.n === 0 && r.hasFallbackText)),
      JSON.stringify(s5));

    // S6：关闭重开，输入为空 → 分类栏隐藏
    const s6 = await J(page, `(async function(){
      var c=document.getElementById('v2searchclose'); if(c) c.click();
      await new Promise(function(r){setTimeout(r,300)});
      var b=document.getElementById('v2searchbtn'); if(b) b.click();
      await new Promise(function(r){setTimeout(r,500)});
      var cats=document.getElementById('v2searchcats');
      return {
        hidden: cats?cats.hidden:null,
        chipCount: document.querySelectorAll('#v2searchcats .v2-cat-chip').length,
        idleShown: !!document.querySelector('#v2searchfoot .v2-search-hot-label')
      };
    })()`);

    rec('S6', '关闭重开（输入为空）：分类栏隐藏 + 空态引导显示',
      s6.hidden === true && s6.chipCount === 0 && s6.idleShown === true,
      JSON.stringify(s6));

    // S7：430px
    await page.cdp('Emulation.setDeviceMetricsOverride', {
      width: 430, height: 932, deviceScaleFactor: 3, mobile: true,
    });
    const s7 = await J(page, `(async function(){
      var i=document.getElementById('v2searchinput');
      i.value='AI'; i.dispatchEvent(new Event('input',{bubbles:true}));
      var t0=Date.now();
      while(Date.now()-t0<12000){
        if(document.querySelectorAll('#v2searchcats .v2-cat-chip').length>=2) break;
        await new Promise(function(r){setTimeout(r,300)});
      }
      await new Promise(function(r){setTimeout(r,400)});
      var cats=document.getElementById('v2searchcats');
      var panel=document.getElementById('v2searchpanel');
      var chip=cats?cats.querySelector('.v2-cat-chip'):null;
      return {
        catsW: cats?Math.round(cats.getBoundingClientRect().width):-1,
        catsOverflow: cats? (cats.scrollWidth-cats.clientWidth) : -1,
        panelW: panel?Math.round(panel.getBoundingClientRect().width):-1,
        docOverflow: document.documentElement.scrollWidth-document.documentElement.clientWidth,
        chipH: chip?Math.round(chip.getBoundingClientRect().height):-1,
        catsRight: cats?Math.round(cats.getBoundingClientRect().right):-1,
        viewportW: document.documentElement.clientWidth
      };
    })()`);

    rec('S7', '430px：分类栏在面板内、可横向滚动、chip 高度≥28、无整页溢出',
      s7.catsW > 0 && s7.catsRight <= s7.viewportW && s7.docOverflow <= 0 &&
      s7.chipH >= 28 && s7.panelW > 0,
      JSON.stringify(s7));

    // S8：day 字段数据质量（直接读索引）
    const s8 = await J(page, `(async function(){
      var r=await fetch('/web/data/search-index.json',{cache:'no-cache'});
      var j=await r.json();
      var items=(j.i||j.items)||[];
      var monthly=items.filter(function(x){return (x.url||'').indexOf('ai-news-monthly')>=0});
      var badYearOnly=items.filter(function(x){return x.day && /^20\\d{2}$/.test(String(x.day))});
      return {
        total: items.length,
        monthlyDays: monthly.map(function(x){return x.day}),
        yearOnly: badYearOnly.length,
        gzHint: 'see report'
      };
    })()`);

    rec('S8', '索引 day 修复：月度归档为 YYYY-MM、无纯年份残留',
      s8.total > 1000 && s8.yearOnly === 0 &&
      s8.monthlyDays.every((d) => /^\d{4}-\d{2}$/.test(String(d))),
      JSON.stringify(s8));

    const pass = results.filter((r) => r.pass).length;
    require('fs').writeFileSync(__dirname + '/verify_c3_report.json',
      JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results }, null, 2));
    console.log('VERIFY-C3 TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
  } catch (e) {
    console.log('EXCEPTION: ' + (e && e.stack || e));
  } finally {
    if (t) { try { await t.chrome.close(); } catch (e2) {} }
  }
})();
