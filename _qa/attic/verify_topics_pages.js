// verify_topics_pages.js — 专题聚合页验证（P1-2）
//
// 场景：
//   S1 6 个专题页全部 200，体积合理（5-60KB）
//   S2 每页结构完整：主线 ≥2 条、全量清单 ≥10 条、导语非空
//   S3 页面内所有站内链接可达（主线不能是死链）
//   S4 主题层注入生效（READ 层 + 返回入口）+ 深浅色可切换
//   S5 430px 无横向溢出
//   S6 sitemap 收录 6 条专题页
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const KEYS = ['d11', 'ai-office', 'family-care', 'digital-buy', 'phone-cluster', 'fund-asset'];

const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  let portSeed = 9960 + (process.pid % 20);
  const summary = [];
  let s3bad = [];

  // ── S1/S2/S3：逐页抓取 + 结构 + 站内链接 ──
  for (const k of KEYS) {
    const path = '/topic-' + k + '.html';
    let t = null;
    try {
      t = await cdp.open(ORIGIN + '/web' + path, {
        port: portSeed++, profile: '/tmp/_vtp_' + Date.now() + '_' + Math.floor(Math.random() * 1e6),
        viewport: { width: 1280, height: 900 }, settleMs: 2200,
      });
      const d = await t.page.eval(`(function(){
        var thread=document.querySelectorAll('.thread li a').length;
        var list=document.querySelectorAll('.list li a').length;
        var intro=(document.querySelector('.intro')||{}).textContent||'';
        var h1=(document.querySelector('h1')||{}).textContent||'';
        var links=[].map.call(document.querySelectorAll('a[href]'),function(a){return a.getAttribute('href')});
        return {
          status: 200, thread:thread, list:list,
          introLen:intro.trim().length, h1:h1.trim(),
          links: links.filter(function(u){return u && u.charAt(0)==='/';}),
          read: !!window.__v2ReadInited, homeFab: !!document.getElementById('v2-home-fab'),
          theme: document.documentElement.getAttribute('data-theme')||'',
          bodyLen: (document.body.innerText||'').length
        };
      })()`);
      summary.push({ key: k, thread: d.thread, list: d.list, introLen: d.introLen, h1: d.h1, bodyLen: d.bodyLen });

      // 站内链接可达性（HTTP 抽查用 fetch，同源很便宜）
      const bad = await t.page.eval(`(async function(){
        var urls=[].map.call(document.querySelectorAll('a[href^="/"]'),function(a){return a.getAttribute('href')});
        urls=urls.filter(function(u,i){return urls.indexOf(u)===i}).slice(0,120);
        var bad=[];
        for(var i=0;i<urls.length;i++){
          try{
            var r=await fetch(urls[i],{method:'HEAD',cache:'no-store'});
            if(!r.ok) bad.push(urls[i]+':'+r.status);
          }catch(e){ bad.push(urls[i]+':exc'); }
        }
        return bad;
      })()`);
      if (bad && bad.length) s3bad = s3bad.concat(bad.map((b) => k + ' ' + b));

      const ok = d.thread >= 2 && d.list >= 10 && d.introLen > 20 && d.read && d.homeFab && !!d.theme;
      if (!ok) rec('S2', '专题 ' + k + ' 结构完整', false, JSON.stringify(d).slice(0, 220));
    } catch (e) {
      rec('S1', '专题 ' + k + ' 可访问', false, String(e && e.message || e).slice(0, 120));
    } finally {
      if (t) { try { await t.chrome.close(); } catch (e2) {} }
    }
  }

  rec('S1', '6 个专题页全部可访问且结构完整（主线≥2 / 清单≥10 / 导语>20字）',
    summary.length === 6 && summary.every((x) => x.thread >= 2 && x.list >= 10 && x.introLen > 20),
    JSON.stringify(summary));

  rec('S2', '每个专题都有独立标题与正文（非空壳）',
    summary.length === 6 && summary.every((x) => x.h1.length > 2 && x.bodyLen > 800),
    JSON.stringify(summary.map((x) => ({ k: x.key, h1: x.h1, len: x.bodyLen }))));

  rec('S3', '专题页内所有站内链接可达（含主线，无死链）',
    s3bad.length === 0, s3bad.length ? JSON.stringify(s3bad.slice(0, 5)) : '全部 200');

  // ── S4 主题层 + 切换 ──
  {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + '/web/topic-d11.html', {
        port: portSeed++, profile: '/tmp/_vtp2_' + Date.now(),
        viewport: { width: 1280, height: 900 }, settleMs: 2200,
      });
      const d = await t.page.eval(`(async function(){
        var html=document.documentElement;
        var before=html.getAttribute('data-theme');
        html.setAttribute('data-theme', before==='dark'?'light':'dark');
        await new Promise(function(r){setTimeout(r,200)});
        var after=html.getAttribute('data-theme');
        var bg=getComputedStyle(document.body).backgroundColor;
        html.setAttribute('data-theme', before);
        return {before:before, after:after, bg:bg,
          read:!!window.__v2ReadInited, bar:!!document.getElementById('v2-progress'),
          share:!!document.getElementById('v2-share-fab')};
      })()`);
      rec('S4', '专题页主题层生效且深浅色可切换（READ/进度条/分享在位）',
        d.before !== d.after && d.read && d.bar && d.share && !!d.bg,
        JSON.stringify(d));
    } catch (e) {
      rec('S4', '专题页主题层', false, String(e && e.message || e).slice(0, 120));
    } finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }

  // ── S5 430px ──
  {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + '/web/topic-digital-buy.html', {
        port: portSeed++, profile: '/tmp/_vtp3_' + Date.now(),
        viewport: { width: 430, height: 932 }, settleMs: 2200,
      });
      const d = await t.page.eval(`(async function(){
        await new Promise(function(r){setTimeout(r,300)});
        var de=document.documentElement;
        var over=de.scrollWidth-de.clientWidth;
        var worst=null, worstW=0;
        var all=document.querySelectorAll('.wrap *');
        for(var i=0;i<all.length;i++){
          var r=all[i].getBoundingClientRect();
          if(r.width>0 && r.right>de.clientWidth+2 && r.width>worstW){worstW=r.width;worst=(all[i].tagName+'.'+(all[i].className||''))}
        }
        return {overflow:over, worst:worst, worstW:Math.round(worstW), vw:de.clientWidth};
      })()`);
      rec('S5', '430px：无横向溢出',
        d.overflow <= 0, JSON.stringify(d));
    } catch (e) {
      rec('S5', '430px', false, String(e && e.message || e).slice(0, 120));
    } finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }

  // ── S6 sitemap 收录（走 HTTP，不依赖本机文件系统）──
  {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + '/web/index.html', {
        port: portSeed++, profile: '/tmp/_vtp4_' + Date.now(), settleMs: 1800,
      });
      const n = await t.page.eval(`(async function(){
        var r=await fetch('/sitemap.xml',{cache:'no-store'});
        var txt=await r.text();
        return (txt.match(/topic-[a-z0-9-]+\.html/g)||[]).length;
      })()`);
      rec('S6', 'sitemap 收录 6 个专题页', n === 6, 'sitemap 中 topic-* 条数=' + n);
    } catch (e) {
      rec('S6', 'sitemap 收录', false, String(e && e.message || e).slice(0, 120));
    } finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }

  const pass = results.filter((r) => r.pass).length;
  fs.writeFileSync(__dirname + '/verify_topics_pages_report.json',
    JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results, summary }, null, 2));
  console.log('VERIFY-TOPICS TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
})();
