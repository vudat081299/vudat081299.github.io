#!/usr/bin/env python3
"""Đánh số lại bộ câu mặc định (data/vi-en.md) tại chỗ.

Sau khi thêm, bớt, đổi chỗ câu hay chủ đề, chạy script này để viết lại:
  · tiêu đề chủ đề: `## NN. <cấp> – <tên> (câu XXXX–YYYY)` — số chủ đề và khoảng câu tính từ bảng;
  · mục lục `## Mục lục`: một dòng mỗi chủ đề;
  · dòng tóm tắt đầu file: `**N cặp câu · M chủ đề · …**`.
Tiêu đề chủ đề vào có thể thiếu số và khoảng câu (`## B1 – Tên`). Dòng chú thích `<!-- … -->` bị bỏ.
Kết quả phải qua tools/lint-deck.py.

Chạy:  python3 translation-drill/tools/renumber-deck.py [file]
"""
import os
import re
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'vi-en.md')

HEAD = re.compile(r'^##\s+(?:\d+\.\s*)?(.+?)(?:\s*\(câu [^)]*\))?\s*$')
LEVEL = re.compile(r'^([ABC][12](?:\s*[-–]\s*[ABC][12])?)\s*[-–]\s*(.+)$')
SUMMARY = re.compile(r'^\*\*[\d.]+ cặp câu · \d+ chủ đề')
SEP = re.compile(r'^\|\s*:?-{3,}:?\s*\|')


def vn(n):
    return f'{n:,}'.replace(',', '.')


lines = open(PATH, encoding='utf-8').read().split('\n')

# Tách phần đầu (tới trước "## Mục lục" hoặc chủ đề đầu) và các chủ đề.
pre, topics, cur, i = [], [], None, 0
while i < len(lines) and not lines[i].startswith('## '):
    pre.append(lines[i]); i += 1
for line in lines[i:]:
    s = line.strip()
    if s.startswith('<!--') and s.endswith('-->'):
        continue
    if s.startswith('## '):
        if s == '## Mục lục':
            cur = None
            continue
        title = HEAD.match(s).group(1).strip()
        m = LEVEL.match(title)
        level, name = (re.sub(r'\s*[-–]\s*', '–', m.group(1)), m.group(2).strip()) if m else ('', title)
        cur = {'level': level, 'name': name, 'rows': []}
        topics.append(cur)
        continue
    if cur is None or not s.startswith('|') or SEP.match(s) or s.replace(' ', '') == '|TiếngViệt|English|':
        continue
    cur['rows'].append(s)

topics = [t for t in topics if t['rows']]
total = sum(len(t['rows']) for t in topics)
width = max(4, len(str(total)))

out, toc, n = [], [], 0
for k, t in enumerate(topics, 1):
    a, b = n + 1, n + len(t['rows'])
    n = b
    label = (t['level'] + ' – ' if t['level'] else '') + t['name']
    rng = f'{a:0{width}d}–{b:0{width}d}'
    toc.append(f'- {k:02d}. {label} — câu {rng}')
    out += [f'## {k:02d}. {label} (câu {rng})', '', '| Tiếng Việt | English |', '| --- | --- |'] + t['rows'] + ['']

while pre and not pre[-1].strip():
    pre.pop()
while pre and pre[-1].strip() == '---':
    pre.pop()
    while pre and not pre[-1].strip():
        pre.pop()
pre = [SUMMARY.sub(f'**{vn(total)} cặp câu · {len(topics)} chủ đề', l) for l in pre]

text = '\n'.join(pre + ['', '## Mục lục', ''] + toc + ['', '---', ''] + out).rstrip('\n') + '\n'
open(PATH, 'w', encoding='utf-8').write(text)
print(f'renumber-deck: {len(topics)} chủ đề, {total} câu → {os.path.relpath(PATH)}')
