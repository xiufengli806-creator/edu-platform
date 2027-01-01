#!/usr/bin/env python3
"""从 dist 目录提取「当前生效」的中文 UI 文案指纹。

只沿 index.html 入口 chunk 的 import 图收集实际被引用的 JS 文件，
避免 assets 里残留的历史构建 chunk 干扰判断（服务器 dist 常累积旧文件）。
输出：排序去重的文案行（双引号包裹、含中文、不含 ASCII 代码符号）。
"""
import os
import re
import sys
from collections import deque

CJK = re.compile(r'[\u4e00-\u9fff]')
STR = re.compile(r'"[^"]*[\u4e00-\u9fff][^"]*"')
CODESYM = re.compile(r'[(){};`$=\[\]]')
REF = re.compile(r'["\']\./([A-Za-z0-9_\-\.]+\.js)["\']')


def main(dist: str) -> int:
    assets = os.path.join(dist, 'assets')
    index = os.path.join(dist, 'index.html')
    if not os.path.isdir(assets) or not os.path.isfile(index):
        return 2
    with open(index, encoding='utf-8', errors='ignore') as f:
        html = f.read()
    entries = re.findall(r'assets/([A-Za-z0-9_\-\.]+\.js)', html)
    if not entries:
        return 2

    seen = set()
    queue = deque(entries)
    while queue:
        name = queue.popleft()
        if name in seen:
            continue
        seen.add(name)
        path = os.path.join(assets, name)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8', errors='ignore') as f:
            content = f.read()
        for ref in REF.findall(content):
            if ref not in seen:
                queue.append(ref)

    strings = set()
    for name in seen:
        path = os.path.join(assets, name)
        if not os.path.isfile(path):
            continue
        with open(path, encoding='utf-8', errors='ignore') as f:
            content = f.read()
        for s in STR.findall(content):
            if not CODESYM.search(s):
                strings.add(s)
    for s in sorted(strings)[:8000]:
        print(s)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]) if len(sys.argv) > 1 else 2)