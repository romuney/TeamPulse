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


def main():
    s = open(F2_IN, encoding='utf-8').read()
    s = s.replace('teampulse_hub', 'teampulse_lp')
    a = s.find("',\"seg\":', ifNull((SELECT")
    b = s.find("'{\"u\":\"\",\"s\":\"\",\"sd\":\"\",\"m\":\"\"}')", a)
    if a < 0 or b < 0:
        sys.exit('в файле 2 Hub не найден блок сегмента — проверить вручную')
    b += len("'{\"u\":\"\",\"s\":\"\",\"sd\":\"\",\"m\":\"\"}')")
    s = s[:a] + "',\"seg\":', " + SEG + s[b:]
    head = ('{#- Team Pulse · Лидеры профессий — датасет. Собран tests/mk_lp_dataset.py из датасета TeamPulse Hub (единая поставка):\n'
            '    таблицы prod_proteus.teampulse_lp_* (ноутбук «1. Helicopter — ноут ЛП Team Pulse.yaml»); сегмент — общий\n'
            '    «Лидеры профессий» для всех логинов. Остальное — как в Hub; правки логики — в Hub и пересборка. -#}\n')
    open(F2, 'w', encoding='utf-8').write(head + s)
    shutil.copyfile(F3_IN, F3)
    left = len(re.findall('teampulse_hub', open(F2, encoding='utf-8').read()))
    print(F2, '— ссылок на таблицы Hub:', left)
    print(F3, '— копия чарта Hub,', os.path.getsize(F3) // 1024, 'КиБ')


if __name__ == '__main__':
    main()
