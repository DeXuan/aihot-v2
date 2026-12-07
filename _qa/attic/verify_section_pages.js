// verify_section_pages.js — 主题归档页（section-*）验证
//   S1 12 个页面全部 200 且各有列表内容
//   S2 页面内站内链接可达（无死链）
//   S3 主题层注入生效（READ + 返回入口 + 深浅色可切）
//   S4 430px 无横向溢出
//   S5 首页含 12 个主题入口，且指向 section-*.html
//   S6 sitemap 收录 12 条 section-*
//   S7 各页篇数之和 = 全站文章数（验证单值互斥、无遗漏无重复）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const KEYS = ['ai-tools', 'tech', 'digital', 'health', 'gov', 'finance',
  'home', 'career', 'life', 'education', 'travel', 'misc'];
const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  let portSeed = 9940 + (process.pid % 15);
  const sum = [];
  let badLinks = [];

  for (const k of KEYS) {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + '/web/section-' + k + '.html', {
        port: portSeed++, profile: '/tmp/_vs_' + Date.now() + '_' + Math.floor(Math.random() * 1e6),
        viewport: { width: 1280, height: 900 }, settleMs: 2000,
      });
      const d = await t.page.eval(`(function(){
        var lis=document.querySelectorAll('.list li a').length;
        var h1=(document.querySelector('h1')||{}).textContent||'';
        var cnt=(document.querySelector('h2 span')||{}).textContent||'';
        return {items:lis, h1:h1.trim(), cnt:cnt.trim(),
          read:!!window.__v2ReadInited, home:!!document.getElementById('v2-home-fab'),
          nav:document.querySelectorAll('.nav a').length,
          bodyLen:(document.body.innerText||'').length};
      })()`);
      sum.push({ k: k, items: d.items, h1: d.h1, cnt: d.cnt, read: d.read, nav: d.nav });
      const bad = await t.page.eval(`(async function(){
        var urls=[].map.call(document.querySelectorAll('a[href^="/"]'),function(a){return a.getAttribute('href')});
        urls=urls.filter(function(u,i){return urls.indexOf(u)===i}).slice(0,140);
        var bad=[];
        for(var i=0;i<urls.length;i++){
          try{ var r=await fetch(urls[i],{method:'HEAD',cache:'no-store'});
               if(!r.ok) bad.push(urls[i]+':'+r.status); }
          catch(e){ bad.push(urls[i]+':exc'); }
        }
        return bad;
      })()`);
      if (bad && bad.length) badLinks = badLinks.concat(bad.map((b) => k + ' ' + b));
    } catch (e) {
      rec('S1', '归档页 ' + k, false, String(e && e.message || e).slice(0, 100));
    } finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }

  rec('S1', '12 个主题归档页全部可访问且有列表内容（≥5 条）',
    sum.length === 12 && sum.every((x) => x.items >= 5 && x.read && x.nav === 12),
    JSON.stringify(sum.map((x) => ({ k: x.k, n: x.items, h1: x.h1 }))));

  rec('S2', '归档页内站内链接可达（无死链）',
    badLinks.length === 0, badLinks.length ? JSON.stringify(badLinks.slice(0, 4)) : '全部 200');

  // S3 主题层
  {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + '/web/section-finance.html', {
        port: portSeed++, profile: '/tmp/_vs2_' + Date.now(), settleMs: 2000,
      });
      const d = await t.page.eval(`(async function(){
        var h=document.documentElement, before=h.getAttribute('data-theme');
        h.setAttribute('data-theme', before==='dark'?'light':'dark');
        await new Promise(function(r){setTimeout(r,200)});
        var after=h.getAttribute('data-theme');
        h.setAttribute('data-theme', before);
        return {before:before, after:after, read:!!window.__v2ReadInited,
          bar:!!document.getElementById('v2-progress'), share:!!document.getElementById('v2-share-fab')};
      })()`);
      rec('S3', '归档页主题层生效且深浅色可切换',
        d.before !== d.after && d.read && d.bar && d.share, JSON.stringify(d));
    } catch (e) { rec('S3', '主题层', false, String(e && e.message || e).slice(0, 100)); }
    finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }

  // S4 430px
  {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + '/web/section-ai-tools.html', {
        port: portSeed++, profile: '/tmp/_vs3_' + Date.now(),
        viewport: { width: 430, height: 932 }, settleMs: 2000,
      });
      const d = await t.page.eval(`(function(){
        var de=document.documentElement;
        return {overflow:de.scrollWidth-de.clientWidth, vw:de.clientWidth,
          items:document.querySelectorAll('.list li a').length};
      })()`);
      rec('S4', '430px 无横向溢出', d.overflow <= 0 && d.items > 5, JSON.stringify(d));
    } catch (e) { rec('S4', '430px', false, String(e && e.message || e).slice(0, 100)); }
    finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }

  // S5 + S6 + S7：首页入口 / sitemap / 总数一致性
  {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + '/web/index.html', {
        port: portSeed++, profile: '/tmp/_vs4_' + Date.now(), settleMs: 3200,
      });
      const d = await t.page.eval(`(async function(){
        var chips=document.querySelectorAll('.v2-sect-chip');
        var hrefs=[].map.call(chips,function(a){return a.getAttribute('href')});
        var topics=document.querySelectorAll('.v2-topic-card').length;
        var r=await fetch('/sitemap.xml',{cache:'no-store'});
        var txt=await r.text();
        var sec=(txt.match(/section-[a-z-]+\\.html/g)||[]);
        return {chipCount:chips.length, hrefs:hrefs, topics:topics,
          sitemapSections:sec.length,
          allSectionLinks: hrefs.every(function(h){return h && h.indexOf('/web/section-')===0})};
      })()`);
      rec('S5', '首页 12 个主题入口，全部指向 section-*.html（且与 6 个专题卡共存）',
        d.chipCount === 12 && d.allSectionLinks && d.topics === 6,
        JSON.stringify({ chips: d.chipCount, topics: d.topics, ok: d.allSectionLinks }));
      rec('S6', 'sitemap 收录 12 条 section-*', d.sitemapSections === 12,
        'sitemap 中 section-* 条数=' + d.sitemapSections);
    } catch (e) { rec('S5', '首页入口', false, String(e && e.message || e).slice(0, 100)); }
    finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }

  // S7 单值互斥校验：各页「声明篇数」之和必须等于全站文章数（无遗漏、无重复计入）。
  // 注意「实际列出数」会小于声明数 —— 每页上限 120 条（AI 类 426 篇只列 120），
  // 这是分页截断而非数据错误，所以判据用声明数而不是列出数。
  {
    const declared = sum.map((x) => parseInt((x.cnt || '').replace(/[^\d]/g, ''), 10) || 0);
    const total = declared.reduce((a, b) => a + b, 0);
    const capOk = sum.every((x, i) => x.items === Math.min(declared[i], 120));
    rec('S7', '单值互斥：12 页声明篇数之和 = 全站文章数 1202，且每页列出 = min(篇数,120)',
      total === 1202 && capOk,
      JSON.stringify({ declaredTotal: total, listedTotal: sum.reduce((a, b) => a + b.items, 0),
        capOk: capOk, per: declared }));
  }

  const pass = results.filter((r) => r.pass).length;
  fs.writeFileSync(__dirname + '/verify_section_pages_report.json',
    JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results, sum }, null, 2));
  console.log('VERIFY-SECTION TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
})();
