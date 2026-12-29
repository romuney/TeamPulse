# Датасеты поставки «по частям» (файлы 2.0–2.4) из датасета единой поставки (файл 2).
#
#   python3 "Team Pulse/Поставка — TeamPulse Hub (по частям)/build-sql.py"           # записать 2.0–2.4
#   python3 "Team Pulse/Поставка — TeamPulse Hub (по частям)/build-sql.py" --check   # файлы совпадают со сборкой
#
# 29.12.2026 (владелец: «Теперь на прод переносим недельный мониторинг и сегменты»): в поставку по частям переносится
# и недельный мониторинг (ветка mw), и сегмент руководителя (meta.seg) — из файла 2 больше ничего не вырезается.
# История: 10.12 — годовое ревью перенесено, недели и сегмент остались в единой; 23.12 — недели перенесены и в тот же
# день откатаны по решению владельца (0221dca / 1c11056).
# Куда что едет: сегмент — в meta строку части core (отчёт впервые собирается только когда пришёл core, поэтому набор
# метрик сегмента известен уже к первому показу); недельные строки mw — в часть aux (в файле 2 ветка лежит внутри
# блока {% if P_AUX %}); все вкладки и раньше ждали aux (база похожих), так что «Месяц | Неделя» включается вместе
# с недельными данными.
# 10.12: ветка ревью в people — без своего ревью зашедшего (RV_OLD → RV_NEW). Поэтому части собираются
# не stand/mk_split.py (он копирует файл 2 целиком), а здесь: в тексте файла 2 меняются ровно две вещи — комментарий
# ветки ревью и сама ветка ревью, остальное — как в mk_split.py, отличается одна строка {% set PART = '…' %}.
# Метки проверяются, а не ищутся наугад: нет метки или их несколько — скрипт падает, а не пишет датасет.
# CSS борда (4) и JSON областей (5) этот скрипт не трогает.
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'Поставка — TeamPulse Hub', '2. Proteus — датасет TeamPulse Hub.sql')
SET_ALL = "{% set PART = 'all' %}"
HEAD_END = '============================================================================ -#}\n'
PARTS = [('dict', '2.0. Proteus — датасет dict (главный чарт).sql', 'главный чарт: справочник узлов, от фильтров не зависит'),
         ('core', '2.1. Proteus — датасет core (загрузчик 1).sql', 'загрузчик 1: meta с сегментом руководителя, ряды узлов ответа, строка HQ — первый экран'),
         ('people', '2.2. Proteus — датасет people (загрузчик 2).sql', 'загрузчик 2: разрезы людей, профили и годовое ревью'),
         ('flow', '2.3. Proteus — датасет flow (загрузчик 3).sql', 'загрузчик 3: разрезы переводов, водопада и вакансий'),
         ('aux', '2.4. Proteus — датасет aux (загрузчик 4).sql', 'загрузчик 4: AI-инструменты, база похожих подразделений и недельный мониторинг (ветка mw)')]

# (что, начало, конец) — кусок от начала до конца включительно; оба встречаются в файле 2 ровно один раз.
# С 29.12 куски не вырезаются, а проверяются: метки обязаны остаться в единственном экземпляре и на своём месте —
# иначе недели или сегмент уедут не в ту часть или пропадут
MW = ('недельный мониторинг (ветка mw)',
      "      {% if P_AUX %}{{ ua(U1) }}\n      {#- 26.11: мониторинг по неделям",
      "      WHERE a7[1] > 0/*>mw*/\n      {% endif %}\n")
SEG = ('сегмент руководителя (meta.seg)',
       "             {#- 07.12 (описание владельца, ноутбук 04.12): сегмент руководителя",
       """LIMIT 1)), '{"u":"","s":"","sd":"","m":""}'),\n""")


def piece(s, what, a, b):
    assert s.count(a) == 1, 'файл 2: метка начала «' + what + '» не найдена или не одна'
    i = s.index(a)
    assert s.count(b, i) == 1 and s.count(b) == 1, 'файл 2: метка конца «' + what + '» не найдена или не одна'
    return s[i:s.index(b, i) + len(b)], i


def check_mw(s):
    """ветка mw на месте — одна, с теми же метками начала и конца, внутри блока aux ({% if P_AUX %} … {% endif %})"""
    what, a, b = MW
    p, i = piece(s, what, a, b)
    assert p.count('/*mw<*/') == 1 and p.count("'mw' AS k3") == 1 and p.count('teampulse_hub_series_week') >= 2, \
        'файл 2: ветка mw изменилась — проверь, что недели по-прежнему едут в aux'
    assert p.startswith("      {% if P_AUX %}") and p.rstrip('\n').endswith('{% endif %}'), \
        'файл 2: ветка mw больше не внутри блока aux ({% if P_AUX %} … {% endif %})'
    return p


def check_seg(s):
    """сегмент на месте — один, в meta строке (CTE mj), а она — в части core"""
    what, a, b = SEG
    p, i = piece(s, what, a, b)
    assert p.count("',\"seg\":'") == 1 and p.count("'{\"u\":'") == 1 and p.count('toString(head_login)') == 1, \
        'файл 2: блок сегмента изменился — проверь, что meta.seg по-прежнему собирается в meta строке'
    head = s[:i]
    k = head.rindex('  mj AS (')
    # перед CTE mj — открывающая скобка части core; между нею и блоком сегмента нет закрывающей строки блока
    # (строка «{% endif %}» с отступом не больше двух пробелов; endif внутри кавычек JSON — не считается)
    assert s[:k].endswith('  {% if P_CORE %}\n') and not re.search(r'\n {0,2}\{% endif %\}', s[k:i]), \
        'файл 2: meta строка (mj) больше не в части core — проверь, куда едет сегмент'
    return p


RV_OLD = """      SELECT ifNull(node_rk, '') AS u3, ifNull(mx_key, '') AS k3, ifNull(mx_val, '') AS v3,
             sum(toFloat64(ifNull(mx_n, 0))) AS n4
      FROM prod_proteus.teampulse_hub_review_test
      WHERE node_rk IN {{ PK }} AND mx_key != 'rvmeta' AND {{ cond() }}
      GROUP BY node_rk, mx_key, mx_val
      HAVING n4 > 0
"""
RV_NEW = """      {#- 10.12 (владелец): своё ревью зашедшему не показываем — вычитаем его вклад (свой логин) во всех узлах -#}
      SELECT u5 AS u3, k5 AS k3, v5 AS v3, sum(n5) AS n4
      FROM (
        SELECT ifNull(node_rk, '') AS u5, ifNull(mx_key, '') AS k5, ifNull(mx_val, '') AS v5,
               toFloat64(ifNull(mx_n, 0)) AS n5
        FROM prod_proteus.teampulse_hub_review_test
        WHERE node_rk IN {{ PK }} AND mx_key != 'rvmeta' AND {{ cond() }}
        UNION ALL
        SELECT ifNull(node_rk, '') AS u5, ifNull(mx_key, '') AS k5, ifNull(mx_val, '') AS v5,
               -toFloat64(ifNull(mx_n, 0)) AS n5
        FROM prod_proteus.teampulse_hub_review_self
        WHERE lowerUTF8(trimBoth(ifNull(toString(login), ''))) = {{ me() }} AND {{ me() }} != '' AND {{ cond() }}
      ) AS rvs
      GROUP BY u5, k5, v5
      HAVING n4 > 0
"""


def datasets():
    s = open(SRC, encoding='utf-8').read()
    assert s.count(SET_ALL) == 1, 'в файле 2 нет строки PART'
    assert s.startswith('{#- ====') and s.count(HEAD_END) == 1, 'шапка файла 2 не найдена'
    body = s[s.index(HEAD_END) + len(HEAD_END):]
    check_mw(body)
    check_seg(body)
    note = '{# Годовое ревью — в обеих поставках (в «по частям» — с 10.12, из этой же таблицы ноутбука); общая production mix не расширяется. #}'
    assert body.count(note) == 1, 'файл 2: комментарий ветки ревью не найден'
    body = body.replace(note, '{# Годовое ревью (10.12 перенесено и в поставку «по частям»): своя таблица ноутбука, общая mix не расширяется. #}')
    # 10.12 (владелец): зашедший не видит своё ревью — из витрины вычитаются строки его логина
    # (teampulse_hub_review_self, ноутбук «hub · ревью»); me() — логин, глазами которого считается отчёт.
    assert body.count(RV_OLD) == 1, 'файл 2: ветка ревью в people изменилась — обнови RV_OLD/RV_NEW'
    body = body.replace(RV_OLD, RV_NEW)
    assert body.count("/*mw<*/SELECT u7 AS u3, 'mw' AS k3") == 1, 'в датасете нет недельного мониторинга (ветка mw)'
    assert body.count("',\"seg\":'") == 1, 'в датасете нет сегмента руководителя (meta.seg)'
    assert 'teampulse_hub_review_test' in body and '"rv"' in body, 'в датасете нет годового ревью'
    out = {}
    for p, name, what in PARTS:
        head = ("{#- TeamPulse Hub, дашборд «по частям». ЧАСТЬ " + p + " — " + what + ".\n"
                "    Собрано build-sql.py (папка поставки «по частям») из датасета единой поставки (файл 2): тот же текст,\n"
                "    часть задаёт строка {% set PART = '" + p + "' %}. Сегмент руководителя (meta.seg) едет в meta строке части core,\n"
                "    недельный мониторинг (ветка mw) читает только часть aux.\n"
                "    Руками не править: правка — в файл 2, затем скрипт. Описание строк и колонок ответа — в шапке файла 2.\n"
                "    Колонки: role, id, pid, lvl, nm, kids, j, ms, mx. Первая строка части — role = 'part'. -#}\n")
        out[name] = head + body.replace(SET_ALL, "{% set PART = '" + p + "' %}")
    return out


def main():
    files = datasets()
    if '--check' in sys.argv[1:]:
        bad = [n for n, t in files.items()
               if not os.path.exists(os.path.join(HERE, n)) or open(os.path.join(HERE, n), encoding='utf-8').read() != t]
        print('датасеты «по частям»: ' + ('УСТАРЕЛИ: ' + ', '.join(bad) if bad else 'совпадают с файлом 2'))
        sys.exit(1 if bad else 0)
    for n, t in files.items():
        open(os.path.join(HERE, n), 'w', encoding='utf-8').write(t)
    print('записано: ' + ', '.join(files))


if __name__ == '__main__':
    main()
