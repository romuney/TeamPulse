# Датасет и чарт ЛП = датасет и чарт TeamPulse Hub (единая поставка) на таблицах ноутбука ЛП:
#   файл 2 — «2. Proteus — датасет TeamPulse Hub.sql»: teampulse_hub_* → teampulse_lp_*; сегмент — общий для всех логинов
#            («Лидеры профессий»: при входе видны блоки структуры, движения, оттока и найма — механизм «Настрой свой
#            дашборд» Hub, остальное включается там же). В Hub сегмент — по логину руководителя юнита, у профессий
#            руководителей нет;
#   файл 3 — собирает tests/mk_lp_chart.py (исходники Hub + добавки ЛП, 21.12); до 21.12 — копия чарта Hub.
#
#   python3 tests/mk_lp_dataset.py
import os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
HUB = os.path.normpath(os.path.join(ROOT, '..', 'Поставка — TeamPulse Hub'))
F2_IN, F3_IN = os.path.join(HUB, '2. Proteus — датасет TeamPulse Hub.sql'), os.path.join(HUB, '3. Proteus — чарт TeamPulse Hub.js')
F2, F3 = os.path.join(ROOT, '2. Proteus — датасет ЛП Team Pulse.sql'), os.path.join(ROOT, '3. Proteus — чарт ЛП Team Pulse.js')

SEG_M = ','.join(['hc_active', 'hc_total', 'hire', 'attrition', 'transfer_in', 'transfer_net', 'transfer_out', 'net_ytd',
                  'turnover_m', 'turnover_y', 'regret', 'nonregret',
                  'vac_open', 'vac_closed', 'time_to_fill', 'hire_plan', 'junior_share', 'internal_share'])
# 21.12: sd2 / mr — описания сегмента руководителя (ноутбук Hub от 21.12); у профессий руководителей нет — пустые строки,
# форма ответа та же, что у Hub, чтобы чарт читал оба одинаково
SEG = ('\'{"u":"","s":"lp","sd":"Лидеры профессий: численность, движение, отток и найм по профессии",'
       '"m":"' + SEG_M + '","sd2":"","mr":""}\'')
# конец блока сегмента в файле 2 Hub — запасной ответ «нет сегмента»; та же форма, что meta.seg Hub (21.12 — с sd2 / mr)
SEG_END = "'{\"u\":\"\",\"s\":\"\",\"sd\":\"\",\"m\":\"\",\"sd2\":\"\",\"mr\":\"\"}')"


# Code 36 «Invalid local IN function name globalIn» на бою (18.12): новый анализатор ClickHouse при distributed_product_mode =
# global (или prefer_global_in_and_join) переписывает IN, справа от которого распределённые таблицы, в globalIn — и падает,
# если таблица там встречается дважды (UNION в AUQ, src/Storages/buildQueryTreeForShard.cpp; в свежих версиях исправлено).
# Таблицы teampulse_lp_* — новые, выгрузка создала их распределёнными. IN по подзапросу к таблицам заменён на has(массив
# из скалярного подзапроса, значение): тот же отбор, массив считается один раз, переписывать серверу нечего.
# IN по спискам из переменных (arrayJoin(cxpk)) таблиц не читают — не трогаем.
FIX = [
    ("""{%- set AUQ = "(SELECT ifNull(toString(unit_rk), '') FROM prod_proteus.teampulse_lp_access WHERE lowerUTF8(trimBoth(ifNull(toString(login), ''))) = " ~ me() ~ " AND " ~ me() ~ " != '' UNION ALL SELECT ifNull(unit_rk, '') FROM prod_proteus.teampulse_lp_unit WHERE lowerUTF8(trimBoth(ifNull(toString(head_login), ''))) = " ~ me() ~ " AND " ~ me() ~ " != '')" %}""",
     """{%- set AUQ = "(SELECT groupArray(au) FROM (SELECT ifNull(toString(unit_rk), '') AS au FROM prod_proteus.teampulse_lp_access WHERE lowerUTF8(trimBoth(ifNull(toString(login), ''))) = " ~ me() ~ " AND " ~ me() ~ " != '' UNION ALL SELECT ifNull(unit_rk, '') AS au FROM prod_proteus.teampulse_lp_unit WHERE lowerUTF8(trimBoth(ifNull(toString(head_login), ''))) = " ~ me() ~ " AND " ~ me() ~ " != ''))" %}"""),
    ("""{%- set UX = "(SELECT arrayJoin(splitByChar('|', ifNull(path_rk, ''))) FROM prod_proteus.teampulse_lp_unit WHERE ifNull(kids_cnt, 0) = 0 AND ifNull(unit_rk, '') IN (SELECT lf FROM (SELECT ifNull(unit_rk, '') AS lf, splitByChar('|', ifNull(path_rk, '')) AS lph FROM prod_proteus.teampulse_lp_unit WHERE ifNull(kids_cnt, 0) = 0) ARRAY JOIN lph AS la GROUP BY lf HAVING max(la IN " ~ AUQ ~ ") = 0))" %}""",
     """{%- set UX = "(SELECT groupArray(ux) FROM (SELECT arrayJoin(splitByChar('|', ifNull(path_rk, ''))) AS ux FROM prod_proteus.teampulse_lp_unit WHERE ifNull(kids_cnt, 0) = 0 AND has((SELECT groupArray(lf) FROM (SELECT lf FROM (SELECT ifNull(unit_rk, '') AS lf, splitByChar('|', ifNull(path_rk, '')) AS lph FROM prod_proteus.teampulse_lp_unit WHERE ifNull(kids_cnt, 0) = 0) ARRAY JOIN lph AS la GROUP BY lf HAVING max(has(" ~ AUQ ~ ", la)) = 0)), ifNull(unit_rk, ''))))" %}"""),
    ("t.id NOT IN {{ UX }} AND (t.pr = '' OR t.pr IN {{ UX }})", "NOT has({{ UX }}, t.id) AND (t.pr = '' OR has({{ UX }}, t.pr))"),
    ("pu NOT IN (SELECT xu FROM plin)", "NOT has((SELECT groupArray(xu) FROM plin), pu)"),
    ("node_rk IN (SELECT id FROM st2 WHERE pid = cxs)", "has((SELECT groupArray(id) FROM st2 WHERE pid = cxs), node_rk)"),
]


# 21.12, задание «грейды в движении и подразделения профессии»:
#   ou  — численность по подразделению оргструктуры (ноутбук, «hub · 4 разрезы»): как календарь dw / do — только у выбранного
#         юнита и строк его таблицы (у компании списки подразделений всех профессий не нужны);
#   fgm — движение по грейдам: замкнутый водопад ноутбука teampulse_lp_flgr (строка «грейд|сеньорность»), 13 последних
#         месяцев: окно водопада «Движения персонала» (12 месяцев отчёта — как скользящий год дашборда ЛП). Одна строка на грейд «*грейд|сеньорность|ГГГГ|события»,
#         событие «вид ММ:число», вид — цифра: 0 начало, 1 найм, 2 отток, 3 / 4 в профессию / из (chg_unit), 5 / 6 в грейд /
#         из (смена грейда внутри профессии), 7 / 8 в / из по смене типа численности или среза фильтров (другая сторона —
#         вне выбранных фильтров, правило переводов водопада FLW), 9 конец. Найм — найм строк водопада (при выбранном типе
#         численности — найм DD hire_cnt, при «Вся» — найм в компанию hco_cnt), чтобы строка сходилась.
OU_FIX = [
    ("AND (ifNull(mx_key, '') NOT IN ('es', 'en', 'ocm', 'ocdm', 'dw', 'do') OR node_rk = cxs",
     "AND (ifNull(mx_key, '') NOT IN ('es', 'en', 'ocm', 'ocdm', 'dw', 'do', 'ou') OR node_rk = cxs"),
    ("OR (ifNull(mx_key, '') IN ('dw', 'do') AND has((SELECT groupArray(id) FROM st2 WHERE pid = cxs), node_rk)))",
     "OR (ifNull(mx_key, '') IN ('dw', 'do', 'ou') AND has((SELECT groupArray(id) FROM st2 WHERE pid = cxs), node_rk)))"),
]
FGM_ANCHOR = "      GROUP BY u3, spx, yr\n      {% endif %}\n"
FGM = """      {% if P_FLOW %}{{ ua(U1) }}
      {#- ЛП, 21.12: движение по грейдам — замкнутый водопад teampulse_lp_flgr (строка «грейд|сеньорность»), 13 последних месяцев
          (окно водопада «Движения персонала» — 12 месяцев отчёта, как в дашборде ЛП; чарт берёт начало первого месяца окна,
          события окна и конец последнего месяца): «*грейд|сеньорность|ГГГГ|вид ММ:число,…», вид — цифра (0 начало, 1 найм, 2 отток, 3 / 4 в профессию / из,
          5 / 6 в грейд / из, 7 / 8 смена типа численности или среза фильтров, 9 конец). Начало + найм − отток + 3 + 5 + 7 −
          4 − 6 − 8 = конец по каждой строке #}
      {#- смена грейда: chg_sp = 1 и другая сторона перехода в выбранных фильтрах или пустая (найм в одном грейде, к концу
          месяца — в другом); иначе смена грейда вместе со сменой типа численности или среза — «в / из активной», как у
          водопада юнита (FLW) #}
      {% set GOK = '(' ~ fchg('chg_sp', 0) ~ " = 1 AND (" ~ OTHIN ~ " OR concat(ifNull(toString(oth_act_cd), ''), ifNull(toString(oth_paint_cd), ''), ifNull(toString(oth_it_cd), ''), ifNull(toString(oth_staff_cd), '')) = ''))" %}
      SELECT u3, 'fgm' AS k3, concat('*', spx, '|', yr, '|', arrayStringConcat(arraySort(groupArray(ev)), ',')) AS v3, toFloat64(1) AS n4
      FROM
      (
      SELECT ifNull(node_rk, '') AS u3, spx, yr, concat(toString(kv.1), mo, ':', toString(round(sum(kv.2), 1))) AS ev
      FROM
      (
        SELECT node_rk, ifNull(sp_cd, '-') AS spx, formatDateTime(report_month, '%Y') AS yr, formatDateTime(report_month, '%m') AS mo,
               [toFloat64(beg_cnt), toFloat64({{ 'hire_cnt' if act_on else 'hco_cnt' }}), toFloat64(fire_cnt),
                toFloat64(tin_cnt) * toFloat64({{ fchg('chg_unit', 1) }} = 1), toFloat64(tout_cnt) * toFloat64({{ fchg('chg_unit', 1) }} = 1),
                toFloat64(tin_cnt) * toFloat64({{ fchg('chg_unit', 1) }} = 0 AND {{ GOK }}),
                toFloat64(tout_cnt) * toFloat64({{ fchg('chg_unit', 1) }} = 0 AND {{ GOK }}),
                toFloat64(tin_cnt) * toFloat64({{ fchg('chg_unit', 1) }} = 0 AND NOT {{ GOK }} AND NOT {{ OTHIN }}),
                toFloat64(tout_cnt) * toFloat64({{ fchg('chg_unit', 1) }} = 0 AND NOT {{ GOK }} AND NOT {{ OTHIN }}),
                toFloat64(fin_cnt)] AS vv
        FROM prod_proteus.teampulse_lp_flgr
        WHERE node_rk IN {{ PK }} AND {{ GRID }} AND report_month >= addMonths(cxlm, -12)
          AND {{ cond() }} AND ifNull(sp_cd, '-') <> '-'
      )
      ARRAY JOIN arrayZip([0, 1, 2, 3, 4, 5, 6, 7, 8, 9], vv) AS kv
      GROUP BY u3, spx, yr, mo, kv.1
      HAVING sum(kv.2) > 0
      )
      GROUP BY u3, spx, yr
      {% endif %}
"""


def main():
    s = open(F2_IN, encoding='utf-8').read()
    s = s.replace('teampulse_hub', 'teampulse_lp')
    a = s.find("',\"seg\":', ifNull((SELECT")
    b = s.find(SEG_END, a)
    if a < 0 or b < 0:
        sys.exit('в файле 2 Hub не найден блок сегмента — проверить вручную')
    b += len(SEG_END)
    s = s[:a] + "',\"seg\":', " + SEG + s[b:]
    for old, new in FIX:
        if old not in s:
            sys.exit('в файле 2 Hub не найден фрагмент для замены IN — проверить вручную: ' + old[:80])
        s = s.replace(old, new)
    for old, new in OU_FIX:
        if s.count(old) != 1:
            sys.exit('в файле 2 Hub не найден фрагмент для разреза ou — проверить вручную: ' + old[:80])
        s = s.replace(old, new)
    if s.count(FGM_ANCHOR) != 1:
        sys.exit('в файле 2 Hub не найден конец ветки fsm — движение по грейдам некуда вставить')
    s = s.replace(FGM_ANCHOR, FGM_ANCHOR + FGM)
    head = ('{#- Team Pulse · Лидеры профессий — датасет. Собран tests/mk_lp_dataset.py из датасета TeamPulse Hub (единая поставка):\n'
            '    таблицы prod_proteus.teampulse_lp_* (ноутбук «1. Helicopter — ноут ЛП Team Pulse.yaml»); сегмент — общий\n'
            '    «Лидеры профессий» для всех логинов; IN по подзапросам к таблицам — через has() (ошибка globalIn на бою, 18.12).\n'
            '    ЛП, 21.12: разрез ou (подразделения профессии) и ветка fgm (движение по грейдам, teampulse_lp_flgr).\n'
            '    Остальное — как в Hub; правки логики — в Hub и пересборка. -#}\n')
    open(F2, 'w', encoding='utf-8').write(head + s)
    left = len(re.findall('teampulse_hub', open(F2, encoding='utf-8').read()))
    print(F2, '— ссылок на таблицы Hub:', left)


if __name__ == '__main__':
    main()
