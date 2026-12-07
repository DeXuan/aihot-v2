const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const { chrome, page } = await c.open('https://127.0.0.1:9006/web/', { width: 1440, height: 900 });
  try {
    await c.wait(1500);
    const r1 = await page.eval(`(function(){ var nav=document.querySelector('.v2-pager'); if(!nav) return 'no-pager'; var btn=nav.querySelector('.v2-page[data-page="2"]'); if(!btn) return 'no-page2'; btn.click(); return 'clicked'; })()`);
    await c.wait(800);
    const r2 = await page.eval(`(function(){ var nav=document.querySelector('.v2-pager'); var sec=nav.closest('.v2-cat-sec'); var st=sec.querySelector('.v2-grid-stage'); var v=[],h=[]; st.querySelectorAll('.v2-grid[data-page]').forEach(function(g){(g.hidden?h:v).push(g.getAttribute('data-page'))}); return JSON.stringify({cached:st.querySelectorAll('.v2-grid[data-page]').length,visible:v,hidden:h,cards:st.querySelectorAll('.v2-card').length}); })()`);
    console.log('CLICK', r1);
    console.log('RESULT', r2);
  } finally { await chrome.close(); }
})().catch(e => { console.error('ERR', e && e.message); process.exit(2); });
