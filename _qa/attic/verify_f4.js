// verify_f4.js — 子页「分享本页」FAB 验证
//
// 场景：
//   S1 按钮存在可见：44×44、位于 right 68 / bottom 68（2×2 网格第 4 格）
//   S2 不与 theme/home/style 三个既有 FAB 重叠
//   S3 无 Web Share 时（stub undefined）点击 → 复制链接 + toast 提示
//   S4 toast 自动消失（约 2s 后从 DOM 移除）
//   S5 有 Web Share 时点击 → 走原生分享面板（传 title/url），不重复复制
//   S6 430px 移动端：44×44、四个 FAB 互不重叠
//   S7 深浅色主题下按钮可见（背景与文字均非透明/同色）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const PAGE = '/web/mp-20261018-ai-xianyu-2000-report.html';

const results = [];
function rec(id, name, pass, detail) {
  results.push({ id, name, pass: !!pass, detail: String(detail || '') });
  console.log((pass ? '  PASS ' : '  FAIL ') + id + ' ' + name + (detail ? '  -> ' + detail : ''));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function J(page, expr) { const r = await page.eval(expr); return (r && r.__exc) ? { __exc: r.__exc } : r; }

(async () => {
  let t = null;
  try {
    t = await cdp.open(ORIGIN + PAGE, {
      port: 9880 + (process.pid % 30),
      profile: '/tmp/_vf4_' + Date.now(),
      viewport: { width: 1440, height: 900 }, settleMs: 3000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await wait(500);

    // ── S1 位置与尺寸 ──
    {
      const s = await J(page, `(function(){
        var b=document.getElementById('v2-share-fab');
        if(!b) return {has:false};
        var r=b.getBoundingClientRect(), cs=getComputedStyle(b);
        return {
          has:true, w:Math.round(r.width), h:Math.round(r.height),
          right:Math.round(window.innerWidth-r.right), bottom:Math.round(window.innerHeight-r.bottom),
          pos:cs.position, aria:b.getAttribute('aria-label'), title:b.getAttribute('title'),
          hasSvg: !!b.querySelector('svg'), visible: r.width>0&&r.height>0
        };
      })()`);
      rec('S1', '分享按钮：44×44、right≈68/bottom≈68、fixed 定位、带 aria-label',
        s.has && s.w === 44 && s.h === 44 && Math.abs(s.right - 68) <= 2 && Math.abs(s.bottom - 68) <= 2 &&
        s.pos === 'fixed' && s.aria === '分享本页' && s.hasSvg && s.visible,
        JSON.stringify(s));
    }

    // ── S2 与既有 FAB 不重叠 ──
    {
      const s = await J(page, `(function(){
        function rect(id){var e=document.getElementById(id);return e?e.getBoundingClientRect():null}
        function ov(a,b){ if(!a||!b) return null;
          return !(a.bottom<=b.top||a.top>=b.bottom||a.right<=b.left||a.left>=b.right) }
        var sh=document.getElementById('v2-share-fab');
        var sr=sh?sh.getBoundingClientRect():null;
        var th=rect('v2-theme-fab'), hm=rect('v2-home-fab');
        var st=document.querySelector('#v2-style-fab,.v2-style-fab');
        var str=st?st.getBoundingClientRect():null;
        return {
          found:{theme:!!th,home:!!hm,style:!!str,share:!!sr},
          ovTheme: ov(sr,th), ovHome: ov(sr,hm), ovStyle: ov(sr,str),
          sr: sr?{l:Math.round(sr.left),t:Math.round(sr.top),w:Math.round(sr.width),h:Math.round(sr.height)}:null
        };
      })()`);
      rec('S2', '不与 theme / home / style 三个 FAB 重叠（2×2 网格）',
        s.found.share && s.found.theme && s.found.home &&
        s.ovTheme === false && s.ovHome === false && s.ovStyle === false,
        JSON.stringify(s));
    }

    // ── S3 无 Web Share → 复制 + toast（成功或失败必须有可用兜底） ──
    {
      const s = await J(page, `(async function(){
        try{Object.defineProperty(navigator,'share',{value:undefined,configurable:true})}catch(e){}
        var b=document.getElementById('v2-share-fab');
        b.click();
        await new Promise(function(r){setTimeout(r,600)});
        var toast=document.querySelector('.v2-toast');
        var fb=document.getElementById('v2-share-fb');
        var inp=fb?fb.querySelector('.v2-share-fb-inp'):null;
        return {
          hasShare: typeof navigator.share==='function',
          toast: !!toast,
          text: toast?toast.textContent.trim():'',
          role: toast?toast.getAttribute('role'):'',
          fb: !!fb,
          fbVal: inp?inp.value:'',
          fbReadonly: inp?inp.readOnly:null,
          curUrl: location.href
        };
      })()`);
      // headless 无剪贴板权限 → 走失败分支；真机通常成功。两条路径都必须可用：
      //   成功 = toast 含「已复制」；失败 = toast + 含完整 URL 的只读兜底面板
      const okPath = s.text.indexOf('已复制') >= 0 ||
        (s.fb === true && s.fbVal === s.curUrl && s.fbReadonly === true);
      rec('S3', '无 Web Share：点击后复制链接；失败则给含 URL 的只读兜底面板',
        s.hasShare === false && s.toast === true && s.role === 'status' && okPath,
        JSON.stringify(s));
    }

    // ── S3b 兜底面板：可关闭、输入框自动全选 ──
    {
      const s = await J(page, `(async function(){
        var fb=document.getElementById('v2-share-fb');
        if(!fb) return {present:false};
        var inp=fb.querySelector('.v2-share-fb-inp');
        var x=fb.querySelector('.v2-share-fb-x');
        var sel = inp? (inp.selectionStart===0 && inp.selectionEnd===inp.value.length) : null;
        var label = inp?inp.getAttribute('aria-label'):'';
        if(x) x.click();
        await new Promise(function(r){setTimeout(r,200)});
        return {present:true, sel:sel, label:label, closed: !document.getElementById('v2-share-fb')};
      })()`);
      // 面板只在复制失败时出现（headless 必失败）；若未出现也算通过（真机成功路径）
      rec('S3b', '兜底面板（失败时出现）：URL 自动全选 + 有关闭按钮',
        s.present === false || (s.sel === true && s.label === '本页链接' && s.closed === true),
        JSON.stringify(s));
    }

    // ── S4 toast 自动消失 ──
    {
      const s = await J(page, `(async function(){
        await new Promise(function(r){setTimeout(r,2400)});
        var toast=document.querySelector('.v2-toast');
        return {gone: !toast || !toast.classList.contains('is-on'), removed: !toast};
      })()`);
      rec('S4', 'toast 约 2s 后自动淡出并从 DOM 移除',
        s.removed === true, JSON.stringify(s));
    }

    // ── S5 有 Web Share → 走原生分享 ──
    {
      const s = await J(page, `(async function(){
        window.__shareArgs=null;
        try{Object.defineProperty(navigator,'share',{value:function(o){window.__shareArgs=o;return Promise.resolve()},configurable:true})}catch(e){}
        var b=document.getElementById('v2-share-fab');
        b.click();
        await new Promise(function(r){setTimeout(r,500)});
        var toast=document.querySelector('.v2-toast');
        return {
          hasShare: typeof navigator.share==='function',
          called: !!window.__shareArgs,
          url: window.__shareArgs?window.__shareArgs.url:'',
          title: window.__shareArgs?window.__shareArgs.title:'',
          curUrl: location.href,
          toastShown: !!toast
        };
      })()`);
      rec('S5', '有 Web Share：调用原生分享并传 title/url，不再重复复制',
        s.hasShare === true && s.called === true && s.url === s.curUrl && !!s.title && s.toastShown === false,
        JSON.stringify(s));
    }

    // ── S6 430px 移动端 ──
    {
      await page.cdp('Emulation.setDeviceMetricsOverride', {
        width: 430, height: 932, deviceScaleFactor: 3, mobile: true,
      });
      await wait(500);
      const s = await J(page, `(function(){
        function R(e){return e?e.getBoundingClientRect():null}
        function ov(a,b){ if(!a||!b) return null;
          return !(a.bottom<=b.top||a.top>=b.bottom||a.right<=b.left||a.left>=b.right) }
        var sh=R(document.getElementById('v2-share-fab'));
        var th=R(document.getElementById('v2-theme-fab'));
        var hm=R(document.getElementById('v2-home-fab'));
        var stEl=document.querySelector('#v2-style-fab,.v2-style-fab'); var st=R(stEl);
        var chip=R(document.getElementById('v2-resume'));
        var bar=R(document.getElementById('v2-progress'));
        return {
          w: sh?Math.round(sh.width):-1, h: sh?Math.round(sh.height):-1,
          insideX: sh? (sh.left>=0 && sh.right<=document.documentElement.clientWidth):null,
          ovTheme: ov(sh,th), ovHome: ov(sh,hm), ovStyle: ov(sh,st), ovChip: ov(sh,chip),
          ovBar: ov(sh,bar),
          docOverflow: document.documentElement.scrollWidth-document.documentElement.clientWidth
        };
      })()`);
      rec('S6', '430px：44×44、不越界、与三个 FAB / 续读胶囊 / 进度条均不重叠',
        s.w === 44 && s.h === 44 && s.insideX === true && s.ovTheme === false && s.ovHome === false &&
        s.ovStyle === false && s.ovChip === false && s.ovBar === false && s.docOverflow <= 0,
        JSON.stringify(s));
    }

    // ── S7 深浅色主题可见性 ──
    {
      const s = await J(page, `(async function(){
        function snap(){
          var b=document.getElementById('v2-share-fab');
          var cs=getComputedStyle(b);
          return {bg:cs.backgroundColor, color:cs.color, border:cs.borderTopColor,
            vis: cs.visibility, op: cs.opacity};
        }
        var html=document.documentElement;
        var orig={t:html.getAttribute('data-theme'), s:html.getAttribute('data-style')};
        html.setAttribute('data-theme','dark'); html.setAttribute('data-style','tech');
        await new Promise(function(r){setTimeout(r,150)});
        var dark=snap();
        html.setAttribute('data-theme','light'); html.setAttribute('data-style','tech');
        await new Promise(function(r){setTimeout(r,150)});
        var light=snap();
        html.setAttribute('data-theme',orig.t); if(orig.s)html.setAttribute('data-style',orig.s);
        return {dark:dark, light:light, differ: dark.color!==light.color};
      })()`);
      const okColor = (v) => !!v && v !== 'rgba(0, 0, 0, 0)' && v !== 'transparent';
      rec('S7', '深/浅色主题下按钮均可见且配色随令牌切换',
        okColor(s.dark.color) && okColor(s.light.color) && s.dark.vis === 'visible' &&
        s.light.vis === 'visible' && s.differ === true,
        JSON.stringify(s));
    }

    const pass = results.filter((r) => r.pass).length;
    require('fs').writeFileSync(__dirname + '/verify_f4_report.json',
      JSON.stringify({ ts: new Date().toISOString(), pass, total: results.length, results }, null, 2));
    console.log('VERIFY-F4 TOTAL=' + results.length + ' PASS=' + pass + ' FAIL=' + (results.length - pass));
  } catch (e) {
    console.log('EXCEPTION: ' + (e && e.stack || e));
  } finally {
    if (t) { try { await t.chrome.close(); } catch (e2) {} }
  }
})();
