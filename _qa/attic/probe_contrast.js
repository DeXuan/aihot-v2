/* probe_contrast.js — 对比度探针（纯 IIFE 表达式，供 page.eval 直接执行）
 *
 * 返回数组：{txt, sel, fs, bold, need, ratio, pass, fg, bg}
 * 管线：alpha-aware（半透明背景逐层合成 + 渐变 stop 均值 + WCAG 比）
 * 独立成文件的原因：写在模板字符串里会被二次转义，正则 flags 报
 *   "Invalid regular expression flags"（[\\]\\\\] 被拆错）。
 */
(function () {
  function parseC(s) {
    s = (s || "").trim();
    if (!s || s === "transparent") return { r: 0, g: 0, b: 0, a: 0 };
    if (s.charAt(0) === "#") {
      var hex = s.slice(1);
      var full = hex.length === 3 ? hex.split("").map(function (x) { return x + x; }).join("") : hex;
      return {
        r: parseInt(full.slice(0, 2), 16), g: parseInt(full.slice(2, 4), 16),
        b: parseInt(full.slice(4, 6), 16),
        a: full.length === 8 ? parseInt(full.slice(6, 8), 16) / 255 : 1
      };
    }
    var m = s.match(/^rgba?\(([^)]+)\)$/i);
    if (m) {
      var p = m[1].split(",").map(function (x) { return parseFloat(x.trim()); });
      return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
    }
    m = s.match(/^color\(srgb\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)(?:\s*\/\s*([\d.]+))?\)$/i);
    if (m) {
      return {
        r: Math.round(parseFloat(m[1]) * 255), g: Math.round(parseFloat(m[2]) * 255),
        b: Math.round(parseFloat(m[3]) * 255), a: m[4] != null ? parseFloat(m[4]) : 1
      };
    }
    throw new Error("unparsed color: " + s);
  }
  function composite(fg, bg) {
    var a = fg.a;
    return {
      r: Math.round(fg.r * a + bg.r * (1 - a)),
      g: Math.round(fg.g * a + bg.g * (1 - a)),
      b: Math.round(fg.b * a + bg.b * (1 - a)), a: 1
    };
  }
  function lum(c) {
    function f(x) { x /= 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); }
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function ratio(a, b) {
    var L1 = lum(a), L2 = lum(b), hi = Math.max(L1, L2), lo = Math.min(L1, L2);
    return (hi + 0.05) / (lo + 0.05);
  }
  /* 取渐变中各 color stop 的均值。
     🔴 只收 a>=0.9 的不透明 stop：半透明 stop（如 .hero 的
     rgba(99,102,241,.16)）若按原值参与均值，会把"16% 淡紫"算成
     "纯紫 #6366f1"，制造大量假阳性（实际是极浅的薰衣草底）。 */
  function gradientAvg(bgImg) {
    var stops = [];
    var re = /rgba?\([^)]+\)|#[0-9a-fA-F]{3,8}|color\(srgb[^)]+\)/g;
    var m;
    while ((m = re.exec(bgImg))) {
      try { var cc = parseC(m[0]); if (cc.a >= 0.9) stops.push(cc); } catch (e) {}
    }
    if (!stops.length) return null;
    var r = 0, g = 0, b = 0;
    stops.forEach(function (s) { r += s.r; g += s.g; b += s.b; });
    return { r: Math.round(r / stops.length), g: Math.round(g / stops.length), b: Math.round(b / stops.length), a: 1 };
  }

  var theme = document.documentElement.getAttribute("data-theme") || "dark";
  var bodyBg = parseC(getComputedStyle(document.body).backgroundColor);
  var pageBg = bodyBg.a > 0 ? bodyBg
    : (theme === "light" ? { r: 247, g: 248, b: 250, a: 1 } : { r: 16, g: 20, b: 24, a: 1 });

  var out = [];
  var els = document.querySelectorAll("body *");
  for (var i = 0; i < els.length; i++) {
    var el = els[i];
    var own = "";
    for (var k = 0; k < el.childNodes.length; k++) {
      if (el.childNodes[k].nodeType === 3) own += el.childNodes[k].textContent;
    }
    own = own.trim();
    if (!own) continue;
    var cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || cs.opacity === "0") continue;
    var rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) continue;
    var fs = parseFloat(cs.fontSize) || 14;
    var bold = (parseInt(cs.fontWeight) || 400) >= 600;

    /* 渐变文字（background-clip:text + color:transparent）无法用单一前景色衡量，
       跳过（alpha-aware skill 的已知坑：渐变按钮/文字会产生 ~1.0 假阳性） */
    var clip = cs.webkitBackgroundClip || cs.backgroundClip || "";
    if (clip === "text") continue;

    /* 背景：自身上溯收集所有非透明层，由远及近逐层合成 */
    var bg = null;
    var layers = [];
    var p = el, depth = 0;
    while (p && depth < 14) {
      var pcs = getComputedStyle(p);
      var c;
      try { c = parseC(pcs.backgroundColor); } catch (e) { c = { r: 0, g: 0, b: 0, a: 0 }; }
      if (pcs.backgroundImage && pcs.backgroundImage.indexOf("gradient") >= 0) {
        var gg = gradientAvg(pcs.backgroundImage);
        if (gg) { layers.push(gg); break; }
      }
      if (c.a > 0) layers.push(c);
      if (c.a >= 1) break;
      p = p.parentElement;
      depth++;
    }
    if (layers.length) {
      bg = layers[layers.length - 1];
      for (var j = layers.length - 2; j >= 0; j--) bg = composite(layers[j], bg);
    } else {
      bg = pageBg;
    }

    var fg;
    try { fg = parseC(cs.color); } catch (e) { continue; }
    if (fg.a < 1) fg = composite(fg, bg);
    if (el.tagName === "text" || el.ownerSVGElement) {
      try { var fc = parseC(cs.fill); if (fc.a > 0) fg = composite(fc, bg); } catch (e) {}
    }
    var need = (fs >= 18 || (fs >= 14 && bold)) ? 3 : 4.5;
    var rr = ratio(fg, bg);
    out.push({
      txt: own.slice(0, 30),
      sel: el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") +
        (typeof el.className === "string" && el.className ? "." + el.className.trim().split(/\s+/).slice(0, 2).join(".") : ""),
      fs: Math.round(fs), bold: bold, need: need,
      ratio: Math.round(rr * 100) / 100, pass: rr >= need,
      fg: cs.color, bg: "rgb(" + bg.r + "," + bg.g + "," + bg.b + ")"
    });
  }
  return out;
})()
