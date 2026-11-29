#!/usr/bin/env python3
# a3_static_audit.py — A3 应用页静态巡检：HTTP 状态/title/本地资源404/空壳检测
import json, re, ssl, sys, urllib.request, urllib.error, urllib.parse, concurrent.futures, html

ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006'
LIST = '/opt/aihot-v2/_qa/app_urls_20261129.txt'
OUT = '/opt/aihot-v2/_qa/a3_static_report.json'
HOST = 'xn--888-vw3e05fxyzc07e.cn'
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
UA = {'User-Agent': 'Mozilla/5.0'}

REF_RE = re.compile(r'''\b(?:src|href|poster|data-src)\s*=\s*["']([^"'\s>]+)["']''', re.I)
EXT_RE = re.compile(r'\.(css|js|mjs|png|jpe?g|gif|svg|webp|ico|woff2?|ttf|otf|json|mp3|mp4|csv|xml)(\?|#|$)', re.I)


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return r.status, r.read()


def norm(u, page_path):
    """把页面内引用的 URL 规范化为绝对 URL；外部域/非资源引用返回 None"""
    u = u.strip()
    if not u:
        return None
    if u.startswith('//'):
        u = 'https:' + u
    low = u.lower()
    if low.startswith(('http://', 'https://')):
        p = urllib.parse.urlparse(u)
        if HOST not in p.netloc:
            return None  # 外部资源不查
        return u
    if low.startswith(('data:', 'javascript:', 'mailto:', 'tel:', 'about:')):
        return None
    if u.startswith('#'):
        return None
    # 页面所在目录（页面本身带 #fragment 已在上层去掉）
    if page_path.endswith('/'):
        base = page_path
    else:
        base = page_path.rsplit('/', 1)[0] + '/'
    absu = urllib.parse.urljoin(ORIGIN + base, u)
    return absu


def audit_page(path):
    frag = ''
    p = path
    if '#' in p:
        p, frag = p.split('#', 1)
    url = ORIGIN + p
    rec = {'path': path, 'fetch': p, 'url': url}
    try:
        st, body = fetch(url)
        rec['status'] = st
        rec['bytes'] = len(body)
        txt = body.decode('utf-8', 'replace')
        m = re.search(r'<title[^>]*>(.*?)</title>', txt, re.S | re.I)
        rec['title'] = html.unescape(m.group(1)).strip() if m else ''
        rec['has_title'] = bool(rec['title'])
        vis = re.sub(r'<script.*?</script>|<style.*?</style>|<!--.*?-->', '', txt, flags=re.S | re.I)
        vis = re.sub(r'<[^>]+>', ' ', vis)
        vis = re.sub(r'\s+', ' ', vis).strip()
        rec['vis_chars'] = len(vis)
        rec['shell'] = bool(len(body) < 5120 and rec['vis_chars'] < 200)
        refs = []
        for m2 in REF_RE.finditer(txt):
            n = norm(m2.group(1), p)
            if n and EXT_RE.search(n):
                refs.append(n)
        rec['refs'] = sorted(set(refs))
        rec['n_refs'] = len(rec['refs'])
        rec['err'] = ''
    except urllib.error.HTTPError as e:
        rec['status'] = e.code
        rec['bytes'] = 0
        rec['title'] = ''
        rec['has_title'] = False
        rec['vis_chars'] = 0
        rec['shell'] = True
        rec['refs'] = []
        rec['n_refs'] = 0
        rec['err'] = 'HTTP ' + str(e.code)
    except Exception as e:
        rec['status'] = None
        rec['bytes'] = 0
        rec['title'] = ''
        rec['has_title'] = False
        rec['vis_chars'] = 0
        rec['shell'] = True
        rec['refs'] = []
        rec['n_refs'] = 0
        rec['err'] = str(e)[:200]
    return rec


def check_ref(url):
    try:
        st, _ = fetch(url, timeout=15)
        return url, st, ''
    except urllib.error.HTTPError as e:
        return url, e.code, 'HTTP ' + str(e.code)
    except Exception as e:
        return url, None, str(e)[:150]


def main():
    paths = []
    for line in open(LIST, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        paths.append(line.split('\t')[0].strip())
    print('pages:', len(paths))
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for rec in ex.map(audit_page, paths):
            results.append(rec)

    allrefs = {}
    for r in results:
        for u in r.get('refs', []):
            allrefs[u] = allrefs.get(u, 0) + 1
    print('unique refs:', len(allrefs))
    bad_refs = []
    urls = [u for u in allrefs]
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for url, st, err in ex.map(check_ref, urls):
            if st != 200:
                bad_refs.append({'url': url, 'status': st, 'err': err})

    report = {'ts': '2026-11-29', 'origin': ORIGIN, 'pages': results, 'bad_refs': bad_refs}
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)

    ok = [r for r in results if r['status'] == 200 and r['has_title'] and not r['shell'] and not r['err']]
    prob = [r for r in results if r not in ok]
    print('OK:', len(ok), 'PROBLEM:', len(prob))
    for r in prob:
        print('  %-55s st=%s bytes=%s title=%r shell=%s err=%s' % (
            r['path'], r['status'], r['bytes'], r['title'][:30], r['shell'], r['err']))
    print('BAD REFS:', len(bad_refs))
    for b in bad_refs:
        pages_using = [r['path'] for r in results if b['url'] in r.get('refs', [])]
        print('  %s -> %s (%s) used by: %s' % (b['url'], b['status'], b['err'], ','.join(pages_using)[:120]))


if __name__ == '__main__':
    main()
