"""Weekly monitoring SQL («hub · 3в», owner's version of 04.12) on synthetic PostgreSQL data (DISTRIBUTED BY removed).
WEEK_TEST_DSN must point to an isolated test database; every object is created in a temporary schema and rolled back.
Checks the 04.12 rules: week base = presence in performance_metric_d during the week ∩ headcount at the end of the Sunday's
month (hc_total_cnt = 1); work day = weekday without a timesheet record, or a «Работа» day; averages over work days only
(no work days -> NULL, still counted in people); week category from performance_metric_w (none -> «не размечено»);
a week is never split by months (one row per person); unit of the Sunday's month (last data month if not there yet);
sums for exact re-aggregation. Prints aggregate rows only.
"""
import datetime, json, os, re, sys
from pathlib import Path
import psycopg2
import yaml

ROOT = Path(__file__).resolve().parents[2]
SQL = (ROOT / 'stand/hub_nb/sql_3v_week.sql').read_text()
nb = yaml.safe_load(next((ROOT / 'Поставка — TeamPulse Hub').glob('1. *.yaml')).read_text())
par = next(p for p in nb['paragraphs'] if p['title'].startswith('hub · 3в'))
assert par.get('isEnabled', True) and par['code'].strip() == SQL.strip(), 'notebook paragraph differs from stand/hub_nb'
pg = re.sub(r'\s+distributed by \([^)]+\)', '', SQL, flags=re.I)
day = lambda d, n: d + datetime.timedelta(days=n)

conn = psycopg2.connect(os.environ['WEEK_TEST_DSN'])
cur = conn.cursor()
try:
    cur.execute('create schema wk_t; set search_path = wk_t, public; create schema prod_v_sse_crossdata; create schema prod_v_hrmart;')
    cur.execute('''
      create table prod_v_sse_crossdata.performance_metric_d(mdm_employee_rk int, calendar_dt date,
        reduced_duration_hour numeric, duration_hour numeric, talk_call_duration_h numeric, performance_category text);
      create table prod_v_sse_crossdata.performance_metric_w(mdm_employee_rk int, calendar_dt date, performance_category text);
      create table prod_v_hrmart.mdm_employee_attendance(mdm_employee_rk int, attendance_dt date, attendance_group_nm text);
      create table wk_t.all_metrics_with_performance_and_office_traffic_and_grt(mdm_employee_rk int, report_month date,
        last_row_flg int, leaf_lvl int, hc_total_cnt int, mng_unit_rk text, paint_cd text, emp_specialization_it_code text,
        employment_relation_type text, act_type_nm text, lvl1_rk text, lvl2_rk text, lvl3_rk text, lvl4_rk text,
        lvl5_rk text, lvl6_rk text, lvl7_rk text, lvl8_rk text, lvl9_rk text, lvl10_rk text, lvl11_rk text);
      create table wk_t.teampulse_hub_cal(pre text); insert into wk_t.teampulse_hub_cal values ('');
      create table wk_t.teampulse_hub_upath(unit_rk text, cp text);
      insert into wk_t.teampulse_hub_upath values ('11', '1|11'), ('22', '1|22');''')
    cur.execute('select extract(year from current_date)::int')
    y = cur.fetchone()[0]
    # Monday of the week that holds 3 September — for 2026 it is 31.08 (week crosses August/September)
    cur.execute(f"select date_trunc('week', '{y}-09-03'::date)::date")
    W1 = cur.fetchone()[0]
    pmd, att, pmw = [], [], []
    # e1 (HQ, unit 11): Mon–Tue without timesheet records, Wed–Fri «Работа»; Sat «Выходной» — presence only
    for i, (h, t) in enumerate([(8, 1), (8, 1), (9, 2), (9, 2), (9, 2)]):
        pmd.append((1, day(W1, i), None, h, t, 'normal'))
        if i >= 2: att.append((1, day(W1, i), 'Работа'))
    pmd.append((1, day(W1, 5), None, 3, 0, 'normal')); att.append((1, day(W1, 5), 'Выходной'))
    pmw.append((1, day(W1, 6), 'normal'))
    # e2: unit 11 in the Monday's month, unit 22 in the Sunday's month; «high» week
    for i in range(5):
        pmd.append((2, day(W1, i), None, 10, 0, 'high')); att.append((2, day(W1, i), 'Работа'))
    pmw.append((2, day(W1, 6), 'high'))
    # e3 (Line): zero hours -> share undefined; no weekly category -> «не размечено»
    for i in range(5):
        pmd.append((3, day(W1, i), None, 0, 0, 'grey')); att.append((3, day(W1, i), 'Работа'))
    # e4: present only on a weekend «Выходной» -> counted, no work-day averages
    pmd.append((4, day(W1, 6), None, 4, 1, 'normal')); att.append((4, day(W1, 6), 'Выходной'))
    # e5: present all week but not in headcount at the end of the month -> not in the week
    for i in range(5):
        pmd.append((5, day(W1, i), None, 8, 1, 'normal'))
    # e1 next week fully inside one month: reduced_duration_hour > 7 wins over duration_hour
    W2 = day(W1, 7)
    for i in range(5):
        pmd.append((1, day(W2, i), 7.5, 6, 1.5, 'normal'))
    pmw.append((1, day(W2, 6), 'low'))
    # e1, a week whose Sunday falls into a month the HR table does not have yet -> unit of the last data month
    m2 = day(W1, 6).replace(day=1)
    nxt = (m2 + datetime.timedelta(days=32)).replace(day=1)
    W3 = nxt - datetime.timedelta(days=(nxt.weekday() or 7))
    for i in range(5):
        pmd.append((1, day(W3, i), None, 8, 1, 'normal'))
    cur.executemany('insert into prod_v_sse_crossdata.performance_metric_d values (%s,%s,%s,%s,%s,%s)', pmd)
    cur.executemany('insert into prod_v_hrmart.mdm_employee_attendance values (%s,%s,%s)', att)
    cur.executemany('insert into prod_v_sse_crossdata.performance_metric_w values (%s,%s,%s)', pmw)
    m1 = W1.replace(day=1)
    am = [(1, m1, 1, '11', 'HQ'), (1, m2, 1, '11', 'HQ'), (2, m1, 1, '11', 'HQ'), (2, m2, 1, '22', 'HQ'),
          (3, m1, 1, '11', 'Line'), (3, m2, 1, '11', 'Line'), (4, m2, 1, '11', 'HQ'), (5, m2, 0, '11', 'HQ')]
    cur.executemany("insert into wk_t.all_metrics_with_performance_and_office_traffic_and_grt(mdm_employee_rk, report_month, "
                    "last_row_flg, leaf_lvl, hc_total_cnt, mng_unit_rk, paint_cd, emp_specialization_it_code, employment_relation_type, "
                    "act_type_nm, lvl1_rk, lvl2_rk) values (%s,%s,1,2,%s,%s,%s,'IT','Штатный сотрудник','Активная','1',%s)",
                    [(e, m, hc, u, p, u) for e, m, hc, u, p in am])
    cur.execute(pg)
    cur.execute('select node_rk, report_week, paint_cd, hc_cnt, wt_sum, wt_n, tk_sum, tk_n, over_cnt, norm_cnt, under_cnt, '
                'grey_cnt from wk_t.teampulse_hub_series_week order by 1, 2, 3')
    out = cur.fetchall()
    by = {(r[0], r[1], r[2]): r for r in out}
    # one row per person and week: the root counts e1, e2, e3, e4 once each; e5 (not in headcount) is out
    assert sum(r[3] for k, r in by.items() if k[0] == '1' and k[1] == W1) == 4, out
    u11 = by[('11', W1, 'HQ')]                                              # e1 + e4
    assert u11[3] == 2 and u11[5] == 1 and u11[7] == 1, u11                  # e4 has no work days: in people, not in averages
    assert abs(float(u11[4]) - 8.6) < 1e-9, u11                              # (8+8+9+9+9)/5, the Saturday is not a work day
    assert abs(float(u11[6]) - 8 / 43 * 100) < 1e-9, u11
    assert u11[9] == 1 and u11[11] == 1, u11                                 # e1 normal (weekly source), e4 not labelled
    assert by[('22', W1, 'HQ')][3] == 1 and by[('22', W1, 'HQ')][8] == 1      # e2 — unit of the Sunday's month, «high»
    e3 = by[('11', W1, 'Line')]
    assert e3[3] == 1 and e3[5] == 1 and e3[7] == 0 and e3[11] == 1, e3       # zero hours: share undefined, not 0
    w2 = by[('11', W2, 'HQ')]
    assert w2[3] == 1 and abs(float(w2[4]) - 7.5) < 1e-9 and abs(float(w2[6]) - 20) < 1e-9 and w2[10] == 1, w2
    assert W3.month == m2.month and day(W3, 6).month != W3.month
    assert by[('11', W3, 'HQ')][3] == 1, 'week into a month without HR data keeps the last data month unit'
    print('PASS: 04.12 rules — presence ∩ headcount, work days without timesheet, averages over work days only, weekly '
          'category from performance_metric_w, whole weeks across months, unit of the Sunday month, sums for re-aggregation')
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(out, ensure_ascii=False, default=str))
finally:
    conn.rollback()
    conn.close()
