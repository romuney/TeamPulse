{#- ============================================================================
    Датасет чарта «Team Pulse · Лидеры профессий» на таблице ноутбука «ЛП — ноут Team Pulse.yaml».
    Источник: prod_proteus.lp_teampulse (строки m / f / h / meta), доступ — prod_proteus.access_to_digest_lp
    (ноутбук «RLS и ссылки ЛП»): логин видит только свои профессии.

    Ответ — одна строка на профессию: поле j — строки таблицы через перевод строки, поля через табуляцию
    (20 полей, порядок — как в SELECT ниже). Так ответ не упирается в LIMIT 50000 обёртки Proteus даже у логинов
    со всеми профессиями. Строка с пустой профессией — meta: месяц отчёта и дата сборки.
    Измерения чарта: profession_name, n_rows, j. Метрики: нет. Лимит строк: 10000.
    Запрос начинается с SELECT (SQL Lab); логин — в одной строке внутри {{ }} (ключ кэша), кавычка → '', слэш → \\.
-#}
SELECT
    t.profession_name                                     AS profession_name,
    toUInt64(count())                                     AS n_rows,
    arrayStringConcat(groupArray(concat(
        t.kind, '\t', toString(t.month_dt), '\t',
        toString(t.grade), '\t', toString(t.seniority), '\t',
        toString(t.paint_cd), '\t', toString(t.it_cd), '\t', toString(t.staff_cd), '\t', toString(t.act_cd), '\t',
        replaceRegexpAll(toString(t.cat1), '[\t\n\r]', ' '), '\t',
        replaceRegexpAll(toString(t.cat2), '[\t\n\r]', ' '), '\t',
        toString(t.hc), '\t', toString(t.hire), '\t', toString(t.tin_prof), '\t', toString(t.tin_act), '\t',
        toString(t.fire), '\t', toString(t.tout_prof), '\t', toString(t.tout_act), '\t',
        toString(t.gin), '\t', toString(t.gout), '\t', toString(t.cnt)
    )), '\n')                                             AS j
FROM prod_proteus.lp_teampulse AS t
WHERE t.kind IN ('m', 'f', 'h')
  AND t.profession_name IN (
        SELECT profession_name
        FROM prod_proteus.access_to_digest_lp
        WHERE lowerUTF8(trimBoth(toString(login))) = lowerUTF8('{{ (current_username() or '')|string|trim|replace("\\", "\\\\")|replace("'", "''") }}')
  )
GROUP BY t.profession_name

UNION ALL

SELECT
    ''                                                    AS profession_name,
    toUInt64(0)                                           AS n_rows,
    concat('meta\t', toString(max(t.month_dt)), '\t', toString(any(t.cat1))) AS j
FROM prod_proteus.lp_teampulse AS t
WHERE t.kind = 'meta'
