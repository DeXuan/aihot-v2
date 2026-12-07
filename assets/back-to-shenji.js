/* back-to-shenji.js · 独立打开审计仪时的「返回工作台」浮动徽章
 * 规则：
 *  - 仅当本页是独立打开（window.self === window.top，不在 iframe 里）才显示；
 *    被工作台 shenji 壳嵌入时不显示（壳的 tabs 已承担导航，避免重复）。
 *  - 用户没记过偏好时默认显示一次会话（sessionStorage 记忆关闭动作）。
 *  - 自带行内样式，不污染宿主页；深浅主题自适应（prefers-color-scheme）。
 */
(function () {
  'use strict';
  try {
    if (window.self !== window.top) return;           // 在 iframe 里：不显示
    if (window.location.pathname.indexOf('/web/') !== 0) return; // 非站内部署：不显示
    var KEY = 'shenji.backbadge.dismissed';
    var dismissed = false;
    try { dismissed = sessionStorage.getItem(KEY) === '1'; } catch (e) {}
    if (dismissed) return;

    var DARK = {
      bg: 'rgba(13,15,22,.92)', line: 'rgba(140,160,220,.18)',
      ink: '#e8ecf4', dim: '#9aa3b8',
    };
    var LIGHT = {
      bg: 'rgba(255,255,255,.94)', line: 'rgba(30,40,70,.16)',
      ink: '#1a2030', dim: '#5a627a',
    };
    var media = window.matchMedia && window.matchMedia('(prefers-color-scheme: light)');
    function pal() { return (media && media.matches) ? LIGHT : DARK; }

    var host = document.body || document.documentElement;
    var bar = document.createElement('div');
    bar.setAttribute('style',
      'position:fixed;left:14px;bottom:14px;z-index:2147483000;' +
      'display:flex;align-items:center;gap:8px;' +
      'padding:8px 10px 8px 14px;border-radius:999px;' +
      'background:' + pal().bg + ';border:1px solid ' + pal().line + ';' +
      '-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);' +
      'box-shadow:0 6px 24px rgba(0,0,0,.25);' +
      'font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",system-ui,sans-serif;' +
      'font-size:13px;color:' + pal().dim + ';' +
      'transition:opacity .18s ease, transform .18s ease;');
    bar.setAttribute('role', 'navigation');
    bar.setAttribute('aria-label', '返回审计工作台');

    var link = document.createElement('a');
    link.href = '/web/shenji/';
    link.textContent = '← 审计工作台';
    link.setAttribute('style',
      'color:' + pal().ink + ';text-decoration:none;font-weight:600;letter-spacing:.02em;' +
      'min-height:24px;display:inline-flex;align-items:center;');
    link.addEventListener('mouseenter', function () { link.style.textDecoration = 'underline'; link.style.textUnderlineOffset = '3px'; });
    link.addEventListener('mouseleave', function () { link.style.textDecoration = 'none'; });

    var close = document.createElement('button');
    close.type = 'button';
    close.textContent = '✕';
    close.setAttribute('aria-label', '隐藏返回徽章（本次会话）');
    close.setAttribute('style',
      'width:22px;height:22px;border-radius:50%;border:none;cursor:pointer;' +
      'background:transparent;color:' + pal().dim + ';font-size:12px;line-height:1;' +
      'display:grid;place-items:center;padding:0;');
    close.addEventListener('click', function () {
      bar.style.opacity = '0';
      bar.style.transform = 'translateY(6px)';
      setTimeout(function () { if (bar.parentNode) bar.parentNode.removeChild(bar); }, 200);
      try { sessionStorage.setItem(KEY, '1'); } catch (e) {}
    });
    close.addEventListener('mouseenter', function () { close.style.color = pal().ink; });
    close.addEventListener('mouseleave', function () { close.style.color = pal().dim; });

    bar.appendChild(link);
    bar.appendChild(close);

    function mount() {
      if (!document.body) { setTimeout(mount, 60); return; }
      document.body.appendChild(bar);
      // 小屏收窄文案
      if (window.innerWidth < 480) {
        link.textContent = '← 工作台';
      }
    }
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', mount);
    } else {
      mount();
    }
  } catch (e) { /* 徽章失败绝不影响宿主页面 */ }
})();
