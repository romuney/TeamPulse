-- =============================================================================
-- TeamPulse Hub · 3в. Недельный мониторинг рабочего времени
-- teampulse_hub_series_week — узел × неделя × срез: средняя длительность рабочего дня (ч), доля звонков (%),
-- число людей в категории недели (переработка / норма / недоработка / grey).
-- ИСПРАВЛЕНИЕ 07.12 (дашборды 65009 / 19394):
--   ЧИСЛЕННОСТЬ и категории — база = ПРИСУТСТВИЕ за неделю (люди с любой записью performance_metric_d
--   за неделю) ∩ численность на конец недели (hc_total_cnt=1), вкл. ~42,5 тыс. без записи «Работа»
--   в табеле (mdm_employee_attendance = NULL) — как эталон «Мониторинг работы сотрудников» (19394,
--   count(distinct mdm_employee_rk) по неделе); недели колеблются, неделя НЕ приравнивается к месяцу.
--   СРЕДНИЕ (work_time, share_talk) — ТОЛЬКО по дням 'Работа' (plan_working_day_flg=1, как мастер):
--   люди без дня 'Работа' в неделю в средние не входят (NULL), но в численности есть.
--   share_talk — взвешенно sum(talk_call_duration_h)/sum(duration_hour_correct) по рабочим дням
--   (как мастер-дашборд 19394, а не среднее дневных долей по людям).
--   Категория недели — из performance_metric_w (как месяц и мастер).
-- =============================================================================
drop table if exists teampulse_hub_series_week;
create table teampulse_hub_series_week as
with perf_d as (
    select
        pmd.mdm_employee_rk
        , date_trunc('week', pmd.calendar_dt)::date as report_week
        , extract(dow from pmd.calendar_dt) as weekday
        , ec.attendance_group_nm as date_type_group_nm
        , case when pmd.reduced_duration_hour > 7 then pmd.reduced_duration_hour else pmd.duration_hour end as duration_hour_correct
        , pmd.talk_call_duration_h
    from prod_v_sse_crossdata.performance_metric_d pmd
    left join prod_v_hrmart.mdm_employee_attendance ec
        on ec.mdm_employee_rk = pmd.mdm_employee_rk and ec.attendance_dt = pmd.calendar_dt
    where pmd.calendar_dt >= date_trunc('year', current_date - interval '1 year')
)
, wd as (  -- рабочий день для СРЕДНИХ: только дни 'Работа' (как мастер plan_working_day_flg=1)
    select
        mdm_employee_rk, report_week, duration_hour_correct, talk_call_duration_h,
        (date_type_group_nm = 'Работа')::int as wd_flg
    from perf_d
)
, worked_week as (  -- суммы человека-недели по рабочим дням; share_talk взвешенно sum(talk)/sum(dur), как в мастер-дашборде (19394)
    select
        mdm_employee_rk
        , report_week
        , avg(duration_hour_correct) as work_time_avg
        , sum(talk_call_duration_h) as talk_sum
        , sum(duration_hour_correct) as dur_sum
    from wd
    where wd_flg = 1
    group by mdm_employee_rk, report_week
)
, cat_week as (  -- категория недели из недельного источника performance_metric_w (как месяц)
    select distinct on (mdm_employee_rk, date_trunc('week', calendar_dt)::date)
        mdm_employee_rk
        , date_trunc('week', calendar_dt)::date as report_week
        , performance_category as cat_week
    from prod_v_sse_crossdata.performance_metric_w
    where calendar_dt >= date_trunc('year', current_date - interval '1 year')
    order by mdm_employee_rk, date_trunc('week', calendar_dt)::date, calendar_dt desc
)
, lm as (  -- последний месяц данных — для недели, чьё воскресенье уже в следующем месяце
    select max(report_month)::date as lm
    from all_metrics_with_performance_and_office_traffic_and_grt
    where last_row_flg = 1 and leaf_lvl > 0
)
, week_presence as (  -- БАЗА: человек недели = есть любая запись performance_metric_d за неделю
    select distinct mdm_employee_rk, report_week
    from perf_d
)
, people_week as (
    select
        p.mdm_employee_rk
        , p.report_week
        , ww.work_time_avg
        , ww.talk_sum
        , ww.dur_sum
        , cw.cat_week
        , m.mng_unit_rk
        , m.leaf_lvl
        , coalesce(nullif(m.paint_cd::text, ''), '-') as paint_c
        , coalesce(nullif(m.emp_specialization_it_code::text, ''), '-') as it_c
        , case when m.employment_relation_type = 'Штатный сотрудник' then 'Штат' else 'Не штат' end as staff_c
        , coalesce(nullif(trim(m.act_type_nm::text), ''), '-') as act_c
        , (select pre from teampulse_hub_cal) || coalesce(u.cp,
            array_to_string((ARRAY[m.lvl1_rk::text, m.lvl2_rk::text, m.lvl3_rk::text, m.lvl4_rk::text,
                               m.lvl5_rk::text, m.lvl6_rk::text, m.lvl7_rk::text, m.lvl8_rk::text,
                               m.lvl9_rk::text, m.lvl10_rk::text, m.lvl11_rk::text])[1:m.leaf_lvl], '|')) as cp
    from week_presence p
    cross join lm
    join all_metrics_with_performance_and_office_traffic_and_grt m
        on m.mdm_employee_rk = p.mdm_employee_rk
        and m.report_month = least(date_trunc('month', p.report_week)::date, lm.lm)
        and m.last_row_flg = 1 and m.leaf_lvl > 0
        and coalesce(m.hc_total_cnt, 0) = 1  -- только численность (как месячный отчёт)
    left join teampulse_hub_upath u on u.unit_rk = m.mng_unit_rk::text
    left join cat_week cw
        on cw.mdm_employee_rk = p.mdm_employee_rk and cw.report_week = p.report_week
    left join worked_week ww
        on ww.mdm_employee_rk = p.mdm_employee_rk and ww.report_week = p.report_week
)
select e.node_rk, e.report_week, e.paint_c as paint_cd, e.it_c as it_cd, e.staff_c as staff_cd,
       e.act_c as act_cd,
       count(*) as hc_cnt,
       round(avg(e.work_time_avg), 2) as work_time_h,
       round(sum(e.talk_sum) / nullif(sum(e.dur_sum), 0) * 100, 1) as share_talk,
       sum(e.work_time_avg) as wt_sum,
       count(e.work_time_avg) as wt_n,
       -- tk_n = ЧИСЛО ЛЮДЕЙ (не сумма часов!), tk_sum = взвешенная доля узла × tk_n.
       -- Чарт 65009 требует tk_n <= hc (иначе «недельные данные не сходятся») и сам делит tks/tkn.
       -- Взвешенная доля узла = sum(talk)/sum(dur)*100 по всем срезам узла-недели (window), чтобы
       -- sum(tk_sum)/sum(tk_n) остался ≈16.0 (как мастер), а tk_n <= hc (данные отображаются).
       round(sum(sum(e.talk_sum)) over (partition by e.node_rk, e.report_week)
             / nullif(sum(sum(e.dur_sum)) over (partition by e.node_rk, e.report_week), 0) * 100, 1)
             * count(e.work_time_avg) as tk_sum,
       count(e.work_time_avg) as tk_n,
       sum((coalesce(e.cat_week, 'grey') in ('super_high', 'high'))::int) as over_cnt,
       sum((coalesce(e.cat_week, 'grey') = 'normal')::int) as norm_cnt,
       sum((coalesce(e.cat_week, 'grey') in ('low', 'super_low'))::int) as under_cnt,
       sum((coalesce(e.cat_week, 'grey') = 'grey')::int) as grey_cnt
from (
    select x.*, unnest(string_to_array(x.cp, '|')) as node_rk
    from people_week x
) e
group by 1, 2, 3, 4, 5, 6
distributed by (node_rk);

select * from teampulse_hub_series_week
limit 100;