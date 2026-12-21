# Стенд ЛП: ноутбук целиком на синтетике стенда Hub (stand/nb_tp20.py) → PostgreSQL вместо Greenplum → выгрузка в chdb.
# Файлы Hub не меняются: функции стенда берутся как есть, сверху — то, чего ему не хватает для ЛП и свежего ноутбука:
#   справочник профессий (prod_v_dds_dic.employee_profession, профессия у специализации), emp_specialization_dk в источнике,
#   таблицы сегментов руководителей (пустые) и доступ ЛП (usr_cross_data.access_to_digest_lp).
#
#   python3 tests/lp_stand.py --yaml "ЛП — ноут Team Pulse.yaml" --out /tmp/lprun [--pg /tmp/pg:5433]
import argparse, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
HUB_STAND = os.path.normpath(os.path.join(HERE, '..', '..', 'stand'))
sys.path.insert(0, HUB_STAND)
import nb_tp20 as nb  # noqa: E402

PROFS = ['BI Analyst', 'Golang', 'QA', 'Дизайнер', 'Аналитик данных']


def extra(pg):
    pg.run("""
      DROP TABLE IF EXISTS usr_cross_data.team_pulse_manager_segments;
      CREATE TABLE usr_cross_data.team_pulse_manager_segments (mdm_employee_rk bigint, priority_segment text, priority_segment_desc text,
                                                               segment_name_new text, segment_desc_full text, metric_rationale text);
      DROP TABLE IF EXISTS usr_cross_data.team_pulse_segment_metrics;
      CREATE TABLE usr_cross_data.team_pulse_segment_metrics (segment text, block_id_array text[]);
      ALTER TABLE prod_v_dds_dic.employee_specialization ADD COLUMN IF NOT EXISTS employee_profession_dk int;
      ALTER TABLE prod_v_dds_dic.employee_specialization ADD COLUMN IF NOT EXISTS valid_to_dttm timestamp DEFAULT '5999-01-01 00:00:00';
      UPDATE prod_v_dds_dic.employee_specialization SET valid_to_dttm = '5999-01-01 00:00:00',
             employee_profession_dk = CASE WHEN employee_specialization_dk % 7 = 0 THEN NULL ELSE 1 + employee_specialization_dk % %d END;
      DROP TABLE IF EXISTS prod_v_dds_dic.employee_profession;
      CREATE TABLE prod_v_dds_dic.employee_profession (employee_profession_dk int, employee_profession_nm text, valid_to_dttm timestamp, deleted_flg int);
    """.replace('%d', str(len(PROFS))))
    pg.run("INSERT INTO prod_v_dds_dic.employee_profession VALUES " +
           ', '.join(f"({i + 1}, '{p}', '5999-01-01 00:00:00', 0)" for i, p in enumerate(PROFS)))
    # источник стенда несёт специализацию текстом — ключ из справочника, как в бою
    pg.run("""ALTER TABLE usr_cross_data.hr_executive_proteus ADD COLUMN IF NOT EXISTS emp_specialization_dk int;
              UPDATE usr_cross_data.hr_executive_proteus h SET emp_specialization_dk = s.employee_specialization_dk
              FROM prod_v_dds_dic.employee_specialization s WHERE s.employee_specialization_desc = h.employee_specialization_desc""")
    pg.run("""CREATE SCHEMA IF NOT EXISTS prod_v_hrmart;
              DROP TABLE IF EXISTS prod_v_hrmart.summary_evaluation;
              CREATE TABLE prod_v_hrmart.summary_evaluation (mdm_employee_rk bigint, business_dt date, summary_score text,
                                                             deleted_flg int, valid_to_dttm timestamp);
              DROP TABLE IF EXISTS usr_cross_data.eligible;
              CREATE TABLE usr_cross_data.eligible (mdm_employee_rk bigint, eligible_flg int);""")
    pg.run("""DROP TABLE IF EXISTS usr_cross_data.access_to_digest_lp;
              CREATE TABLE usr_cross_data.access_to_digest_lp (profession_name text, type_leader text, login text);""")
    pg.run("INSERT INTO usr_cross_data.access_to_digest_lp VALUES " +
           ', '.join(f"('{p}', 'Leader', 'lead{i + 1}')" for i, p in enumerate(PROFS)) + ", ('BI Analyst', 'разработчик', 'tester')" +
           ''.join(f", ('{p}', 'разработчик', 'tester')" for p in PROFS[1:]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--yaml', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--pg', default='/tmp/pg:5433')
    ap.add_argument('--user', default='postgres')
    ap.add_argument('--skip', action='append', default=[], help='не выполнять параграф (его таблица уже в базе)')
    ap.add_argument('--from', dest='frm', help='продолжить с параграфа (заголовок): источник и прежние шаги уже в базе')
    a = ap.parse_args()
    host, port = a.pg.rsplit(':', 1)
    pg = nb.PG(dict(host=host, port=port, user=a.user, dbname='postgres'))
    if a.frm:
        import yaml
        d = yaml.safe_load(open(a.yaml, encoding='utf-8'))
        titles = [p['title'] for p in d['paragraphs']]
        skip = tuple(t for t in titles[:titles.index(a.frm)] if t != '_PARAMS_')
        nb.run_yaml(pg, a.yaml, a.out, skip=skip + tuple(a.skip) + ('vacancy_daily',))
        return
    U, people = nb.simulate()
    nb.load(pg, U, people)
    extra(pg)
    n = pg.run('SELECT count(*) AS n, count(DISTINCT mdm_employee_rk) AS p FROM usr_cross_data.hr_executive_proteus')
    print(f'источник: {n.n[0]} строк по дням, {n.p[0]} человек')
    nb.run_yaml(pg, a.yaml, a.out)


if __name__ == '__main__':
    main()
