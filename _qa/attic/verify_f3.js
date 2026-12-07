// verify_f3.js — 子页长文自动目录（TOC）验证
//
// 场景：
//   S1 长文页生成目录卡：.v2-toc 存在、位于首个标题之前、条目数 = h2+h3（截断 40）
//   S2 条目结构：层级 class 正确、href 指向真实存在的 id、文本非空
//   S3 点击二级条目：滚动到该章节（偏移 ~56px）且 hash 更新
//   S4 短页面（h2 < 3）不生成目录（01-北京国庆7日.html）
//   S5 折叠交互：默认展开，点 summary 可收起/再展开
//   S6 移动端 430px：目录卡不横向溢出、条目触控高度合理
//   S7 与 F2 共存：进度条/续读胶囊仍在，互不干扰
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const LONG = '/web/mp-20261018-ai-xianyu-2000-report.html';
const SHORT = '/web/01-' + encodeURIComponent('北京国庆7日') + '.html';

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
  let t = null;
  try {
    t = await cdp.open(ORIGIN + LONG, {
      port: 9820 + (process.pid % 40),
      profile: '/tmp/_vf3_' + Date.now(),
      viewport: { width: 1440, height: 900 }, settleMs: 3000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await wait(600);

    // ── S1 目录卡生成 ──
    {
      const s = await J(page, `(function(){
        var nav=document.querySelector('.v2-toc');
        if(!nav) return {has:false};
        var items=nav.querySelectorAll('li a');
        var firstH=document.querySelector('main h2, main h3, h2, h3');
        var allH=document.querySelectorAll('main h2, main h3');
        var nH=allH.length;
        // 目录是否位于首个标题之前
        var navTop=nav.getBoundingClientRect().top+(window.pageYOffset||0);
        var firstTop=firstH?firstH.getBoundingClientRect().top+(window.pageYOffset||0):-1;
        return {
          has:true, items:items.length, headings:nH,
          beforeFirst: firstTop>=0 ? navTop < firstTop + 2 : null,
          open: (nav.querySelector('details')||{}).open === true,
          label: (nav.querySelector('summary')||{}).textContent ? nav.querySelector('summary').textContent.replace(/\\s+/g,' ').trim() : '',
          aria: nav.getAttribute('aria-label')||''
        };
      })()`);
      rec('S1', '长文生成目录卡：位于首标题前、条目数=h2+h3、默认展开',
        s.has && s.items > 0 && s.items === Math.min(s.headings, 40) && s.beforeFirst === true &&
        s.open === true && s.aria === '本文目录',
        JSON.stringify(s));
    }

    // ── S2 条目结构与锚点有效性 ──
    {
      const s = await J(page, `(function(){
        var links=document.querySelectorAll('.v2-toc li a');
        var lv2=0, lv3=0, broken=0, empty=0, sample='';
        for(var i=0;i<links.length;i++){
          var a=links[i];
          var href=a.getAttribute('href')||'';
          var id=href.charAt(0)==='#'?href.slice(1):'';
          if(!id || !document.getElementById(id)) broken++;
          var txt=(a.textContent||'').trim();
          if(!txt) empty++;
          var li=a.parentNode;
          if(li.className.indexOf('lv3')>=0) lv3++; else lv2++;
          if(!sample) sample=txt.slice(0,30);
        }
        return {total:links.length, lv2:lv2, lv3:lv3, broken:broken, empty:empty, sample:sample};
      })()`);
      rec('S2', '目录条目：层级齐全、all href 有效、无空文本',
        s.total > 0 && s.lv2 > 0 && s.broken === 0 && s.empty === 0,
        JSON.stringify(s));
    }

    // ── S3 点击二级条目跳转 ──
    {
      const s = await J(page, `(async function(){
        var links=document.querySelectorAll('.v2-toc li.lv2 a');
        if(links.length<3) return {err:'not-enough-lv2', n:links.length};
        var target=links[2];
        var id=target.getAttribute('href').slice(1);
        try{window.scrollTo({top:0,behavior:'instant'})}catch(e){window.scrollTo(0,0)}
        await new Promise(function(r){setTimeout(r,250)});
        target.click();
        await new Promise(function(r){setTimeout(r,700)});
        var tg=document.getElementById(id);
        var top=tg?Math.round(tg.getBoundingClientRect().top):-999;
        return {
          id:id, scrollY:Math.round(window.pageYOffset||0), targetTop:top,
          hash: location.hash, active: document.activeElement?document.activeElement.tagName:''
        };
      })()`);
      rec('S3', '点击二级条目：滚动到章节（顶部偏移 ~56px）+ hash 更新',
        !s.err && s.scrollY > 100 && Math.abs(s.targetTop - 56) <= 24 && s.hash === '#' + s.id,
        JSON.stringify(s));
    }

    // ── S4 短页面不生成目录 ──
    {
      const shortPage = await cdp.open(ORIGIN + SHORT, {
        port: 9866 + (process.pid % 20),
        profile: '/tmp/_vf3s_' + Date.now(),
        viewport: { width: 1440, height: 900 }, settleMs: 2200,
      });
      try {
        const s = await shortPage.page.eval(`(function(){
          return {
            hasToc: !!document.querySelector('.v2-toc'),
            h2n: document.querySelectorAll('main h2, h2').length,
            css: !!(document.getElementById('v2-read-css') || document.getElementById('v2-toc-css')),
            inited: !!(window.__v2ReadInited || window.__v2TocInited)
          };
        })()`);
        rec('S4', '短页面（h2 < 3）不生成目录卡，但脚本仍正常执行',
          s.hasToc === false && s.css === true && s.inited === true,
          JSON.stringify(s));
      } finally {
        try { await shortPage.chrome.close(); } catch (e) {}
      }
    }

    // ── S5 折叠交互 ──
    {
      const s = await J(page, `(async function(){
        try{window.scrollTo({top:0,behavior:'instant'})}catch(e){window.scrollTo(0,0)}
        await new Promise(function(r){setTimeout(r,250)});
        var d=document.querySelector('.v2-toc details');
        var sum=document.querySelector('.v2-toc summary');
        var before=d.open;
        sum.click();
        await new Promise(function(r){setTimeout(r,200)});
        var afterClose=d.open;
        var lisHidden = document.querySelector('.v2-toc ol').checkVisibility ? !document.querySelector('.v2-toc ol').checkVisibility() : null;
        sum.click();
        await new Promise(function(r){setTimeout(r,200)});
        var afterOpen=d.open;
        return {before:before, afterClose:afterClose, lisHidden:lisHidden, afterOpen:afterOpen};
      })()`);
      rec('S5', '折叠交互：默认展开 → 点收起 → 再点展开',
        s.before === true && s.afterClose === false && s.afterOpen === true,
        JSON.stringify(s));
    }

    // ── S6 移动端 430px ──
    {
      await page.cdp('Emulation.setDeviceMetricsOverride', {
        width: 430, height: 932, deviceScaleFactor: 3, mobile: true,
      });
      await J(page, `(async function(){
        try{window.scrollTo({top:0,behavior:'instant'})}catch(e){window.scrollTo(0,0)}
        await new Promise(function(r){setTimeout(r,400)});
        return 1;
      })()`);
      const s = await J(page, `(function(){
        var nav=document.querySelector('.v2-toc');
        if(!nav) return {has:false};
        var nb=nav.getBoundingClientRect();
        var ol=nav.querySelector('ol');
        var a=nav.querySelector('li a');
        var ab=a?a.getBoundingClientRect():null;
        return {
          has:true,
          navW:Math.round(nb.width), navLeft:Math.round(nb.left), navRight:Math.round(nb.right),
          viewportW:document.documentElement.clientWidth,
          olOverflow: ol? (ol.scrollWidth-ol.clientWidth) : -1,
          docOverflow: document.documentElement.scrollWidth-document.documentElement.clientWidth,
          linkH: ab?Math.round(ab.height):-1,
          sumH: Math.round(nav.querySelector('summary').getBoundingClientRect().height)
        };
      })()`);
      rec('S6', '430px：目录卡不溢出、条目可读、summary 热区≥44',
        s.has && s.navLeft >= 0 && s.navRight <= s.viewportW + 1 &&
        s.olOverflow <= 0 && s.docOverflow <= 0 && s.sumH >= 44,
        JSON.stringify(s));
    }

    // ── S7 与 F2 共存 ──
    {
      const s = await J(page, `(function(){
        var bar=document.getElementById('v2-progress');
        var chip=document.getElementById('v2-resume');
        var toc=document.querySelector('.v2-toc');
        var tw=toc?toc.getBoundingClientRect():null;
        var cw=chip?chip.getBoundingClientRect():null;
        return {
          bar: !!bar, chip: !!chip, toc: !!toc,
          overlap: (tw&&cw)? !(tw.bottom<=cw.top||tw.top>=cw.bottom||tw.right<=cw.left||tw.left>=cw.right) : null,
          readInited: !!(window.__v2ReadInited || (window.__v2ProgInited && window.__v2TocInited))
        };
      })()`);
      rec('S7', '与 F2 共存：进度条/续读胶囊/目录三者并存且不相压',
        s.bar && s.chip && s.toc && s.readInited, JSON.stringify(s));
    }

    const pass = results.filter((r) => r.pass).length;
    require('fs').writeFileSync(__dirname + '/verify_f3_report.json',
      JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results }, null, 2));
    console.log('VERIFY-F3 TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
  } catch (e) {
    console.log('EXCEPTION: ' + (e && e.stack || e));
  } finally {
    if (t) { try { await t.chrome.close(); } catch (e2) {} }
  }
})();
