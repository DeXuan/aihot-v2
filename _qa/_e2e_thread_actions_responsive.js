// 移动端 + 暗色适配验证（修正版）
// 关键修正：
//  1. 必须写入真实 app 数据 → 才产出线索 → 才有折叠区可测
//  2. 主题跟随 prefers-color-scheme（非 localStorage 键）→ 用 CDP 模拟暗色媒体
const cdp = require('/opt/aihot-v2/_qa/cdp_util');
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

const SEED_FN = `(function(){
  try {
    const dk = (off) => { const d = new Date(); d.setDate(d.getDate() - off); return d.toISOString().slice(0,10); };
    localStorage.setItem('attention.v1', JSON.stringify({
      sources: [{id:'s1',name:'短视频',cat:'anxiety',intensity:4,emotion:2,love:2},
                {id:'s2',name:'资讯流',cat:'consume',intensity:3,emotion:2,love:2},
                {id:'s3',name:'文档',cat:'knowledge',intensity:3,emotion:3,love:4}],
      days: Array.from({length:10},(_,i)=>({date:dk(9-i), intakes:[{sid:'s1',min:70,out:10},{sid:'s2',min:50,out:5},{sid:'s3',min:40,out:0},{sid:'s1',min:25,out:0},{sid:'s2',min:20,out:0}]})),
      config: {budget:60},
    }));
    localStorage.setItem('commit.store.v1', JSON.stringify({version:1, rows: Array.from({length:10},(_,i)=>({date:dk(9-i),health:1,work:3,learn:2,social:1})), tags:[]}));
    localStorage.setItem('entropy.store.v1', JSON.stringify({version:1, rows: Array.from({length:10},(_,i)=>({date:dk(9-i),hours:[13,3,1,1,1,1,1,3],value:[8,7,5,4,4,6,6,5]}))}));
    localStorage.setItem('attractor.store.v1', JSON.stringify({version:1, rows:[{date:dk(0),e:28,f:46,m:28,s:40,sl:44,st:92,me:52,b:44}]}));
    return 'ok';
  } catch(e){ return 'err:' + String(e); }
})()`;

async function seedAndMark(page) {
  await page.eval(SEED_FN);
  await page.eval(`(function(){ location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 5000));
  // 把第一条点成「已处理」，制造折叠区
  const c = await page.eval(`(function(){
    try {
      const card = document.querySelector('.thread-card:not([class*="thread-bucket-"])');
      if (!card) return { err: 'no card' };
      const btn = [...card.querySelectorAll('.thread-actions button')].find(b => /已处理/.test(b.textContent));
      if (!btn) return { err: 'no btn' };
      btn.click(); return { ok: true, id: card.getAttribute('data-thread-id') };
    } catch(e){ return { err: String(e) }; }
  })()`);
  await new Promise(r => setTimeout(r, 2500));
  return c;
}

(async () => {
  let fails = 0, total = 0;
  function check(n, c, e) { total++; console.log((c ? 'PASS' : 'FAIL') + ' | ' + n + (e ? ' | ' + e : '')); if (!c) fails++; }

  // ── 移动端 430px ──
  const m = await cdp.open(ORIGIN + '/web/weave/', { port: 9665, profile: '/tmp/_b_mob2' + Date.now(), viewport: { width: 430, height: 932 }, settleMs: 3500 });
  const mark = await seedAndMark(m.page);
  check('移动端标记已处理成功', mark.ok === true, JSON.stringify(mark));

  const mob = await m.page.eval(`(function(){
    try {
      const det = document.querySelector('.thread-collapse');
      const sum = det ? det.querySelector('summary') : null;
      const sr = sum ? sum.getBoundingClientRect() : null;
      det && (det.open = true);
      const btns = [...document.querySelectorAll('.thread-actions button')].filter(b => b.offsetHeight > 0);
      const sizes = btns.slice(0,4).map(b => { const r = b.getBoundingClientRect(); return Math.round(r.width)+'x'+Math.round(r.height); });
      const cards = [...document.querySelectorAll('.thread-card')];
      return {
        hasCollapse: !!det,
        summaryText: sum ? sum.textContent : null,
        summaryH: sr ? Math.round(sr.height) : 0,
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        cardOvers: cards.filter(c => c.getBoundingClientRect().right > window.innerWidth + 1).length,
        btnCount: btns.length,
        btnSizes: sizes,
        viewport: window.innerWidth,
      };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('移动端折叠区渲染', mob.hasCollapse === true, 'text=' + mob.summaryText);
  check('折叠 summary 热区≥44px', (mob.summaryH || 0) >= 44, 'h=' + mob.summaryH + 'px');
  check('移动端无横向溢出', (mob.overflow || 0) <= 0, 'overflow=' + mob.overflow + 'px');
  check('移动端卡片不越界', mob.cardOvers === 0, 'overs=' + mob.cardOvers);
  check('移动端按钮热区≥40px', (mob.btnSizes || []).length > 0 && mob.btnSizes.every(s => parseInt(s.split('x')[1]) >= 40), JSON.stringify(mob.btnSizes) + ' vw=' + mob.viewport);

  try { await m.chrome.close(); } catch (e) {}

  // ── 暗色（CDP 模拟 prefers-color-scheme）──
  const d = await cdp.open(ORIGIN + '/web/weave/', { port: 9666, profile: '/tmp/_b_dark2' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 3000 });
  // 先模拟暗色再 reload，确保 setupTheme 读到 dark
  await d.page.cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] });
  await d.page.eval(SEED_FN);
  await d.page.eval(`(function(){ location.reload(); return true; })()`);
  await new Promise(r => setTimeout(r, 5000));
  // reload 后重新施加（导航会重置模拟）
  await d.page.cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] });
  await new Promise(r => setTimeout(r, 1500));

  // 暗色也点一次「已处理」制造折叠区
  const dmark = await d.page.eval(`(function(){
    try {
      const card = document.querySelector('.thread-card:not([class*="thread-bucket-"])');
      if (!card) return { err: 'no card' };
      const btn = [...card.querySelectorAll('.thread-actions button')].find(b => /已处理/.test(b.textContent));
      if (!btn) return { err: 'no btn' };
      btn.click(); return { ok: true };
    } catch(e){ return { err: String(e) }; }
  })()`);
  await new Promise(r => setTimeout(r, 2500));

  const dark = await d.page.eval(`(function(){
    try {
      const det = document.querySelector('.thread-collapse');
      const sum = det ? det.querySelector('summary') : null;
      const cs = sum ? getComputedStyle(sum) : null;
      const csDet = det ? getComputedStyle(det) : null;
      const csBtn = document.querySelector('.thread-actions button');
      const csBtnS = csBtn ? getComputedStyle(csBtn) : null;
      const parse = (c) => { const m = (c||'').match(/\\d+/g); return m ? m.slice(0,3).map(Number) : null; };
      const lum = (rgb) => rgb ? (rgb[0]*0.299 + rgb[1]*0.587 + rgb[2]*0.114) : null;
      const fg = cs ? parse(cs.color) : null;
      const bg = csDet ? parse(csDet.backgroundColor) : null;
      const btnFg = csBtnS ? parse(csBtnS.color) : null;
      const btnBg = csBtnS ? parse(csBtnS.backgroundColor) : null;
      return {
        theme: document.documentElement.getAttribute('data-theme'),
        hasCollapse: !!det,
        fgLum: lum(fg), bgLum: lum(bg),
        delta: Math.abs((lum(fg)||0) - (lum(bg)||0)),
        btnDelta: Math.abs((lum(btnFg)||0) - (lum(btnBg)||0)),
        btnColor: csBtnS ? csBtnS.color : null,
        btnBg: csBtnS ? csBtnS.backgroundColor : null,
        bodyBg: getComputedStyle(document.body).backgroundColor,
        sumText: sum ? sum.textContent : null,
      };
    } catch(e){ return { err: String(e) }; }
  })()`);
  check('暗色：主题已生效', dark.theme === 'dark', 'theme=' + dark.theme);
  check('暗色：折叠区存在', dark.hasCollapse === true, 'text=' + dark.sumText);
  check('暗色：折叠 summary 文字/底亮度差 > 60', (dark.delta || 0) > 60, 'fg=' + (dark.fgLum||0).toFixed(0) + ' bg=' + (dark.bgLum||0).toFixed(0) + ' delta=' + (dark.delta||0).toFixed(0) + ' bodyBg=' + dark.bodyBg);
  check('暗色：操作按钮文字/底亮度差 > 40', (dark.btnDelta || 0) > 40, 'btnDelta=' + (dark.btnDelta||0).toFixed(0) + ' color=' + dark.btnColor + ' bg=' + dark.btnBg + ' mark=' + JSON.stringify(dmark));

  try { await d.chrome.close(); } catch (e) {}

  console.log('---');
  console.log(fails === 0 ? 'ALL PASS (' + total + '/' + total + ')' : fails + '/' + total + ' FAILED');
  process.exit(fails === 0 ? 0 : 1);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });