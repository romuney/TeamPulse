"""Segment of the current manager (meta.seg) in the shipping single dataset, on local ClickHouse (chdb).
Renders the real template for a login, runs only the «seg» scalar subquery against a synthetic prod_proteus.teampulse_hub_unit:
the unit where the login is head; several -> the default unit (scope) if among them, else the topmost; not a head or empty
columns -> empty strings (the report works as before).
21.12 (owner): two more texts of the same unit — sd2 = segment_desc_full (why the manager is assigned to the segment) and
mr = metric_rationale (description of the segment); NULL / empty -> empty strings; quotes, a backslash and a line break
survive toJSONString. Not a head anywhere -> the former answer without sd2 / mr (the fallback string stays as it was: the
split delivery's generator cuts the block by it); the chart reads missing keys as empty texts.
The subquery is also run under the old analyzer and with join_use_nulls / prefer_column_name_to_alias.
usage: <venv with chdb and jinja2>/bin/python segment_dataset.py
"""
import json, re, tempfile
from pathlib import Path
from jinja2 import Environment
from chdb import session

root = Path(__file__).resolve().parents[2]
sql = next((root / 'Поставка — TeamPulse Hub').glob('2. *.sql')).read_text()
tpl = Environment(extensions=['jinja2.ext.do']).from_string(sql)
WHY = 'Руководит подразделением в IT-направлении'
ABOUT = 'Руководители IT-команд, в фокусе — найм, текучесть и рост'
TRICKY = 'Команды "IT": найм и\\две строки,\nвторая строка'      # quotes, a backslash, a line break
EMPTY = {'u': '', 's': '', 'sd': '', 'm': '', 'sd2': '', 'mr': ''}
NOHEAD = {'u': '', 's': '', 'sd': '', 'm': ''}                 # not a head: the former fallback answer, no sd2 / mr

def seg_sql(login, scope):
    q = tpl.render(current_username=lambda: login, filter_values=lambda k: [])
    i = q.index(''',"seg":', ''') + len(''',"seg":', ''')
    j = q.index("'" + ',"req":', i)  # the next meta field starts with its opening quote
    sub = q[i:j].rstrip().rstrip(',')
    assert sub.startswith('ifNull((SELECT concat(') and sub.endswith(')'), sub[:80]
    return 'SELECT ' + re.sub(r'\bcxs\b', "'" + scope + "'", sub)

def lit(s):                                   # SQL literal of a cell; None -> NULL (columns come from gp_to_click — Nullable)
    return 'NULL' if s is None else "'" + s.replace('\\', '\\\\').replace("'", "\\'") + "'"

COLS = ('unit_rk Nullable(String), parent_rk Nullable(String), unit_lvl Nullable(Int32), unit_nm Nullable(String), '
        'kids_cnt Nullable(Int32), path_rk Nullable(String), head_login Nullable(String), head_nm Nullable(String), '
        'segment Nullable(String), segment_desc Nullable(String), suggested_metrics Nullable(String), '
        'segment_desc_full Nullable(String), metric_rationale Nullable(String)')
ROWS = [
    ('1', '', 1, 'Компания', 2, '1', 'boss', '', None, None, None, None, None),
    ('11', '1', 2, 'Отдел 11', 0, '1|11', 'A.Head', '', 'middle_it', 'Руководитель IT среднего звена',
     'hc_total,turnover_y,hire', WHY, ABOUT),
    ('22', '1', 2, 'Отдел 22', 0, '1|22', 'a.head', '', 'line_ops', 'Линейный руководитель', 'hc_total,ai_penetration', None, TRICKY),
    ('33', '1', 2, 'Отдел 33', 0, '1|33', 'empty.head', '', '', None, '', None, None)]

with tempfile.TemporaryDirectory() as tmp:
    db = session.Session(tmp)
    db.query('CREATE DATABASE prod_proteus')
    db.query('CREATE TABLE prod_proteus.teampulse_hub_unit (' + COLS + ') ENGINE=Memory')
    db.query('INSERT INTO prod_proteus.teampulse_hub_unit VALUES ' +
             ','.join('(' + ','.join(str(c) if isinstance(c, int) else lit(c) for c in r) + ')' for r in ROWS))

    def run(login, scope, settings=''):
        out = str(db.query(seg_sql(login, scope) + (' SETTINGS ' + settings if settings else ''), 'TabSeparatedRaw')).strip()
        assert out and out != '\\N', (login, scope, out)
        return json.loads(out)

    # two units for a.head (login match is case-insensitive): the default one wins, else the topmost (then by id)
    r22 = run('a.head', '22')
    assert r22 == {'u': '22', 's': 'line_ops', 'sd': 'Линейный руководитель', 'm': 'hc_total,ai_penetration',
                   'sd2': '', 'mr': TRICKY}, r22                 # NULL text -> empty string; special characters as is
    r11 = run('a.head', '1')
    assert r11 == {'u': '11', 's': 'middle_it', 'sd': 'Руководитель IT среднего звена', 'm': 'hc_total,turnover_y,hire',
                   'sd2': WHY, 'mr': ABOUT}, r11                  # sd2 = why the manager is in the segment, mr = about the segment
    assert run('A.HEAD', '1') == r11                              # case-insensitive login, the same unit
    assert run('boss', '1') == dict(EMPTY, u='1')                 # head without a segment -> the unit, all texts empty
    assert run('empty.head', '1')['s'] == '' and run('empty.head', '1')['m'] == ''
    assert run('someone', '1') == NOHEAD                          # not a head anywhere -> the former empty answer, no error
    # the same answer under the old analyzer and with join_use_nulls / prefer_column_name_to_alias
    for settings in ('allow_experimental_analyzer = 0', 'join_use_nulls = 1', 'prefer_column_name_to_alias = 1',
                     'join_use_nulls = 1, prefer_column_name_to_alias = 1'):
        assert run('a.head', '22', settings) == r22, settings
        assert run('a.head', '1', settings) == r11, settings
        assert run('someone', '1', settings) == NOHEAD, settings
    db.close()
print('PASS: meta.seg — unit where the login is head, default unit first then topmost, case-insensitive login, '
      'empty segment / metrics / texts / non-head -> empty strings; sd2 (why in the segment) and mr (about the segment) as is, '
      'quotes, backslash and line breaks intact; the same under both analyzers and join_use_nulls / prefer_column_name_to_alias')
