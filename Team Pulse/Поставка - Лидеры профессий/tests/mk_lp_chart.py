# Чарт ЛП (файл 3) = чарт TeamPulse Hub, собранный из исходников Hub той же сборкой (proteus/build.js --single), плюс добавки ЛП
# из папки «исходники чарта ЛП» (21.12): lp.js — таблица по грейдам в «Движении персонала» и подразделения профессии в правой
# колонке вкладок «Структура», «Отток», «Найм»; lp.css — их стили.
# Исходники Hub не меняются: они берутся из git на ревизии HUB_REV и кладутся во временную папку, туда же — lp.js
# (перед app.js) и lp.css (в конец стилей); в копии build.js меняются только путь файла 3, бюджет и шапка.
# Проверки сборки Hub (ES5, option, сжатие) — те же.
#
# 22.12 (владелец: «в поставку ЛП в файл 3 попали изменения по сегментам из поставки Hub — откатить»; AGENTS.md Hub,
# «Контуры поставки»: новое вносится только в Hub, перенос в ЛП — отдельный шаг): исходники Hub чарт ЛП берёт из git
# на ревизии HUB_REV — по состоянию до изменений сегмента (21–22.12, с e469c7d «Сегмент на виду (вариант A)»). Это те же
# исходники, из которых чарт ЛП собран 18.12 (5ccc2ee): файл 3 ЛП тогда байт в байт совпадал с файлом 3 Hub.
# До 22.12 генератор брал исходники из рабочего дерева, и сборка 21.12 (грейды, подразделения) унесла в файл 3 ЛП
# сегмент Hub того же дня: карточка «Ваш сегмент», «Для вашего сегмента», блок набора сегмента в окне настройки.
# Перенос правок Hub в ЛП — отдельный шаг: поднять HUB_REV, пересобрать, прогнать tests/lp_chart_browser.py.
#
#   python3 tests/mk_lp_chart.py            (нужны node, npm и репозиторий с историей: зависимости сборки ставятся во
#                                           временную папку один раз, исходники Hub читаются из git)
import os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
TP = os.path.normpath(os.path.join(ROOT, '..'))
SRC = os.path.join(ROOT, 'исходники чарта ЛП')
F3 = os.path.join(ROOT, '3. Proteus — чарт ЛП Team Pulse.js')
TMP = '/tmp/lp_chart_build'
NM = '/tmp/lp_chart_node_modules'
BUDGET = 700   # КиБ: Hub 690 + добавки ЛП (~4 КиБ)
HUB_REV = '9678078403d2768310da4ab60e95e0e1a27d8a3b'   # e469c7d^: последний коммит до «Сегмент на виду (вариант A)»,
                                                       # исходники чарта Hub — по состоянию на 18.12.2026


def hub_sources(work):
    """исходники Hub на ревизии HUB_REV → папка work («Team Pulse»); состав тот же, что брали из рабочего дерева:
    *.js, styles.css, index.html в корне, screens/ и proteus/ без node_modules и tests"""
    def git(*a):
        return subprocess.run(['git', '-C', TP, *a], check=True, capture_output=True).stdout
    try:
        top = git('rev-parse', '--show-toplevel').decode().strip()
        pre = os.path.relpath(TP, top).replace(os.sep, '/') + '/'
        names = git('ls-tree', '-r', '-z', '--full-name', '--name-only', HUB_REV, '--', ':/' + pre[:-1]).decode('utf-8').split('\0')
    except subprocess.CalledProcessError as e:
        sys.exit('исходники Hub на ревизии ' + HUB_REV[:7] + ' не получены из git (нужен репозиторий TeamPulse с историей): '
                 + e.stderr.decode('utf-8', 'replace').strip()[:300])
    n = 0
    for name in names:
        r = name[len(pre):] if name.startswith(pre) else ''
        keep = ('/' not in r and (r.endswith('.js') or r in ('styles.css', 'index.html'))) or \
            r.startswith('screens/') or (r.startswith('proteus/') and not r.startswith(('proteus/node_modules/', 'proteus/tests/')))
        if not r or not keep:
            continue
        dst = os.path.join(work, *r.split('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as f:
            f.write(git('show', HUB_REV + ':' + name))
        n += 1
    return n


def main():
    work = os.path.join(TMP, 'Team Pulse')
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(work)
    hub_sources(work)
    shutil.copy(os.path.join(SRC, 'lp.js'), os.path.join(work, 'lp.js'))
    with open(os.path.join(work, 'styles.css'), 'a', encoding='utf-8') as f:
        f.write('\n' + open(os.path.join(SRC, 'lp.css'), encoding='utf-8').read())

    b = os.path.join(work, 'proteus', 'build.js')
    s = open(b, encoding='utf-8').read()
    rep = [
        ("'screens/onepager.js','app.js'];", "'screens/onepager.js','lp.js','app.js'];"),
        ("path.join(dir,'Поставка — TeamPulse Hub','3. Proteus — чарт TeamPulse Hub.js')", repr(F3)),
        ('// TeamPulse Hub — чарт Proteus (тип ECHARTS), пробник. СОБРАН АВТОМАТИЧЕСКИ:',
         '// Team Pulse · Лидеры профессий — чарт Proteus (тип ECHARTS). СОБРАН АВТОМАТИЧЕСКИ tests/mk_lp_chart.py:\n'
         '// исходники TeamPulse Hub + «исходники чарта ЛП» (lp.js, lp.css). Датасет — файл 2 ЛП.\n'
         '// Исходники Hub — по состоянию на 18.12.2026, до изменений сегмента 21–22.12 (ревизия 9678078).'),
    ]
    for a, c in rep:
        if s.count(a) != 1:
            sys.exit('в proteus/build.js Hub не найдено: ' + a[:70] + ' — проверить вручную')
        s = s.replace(a, c)
    s, n = re.subn(r'const BUDGET_KIB = \d+;', 'const BUDGET_KIB = %d;' % BUDGET, s)
    if n != 1:
        sys.exit('в proteus/build.js не найден BUDGET_KIB')
    open(b, 'w', encoding='utf-8').write(s)

    pj = os.path.join(work, 'proteus')
    if not os.path.isdir(os.path.join(NM, 'node_modules')):
        os.makedirs(NM, exist_ok=True)
        shutil.copy(os.path.join(pj, 'package.json'), NM)
        subprocess.run(['npm', 'install', '--no-audit', '--no-fund', '--silent'], cwd=NM, check=True)
    os.symlink(os.path.join(NM, 'node_modules'), os.path.join(pj, 'node_modules'))
    r = subprocess.run(['node', 'build.js', '--single'], cwd=pj)
    if r.returncode:
        sys.exit('сборка не прошла')
    print(F3, os.path.getsize(F3) // 1024, 'КиБ')


if __name__ == '__main__':
    main()
