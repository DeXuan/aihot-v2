#!/usr/bin/env python3
"""Generate /web/apps-all.html from data/apps.json (+ optional apps-status.json).

Directory UX borrowed from gethomepage/homepage (groups + status), linkding
(tags/favorites) and newsnow (freshness). Self-contained, no external assets.
"""
import html
import json
import os
import time

ROOT = "/var/www/aihot-v2"
MANIFEST = os.path.join(ROOT, "data", "apps.json")
STATUS = os.path.join(ROOT, "data", "apps-status.json")
OUT = os.path.join(ROOT, "apps-all.html")


def load_manifest():
    if not os.path.isfile(MANIFEST):
        import gen_apps_manifest
        gen_apps_manifest.main()
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)


def load_status():
    try:
        with open(STATUS, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"apps": {}, "generated_at": "", "ok": 0, "total": 0}


def main() -> None:
    data = load_manifest()
    status = load_status()
    apps = data["apps"]
    cats = ["全部", "精选"] + [c for c in data.get("categories", []) if c]
    st = status.get("apps", {})

    chips = "".join(
        '<button class="chip%s" data-cat="%s" aria-pressed="%s">%s</button>'
        % (" is-on" if i == 0 else "", html.escape(c), "true" if i == 0 else "false", html.escape(c))
        for i, c in enumerate(cats)
    )

    cards = []
    for a in apps:
        sid = a["id"]
        s = st.get(sid, {})
        code = s.get("status") or 0
        dot = "on" if code == 200 else ("off" if code else "unknown")
        label = "正常" if code == 200 else ("异常 %s" % code if code else "未知")
        tags = "".join('<span class="tag">%s</span>' % html.escape(t) for t in a.get("tags", [])[:3])
        cards.append(
            '<article class="card" data-id="%s" data-cat="%s" data-tags="%s" data-title="%s" data-desc="%s" data-featured="%s">'
            '<div class="card-top"><span class="dot %s" data-dot title="%s" aria-label="%s"></span>'
            '<span class="cat">%s</span><button class="fav" type="button" aria-pressed="false" aria-label="收藏 %s" title="收藏">☆</button></div>'
            '<h2><a href="%s">%s</a></h2><p>%s</p>'
            '<div class="card-foot">%s<span class="go">打开 →</span></div></article>'
            % (html.escape(sid), html.escape(a["category"]), html.escape(" ".join(a.get("tags", []))),
               html.escape(a["title"]), html.escape(a["desc"]), "1" if a.get("featured") else "0",
               dot, html.escape(label), html.escape(label), html.escape(a["category"]),
               html.escape(a["title"]), html.escape(a["path"]), html.escape(a["title"]),
               html.escape(a["desc"]), tags)
        )

    page = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<meta name="robots" content="noindex, nofollow">
<meta name="description" content="AI 每日晨报 · 全部自建应用目录，__N__ 个，支持分类、搜索、收藏与状态。">
<title>全部应用 · __N__ 个自建应用 · AI 每日晨报</title>
<style>
:root{--bg:#f6f8fb;--card:#fff;--ink:#17202d;--ink2:#5c6879;--line:#e2e7ef;--accent:#2563eb;--chip:#eef3ff;--ok:#12a150;--bad:#e5484d;--warn:#b98900}
@media (prefers-color-scheme:dark){:root{--bg:#0f141a;--card:#161d25;--ink:#e9eef6;--ink2:#9aa7b8;--line:#27313d;--accent:#7aa2ff;--chip:#1b2636;--ok:#3dd68c;--bad:#ff6b6b;--warn:#f5c451}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans CJK SC",system-ui,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:28px 18px 56px}
header{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:14px;margin-bottom:16px}
h1{font-size:26px;margin:0 0 6px}
.sub{color:var(--ink2);font-size:13.5px;margin:0}
nav a{color:var(--accent);text-decoration:none;font-weight:600;margin-left:14px;white-space:nowrap}
.searchbar{display:flex;gap:10px;align-items:center;margin:16px 0 10px}
input{flex:1;min-height:46px;padding:0 14px;border:1px solid var(--line);border-radius:12px;background:var(--card);color:var(--ink);font:inherit;outline:none}
input:focus{border-color:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 18%,transparent)}
.count{color:var(--ink2);font-size:13px;white-space:nowrap}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 18px}
.chip{min-height:36px;padding:0 13px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--ink2);font:inherit;font-size:13px;font-weight:650;cursor:pointer}
.chip.is-on{border-color:var(--accent);background:var(--chip);color:var(--accent)}
.chip.favonly{margin-left:auto}
.recent{display:none;margin:0 0 18px;padding:12px 14px;border:1px dashed var(--line);border-radius:12px;background:var(--card)}
.recent.is-on{display:block}
.recent h2{font-size:13px;color:var(--ink2);margin:0 0 8px;font-weight:650}
.recent-list{display:flex;flex-wrap:wrap;gap:8px}
.recent-list a{font-size:13px;text-decoration:none;color:var(--accent);border:1px solid var(--line);border-radius:999px;padding:4px 10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:14px}
.card{display:flex;flex-direction:column;gap:8px;padding:15px 15px 13px;background:var(--card);border:1px solid var(--line);border-radius:14px;transition:transform .15s,border-color .15s}
.card:hover{transform:translateY(-2px);border-color:var(--accent)}
.card-top{display:flex;align-items:center;gap:8px}
.dot{width:9px;height:9px;border-radius:50%;background:#9aa4b2;flex:0 0 auto}
.dot.on{background:var(--ok);box-shadow:0 0 0 3px color-mix(in srgb,var(--ok) 18%,transparent)}
.dot.off{background:var(--bad)}
.dot.unknown{background:var(--warn)}
.cat{font-size:11.5px;font-weight:700;color:var(--accent);background:var(--chip);border-radius:999px;padding:2px 9px}
.fav{margin-left:auto;border:0;background:transparent;color:var(--ink2);font-size:20px;line-height:1;cursor:pointer;padding:2px 4px;border-radius:8px;min-width:34px;min-height:34px}
.fav[aria-pressed=true]{color:#f5a623}
h2{font-size:16px;line-height:1.45;margin:0}
h2 a{color:var(--ink);text-decoration:none}
h2 a:hover{color:var(--accent)}
.card p{margin:0;color:var(--ink2);font-size:13px;line-height:1.6;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.card-foot{margin-top:auto;display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding-top:6px}
.tag{font-size:11px;color:var(--ink2);border:1px solid var(--line);border-radius:999px;padding:1px 7px}
.go{margin-left:auto;font-size:12.5px;font-weight:700;color:var(--accent);white-space:nowrap}
.empty{display:none;padding:40px 0;text-align:center;color:var(--ink2)}
.note{margin:24px 0 0;color:var(--ink2);font-size:12.5px;line-height:1.7}
@media (max-width:560px){h1{font-size:22px}.wrap{padding:20px 12px 40px}.grid{grid-template-columns:1fr}.chip.favonly{margin-left:0}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <div><h1>全部应用</h1><p class="sub">__N__ 个自建应用 · 分类 / 搜索 / 收藏 / 状态 · 目录生成于 __BUILT__</p></div>
  <nav><a href="/web/">返回晨报</a><a href="/web/ai-apps.html">AI 应用全景</a></nav>
</header>
<div class="searchbar"><input id="q" type="search" placeholder="搜索应用名、描述或标签…（按 / 聚焦）" aria-label="搜索应用"><span class="count" id="c">__N__ 个</span></div>
<div class="chips" id="chips">__CHIPS__<button class="chip favonly" id="favonly" aria-pressed="false">★ 只看收藏</button></div>
<section class="recent" id="recent" aria-label="最近打开"><h2>最近打开</h2><div class="recent-list" id="recent-list"></div></section>
<main class="grid" id="g">__CARDS__</main>
<p class="empty" id="e">没有匹配的应用，试试更短的关键词或切换分类。</p>
<p class="note" id="statusline">状态：正在检查… · 应用状态由本机定时探测生成；AI 模型代理依赖上游 <NODE_B>，离线时相关功能会返回 503。</p>
<p class="note" id="aistatus">AI 状态：检查中…</p>
</div>
<script>
(function(){
  var q=document.getElementById('q'), g=document.getElementById('g'), c=document.getElementById('c'),
      e=document.getElementById('e'), chips=document.getElementById('chips'), favonly=document.getElementById('favonly'),
      recent=document.getElementById('recent'), recentList=document.getElementById('recent-list'),
      statusline=document.getElementById('statusline'), aistatus=document.getElementById('aistatus');
  var cards=[].slice.call(g.querySelectorAll('.card'));
  var FAV='aihot_app_favs_v1', REC='aihot_app_recent_v1';
  var favs={}, rec=[];
  try{favs=JSON.parse(localStorage.getItem(FAV)||'{}')||{};}catch(x){favs={};}
  try{rec=JSON.parse(localStorage.getItem(REC)||'[]')||[];}catch(x){rec=[];}
  var state={q:'',cat:'全部',favOnly:false};

  function saveFav(){try{localStorage.setItem(FAV,JSON.stringify(favs));}catch(x){}}
  function saveRec(){try{localStorage.setItem(REC,JSON.stringify(rec.slice(0,8)));}catch(x){}}
  function applyFav(el){
    var id=el.getAttribute('data-id'), b=el.querySelector('.fav'), on=!!favs[id];
    b.setAttribute('aria-pressed',on?'true':'false'); b.textContent=on?'★':'☆';
    b.title=on?'取消收藏':'收藏';
  }
  function render(){
    var k=state.q.trim().toLowerCase(), n=0;
    cards.forEach(function(el){
      var id=el.getAttribute('data-id');
      var hit=(!k || (el.getAttribute('data-id')+' '+el.getAttribute('data-title')+' '+el.getAttribute('data-desc')+' '+el.getAttribute('data-tags')).toLowerCase().indexOf(k)>=0);
      if(state.cat==='精选') hit=hit && el.getAttribute('data-featured')==='1';
      else if(state.cat!=='全部') hit=hit && el.getAttribute('data-cat')===state.cat;
      if(state.favOnly) hit=hit && !!favs[id];
      el.style.display=hit?'':'none'; if(hit)n++;
    });
    c.textContent=n+' 个'+(state.favOnly?' · 收藏':'');
    e.style.display=n?'none':'block';
    Array.prototype.forEach.call(chips.querySelectorAll('.chip[data-cat]'),function(b){
      var on=b.getAttribute('data-cat')===state.cat;
      b.classList.toggle('is-on',on); b.setAttribute('aria-pressed',on?'true':'false');
    });
    favonly.setAttribute('aria-pressed',state.favOnly?'true':'false');
    favonly.classList.toggle('is-on',state.favOnly);
    renderRecent();
  }
  function renderRecent(){
    var shown=rec.filter(function(id){return document.querySelector('.card[data-id="'+id+'"]');}).slice(0,6);
    recentList.innerHTML='';
    shown.forEach(function(id){
      var el=document.querySelector('.card[data-id="'+id+'"]');
      var a=document.createElement('a'); a.href=el.querySelector('h2 a').getAttribute('href');
      a.textContent=el.getAttribute('data-title'); recentList.appendChild(a);
    });
    recent.classList.toggle('is-on',shown.length>0);
  }
  function remember(id){
    rec=[id].concat(rec.filter(function(x){return x!==id;})).slice(0,8); saveRec();
  }
  q.addEventListener('input',function(){state.q=q.value;render();});
  chips.addEventListener('click',function(ev){
    var b=ev.target.closest('.chip[data-cat]'); if(!b)return;
    state.cat=b.getAttribute('data-cat'); render();
  });
  favonly.addEventListener('click',function(){state.favOnly=!state.favOnly;render();});
  g.addEventListener('click',function(ev){
    var b=ev.target.closest('.fav');
    if(b){var el=b.closest('.card'), id=el.getAttribute('data-id'); if(favs[id])delete favs[id]; else favs[id]=1; saveFav(); applyFav(el); render(); ev.preventDefault(); ev.stopPropagation(); return;}
    var a=ev.target.closest('h2 a'); if(a){var card=a.closest('.card'); remember(card.getAttribute('data-id'));}
  });
  document.addEventListener('keydown',function(ev){
    if(ev.key==='/' && !/^(INPUT|TEXTAREA|SELECT)$/.test((ev.target.tagName||''))){ev.preventDefault();q.focus();}
    if(ev.key==='Escape' && document.activeElement===q){q.value='';state.q='';render();q.blur();}
  });
  cards.forEach(applyFav);
  render();

  fetch('/web/data/apps-status.json',{cache:'no-store'}).then(function(r){return r.ok?r.json():null;}).then(function(s){
    if(!s||!s.apps){statusline.textContent='状态：未生成（运行 tools/gen_apps_status.py）';return;}
    var ok=0; cards.forEach(function(el){
      var id=el.getAttribute('data-id'), d=el.querySelector('[data-dot]'), r=s.apps[id]||{}, code=r.status||0;
      d.className='dot '+(code===200?'on':(code?'off':'unknown'));
      d.title=code===200?'正常':(code?'异常 '+code:'未知');
      if(code===200)ok++;
    });
    statusline.textContent='状态：'+ok+'/'+cards.length+' 正常 · 检查于 '+(s.generated_at||'未知')+' · 应用状态由本机定时探测生成；AI 模型代理依赖上游 <NODE_B>。';
  }).catch(function(){statusline.textContent='状态：读取失败（不影响目录浏览）';});

  fetch('/web/data/ai-status.json',{cache:'no-store'}).then(function(r){return r.ok?r.json():null;}).then(function(a){
    if(!a){aistatus.textContent='AI 状态：未生成';return;}
    aistatus.textContent='AI 状态：'+(a.primary_reachable?'主上游在线':'主上游离线 · 9router 回退中')+' · 检查于 '+(a.generated_at||'未知');
  }).catch(function(){aistatus.textContent='AI 状态：读取失败';});
})();
</script>
</body>
</html>"""
    page = (page.replace("__N__", str(len(apps)))
                .replace("__BUILT__", data.get("generated_at", time.strftime("%Y-%m-%d %H:%M")))
                .replace("__CHIPS__", chips)
                .replace("__CARDS__", chr(10).join(cards)))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(page)
    print("wrote", OUT, len(page.encode("utf-8")), "bytes,", len(apps), "apps,", len(cats), "chips")


if __name__ == "__main__":
    main()
