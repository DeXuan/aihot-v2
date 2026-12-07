/* audit_contrast.js — 全站 WCAG 对比度审计（alpha-aware，含渐变底采样）
 *
 * 用法: node audit_contrast.js <url> [--panes] [--theme light|dark|both] [--label 名字]
 *
 * 管线（alpha-aware-contrast skill）：
 *   1. CDP 设主题（html dataset.theme）
 *   2. 遍历所有 pane（--panes 时逐个点击 tab，保证 display:none 的内容也被测）
 *   3. 枚举叶子文本节点 + SVG <text>
 *   4. 半透明背景沿父链合成；渐变底取各 color-stop 均值（避免假阳性）
 *   5. WCAG 比；≤15px 或 14~18px 非粗体 → 4.5，≥18px 或 ≥14px 粗体 → 3
 */
const c = require('/opt/aihot-v2/_qa/cdp_util.js');

const args = process.argv.slice(2);
const url = args[0] || 'https://localhost:9006/web/';
const panes = args.includes('--panes');
const label = (args.find((v, i) => args[i - 1] === '--label') || url);
const themeArg = (args.find((v, i) => args[i - 1] === '--theme') || 'light');
const styleArg = (args.find((v, i) => args[i - 1] === '--style') || 'tech');

const PROBE = `(() => {
  function parseC(s) {
    s = (s || "").trim();
    if (!s || s === "transparent") return { r:0, g:0, b:0, a:0 };
    if (s.startsWith("#")) {
      const hex = s.slice(1);
      const full = hex.length === 3 ? hex.split("").map(x=>x+x).join("") : hex;
      return { r:parseInt(full.slice(0,2),16), g:parseInt(full.slice(2,4),16),
               b:parseInt(full.slice(4,6),16), a: full.length===8 ? parseInt(full.slice(6,8),16)/255 : 1 };
    }
    let m = s.match(/^rgba?\\(([^)]+)\\)$/i);
    if (m) { const p = m[1].split(",").map(x=>parseFloat(x.trim()));
      return { r:p[0], g:p[1], b:p[2], a: p.length>3 ? p[3] : 1 }; }
    m = s.match(/^color\\(srgb\\s+([\\d.]+)\\s+([\\d.]+)\\s+([\\d.]+)(?:\\s*\\/\\s*([\\d.]+))?\\)$/i);
    if (m) return { r:Math.round(parseFloat(m[1])*255), g:Math.round(parseFloat(m[2])*255),
                    b:Math.round(parseFloat(m[3])*255), a: m[4]!=null?parseFloat(m[4]):1 };
    throw new Error("unparsed color: " + s);
  }
  function composite(fg, bg) {
    const a = fg.a;
    return { r:Math.round(fg.r*a + bg.r*(1-a)), g:Math.round(fg.g*a + bg.g*(1-a)),
             b:Math.round(fg.b*a + bg.b*(1-a)), a:1 };
  }
  function lum(c) { const f = x => { x/=255; return x<=0.03928 ? x/12.92 : Math.pow((x+0.055)/1.055,2.4); };
    return 0.2126*f(c.r) + 0.7152*f(c.g) + 0.0722*f(c.b); }
  function ratio(a, b) { const L1=lum(a), L2=lum(b); const hi=Math.max(L1,L2), lo=Math.min(L1,L2);
    return (hi+0.05)/(lo+0.05); }
  /* 从 backgroundImage 提取所有 color stop 并求均值 */
  function gradientAvg(bgImg) {
    const stops = [];
    const re = /rgba?\\([^)]+\\)|#[0-9a-fA-F]{3,8}|color\\(srgb[^)]+\\)/g;
    let m;
    while ((m = re.exec(bgImg))) {
      try { const cc = parseC(m[0]); if (cc.a > 0) stops.push(cc); } catch (e) {}
    }
    if (!stops.length) return null;
    let r=0,g=0,b=0;
    stops.forEach(s => { r+=s.r; g+=s.g; b+=s.b; });
    return { r:Math.round(r/stops.length), g:Math.round(g/stops.length), b:Math.round(b/stops.length), a:1 };
  }

  const theme = document.documentElement.getAttribute("data-theme") || "dark";
  const bodyBg = parseC(getComputedStyle(document.body).backgroundColor);
  const pageBg = bodyBg.a > 0 ? bodyBg
    : (theme === "light" ? {r:247,g:248,b:250,a:1} : {r:16,g:20,b:24,a:1});

  const out = [];
  const els = document.querySelectorAll("body *");
  for (const el of els) {
    let own = "";
    for (const n of el.childNodes) if (n.nodeType === 3) own += n.textContent;
    own = own.trim();
    if (!own) continue;
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || cs.opacity === "0") continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const fs = parseFloat(cs.fontSize) || 14;
    const bold = (parseInt(cs.fontWeight) || 400) >= 600;

    /* 背景：收集自身起向上所有非透明层，从最远向最近逐层合成。
       🔴 旧实现两两 composite 时把半透明层当成不透明，两层 rgba(0,0,0,.035)
       叠加会算出纯黑（实际是白卡片上的浅灰）→ 假阳性。 */
    let bg = null;
    {
      const layers = [];
      let p = el;
      let depth = 0;
      while (p && depth < 14) {
        const pcs = getComputedStyle(p);
        let c;
        try { c = parseC(pcs.backgroundColor); } catch (e) { c = {r:0,g:0,b:0,a:0}; }
        if (pcs.backgroundImage && pcs.backgroundImage.indexOf("gradient") >= 0) {
          const g = gradientAvg(pcs.backgroundImage);
          if (g) { layers.push(g); break; }   // 渐变层视为不透明终点
        }
        if (c.a > 0) layers.push(c);
        if (c.a >= 1) break;
        p = p.parentElement;
        depth++;
      }
      if (layers.length) {
        bg = layers[layers.length - 1];
        for (let i = layers.length - 2; i >= 0; i--) bg = composite(layers[i], bg);
      } else {
        bg = pageBg;
      }
    }

    let fg;
    try { fg = parseC(cs.color); } catch (e) { continue; }
    if (fg.a < 1) fg = composite(fg, bg);
    if (el.tagName === "text" || el.ownerSVGElement) {
      try { const fc = parseC(cs.fill); if (fc.a > 0) fg = composite(fc, bg); } catch (e) {}
    }
    const need = (fs >= 18 || (fs >= 14 && bold)) ? 3 : 4.5;
    const rr = ratio(fg, bg);
    out.push({
      txt: own.slice(0, 30),
      sel: el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") +
           (typeof el.className === "string" && el.className ? "." + el.className.trim().split(/\\s+/).slice(0,2).join(".") : ""),
      fs: Math.round(fs), bold, need, ratio: Math.round(rr * 100) / 100,
      pass: rr >= need, fg: cs.color, bg: "rgb(" + bg.r + "," + bg.g + "," + bg.b + ")",
    });
  }
  return out;
})()`;

const PANES = ['server-diy', 'timeline', 'rank', 'cats', 'archive', 'stats', 'more'];

(async () => {
  const themes = themeArg === 'both' ? ['light', 'dark'] : [themeArg];
  let grandFail = 0;
  for (const theme of themes) {
    const chrome = await c.launchChrome({ port: 9650 + Math.floor(Math.random() * 50), profile: '/opt/aihot-v2/_qa/_c_ct_' + Date.now() });
    const t = await c.openTarget(chrome.port, 'about:blank');
    const page = await c.attach(chrome.port, t);
    await page.setViewport(1440, 900, 1, false);
    await page.goto(url, 4000);
    await new Promise(r => setTimeout(r, 1200));
    await page.eval(`document.documentElement.setAttribute('data-theme','${theme}');document.documentElement.setAttribute('data-style','${styleArg}');try{localStorage.setItem('aihot_theme_v3','${theme}');localStorage.setItem('aihot_style_v1','${styleArg}')}catch(e){}`);
    await new Promise(r => setTimeout(r, 400));

    const runs = panes ? PANES : [null];
    for (const pane of runs) {
      if (pane) {
        await page.eval(`(function(){
          var b=[].slice.call(document.querySelectorAll('.v2-seg-btn')).filter(x=>x.getAttribute('data-pane')==='${pane}')[0];
          if(b) b.click();
        })()`);
        await new Promise(r => setTimeout(r, pane === 'stats' ? 2600 : 900));
      }
      const res = await page.eval(PROBE);
      const tag = "[" + label + "|" + styleArg + "|" + theme + (pane ? "|" + pane : "") + "]";
      if (res && res.__exc) { process.stdout.write(tag + " EXC " + String(res.__exc).slice(0, 200) + "\n"); continue; }
      const fails = res.filter(x => !x.pass).sort((a, b) => a.ratio - b.ratio);
      grandFail += fails.length;
      process.stdout.write("\n===== " + tag + " ===== 检查 " + res.length + " 节点 · 失败 " + fails.length + "\n");
      if (fails.length) {
        fails.slice(0, 25).forEach(f => {
          process.stdout.write("  " + f.ratio.toFixed(2) + " (需" + f.need + ") [" + f.fs + "px" + (f.bold ? "B" : "") + "] "
            + f.sel.slice(0, 44) + " | " + JSON.stringify(f.txt) + " | fg=" + f.fg + " bg=" + f.bg + "\n");
        });
        if (fails.length > 25) process.stdout.write("  ... 另有 " + (fails.length - 25) + " 个\n");
      }
    }
    await chrome.close();
  }
  process.stdout.write("\n>>> 合计失败 " + grandFail + " 个\n");
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
