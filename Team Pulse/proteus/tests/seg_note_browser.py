"""17.12 (исправления в интерфейс.md): четвёртая строка шапки — описание сегмента и подсказка про настройку.
18.12-б: сегмент — свойство логина, показывается на любом юните (у логина с полным доступом юнит по умолчанию — компания).
Синтетический ответ fixture_server раздельной поставки (без корпоративных данных) + meta.seg; макет на real.js.
usage: python seg_note_browser.py   (CHROMIUM_PATH — необязательный путь к браузеру)
"""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import importlib.util, json, os, re, shutil, sys, threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('fx', ROOT / 'Поставка — TeamPulse Hub (по частям)' / 'tests' / 'fixture_server.py')
fx = importlib.util.module_from_spec(spec); spec.loader.exec_module(fx)
base = fx.dataset('all', [], rich=True)
DESC = 'Руководитель IT среднего звена'
GENERAL = 'Ты всегда можешь переключить юнит на другой тебе доступный и добавить/убрать метрики для отображения по кнопке'

def rows_with(seg):
    r = json.loads(json.dumps(base))
    for x in r:
        if x['role'] == 'meta':
            m = json.loads(x['j'])
            if seg is not None: m['seg'] = seg
            x['j'] = json.dumps(m, ensure_ascii=False)
    return r
PAGES = {
    'seg': rows_with({'u': 'R', 's': 'middle_it', 'sd': DESC, 'm': 'hc_total,turnover_y,hire'}),
    'nokeys': rows_with({'u': 'R', 's': 'middle_it', 'sd': DESC, 'm': ''}),
    'other': rows_with({'u': 'A', 's': 'middle_it', 'sd': DESC, 'm': 'hire'}),
    'empty': rows_with({'u': 'R', 's': 'middle_it', 'sd': '', 'm': 'hire'}),
    'spaces': rows_with({'u': 'R', 's': 'middle_it', 'sd': '   ', 'm': 'hire'}),
    'nullstr': rows_with({'u': 'R', 's': 'middle_it', 'sd': 'null', 'm': 'hire'}),
    'nullval': rows_with({'u': 'R', 's': 'middle_it', 'sd': None, 'm': 'hire'}),
    'old': rows_with(None),
}
def page_html(rows):
    return (ROOT / 'index.html').read_text().replace('<script src="data.js"></script>',
        '<script src="proteus/real.js"></script><script>window.TP_REAL=window.TPREAL.build(' + json.dumps(rows).replace('</', '<\\/') +
        ');</script><script src="data.js"></script>')
class H(SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def do_GET(s):
        name = s.path.split('?')[0].strip('/').replace('.html', '')
        if name in PAGES:
            d = page_html(PAGES[name]).encode(); s.send_response(200); s.send_header('Content-Type', 'text/html; charset=utf-8'); s.end_headers(); s.wfile.write(d)
        else: super().do_GET()
    def log_message(s, *a): pass
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('google-chrome'), args=['--no-sandbox'])
        def open_page(name, q='', w=1440):
            pg = b.new_page(viewport={'width': w, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(f'http://127.0.0.1:{srv.server_port}/{name}.html?tour=0{q}'); pg.locator('#segNote').wait_for()
            return pg, errs
        note = lambda pg: pg.locator('#segNote').inner_text()
        def clean(t, name):
            for bad in ('null', 'undefined', '{segment_desc}', 'segment_desc'):
                assert bad not in t, (name, bad, t)
        # 1. описание есть, юнит — тот самый: полный текст, описание полужирным, название = надпись кнопки
        pg, errs = open_page('seg')
        t = note(pg); btn = pg.locator('#btnSetup').inner_text().strip()
        # 21.12: при описании сегмента — карточка «Ваш сегмент» вместо текста; кнопка «Изменить набор» — окно на колонке «Метрики»
        assert pg.locator('#segNote .seg-card .seg-n').inner_text() == DESC and GENERAL not in t, t
        assert re.search(r'включено \d+ метри\w* на \d+ вкладк', t), t
        act = pg.locator('#segNote [data-setup]')
        assert act.inner_text() == 'Изменить набор', act.inner_text(); clean(t, 'seg')
        # четвёртая строка: после путь → заголовок → чипы, в шапке, не в подсказке
        order = pg.evaluate("()=>{const h=document.querySelector('.rh-main');return [...h.children].map(e=>e.id||e.className)}")
        assert order == ['crumbs', 'rh-tl', 'chips', 'segNote'], order
        # клик — существующее окно настройки
        act.click(); assert not pg.locator('#setupOvl').evaluate("e=>e.classList.contains('hidden')")
        pg.locator('#btnCancel').click(); assert pg.locator('#setupOvl').evaluate("e=>e.classList.contains('hidden')")
        # клавиатура: фокус виден, Enter и пробел открывают окно
        act.focus(); pg.keyboard.press('Shift+Tab'); pg.keyboard.press('Tab')
        assert pg.evaluate("()=>document.activeElement.matches('#segNote [data-setup]:focus-visible')")
        assert pg.evaluate("()=>getComputedStyle(document.activeElement).outlineStyle") != 'none'
        pg.keyboard.press('Enter'); assert not pg.locator('#setupOvl').evaluate("e=>e.classList.contains('hidden')")
        pg.locator('#btnCancel').click(); act.focus(); pg.keyboard.press('Space')
        assert not pg.locator('#setupOvl').evaluate("e=>e.classList.contains('hidden')"); pg.locator('#btnCancel').click()
        # смена юнита: сегмент логина остаётся в строке (18.12-б)
        pa = pg.evaluate("()=>TPDATA.REAL.pick.path('A')"); assert pa
        pg.evaluate("p=>{history.replaceState(null,'','?tour=0&unit='+encodeURIComponent(p))}", pa); pg.reload(); pg.locator('#segNote').wait_for()
        t = note(pg); assert pg.locator('#segNote .seg-n').inner_text() == DESC, t; clean(t, 'seg→A')
        assert not errs, errs; pg.close()
        # 2. описание при пустом наборе метрик и юнит сегмента не тот, что открыт по умолчанию, — описание всё равно есть
        for name in ('nokeys', 'other'):
            pg, errs = open_page(name); assert pg.locator('#segNote .seg-n').inner_text() == DESC, (name, note(pg)); assert not errs, errs; pg.close()
        # 3. пусто, пробелы, «null», NULL, нет seg — только общий текст
        for name in ('empty', 'spaces', 'nullstr', 'nullval', 'old'):
            pg, errs = open_page(name); t = note(pg)
            assert t.startswith(GENERAL) and 'сегмент' not in t, (name, t); clean(t, name)
            assert pg.locator('#segNote [data-setup]').count() == 1, name
            assert not errs, (name, errs); pg.close()
        # 4. ширины: перенос без обрезки и без наложения на кнопки шапки
        for w in (1440, 768, 420):
            pg, errs = open_page('seg', w=w)
            r = pg.evaluate("""()=>{const n=document.querySelector('#segNote'),a=n.querySelector('[data-setup]').getBoundingClientRect(),
              nb=n.getBoundingClientRect(),cs=getComputedStyle(n),hits=[...document.querySelectorAll('.rh-side .btn,#chips .chip')]
              .map(e=>e.getBoundingClientRect()).filter(r=>r.width&&!(r.bottom<=nb.top||r.top>=nb.bottom||r.right<=nb.left||r.left>=nb.right));
              return {ov:n.scrollWidth>n.clientWidth+1,fs:parseFloat(cs.fontSize),aw:a.width,inside:a.right<=nb.right+3&&a.left>=nb.left-3,hits:hits.length,
              doc:document.documentElement.scrollWidth>innerWidth+1}}""")
            assert not r['ov'] and r['fs'] >= 12 and r['aw'] > 0 and r['inside'] and r['hits'] == 0 and not r['doc'], (w, r)
            pg.screenshot(path=f'/tmp/seg_note_{w}.png', clip={'x': 0, 'y': 0, 'width': w, 'height': 360})
            assert not errs, (w, errs); pg.close()
        b.close()
    print('PASS: четвёртая строка шапки — описание сегмента логина на любом юните или только общий текст (пусто, пробелы, '
          'null, нет seg), название = кнопка, клик/Enter/пробел открывают окно настроек, перенос на 1440/768/420 без наложений')
finally:
    srv.shutdown(); srv.server_close()
