# Датасет и чарт ЛП = датасет и чарт TeamPulse Hub (единая поставка) на таблицах ноутбука ЛП:
#   файл 2 — «2. Proteus — датасет TeamPulse Hub.sql»: teampulse_hub_* → teampulse_lp_*; сегмент — общий для всех логинов
#            («Лидеры профессий»: при входе видны блоки структуры, движения, оттока и найма — механизм «Настрой свой
#            дашборд» Hub, остальное включается там же). В Hub сегмент — по логину руководителя юнита, у профессий
#            руководителей нет;
#   файл 3 — «3. Proteus — чарт TeamPulse Hub.js» как есть (собран из исходников Hub, руками не правится).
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
SEG = ('\'{"u":"","s":"lp","sd":"Лидеры профессий: численность, движение, отток и найм по профессии",'
       '"m":"' + SEG_M + '"}\'')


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


def main():
    s = open(F2_IN, encoding='utf-8').read()
    s = s.replace('teampulse_hub', 'teampulse_lp')
    a = s.find("',\"seg\":', ifNull((SELECT")
    b = s.find("'{\"u\":\"\",\"s\":\"\",\"sd\":\"\",\"m\":\"\"}')", a)
    if a < 0 or b < 0:
        sys.exit('в файле 2 Hub не найден блок сегмента — проверить вручную')
    b += len("'{\"u\":\"\",\"s\":\"\",\"sd\":\"\",\"m\":\"\"}')")
    s = s[:a] + "',\"seg\":', " + SEG + s[b:]
    for old, new in FIX:
        if old not in s:
            sys.exit('в файле 2 Hub не найден фрагмент для замены IN — проверить вручную: ' + old[:80])
        s = s.replace(old, new)
    head = ('{#- Team Pulse · Лидеры профессий — датасет. Собран tests/mk_lp_dataset.py из датасета TeamPulse Hub (единая поставка):\n'
            '    таблицы prod_proteus.teampulse_lp_* (ноутбук «1. Helicopter — ноут ЛП Team Pulse.yaml»); сегмент — общий\n'
            '    «Лидеры профессий» для всех логинов; IN по подзапросам к таблицам — через has() (ошибка globalIn на бою, 18.12).\n'
            '    Остальное — как в Hub; правки логики — в Hub и пересборка. -#}\n')
    open(F2, 'w', encoding='utf-8').write(head + s)
    shutil.copyfile(F3_IN, F3)
    left = len(re.findall('teampulse_hub', open(F2, encoding='utf-8').read()))
    print(F2, '— ссылок на таблицы Hub:', left)
    print(F3, '— копия чарта Hub,', os.path.getsize(F3) // 1024, 'КиБ')


if __name__ == '__main__':
    main()
