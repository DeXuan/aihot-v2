// PRISM UI 渲染验证：示例数据下 4 个新源在「日常记录」组真实渲染
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  const t = await cdp.open(ORIGIN + '/web/prism/', { port: 9654, profile: '/tmp/_b_pui' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3500 });
  await t.page.eval(`(function(){ try { localStorage.clear(); } catch(e){} return true; })()`);
  await new Promise(r => setTimeout(r, 2000));

  // 点击示例按钮
  const clicked = await t.page.eval(`(function(){
    try {
      const btns = [...document.querySelectorAll('button')].filter(b => /示例/.test(b.textContent));
      if (btns.length) { btns[0].click(); return 'clicked:' + btns[0].textContent.trim(); }
      return 'no-btn';
    } catch(e){ return 'err:' + String(e); }
  })()`);
  await new Promise(r => setTimeout(r, 4000));

  const ui = await t.page.eval(`(function(){
    try {
      const body = document.body.innerText;
      // 图例项（真实渲染单元）
      const legends = [...document.querySelectorAll('.legend-item')].map(li => ({
        id: li.getAttribute('data-source'),
        state: li.getAttribute('data-state'),
        label: (li.querySelector('.legend-label') || {}).textContent,
        num: (li.querySelector('.legend-num') || {}).textContent,
        dot: (li.querySelector('.legend-dot') || {}).style ? (li.querySelector('.legend-dot') || {}).style.background : '',
      }));
      const newIds = ['attention','commit','entropy','omen'];
      const presentNew = newIds.filter(id => legends.some(l => l.id === id));
      const withData = newIds.filter(id => {
        const l = legends.find(x => x.id === id);
        return l && !/无数据/.test(l.num || '');
      });
      // 组色：#ff8fa3 = 日常记录
      const groupColorOk = newIds.every(id => {
        const l = legends.find(x => x.id === id);
        return l && /255,\\s*143,\\s*163|#ff8fa3/i.test((l.dot || '') + '');
      });
      return {
        legends: legends.length,
        presentNew, withData, groupColorOk,
        newLegend: legends.filter(l => newIds.includes(l.id)),
        checks: {
          attention: /注意力/.test(body),
          commit: /四维打卡|打卡/.test(body),
          entropy: /能量熵/.test(body),
          omen: /预兆/.test(body),
        },
        bodyLen: body.length,
        snippet: body.slice(0, 300).replace(/\\s+/g, ' '),
      };
    } catch(e){ return { err: String(e) }; }
  })()`);

  check('点击示例成功', /^clicked/.test(clicked), clicked);
  check('UI 无错误', ui.err === undefined, ui.err || '');
  check('图例渲染 19 个源', ui.legends === 19, 'legends=' + ui.legends);
  check('4 个新源出现在图例', (ui.presentNew || []).length === 4, 'present=' + (ui.presentNew || []).join(','));
  check('4 个新源均有真实数据（非"无数据"）', (ui.withData || []).length === 4, 'withData=' + (ui.withData || []).join(',') + ' | ' + JSON.stringify(ui.newLegend));
  check('新源使用「日常记录」组色', ui.groupColorOk === true, 'groupColorOk=' + ui.groupColorOk + ' dots=' + (ui.newLegend || []).map(l => l.id + ':' + l.dot).join(','));
  check('注意力源可见', ui.checks && ui.checks.attention === true, '');
  check('四维打卡源可见', ui.checks && ui.checks.commit === true, '');
  check('能量熵源可见', ui.checks && ui.checks.entropy === true, '');
  check('预兆源可见', ui.checks && ui.checks.omen === true, '');
  check('页面有实质内容', (ui.bodyLen || 0) > 800, 'bodyLen=' + ui.bodyLen);

  try { await t.chrome.close(); } catch (e) {}

  console.log('---');
  console.log('snippet: ' + (ui.snippet || '').slice(0, 200));
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });