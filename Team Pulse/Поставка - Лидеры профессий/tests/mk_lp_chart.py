# Чарт ЛП (файл 3) = чарт TeamPulse Hub, собранный из исходников Hub той же сборкой (proteus/build.js --single), плюс добавки ЛП
# из папки «исходники чарта ЛП» (21.12): lp.js — таблица по грейдам в «Движении персонала» и подразделения профессии в правой
# колонке вкладок «Структура», «Отток», «Найм»; lp.css — их стили.
# Исходники Hub не меняются: они копируются во временную папку, туда же — lp.js (перед app.js) и lp.css (в конец стилей);
# в копии build.js меняются только путь файла 3, бюджет и шапка. Проверки сборки Hub (ES5, option, сжатие) — те же.
#
#   python3 tests/mk_lp_chart.py            (нужны node и npm: зависимости сборки ставятся во временную папку один раз)
import os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
TP = os.path.normpath(os.path.join(ROOT, '..'))
SRC = os.path.join(ROOT, 'исходники чарта ЛП')
F3 = os.path.join(ROOT, '3. Proteus — чарт ЛП Team Pulse.js')
TMP = '/tmp/lp_chart_build'
NM = '/tmp/lp_chart_node_modules'
BUDGET = 700   # КиБ: Hub 690 + добавки ЛП (~4 КиБ)


def main():
    work = os.path.join(TMP, 'Team Pulse')
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(work)
    for n in os.listdir(TP):
        p = os.path.join(TP, n)
        if n.endswith('.js') or n in ('styles.css', 'index.html'):
            shutil.copy(p, work)
    shutil.copytree(os.path.join(TP, 'screens'), os.path.join(work, 'screens'))
    shutil.copytree(os.path.join(TP, 'proteus'), os.path.join(work, 'proteus'),
                    ignore=shutil.ignore_patterns('node_modules', 'tests'))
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
         '// исходники TeamPulse Hub + «исходники чарта ЛП» (lp.js, lp.css). Датасет — файл 2 ЛП.'),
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
