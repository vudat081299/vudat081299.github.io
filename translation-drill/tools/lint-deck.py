#!/usr/bin/env python3
"""Cổng bộ câu mặc định (data/vi-en.md).

Kiểm:
  1. Mỗi dòng bảng có đúng hai ô, cả hai không rỗng.
  2. Mỗi chủ đề `## NN. … (câu XXXX–YYYY)` có đúng YYYY − XXXX + 1 câu, các khoảng nối tiếp nhau từ 1.
  3. Mục lục đầu file khớp từng tiêu đề chủ đề (số, tên, khoảng câu).
  4. Không có cặp câu trùng hệt (cùng Việt và cùng Anh).
  5. Số chủ đề và tổng số câu khớp dòng tóm tắt đầu file (`**N cặp câu · M chủ đề`).

Chạy:  python3 translation-drill/tools/lint-deck.py [file]
"""
import os
import re
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'vi-en.md')
HEAD = re.compile(r'^## (\d+)\. (.+?) \(câu (\d+)–(\d+)\)$')
TOC = re.compile(r'^- (\d+)\. (.+?) — câu (\d+)–(\d+)$')
SUMMARY = re.compile(r'^\*\*([\d.]+) cặp câu · (\d+) chủ đề')

errors = []
lines = open(PATH, encoding='utf-8').read().split('\n')

toc, topics, summary = [], [], None
cur = None
seen = {}
for no, raw in enumerate(lines, 1):
    line = raw.strip()
    m = SUMMARY.match(line)
    if m and summary is None:
        summary = (int(m.group(1).replace('.', '')), int(m.group(2)))
    m = TOC.match(line)
    if m:
        toc.append((m.group(1), m.group(2), int(m.group(3)), int(m.group(4))))
        continue
    if line.startswith('## '):
        m = HEAD.match(line)
        if not m:
            if line != '## Mục lục':
                errors.append(f'{no}: tiêu đề chủ đề sai khuôn: {line}')
            cur = None
            continue
        cur = {'no': no, 'num': m.group(1), 'name': m.group(2), 'a': int(m.group(3)), 'b': int(m.group(4)), 'n': 0}
        topics.append(cur)
        continue
    if not line.startswith('|'):
        continue
    cells = [c.strip() for c in re.split(r'(?<!\\)\|', line.strip().strip('|'))]
    if all(re.fullmatch(r':?-{3,}:?', c) for c in cells) or cells == ['Tiếng Việt', 'English']:
        continue
    if len(cells) != 2 or not all(cells):
        errors.append(f'{no}: dòng bảng phải có đúng hai ô không rỗng: {line[:80]}')
        continue
    if cur is None:
        errors.append(f'{no}: câu nằm ngoài chủ đề')
        continue
    cur['n'] += 1
    key = (cells[0], cells[1])
    if key in seen:
        errors.append(f'{no}: trùng cặp câu với dòng {seen[key]}: {cells[0]}')
    else:
        seen[key] = no

expect = 1
for t in topics:
    if t['a'] != expect:
        errors.append(f"{t['no']}: chủ đề {t['num']} bắt đầu ở câu {t['a']}, cần {expect}")
    want = t['b'] - t['a'] + 1
    if t['n'] != want:
        errors.append(f"{t['no']}: chủ đề {t['num']} có {t['n']} câu, tiêu đề ghi {want}")
    expect = t['a'] + t['n']

total = sum(t['n'] for t in topics)
if [(t['num'], t['name'], t['a'], t['b']) for t in topics] != toc:
    errors.append('mục lục đầu file không khớp các tiêu đề chủ đề')
if summary is None:
    errors.append('thiếu dòng tóm tắt "**N cặp câu · M chủ đề"')
elif summary != (total, len(topics)):
    errors.append(f'tóm tắt ghi {summary[0]} câu · {summary[1]} chủ đề, thực có {total} · {len(topics)}')

if errors:
    print('\n'.join('lint-deck: ' + e for e in errors))
    sys.exit(1)
print(f'lint-deck: xanh — {len(topics)} chủ đề, {total} câu.')
