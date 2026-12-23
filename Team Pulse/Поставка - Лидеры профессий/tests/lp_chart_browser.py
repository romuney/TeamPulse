"""22.12: чарт ЛП (файл 3) в браузере — на синтетическом ответе датасета, без PostgreSQL и chdb.
Хост — страница стенда (stand/serve.py: чарт выполняется через new Function, как в Proteus); ответ — фиксатор поставки
«по частям» (tests/fixture_server.py, его же берёт proteus/tests/single_preview.py) с тем, что отличает датасет ЛП:
meta.seg — общий «Лидеры профессий» (файл 2), у выбранного юнита — ветка fgm (движение по грейдам) и разрез ou
(подразделения профессии).

Проверяет состояние файла 3 после отката сегмента (владелец, 22.12: «в файл 3 ЛП попали изменения по сегментам из
поставки Hub»; 23.12: строку шапки про сегмент «убрать»):
  1. изменений сегмента Hub (21–22.12, с e469c7d) в чарте ЛП нет: карточки «Ваш сегмент» в шапке, подписи «Для вашего
     сегмента» и «Ещё N вкладок выключено» в меню, блока набора сегмента и мишеней в окне настройки. Окно настройки —
     как до 21.12: пресет «По вашему сегменту» в общем списке;
  2. строки под заголовком в ЛП нет вовсе — ни элемента #segNote («Твой сегмент определился как …» с подсказкой про
     настройку, lp.js снимает её после prelude.js и до app.js), ни места под ней: пилюли фильтров — последний блок
     шапки, и после перерисовки она не возвращается; названия сегмента при входе на странице нет;
  3. добавки ЛП (21.12) на месте и считают по ответу: «Движение по грейдам» в «Движении персонала» → «Обзор за год»
     (окно — месяцы отчёта, ИТОГО — сумма строк), колонка «Где работают» на «Структуре численности», «Оттоке» и
     «Найме» (Всего — сумма, доля — от общего знаменателя), на других вкладках и подвкладках их нет;
  4. ошибок скрипта нет.

Прогоны 22–23.12 на подсаженных дефектах: файл 3 с сегментом (как до отката) падает на п. 1; файл 3 после отката
сегмента, но со строкой шапки — на п. 2; чарт Hub той же ревизии без добавок ЛП — на п. 2, а без проверок п. 1–2 — на п. 3.
Каждая группа проверок (меню, окно настройки, строка шапки, добавки ЛП) гонялась отдельно и ловит свой дефект сама.

usage: python3 tests/lp_chart_browser.py [файл 3]      (по умолчанию — файл 3 этой папки)
       в песочнице агента: <venv>/python proteus/tests/pw_sandbox.py <этот файл> [файл 3]
"""
import ast, json, os, runpy, shutil, sys, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
TP = ROOT.parent
CHART = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / '3. Proteus — чарт ЛП Team Pulse.js'
chart = CHART.read_text(encoding='utf-8')
dataset = runpy.run_path(str(TP / 'Поставка — TeamPulse Hub (по частям)' / 'tests' / 'fixture_server.py'))['dataset']
tree = ast.parse((TP / 'stand' / 'serve.py').read_text(encoding='utf-8'))
PAGE = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
            and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'PAGE')

# meta.seg датасета ЛП: метрики — набор при входе; название сегмента в ЛП при входе не показывается (строка шапки снята 23.12)
SEG = {'u': '', 's': 'lp', 'sd': 'Лидеры профессий: численность, движение, отток и найм по профессия',
       'm': 'hc_active,hc_total,hire,attrition,transfer_in,transfer_net,transfer_out,net_ytd,turnover_m,turnover_y,regret,'
            'nonregret,vac_open,vac_closed,time_to_fill,hire_plan,junior_share,internal_share'}
# fgm выбранного юнита: «*грейд|сеньорность|год|видММ:число», вид — цифра (0 начало, 1 найм, 2 отток, 3 / 4 в профессию / из,
# 5 / 6 в грейд / из, 7 / 8 в активную / из, 9 конец). Окно чарта — 12 месяцев отчёта (в фиксаторе декабрь 2025 … ноябрь 2026):
# начало — январь 2026 (первый месяц событий, «на конец <WIN_FROM>»), события и конец — январь … ноябрь 2026.
# 2025 год — вне окна: в таблицу не попадает
FGM = ['*13|Middle|2026|001:40,103:3,205:1,507:2,911:44',
       '*15|Senior|2026|001:60,106:4,206:2,607:2,708:3,911:63',
       '*n/a|n/a|2026|001:5,111:1,911:6',
       '*13|Middle|2025|103:100,901:999', '*15|Senior|2025|012:999,112:50']
# ou выбранного юнита: «ключ|название|родитель уровня 3» и человек; пустой ключ — нет подразделения 4-го уровня
OU = ['101|Отдел аналитики|Департамент данных\t30', '102|Отдел разработки|Департамент данных\t50',
      '203|Лаборатория|Департамент данных\t18', '\t5']


def response(mask):
    rows = dataset('all', mask, rich=True)
    for r in rows:
        if r['role'] == 'meta':
            m = json.loads(r['j']); m['seg'] = SEG; r['j'] = json.dumps(m, ensure_ascii=False)
        if r['role'] in ('scope', 'c') and r['id'] == 'R':
            r['mx'] += ''.join('\nfgm\t' + v + '\t1' for v in FGM) + ''.join('\nou\t' + v for v in OU)
    return rows


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(s):
        page = s.path in ('/', '/index.html')
        body = (PAGE if page else chart).encode('utf-8')
        s.send_response(200); s.send_header('Content-Type', 'text/html; charset=utf-8' if page else 'application/javascript; charset=utf-8')
        s.send_header('Content-Length', str(len(body))); s.end_headers(); s.wfile.write(body)

    def do_POST(s):
        mask = json.loads(s.rfile.read(int(s.headers.get('Content-Length') or 0)) or b'[]')
        body = json.dumps(response(mask), ensure_ascii=False).encode('utf-8')
        s.send_response(200); s.send_header('Content-Type', 'application/json; charset=utf-8')
        s.send_header('Content-Length', str(len(body))); s.end_headers(); s.wfile.write(body)


srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'), args=['--no-sandbox'])
        pg = b.new_page(viewport={'width': 1440, 'height': 1000})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://127.0.0.1:%d/' % srv.server_port)
        expect(pg.locator('#btnSetup')).to_be_visible()
        cells = lambda sel: pg.locator(sel + ' tr').evaluate_all('es=>es.map(e=>[...e.children].map(c=>c.textContent.trim()))')
        tab = lambda k: pg.locator('.nav-i[data-tab="%s"]' % k).click()

        # 1. изменений сегмента Hub нет; меню — как до 21.12
        for sel in ('#navBlocksH', '#navOff', '.nav-off', '.seg-ico'):
            assert pg.locator(sel).count() == 0, sel
        body = pg.locator('body').text_content()
        for s in ('Ваш сегмент', 'Изменить набор', 'Для вашего сегмента', 'вкладок выключено', 'вкладка выключена', 'вкладки выключены',
                  'Включить в настройке', 'Набор по вашему сегменту', 'Как подбираем', 'Вернуть набор сегмента', 'Или другой набор',
                  'Почему так?'):
            assert s not in body, s
        assert pg.locator('.nav-h').all_text_contents() == ['Team Pulse', 'Блоки метрик'], pg.locator('.nav-h').all_text_contents()
        pg.locator('#btnSetup').click()
        expect(pg.locator('#setupOvl')).to_be_visible()
        presets = [t.strip() for t in pg.locator('#optPreset .opt').all_text_contents()]
        assert presets == ['По вашему сегменту', 'Всё', 'Текучесть', 'Найм', 'Минимум'], presets      # пресет сегмента — кнопка в общем списке
        for sel in ('#segPick', '#segPick *', '.mp-seg'):
            assert pg.locator(sel).count() == 0, sel
        assert 'Сегмент определяем по юниту' not in pg.locator('#setupOvl').text_content()
        pg.keyboard.press('Escape')
        expect(pg.locator('#setupOvl')).to_be_hidden()

        # 2. строки под заголовком нет — ни элемента, ни текста, ни места; после перерисовки не возвращается
        noRow = lambda: (pg.locator('#segNote, .rh-note').count() == 0
                         and pg.locator('.rh-main').evaluate('e=>e.lastElementChild.id') == 'chips')
        assert noRow(), 'строка #segNote на месте или после пилюль есть ещё блок'
        page = pg.locator('body').text_content()
        for s in ('Твой сегмент определился как', 'В соответствии с этим сегментом', 'Ты всегда можешь переключить юнит', SEG['sd']):
            assert s not in page, s                         # ни в шапке, ни где-то ещё на странице при входе
        pg.locator('.nav-i[data-tab="movement"]').click(); pg.locator('.nav-i[data-tab="onepager"]').click()   # перерисовка шапки
        assert noRow() and pg.locator('#view').is_visible()

        # 3. добавки ЛП: таблица по грейдам — только в «Движении персонала» → «Обзор за год»
        tab('movement')
        expect(pg.locator('.lp-gr .bt-cap')).to_contain_text('Движение по грейдам')
        rows = cells('.lp-gr-t')[1:]
        assert [r[0] for r in rows] == ['ИТОГО', 'Грейд 13Middle', 'Грейд 15Senior', 'Грейд не указан'], rows   # по номеру грейда, без грейда — в конце
        num = [r[1:] for r in rows]
        assert num == [['105', '8', '2', '0', '3', '13', '3', '2', '0', '0', '5', '113', '+8'],
                       ['40', '3', '2', '0', '0', '5', '1', '0', '0', '0', '1', '44', '+4'],
                       ['60', '4', '0', '0', '3', '7', '2', '2', '0', '0', '4', '63', '+3'],
                       ['5', '1', '0', '0', '0', '1', '0', '0', '0', '0', '0', '6', '+1']], num
        for r in num:                                        # строка замкнута: начало + пришли всего − ушли всего = конец
            assert int(r[0]) + int(r[5]) - int(r[10]) == int(r[11]) and int(r[11]) - int(r[0]) == int(r[12]), r
        for c in range(13):                                  # ИТОГО — сумма строк по каждой колонке, кроме изменения (оно — разность)
            if c != 12:
                assert int(num[0][c]) == sum(int(r[c]) for r in num[1:]), (c, num)
        assert 'Строк, где на конец ≠' not in pg.locator('.lp-gr').text_content()
        pg.locator('[data-subtab="dynamics"]').click()
        expect(pg.locator('.lp-gr')).to_have_count(0)

        # колонка «Где работают» — на «Структуре численности», «Оттоке» и «Найме», одна и та же
        ou = [['Всего', '103', '100%'], ['Отдел разработкиДепартамент данных', '50', '48,5%'],
              ['Отдел аналитикиДепартамент данных', '30', '29,1%'], ['ЛабораторияДепартамент данных', '18', '17,5%'],
              ['Не указанонет подразделения 4-го уровня', '5', '4,9%']]
        for k in ('structure', 'turnover', 'hiring'):
            tab(k)
            expect(pg.locator('.lp-side .lp-ou .st-cap')).to_have_text('Где работают')
            assert pg.locator('.lp-ou-scope').text_content().startswith('Все профессии в отчёте · 2 профессии · на '), pg.locator('.lp-ou-scope').text_content()
            got = cells('.lp-ou-t')[1:]
            assert got == ou and sum(int(r[1]) for r in got[1:]) == int(got[0][1]) == 103, (k, got)
        tab('structure')
        assert pg.locator('.lp-side .lp-ou').count() == 1 and pg.locator('.lp-main .lp-ou, #view .lp-ou:not(.lp-side .lp-ou)').count() == 0
        tab('review')
        expect(pg.locator('.lp-ou')).to_have_count(0)
        tab('structure')
        expect(pg.locator('.lp-gr')).to_have_count(0)

        # 4. ошибок нет
        assert not errs, errs
        assert pg.locator('text=TeamPulse Hub: ошибка чарта').count() == 0
        b.close()
    print('PASS: чарт ЛП (%s): изменений сегмента Hub нет (меню и окно настройки — как до 21.12), строки шапки про сегмент нет; '
          'таблица по грейдам и колонка «Где работают» на месте и сходятся по ответу' % CHART.name)
finally:
    srv.shutdown(); srv.server_close()
