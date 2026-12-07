"""Segment of the current manager (meta.seg) in the shipping single dataset, on local ClickHouse (chdb).
Renders the real template for a login, runs only the «seg» scalar subquery against a synthetic prod_proteus.teampulse_hub_unit:
the unit where the login is head; several -> the default unit (scope) if among them, else the topmost; not a head or empty
columns -> empty strings (the report works as before).
"""
import json, re, tempfile
from pathlib import Path
from jinja2 import Environment
from chdb import session

root = Path(__file__).resolve().parents[2]
sql = next((root / 'Поставка — TeamPulse Hub').glob('2. *.sql')).read_text()
tpl = Environment(extensions=['jinja2.ext.do']).from_string(sql)

def seg_sql(login, scope):
    q = tpl.render(current_username=lambda: login, filter_values=lambda k: [])
    i = q.index(''',"seg":', ''') + len(''',"seg":', ''')
    j = q.index("'" + ',"req":', i)  # the next meta field starts with its opening quote
    sub = q[i:j].rstrip().rstrip(',')
    assert sub.startswith('ifNull((SELECT concat(') and sub.endswith(')'), sub[:80]
    return 'SELECT ' + re.sub(r'\bcxs\b', "'" + scope + "'", sub)

with tempfile.TemporaryDirectory() as tmp:
    db = session.Session(tmp)
    db.query('CREATE DATABASE prod_proteus')
    db.query('''CREATE TABLE prod_proteus.teampulse_hub_unit (unit_rk Nullable(String), parent_rk Nullable(String),
      unit_lvl Nullable(Int32), unit_nm Nullable(String), kids_cnt Nullable(Int32), path_rk Nullable(String),
      head_login Nullable(String), head_nm Nullable(String), segment Nullable(String), segment_desc Nullable(String),
      suggested_metrics Nullable(String)) ENGINE=Memory''')
    db.query("""INSERT INTO prod_proteus.teampulse_hub_unit VALUES
      ('1','',1,'Компания',2,'1','boss','',NULL,NULL,NULL),
      ('11','1',2,'Отдел 11',0,'1|11','A.Head','','middle_it','Руководитель IT среднего звена','hc_total,turnover_y,hire'),
      ('22','1',2,'Отдел 22',0,'1|22','a.head','','line_ops','Линейный руководитель','hc_total,ai_penetration'),
      ('33','1',2,'Отдел 33',0,'1|33','empty.head','','',NULL,'')""")
    def run(login, scope):
        out = str(db.query(seg_sql(login, scope), 'TabSeparatedRaw')).strip()
        assert out and out != '\\N', (login, scope, out)
        return json.loads(out)
    # two units for a.head (login match is case-insensitive): the default one wins, else the topmost (then by id)
    assert run('a.head', '22') == {'u': '22', 's': 'line_ops', 'sd': 'Линейный руководитель', 'm': 'hc_total,ai_penetration'}
    assert run('a.head', '1')['u'] == '11'
    assert run('boss', '1') == {'u': '1', 's': '', 'sd': '', 'm': ''}            # head without a segment -> empty strings
    assert run('empty.head', '1')['s'] == '' and run('empty.head', '1')['m'] == ''
    assert run('someone', '1') == {'u': '', 's': '', 'sd': '', 'm': ''}          # not a head anywhere -> empty, no error
    db.close()
print('PASS: meta.seg — unit where the login is head, default unit first then topmost, case-insensitive login, '
      'empty segment / metrics / non-head -> empty strings')
