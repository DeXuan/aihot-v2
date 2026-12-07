#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把 template.html + three.min.js + lines_viz.json 打成单文件 index.html
（CSP 只允许 'self'，CDN 脚本会被拦，必须内联）
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')

def prune(payload):
    """减小体积：去掉冗余字段、压缩数字精度"""
    m = payload['meta']
    for l in payload['lines']:
        for s in l['stations']:
            # 冗余字段
            for k in ('snap', 'layer', 'adjusted'):
                s.pop(k, None)
            if not s.get('note'):
                s.pop('note', None)
            if not s.get('xp'):
                s.pop('xp', None)
            if not s.get('rv'):
                s.pop('rv', None)
            s.pop('en', None)   # 英文名在中文界面无用，全部去掉
            if 'elevSrc' not in s:
                s['elevSrc'] = 'B'
        l.pop('kind', None)
        l.pop('city', None)
        l.pop('id', None)
        l.pop('minBurial', None)
        if not l.get('riverSpans'):
            l.pop('riverSpans', None)
            l.pop('riverCross', None)
    m.pop('pathPoints', None)
    m.pop('sampleStep', None)
    m.pop('crs', None)
    return payload


def main():
    src = json.load(open(os.path.join(DATA, 'lines_viz.json'), encoding='utf-8'))
    src = prune(src)
    tpl = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
    three = open(os.path.join(HERE, 'vendor', 'three.min.js'), encoding='utf-8').read()

    js = json.dumps(src, ensure_ascii=False, separators=(',', ':'))
    # 防止 </script> 提前闭合
    js = js.replace('</', '<\\/')

    out = tpl.replace('__THREE__', three).replace('__DATA__', js)
    fp = os.path.join(HERE, 'index.html')
    open(fp, 'w', encoding='utf-8').write(out)
    print('index.html %.0f KB  (three %.0f KB + data %.0f KB)'
          % (os.path.getsize(fp) / 1024, len(three) / 1024, len(js) / 1024))


if __name__ == '__main__':
    main()