"""28.12.2026 (`В работу/правки.md`): «Мониторинг работы» — пометка о различии с мастер-отчётом под «Составом по категориям».
Здесь — численность на конец месяца («Месяц») или недели («Неделя»); в мастер-отчёте — динамика по персоналу, она считается
не на конец периода и по другой логике; поэтому значения могут отличаться. Проверка: по одной пометке в каждом представлении,
текст — тот и только тот; стоит под карточками блока, перед графиками; читаемая (Arial, кегль сноски, цвет второго плана
`--ink2`, обычное начертание, без вложенных элементов); не перегружает вкладку (без фона и рамки, немного строк); остаётся
при переключении и после перезагрузки; на 1440 / 768 / 420 без обрезки и прокрутки вбок; только на «Мониторинге»; в представлении
без данных её нет (нет недельной ветки — «Неделя»; месячные категории — нули везде или в последнем месяце — «Месяц»); карточки
и числа блока те же (сумма карточек = численность в подписи). Строки — синтетические, из
week.cjs (данные сотрудников не используются), макет на real.js; в конце — сданный файл 3 (сжатый ES5) в песочнице.
usage: python mon_note_browser.py rows_week.json      (rows_week — вывод node proteus/tests/week.cjs mw.json rows_week.json)
       в песочнице агента — через pw_sandbox.py: python proteus/tests/pw_sandbox.py proteus/tests/mon_note_browser.py rows_week.json
env:   CHROMIUM_PATH — необязательный путь к браузеру; MON_SHOT_DIR — необязательная папка снимков блока
"""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import json, os, re, shutil, sys, threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
rows = json.loads(Path(sys.argv[1]).read_text())
SHOT = os.environ.get('MON_SHOT_DIR')
LEAD = {'m': 'Численность здесь — на конец месяца.', 'w': 'Численность здесь — на конец недели.'}
TAIL = (' В мастер-отчёте вместо неё — динамика по персоналу: она считается не на конец периода, а по другой логике. '
        'Поэтому значения здесь и в мастер-отчёте могут отличаться.')
TXT = {p: LEAD[p] + TAIL for p in 'mw'}                   # ожидаемый текст целиком
ws = lambda s: re.sub(r'\s+', ' ', s)

def page_html(rs):
    return (ROOT / 'index.html').read_text().replace('<script src="data.js"></script>',
        '<script src="proteus/real.js"></script><script>window.TP_REAL=window.TPREAL.build(' + json.dumps(rs).replace('</', '<\\/') +
        ');</script><script src="data.js"></script>')
rows_nowk = json.loads(json.dumps(rows))                  # датасет без недельной ветки: «Неделя» — пустое состояние
for r in rows_nowk:
    if r.get('mx'): r['mx'] = '\n'.join(l for l in r['mx'].split('\n') if not l.startswith('mw\t'))
def zero_perf(rs, months):
    """месячные категории мониторинга — нули: months 'all' — во всех месяцах, 'last' — только в последнем.
    ms — отрезки по метрикам из meta.mk (pnor, plow, phig, pgry — 9–12-й отрезки), в каждом — месяцы"""
    for r in rs:
        if not r.get('ms'): continue
        segs = []
        for i, s in enumerate(r['ms'].split(';')):
            v = s.split(',')
            if i in (8, 9, 10, 11): v = ['0' for _ in v] if months == 'all' else v[:-1] + ['0']
            segs.append(','.join(v))
        r['ms'] = ';'.join(segs)
        r.pop('_ms', None)                                # в строках из week.cjs остаётся кэш разбора ms (real.js, msOf) — без этого правка не видна
rows_nomon = json.loads(json.dumps(rows)); zero_perf(rows_nomon, 'all')       # «Месяц» — пустое состояние «Нет данных мониторинга»
rows_nomon_last = json.loads(json.dumps(rows)); zero_perf(rows_nomon_last, 'last')   # данные раньше были, в последнем месяце людей нет
PAGES = {'mon_ok': page_html(rows), 'mon_nowk': page_html(rows_nowk), 'mon_nomon': page_html(rows_nomon),
         'mon_nomon_last': page_html(rows_nomon_last)}
class H(SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def do_GET(s):
        name = s.path.split('?')[0].strip('/').replace('.html', '')
        if name in PAGES:
            d = PAGES[name].encode(); s.send_response(200); s.send_header('Content-Type', 'text/html; charset=utf-8'); s.end_headers(); s.wfile.write(d)
        else: super().do_GET()
    def log_message(s, *a): pass
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()

# замер пометки, её места и оформления; работает и в макете, и в песочнице файла 3
MEAS = """()=>{const n=document.querySelector('.mon-diff');if(!n)return null;
  const R=e=>e.getBoundingClientRect(), k=n.closest('.mon-kpi'), cards=k.querySelector('.shcards'), cap=k.querySelector('.mon-cat-cap'),
    grid=k.parentElement.querySelector('.sm-grid'), sub=cap.querySelector('.bt-sub'), cs=getComputedStyle(n), N=R(n),
    hex=getComputedStyle(document.documentElement).getPropertyValue('--ink2').trim(), v=parseInt(hex.slice(1),16),
    ink2=isNaN(v)?null:'rgb('+(v>>16&255)+', '+(v>>8&255)+', '+(v&255)+')';
  return {text:n.textContent, plain:n.children.length===0,
    count:document.querySelectorAll('.mon-diff').length, inSplit:!!n.closest('.split-r, [_echarts_instance_]'), inKpi:k!=null,
    last:k.lastElementChild===n, n:[N.left,N.top,N.right,N.bottom].map(Math.round), cardsBottom:Math.round(R(cards).bottom),
    capBottom:Math.round(R(cap).bottom), kpiLR:[Math.round(R(k).left),Math.round(R(k).right)], gridTop:grid?Math.round(R(grid).top):null,
    fs:parseFloat(cs.fontSize), subFs:parseFloat(getComputedStyle(sub).fontSize), col:cs.color, ink2:ink2, subCol:getComputedStyle(sub).color,
    ff:cs.fontFamily, fw:cs.fontWeight, bg:cs.backgroundColor, bt:cs.borderTopWidth, bl:cs.borderLeftWidth,
    vis:cs.display!=='none'&&cs.visibility!=='hidden', lines:Math.round(N.height/parseFloat(cs.lineHeight)), ov:n.scrollWidth>n.clientWidth+1,
    ncards:cards.querySelectorAll('.shc').length, cardN:[...cards.querySelectorAll('.shc-n b')].map(x=>x.textContent),
    capTxt:sub.textContent, doc:document.documentElement.scrollWidth>innerWidth+1}}"""

def expect(root, per, width, name):
    """root — Page (макет) или body песочницы (файл 3); per — 'm' | 'w'. Возвращает замер"""
    r = root.evaluate(MEAS)
    where = f'{name}, {width}px'
    assert r, where + ': пометки нет'
    assert r['count'] == 1 and r['inSplit'], (where, 'пометок на странице / не на вкладке', r['count'], r['inSplit'])
    assert ws(r['text']) == TXT[per], (where, 'текст', ws(r['text']))
    assert r['plain'], (where, 'пометка — обычный текст, без жирного и вложенных элементов')
    assert r['inKpi'] and r['last'], (where, 'не последний элемент блока «Состав по категориям»', r['inKpi'], r['last'])
    L, T, Rt, B = r['n']
    assert T >= r['cardsBottom'] - 1 and T >= r['capBottom'] - 1, (where, 'не под карточками', r['n'], r['cardsBottom'])
    assert L >= r['kpiLR'][0] - 1 and Rt <= r['kpiLR'][1] + 1, (where, 'шире блока', r['n'], r['kpiLR'])
    if r['gridTop'] is not None: assert r['gridTop'] >= B - 1, (where, 'наехала на графики', r['n'], r['gridTop'])
    assert r['vis'] and B > T and not r['ov'] and not r['doc'], (where, 'не видна / обрезана / страница едет вбок', r)
    # читаемая: Arial, кегль сноски — как у подписи блока; цвет второго плана (--ink2): темнее обычной сноски, обычное начертание
    assert 'Arial' in r['ff'] and r['fs'] == r['subFs'] and 11.5 <= r['fs'] <= 12.5, (where, 'шрифт', r['ff'], r['fs'], r['subFs'])
    assert r['ink2'] and r['col'] == r['ink2'] and r['col'] != r['subCol'] and r['fw'] == '400', \
        (where, 'цвет и начертание', r['fw'], r['col'], r['ink2'], r['subCol'])
    # не перегружает: сноска, а не плашка; строк немного
    assert r['bg'] in ('rgba(0, 0, 0, 0)', 'transparent') and r['bt'] == '0px' and r['bl'] == '0px', (where, 'фон / рамка', r['bg'], r['bt'], r['bl'])
    assert r['lines'] <= (2 if width == 1440 else 5), (where, 'строк', r['lines'])
    # данные блока те же: четыре карточки, их сумма — численность в подписи
    hc = int(re.search(r'(\d+)\s*чел', r['capTxt']).group(1))
    assert r['ncards'] == 4 and sum(int(x) for x in r['cardN']) == hc, (where, 'карточки и численность', r['cardN'], r['capTxt'])
    return r

def open_tab(pg, tab):
    """клик по вкладке навигации; на узком экране меню за «бургером» (в т. ч. после перезагрузки) — открыть его"""
    it = pg.locator('.nav-i[data-tab="%s"]' % tab); bb = it.bounding_box()
    if not bb or bb['x'] < 0 or bb['x'] + bb['width'] > pg.viewport_size['width'] + 1:
        pg.locator('#navToggle').click(); pg.wait_for_timeout(200)
    it.click(); pg.wait_for_timeout(300)

try:
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('google-chrome'), args=['--no-sandbox'])
        # 1. «Месяц» по умолчанию и «Неделя» — по одной пометке, тот текст, под карточками; остаётся при переключениях и после
        #    перезагрузки (mper=w в ссылке); три ширины — без обрезки, наложения и прокрутки вбок; на других вкладках её нет
        for width in (1440, 768, 420):
            pg = b.new_page(viewport={'width': width, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(f'http://127.0.0.1:{srv.server_port}/mon_ok.html?tour=0')
            open_tab(pg, 'monitor')
            assert pg.locator('[data-monper="m"]').get_attribute('aria-pressed') == 'true', 'month by default'
            r = expect(pg, 'm', width, 'месяц')
            if SHOT:
                os.makedirs(SHOT, exist_ok=True); pg.locator('.split-r .mon-kpi').screenshot(path=os.path.join(SHOT, 'mon_m_%d.png' % width))
            for i in range(3):
                pg.locator('[data-monper="w"]').click(); pg.wait_for_timeout(300); r = expect(pg, 'w', width, 'неделя, проход %d' % (i + 1))
                if SHOT and i == 0:
                    pg.locator('.split-r .mon-kpi').screenshot(path=os.path.join(SHOT, 'mon_w_%d.png' % width))
                pg.locator('[data-monper="m"]').click(); pg.wait_for_timeout(300); expect(pg, 'm', width, 'месяц, проход %d' % (i + 1))
            pg.locator('[data-monper="w"]').click(); pg.wait_for_timeout(300); pg.reload(); pg.locator('.split-r .mon-diff').wait_for()
            assert pg.locator('[data-monper="w"]').get_attribute('aria-pressed') == 'true', 'reload keeps the week'
            expect(pg, 'w', width, 'неделя после перезагрузки')
            open_tab(pg, 'structure')
            assert pg.locator('.mon-diff').count() == 0, 'пометка только на «Мониторинге»'
            assert not errs, errs
            pg.close()
        # 2. датасет без недельных данных: «Неделя» — пустое состояние без блока и пометки; «Месяц» — пометка на месте
        pg = b.new_page(viewport={'width': 1440, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(f'http://127.0.0.1:{srv.server_port}/mon_nowk.html?tour=0')
        open_tab(pg, 'monitor'); expect(pg, 'm', 1440, 'месяц, датасет без mw')
        pg.locator('[data-monper="w"]').click(); pg.wait_for_timeout(300)
        assert 'Нет недельных данных' in pg.locator('.split-r').inner_text() and pg.locator('.mon-diff').count() == 0, 'no weekly data — no note'
        assert not errs, errs
        pg.close()
        # 3. датасет без месячных категорий мониторинга: «Месяц» — пустое состояние без пометки; «Неделя» — данные есть,
        #    пометка недельная на месте (одно место остаётся доступным в том представлении, где есть данные)
        pg = b.new_page(viewport={'width': 1440, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(f'http://127.0.0.1:{srv.server_port}/mon_nomon.html?tour=0')
        open_tab(pg, 'monitor')
        assert 'Нет данных мониторинга' in pg.locator('.split-r').inner_text() and pg.locator('.mon-diff').count() == 0, \
            ('no monthly data — no note', pg.locator('.mon-diff').count(), ' '.join(pg.locator('.split-r').inner_text().split())[:300])
        pg.locator('[data-monper="w"]').click(); pg.wait_for_timeout(300); expect(pg, 'w', 1440, 'неделя, датасет без месячного мониторинга')
        pg.locator('[data-monper="m"]').click(); pg.wait_for_timeout(300)
        assert 'Нет данных мониторинга' in pg.locator('.split-r').inner_text() and pg.locator('.mon-diff').count() == 0, 'back to month — no note'
        assert not errs, errs
        #    данные раньше были, в последнем месяце людей нет: блок на месте и говорит «нет данных мониторинга за последний месяц» —
        #    пометки нет
        pg.goto(f'http://127.0.0.1:{srv.server_port}/mon_nomon_last.html?tour=0')
        open_tab(pg, 'monitor')
        assert 'нет данных мониторинга за последний месяц' in ' '.join(pg.locator('.split-r').inner_text().split()) and pg.locator('.mon-diff').count() == 0, \
            ('no people in the last month — no note', pg.locator('.mon-diff').count(), ' '.join(pg.locator('.split-r').inner_text().split())[:300])
        assert not errs, errs
        pg.close()
        # 4. сданный файл 3 (сжатый ES5) в песочнице без источника — та же пометка в обоих представлениях
        code = next((ROOT / 'Поставка — TeamPulse Hub').glob('3. *.js')).read_text()
        pg = b.new_page(viewport={'width': 1440, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.set_content("""<iframe sandbox="allow-scripts" style="width:100%;height:980px;border:0" srcdoc='<html><body style="margin:0"><div _echarts_instance_="t" style="height:100vh"></div></body></html>'></iframe>""")
        fr = pg.frame_locator('iframe'); fr.locator('[_echarts_instance_]').wait_for()
        pg.frames[1].evaluate("({rows,code})=>{window.data=rows;window.option=null;window.applyCrossFilter=m=>0;const s=document.createElement('script');s.textContent=code;document.body.appendChild(s)}", {'rows': rows, 'code': code})
        body = fr.locator('body')
        body.locator('.nav-i[data-tab="monitor"]').click(timeout=15000); pg.wait_for_timeout(400)
        expect(body, 'm', 1440, 'файл 3, месяц')
        body.locator('[data-monper="w"]').click(); pg.wait_for_timeout(400)
        expect(body, 'w', 1440, 'файл 3, неделя')
        assert 'ошибка чарта' not in body.inner_text() and not errs, errs
        b.close()
    print('PASS: пометка о различии с мастер-отчётом — по одной в «Месяце» и «Неделе», текст, место под карточками, '
          'шрифт и цвет, без плашки, 3 ширины, переключения и перезагрузка, только на «Мониторинге», без данных представления '
          'её нет, сумма карточек = численность; файл 3 в песочнице')
finally:
    srv.shutdown(); srv.server_close()
