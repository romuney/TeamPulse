# Прогон SQL ноутбука «ЛП — ноут Team Pulse.yaml» в DuckDB на синтетике (6 сотрудников, не боевые данные).
# Запуск: pip install duckdb pandas pyyaml; python3 tests/notebook_smoke.py "ЛП — ноут Team Pulse.yaml"
# Ожидание: dup_days = 0, баланс месяцев — пустая выборка, потоки синтетики — в итоговой таблице.
import duckdb, yaml, re, datetime as dt, sys
nb=yaml.safe_load(open(sys.argv[1],encoding='utf-8'))
con=duckdb.connect()
for s in ['prod_v_dds_dic','usr_cross_data']: con.execute(f'create schema {s}')
con.execute("create table prod_v_dds_dic.employee_specialization(employee_specialization_dk int, employee_profession_dk int, valid_to_dttm timestamp, deleted_flg int)")
con.execute("create table prod_v_dds_dic.employee_profession(employee_profession_dk int, employee_profession_nm text, valid_to_dttm timestamp, deleted_flg int)")
con.execute("insert into prod_v_dds_dic.employee_profession values (1,'BI Analyst','5999-01-01',0),(2,'Golang','5999-01-01',0)")
con.execute("insert into prod_v_dds_dic.employee_specialization values (10,1,'5999-01-01',0),(20,2,'5999-01-01',0),(30,null,'5999-01-01',0)")
cols="mdm_employee_rk,calendar_dt,emp_specialization_dk,grade,seniority,emp_specialization_oper_code,emp_specialization_it_code,employment_relation_type_desc,active_type_nm,last_day_of_month_flg,fire_flg,hire_flg,transfer_candidate_flg,transfer_internal_flg,transfer_to_active_type_flg,transfer_out_active_type_flg,lvl2_mapped_management_unit_rk,fire_initiative,fire_reason,source_type_nm"
con.execute("create table usr_cross_data.hr_executive_proteus(mdm_employee_rk int, calendar_dt date, emp_specialization_dk int, grade text, seniority text, emp_specialization_oper_code text, emp_specialization_it_code text, employment_relation_type_desc text, active_type_nm text, last_day_of_month_flg int, fire_flg int, hire_flg int, transfer_candidate_flg int, transfer_internal_flg int, transfer_to_active_type_flg int, transfer_out_active_type_flg int, lvl2_mapped_management_unit_rk text, fire_initiative text, fire_reason text, source_type_nm text)")
END=dt.date(2026,12,18); D0=dt.date(2024,10,1)
def eom(d): return (d+dt.timedelta(1)).month!=d.month or d==END
rows=[]
def emp(e, start, stop, spec_fn, grade_fn, act_fn=lambda d:'Активная', ev={}):
    d=start
    while d<=stop:
        r=dict(mdm_employee_rk=e,calendar_dt=d,emp_specialization_dk=spec_fn(d),grade=grade_fn(d),seniority='Middle' if grade_fn(d)>='14' else 'Junior',
               emp_specialization_oper_code='HQ',emp_specialization_it_code='IT',employment_relation_type_desc='Штатный сотрудник',active_type_nm=act_fn(d),
               last_day_of_month_flg=int(eom(d)),fire_flg=0,hire_flg=0,transfer_candidate_flg=0,transfer_internal_flg=0,transfer_to_active_type_flg=0,transfer_out_active_type_flg=0,
               lvl2_mapped_management_unit_rk='U',fire_initiative='Инициатива работника',fire_reason='Переезд',source_type_nm='Приведи друга')
        r.update(ev.get(d,{})); rows.append(r); d+=dt.timedelta(1)
emp(1,D0,END,lambda d:10,lambda d:'13' if d<dt.date(2026,3,10) else '14')
emp(2,dt.date(2026,2,5),END,lambda d:10,lambda d:'12',ev={dt.date(2026,2,5):{'hire_flg':1}})
emp(3,D0,dt.date(2026,5,20),lambda d:10,lambda d:'15',ev={dt.date(2026,5,20):{'fire_flg':1}})
emp(4,D0,END,lambda d:10 if d<dt.date(2026,6,1) else 20,lambda d:'13')
emp(5,D0,END,lambda d:10,lambda d:'16',act_fn=lambda d:'Активная' if d<=dt.date(2026,7,15) else 'Декрет',ev={dt.date(2026,7,15):{'transfer_out_active_type_flg':1}})
emp(6,dt.date(2026,4,1),END,lambda d:30 if d<dt.date(2026,9,1) else 10,lambda d:'14')
import pandas as pd
df=pd.DataFrame(rows); con.register('df',df); con.execute("insert into usr_cross_data.hr_executive_proteus select "+cols+" from df")
for p in nb['paragraphs']:
    if p['shebang']!='gp': continue
    c=re.sub(r'distributed\s+(by\s*\([^)]*\)|randomly)','',p['code'],flags=re.I)
    c=c.replace('current_date',"DATE '2026-12-18'").replace("to_char(w.build_dt, 'YYYY-MM-DD')","strftime(w.build_dt, '%Y-%m-%d')")
    c=re.sub(r"(\w+) \+ 1\)", r"\1 + interval '1 day')", c)
    stmts=[s for s in c.split(';') if s.strip()]
    for s in stmts:
        r=con.execute(s)
        if re.sub(r"--[^\n]*","",s).strip().lower().startswith(("select","with")):
            out=r.fetchdf()
            print('--',p['title'][:40]); print(out.to_string()[:1500])
print(con.execute("select kind, month_dt, profession_name, grade, hc, hire, tin_prof, tin_act, fire, tout_prof, tout_act, gin, gout, cnt from lp_teampulse where month_dt>='2026-01-01' and (hire+tin_prof+tin_act+fire+tout_prof+tout_act+gin+gout+cnt)>0 order by 2,1,3,4").fetchdf().to_string())
