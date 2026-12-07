// qa_buttons_e2e.js — 首页全按钮功能级 E2E（#458，v3 修正版）
//
// v3 修正（基于 v2 实测定 DOM）：
//   F: J() 不再包 JSON.stringify——async IIFE 被 stringify 会得 "{}"
//      （Promise 无可枚举属性）。页面表达式自负序列化。
//   H: v2-export 无 download 属性（JS 点击时动态建 <a download>），断言按钮可用即可
//   I: 首页已无 details.v2-fold（P0-2 后 mp 折叠移除）→ 未检出记 SKIP 不判 FAIL
//   J: 「复制链接」实为分享按钮 .v2-share（复制在 share.js）
//   K: 返回顶部是 <a id="v2top">；scrollTo 需 behavior:'instant'（CSS smooth 会截断）
//   L: 抽屉判据 = #v2navdrawer 的 hidden 属性 + toggle aria-expanded
//
// 输出：_qa/qa_buttons_e2e_report.json + .md
const cdp = (() => {
  const candidates = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of candidates) {
    try { return require(c); } catch (e) { /* try next */ }
  }
  throw new Error('找不到 cdp_util.js');
})();
const fs = require('fs');
const path = require('path');

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

/** 页面表达式直接 evaluate（表达式自负返回；同步侧用 JSON.stringify 包裹防大对象截断） */
async function J(page, expr) {
  const r = await page.eval(expr);
  if (r && r.__exc) return { __exc: r.__exc };
  return r;
}

(async () => {
  const { chrome, page } = await cdp.open(BASE, {
    port: 9460 + (process.pid % 90),
    profile: __dirname + '/_chrome_qbe_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 4000,
  });

  try {
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(async function(){
      var t0=Date.now();
      while(Date.now()-t0<12000){
        if(document.querySelectorAll('.v2-card').length>0) break;
        await new Promise(r=>setTimeout(r,300));
      }
    })()`);
    await wait(600);

    // ═══════════════ A. 分区导航 ×5（stats/more 已降级）═══════════════
    {
      const d = await J(page, `JSON.stringify((function(){
        var out=[];
        var btns=[].slice.call(document.querySelectorAll('.v2-seg .v2-seg-btn[data-pane]'));
        btns.forEach(function(b){
          var pane=b.getAttribute('data-pane');
          b.click();
          var paneEl=document.querySelector('.v2-pane[data-pane="'+pane+'"]');
          out.push({pane:pane,
            on: paneEl?paneEl.classList.contains('is-on'):false,
            aria: b.getAttribute('aria-selected'),
            cards: paneEl?paneEl.querySelectorAll('.v2-card').length:0});
        });
        var def=document.querySelector('.v2-seg-btn[data-pane="cats"]');
        if(def) def.click();
        return out;
      })())`);
      const arr = JSON.parse(d);
      const bad = arr.filter(x => !x.on || x.aria !== 'true');
      // 2026-10-20：more 已恢复为第 6 个主导航 tab（stats 仍走抽屉/页脚）
      rec('A', '分区导航：6 个 seg-btn 点击后面板激活+aria 同步',
        arr.length === 6 && bad.length === 0,
        '共 ' + arr.length + '；异常 ' + bad.length + (bad.length ? ' -> ' + JSON.stringify(bad.map(x=>x.pane)) : '') + '；' + arr.map(x=>x.pane+':'+x.cards).join(' '));
    }

    // ═══════════════ B. 榜单 tabs ×16 ═══════════════
    {
      const d = await J(page, `JSON.stringify((function(){
        var seg=document.querySelector('.v2-seg-btn[data-pane="rank"]');
        if(seg) seg.click();
        var out=[];
        var tabs=[].slice.call(document.querySelectorAll('.v2-rank-tab'));
        tabs.forEach(function(t){
          t.click();
          out.push({board:t.getAttribute('data-rank-board'),
            on:t.classList.contains('is-on'),
            aria:t.getAttribute('aria-selected')});
        });
        return out;
      })())`);
      const arr = JSON.parse(d);
      const bad = arr.filter(x => !x.on || x.aria !== 'true');
      rec('B', '榜单切换：16 个 rank-tab 点击后选中态+aria 迁移',
        arr.length === 16 && bad.length === 0,
        '共 ' + arr.length + '；未选中 ' + bad.length + '；boards=' + arr.map(x=>x.board).join(','));
    }

    // ═══════════════ C. 二级子类 tab 全分类 ═══════════════
    {
      const d = await J(page, `JSON.stringify((function(){
        var out=[];
        var panes=[].slice.call(document.querySelectorAll('.v2-pane[data-cat]'));
        panes.forEach(function(p){
          var cat=p.getAttribute('data-cat');
          var tabs=[].slice.call(p.querySelectorAll('.v2-tabs .v2-tab'));
          if(!tabs.length) return;
          var t=tabs[tabs.length-1];
          var sub=t.getAttribute('data-sub')||'';
          var before=p.querySelectorAll('.v2-cat-sec:not([hidden])').length;
          t.click();
          out.push({cat:cat,sub:sub,
            on:t.classList.contains('is-on'),
            before:before,
            after:p.querySelectorAll('.v2-cat-sec:not([hidden])').length});
        });
        return out;
      })())`);
      const arr = JSON.parse(d);
      const bad = arr.filter(x => !x.on || x.after === 0);
      rec('C', '子类筛选：各分类 tab 点击后 sec 过滤+选中态',
        arr.length > 0 && bad.length === 0,
        '覆盖 ' + arr.length + ' 个分类；异常 ' + bad.length + (bad.length?' -> '+JSON.stringify(bad.map(x=>x.cat)):'') + '；' + arr.slice(0,5).map(x=>x.cat+' '+x.before+'→'+x.after).join(' | '));
    }

    // ═══════════════ D. 排版模式（sessionStorage） ═══════════════
    {
      const d = await J(page, `JSON.stringify((function(){
        var out={};
        var seg=document.querySelector('.v2-seg-btn[data-pane="cats"]');
        if(seg) seg.click();
        var lb=document.querySelector('.v2-mode-btn[data-mode="list"]');
        lb.click();
        out.afterList=document.documentElement.getAttribute('data-view');
        out.ssList=(function(){try{return sessionStorage.getItem('aihot_v2_view')}catch(e){return 'ERR'}})();
        out.aria=lb.getAttribute('aria-pressed');
        var gb=document.querySelector('.v2-mode-btn[data-mode="grid"]');
        gb.click();
        out.afterGrid=document.documentElement.getAttribute('data-view');
        out.ssGrid=(function(){try{return sessionStorage.getItem('aihot_v2_view')}catch(e){return 'ERR'}})();
        out.ariaG=gb.getAttribute('aria-pressed');
        return out;
      })())`);
      const o = JSON.parse(d);
      rec('D', '排版模式：list/grid 切换 → data-view+sessionStorage+aria',
        o.afterList === 'list' && o.afterGrid === 'grid' && o.ssList === 'list' && o.ssGrid === 'grid' && o.aria === 'true' && o.ariaG === 'true',
        'list→' + o.afterList + '(ss=' + o.ssList + ',aria=' + o.aria + ')；grid→' + o.afterGrid + '(ss=' + o.ssGrid + ',aria=' + o.ariaG + ')');
    }

    // ═══════════════ E. 主题循环 + 持久化 ═══════════════
    {
      // #476 2026-11-12：深浅色已收进「外观」面板，先展开再点三次。
      // 断言本意（三次点击循环出三种模式 + 持久化）完全保留。
      const d = await J(page, `JSON.stringify((function(){
        var seq=[];
        var a=document.querySelector('[data-v2-appearance-btn]');
        if(!a) return {seq:[], err:'no-appearance-btn'};
        if(a.getAttribute('aria-expanded')!=='true') a.click();
        var b=document.querySelector('.v2-appearance-panel:not([hidden]) [data-v2-theme-btn]');
        if(!b) return {seq:[], err:'no-theme-btn in panel'};
        for(var i=0;i<3;i++){ b.click(); seq.push(document.documentElement.getAttribute('data-theme-mode')); }
        return {seq:seq};
      })())`);
      const o = JSON.parse(d);
      const distinct = new Set(o.seq).size;
      rec('E1', '主题按钮：3 次点击循环 3 种模式', distinct >= 3,
        '序列 ' + JSON.stringify(o.seq) + ' distinct=' + distinct);
      await page.goto(BASE, 3500);
      const d2 = await J(page, `JSON.stringify({mode:document.documentElement.getAttribute('data-theme-mode')})`);
      const o2 = JSON.parse(d2);
      rec('E2', '主题持久化：reload 后保持点击后的模式',
        o2.mode && o.seq.indexOf(o2.mode) >= 0,
        'reload 后 mode=' + o2.mode + '（末位=' + o.seq[o.seq.length - 1] + '）');
      await page.eval(`(function(){ try{localStorage.setItem('aihot_theme_v3','dark')}catch(e){} })()`);
      await page.goto(BASE, 3500);
      await page.eval(`(async function(){
        var t0=Date.now();
        while(Date.now()-t0<12000){
          if(document.querySelectorAll('.v2-card').length>0) break;
          await new Promise(r=>setTimeout(r,300));
        }
      })()`);
      await wait(400);
    }

    // ═══════════════ F. 搜索四态（async IIFE 裸奔，不包 stringify） ═══════════════
    // #464 2026-10-18 重构：打开面板即预取索引（不再 hover 才取），
    // 输入未就绪时队列化查询。真实用户行为 = 打开即输入 → 轮询等命中。
    // 旧逻辑「等共 N 条 tip」在未输入时永不出现 → 白等 12s → 间歇 FAIL 已消除。
    {
      const d = await J(page, `(async function(){
        var out={};
        var panel=document.querySelector('.v2-search-panel');
        var isOpen=function(){ return panel && !panel.hidden && getComputedStyle(panel).display!=='none'; };
        out.initialOpen=isOpen();
        if(!isOpen()){ document.querySelector('.v2-search-btn').click(); await new Promise(r=>setTimeout(r,100)); }
        out.open=isOpen();
        var input=document.querySelector('.v2-search-panel input');
        out.hasInput=!!input;
        out.busyOnOpen=panel.getAttribute('aria-busy');   // #464：未就绪时应为 "true"
        // 打开即输入（真实用户行为），未就绪时搜索会队列化，就绪后自动出结果
        if(input){
          input.value='AI 新闻';
          input.dispatchEvent(new Event('input',{bubbles:true}));
          var t0=Date.now();
          while(Date.now()-t0<12000){          // 轮询等命中（含索引就绪+队列化查询）
            out.hits=document.querySelectorAll('.v2-search-panel .v2-search-item').length;
            if(out.hits>0) break;
            await new Promise(r=>setTimeout(r,200));
          }
          out.indexReadyMs=Date.now()-t0;
          out.tip=(document.querySelector('.v2-search-panel .v2-search-tip')||{}).textContent||'';
          out.busyAfterReady=panel.getAttribute('aria-busy');
        }
        if(input){
          input.value='zzz不存在的词zzz';
          input.dispatchEvent(new Event('input',{bubbles:true}));
          await new Promise(r=>setTimeout(r,600));
          out.emptyItems=document.querySelectorAll('.v2-search-panel .v2-search-item').length;
          out.empty=out.emptyItems===0;
        }
        if(input){
          input.value='';
          input.dispatchEvent(new Event('input',{bubbles:true}));
          await new Promise(r=>setTimeout(r,600));
          out.cleared=document.querySelectorAll('.v2-search-panel .v2-search-item').length;
        }
        return out;
      })()`);
      rec('F', '搜索：打开即输入→命中；空态/清空 四态功能正常',
        d && d.open === true && d.hasInput === true && d.hits > 0 && d.empty === true && d.cleared === 0 &&
          (d.busyOnOpen === 'true' || d.busyOnOpen === 'false') && d.busyAfterReady === 'false',
        JSON.stringify(d || {}).slice(0, 340));
    }

    // ═══════════════ G. 分页（多页 sec 实证） ═══════════════
    {
      const d = await J(page, `JSON.stringify((function(){
        var out={};
        var navs=[].slice.call(document.querySelectorAll('.v2-pager'));
        var target=null;
        navs.forEach(function(n){
          var t=parseInt(n.getAttribute('data-total')||'1',10)||1;
          if(t>=2 && !target) target=n;
        });
        out.total=target?target.getAttribute('data-total'):'(none)';
        if(target){
          var sec=target.closest('.v2-cat-sec');
          out.sec=sec?sec.id:'';
          var grids=sec.querySelectorAll('.v2-grid[data-page]');
          out.grids=grids.length;
          out.beforeCur=target.getAttribute('data-cur');
          var p2=target.querySelector('.v2-page[data-page="2"]');
          out.hasPage2=!!p2;
          if(p2) p2.click();
        }
        return out;
      })())`);
      const o = JSON.parse(d);
      await wait(500);
      const d2 = await J(page, `JSON.stringify((function(){
        var navs=[].slice.call(document.querySelectorAll('.v2-pager'));
        var target=null;
        navs.forEach(function(n){ var t=parseInt(n.getAttribute('data-total')||'1',10)||1; if(t>=2 && !target) target=n; });
        if(!target) return {err:'no-target'};
        var sec=target.closest('.v2-cat-sec');
        var grids=sec.querySelectorAll('.v2-grid[data-page]');
        return {cur:target.getAttribute('data-cur'),
          visible:Array.prototype.filter.call(grids,function(g){return !g.hidden}).length};
      })())`);
      const o2 = JSON.parse(d2);
      rec('G', '分页：多页 sec 点第 2 页 → data-cur=2 + 单 grid 可见',
        o.total && o.hasPage2 && o2.cur === '2' && o2.visible === 1,
        'sec=' + o.sec + ' total=' + o.total + ' grids=' + o.grids + ' after(cur=' + o2.cur + ',vis=' + o2.visible + ')');
    }

    // ═══════════════ H. 签到三操作 ═══════════════
    {
      const d = await J(page, `JSON.stringify((function(){
        var out={};
        var cb=document.querySelector('.v2-btn[data-site-id]');
        out.hasBtn=!!cb;
        if(cb){
          out.beforeText=cb.textContent.trim().slice(0,24);
          cb.click();
          out.afterText=cb.textContent.trim().slice(0,24);
          out.doneCls=cb.classList.contains('is-done');
          out.ls=(function(){try{return !!localStorage.getItem('aihot_checkin_v1')}catch(e){return 'ERR'}})();
        }
        var ex=document.querySelector('.v2-export');
        out.exportExists=!!ex;
        var rs=document.querySelector('.v2-reset');
        out.hasReset=!!rs;
        if(rs){
          window.confirm=function(){return true;};
          rs.click();
          out.afterResetLs=(function(){try{return !!localStorage.getItem('aihot_checkin_v1')}catch(e){return 'ERR'}})();
        }
        return out;
      })())`);
      const o = JSON.parse(d);
      rec('H', '签到：点击→已签态+localStorage；重置清库；导出按钮在位',
        o.hasBtn === true && o.afterText.indexOf('已签') >= 0 && o.doneCls === true && o.ls === true && o.afterResetLs === false && o.exportExists === true,
        JSON.stringify(o).slice(0, 320));
    }

    // ═══════════════ I. 折叠 fold（未检出记 SKIP） ═══════════════
    {
      const d = await J(page, `JSON.stringify((function(){
        var out=[];
        var folds=[].slice.call(document.querySelectorAll('details.v2-fold, details'));
        folds.slice(0,3).forEach(function(f){
          var sum=f.querySelector('summary');
          var before=f.open;
          if(sum) sum.click();
          out.push({id:f.id||f.className||'(anon)',before:before,after:f.open,
            items:f.querySelectorAll('li, a, .v2-card').length});
        });
        return out;
      })())`);
      const arr = JSON.parse(d);
      if (arr.length === 0) {
        rec('I', '折叠 fold：首页折叠块检测', true,
          'SKIP：首页未检出 details 折叠块（P0-2 去重后 mp 折叠已移除，archive 默认仅最近月报卡）——观察项不计失败');
      } else {
        const bad = arr.filter(x => x.before === x.after);
        rec('I', '折叠 fold：summary 点击后 open 状态翻转',
          bad.length === 0,
          '抽 ' + arr.length + '；异常 ' + bad.length + '；' + arr.map(x=>x.id+':'+x.before+'→'+x.after+'('+x.items+')').join(' '));
      }
    }

    // ═══════════════ J. 分享/复制反馈 ═══════════════
    {
      const d = await J(page, `JSON.stringify((function(){
        var out={};
        var b=document.querySelector('.v2-share');
        out.found=!!b;
        if(b){
          b.click();
          out.tip=/复制|已复|成功|链接/.test(document.body.innerText.slice(-3000));
        }
        return out;
      })())`);
      const o = JSON.parse(d);
      rec('J', '分享按钮：点击后有 toast/复制反馈', o.found === true && o.tip === true, JSON.stringify(o));
    }

    // ═══════════════ K. 返回顶部 ═══════════════
    // 实测定：可滚高度取决于当前激活分类（news 仅 11 篇时 docH=1676）——
    // 滚到页面实际底部而非固定 3000
    {
      await page.eval(`(function(){
        var panel=document.querySelector('.v2-search-panel');
        if(panel && !panel.hidden){
          var cl=document.querySelector('.v2-search-close');
          if(cl) cl.click();
        }
      })()`);
      await wait(400);
      await page.eval(`window.scrollTo({top:document.documentElement.scrollHeight, behavior:'instant'})`);
      await wait(500);
      const d = await J(page, `JSON.stringify((function(){
        var out={};
        out.before=window.scrollY;
        out.docH=document.documentElement.scrollHeight;
        var t=document.getElementById('v2top');
        out.found=!!t;
        if(t) t.click();
        return out;
      })())`);
      const o = JSON.parse(d);
      await wait(1600);
      const d2 = await J(page, `JSON.stringify({after:window.scrollY})`);
      const o2 = JSON.parse(d2);
      rec('K', '返回顶部：滚到底部后点击回到顶部',
        o.before > 300 && o2.after < 50,
        'before=' + o.before + ' after=' + o2.after + ' docH=' + o.docH + ' found=' + o.found);
    }

    // ═══════════════ L. 移动端抽屉 ═══════════════
    {
      await page.setViewport(430, 932, 2, true);
      await wait(800);
      const d = await J(page, `JSON.stringify((function(){
        var out={};
        var tg=document.getElementById('v2navtoggle');
        var dr=document.getElementById('v2navdrawer');
        out.tgFound=!!tg; out.drFound=!!dr;
        if(tg&&dr){
          out.initialHidden=dr.hidden;
          tg.click();
          out.afterOpenHidden=dr.hidden;
          out.ariaOpen=tg.getAttribute('aria-expanded');
          out.paneEntries=document.querySelectorAll('[data-v2-drawer-pane]').length;
          out.rowEntries=document.querySelectorAll('.v2-drawer-row').length;
          tg.click();
          out.afterCloseHidden=dr.hidden;
          out.ariaClose=tg.getAttribute('aria-expanded');
        }
        return out;
      })())`);
      const o = JSON.parse(d);
      rec('L', '移动端抽屉：navtoggle 可开可关，入口已注入',
        o.tgFound === true && o.drFound === true && o.afterOpenHidden === false && o.afterCloseHidden === true && o.rowEntries > 0,
        JSON.stringify(o) + (o.paneEntries === 0 ? ' ⚠️ 分区入口缺失（仅分类）' : ''));
    }

    // ═══════════════ M. 锚点路由 ═══════════════
    {
      const d = await J(page, `JSON.stringify((function(){
        var out={};
        var a=document.querySelector('a[href^="#"]');
        out.found=!!a;
        if(a){
          out.href=a.getAttribute('href');
          a.click();
          out.afterHash=location.hash;
        }
        return out;
      })())`);
      const o = JSON.parse(d);
      rec('M', '锚点路由：hash 内链点击后 location.hash 更新',
        o.found === true && o.afterHash === o.href, JSON.stringify(o));
    }

  } finally {
    await chrome.close();
  }

  // ═══════════════ 汇总 ═══════════════
  const pass = results.filter(r => r.pass).length;
  const fail = results.filter(r => !r.pass).length;
  console.log('\n' + '='.repeat(60));
  console.log('BUTTONS-E2E TOTAL=' + results.length + '  PASS=' + pass + '  FAIL=' + fail);
  fs.writeFileSync(path.join(__dirname, 'qa_buttons_e2e_report.json'),
    JSON.stringify({ total: results.length, pass, fail, results, at: new Date().toISOString() }, null, 2));
  const lines = ['# 首页全按钮 E2E 测试报告（#458）', '',
    '- 时间：' + new Date().toISOString(), '- 目标：' + BASE,
    '- 结果：**' + pass + '/' + results.length + ' 通过**' + (fail ? '，' + fail + ' 项失败' : '，全部通过'), '',
    '| ID | 用例 | 结果 | 明细 |', '|---|---|---|---|'];
  results.forEach(r => {
    lines.push('| ' + r.id + ' | ' + r.name + ' | ' + (r.pass ? '✅' : '❌') + ' | ' + String(r.detail).replace(/\|/g, '\\|').slice(0, 180) + ' |');
  });
  fs.writeFileSync(path.join(__dirname, 'qa_buttons_e2e_report.md'), lines.join('\n'));
  console.log('报告：_qa/qa_buttons_e2e_report.{json,md}');
  process.exit(fail ? 1 : 0);
})().catch((e) => {
  console.error('FATAL', e.stack || e.message);
  process.exit(2);
});
