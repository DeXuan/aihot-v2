#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""patch_subpages_theme.py — 为全部子页注入统一深浅色主题层

目标：从主站链接点进的每个子页，都能获得与主站一致的深浅色显示与切换：
  1. 引导脚本（head）：读取与主站相同的键链 aihot_theme_v3→v2→v1→ai-daily-theme→auto，
     首屏即按用户偏好渲染 → **子页自动跟随主站主题**
  2. 令牌覆盖层（</body> 前，源序取胜）：覆盖 A 类页面的 --bg/--card/--text/--accent 等
     25 个变量为「中性刊物」色板（深/浅两套）；B 类硬编码页加 body/标题/链接兜底
  3. 悬浮切换钮（右下 FAB）：三态循环 auto→light→dark，写入 aihot_theme_v3

幂等：以 <!--v2themelayer--> 为标记；对游戏页（canvas 沉浸式）豁免。
"""
import io
import os
import re
import sys

_POS_ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = _POS_ARGS[0] if _POS_ARGS else "/var/www/aihot-v2"
MARK = "<!--v2themelayer-->"
# 🔴 2026-11-18：SKIP 不得按 basename 含 index.html —— 站点首页由 build_v2 渲染
#    （自带主题层），但 64 个子目录的 index.html（/web/chrono/、/web/forge/、
#    /web/neuroverse/ 等独立应用页）同样需要顶部返回栏/主题切换/进度条。
#    旧实现按 basename 跳过，导致这些应用页长期「进去出不来」+ 无法切主题
#    （实测 64/64 未注入）。首页排除改在 main() 里按完整路径判断。
SKIP = {"home.html", "404.html"}  # 404 自带 BOOT，勿重复注入
# 游戏页：canvas 沉浸式，主题切换会破坏体验，豁免
GAMES = {"melon-game.html", "mole-game.html", "starry-music.html"}

GRIDFIX = r'''<script>/*v2gridfix*/
(function(){
  if(window.__v2gf) return; window.__v2gf=1;
  function isGrid(el){
    var d=getComputedStyle(el).display;
    return d.indexOf('grid')===0 && d.indexOf('inline')<0;
  }
  function fix(){
    if(window.innerWidth>719) return;
    var grids=[];
    (function walk(e){
      for(var i=0;i<e.children.length;i++){
        var c=e.children[i];
        if(c.tagName==='STYLE'||c.tagName==='SCRIPT'||c.tagName==='TEMPLATE') continue;
        if(isGrid(c)) grids.push(c);
        walk(c);
      }
    })(document.body);
    for(var g=0;g<grids.length;g++){
      var el=grids[g];
      if(el.getAttribute('data-v2gf')==='1') continue;
      var cs=getComputedStyle(el);
      var gtc=cs.gridTemplateColumns;
      if(!gtc||gtc==='none') continue;
      if(gtc.split(/\s+/).filter(Boolean).length<=1) continue;
      var gr=el.getBoundingClientRect();
      if(gr.width<=0) continue;
      var padR=parseFloat(cs.paddingRight)||0;
      var limit=gr.right-padR+2;
      var over=false;
      (function scan(e,d){
        if(over||d>4) return;
        for(var i=0;i<e.children.length;i++){
          var ch=e.children[i];
          if(ch.tagName==='STYLE'||ch.tagName==='SCRIPT'||ch.tagName==='TEMPLATE') continue;
          var ccs=getComputedStyle(ch);
          if(ccs.display==='none'||ccs.visibility==='hidden'||ccs.position==='fixed') continue;
          var r=ch.getBoundingClientRect();
          if(r.width>0&&r.height>0&&r.right>limit){
            var anc=ch.parentElement, clipped=false;
            while(anc&&anc!==el){
              var o=getComputedStyle(anc).overflowX;
              if(o==='hidden'||o==='auto'||o==='scroll'){clipped=true;break;}
              anc=anc.parentElement;
            }
            if(!clipped){ over=true; return; }
          }
          scan(ch,d+1);
          if(over) return;
        }
      })(el,0);
      if(over) el.setAttribute('data-v2gf','1');
    }
  }
  function boot(){ fix(); setTimeout(fix,120); setTimeout(fix,600); }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',boot);
  else boot();
  var tm=null;
  window.addEventListener('resize',function(){
    if(tm) clearTimeout(tm);
    tm=setTimeout(function(){
      if(window.innerWidth>719) return;
      var m=document.querySelectorAll('[data-v2gf="1"]');
      for(var i=0;i<m.length;i++) m[i].removeAttribute('data-v2gf');
      fix();
    },200);
  },{passive:true});
})()</script>'''


BOOT = (
    "<script>/*v2theme*/"
    "(function(){try{"
    "var KS=['aihot_theme_v3','aihot_theme_v2','aihot_theme_v1','ai-daily-theme'],m='auto';"
    "for(var i=0;i<KS.length;i++){var v=localStorage.getItem(KS[i]);if(v==='auto'||v==='light'||v==='dark'){m=v;break;}}"
    "var t=(m==='light'||m==='dark')?m:"
    "((window.matchMedia&&matchMedia('(prefers-color-scheme: light)').matches)?'light':'dark');"
    "var d=document.documentElement;d.setAttribute('data-theme-mode',m);d.setAttribute('data-theme',t);"
    # 🔴 2026-10-19：页面自带旧版主题脚本（var KEY="aihot_theme_v1"）在本引导之后运行，
    # 读旧键（用户从未设过）→ 回退系统偏好 → 把已设好的 data-theme 覆盖成 light。
    # 全站 1141/1231 页带此脚本（曾致「深色偏好丢失」+ 审计背景异常虚高）。
    # 解法：引导解析出明确 light/dark 时镜像写旧键，旧脚本读到的就是同一主题；
    # m='auto' 时不写 —— 旧脚本回退系统偏好，与引导的 t 解析逻辑一致，不会冲突。
    "if(m==='light'||m==='dark'){try{localStorage.setItem('aihot_theme_v1',m);}catch(e3){}}"
    # 风格维度（data-style）：与主站同一把钥匙 aihot_style_v1，子页自动跟随主站风格
    "var SS=['tech','minimal','warm','pro'],sv=null;"
    "try{sv=localStorage.getItem('aihot_style_v1');}catch(e2){}"
    "if(SS.indexOf(sv)<0)sv='tech';d.setAttribute('data-style',sv);"
    "}catch(e){}})();</script>"
)

# 主题风格切换入口（子页）：桌面端并入顶部返回栏，移动端右下角胶囊浮钮。
# ⚠️ 按钮由脚本运行时创建，**不改动 HOME_BAR 常量** —— strip_layer 靠 HOME_BAR 精确
# 匹配剥离旧栏，改常量会让已注入的 240 个页面剥不掉旧栏、再追加新栏（曾踩过：叠两层）。
STYLE_SWITCH = (
    "<script>/*v2style3*/(function(){"
    "var KS=['tech','minimal','warm','pro'];"
    "var NM={tech:'科技',minimal:'极简',warm:'暖阳',pro:'暗夜'};"
    "var KEY='aihot_style_v1';"
    "function cur(){var v=null;try{v=localStorage.getItem(KEY);}catch(e){}"
    "return KS.indexOf(v)>=0?v:'tech';}"
    "function paint(k){var ls=document.querySelectorAll('[data-v2-style-label]');"
    "for(var i=0;i<ls.length;i++){ls[i].textContent=NM[k]||k;var pb=ls[i].closest('button');if(pb)pb.setAttribute('aria-label','🎨'+(NM[k]||k)+' · 切换主题风格');}}"
    "function apply(k){document.documentElement.setAttribute('data-style',k);"
    "try{localStorage.setItem(KEY,k);}catch(e){}paint(k);"
    "var bs=document.querySelectorAll('[data-v2-style-btn],[data-v2-style-label]');"
    "for(var i=0;i<bs.length;i++){bs[i].setAttribute('title','主题风格（当前：'+NM[k]+'）');}}"
    "function next(){var i=KS.indexOf(cur());apply(KS[(i+1)%KS.length]);}"
    "apply(cur());"
    # 页面自带主站式面板入口（如书架页工具栏）时不再造 FAB，避免两个入口打架；
    # 但自带按钮若是死按钮（如 bookmarks #styleBtn：aria-haspopup 声明了面板却从未接线），
    # 用户点了没反应 —— 此处给它绑定与 FAB 同源的 next() 循环，并卸掉名不副实的 popup 语义。
    "var own=document.querySelector('[data-v2-style-btn]');"
    "if(own){own.removeAttribute('aria-haspopup');own.removeAttribute('aria-expanded');"
    "own.addEventListener('click',next);own.setAttribute('title','主题风格（当前：'+NM[cur()]+'）');return;}"
    "function mk(cls){var b=document.createElement('button');b.className=cls;b.id=cls;b.type='button';"
    "b.setAttribute('aria-label','🎨'+NM[cur()]+' · 切换主题风格');b.title='主题风格';"
    "var ic=document.createElement('span');ic.setAttribute('aria-hidden','true');"
    "ic.textContent='\\uD83C\\uDFA8';"
    "var tx=document.createElement('span');tx.className='v2-fab-txt';"
    "tx.setAttribute('data-v2-style-label','');"
    "b.appendChild(ic);b.appendChild(tx);b.addEventListener('click',next);return b;}"
    "var bar=document.querySelector('.v2-topbar');"
    "if(bar){bar.appendChild(mk('v2-topbar-style'));}"
    "document.body.appendChild(mk('v2-style-fab'));"
    "paint(cur());"
    # 移动端热区补强（2026-10-10）：用**内联样式**给两个按钮补最小尺寸。
    # 为什么必须内联：内容页（server-diy/*.html 等 250+ 页）自带内联 <style>，
    # 普遍有 `*{...}` 重置或更高特异度选择器，外层注入层的
    # `#v2-style-fab{min-width:44px}` 在这些页面上被压掉，
    # 实测 computed 是 display:inline-block / min-height:0 / padding:0，
    # 按钮塌成 22×21，远不到 44×44 触控标准（WCAG 2.5.5）。
    # 内联 style 优先级高于任何作者样式，是唯一在异构页面上都确定生效的手段。
    "try{(function(){"
    "var mq=window.matchMedia&&window.matchMedia('(max-width:900px)');if(!mq)return;"
    "var fit=function(){var on=mq.matches;"
    "var fab=document.querySelector('.v2-style-fab');"
    "var top=document.querySelector('.v2-topbar-style');"
    "if(fab){fab.style.minWidth='44px';fab.style.minHeight='44px';"
    "fab.style.height='44px';fab.style.width='44px';fab.style.padding='0';"
    "fab.style.boxSizing='border-box';fab.style.flexShrink='0';"
    "fab.style.display='inline-flex';"
    "fab.style.alignItems='center';fab.style.justifyContent='center';}"
    "if(top){top.style.minHeight='44px';top.style.padding='0 14px';"
    "top.style.boxSizing='border-box';top.style.display=on?'none':'';}};"
    "fit();"
    "if(mq.addEventListener)mq.addEventListener('change',fit);"
    "else if(mq.addListener)mq.addListener(fit);"
    "})();}catch(e){}"
    "})();</script>"
)

# 主题风格层：由 tools/gen_theme_layer.py 生成（勿手改）。
# 子页命名空间与主站不同（--bg/--card/--text），需单独派生一份。
STYLE_LAYER = r"""
/* ---- 主题风格层（子页命名空间，由 tools/gen_theme_layer.py 生成）---- */
html[data-style="tech"][data-theme="dark"]{--bg:#101418;--bg2:#15191f;--bg3:#171c22;--card:#171c22;--card-2:#1c222a;--border:rgba(255,255,255,.09);--border-strong:rgba(255,255,255,.16);--text:#e8ecf1;--text2:#98a3b1;--text3:#7d8899;--accent:#4f8cff;--primary:#2563eb;--primary2:#7c3aed;--primary-dark:#2563eb;--chip-bg:#252a2f;--chip-ink:#a8b3c0;--pill-bg:#1f242a;--pill-ink:#a8b3c0;--code-bg:#1a2027;--code-text:#e8ecf1;--danger:#f26d6d;--success:#34d399;--info:#22d3ee;--gradient1:#2563eb;--gradient2:#7c3aed;--gradient3:#22d3ee;--shadow:0 16px 40px rgba(0,0,0,.45)}
html[data-style="tech"][data-theme="dark"] .v2-topbar{border-bottom-color:#3c4045}
html[data-style="tech"][data-theme="light"]{--bg:#f7f8fa;--bg2:#eef0f3;--bg3:#ffffff;--card:#ffffff;--card-2:#fbfcfe;--border:rgba(0,0,0,.08);--border-strong:rgba(0,0,0,.15);--text:#14181d;--text2:#5b6472;--text3:#666f7d;--accent:#1d4ed8;--primary:#2563eb;--primary2:#7c3aed;--primary-dark:#2563eb;--chip-bg:#f2f2f2;--chip-ink:#4e5764;--pill-bg:#f6f6f6;--pill-ink:#4e5764;--code-bg:#f1f3f6;--code-text:#14181d;--danger:#b52b2b;--success:#0b7a54;--info:#075e69;--gradient1:#2563eb;--gradient2:#7c3aed;--gradient3:#075e69;--shadow:0 16px 40px rgba(0,0,0,.18)}
html[data-style="tech"][data-theme="light"] .v2-topbar{border-bottom-color:#d9d9d9}
html[data-style="minimal"][data-theme="dark"]{--bg:#0a0b0c;--bg2:#101113;--bg3:#131517;--card:#131517;--card-2:#191b1e;--border:rgba(255,255,255,.13);--border-strong:rgba(255,255,255,.30);--text:#f4f5f7;--text2:#adb3bd;--text3:#8b929d;--accent:#8fb3ea;--primary:#e6e9ee;--primary2:#b8bfc9;--primary-dark:#e6e9ee;--chip-bg:#26282a;--chip-ink:#b6bcc6;--pill-bg:#1e2021;--pill-ink:#b6bcc6;--code-bg:#191b1e;--code-text:#f4f5f7;--danger:#e08e8e;--success:#8dc9a8;--info:#8fb8cf;--gradient1:#e6e9ee;--gradient2:#b8bfc9;--gradient3:#8fb8cf;--shadow:0 14px 34px rgba(0,0,0,.5)}
html[data-style="minimal"][data-theme="dark"] .v2-topbar{border-bottom-color:#5a5b5d}
html[data-style="minimal"][data-theme="light"]{--bg:#ffffff;--bg2:#f4f5f6;--bg3:#ffffff;--card:#ffffff;--card-2:#fafbfc;--border:rgba(0,0,0,.13);--border-strong:rgba(0,0,0,.30);--text:#0d0f11;--text2:#4b5158;--text3:#63696f;--accent:#0b5cad;--primary:#17191c;--primary2:#454b52;--primary-dark:#17191c;--chip-bg:#ededed;--chip-ink:#454b52;--pill-bg:#f5f5f5;--pill-ink:#454b52;--code-bg:#f1f2f4;--code-text:#0d0f11;--danger:#a92d26;--success:#0c6b48;--info:#0a6572;--gradient1:#17191c;--gradient2:#454b52;--gradient3:#0a6572;--shadow:0 14px 34px rgba(0,0,0,.14)}
html[data-style="minimal"][data-theme="light"] .v2-topbar{border-bottom-color:#b2b2b2}
html[data-style="warm"][data-theme="dark"]{--bg:#16120f;--bg2:#1c1713;--bg3:#211a15;--card:#211a15;--card-2:#292118;--border:rgba(255,228,196,.13);--border-strong:rgba(255,228,196,.30);--text:#f7ece0;--text2:#c9b49c;--text3:#a28d74;--accent:#f0a860;--primary:#f0a860;--primary2:#d97a34;--primary-dark:#f0a860;--chip-bg:#352c25;--chip-ink:#d3bfa6;--pill-bg:#2c241e;--pill-ink:#d3bfa6;--code-bg:#241c16;--code-text:#f7ece0;--danger:#e2705f;--success:#9ec97e;--info:#7fb6a8;--gradient1:#f0a860;--gradient2:#d97a34;--gradient3:#7fb6a8;--shadow:0 16px 40px rgba(40,24,10,.5)}
html[data-style="warm"][data-theme="dark"] .v2-topbar{border-bottom-color:#64574a}
html[data-style="warm"][data-theme="light"]{--bg:#fbf5ec;--bg2:#f4ead9;--bg3:#fffdf8;--card:#fffdf8;--card-2:#fdf7ee;--border:rgba(90,58,26,.14);--border-strong:rgba(90,58,26,.28);--text:#2b211a;--text2:#6b5847;--text3:#7d6653;--accent:#a04d10;--primary:#a04d10;--primary2:#8a3a1e;--primary-dark:#a04d10;--chip-bg:#f0ebe4;--chip-ink:#5d4c3c;--pill-bg:#f7f3ed;--pill-ink:#5d4c3c;--code-bg:#f0e6d6;--code-text:#2b211a;--danger:#b33424;--success:#356a26;--info:#0f6f63;--gradient1:#a04d10;--gradient2:#8a3a1e;--gradient3:#0f6f63;--shadow:0 18px 44px rgba(120,80,40,.22)}
html[data-style="warm"][data-theme="light"] .v2-topbar{border-bottom-color:#d1c6ba}
html[data-style="pro"][data-theme="dark"]{--bg:#0f1420;--bg2:#131a28;--bg3:#151c2b;--card:#151c2b;--card-2:#1c2536;--border:rgba(150,180,255,.12);--border-strong:rgba(150,180,255,.28);--text:#dfe6f2;--text2:#9aa7bd;--text3:#7e8ca3;--accent:#6ea8fe;--primary:#7aa2f7;--primary2:#4fd1c5;--primary-dark:#7aa2f7;--chip-bg:#1e283e;--chip-ink:#a7b4c9;--pill-bg:#1a2336;--pill-ink:#a7b4c9;--code-bg:#111826;--code-text:#dfe6f2;--danger:#f07178;--success:#56d364;--info:#4fd1c5;--gradient1:#7aa2f7;--gradient2:#4fd1c5;--gradient3:#4fd1c5;--shadow:0 16px 40px rgba(3,7,18,.6)}
html[data-style="pro"][data-theme="dark"] .v2-topbar{border-bottom-color:#394766}
html[data-style="pro"][data-theme="light"]{--bg:#f2f4f8;--bg2:#e6eaf1;--bg3:#ffffff;--card:#ffffff;--card-2:#f7f9fc;--border:rgba(15,26,43,.12);--border-strong:rgba(15,26,43,.26);--text:#0f1a2b;--text2:#4d5a70;--text3:#5f6b7f;--accent:#0f62fe;--primary:#0f62fe;--primary2:#006d6e;--primary-dark:#0f62fe;--chip-bg:#e9eaec;--chip-ink:#43505f;--pill-bg:#f3f4f4;--pill-ink:#43505f;--code-bg:#eef1f6;--code-text:#0f1a2b;--danger:#c1322a;--success:#0f7a52;--info:#0072a3;--gradient1:#0f62fe;--gradient2:#006d6e;--gradient3:#0072a3;--shadow:0 16px 40px rgba(7,17,33,.16)}
html[data-style="pro"][data-theme="light"] .v2-topbar{border-bottom-color:#c1c3c8}

/* ---- 子页风格切换入口（桌面并进顶部返回栏 / 移动端右下胶囊）---- */
.v2-topbar-style{display:inline-flex;align-items:center;gap:5px;margin-left:6px;
padding:5px 10px;border-radius:8px;border:1px solid var(--border-strong);
background:transparent;color:var(--text);font:inherit;font-size:12px;font-weight:600;
cursor:pointer;min-height:32px;white-space:nowrap}
.v2-topbar-style:hover{background:var(--card)}
.v2-topbar-style .v2-fab-txt{font-size:12px;font-weight:600;line-height:1}
#v2-style-fab{position:fixed;right:calc(env(safe-area-inset-right) + 16px);
bottom:calc(env(safe-area-inset-bottom) + 68px);z-index:9999;display:inline-flex;
align-items:center;justify-content:center;gap:5px;padding:0 14px;width:auto;
min-width:44px;height:44px;border-radius:22px;border:1px solid var(--border-strong);
color:var(--text);font:inherit;font-size:13px;cursor:pointer;
background:color-mix(in srgb,var(--card) 88%,transparent);box-shadow:var(--shadow);
-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px)}
#v2-style-fab:hover{transform:translateY(-2px)}
#v2-style-fab .v2-fab-txt{font-size:13px;font-weight:600;line-height:1}
/* #460-7：基态已 display:inline-flex，全端显示浮钮（topbar 已于 2026-10-11 移除） */

@media print{.v2-topbar-style,#v2-style-fab{display:none!important}}

/* ---- 移动端专项（MOBILE-POLISH-SUBPAGES，2026-10-10）----
   ⚠️ 本块必须写在生成器里，不能手改 patch_subpages_theme.py 的 STYLE_LAYER ——
      write_patch() 用 re.S 整体替换该常量，手改会被下次生成抹掉。
   实测（真实浏览器 320/375/390/414/430 五档）：
     · #v2-style-fab 只有 22×21，远不到 44×44
       根因：按钮内容是两个 span（emoji + 文字标签），paint() 在无标签时
       把 .v2-fab-txt 留空 → flex 容器无内容撑开，且 height:44px 被
       「内容为空 + 无 min-height 兜底」压回内容高度。
       修法：min-height + flex-shrink:0 + 固定图标尺寸，三者齐备才不塌。
     · 注入层出现 11.5px 字号，移动端正文不低于 12px。*/
@media (max-width:900px){
  #v2-style-fab,#v2-theme-fab,#v2-home-fab{
    /* ⚠️ 这三个必须 !important：内容页自带内联 <style> 里有
       `#v2-style-fab{...}` 之类更高优先级或后写入的规则，
       实测不加时按钮只有 22×21（内容塌陷，非 CSS 缺陷而是 flex 无内容撑开）。
       min-height 与固定 icon 尺寸齐备才不塌。 */
    min-width:44px!important;min-height:44px!important;height:44px!important;
    width:auto;box-sizing:border-box;flex-shrink:0;
    align-items:center;justify-content:center}
  #v2-style-fab{width:44px!important;padding:0!important}
  #v2-style-fab .v2-fab-txt{display:none!important}
  #v2-style-fab span[aria-hidden]{font-size:16px!important;line-height:1!important;display:block!important}
  .v2-topbar-style{min-height:44px;padding:0 14px;font-size:13px}
  #v2-topbar,.v2-topbar a,.v2-topbar button{font-size:12px}
  .v2-fab-txt{font-size:12px}
  /* 子页表格与代码：移动端字号下限 12px。
     ⚠️ 必须 !important —— 内容页（server-diy/*.html 等）大量使用
     **内联 style 属性**（style="font-size:11.5px"），
     内联样式特异性高于任何选择器，不加 !important 一律盖不住。
     实测：11.5px 的表格数字与结论短句在 320px 上已难辨认。 */
  /* B2 修复（2026-10-18）：收窄到表格/代码类，不再压平正文 p/li */
  table:not(.table-wrap table) td,
  table:not(.table-wrap table) th,
  .mono,.kpi .k,.kpi .d,.badge,.sub,.k,.d{font-size:12px}
  /* 表格移动端兜底：不破坏布局，只限制宽度（2026-10-18 B1 修复：display:block 使 table-layout:fixed 失效） */
  table{max-width:100%!important;width:100%!important;border-collapse:collapse}
}

/*v2-dark-legacy-ctrl*/ /* 深色模式：页面自带的浅色控件需跟随主题。
   全站逐页审计发现 1200+ 页共性问题 —— 旧日报页自带 .theme-toggle（硬编码
   background:#fff，深色下白底刺眼），以及风格切换钮 .v2-style-fab 底色偏浅。
   子页变量是 --card/--text/--border-strong（不是 --v2-*），见子页注入三铁律。 */
html[data-theme="dark"] .theme-toggle{background:var(--card,#171c22)!important;
  color:var(--text,#e8ecf1)!important;border-color:var(--border-strong,rgba(255,255,255,.16))!important}
html[data-theme="dark"] .v2-style-fab{background:var(--card,#171c22)!important;
  color:var(--text,#e8ecf1)!important}
@media (max-width:640px){
  .theme-toggle{width:44px!important;height:44px!important}
}

/*v2-dark-bg-override*/ /* 深色模式：内联硬编码浅色背景兜底（第二版）。
   全站逐页审计（1228 页）发现 1168 页在深色模式下有浅色背景（95%）。
   ⚠️ 第一版写的是 [style*="background:#fff"]，只命中 background: 简写，
      漏掉 background-color: 写法 —— dating-guide 的 1086 处一处没变。
      属性选择器是子串匹配，直接匹配颜色值能覆盖所有写法
      （background / background-color / border-color 都能命中）。
      副作用可控：白字元素被改深底后仍是白字，依然可读。 */
html[data-theme="dark"] [style*="#fff"],
html[data-theme="dark"] [style*="#ffffff"],
html[data-theme="dark"] [style*="white"],
html[data-theme="dark"] [style*="rgb(255"],
html[data-theme="dark"] [style*="#f7f8fa"],
html[data-theme="dark"] [style*="#fafafa"],
html[data-theme="dark"] [style*="#f5f5f5"],
html[data-theme="dark"] [style*="#f8f9fa"],
html[data-theme="dark"] [style*="#fbfbfb"]{
  background-color:var(--card,#171c22)!important;
  color:var(--text,#e8ecf1)!important;
}
/* 浅色模式反向兜底：避免深色硬编码在浅色下变成黑底 */
html[data-theme="light"] [style*="background:#101418"],
html[data-theme="light"] [style*="background:#171c22"],
html[data-theme="light"] [style*="background:#1a1a1a"]{
  background-color:var(--card,#fff)!important;
  color:var(--text,#14181d)!important;
}
"""
# #12（2026-11-30）：主题层 CSS 外置——38KB/页 × 2944 页 → 单文件 + link 标签
# CSS 实体由 tools 层写入 /web/v2-theme-layer.css（内容=live canonical，hash=f1e2ef1a）
# 若未来主题层 CSS 变更：更新 CSS 文件并同步 hash
OVERRIDE = MARK + '<link rel="stylesheet" href="/web/v2-theme-layer.css?v=f1e2ef1a">'


# 风格层并入覆盖层：置于 </style> 前，保证源序压过 :root 默认色板
OVERRIDE = OVERRIDE.replace("</style>", STYLE_LAYER + "</style>")

FAB = (
    '<button id="v2-theme-fab" type="button" aria-label="切换深浅色" title="切换深浅色">🌗</button>'
    "<script>/*v2theme-fab*/"
    "(function(){var b=document.getElementById('v2-theme-fab');if(!b)return;"
    "var IC={auto:'🌗',light:'☀️',dark:'🌙'};"
    "function cur(){var m=document.documentElement.getAttribute('data-theme-mode')||'auto';"
    "if(m!=='light'&&m!=='dark')m='auto';return m;}"
    "function paint(){var m=cur();b.textContent=IC[m]||'🌗';}"
    "function apply(m){var t=(m==='light'||m==='dark')?m:"
    "((window.matchMedia&&matchMedia('(prefers-color-scheme: light)').matches)?'light':'dark');"
    "var d=document.documentElement;d.setAttribute('data-theme-mode',m);d.setAttribute('data-theme',t);"
    "try{localStorage.setItem('aihot_theme_v3',m);}catch(e){}paint();}"
    "b.addEventListener('click',function(){"
    "var seq=['auto','light','dark'];var i=seq.indexOf(cur());apply(seq[(i+1)%3]);});"
    "paint();})();</script>"
)

WCG = (
    '<script>/*v2wcag*/' +
    r"""(function(){
function lin(v){return v<=0.04045?v/12.92:Math.pow((v+0.055)/1.055,2.4)}
function L(r,g,b){return .2126*lin(r/255)+.7152*lin(g/255)+.0722*lin(b/255)}
function cr(a,b){var x=Math.max(a,b),y=Math.min(a,b);return(x+.05)/(y+.05)}
// alpha<0.9 视为透明，返回 null。
// 否则 getComputedStyle 的 "rgba(0,0,0,0)" 会被当成不透明黑色，
// 导致所有元素误判背景为黑 → 白底文字被"修复"成更深/更亮的白。
function px(c){if(typeof c!=='string')return null;
 var m=/^color\(srgb\s*([-.0-9]+)\s+([-.0-9]+)\s+([-.0-9]+)(?:\s*\/\s*([-.0-9]+))?/i.exec(c);
 if(m){var a4=m[4]===undefined?1:+m[4];if(a4>1)a4/=255;
  if(a4<0.9)return null;return[255*+m[1],255*+m[2],255*+m[3]]}
 var r=/rgba?\(\s*([0-9.]+)[,\s]+([0-9.]+)[,\s]+([0-9.]+)(?:\s*[,\s/]\s*([0-9.]+))?/i.exec(c);
 if(!r)return null;
 var a=r[4]===undefined?1:+r[4];if(a>1)a/=255;
 if(a<0.9)return null;return[+r[1],+r[2],+r[3]]}
function cols(s){var out=[],re=/rgba?\([^)]*\)|color\(srgb[^)]*\)/gi,m;
 while((m=re.exec(s))){var c=px(m[0]);if(c)out.push(c)}return out}
// 优先取元素自身的渐变 stops，否则取第一个不透明祖先背景。
// 🔴 2026-10-13 修订：原实现把 alpha<0.9 的背景一律丢弃，导致自带半透明深底的
// 元素（PV 徽章 rgba(30,41,59,.72)）被误判成"白底"，白字被推向深灰 → 1.18:1。
// 现改为：自身上溯收集所有层（含半透明），由远及近按 alpha 逐层合成。
function bgc(e){var layers=[],n=e,i=0;
 while(n&&i<40){var cs=getComputedStyle(n);
  if(cs.backgroundImage&&cs.backgroundImage!=='none'){var g=cols(cs.backgroundImage);
   if(g.length){layers.push({c:g[0],a:1});break}}
  var m=/rgba?\(\s*([0-9.]+)[,\s]+([0-9.]+)[,\s]+([0-9.]+)(?:\s*[,\s/]\s*([0-9.]+))?/i.exec(cs.backgroundColor);
  if(m){var a=m[4]===undefined?1:+m[4];if(a>1)a/=255;
   if(a>=0.999){layers.push({c:[+m[1],+m[2],+m[3]],a:1});break}
   if(a>0.001){layers.push({c:[+m[1],+m[2],+m[3]],a:a})}}
  n=n.parentElement;i++}
 if(!layers.length)return null;
 var out=layers[layers.length-1].c;
 for(var j=layers.length-2;j>=0;j--){var t=layers[j],al=t.a;
  out=[Math.round(t.c[0]*al+out[0]*(1-al)),Math.round(t.c[1]*al+out[1]*(1-al)),Math.round(t.c[2]*al+out[2]*(1-al))]}
 return [out]}
function sh(c,t,k){return[c[0]+(t[0]-c[0])*k,c[1]+(t[1]-c[1])*k,c[2]+(t[2]-c[2])*k]}
// 含容器标签：文章正文常把文本直接写在 <div> 里，漏掉就会留下"白底白字"
var SEL='h1,h2,h3,h4,h5,h6,p,li,span,td,th,dt,dd,small,strong,b,em,i,u,cite,q,blockquote,figcaption,code,a,div,section,article,figure,summary,details,hgroup,header,footer,main,aside,caption,tbody,thead,button,label,nav,time,mark,del,ins,kbd,samp,output';
var CAP=1000;
function fix(){
 var ls=document.querySelectorAll(SEL),c=0;
 for(var k=0;k<ls.length;k++){
  if(c>=CAP)break;
  var e=ls[k];
  // v10: no skip for data-wcag
  if(e.offsetWidth<1||e.offsetHeight<1)continue;
  if(!e.textContent.trim())continue;
  var cs=getComputedStyle(e);
  /* 🔴 自身正在过渡 background-color/color 时，读到的背景是中间态，必然误判
     （.style-btn 的 background-color .14s 就曾把 #e8ecf1 误推向 #747679）。
     ⚠️ 必须放在 cs 声明之后 —— 放在之前会 ReferenceError 让整个 fix() 崩掉。 */
  {var tp=(cs.transitionProperty||'');
   if((tp==='all'||tp.indexOf('background-color')>=0||tp.indexOf('color')>=0)
       &&(parseFloat(cs.transitionDuration)||0)>0)continue;}
  var tc=px(cs.color);if(!tc)continue;
  var bg=bgc(e);if(!bg)continue;
  var la=L(tc[0],tc[1],tc[2]);
  var bgL=[];
  for(var j=0;j<bg.length;j++)bgL.push(L(bg[j][0],bg[j][1],bg[j][2]));
  // 取所有背景候选中的最劣对比度（保守）
  var wr=99;
  for(j=0;j<bgL.length;j++){var q=cr(la,bgL[j]);if(q<wr)wr=q}
  var fs=parseFloat(cs.fontSize),fw=parseFloat(cs.fontWeight)||400;
  var big=fs>=18.66||(fs>=14&&fw>=700);
  var thr=big?3:4.5;
  if(wr>=thr)continue;
  // 双向搜索：向黑 / 向白，取改动最小且对全部背景色都达标的那一档。
  // v4 的错误在于用 wl>la 猜方向 —— 当文字与背景同为浅色时
  // 该启发式会把浅字继续推白，形成"白底白字"。
  var best=null;
  var dirs=[[0,0,0],[255,255,255]];
  for(var d=0;d<2&&!best;d++){
   for(var kk=0.05;kk<=1.0001;kk+=0.05){
    // 关键：必须用"取整后"的色值判定。真实渲染的是整数 rgb()，
    // 若用浮点值判定达标、输出时才 Math.round，会掉到阈值下方 0.02 左右。
    var f=sh(tc,dirs[d],kk);
    var ri=[Math.round(f[0]),Math.round(f[1]),Math.round(f[2])];
    var lf=L(ri[0],ri[1],ri[2]),ok=true;
    for(j=0;j<bgL.length;j++){if(cr(lf,bgL[j])<thr){ok=false;break}}
    if(ok){best={f:ri,k:kk};break}
   }
  }
  if(!best){
   // 极值兜底：黑/白两端中最终对比度更高的方向
   var k1=0,k2=0;
   for(j=0;j<bgL.length;j++){
    var a1=cr(L(0,0,0),bgL[j]),a2=cr(L(255,255,255),bgL[j]);
    k1=k1?Math.min(k1,a1):a1;k2=k2?Math.min(k2,a2):a2}
   best={f:k1>=k2?[0,0,0]:[255,255,255],k:1};
  }
  (window.__wclog=window.__wclog||[]).push({t:e.tagName,
   txt:((e.childNodes[0]&&e.childNodes[0].nodeType===3)?e.childNodes[0].textContent:'').trim().slice(0,12),
   fs:cs.fontSize,fw:cs.fontWeight,big:big,orig:cs.color,
   bg:bg.map(function(b){return b.join(',')}).join('|'),
   wr:+wr.toFixed(2),thr:thr,k:+best.k.toFixed(2),
   now:best.f.map(function(v){return Math.round(v)}).join(',')});
  e.setAttribute('data-wcprev',e.style.color||'');
  e.setAttribute('data-wcimp',e.style.getPropertyPriority('color')||'');
  e.setAttribute('data-wcag','1');c++;
  e.style.setProperty('color','rgb('+best.f[0]+','+best.f[1]+','+best.f[2]+')','important');
 }
}
function reset(){var ls=document.querySelectorAll('[data-wcag]');
 for(var k=0;k<ls.length;k++){var e=ls[k];
  var p=e.getAttribute('data-wcprev')||'';
  if(p)e.style.setProperty('color',p,e.getAttribute('data-wcimp')||'');
  else e.style.removeProperty('color');
  e.removeAttribute('data-wcag')}
 window.__wclog=null}
var rt=false;
/* 🔴 2026-10-12→13：原去抖 0ms。主题切换时带 transition 的元素
   （如 .style-btn 的 background-color .14s）会处在过渡中间态，
   getComputedStyle 返回浅色背景 → 把浅色文字误推向深灰（#e8ecf1 → #747679）。
   380ms 覆盖常见过渡时长。 */
function go(){if(rt)return;rt=true;
 setTimeout(function(){rt=false;fix()},380)}
if(document.readyState==='complete')go();
else window.addEventListener('load',go);
setTimeout(go,1200);
new MutationObserver(function(ms){for(var i=0;i<ms.length;i++){
 if(ms[i].attributeName==='data-theme'){reset();go();return}}})
 .observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
})();"""
    + '</script>'
)

# 返回首页浮钮（优化项3）
#修复 2026-10-09：原为纯符号 ⌂，且与主题按钮并排在右下角，
# 用户找不到（反馈"无法点返回键返回"）。
# 改为「符号 + 文字」胶囊形，并在 ≥720px 视口隐藏浮钮、改用顶部返回栏 ——
# 长文页顶部是用户最熟悉的返回位置，且滚动时始终可见。
# 返回上一页浮钮（2026-10-11 改造）
# 用户反馈：顶部"返回首页"条视觉不够美观，改为右下角固定的"返回上一页"按钮，
# 紧邻"深暗色"风格切换按钮（#v2-style-fab）左侧，间距 8px。
# 调用 history.back() 返回浏览器上一页，而不是固定跳回首页。
HOME_BTN = ('<button id="v2-home-fab" type="button" onclick="history.length>1 ? history.back() : location.href=&apos;/web/&apos;" '
            'title="返回上一页" aria-label="返回上一页">'
            '<span class="v2-fab-ico" aria-hidden="true">\u2190</span>'
            '<span class="v2-fab-txt">返回</span></button>')

# 顶部返回栏已移除（2026-10-11 用户要求）。返回入口统一为右下角 #v2-home-fab。
# 顶部返回栏已按用户要求移除（2026-10-11）：
# 视觉不美观 + 强制跳首页不符合用户预期。
# 现在返回入口统一为右下角 #v2-home-fab（history.back()）。
# 注意：strip_layer() 依赖 HOME_BAR 常量做精确剥离，改为空串后 replace 无害。
HOME_BAR = ""

# ── A1（2026-10-18 第五轮）：子页阅读增强合并层 ──────────────────────────
# 把 F2（进度条+续读）、F3（目录）、F4（分享）三段合并为一个注入单元：
#   · 单一 <style id="v2-read-css"> + 单一 <script>/*v2read*/，省掉 2 套标签与 IIFE 骨架；
#   · 三个悬浮件同批创建，避免各自 appendChild 时的重排；
#   · 共享 toast / copyText / 滚动节流，重复逻辑只保留一份。
# 本层同时承担两项增强：
#   · 目录当前章节高亮（.is-cur）：复用进度条的 rAF 节流，不额外挂 scroll 监听；
#   · 读到底标记：滚到末尾 40px 内时进度条转 success 色，并记 aihot_readdone_v1。
# 主题合规：目录链接用 --text2（pro/light 下 4.71 → 约 8.2），消除 AA 余量过小的隐患。
# 深色兜底 JS：按 computed 亮度改写浅底元素（CSS 属性选择器够不到类定义）
DARKFIX = r"""<script>/*v2darkfix*/(function(){
  if(window.__v2DarkFix){return}window.__v2DarkFix=1;
  function lum(c){
    var m=/rgba?\(([^)]+)\)/.exec(c||'');if(!m)return null;
    var p=m[1].split(',').map(Number);
    var a=p.length>3?p[3]:1;if(a<0.5)return null;
    return (p[0]||0)*0.299+(p[1]||0)*0.587+(p[2]||0)*0.114;
  }
  function fix(){
    if(document.documentElement.getAttribute('data-theme')!=='dark')return;
    var all=document.querySelectorAll('body *');
    for(var i=0;i<all.length;i++){
      var el=all[i];
      if(el.id&&el.id.indexOf('v2-')===0)continue;          /* 不动注入层自己的控件 */
      if(el.closest&&el.closest('.v2-toast,.v2-share-fb'))continue;
      var cs=getComputedStyle(el);
      var l=lum(cs.backgroundColor);
      if(l===null||l<=200)continue;
      el.style.setProperty('background-color','#171c22','important');
      var cl=lum(cs.color);
      if(cl!==null&&cl<80){el.style.setProperty('color','#e8ecf1','important')}
    }
  }
  setTimeout(fix,0);
  try{
    new MutationObserver(fix).observe(document.documentElement,
      {attributes:true,attributeFilter:['data-theme']});
  }catch(e){}
})()</script>"""

NEWTAB = r'''<script>/*v2newtab*/(function(){if(window.__v2NewTabInited)return;window.__v2NewTabInited=1;document.addEventListener('click',function(ev){if(window.innerWidth<720)return;var t=ev.target;var a=t&&t.closest?t.closest('a[data-v2-newtab]'):null;if(!a){var u=t&&t.closest?t.closest('a[href^="/web/mp-"]'):null;if(u&&/\.html(\?|#|$)/.test(u.getAttribute('href')||''))a=u}if(!a)return;if(a.getAttribute('target'))return;if(ev.metaKey||ev.ctrlKey||ev.shiftKey||ev.altKey||ev.button!==0)return;var mk=a.getAttribute('data-v2-newtab');if(mk!==null&&mk!=='1')return;a.setAttribute('target','_blank');a.setAttribute('rel','noopener noreferrer')},true)})()</script>''' 
READ = r'''<style id="v2-read-css">#v2-progress{position:fixed!important;top:0!important;left:0!important;right:0!important;height:3px!important;z-index:9997!important;pointer-events:none!important;margin:0!important;padding:0!important;opacity:0;transition:opacity .2s ease;background:transparent!important}#v2-progress.is-on{opacity:1}#v2-progress>i{display:block!important;height:100%!important;width:0;margin:0!important;background:var(--accent,#4f46e5);transition:width .08s linear}#v2-progress.is-done>i{background:var(--success,#34d399)}#v2-resume{position:fixed!important;left:calc(env(safe-area-inset-left) + 16px)!important;bottom:calc(env(safe-area-inset-bottom) + 16px)!important;z-index:9999!important;display:inline-flex!important;align-items:center;justify-content:center;gap:6px;min-height:40px;padding:0 14px;border-radius:999px;border:1px solid var(--border-strong,rgba(128,128,128,.3));background:var(--card,#fff);color:var(--text,#111);font:inherit;font-size:13px;font-weight:600;cursor:pointer;box-shadow:var(--shadow,0 6px 20px rgba(0,0,0,.16))}#v2-resume:hover{border-color:var(--accent,#4f46e5);color:var(--accent,#4f46e5)}#v2-resume .v2-resume-ico{font-size:14px;line-height:1}#v2-resume[hidden]{display:none!important}#v2-share-fab{position:fixed!important;right:calc(env(safe-area-inset-right) + 68px)!important;bottom:calc(env(safe-area-inset-bottom) + 68px)!important;z-index:9999!important;width:44px;height:44px;display:inline-flex!important;align-items:center;justify-content:center;padding:0!important;border-radius:22px;border:1px solid var(--border-strong,rgba(128,128,128,.3));background:color-mix(in srgb,var(--card,#fff) 88%,transparent);color:var(--text,#111);cursor:pointer;box-shadow:var(--shadow,0 8px 24px rgba(0,0,0,.18));transition:transform .15s ease}#v2-share-fab:hover{transform:translateY(-2px)}#v2-share-fab svg{width:19px;height:19px;display:block}.v2-toc{margin:18px 0 22px;border:1px solid var(--border-strong,rgba(128,128,128,.28));border-radius:12px;background:var(--card-2,var(--card,#fff));overflow:hidden}.v2-toc>details>summary{cursor:pointer;padding:12px 14px;font-size:13.5px;font-weight:700;color:var(--text,#111);list-style:none;display:flex;align-items:center;gap:8px;min-height:44px}.v2-toc>details>summary::-webkit-details-marker{display:none}.v2-toc>details>summary::before{content:"\25B8";color:var(--accent,#4f46e5);font-size:12px;transition:transform .15s;display:inline-block}.v2-toc>details[open]>summary::before{transform:rotate(90deg)}.v2-toc-n{font-weight:500;font-size:12px;color:var(--text3,#777);margin-left:auto}.v2-toc.is-done>details>summary::after{content:"\2713 \5DF2\8BFB\5B8C";font-size:12px;font-weight:700;color:var(--success,#34d399);margin-left:8px;flex-shrink:0}.v2-toc ol{margin:0;padding:0 14px 12px 30px;max-height:40vh;overflow:auto}.v2-toc li{margin:3px 0;font-size:13px;line-height:1.6}.v2-toc li.lv3{margin-left:16px;font-size:12.5px;opacity:.92}.v2-toc a{color:var(--text2,#555)!important;text-decoration:none}.v2-toc a:hover{color:var(--accent,#4f46e5)!important;text-decoration:underline}.v2-toc a.is-cur{color:var(--accent,#4f46e5)!important;font-weight:700}.v2-toast{position:fixed!important;left:50%!important;bottom:calc(env(safe-area-inset-bottom) + 96px)!important;transform:translate(-50%,8px);z-index:10000;padding:10px 16px;border-radius:999px;background:rgba(20,20,24,.94);color:#fff;font-size:13px;line-height:1.4;opacity:0;pointer-events:none;transition:opacity .2s ease,transform .2s ease;max-width:80vw;text-align:center}.v2-toast.is-on{opacity:1;transform:translate(-50%,0)}.v2-share-fb{position:fixed!important;left:50%!important;top:50%!important;transform:translate(-50%,-50%);z-index:10001;width:min(420px,88vw);padding:16px;border-radius:14px;border:1px solid var(--border-strong,rgba(128,128,128,.3));background:var(--card,#fff);color:var(--text,#111);box-shadow:0 18px 50px rgba(0,0,0,.35)}.v2-share-fb-hd{font-size:13px;font-weight:700;margin-bottom:10px}.v2-share-fb-inp{width:100%;box-sizing:border-box;padding:9px 10px;border-radius:8px;border:1px solid var(--border-strong,rgba(128,128,128,.3));background:var(--bg-2,#f4f5f6);color:var(--text,#111);font:inherit;font-size:12.5px}.v2-share-fb-x{margin-top:10px;width:100%;min-height:38px;border-radius:8px;cursor:pointer;border:1px solid var(--border-strong,rgba(128,128,128,.3));background:transparent;color:var(--text,#111);font:inherit;font-size:13px;font-weight:600}@media (max-width:719px){#v2-resume{width:44px!important;min-height:44px!important;padding:0!important}#v2-resume .v2-resume-t{display:none}}@media print{#v2-progress,#v2-resume,#v2-share-fab,.v2-toast,.v2-share-fb,.v2-toc{display:none!important}}</style><div id="v2-progress" aria-hidden="true"><i></i></div><button id="v2-resume" type="button" hidden aria-label="继续上次阅读位置" title="继续上次阅读位置"><span class="v2-resume-ico" aria-hidden="true">↩</span><span class="v2-resume-t">继续阅读</span></button><button id="v2-share-fab" type="button" aria-label="分享本页" title="分享本页"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7"/><path d="M12 4v11"/><path d="M8 8l4-4 4 4"/></svg></button><script>/*v2read*/(function(){if(window.__v2ReadInited)return;window.__v2ReadInited=1;var doc=document,html=doc.documentElement;var bar=doc.getElementById('v2-progress'),fill=bar?bar.querySelector('i'):null;var chip=doc.getElementById('v2-resume'),sbtn=doc.getElementById('v2-share-fab');var KEY='aihot_readpos_v1',DKEY='aihot_readdone_v1';var path=location.pathname||'/';var store={},done={};try{store=JSON.parse(localStorage.getItem(KEY)||'{}')||{}}catch(e){store={}}try{done=JSON.parse(localStorage.getItem(DKEY)||'{}')||{}}catch(e){done={}}try{if('scrollRestoration' in history)history.scrollRestoration='manual'}catch(e){}function escT(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;')}function mY(){return Math.max(0,(html.scrollHeight||0)-(window.innerHeight||0))}function cY(){return window.pageYOffset||html.scrollTop||0}function sv(){try{localStorage.setItem(KEY,JSON.stringify(store))}catch(e){}}function svD(){try{localStorage.setItem(DKEY,JSON.stringify(done))}catch(e){}}function toast(m){var t=doc.createElement('div');t.className='v2-toast';t.setAttribute('role','status');t.setAttribute('aria-live','polite');t.textContent=m;doc.body.appendChild(t);setTimeout(function(){t.classList.add('is-on')},10);setTimeout(function(){t.classList.remove('is-on');setTimeout(function(){if(t.parentNode)t.parentNode.removeChild(t)},260)},1900)}function copyTxt(s){if(navigator.clipboard&&navigator.clipboard.writeText)return navigator.clipboard.writeText(s);return new Promise(function(res,rej){try{var ta=doc.createElement('textarea');ta.value=s;ta.style.position='fixed';ta.style.top='-9999px';ta.style.opacity='0';doc.body.appendChild(ta);ta.select();var ok=doc.execCommand('copy');if(ta.parentNode)ta.parentNode.removeChild(ta);ok?res():rej(new Error('x'))}catch(e){rej(e)}})}var secs=[],curIdx=-2,tocEl=null;function buildToc(){if(doc.querySelector('.v2-toc'))return;var root=doc.querySelector('main')||doc.body;if(!root)return;var raw=root.querySelectorAll('h2,h3'),items=[];for(var i=0;i<raw.length;i++){var h=raw[i];if(h.closest('.v2-toc'))continue;var t=(h.textContent||'').replace(/\s+/g,' ').trim();if(!t||t.length>90)continue;items.push({el:h,lv:(h.tagName==='H2'?2:3),txt:t})}var n2=0;for(var k=0;k<items.length;k++){if(items[k].lv===2)n2++}if(n2<3)return;if(items.length>40)items=items.slice(0,40);var ol='';for(var j=0;j<items.length;j++){var it=items[j];if(!it.el.id)it.el.id='v2sec-'+(j+1);it.el.style.scrollMarginTop='56px';ol+='<li class="'+(it.lv===3?'lv3':'lv2')+'"><a href="#'+it.el.id+'">'+escT(it.txt)+'</a></li>'}var nav=doc.createElement('nav');nav.className='v2-toc';nav.setAttribute('aria-label','本文目录');nav.innerHTML='<details open><summary>本文目录<span class="v2-toc-n">'+items.length+' 节</span></summary><ol>'+ol+'</ol></details>';items[0].el.parentNode.insertBefore(nav,items[0].el);var links=nav.querySelectorAll('li a');tocEl=nav;for(var m=0;m<items.length;m++)secs.push({el:items[m].el,link:links[m]});nav.addEventListener('click',function(e){var a=(e.target&&e.target.closest)?e.target.closest('a[href^="#"]'):null;if(!a)return;var id=a.getAttribute('href').slice(1),tg=doc.getElementById(id);if(!tg)return;e.preventDefault();var y=tg.getBoundingClientRect().top+cY()-56;try{window.scrollTo({top:y,behavior:'instant'})}catch(err){window.scrollTo(0,y)}try{if(history.replaceState)history.replaceState(null,'','#'+id)}catch(err){}})}function markCur(){if(!secs.length)return;var y=cY()+80,idx=-1;for(var i=0;i<secs.length;i++){if(secs[i].el.getBoundingClientRect().top+cY()<=y)idx=i;else break}if(idx===curIdx)return;curIdx=idx;for(var j=0;j<secs.length;j++)secs[j].link.classList.toggle('is-cur',j===idx)}var raf=0,tS=0,wasDone=false;function calc(){raf=0;var m=mY(),y=cY(),p=m>0?Math.min(1,y/m):0;if(fill)fill.style.width=(p*100).toFixed(2)+'%';if(bar){bar.classList.toggle('is-on',y>4);var atEnd=m>0&&(y>=m-40);bar.classList.toggle('is-done',atEnd);if(tocEl)tocEl.classList.toggle('is-done',atEnd);if(atEnd&&!wasDone){wasDone=true;done[path]=Date.now();svD();if(chip)chip.hidden=true}}markCur()}function onScroll(){if(!raf)raf=window.requestAnimationFrame(calc)}function savePos(){tS=0;var m=mY(),y=cY();if(m<600)return;if(y<200){if(store[path]){delete store[path];sv()}return}var pv=store[path];if(pv&&Math.abs((pv.y||0)-y)<200)return;store[path]={y:Math.round(y),p:+(y/m).toFixed(3),t:Date.now()};sv()}window.addEventListener('scroll',onScroll,{passive:true});window.addEventListener('resize',onScroll,{passive:true});window.addEventListener('scroll',function(){if(tS)clearTimeout(tS);tS=setTimeout(savePos,700)},{passive:true});function offerResume(){if(!chip)return;var r=store[path];if(!r||!r.y||r.y<300)return;if(mY()<600)return;if(Math.abs(cY()-r.y)<300)return;chip.hidden=false;chip.addEventListener('click',function(){try{window.scrollTo({top:r.y,behavior:'instant'})}catch(e){window.scrollTo(0,r.y)}chip.hidden=true})}function showFb(){var old=doc.getElementById('v2-share-fb');if(old&&old.parentNode)old.parentNode.removeChild(old);var box=doc.createElement('div');box.id='v2-share-fb';box.className='v2-share-fb';var hd=doc.createElement('div');hd.className='v2-share-fb-hd';hd.textContent='复制下面的链接分享';var inp=doc.createElement('input');inp.className='v2-share-fb-inp';inp.readOnly=true;inp.value=location.href;inp.setAttribute('aria-label','本页链接');var x=doc.createElement('button');x.className='v2-share-fb-x';x.type='button';x.textContent='关闭';box.appendChild(hd);box.appendChild(inp);box.appendChild(x);doc.body.appendChild(box);setTimeout(function(){try{inp.focus();inp.select()}catch(e){}},60);x.addEventListener('click',function(){if(box.parentNode)box.parentNode.removeChild(box)})}function doCopy(){copyTxt(location.href).then(function(){toast('链接已复制，可粘贴分享')}).catch(function(){toast('复制失败，请手动复制下方链接');showFb()})}if(sbtn)sbtn.addEventListener('click',function(){var url=location.href,title=(doc.title||'').trim();if(navigator.share){try{navigator.share({title:title,url:url}).catch(function(){doCopy()});return}catch(e){}}doCopy()});function boot(){try{window.scrollTo({top:0,behavior:'instant'})}catch(e){window.scrollTo(0,0)}buildToc();calc();setTimeout(offerResume,700)}if(doc.readyState==='loading'){doc.addEventListener('DOMContentLoaded',boot)}else{boot()}})()</script>''' + GRIDFIX + DARKFIX + NEWTAB




_LEGACY_READ_RES = (
    re.compile(r"<!--v2progress-->.*?<script>/\*v2prog\*/.*?</script>", re.S),
    re.compile(r'<style id="v2-toc-css">.*?</style>', re.S),
    re.compile(r"<script>/\*v2toc\*/.*?</script>", re.S),
    re.compile(r'<style id="v2-share-css">.*?</style>', re.S),
    re.compile(r'<button id="v2-share-fab".*?</button>', re.S),
    re.compile(r"<script>/\*v2share\*/.*?</script>", re.S),
)


def _strip_read_legacy(doc: str) -> str:
    """剥离 F2/F3/F4 时代分散注入的阅读增强片段（合并为 READ 层的迁移清理）。

    1138 页里已带 /*v2prog*/ /*v2toc*/ /*v2share*/ 三个 marker。若直接追加
    新的 READ 层，页面会同时有两套进度条、两套目录、两个分享钮且互相抢 DOM。
    这里按顺序逐个剥离，顺序无关（各自锚点独立）。"""
    for rx in _LEGACY_READ_RES:
        doc = rx.sub("", doc)
    return doc


def strip_layer(doc: str) -> str:
    """移除已注入的主题层（force 重注入用），按注入标记特征剥离。"""
    doc = re.sub(r"<script>/\*v2theme\*/.*?</script>", "", doc, flags=re.S)
    doc = re.sub(r'(?:<!--v2themelayer-->)?<link rel="stylesheet" href="/web/v2-theme-layer\.css[^"]*">', "", doc)
    doc = re.sub(r"<!--v2themelayer-->\s*<style id=\"v2theme-layer\">.*?</style>",
                 "", doc, flags=re.S)
    doc = re.sub(r'<button id="v2-theme-fab".*?</button>', "", doc, flags=re.S)
    # v2-home-fab 从 <a> 改为 <button>（2026-10-11），两种标签都支持剥离
    doc = re.sub(r'<(?:a|button) id="v2-home-fab".*?</(?:a|button)>', "", doc, flags=re.S)
    # 返回入口修复新增：顶部返回栏与 html 标记也需一并剥离，
    # 否则 --force 重注入会在页面上叠加两层返回栏
    # HOME_BAR 是单层 div（内部仅 a/span，无嵌套 div），其后紧跟 </body>。
    # 旧正则要求 "</div>\s*</div>" 两个连续闭合标签 → 永远匹配不上，
    # --force 重注入时旧栏剥不掉、新栏又追加，页面叠两层返回栏。
    # 先按常量精确剔除（不可能误删正文），再用非贪婪到第一个 </div> 兜底。
    doc = doc.replace(HOME_BAR, "")
    doc = re.sub(r'<div class="v2-topbar">.*?</div>', "", doc, flags=re.S)
    doc = re.sub(r'\sdata-v2-topbar="1"', "", doc)
    doc = re.sub(r"<script>/\*v2theme-fab\*/.*?</script>", "", doc, flags=re.S)
    doc = re.sub(r"<script>/\*v2wcag\*/.*?</script>", "", doc, flags=re.S)
    doc = re.sub(r"<script>/\*v2style\d*\*/.*?</script>", "", doc, flags=re.S)
    # F2：进度条 + 续读胶囊（style/div/button/script 整体剥除）
    doc = re.sub(r"<!--v2progress-->.*?<script>/\*v2prog\*/.*?</script>", "", doc, flags=re.S)
    # F3：目录样式与脚本（纯 script/style，无 DOM 节点）
    doc = re.sub(r'<style id="v2-toc-css">.*?</style>', "", doc, flags=re.S)
    doc = re.sub(r"<script>/\*v2toc\*/.*?</script>", "", doc, flags=re.S)
    # F4：分享 FAB + toast 样式与脚本
    doc = re.sub(r'<style id="v2-share-css">.*?</style>', "", doc, flags=re.S)
    doc = re.sub(r'<button id="v2-share-fab".*?</button>', "", doc, flags=re.S)
    doc = re.sub(r"<script>/\*v2share\*/.*?</script>", "", doc, flags=re.S)
    # A1：阅读增强合并层（style → 三个元素 → script 整体剥除）
    # 2026-10-21 修复：README = 主层 + GRIDFIX/DARKFIX/NEWTAB 后缀 script，
    # 旧正则只剥到 /*v2read*/ 的 </script>，3 个后缀 script 残留 → force 重注入
    # 时新旧 v2newtab 叠加成多层。改为同时剥除 gridfix/darkfix/newtab。
    doc = re.sub(r'<style id="v2-read-css">.*?<script>/\*v2read\*/.*?</script>'
                 r'(?:<script>/\*v2gridfix\*/.*?</script>)?'
                 r'(?:<script>/\*v2darkfix\*/.*?</script>)?'
                 r'(?:<script>/\*v2newtab\*/.*?</script>)?',
                 "", doc, flags=re.S)
    # A1 兜底：万一上面整体匹配失败，逐个剥（避免 --force 叠加两层）
    doc = re.sub(r'<style id="v2-read-css">.*?</style>', "", doc, flags=re.S)
    doc = re.sub(r'<div id="v2-progress" aria-hidden="true"><i></i></div>', "", doc)
    doc = re.sub(r'<button id="v2-resume".*?</button>', "", doc, flags=re.S)
    doc = re.sub(r'<button id="v2-share-fab".*?</button>', "", doc, flags=re.S)
    doc = re.sub(r"<script>/\*v2read\*/.*?</script>", "", doc, flags=re.S)
    doc = re.sub(r"<script>/\*v2gridfix\*/.*?</script>", "", doc, flags=re.S)
    doc = re.sub(r"<script>/\*v2darkfix\*/.*?</script>", "", doc, flags=re.S)
    doc = re.sub(r"<script>/\*v2newtab\*/.*?</script>", "", doc, flags=re.S)
    doc = re.sub(r"\n{3,}", "\n\n", doc)
    # F12: 剥离后残留的孤儿 MARK（link 迁移后 marker 失去载体）——清除防"已注入"误判
    doc = doc.replace(MARK, "")
    return doc




# #460-7：旧版风格切换脚本（/*v2style*/，mk() 缺 id）识别正则。
# 新脚本 marker 为 /*v2style2*/，本正则要求 "v2style" 后紧跟 "*/"，
# 故不会误匹配新脚本 → 升级一次后即幂等。
OLD_STYLE_RE = re.compile(r"<script>/\*v2style(?:2)?\*/.*?</script>", re.S)


def _into_head(doc: str, snippet: str) -> str:
    """把 meta 片段插入 <head> 内（doctype 之后），严禁前置到 <!DOCTYPE> 之前。

    2026-10-16 白闪修复：历史版本用 `doc = '<meta...>' + doc` 把
    theme-color / color-scheme / viewport / charset meta 塞到
    <!DOCTYPE html> 之前 → doctype 被忽略进入 quirks 模式，且 doctype
    前的 meta 属无效位置，浏览器可能整体忽略 → theme-color 不生效，
    移动端开新标签加载时只能铺默认白底。"""
    m = re.search(r'<head[^>]*>', doc, re.I)
    if m:
        return doc[:m.end()] + snippet + doc[m.end():]
    m = re.search(r'<html[^>]*>', doc, re.I)
    if m:
        return doc[:m.end()] + '<head>' + snippet + '</head>' + doc[m.end():]
    m = re.search(r'<!DOCTYPE[^>]*>', doc, re.I)
    if m:
        return doc[:m.end()] + snippet + doc[m.end():]
    return snippet + doc


# 2026-10-16 白闪修复：归一化 doctype 之前由本注入器加过的 meta，
# 剥掉后由后续步骤用 _into_head 重新插入 <head> 内。
_PRE_DOCTYPE_META = re.compile(
    r'<meta[^>]*(?:name=["\'](?:viewport|color-scheme|theme-color)["\']|charset)[^>]*>\s*',
    re.I)


def _body_has_own_css(doc: str) -> bool:
    """页面 <body> 内是否自带 <style>/<link stylesheet>（注入层之外的）。
    有则主题层必须留在 </body> 前靠源序压过页面样式；无则可安全上移 head。"""
    bm = re.search(r'<body[^>]*>', doc, re.I)
    if not bm:
        return True  # 无 body：保守走旧路径
    be = doc.rfind("</body>")
    seg = doc[bm.end(): be if be > 0 else len(doc)]
    return bool(re.search(r'<style\b|<link\b[^>]*stylesheet', seg, re.I))


def _before_head(doc: str, snippet: str) -> str:
    """插入到 </head> 之前（页面自身 head 样式之后），保证源序仍压过页面样式。"""
    m = re.search(r'</head\s*>', doc, re.I)
    if m:
        return doc[:m.start()] + snippet + doc[m.start():]
    return snippet + doc  # 无 </head>：前置


def inject(doc: str) -> str:
    # STRUCT_GUARD: WCAG 3.1.1 lang / 2.4.2 title / 1.3.1 main landmark
    import re as _s
    # 白闪修复：剥掉 doctype 之前的历史注入 meta（重注入旧产物时必经）
    _dt = _s.search(r'<!DOCTYPE[^>]*>', doc, _s.I)
    if _dt:
        _pre = doc[:_dt.start()]
        if _PRE_DOCTYPE_META.search(_pre):
            doc = _PRE_DOCTYPE_META.sub('', _pre) + doc[_dt.start():]

    def _tg(t):
        t = _s.sub(r'<[^>]+>', '', t)
        for a, b in (('&amp;', '&'), ('&#39;', "'"), ('&quot;', '"'), ('&nbsp;', ' ')):
            t = t.replace(a, b)
        return _s.sub(r'\s+', ' ', t).strip()[:70]
    tm = _s.search(r'<p[^>]*role="heading"[^>]*>(.*?)</p>', doc, _s.S | _s.I) or _s.search(r'<h1[^>]*>(.*?)</h1>', doc, _s.S | _s.I)
    tt = _tg(tm.group(1)) if tm else ''
    if not tt:
        tt = 'AI 每日晨报 · 专题文章'
    if not _s.search(r'<html[\s>]', doc, _s.I):
        doc = ('<html lang="zh-CN" data-theme="dark" data-theme-mode="auto" style="background-color:light-dark(#f7f8fa,#101418)"><head>'
               '<meta charset="utf-8">'
               '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
               '<meta name="color-scheme" content="light dark">'
               '<meta name="theme-color" content="#101418" media="(prefers-color-scheme: dark)">'
               '<meta name="theme-color" content="#f7f8fa" media="(prefers-color-scheme: light)">'
               '<title>' + tt + '</title></head><body><main style="display:contents">'
               + doc + '</main></body></html>')
    else:
        hm = _s.search(r'<html[^>]*>', doc, _s.I)
        if hm and not _s.search(r'lang=', hm.group(0), _s.I):
            doc = doc[:hm.start()] + hm.group(0).replace('<html', '<html lang="zh-CN"', 1) + doc[hm.end():]
        # 2026-10-22 新标签首帧防闪：html 硬编码背景跟随系统配色（light-dark()）
        hm2 = _s.search(r'<html[^>]*>', doc, _s.I)
        if hm2 and 'background-color:light-dark' not in hm2.group(0):
            _tag2 = hm2.group(0)[:-1] + ' style="background-color:light-dark(#f7f8fa,#101418)">'
            doc = doc[:hm2.start()] + _tag2 + doc[hm2.end():]
        if not _s.search(r'<title[^>]*>', doc, _s.I):
            em = _s.search(r'</head>', doc, _s.I)
            ins = '<title>' + tt + '</title>'
            if em:
                doc = doc[:em.start()] + ins + doc[em.start():]
            else:
                hm2 = _s.search(r'<html[^>]*>', doc, _s.I)
                if hm2:
                    doc = doc[:hm2.end()] + '<head>' + ins + '</head>' + doc[hm2.end():]
    if not _s.search(r'<main[\s>]|role="main"', doc, _s.I):
        bm = _s.search(r'<body[^>]*>', doc, _s.I)
        if bm:
            be = doc.rfind('</body>')
            if be > bm.end():
                doc = doc[:bm.end()] + '<main style="display:contents">' + doc[bm.end():be] + '</main>' + doc[be:]

    # 0) CHARSET_GUARD：片段页常无 <head>，nginx 未配 charset 时浏览器按 ISO-8859-1 解码致乱码
    if not re.search(r'<meta[^>]*charset', doc, re.I):
        # viewport / color-scheme / theme-color 由各自下方的守卫补齐，
        # 此处只管 charset（必须尽量靠前，<head> 内首位）
        doc = _into_head(doc, '<meta charset="utf-8">\n')
    # 0b) VIEWPORT_GUARD：所有页面都需要（iPhone 安全区前提），与 charset 无关
    # 修法（2026-10-10，三个缺陷一起修）：
    #   ① 原实现按字符偏移硬切 `_mvp.group(0)[:-1] + ", viewport-fit=cover>"`，
    #      假设 meta 以 '>' 结尾。真实页面存在**以逗号结尾**的写法：
    #         <meta name="viewport" content="width=device-width, initial-scale=1.0", viewport-fit=cover>
    #      截掉的是逗号而不是 '>' → content 值里混入裸双引号 → 整条声明失效。
    #   ② 「是否已有 cover」原先做整条子串判定，被上面这种坏 meta 骗过：
    #      引号外的 viewport-fit=cover 浏览器根本读不到，但代码看到子串就跳过
    #      → 这个 bug 永远修不好。
    #   ③ 只补 content 内部还不够：引号外的垃圾 token 仍在污染 DOM 解析。
    #      → 最稳的做法是**整体重建**该 meta：只保留解析出的 content 值
    #        与规范属性名，引号外的一切（畸形的逗号、游离属性）全部丢弃。
    # 实测症状：server-diy/nodes-comparison-report.html 在 iPhone 上不按设备宽度渲染、
    # 安全区全丢（移动端巡检 5 档视口全部命中）。
    _mvp = re.search(r'<meta[^>]*name=["\']viewport["\'][^>]*>', doc, _s.I)
    if _mvp:
        _tag = _mvp.group(0)
        _mc = re.search(r'(content\s*=\s*)(["\'])(.*?)\2', _tag, _s.I | _s.S)
        if _mc:
            _val = _mc.group(3).strip().rstrip(',').strip()
            # 只在 content **内部**判断是否已有 cover
            if 'viewport-fit=cover' not in _val.lower():
                _val = (_val + ', viewport-fit=cover') if _val \
                    else 'width=device-width, initial-scale=1, viewport-fit=cover'
        else:
            _val = 'width=device-width, initial-scale=1, viewport-fit=cover'
        # 整体重建：引号外的畸形内容一律丢弃
        _new = '<meta name="viewport" content="' + _val + '">'
        doc = doc[:_mvp.start()] + _new + doc[_mvp.end():]
    else:
        doc = _into_head(doc, '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n')
    if not re.search(r'<meta[^>]*name="color-scheme"', doc, re.I):
        doc = _into_head(doc, '<meta name="color-scheme" content="light dark">\n')
    if not re.search(r'<meta[^>]*name="theme-color"', doc, re.I):
        doc = _into_head(doc, '<meta name="theme-color" content="#101418" media="(prefers-color-scheme: dark)">\n'
                             '<meta name="theme-color" content="#f7f8fa" media="(prefers-color-scheme: light)">\n')

    # 1) 引导脚本：head 开头（首屏即正确主题）
    head_end = doc.find("</head>")
    if head_end < 0:
        head_end = doc.find("<body")
    if "/*v2theme*/" not in doc:
        # 2026-10-22 白闪根治：BOOT 必须插到 <head> 最前（_into_head），
        # 先于 <!--STYLE--> 内联样式解析。原插在 </head> 前 = 样式已定义
        # html[data-theme=dark] 深色背景 + html 硬编码 data-theme="dark"，
        # 浅色用户首帧必深色（闪光弹）。head 开头同步改 data-theme 后，
        # 浏览器解析到背景规则时已是最新主题 → 零闪。
        if head_end >= 0:
            doc = _into_head(doc, BOOT + "\n")
        else:
            # 片段页无 head/body：BOOT 前置，确保 data-theme 首屏即正确
            doc = BOOT + doc
    # 2) 覆盖层 + 悬浮钮（主题 FAB + 返回首页）：</body> 前（源序取胜）
    body_end = doc.rfind("</body>")
    if body_end < 0:
        body_end = len(doc)
    if MARK not in doc:
        # 2026-10-22 闪光弹根治：body 内无页面自有样式时，主题层上移 </head> 前，
        # 首绘即用最终调色板（原来尾置 -> 首绘页面色板，~300ms 后整页换色即"闪光弹"）。
        _body_css = _body_has_own_css(doc)
        if _body_css:
            # body 内页面自带样式：保留尾置（源序取胜，覆盖页面样式）
            doc = doc[:body_end] + OVERRIDE + WCG + STYLE_SWITCH + HOME_BAR + FAB + HOME_BTN + READ + doc[body_end:]
        else:
            doc = _before_head(doc, OVERRIDE + "\n")
            body_end = doc.rfind("</body>")
            if body_end < 0:
                body_end = len(doc)
            doc = doc[:body_end] + WCG + STYLE_SWITCH + HOME_BAR + FAB + HOME_BTN + READ + doc[body_end:]
        # 返回栏置于最前（DOM 顺序即层级），data-v2-topbar 供 CSS 让位正文
        # 仅当页面没有自定 fixed 全屏容器时才让位，避免破坏游戏页/应用页布局
        _head = doc[:body_end]
        _has_fixed = re.search(r'id="wrap"', _head) or re.search(r"position\s*:\s*fixed\s*;?\s*inset\s*:\s*0", _head)
        if not _has_fixed:
            doc = re.sub(r"<html([^>]*)>", r'<html\1 data-v2-topbar="1">', doc, count=1)
    _pat = '<p style="font-size:23px;font-weight:900'
    _rp = '<p role="heading" aria-level="1" style="font-size:23px;font-weight:900'
    if _pat in doc and _rp not in doc:
        doc = doc.replace(_pat, _rp, 1)
    return doc


def iter_html(root: str):
    """递归产出 root 下的所有 .html 路径。

    ⚠️ 原先只用 os.listdir(ROOT)（非递归），导致子目录中的页面永远注入不到：
    服务器DIY 专栏的 /web/server-diy/*.html 打开后没有顶部返回栏也没有浮钮，
    用户在这些页面里出不去。（2026-10-10 全站巡检发现）"""
    for dirpath, dirnames, filenames in os.walk(root):
        for f in sorted(filenames):
            if f.endswith(".html"):
                yield os.path.join(dirpath, f)


def main() -> int:
    if not os.path.isdir(ROOT):
        print("目录不存在:", ROOT)
        return 1
    force = "--force" in sys.argv
    root_index = os.path.abspath(os.path.join(ROOT, "index.html"))
    done = skipped = failed = 0
    for p in iter_html(ROOT):
        # 站点首页由 build_v2 渲染、自带主题层；按完整路径排除，
        # 不能按 basename 排除（否则 64 个子目录 index.html 全被误跳过）。
        if os.path.abspath(p) == root_index:
            continue
        f = os.path.basename(p)
        if f in SKIP or f in GAMES:
            continue
        try:
            doc = io.open(p, encoding="utf-8", errors="replace").read()
            if force and MARK in doc:
                doc = strip_layer(doc)
            if MARK in doc:
                # #460-7：无新风格脚本的页补注入（如 2026-09 注入的
                # bookmarks.html，注入时 STYLE_SWITCH 尚未诞生）；
                # 有旧版（v1 无 id）则剥旧换新。有新脚本才幂等跳过。
                # F2：同一轮内可叠加多项补注入（style3 + progress），
                # 避免「补一项就 continue」导致第二轮才补齐。
                _changed = False
                if "/*v2style3*/" not in doc:
                    doc = OLD_STYLE_RE.sub("", doc)
                    _be = doc.rfind("</body>")
                    if _be < 0:
                        _be = len(doc)
                    doc = doc[:_be] + STYLE_SWITCH + doc[_be:]
                    _changed = True
                if "/*v2read*/" not in doc:
                    # 先清掉 F2/F3/F4 分散注入的遗留片段（1138 页已带旧 marker），
                    # 否则直接追加 READ 会同时存在两套进度条/目录/分享钮
                    doc = _strip_read_legacy(doc)
                    _be = doc.rfind("</body>")
                    if _be < 0:
                        _be = len(doc)
                    doc = doc[:_be] + READ + doc[_be:]
                    _changed = True
                if _changed:
                    io.open(p, "w", encoding="utf-8").write(doc)
                    done += 1
                    continue
                skipped += 1
                continue
            out = inject(doc)
            if out == doc:
                failed += 1
                continue
            io.open(p, "w", encoding="utf-8").write(out)
            done += 1
        except OSError as exc:
            failed += 1
            print("warn:", f, exc)
    print("subpage theme layer: injected=%d skipped(已有)=%d failed=%d%s"
          % (done, skipped, failed, " [force]" if force else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
