// P0 诚实性验证 v2（覆盖全部 6 个修复应用）：
// 清空存储 → 断言无伪造指标且展示诚实空态 → 点「载入示例」→ 断言有数据
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

const CASES = [
  {
    name: '铅垂 PLUMB', path: '/web/plumb/', demo: '载入示例数据',
    fakeText: /\b71\b/,
    empty: /还是空的|量不出/,
    data: /对齐分\s*\d/,
  },
  {
    name: '弦 CHORD', path: '/web/chord/', demo: '载入示例网络',
    fakeStats: (t) => /(^|\s)20\s*弦/.test(t) || /(^|\s)14\s*节点/.test(t),
    empty: /引力场还是空的|还没有任何关系可测/,
    data: /14\s*节点|关系资产排行/,
  },
  {
    name: '议事厅 AGORA', path: '/web/agora/', demo: '载入示例框架',
    demoModal: true,                            // 点开后还需在弹窗里选一套框架
    fakeText: null,
    empty: /还没有任何论点/,
    data: /13\s*条论点|条论点中/,
  },
  {
    name: '裂 RIFT', path: '/web/rift/', demo: null,
    fakeText: /中位终局|1049/,
    empty: /还没有基准输入|先说清楚你现在在哪/,
    data: null,
  },
  {
    name: '时间流 TEMPO', path: '/web/tempo/', demo: '载入示例人生',
    fakeText: /剩余时间价值|你已走过/,
    empty: /还没有你的时间档案/,
    data: /你已走过|剩余时间价值/,
  },
  {
    name: '状态 STATUS', path: '/web/status/', demo: '载入示例数据',
    fakeText: /综合状态分|记录天数/,          // 空态不能出现 KPI 读数（不计引导文案里的「90 天」）
    empty: /还没有数据|记录本还是空的/,
    data: /综合状态分/,
  },
];

const ONLY = process.argv[2] || '';

(async () => {
  let idx = 0, fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }
  for (const c of CASES) {
    if (ONLY && c.name.indexOf(ONLY) < 0) continue;
    const t = await cdp.open(ORIGIN + c.path, { port: 9400 + idx, profile: '/tmp/_b_p0_' + Date.now() + idx, viewport: { width: 1440, height: 900 }, settleMs: 2800 });
    idx++;
    await t.page.eval(`(function(){ try{ localStorage.clear(); }catch(e){} location.reload(); return true; })()`);
    await new Promise(r => setTimeout(r, 3200));

    const em = await t.page.eval(`(function(){
      var txt=(document.body.innerText||'').replace(/\\s+/g,' ').trim();
      var head=txt.slice(0,400);
      var nums = head.match(/[0-9]{1,3}(\\.\\d)?%?/g) || [];
      return { head: head, nums: nums.slice(0,10) };
    })()`);
    console.log('══ ' + c.name);
    console.log('   ' + em.head.slice(0, 170));

    if (c.fakeText) {
      const m = em.head.match(c.fakeText);
      check(c.name + ' 空数据无伪造读数', !m, m ? '命中 ' + m[0] : '');
    }
    if (c.fakeStats) {
      check(c.name + ' 空数据无伪造统计', !c.fakeStats(em.head), 'nums=' + JSON.stringify(em.nums));
    }
    check(c.name + ' 空数据展示诚实空态', c.empty.test(em.head), 'nums=' + JSON.stringify(em.nums));

    if (c.demo) {
      const clicked = await t.page.eval(`(function(){
        var els = document.querySelectorAll('button, a.btn');
        for (var i=0;i<els.length;i++){ if ((els[i].innerText||'').trim() === '${c.demo}'){ els[i].click(); return {ok:true, label:els[i].innerText.trim()}; } }
        return {ok:false, seen:[].map.call(document.querySelectorAll('button'),function(b){return (b.innerText||'').trim();}).slice(0,8)};
      })()`);
      if (clicked.ok && c.demoModal) {
        // 弹窗打开后选第一套框架
        await new Promise(r => setTimeout(r, 900));
        const picked = await t.page.eval(`(function(){
          var bs=[].slice.call(document.querySelectorAll('.modal-backdrop [data-seed]'));
          if(!bs.length) return {ok:false};
          bs[0].click(); return {ok:true};
        })()`);
        clicked.picked = picked.ok;
      }
      await new Promise(r => setTimeout(r, 1800));
      const after = await t.page.eval(`(function(){
        var txt=(document.body.innerText||'').replace(/\\s+/g,' ').trim();
        return { head: txt.slice(0,300) };
      })()`);
      check(c.name + ' 存在「' + c.demo + '」按钮', clicked.ok, JSON.stringify(clicked));
      check(c.name + ' 点击示例后脱离空态', !c.empty.test(after.head), after.head.slice(0, 100));
      if (c.data) check(c.name + ' 点击示例后出现真实指标', c.data.test(after.head), after.head.slice(0, 100));
    }
    try { await t.chrome.close(); } catch (e) {}
  }
  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });