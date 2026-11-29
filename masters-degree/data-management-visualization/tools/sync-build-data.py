#!/usr/bin/env python3
"""Làm mới số kết quả, code trích và số bước mẫu của trang đồ án (sports-monitoring-build).

    python3 masters-degree/data-management-visualization/tools/sync-build-data.py <thư mục results/ của starter>

    python3 …/sync-build-data.py --keep-res     # chỉ làm mới code trích và bước mẫu, giữ `res`

Ghi đè `res` và trường `src` của mọi mục có `file` + `fn` trong data/sports-monitoring-build.json.
`file` là đường dẫn trong starter/. `fn` là các phần cần trích, cách nhau bằng dấu phẩy, theo loại file:
  .py            tên hàm, lớp, biến cấp module; `Lớp.phương_thức` cho một phương thức
  .yml, .yaml    đường khoá chấm, ví dụ `services.polaris`; khớp khoá `x:` hoặc mục danh sách có `name: x`
  Makefile       tên target: dòng `target:` và các dòng lệnh thụt tab ngay sau
  .sql, khác     `*` = cả file
Hai phần trích của file không phải Python cách nhau bằng một dòng chú thích `…`.
Ghi đè `template` (tên, số bước) và `tpl`, `tpl_titles` của `steps[]`, `extras[]`, đọc từ mẫu
`template.id` trong step-planner/data/templates.json; mục khai bước mẫu bằng tên tiếng Anh (`tpl_en`).
Công thức thêm BQ (`add_bq.steps`) chi tiết hơn bước mẫu mà mục `them-bq` trỏ tới: mỗi thẻ mẫu gom vài bước liền nhau,
nên công thức có ít nhất số thẻ của bước ấy, và trường `card` của mỗi bước ghi tên thẻ gom nó (tên thẻ bỏ phần tiếng Anh).
Tên trọng tài không vào JSON: biểu đồ ANOM chỉ giữ số trận, E, O/E, giới hạn, kết luận.
Chỉ dùng thư viện chuẩn.
"""
import ast
import csv
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent
JSON_PATH = HERE / 'data' / 'sports-monitoring-build.json'
STARTER = HERE / 'starter'
TEMPLATES = HERE.parent.parent / 'step-planner' / 'data' / 'templates.json'
FANLESS = {  # tên lượt chạy đặc biệt của sprt.run() → nhãn trên trang
    'closed doors': 'Không khán giả 17/06/2020–16/05/2021',
    'restricted window': 'Cả cửa sổ hạn chế (kiểm độ nhạy)',
    '2019-20 restart': 'Chỉ 92 trận đá lại 2019/20',
    '2020-21 closed-doors': 'Chỉ trận không khán giả của 2020/21',
}
STEP_VI = {  # tên bước trong run_local.py → nhãn trên trang
    'bronze: zenodo csv': 'Bronze: CSV Zenodo (kiểm SHA)',
    'bronze: wikipedia manager changes': 'Bronze: bảng HLV Wikipedia',
    'silver: fact_match + fact_team_match': 'Silver: fact_match, fact_team_match',
    'silver: manager events + cross-check': 'Silver: thay HLV, đối chiếu',
    'dq gate': 'Cổng chất lượng',
    'gold: BQ-1 outliers': 'Gold: BQ-1',
    'gold: BQ-2 ANOM': 'Gold: BQ-2',
    'gold: BQ-3 CUSUM': 'Gold: BQ-3',
    'gold: BQ-4 SPRT': 'Gold: BQ-4',
    'figures': 'Hình',
    'duckdb export': 'Xuất DuckDB',
}


def rows(results, name):
    with open(results / name, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def num(v, d=4):
    if v in ('', None):
        return None
    x = float(v)
    return int(x) if x.is_integer() and d == 0 else round(x, d)


def season(sid):
    return sid.replace('-', '/')


def vn_date(iso):
    return '/'.join(reversed(iso[:10].split('-'))) if iso else ''


def build_res(results):
    meta = json.loads((results / 'run_meta.json').read_text(encoding='utf-8'))
    res = {'meta': {'python': meta['python'], 'packages': meta['packages'], 'total_s': meta['total_seconds'],
                    'params': meta['params']}}
    res['home'] = [[season(r['season_id']), num(r['home_win_pct']), num(r['draw_pct']), num(r['away_win_pct']),
                    num(r['p_home_given_decisive']), int(r['home_wins']), int(r['draws']), int(r['away_wins'])]
                   for r in rows(results, 'bq4_home_table.csv')]
    res['bq1'] = {'summary': [{'variant': r['variant'][0], 'matches': int(r['matches']), 'seasons': int(r['seasons']),
                               'flagged': int(r['flagged']), 'multi': int(r['multi_axis']), 'two': int(r['two_axis']),
                               'single': int(r['single_axis']), 'multi_high': int(r['multi_axis_all_high']),
                               'd2_min': num(r['d2_threshold'], 2), 'over_q99': num(r['share_d2_above_chi2_q99'], 4)}
                              for r in rows(results, 'bq1_summary.csv')], 'flagged': [],
                 # DQ-301 theo mùa: mùa, số trận có xG, độ phủ, r(xG, bàn), r(xG, sút trúng), hợp lý, dùng được
                 'xg': [[season(r['season_id']), int(r['with_xg']) // 2, num(r['coverage'], 3),
                         num(r['r_xg_goals'], 3), num(r['r_xg_sot'], 3), r['plausible'] == 'True', r['usable'] == 'True']
                        for r in rows(results, 'xg_season_check.csv') if int(r['with_xg'])]}
    for v in ('a', 'b'):
        for r in rows(results, f'bq1_flagged_{v}.csv'):
            dims = ['goals', 'sot', 'fouls', 'cards'] + (['xg'] if v == 'b' else [])
            res['bq1']['flagged'].append({
                'v': v.upper(), 'date': vn_date(r['match_date']),
                'match': f"{r['home_team']} {r['home_goals']}–{r['away_goals']} {r['away_team']}",
                'raw': [num(r[d], 1) for d in dims], 'z': [num(r['z_' + d], 2) for d in dims],
                'd2': num(r['d2'], 2), 'p': float(f"{float(r['p_value']):.3g}"), 'pattern': r['pattern'],
                'extreme': int(r['axes_extreme']), 'high': int(r['axes_high'])})
    res['bq2'] = {'summary': [{'era': r['era'], 'metric': r['metric'], 'total': int(r['referees_total']),
                               'on_chart': int(r['referees_on_chart']), 'rate': num(r['league_rate_per_match'], 3),
                               'phi': num(r['phi'], 3), 'h_pois': num(r['h_poisson_sim'], 3),
                               'h_adj': num(r['h_adjusted_sim'], 3), 'h_sidak': num(r['h_sidak'], 3),
                               'strict': int(r['strict_adjusted']), 'lenient': int(r['lenient_adjusted']),
                               'strict_pois': int(r['strict_poisson']), 'lenient_pois': int(r['lenient_poisson']),
                               'a_each': num(r['alpha_each'], 5), 'lenient_ok': int(r['lenient_detectable']),
                               'normal_below_0': int(r['normal_ldl_below_0'])}
                              for r in rows(results, 'bq2_summary.csv')], 'charts': {}}
    for r in rows(results, 'bq2_referee_anom.csv'):
        key = r['era'] + '_' + r['metric']
        res['bq2']['charts'].setdefault(key, []).append(
            [int(r['matches']), num(r['expected'], 1), num(r['ratio']), num(r['ldl_adjusted']), num(r['udl_adjusted']),
             r['verdict_adjusted']])
    for k in res['bq2']['charts']:
        res['bq2']['charts'][k].sort(key=lambda x: x[1])
    res['bq3'] = [{'signal': r['signal'], 'h': num(r['h'], 3), 'arl0': num(r['arl0_check'], 1),
                   'team_seasons': int(r['team_seasons']), 'base_prev': int(r['baseline_previous_season']),
                   'base_first': int(r['baseline_first_n']), 'alarms': int(r['alarms']), 'down': int(r['alarms_down']),
                   'up': int(r['alarms_up']), 'share': num(r['share_with_alarm']),
                   'share_shuffled': num(r['share_with_alarm_shuffled']), 'events': int(r['mgr_events']),
                   'coincide': int(r['mgr_coincide']), 'coincide_share': num(r['mgr_coincide_share']),
                   'null_mean': num(r['mgr_null_mean_share']), 'null_p95': num(r['mgr_null_p95_share']),
                   'p': num(r['mgr_p_value'], 3), 'down_before': int(r['mgr_down_before']),
                   'fa38': num(r['false_alarm_38']), 'fa28': num(r['false_alarm_28']),
                   'up_after': int(r['mgr_up_after'])} for r in rows(results, 'bq3_summary.csv')]
    info = rows(results, 'bq4_summary.csv')[0]
    res['bq4'] = {'info': {k: num(v) for k, v in info.items()}, 'runs': [], 'oc': []}
    for r in rows(results, 'bq4_sprt_runs.csv'):
        lab = season(r['run'][7:]) if r['kind'] == 'season' else next(
            (v for k, v in FANLESS.items() if r['run'].startswith(k)), r['run'])
        res['bq4']['runs'].append([lab, r['kind'], int(r['decisive']), int(r['home_wins']), num(r['p_hat']),
                                   r['decision'], num(r['stop_decisive_no'], 0), num(r['stop_match_no'], 0),
                                   vn_date(r['stop_date']), num(r['llr_end'], 3),
                                   float(f"{float(r['binom_p_full']):.3g}"), num(r['oc_wald_at_p_hat'], 3)])
    for r in rows(results, 'bq4_oc_asn.csv'):
        res['bq4']['oc'].append([num(r['p'], 3), num(r['oc_wald']), num(r['oc_sim']), num(r['asn_wald'], 1),
                                 num(r['asn_sim'], 1), num(r['p_no_decision_truncated'])])
    res['dq'] = [[r['rule_id'], r['severity'], r['dimension'], r['description'], int(r['violations']),
                  r['by_season'].replace('-', '/')] for r in rows(results, 'dq_report.csv')]
    res['mgr'] = [[season(r['season_id']), int(r['wiki_events_in_season']), int(r['zenodo_changes']),
                   int(r['zenodo_changes_at_new_year']), int(r['wiki_events_found_in_zenodo']),
                   int(r['teams_agree']), int(r['teams'])] for r in rows(results, 'manager_crosscheck_by_season.csv')]
    res['timings'] = [[STEP_VI.get(r['step'], r['step']), num(r['seconds'], 3)] for r in rows(results, 'timings.csv')]
    return res


def py_part(file, lines, text, name):
    body = ast.parse(text).body
    *outer, last = name.split('.')
    for cls in outer:
        body = next((n.body for n in body if isinstance(n, ast.ClassDef) and n.name == cls), [])
    for node in body:
        names = [node.name] if hasattr(node, 'name') else [
            t.id for t in getattr(node, 'targets', [getattr(node, 'target', None)]) if isinstance(t, ast.Name)]
        if last in names:
            start = min([d.lineno for d in getattr(node, 'decorator_list', [])] + [node.lineno])
            return '\n'.join(lines[start - 1:node.end_lineno])
    raise SystemExit(f'sync: không thấy {name} trong starter/{file}')


def indent(line):
    return len(line) - len(line.lstrip(' '))


def yaml_part(file, lines, path):
    """Đoạn YAML theo đường khoá chấm. Mục danh sách khớp theo `name: x`: lấy cả mục, từ dòng `- `."""
    lo, hi, base = 0, len(lines), -1
    for seg in path.split('.'):
        for i in range(lo, hi):
            st = lines[i].strip()
            if not st or st.startswith('#') or indent(lines[i]) <= base:
                continue
            key = st[2:].lstrip() if st.startswith('- ') else st
            named = re.fullmatch(r'name:\s*' + re.escape(seg), key)
            if key.split(':')[0].strip().strip('"\'') != seg and not named:
                continue
            start = i
            if named and not st.startswith('- '):
                while start > lo and not lines[start].lstrip().startswith('- '):
                    start -= 1
            base = indent(lines[start])
            end = start + 1
            while end < hi and (not lines[end].strip() or indent(lines[end]) > base):
                end += 1
            while not lines[end - 1].strip():
                end -= 1
            lo, hi = start, end
            break
        else:
            raise SystemExit(f'sync: không thấy khoá {path} trong starter/{file}')
    return '\n'.join(lines[lo:hi])


def make_part(file, lines, target):
    for i, ln in enumerate(lines):
        if re.match(re.escape(target) + r'\s*:(?!=)', ln):
            end = i + 1
            while end < len(lines) and lines[end].startswith('\t'):
                end += 1
            return '\n'.join(lines[i:end])
    raise SystemExit(f'sync: không thấy target {target} trong starter/{file}')


def source_of(file, name):
    path = STARTER / file
    text = path.read_text(encoding='utf-8')
    lines = text.splitlines()
    if path.suffix == '.py':
        return py_part(file, lines, text, name)
    if name == '*':
        return text.rstrip('\n')
    if path.suffix in ('.yml', '.yaml'):
        return yaml_part(file, lines, name)
    if path.name == 'Makefile':
        return make_part(file, lines, name)
    raise SystemExit(f'sync: không biết trích {name} từ starter/{file}; cả file thì ghi `*`')


GAP = {'.py': '\n\n\n', '.sql': '\n-- …\n'}


def fill_code(o):
    if isinstance(o, dict):
        if 'file' in o and 'fn' in o:
            gap = GAP.get(pathlib.Path(o['file']).suffix, '\n# …\n')
            o['src'] = gap.join(source_of(o['file'], f) for f in o['fn'].split(','))
        for v in o.values():
            fill_code(v)
    elif isinstance(o, list):
        for v in o:
            fill_code(v)


def dump(o, ind=0, width=118):
    """JSON dễ đọc: khối ngắn nằm một dòng, khối dài xuống dòng."""
    flat = json.dumps(o, ensure_ascii=False)
    if not isinstance(o, (dict, list)) or len(flat) + ind <= width:
        return flat
    pad = ' ' * (ind + 2)
    if isinstance(o, dict):
        body = [f'{pad}{json.dumps(k, ensure_ascii=False)}: {dump(v, ind + 2, width)}' for k, v in o.items()]
        return '{\n' + ',\n'.join(body) + '\n' + ' ' * ind + '}'
    return '[\n' + ',\n'.join(pad + dump(v, ind + 2, width) for v in o) + '\n' + ' ' * ind + ']'


def fill_template(data):
    """Số bước và tiêu đề bước của mẫu Step Planner, theo tên tiếng Anh trong ngoặc ở cuối tiêu đề (`tpl_en`)."""
    tid = data['template']['id']
    tpls = json.loads(TEMPLATES.read_text(encoding='utf-8'))
    tpls = tpls if isinstance(tpls, list) else tpls.get('templates', tpls)
    tpl = next((t for t in (tpls if isinstance(tpls, list) else tpls.values()) if t.get('id') == tid), None)
    if tpl is None:
        raise SystemExit(f'sync: không thấy mẫu {tid} trong {TEMPLATES.relative_to(HERE.parent.parent)}')
    by_en = {}
    for i, st in enumerate(tpl['steps'], 1):
        if st['title'].endswith(')'):
            by_en[st['title'][st['title'].rindex('(') + 1:-1]] = (i, st['title'])
    data['template'].update(name=tpl['name'], steps=len(tpl['steps']))
    for s in data['steps'] + data['extras']:
        miss = [e for e in s['tpl_en'] if e not in by_en]
        if miss:
            raise SystemExit(f'sync: mục {s["id"]}: mẫu không có bước {miss}')
        hits = sorted({by_en[e] for e in s['tpl_en']})
        s['tpl'], s['tpl_titles'] = [h[0] for h in hits], [h[1] for h in hits]
    add = next(x for x in data['extras'] if x['id'] == 'them-bq')
    subs = [st['title'][:st['title'].rindex(' (')] if st['title'].endswith(')') else st['title']
            for st in tpl['steps'][add['tpl'][0] - 1]['subs']]
    if not subs or len(subs) > len(data['add_bq']['steps']):
        raise SystemExit(f'sync: công thức thêm BQ có {len(data["add_bq"]["steps"])} bước, ít hơn {len(subs)} thẻ của mẫu: {subs}')
    cards = [c['card'] for c in data['add_bq']['steps']]
    if [c for i, c in enumerate(cards) if not i or c != cards[i - 1]] != subs:
        raise SystemExit(f'sync: `card` của add_bq.steps phải là tên các thẻ của mẫu, theo thứ tự, liền nhau: {subs}')


def main(argv):
    if len(argv) != 1:
        raise SystemExit(__doc__)
    data = json.loads(JSON_PATH.read_text(encoding='utf-8'))
    if argv[0] != '--keep-res':
        data['res'] = build_res(pathlib.Path(argv[0]))
    fill_code(data)
    fill_template(data)
    JSON_PATH.write_text(dump(data) + '\n', encoding='utf-8')
    print(f'sync: ghi {JSON_PATH.relative_to(HERE.parent.parent)}')


if __name__ == '__main__':
    main(sys.argv[1:])
