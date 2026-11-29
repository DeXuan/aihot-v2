// E2E：WEAVE/PRISM 聚合器接入 4 新源验证
// 1) SOURCES 各 19 项  2) demo 模式能提取 4 新源  3) 空数据无假信号
// 4) 设置页开关数  5) PRISM demo 覆盖 + 光谱组
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const CHROME_BIN = '/usr/bin/google-chrome';

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  // ── WEAVE ──
  {
    const t = await cdp.open(ORIGIN + '/web/weave/', { port: 9640, profile: '/tmp/_b_agg_weave' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3500 });
    await t.page.eval(`(function(){ localStorage.clear(); location.reload(); return true; })()`);
    await new Promise(r => setTimeout(r, 4000));

    // 1a. SOURCES 数量
    const n = await t.page.eval(`(function(){
      try { return { n: Object.keys(SOURCES).length }; }
      catch(e){ return { err: String(e) }; }
    })()`);
    check('WEAVE SOURCES=19', n.n === 19, 'n=' + (n.n ?? n.err));

    // 1b. extractAllData 空数据 → 19 源声明、0 活跃（无假信号）
    const empty = await t.page.eval(`(function(){
      try {
        const r = extractAllData();
        return { totalApps: r.summary.totalApps, activeApps: r.summary.activeApps,
                 hasNew: !!(r.sources.attention || r.sources.commit || r.sources.entropy || r.sources.omen) };
      } catch(e){ return { err: String(e) }; }
    })()`);
    check('WEAVE 空数据 totalApps=19', empty.totalApps === 19, 'total=' + empty.totalApps);
    check('WEAVE 空数据 activeApps=0 无假信号', empty.activeApps === 0, 'active=' + empty.activeApps);
    check('WEAVE 空数据不含新源假数据', !empty.hasNew);

    // 1c. demo 模式 → 4 新源可提取
    const demo = await t.page.eval(`(function(){
      try {
        const all = buildDemoStores();
        const r = extractAllData(all);
        return {
          totalApps: r.summary.totalApps, activeApps: r.summary.activeApps,
          keys: Object.keys(r.sources),
          attention: !!(r.sources.attention && r.sources.attention.total > 0),
          commit: !!(r.sources.commit && r.sources.commit.total > 0),
          entropy: !!(r.sources.entropy && r.sources.entropy.total > 0),
          omen: !!(r.sources.omen && r.sources.omen.total > 0),
        };
      } catch(e){ return { err: String(e) }; }
    })()`);
    check('WEAVE demo 提取 4 新源 totalApps=19', demo.totalApps === 19 && demo.attention && demo.commit && demo.entropy && demo.omen,
      'total=' + demo.totalApps + ' att=' + demo.attention + ' com=' + demo.commit + ' ent=' + demo.entropy + ' om=' + demo.omen + (demo.err||''));
    check('WEAVE demo activeApps=19', demo.activeApps === 19, 'active=' + demo.activeApps);

    // 1d. 设置页开关 = 19（渲染自 SOURCES）
    const toggles = await t.page.eval(`(function(){
      try {
        location.hash = '#/settings';
        return new Promise(function(res){ setTimeout(function(){
          const groups = Array.from(document.querySelectorAll('.settings-group'));
          const src = groups.map(g => g.innerText).filter(x => /数据源|注意力|四维打卡|能量熵|预兆/.test(x));
          const boxes = Array.from(document.querySelectorAll('.settings-group input[type="checkbox"]'));
          res({ n: boxes.length, srcText: src.join('|').slice(0, 200) });
        }, 1200); });
      } catch(e){ return { err: String(e) }; }
    })()`);
    check('WEAVE 数据源开关=19', toggles.n >= 19, 'toggles=' + toggles.n + ' src=' + (toggles.srcText||'').slice(0,120));
    try { await t.chrome.close(); } catch (e) {}
  }

  // ── PRISM ──
  {
    const t = await cdp.open(ORIGIN + '/web/prism/', { port: 9641, profile: '/tmp/_b_agg_prism' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3500 });
    await t.page.eval(`(function(){ localStorage.clear(); location.reload(); return true; })()`);
    await new Promise(r => setTimeout(r, 4000));

    // 2a. SOURCES 数量
    const n = await t.page.eval(`(function(){
      try { return { n: SOURCES.length }; }
      catch(e){ return { err: String(e) }; }
    })()`);
    check('PRISM SOURCES=19', n.n === 19, 'n=' + (n.n ?? n.err));

    // 2b. demo 模式 → 4 新源 present
    const demo = await t.page.eval(`(function(){
      try {
        const now = Date.now();
        const overlay = buildDemo(now);
        // readSignals 需要 ls 对象；直接构造假的
        const ls = { getItem: (k) => overlay[k] || null };
        const res = readSignals(ls, now, overlay);
        const keys = Object.keys(res.signals || {});
        const att = res.signals.attention, com = res.signals.commit,
              ent = res.signals.entropy, omen = res.signals.omen;
        return {
          present: keys.length,
          att: att && att.present && att.records > 0,
          com: com && com.present && com.records > 0,
          ent: ent && ent.present && ent.records > 0,
          omen: omen && omen.present && omen.records > 0,
          attGroup: att && att.group, omenGroup: omen && omen.group,
        };
      } catch(e){ return { err: String(e) }; }
    })()`);
    check('PRISM demo 4 新源 present', demo.att && demo.com && demo.ent && demo.omen,
      'att=' + demo.att + ' com=' + demo.com + ' ent=' + demo.ent + ' om=' + demo.omen + (demo.err||''));
    check('PRISM demo 新源在「日常记录」组', demo.attGroup === '日常记录' && demo.omenGroup === '日常记录',
      'groups=' + demo.attGroup + '/' + demo.omenGroup);

    // 2c. 空数据 → 全部源 present=false（readSignals 对每个源都建条目，present 才是信号有无的判据）
    const empty = await t.page.eval(`(function(){
      try {
        const now = Date.now();
        const ls = { getItem: () => null, length: 0, key: () => null };
        const res = readSignals(ls, now, null);
        const list = Object.values(res.signals || {});
        return {
          registered: list.length,
          presentN: list.filter(s => s.present).length,
          anyNew: ['attention','commit','entropy','omen'].some(k => res.signals[k] && res.signals[k].present),
        };
      } catch(e){ return { err: String(e) }; }
    })()`);
    check('PRISM 空数据注册 19 源且无 present', empty.registered === 19 && empty.presentN === 0,
      'reg=' + empty.registered + ' present=' + empty.presentN + ' ' + (empty.err||''));
    check('PRISM 空数据无新源假信号', !empty.anyNew);
    try { await t.chrome.close(); } catch (e) {}
  }

  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });