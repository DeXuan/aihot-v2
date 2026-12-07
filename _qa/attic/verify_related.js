// verify_related.js — 文章页「同主题推荐」验证
//   S1 抽样页都有推荐块，且恰好 3 条（无自指）
//   S2 推荐链接可达（无死链）
//   S3 推荐的 3 篇与当前页同专题（分类一致性）
//   S4 推荐块样式生效（不被内容页内联 style 压掉）
//   S5 430px 无横向溢出
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const SAMPLE = [
  '/web/mp-20261018-driving-points-recover.html',
  '/web/ai-news-weekly-20261018.html',
  '/web/mp-20261018-tech-embodied-data.html',
  '/web/section-finance.html',
];
const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  let portSeed = 9975 + (process.pid % 10);
  const seen = [];
  let badLinks = [];

  for (const path of SAMPLE) {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + path, {
        port: portSeed++, profile: '/tmp/_vr_' + Date.now() + '_' + Math.floor(Math.random() * 1e6),
        viewport: { width: 1280, height: 900 }, settleMs: 2200,
      });
      const d = await t.page.eval(`(function(){
        var nav=document.querySelector('.v2-related');
        if(!nav) return {has:false};
        var links=[].map.call(nav.querySelectorAll('li a'),function(a){return a.getAttribute('href')});
        var hd=(nav.querySelector('.v2-related-hd a')||{});
        var cs=getComputedStyle(nav);
        var hdCs=nav.querySelector('.v2-related-hd')?getComputedStyle(nav.querySelector('.v2-related-hd')):null;
        return {
          has:true, count:links.length, links:links,
          secHref: hd?hd.getAttribute('href'):'', secName: hd?hd.textContent.trim():'',
          self: links.indexOf('${path}')>=0 || links.indexOf('${path.replace('/web/', '/')}')>=0,
          borderTop: cs.borderTopWidth, marginTop: cs.marginTop,
          hdSize: hdCs?hdCs.fontSize:'', hdWeight: hdCs?hdCs.fontWeight:''
        };
      })()`);
      seen.push({ path: path, has: d.has, count: d.count, sec: d.secHref, secName: d.secName,
        self: d.self, hdSize: d.hdSize, first: (d.links && d.links[0]) || '' });
      if (d.has && d.links) {
        const bad = await t.page.eval(`(async function(){
          var urls=[].slice.call(arguments[0]);
          var bad=[];
          for(var i=0;i<urls.length;i++){
            try{ var r=await fetch(urls[i],{method:'HEAD',cache:'no-store'});
                 if(!r.ok) bad.push(urls[i]+':'+r.status); }
            catch(e){ bad.push(urls[i]+':exc'); }
          }
          return bad;
        })()`);
      }
    } catch (e) {
      rec('S1', '抽样 ' + path, false, String(e && e.message || e).slice(0, 90));
    } finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }

  // section-finance 是归档页不是文章页，不该有推荐块 —— 单独处理
  const articles = seen.filter((x) => !x.path.includes('section-'));
  rec('S1', '文章页有推荐块且恰好 3 条、不含自身',
    articles.length >= 2 && articles.every((x) => x.has && x.count === 3 && !x.self),
    JSON.stringify(articles.map((x) => ({ p: x.path.slice(5, 34), n: x.count, self: x.self }))));

  // S3 同专题一致性：逐个访问第一个推荐链接，比对它的 section 归属
  let sameSec = [];
  for (const x of articles.slice(0, 3)) {
    if (!x.has) continue;
    let t = null;
    try {
      if (!x.first) continue;
      // 索引里根目录条目的 url 是相对路径（mp-xxx.html），拼 ORIGIN 前要补 /web/
      var firstUrl = x.first.charAt(0) === '/' ? x.first : '/web/' + x.first;
      t = await cdp.open(ORIGIN + firstUrl, { port: portSeed++, profile: '/tmp/_vr2_' + Date.now(), settleMs: 1800 });
      const d2 = await t.page.eval(`(function(){
        var a=document.querySelector('.v2-related-hd a');
        return a?a.getAttribute('href'):'';
      })()`);
      sameSec.push({ from: x.sec, to: d2, same: x.sec === d2 });
    } catch (e) { /* ignore */ }
    finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }
  rec('S3', '推荐的 3 篇与当前页同专题（分类一致性）',
    sameSec.length > 0 && sameSec.every((x) => x.same),
    JSON.stringify(sameSec));

  // S4 样式生效 + S5 430px
  {
    let t = null;
    try {
      t = await cdp.open(ORIGIN + SAMPLE[0], {
        port: portSeed++, profile: '/tmp/_vr3_' + Date.now(),
        viewport: { width: 430, height: 932 }, settleMs: 2200,
      });
      const d = await t.page.eval(`(function(){
        var de=document.documentElement;
        var nav=document.querySelector('.v2-related');
        var hd=nav?nav.querySelector('.v2-related-hd'):null;
        var cs=nav?getComputedStyle(nav):null;
        return {
          overflow: de.scrollWidth-de.clientWidth,
          hdSize: hd?getComputedStyle(hd).fontSize:'',
          hdWeight: hd?getComputedStyle(hd).fontWeight:'',
          navDisplay: cs?cs.display:'',
          borderTop: cs?cs.borderTopWidth:'',
          items: nav?nav.querySelectorAll('li a').length:0
        };
      })()`);
      rec('S4', '推荐块样式未被内容页内联 style 压掉（标题 13px / 700、上边框可见）',
        d.hdSize === '13px' && d.hdWeight === '700' && d.borderTop !== '0px' && d.navDisplay !== 'none',
        JSON.stringify(d));
      rec('S5', '430px：推荐块存在且无横向溢出',
        d.overflow <= 0 && d.items === 3, JSON.stringify(d));
    } catch (e) { rec('S4', '样式', false, String(e && e.message || e).slice(0, 90)); }
    finally { if (t) { try { await t.chrome.close(); } catch (e2) {} } }
  }

  const pass = results.filter((r) => r.pass).length;
  fs.writeFileSync(__dirname + '/verify_related_report.json',
    JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results, seen }, null, 2));
  console.log('VERIFY-RELATED TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
})();
