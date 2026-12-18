-- ============================================================================
-- Сверка ЛП — внутренняя сходимость итоговых таблиц четырёх ноутбуков (Helicopter, параграф gp).
-- Когда: сразу после прогона «ЛП-Динамика численности», «Отток ЛП», «Найм - ЛП» тем же пользователем
--        (итоговые таблицы лежат в его схеме без префикса — как в ноутбуках).
-- Что делает: только select, ничего не создаёт и не меняет.
-- Эталон: независимый пересчёт из usr_cross_data.hr_executive_proteus по тем же правилам, что в ноутбуках.
--         Внешнего эталона (значений действующего ЛП-дашборда) здесь нет — его сверка отдельно.
-- Вывод: агрегаты по профессиям и месяцам, без ключей сотрудников. Результаты — владельцу, не в репозиторий.
-- Каждый блок — отдельный запрос; ожидание записано в шапке блока.
-- ============================================================================


-- ---------------------------------------------------------------------------
-- A1. Дубли ключа в dinamika_chislennosti_lp. Ожидание: 0 строк.
-- ---------------------------------------------------------------------------
select month_dt, profession_name, grade, seniority, count(*) as n
from dinamika_chislennosti_lp
group by 1, 2, 3, 4
having count(*) > 1
order by n desc
limit 50;


-- ---------------------------------------------------------------------------
-- A2. Численность на конец месяца: таблица против пересчёта из источника.
--     Ожидание: diff = 0 во всех строках. Не ноль — двойной счёт или потеря строк при сборке.
-- ---------------------------------------------------------------------------
with sp as (
    select s.employee_specialization_dk, p.employee_profession_nm as profession_name
    from prod_v_dds_dic.employee_specialization s
    left join prod_v_dds_dic.employee_profession p
           on p.employee_profession_dk = s.employee_profession_dk
          and p.valid_to_dttm = '5999-01-01 00:00:00' and p.deleted_flg = 0
    where s.valid_to_dttm = '5999-01-01 00:00:00' and s.deleted_flg = 0
      and s.employee_profession_dk is not null
),
src as (
    select date_trunc('month', hr.calendar_dt)::date as month_dt, sp.profession_name,
           count(hr.mdm_employee_rk) as hc_src,
           count(distinct hr.mdm_employee_rk) as hc_src_distinct
    from usr_cross_data.hr_executive_proteus hr
    join sp on sp.employee_specialization_dk = hr.emp_specialization_dk
    where sp.profession_name is not null
      and hr.calendar_dt::date >= (date_trunc('month', current_date)::date - interval '13 months')::date
      and hr.last_day_of_month_flg = 1 and hr.fire_flg = 0 and hr.active_type_nm = 'Активная'
    group by 1, 2
),
lp as (
    select month_dt::date as month_dt, profession_name, sum(employee_amt) as hc_lp
    from dinamika_chislennosti_lp
    group by 1, 2
)
select coalesce(s.month_dt, l.month_dt) as month_dt,
       count(*)                                                        as professions,
       sum(coalesce(s.hc_src, 0))                                      as hc_src,
       sum(coalesce(l.hc_lp, 0))                                       as hc_lp,
       sum(coalesce(l.hc_lp, 0) - coalesce(s.hc_src, 0))               as diff,
       sum(case when coalesce(l.hc_lp, 0) <> coalesce(s.hc_src, 0) then 1 else 0 end) as professions_with_diff,
       sum(coalesce(s.hc_src, 0) - coalesce(s.hc_src_distinct, 0))     as dup_people_in_source
from src s
full join lp l on l.month_dt = s.month_dt and l.profession_name = s.profession_name
where coalesce(s.month_dt, l.month_dt) >= (date_trunc('month', current_date)::date - interval '13 months')::date
group by 1
order by 1;


-- ---------------------------------------------------------------------------
-- A3. Баланс месяца по профессии: Δ численности = приток − выбытие.
--     приток = найм + пришёл в профессию + стал активным; выбытие = отток + ушёл из профессии + перестал быть активным.
--     Грейдовые переходы на уровне профессии взаимно гасятся и в баланс не входят.
--     Ожидание: residual = 0. Не ноль — потоки не замыкают численность (см. Р2, Р6 в разборе).
-- ---------------------------------------------------------------------------
with m as (
    select month_dt::date as month_dt, profession_name,
           sum(employee_amt) as hc,
           sum(naym_amt + prishel_v_professiyu_amt + prishel_v_aktivny_amt) as plus_amt,
           sum(ottok_amt + ushel_iz_professii_amt + ushel_iz_aktivny_amt)   as minus_amt
    from dinamika_chislennosti_lp
    group by 1, 2
),
b as (
    select m.*, lag(hc) over (partition by profession_name order by month_dt) as hc_prev,
           lag(month_dt) over (partition by profession_name order by month_dt) as prev_month
    from m
)
select month_dt,
       count(*) as professions,
       sum(case when hc - hc_prev - (plus_amt - minus_amt) <> 0 then 1 else 0 end) as professions_off_balance,
       sum(hc - hc_prev)                     as delta_hc,
       sum(plus_amt - minus_amt)             as net_flow,
       sum(hc - hc_prev - (plus_amt - minus_amt)) as residual
from b
where hc_prev is not null
  and prev_month = (month_dt - interval '1 month')::date
  and month_dt >= (date_trunc('month', current_date)::date - interval '12 months')::date
group by 1
order by 1;


-- ---------------------------------------------------------------------------
-- A4. Водопад: конец − начало = найм + переводы в − отток − переводы из.
--     Ожидание: 0 профессий с residual ≠ 0.
-- ---------------------------------------------------------------------------
select count(*) as professions,
       sum(case when cnt_end_employee - cnt_start_employee
                     - (coalesce(hire, 0) + coalesce(transfer_in, 0) - coalesce(fire, 0) - coalesce(transfer_out, 0)) <> 0
                then 1 else 0 end) as professions_off_balance,
       sum(cnt_start_employee) as start_hc, sum(cnt_end_employee) as end_hc,
       sum(coalesce(hire, 0)) as hire, sum(coalesce(transfer_in, 0)) as tin,
       sum(coalesce(fire, 0)) as fire, sum(coalesce(transfer_out, 0)) as tout,
       sum(case when hire is null and fire is null then 1 else 0 end) as rows_flow_null
from dinamika_chislennosti_lp_waterfall;


-- ---------------------------------------------------------------------------
-- A5. Водопад против годовой таблицы: одна логика окна, итог профессии = сумма грейдов.
--     Ожидание: все разницы = 0.
-- ---------------------------------------------------------------------------
with y as (
    select profession_name, sum(cnt_start_employee) as s, sum(cnt_end_employee) as e,
           sum(naym_amt) as h, sum(ottok_amt) as f
    from year_dinamika_chislennosti_lp group by 1
)
select count(*) as professions,
       sum(case when w.cnt_start_employee <> y.s then 1 else 0 end) as start_diff,
       sum(case when w.cnt_end_employee   <> y.e then 1 else 0 end) as end_diff,
       sum(case when coalesce(w.hire, 0)  <> y.h then 1 else 0 end) as hire_diff,
       sum(case when coalesce(w.fire, 0)  <> y.f then 1 else 0 end) as fire_diff
from dinamika_chislennosti_lp_waterfall w
join y on y.profession_name = w.profession_name;


-- ---------------------------------------------------------------------------
-- B1. Отток по месяцам: lp_tekychest_seniority (сумма сеньорностей) против пересчёта из источника
--     и против «Динамики». Ожидание: diff_src = 0. diff_dyn ≠ 0 ожидаем только в окне, которого нет у «Динамики».
-- ---------------------------------------------------------------------------
with sp as (
    select s.employee_specialization_dk, p.employee_profession_nm as profession_name
    from prod_v_dds_dic.employee_specialization s
    left join prod_v_dds_dic.employee_profession p
           on p.employee_profession_dk = s.employee_profession_dk
          and p.valid_to_dttm = '5999-01-01 00:00:00' and p.deleted_flg = 0
    where s.valid_to_dttm = '5999-01-01 00:00:00' and s.deleted_flg = 0
      and s.employee_profession_dk is not null
),
src as (
    select date_trunc('month', hr.calendar_dt)::date as month_dt, count(hr.mdm_employee_rk) as fire_src,
           count(*) filter (where hr.lvl2_mapped_management_unit_rk is null) as fire_no_lvl2
    from usr_cross_data.hr_executive_proteus hr
    join sp on sp.employee_specialization_dk::text = hr.emp_specialization_dk::text
    where sp.profession_name is not null and hr.fire_flg = 1 and hr.active_type_nm = 'Активная'
      and hr.calendar_dt::date >= date_trunc('year', current_date - interval '1 years')::date
    group by 1
),
sen as (select month_dt::date as month_dt, sum(ottok) as fire_sen from lp_tekychest_seniority group by 1),
dyn as (select month_dt::date as month_dt, sum(ottok_amt) as fire_dyn from dinamika_chislennosti_lp group by 1)
select s.month_dt, s.fire_src - s.fire_no_lvl2 as fire_src_lvl2, sen.fire_sen, dyn.fire_dyn, s.fire_no_lvl2,
       sen.fire_sen - (s.fire_src - s.fire_no_lvl2) as diff_src,
       sen.fire_sen - dyn.fire_dyn                   as diff_dyn
from src s
left join sen on sen.month_dt = s.month_dt
left join dyn on dyn.month_dt = s.month_dt
order by 1;


-- ---------------------------------------------------------------------------
-- B2. Риск Р2: люди без юнита 2-го уровня — в знаменателе текучести есть, в оттоке нет.
--     Показывает долю численности без lvl2 по месяцам. Ожидание: 0, иначе текучесть ЛП занижена.
-- ---------------------------------------------------------------------------
select date_trunc('month', calendar_dt)::date as month_dt,
       count(*) as hc,
       count(*) filter (where lvl2_mapped_management_unit_rk is null) as hc_no_lvl2,
       round(100.0 * count(*) filter (where lvl2_mapped_management_unit_rk is null) / nullif(count(*), 0), 2) as pct_no_lvl2
from usr_cross_data.hr_executive_proteus
where last_day_of_month_flg = 1 and fire_flg = 0 and active_type_nm = 'Активная'
  and calendar_dt::date >= date_trunc('year', current_date - interval '1 years')::date
group by 1 order by 1;


-- ---------------------------------------------------------------------------
-- B3. Двойной счёт в источнике: один человек — больше одного события увольнения в месяце.
--     Ожидание: 0 строк.
-- ---------------------------------------------------------------------------
select date_trunc('month', calendar_dt)::date as month_dt, count(*) as people_with_repeat_fire
from (
    select mdm_employee_rk, date_trunc('month', calendar_dt) as calendar_dt
    from usr_cross_data.hr_executive_proteus
    where fire_flg = 1 and active_type_nm = 'Активная'
      and calendar_dt::date >= date_trunc('year', current_date - interval '1 years')::date
    group by 1, 2 having count(*) > 1
) x
group by 1 order by 1;


-- ---------------------------------------------------------------------------
-- B4. Итоги года в lp_ottok_kpi против месячной таблицы (текущий год).
--     Отток — сумма; текучесть — сумма месячных по профессии из оттока и среднесписочной.
--     Ожидание: ottok_diff = 0; tek_diff ≈ 0 (сеньорности, появившиеся в середине года, дают малый сдвиг —
--     у них среднесписочная первого месяца = численность, а не полусумма).
-- ---------------------------------------------------------------------------
with mon as (
    select profession_name, month_dt, sum(ottok) as ottok, sum(spch) as spch
    from lp_tekychest_seniority
    where date_trunc('year', month_dt) = date_trunc('year', current_date)
    group by 1, 2
),
yr as (
    select profession_name, sum(ottok) as ottok_y,
           sum(case when spch = 0 then null else ottok / spch end) as tek_y
    from mon group by 1
)
select count(*) as professions,
       sum(case when round(k.ottok_cur_year) <> coalesce(yr.ottok_y, 0) then 1 else 0 end) as ottok_diff,
       sum(case when abs(k.tekuchest_cur_year - coalesce(yr.tek_y, 0)) > 0.001 then 1 else 0 end) as tek_diff,
       sum(case when yr.profession_name is null and k.ottok_cur_year = 0 then 1 else 0 end) as kpi_zero_rows_without_people
from lp_ottok_kpi k
left join yr on yr.profession_name = k.profession_name;


-- ---------------------------------------------------------------------------
-- B5. Грейд × причина: сумма строк против итога профессии; повторяющиеся all_* нельзя складывать.
--     Ожидание: rows_sum_diff = 0; naive_all_sum показывает, во сколько раз завысит наивная сумма all_*.
-- ---------------------------------------------------------------------------
with g as (
    select profession_name, sum(ottok_cur_year) as rows_sum,
           sum(all_ottok_cur_year) as naive_all_sum
    from lp_tekuchest_grade_fire_reason group by 1
),
r as (
    select profession_name, sum(all_ottok_cur_year) as all_sum
    from (select distinct profession_name, fire_reason, all_ottok_cur_year from lp_tekuchest_grade_fire_reason) d
    group by 1
)
select count(*) as professions,
       sum(case when coalesce(g.rows_sum, 0) <> coalesce(k.ottok_cur_year, 0) then 1 else 0 end) as rows_sum_diff,
       sum(case when coalesce(r.all_sum, 0)  <> coalesce(k.ottok_cur_year, 0) then 1 else 0 end) as all_sum_diff,
       sum(g.naive_all_sum) as naive_all_sum, sum(r.all_sum) as all_sum
from lp_ottok_kpi k
left join g on g.profession_name = k.profession_name
left join r on r.profession_name = k.profession_name;


-- ---------------------------------------------------------------------------
-- B6. Отток по юнитам 4-го уровня против оттока профессии за те же месяцы.
--     Ожидание: lost ≥ 0 — уходы без юнита 4-го уровня (в таблицу юнитов не попадают).
-- ---------------------------------------------------------------------------
with u as (select month_dt::date as month_dt, sum(ottok) as ottok_units from lp_tekuchest_unit group by 1),
p as (select month_dt::date as month_dt, sum(ottok) as ottok_prof from lp_tekychest_seniority group by 1)
select u.month_dt, u.ottok_units, p.ottok_prof, p.ottok_prof - u.ottok_units as lost
from u left join p on p.month_dt = u.month_dt
order by 1;


-- ---------------------------------------------------------------------------
-- C1. Найм по месяцам: naym_lp против «Динамики» и против источника.
--     «Динамика» берёт найм с приоритетом над переходами и без фильтра lvl2 — разница ожидаема,
--     важен её размер. Ожидание: diff_src = 0.
-- ---------------------------------------------------------------------------
with sp as (
    select s.employee_specialization_dk, p.employee_profession_nm as profession_name
    from prod_v_dds_dic.employee_specialization s
    left join prod_v_dds_dic.employee_profession p
           on p.employee_profession_dk = s.employee_profession_dk
          and p.valid_to_dttm = '5999-01-01 00:00:00' and p.deleted_flg = 0
    where s.valid_to_dttm = '5999-01-01 00:00:00' and s.deleted_flg = 0
),
src as (
    select date_trunc('month', hr.calendar_dt)::date as month_dt, count(hr.mdm_employee_rk) as hire_src,
           count(*) filter (where hr.hire_flg = 1) as by_hire_flg,
           count(*) filter (where hr.transfer_candidate_flg = 1) as by_candidate,
           count(*) filter (where hr.transfer_internal_flg = 1) as by_internal
    from usr_cross_data.hr_executive_proteus hr
    join sp on sp.employee_specialization_dk::text = hr.emp_specialization_dk::text
    where sp.profession_name is not null and hr.lvl2_mapped_management_unit_rk is not null
      and hr.calendar_dt::date >= date_trunc('year', current_date - interval '1 years')::date
      and (hr.transfer_candidate_flg = 1 or hr.transfer_internal_flg = 1 or (hr.hire_flg = 1 and hr.active_type_nm = 'Активная'))
    group by 1
),
n as (select month_dt::date as month_dt, sum(naym_amt) as hire_lp from naym_lp group by 1),
d as (select month_dt::date as month_dt, sum(naym_amt) as hire_dyn from dinamika_chislennosti_lp group by 1)
select s.month_dt, s.hire_src, n.hire_lp, d.hire_dyn, s.by_hire_flg, s.by_candidate, s.by_internal,
       n.hire_lp - s.hire_src as diff_src, d.hire_dyn - n.hire_lp as diff_dyn
from src s
left join n on n.month_dt = s.month_dt
left join d on d.month_dt = s.month_dt
order by 1;


-- ---------------------------------------------------------------------------
-- C2. Окна найма: naym_lp (12 мес.) и naym_lp_source (с 01.06.2025, риск Р4) по профессии.
--     Показывает, насколько расходятся итоги из-за разных окон. Сравнивать как одно число нельзя.
-- ---------------------------------------------------------------------------
with a as (select profession_name, sum(naym_amt) as naym_12m from naym_lp group by 1),
b as (select profession_name, sum(naym_amt) as naym_since_2025_06 from naym_lp_source group by 1)
select count(*) as professions, sum(a.naym_12m) as naym_12m, sum(b.naym_since_2025_06) as naym_since_2025_06
from a full join b on b.profession_name = a.profession_name;


-- ---------------------------------------------------------------------------
-- D1. Доступ: профессии в правах без данных и профессии с данными без прав (риск Р9: .NET → SDE).
-- ---------------------------------------------------------------------------
with acc as (select distinct profession_name from usr_cross_data.access_to_digest_lp),
dat as (select distinct profession_name from dinamika_chislennosti_lp where employee_amt > 0)
select 'в правах, нет данных' as kind, acc.profession_name from acc left join dat using (profession_name) where dat.profession_name is null
union all
select 'есть данные, нет прав', dat.profession_name from dat left join acc using (profession_name) where acc.profession_name is null
order by 1, 2;


-- ---------------------------------------------------------------------------
-- E1. Риск Р1: «0» вместо «нет данных» — месяцы, где текучесть 0 при нулевой среднесписочной.
-- ---------------------------------------------------------------------------
select month_dt::date as month_dt,
       count(*) filter (where spch = 0) as rows_spch_zero,
       count(*) filter (where spch = 0 and tekychest = 0) as zero_instead_of_null
from lp_tekychest_seniority
group by 1 order by 1;
