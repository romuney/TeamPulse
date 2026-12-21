-- =============================================================================
-- TeamPulse Hub · 3. Справочник узлов и ряды (поставка 58: SQL вместо build_hub)
-- teampulse_hub_unit — узлы: родитель, уровень, имя, число подразделений, путь, логин руководителя;
-- teampulse_hub_series — узел × месяц × срез: численность, ССЧ, найм, увольнения, переводы и др.;
-- с поставки 66 — бронирования (bk, bkv, vsv) и посещаемость руководителей (hwd, hov), имя руководителя.
-- 06.11 — посещаемость в базе мастера (активные с закреплённым офисом, визит — главный офис дня):
-- wday/ovis, фиксы fwday/fovis, посещения с бронью vbk (формулы — комментарий в teampulse_hub_sx).
-- =============================================================================

-- 5. справочник узлов: + число подразделений, логин и имя руководителя (teampulse_hub_head — параграф «hub · 2»;
--    имя — с поставки 66, из unit_head_structure)
drop table if exists teampulse_hub_unit;
create table teampulse_hub_unit as
select n.rk as unit_rk, n.prk as parent_rk, n.lv as unit_lvl, n.nm as unit_nm,
       coalesce(k.kids, 0)::int as kids_cnt, n.pth as path_rk, coalesce(h.head_login, '') as head_login,
       coalesce(h.head_nm, '') as head_nm,
       -- 04.12: сегмент руководителя юнита и метрики по его сегменту (unit_head_segmentation) — при авторизации
       -- в отчёте отмечаются галочками метрики из списка по сегменту руководителя
       coalesce(seg.segment, '') as segment,
       coalesce(seg.segment_desc, '') as segment_desc,
       -- 21.12 (владелец): почему руководитель отнесён к сегменту и описание сегмента — из unit_head_segmentation;
       -- едут в ClickHouse вместе с таблицей («to click»), датасет читает их в meta.seg
       coalesce(seg.segment_desc_full, '') as segment_desc_full,
       coalesce(seg.metric_rationale, '') as metric_rationale,
       coalesce(array_to_string(seg.suggested_metrics, ','), '') as suggested_metrics
from teampulse_hub_node n
left join (select prk, count(*) as kids from teampulse_hub_node where prk <> '' group by prk) k on k.prk = n.rk
left join teampulse_hub_head h on h.unit_rk = n.rk
left join (select management_unit_rk, report_month, segment, segment_desc, segment_desc_full, metric_rationale,
                  suggested_metrics
           from unit_head_segmentation) seg
      on seg.management_unit_rk::text = n.rk  -- 07.12: ключ юнита источника — к тексту, как mng_unit_rk::text в других параграфах
     and seg.report_month = (select lm from teampulse_hub_cal)
distributed by (unit_rk);

-- 6. строки источника → узлы нынешней структуры, все месяцы одним запросом. Перевод входит в узел
--    глубины d, если сменился уровень ≤ d (через границу узла). Тип численности — целиком, на конец месяца
--    (act_type_nm); активная численность (hc_active_cnt) — тип «Активная», без подрядчиков
drop table if exists teampulse_hub_sx;
create table teampulse_hub_sx as
select node_rk, report_month::date as report_month, paint_c, it_c, staff_c, act_c,
       sum(coalesce(e.hc_total_cnt, 0)) as hc, sum(coalesce(e.hc_active_cnt, 0)) as act,
       -- найм по методологии DD: найм в компанию + перевод из учебной группы в боевую + стажёров в
       -- штат; одно событие на человека в строке
       sum(greatest(coalesce(e.hire_amt, 0), coalesce(e.transfer_candidate_amt, 0), coalesce(e.transfer_internal_amt, 0))) as hire,
       -- найм в компанию с любым типом активности — найм «всей численности»
       sum(coalesce(e.hire_cnt, 0)) as hco,
       sum(coalesce(e.fire_amt, 0)) as fire, sum(coalesce(e.regret_fire_amt, 0)) as reg,
       sum(coalesce(e.non_regret_fire_amt, 0)) as nreg,
       -- переводы считает «hub · 5 переходы» (teampulse_hub_trf); с поставки 64 ноутбук TP 2.0 их не считает
       -- (EXEC build_all_metrics: transfers=False) — колонки рядов остаются нулями, схема та же
       0 as tin, 0 as tout,
       sum(coalesce(e.perf_normal, 0)) as pnor, sum(coalesce(e.perf_low, 0)) as plow,
       sum(coalesce(e.perf_high, 0)) as phig, sum(coalesce(e.perf_gray, 0)) as pgry,
       sum(coalesce(e.work_day_amt, 0)) as wday, sum(coalesce(e.office_visit_amt, 0)) as ovis,
       -- 06.11, как в мастере: wday/ovis — активные с закреплённым офисом, визит — главный офис дня
       -- (посещаемость = ovis / wday; проверена с выгрузками мастера 06.11, HQ 12/12 месяцев ±0.4 п.п.);
       -- fwday/fovis — то же у владельцев фиксов (fix_flex_cat = 'фикс'); vbk — посещения с бронью
       sum(coalesce(e.fix_work_day_amt, 0)) as fwday, sum(coalesce(e.fix_office_visit_amt, 0)) as fovis,
       -- 11.11: база посещаемости людьми — сколько человек с закреплённым офисом (знаменатель посещаемости)
       sum(coalesce(e.office_emp_cnt, 0)) as obase,
       sum(coalesce(e.grt_approve_cnt, 0)) as gapr, sum(coalesce(e.grt_decline_cnt, 0)) as gdec,
       -- поставка 66 : бронирования — дней с бронью, бронь без посещения, посещение без брони; рабочие
       -- дни и посещения руководителей (management_head_flg = 1) — сегмент «Руководители» посещаемости;
       -- 06.11: брони — строки с определённым нарушением (база мастера), посещения без брони — на базе
       -- посещаемости (rn = 1, закреплённый офис): доля посещений без брони = vsv / ovis
       sum(coalesce(e.booking_amt, 0)) as bk, sum(coalesce(e.booking_viol_amt, 0)) as bkv, sum(coalesce(e.visit_viol_amt, 0)) as vsv,
       sum(coalesce(e.visit_with_booking_amt, 0)) as vbk,
       sum(case when e.management_head_flg::text = '1' then coalesce(e.work_day_amt, 0) else 0 end) as hwd,
       sum(case when e.management_head_flg::text = '1' then coalesce(e.office_visit_amt, 0) else 0 end) as hov,
       -- 12.11 (владелец: «у сегмента люди и база метрики - разные множества»): база сегментов посещаемости людьми -
       -- руководители (hob) и остальные (nob) с закреплённым офисом, у кого в месяце был рабочий день; то же
       -- определение, что у общей базы obase (office_emp_cnt): hob + nob = obase по построению
       sum(case when e.management_head_flg::text = '1' then coalesce(e.office_emp_cnt, 0) else 0 end) as hob,
       sum(case when e.management_head_flg::text = '1' then 0 else coalesce(e.office_emp_cnt, 0) end) as nob,
       -- поставка 71 (мониторинг по дням): людей с прогулами 2–5 и больше 5 дней, с работой в выходные 2–5 и
       -- больше 5 дней, со звонками 20–30%, 30–50% и больше 50% рабочего времени; часы рабочего дня и звонков —
       -- сумма средних по людям с данными (hrn — сколько таких людей): среднее по команде — hrs / hrn, доля звонков —
       -- tlk / hrs
       sum((e.absence_segment_cd = '2-5')::int) as ab25, sum((e.absence_segment_cd = '5+')::int) as ab5,
       sum((e.weekend_segment_cd = '2-5')::int) as we25, sum((e.weekend_segment_cd = '5+')::int) as we5,
       sum((e.talk_segment_cd = '20-30%')::int) as t23, sum((e.talk_segment_cd = '30-50%')::int) as t35,
       sum((e.talk_segment_cd = '50%+')::int) as t5,
       sum(case when coalesce(e.duration_hour, 0) > 0 then coalesce(e.duration_hour, 0) else 0 end) as hrs,
       sum((coalesce(e.duration_hour, 0) > 0)::int) as hrn,
       sum(case when coalesce(e.duration_hour, 0) > 0 then coalesce(e.talk_call_duration_h, 0) else 0 end) as tlk,
       -- поставка 104: суммы часов/плановых дней/звонков — взвешенные формулы боевого (см. with_performance)
       sum(coalesce(e.duration_plan_sum, 0)) as hsum,
       sum(coalesce(e.plan_day_cnt, 0)) as pday,
       sum(coalesce(e.talk_plan_sum, 0)) as tsum
from (
    select x.*, unnest(string_to_array(x.cp, '|')) as node_rk,
           generate_subscripts(string_to_array(x.cp, '|'), 1) - (select mo from teampulse_hub_cal) as d
    from (
        select s.report_month, s.hc_total_cnt, s.hc_active_cnt, s.hire_amt, s.transfer_candidate_amt,
               s.transfer_internal_amt, s.hire_cnt, s.fire_amt, s.regret_fire_amt, s.non_regret_fire_amt,
               s.perf_normal, s.perf_low, s.perf_high, s.perf_gray, s.work_day_amt, s.office_visit_amt,
               s.office_emp_cnt, s.fix_work_day_amt, s.fix_office_visit_amt, s.visit_with_booking_amt,
               0 as grt_approve_cnt, 0 as grt_decline_cnt, s.booking_amt, s.booking_viol_amt, s.visit_viol_amt,
               s.management_head_flg, s.duration_hour, s.talk_call_duration_h, s.absence_segment_cd,
               s.weekend_segment_cd, s.talk_segment_cd,
               s.duration_plan_sum, s.plan_day_cnt, s.talk_plan_sum,
               (select pre from teampulse_hub_cal) || coalesce(u.cp,
                   array_to_string((ARRAY[s.lvl1_rk::text, s.lvl2_rk::text, s.lvl3_rk::text, s.lvl4_rk::text,
                                      s.lvl5_rk::text, s.lvl6_rk::text, s.lvl7_rk::text, s.lvl8_rk::text,
                                      s.lvl9_rk::text, s.lvl10_rk::text, s.lvl11_rk::text])[1:s.leaf_lvl], '|')) as cp,
               coalesce(nullif(s.paint_cd::text, ''), '-') AS paint_c, coalesce(nullif(s.emp_specialization_it_code::text, ''), '-') AS it_c,
               case when s.employment_relation_type = 'Штатный сотрудник' then 'Штат' else 'Не штат' end as staff_c,
               coalesce(nullif(trim(s.act_type_nm::text), ''), '-') as act_c
        from all_metrics_with_performance_and_office_traffic_and_grt s
        left join teampulse_hub_upath u on u.unit_rk = s.mng_unit_rk::text
        where s.leaf_lvl > 0
        union all
        -- 09.11 (владелец: одна методология на метрику, T-рост — как эталон «Роста»): одобрено / отклонено (gapr / gdec) —
        -- из заявок structure_x_rost, как шаги «По грейдам» и «Смена специализации» (rm / rq): подразделение и срез человека
        -- в месяц подачи, месяц — итог заявки; было — grt_* build_all_metrics (подразделение в месяц решения)
        select s.finish_month::date as report_month, 0 as hc_total_cnt, 0 as hc_active_cnt, 0 as hire_amt, 0 as transfer_candidate_amt, 0 as transfer_internal_amt, 0 as hire_cnt, 0 as fire_amt, 0 as regret_fire_amt, 0 as non_regret_fire_amt, 0 as perf_normal, 0 as perf_low, 0 as perf_high, 0 as perf_gray, 0 as work_day_amt, 0 as office_visit_amt, 0 as office_emp_cnt, 0 as fix_work_day_amt, 0 as fix_office_visit_amt, 0 as visit_with_booking_amt, (coalesce(s.is_approved, 0) = 1)::int as grt_approve_cnt, (coalesce(s.is_declined, 0) = 1)::int as grt_decline_cnt, 0 as booking_amt, 0 as booking_viol_amt, 0 as visit_viol_amt, null::text as management_head_flg, 0 as duration_hour, 0 as talk_call_duration_h, null::text as absence_segment_cd, null::text as weekend_segment_cd, null::text as talk_segment_cd, 0 as duration_plan_sum, 0 as plan_day_cnt, 0 as talk_plan_sum,
               (select pre from teampulse_hub_cal) || coalesce(u.cp,
                   array_to_string((ARRAY[s.lvl1_rk::text, s.lvl2_rk::text, s.lvl3_rk::text, s.lvl4_rk::text,
                                      s.lvl5_rk::text, s.lvl6_rk::text, s.lvl7_rk::text, s.lvl8_rk::text,
                                      s.lvl9_rk::text, s.lvl10_rk::text, s.lvl11_rk::text])[1:s.leaf_lvl], '|')) as cp,
               coalesce(nullif(s.paint_cd::text, ''), '-') AS paint_c, coalesce(nullif(s.emp_specialization_it_code::text, ''), '-') AS it_c,
               case when s.employment_relation_type = 'Штатный сотрудник' then 'Штат' else 'Не штат' end as staff_c,
               coalesce(nullif(trim(s.act_type_nm::text), ''), '-') as act_c
        from structure_x_rost s
        left join teampulse_hub_upath u on u.unit_rk = s.mng_unit_rk::text
        where s.leaf_lvl > 0 and (coalesce(s.is_approved, 0) = 1 or coalesce(s.is_declined, 0) = 1)
          and s.finish_month >= (select grid_start from teampulse_hub_cal) and s.finish_month <= (select lm from teampulse_hub_cal)
    ) x
) e
group by 1, 2, 3, 4, 5, 6
distributed by (node_rk);

-- 7. ССЧ = (численность месяца + прошлого) / 2 по узлу и срезу: строка и там, где людей среза в узле
--    в этом месяце уже нет, а в прошлом были. Первый месяц — без лага
drop table if exists teampulse_hub_series;
create table teampulse_hub_series as
with k as (
    select node_rk, report_month, paint_c, it_c, staff_c, act_c from teampulse_hub_sx
    union
    select node_rk, (report_month + interval '1 month')::date, paint_c, it_c, staff_c, act_c from teampulse_hub_sx
    where report_month < (select max(report_month) from teampulse_hub_sx)
)
select k.node_rk, k.report_month, k.paint_c as paint_cd, k.it_c as it_cd, k.staff_c as staff_cd,
       k.act_c as act_cd,
       coalesce(c.hc, 0) as hc_cnt, coalesce(c.act, 0) as act_cnt,
       (coalesce(c.hc, 0) + case when k.report_month = (select min(report_month) from teampulse_hub_sx)
                                 then coalesce(c.hc, 0) else coalesce(pv.hc, 0) end) / 2.0 as avg_cnt,
       coalesce(c.hire, 0) as hire_cnt, coalesce(c.hco, 0) as hco_cnt,
       coalesce(c.fire, 0) as fire_cnt, coalesce(c.reg, 0) as reg_cnt, coalesce(c.nreg, 0) as nreg_cnt,
       coalesce(c.tin, 0) as tin_cnt, coalesce(c.tout, 0) as tout_cnt,
       coalesce(c.pnor, 0) as pnor_cnt, coalesce(c.plow, 0) as plow_cnt,
       coalesce(c.phig, 0) as phig_cnt, coalesce(c.pgry, 0) as pgry_cnt,
       coalesce(c.wday, 0) as wday_amt, coalesce(c.ovis, 0) as ovis_amt,
       coalesce(c.fwday, 0) as fwday_amt, coalesce(c.fovis, 0) as fovis_amt,
       coalesce(c.obase, 0) as obase_cnt,
       coalesce(c.vbk, 0) as vbk_amt,
       coalesce(c.gapr, 0) as gapr_cnt, coalesce(c.gdec, 0) as gdec_cnt,
       coalesce(c.bk, 0) as bk_amt, coalesce(c.bkv, 0) as bkv_amt, coalesce(c.vsv, 0) as vsv_amt,
       coalesce(c.hwd, 0) as hwd_amt, coalesce(c.hov, 0) as hov_amt,
       coalesce(c.hob, 0) as hob_cnt, coalesce(c.nob, 0) as nob_cnt,
       coalesce(c.ab25, 0) as ab25_cnt, coalesce(c.ab5, 0) as ab5_cnt, coalesce(c.we25, 0) as we25_cnt,
       coalesce(c.we5, 0) as we5_cnt, coalesce(c.t23, 0) as t23_cnt, coalesce(c.t35, 0) as t35_cnt,
       coalesce(c.t5, 0) as t5_cnt, coalesce(c.hrs, 0) as hrs_amt, coalesce(c.hrn, 0) as hrn_cnt,
       coalesce(c.tlk, 0) as tlk_amt,
       coalesce(c.hsum, 0) as hrs_sum_amt, coalesce(c.pday, 0) as plan_day_cnt,
       coalesce(c.tsum, 0) as tlk_sum_amt
from k
left join teampulse_hub_sx c
       on c.node_rk = k.node_rk and c.paint_c = k.paint_c and c.it_c = k.it_c and c.staff_c = k.staff_c and
       c.act_c = k.act_c
      and c.report_month = k.report_month
left join teampulse_hub_sx pv
       on pv.node_rk = k.node_rk and pv.paint_c = k.paint_c and pv.it_c = k.it_c and
       pv.staff_c = k.staff_c and pv.act_c = k.act_c
      and pv.report_month = (k.report_month - interval '1 month')::date
distributed by (node_rk);
drop table if exists teampulse_hub_sx;

select (select count(*) from teampulse_hub_unit) as unit_rows, (select count(*) from teampulse_hub_series) as series_rows;