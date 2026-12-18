# Ответ датасета ЛП до и после правки — один в один: логины (лидер, все профессии, без доступа, «Смотреть как»),
# оба анализатора ClickHouse, настройки боя (prefer_column_name_to_alias, join_use_nulls).
#   python3 tests/ds_equal.py <db> <файл 2 до> <файл 2 после>
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', 'stand')))
import dataset  # noqa: E402
from chdb import session  # noqa: E402

db, a, b = sys.argv[1:4]
s = session.Session(db)
bad = n = 0
for user, flt in (('lead1', {}), ('tester', {}), ('nobody', {}), ('tester', {'as_f': ['lead2']}), ('lead1', {'unit_f': ['-1000001']})):
    for st in ('allow_experimental_analyzer = 0', 'allow_experimental_analyzer = 1, prefer_column_name_to_alias = 1',
               'allow_experimental_analyzer = 1, join_use_nulls = 1'):
        out = []
        for f in (a, b):
            dataset.SQL = f
            q = dataset.render(flt, user=user, full=()).strip().rstrip(';') + '\nSETTINGS ' + st
            try:
                rows = sorted(json.dumps(json.loads(l), sort_keys=True, ensure_ascii=False)
                              for l in str(s.query(q, 'JSONEachRow')).splitlines() if l.strip())
            except Exception as e:
                rows = ['ERROR ' + str(e)[:200]]
            out.append(rows)
        n += 1
        same = out[0] == out[1]
        bad += not same
        print(('OK  ' if same else 'DIFF'), user, flt, st, '— строк', len(out[1]), '' if not out[1][:1] or not out[1][0].startswith('ERROR') else out[1][0])
print(f'{n - bad} из {n} совпали')
sys.exit(1 if bad else 0)
