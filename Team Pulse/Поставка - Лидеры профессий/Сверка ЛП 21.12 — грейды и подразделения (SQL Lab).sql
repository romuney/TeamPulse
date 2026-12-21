-- Сверка ЛП 21.12 (задание «грейды в движении персонала и подразделения по профессиям») — SQL Lab Proteus, ClickHouse.
-- Только SELECT, выполнять по одному запросу (выделить запрос целиком). Профессия — в строке WHERE каждого запроса
-- (сейчас 'BI Analyst'). Фильтры — как в дашборде по умолчанию: тип численности «Активная», остальные — все.
-- Сначала прогон ноутбука «1. Helicopter — ноут ЛП Team Pulse.yaml» (витрины teampulse_lp_flgr и разрез ou в teampulse_lp_mix).

-- 1. Таблица по грейдам дашборда ЛП Team Pulse (новая): окно водопада «Движения персонала» — 12 месяцев отчёта:
--    на начало — начало второго месяца окна, события — со второго по последний месяц, на конец — последний месяц.
--    В каждой строке: na_nachalo + naym + prishli_* − ottok − ushli_* = na_konec. ИТОГО по колонкам = водопад над таблицей.
--    Пустая ячейка (NULL) — событий нет, то есть 0.
SELECT ifNull(sp_cd, '-') AS grade_seniority,
       sumIf(toFloat64(beg_cnt), report_month = addMonths((SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr), -10)) AS na_nachalo,
       sumIf(toFloat64(hire_cnt), report_month > addMonths((SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr), -11)) AS naym,
       sumIf(toFloat64(tin_cnt), report_month > addMonths((SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr), -11)
             AND ifNull(chg_unit, 1) = 0 AND ifNull(chg_sp, 0) = 1 AND lowerUTF8(ifNull(oth_act_cd, '')) IN ('активная', '')) AS prishli_v_greyd,
       sumIf(toFloat64(tin_cnt), report_month > addMonths((SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr), -11)
             AND ifNull(chg_unit, 1) = 1) AS prishli_v_professiyu,
       sumIf(toFloat64(tin_cnt), report_month > addMonths((SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr), -11)
             AND ifNull(chg_unit, 1) = 0 AND lowerUTF8(ifNull(oth_act_cd, '')) NOT IN ('активная', '')) AS prishli_v_aktivnuyu,
       sumIf(toFloat64(fire_cnt), report_month > addMonths((SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr), -11)) AS ottok,
       sumIf(toFloat64(tout_cnt), report_month > addMonths((SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr), -11)
             AND ifNull(chg_unit, 1) = 0 AND ifNull(chg_sp, 0) = 1 AND lowerUTF8(ifNull(oth_act_cd, '')) IN ('активная', '')) AS ushli_iz_greyda,
       sumIf(toFloat64(tout_cnt), report_month > addMonths((SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr), -11)
             AND ifNull(chg_unit, 1) = 1) AS ushli_iz_professii,
       sumIf(toFloat64(tout_cnt), report_month > addMonths((SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr), -11)
             AND ifNull(chg_unit, 1) = 0 AND lowerUTF8(ifNull(oth_act_cd, '')) NOT IN ('активная', '')) AS ushli_iz_aktivnoy,
       sumIf(toFloat64(fin_cnt), report_month = (SELECT max(report_month) FROM prod_proteus.teampulse_lp_flgr)) AS na_konec
FROM prod_proteus.teampulse_lp_flgr
WHERE node_rk = (SELECT any(unit_rk) FROM prod_proteus.teampulse_lp_unit WHERE unit_nm = 'BI Analyst')
  AND (ifNull(act_cd, '∅') = '∅' OR lowerUTF8(act_cd) = 'активная')
  AND ifNull(sp_cd, '-') != '-'
GROUP BY grade_seniority
ORDER BY toFloat64OrZero(splitByChar('|', grade_seniority)[1]), grade_seniority;

-- 2. Та же таблица в прежнем дашборде ЛП (ноутбук «ЛП-Динамика численности», таблица year_dinamika_chislennosti_lp —
--    окно 12 месяцев до месяца, выбранного в фильтре прежнего дашборда). Расхождения с запросом 1 — зафиксировать, не
--    подгонять: у Team Pulse найм — методология DD (найм в «Активную» + из учебной группы + стажёры в штат), переводы —
--    по витрине движения, грейд — на конец месяца (у найма — на день найма).
SELECT grade, seniority, cnt_start_employee, naym_amt, prishel_v_greyd_amt, prishel_v_professiyu_amt, prishel_v_aktivny_amt,
       ottok_amt, ushel_iz_greyda_amt, ushel_iz_professii_amt, ushel_iz_aktivny_amt, cnt_end_employee
FROM prod_proteus.year_dinamika_chislennosti_lp
WHERE profession_name = 'BI Analyst'
ORDER BY grade_numeric, seniority;

-- 3. Подразделения профессии в дашборде ЛП Team Pulse (новые): численность последнего месяца данных по подразделению
--    уровня 4, доля — от всей численности профессии (пустое подразделение — «Не указано»). Сумма n = карточка «Численность».
SELECT if(ifNull(mx_val, '') = '', 'Не указано', splitByChar('|', mx_val)[2]) AS podrazdelenie,
       if(ifNull(mx_val, '') = '', '', splitByChar('|', mx_val)[1]) AS kluch,
       sum(toFloat64(mx_n)) AS n,
       round(100 * sum(toFloat64(mx_n)) / sum(sum(toFloat64(mx_n))) OVER (), 1) AS dolya_pct
FROM prod_proteus.teampulse_lp_mix
WHERE mx_key = 'ou'
  AND node_rk = (SELECT any(unit_rk) FROM prod_proteus.teampulse_lp_unit WHERE unit_nm = 'BI Analyst')
  AND (ifNull(act_cd, '∅') = '∅' OR lowerUTF8(act_cd) = 'активная')
GROUP BY podrazdelenie, kluch
ORDER BY n DESC;

-- 4. Подразделения в прежнем дашборде ЛП (ноутбук «Отток ЛП», lp_tekuchest_unit: численность текущего месяца по
--    подразделению уровня 4). Расхождения с запросом 3 — зафиксировать: месяц (там — текущий календарный, здесь —
--    последний месяц данных) и люди без подразделения уровня 4 (там — строка с пустым ключом).
SELECT mngt_unit_rk, any(mngt_unit_nm) AS mngt_unit_nm, any(employee_amt) AS employee_amt, any(employee_profession) AS employee_profession
FROM prod_proteus.lp_tekuchest_unit
WHERE profession_name = 'BI Analyst'
GROUP BY mngt_unit_rk
ORDER BY employee_amt DESC;
