# Датасеты поставки «по частям» (файлы 2.0–2.4) из датасета единой поставки (файл 2).
#
#   python3 "Team Pulse/Поставка — TeamPulse Hub (по частям)/build-sql.py"           # записать 2.0–2.4
#   python3 "Team Pulse/Поставка — TeamPulse Hub (по частям)/build-sql.py" --check   # файлы совпадают со сборкой
#
# 10.12.2026 (владелец): в поставку по частям переносится годовое ревью; недельный мониторинг (ветка mw)
# и метрики сегмента руководителя (meta.seg) остаются только в единой поставке.
# 23.12.2026 (владелец: «данные по неделям сейчас считаются, но не выводятся — перенести изменения, касающиеся
# отображения, это файлы 2 и 3; сегменты пока остаются на тестовой поставке»): недельный мониторинг переносится —
# ветка mw больше не вырезается и едет в части aux (в файле 2 она внутри блока {% if P_AUX %}); rendered SQL остальных
# четырёх частей не меняется. Сегмент руководителя (meta.seg) по-прежнему только в единой поставке.
# 10.12: ветка ревью в people — без своего ревью зашедшего (RV_OLD → RV_NEW). Поэтому части собираются
# не stand/mk_split.py (он копирует файл 2 целиком), а здесь: из файла 2 вырезается ровно один кусок,
# остальное — как в mk_split.py, отличается одна строка {% set PART = '…' %}. Вырезка — по точным меткам:
# нет метки или их несколько — скрипт падает, а не пишет датасет наугад.
# CSS борда (4) и JSON областей (5) этот скрипт не трогает.
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'Поставка — TeamPulse Hub', '2. Proteus — датасет TeamPulse Hub.sql')
SET_ALL = "{% set PART = 'all' %}"
HEAD_END = '============================================================================ -#}\n'
PARTS = [('dict', '2.0. Proteus — датасет dict (главный чарт).sql', 'главный чарт: справочник узлов, от фильтров не зависит'),
         ('core', '2.1. Proteus — датасет core (загрузчик 1).sql', 'загрузчик 1: meta, ряды узлов ответа, строка HQ — первый экран'),
         ('people', '2.2. Proteus — датасет people (загрузчик 2).sql', 'загрузчик 2: разрезы людей, профили и годовое ревью'),
         ('flow', '2.3. Proteus — датасет flow (загрузчик 3).sql', 'загрузчик 3: разрезы переводов, водопада и вакансий'),
         ('aux', '2.4. Proteus — датасет aux (загрузчик 4).sql', 'загрузчик 4: AI-инструменты, база похожих подразделений и недельный мониторинг (ветка mw)')]

# (что, начало, конец) — кусок от начала до конца включительно; оба встречаются в файле 2 ровно один раз
CUTS = [
    ('сегмент руководителя (meta.seg)',
     "             {#- 07.12 (описание владельца, ноутбук 04.12): сегмент руководителя",
     """LIMIT 1)), '{"u":"","s":"","sd":"","m":""}'),\n"""),
]

# 23.12: недельный мониторинг (ветка mw) переносится — кусок не вырезается, но метки обязаны остаться в единственном
# экземпляре и внутри блока aux ({% if P_AUX %} … {% endif %}): иначе недели уедут не в ту часть или пропадут
MW = ('недельный мониторинг (ветка mw)',
      "      {% if P_AUX %}{{ ua(U1) }}\n      {#- 26.11: мониторинг по неделям",
      "      WHERE a7[1] > 0/*>mw*/\n      {% endif %}\n")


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


def cut(s, what, a, b):
    assert s.count(a) == 1, 'файл 2: метка начала «' + what + '» не найдена или не одна'
    i = s.index(a)
    assert s.count(b, i) == 1 and s.count(b) == 1, 'файл 2: метка конца «' + what + '» не найдена или не одна'
    j = s.index(b, i) + len(b)
    return s[:i] + s[j:]


def check_mw(s):
    """23.12: ветка mw на месте — одна, с теми же метками начала и конца (кусок, что вырезался до 23.12)"""
    what, a, b = MW
    assert s.count(a) == 1, 'файл 2: метка начала «' + what + '» не найдена или не одна'
    i = s.index(a)
    assert s.count(b, i) == 1 and s.count(b) == 1, 'файл 2: метка конца «' + what + '» не найдена или не одна'
    piece = s[i:s.index(b, i) + len(b)]
    assert piece.count('/*mw<*/') == 1 and piece.count("'mw' AS k3") == 1 and piece.count('teampulse_hub_series_week') >= 2, \
        'файл 2: ветка mw изменилась — проверь, что недели по-прежнему едут в aux'
    return piece


def datasets():
    s = open(SRC, encoding='utf-8').read()
    assert s.count(SET_ALL) == 1, 'в файле 2 нет строки PART'
    assert s.startswith('{#- ====') and s.count(HEAD_END) == 1, 'шапка файла 2 не найдена'
    body = s[s.index(HEAD_END) + len(HEAD_END):]
    for what, a, b in CUTS:
        body = cut(body, what, a, b)
    check_mw(body)
    note = '{# Годовое ревью только единого тестового контура; production mix не расширяется. #}'
    assert body.count(note) == 1, 'файл 2: комментарий ветки ревью не найден'
    body = body.replace(note, '{# Годовое ревью (10.12 перенесено и в поставку «по частям»): своя таблица ноутбука, общая mix не расширяется. #}')
    # 10.12 (владелец): зашедший не видит своё ревью — из витрины вычитаются строки его логина
    # (teampulse_hub_review_self, ноутбук «hub · ревью»); me() — логин, глазами которого считается отчёт.
    assert body.count(RV_OLD) == 1, 'файл 2: ветка ревью в people изменилась — обнови RV_OLD/RV_NEW'
    body = body.replace(RV_OLD, RV_NEW)
    for t in ("'seg'", '"seg"'):
        assert t not in body, 'после вырезки в датасете осталось ' + t
    assert 'teampulse_hub_review_test' in body and '"rv"' in body, 'в датасете нет годового ревью'
    assert body.count("/*mw<*/SELECT u7 AS u3, 'mw' AS k3") == 1, 'в датасете нет недельного мониторинга (ветка mw)'
    out = {}
    for p, name, what in PARTS:
        head = ("{#- TeamPulse Hub, дашборд «по частям». ЧАСТЬ " + p + " — " + what + ".\n"
                "    Собрано build-sql.py (папка поставки «по частям») из датасета единой поставки (файл 2): тот же текст без\n"
                "    сегмента руководителя (meta.seg); недельный мониторинг (ветка mw) читает только часть aux; часть задаёт строка {% set PART = '" + p + "' %}.\n"
                "    Руками не править: правка — в файле 2, затем скрипт. Описание строк и колонок ответа — в шапке файла 2.\n"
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
