# Стенд чарта: ответ датасета для BI Analyst, собранный из эталонных выгрузок csv/ (18.12.2026).
# Гранулярность — как в выгрузках: месяцы — профессией целиком (грейд «n/a»), грейды — только на январь и декабрь
# (+ переходы между грейдами за окно), увольнения — помесячно без причин, найм — помесячно по сеньорности.
# Покраски, IT и штата в выгрузках нет — «-». Прошлого года нет. Боевых ключей и логинов нет.
import csv, json, os, sys
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here); C = os.path.join(root, 'csv')
rd = lambda f: list(csv.DictReader(open(os.path.join(C, f), encoding='utf-8')))
F = lambda x: float(x)
mon = rd('20261218_113449.csv'); grd = rd('20261218_113528.csv'); hir = rd('20261218_113600.csv')
L = []
def row(kind, m, grade='n/a', sen='n/a', cat1='', cat2='', hc=0, hire=0, tin=0, fire=0, tout=0, gin=0, gout=0, cnt=0):
    v = [kind, m + '-01', grade, sen, '-', '-', '-', 'Активная', cat1, cat2, hc, hire, tin, 0, fire, tout, 0, gin, gout, cnt]
    L.append('\t'.join(str(int(x)) if isinstance(x, float) and x == int(x) else str(x) for x in v))
hc = 361.0 - F(mon[0]['itog'])          # численность на конец декабря 2025 = январь − итог января
row('m', '2025-12', hc=hc)
for i, x in enumerate(mon):
    m = x['month_dt'][:7]; hc += F(x['itog'])
    by_grade = m in ('2026-01', '2026-12')
    row('m', m, hc=0 if by_grade else hc, hire=F(x['naym']), tin=F(x['transfer_in']), fire=F(x['ottok']), tout=F(x['transfer_out']))
    row('f', m, cat1='n/a', cat2='n/a', cnt=F(x['ottok']))
for g in grd:
    row('m', '2026-01', grade=g['grade'], sen=g['seniority'], hc=F(g['prev_employee_amt']))
    row('m', '2026-12', grade=g['grade'], sen=g['seniority'], hc=F(g['employee_amt']), gin=F(g['prishel_v_greyd_amt']), gout=F(g['ushel_iz_greyda_amt']))
for h in hir:
    if F(h['naym']): row('h', h['month_dt'][:7], sen=h['seniority'], cat1='n/a', cnt=F(h['naym']))
data = [{'profession_name': 'BI Analyst', 'n_rows': len(L), 'j': '\n'.join(L)},
        {'profession_name': '', 'n_rows': 0, 'j': 'meta\t2026-12-01\t2026-12-18'}]
out = os.path.join(root, 'stand', 'bi_analyst_data.js')
open(out, 'w', encoding='utf-8').write('/* сгенерировано tests/build_stand.py из csv/ — эталон BI Analyst 18.12.2026 */\nvar data = ' + json.dumps(data, ensure_ascii=False) + ';\n')
print(out, len(L), 'строк')
