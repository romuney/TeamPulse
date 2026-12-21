"""17.12 (исправления в интерфейс.md): четвёртая строка шапки — описание сегмента и подсказка про настройку.
18.12-б: сегмент — свойство логина, показывается на любом юните (у логина с полным доступом юнит по умолчанию — компания).
21.12 (владелец): описания сегмента из датасета — sd2 (почему руководитель отнесён к сегменту) и mr (описание сегмента):
ⓘ у названия в карточке шапки (подсказка по наведению, фокусу и касанию; высота карточки и шапки та же) и те же два текста
строками в блоке «Набор по вашему сегменту» окна настройки. Старый ответ без полей, пустые, пробелы, «null» — как раньше.
Синтетический ответ fixture_server раздельной поставки (без корпоративных данных) + meta.seg; макет на real.js.
usage: python seg_note_browser.py   (CHROMIUM_PATH — необязательный путь к браузеру)
"""
from html import unescape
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
ABOUT = 'Руководители IT-команд, в фокусе — найм, текучесть и рост'      # mr — описание сегмента
WHY_RAW = 'Руководит   подразделением\nв IT-направлении'                # sd2 — почему руководитель в сегменте; переносы и двойные пробелы
WHY = 'Руководит подразделением в IT-направлении'                       # на экране — одинарные пробелы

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
    # 21.12: описания сегмента
    'texts': rows_with({'u': 'R', 's': 'middle_it', 'sd': DESC, 'm': 'hc_total,turnover_y,hire', 'sd2': WHY_RAW, 'mr': ABOUT}),
    'texts_why': rows_with({'u': 'R', 's': 'middle_it', 'sd': DESC, 'm': 'hire', 'sd2': WHY, 'mr': ''}),
    'texts_about': rows_with({'u': 'R', 's': 'middle_it', 'sd': DESC, 'm': 'hire', 'sd2': None, 'mr': ABOUT}),
    'texts_null': rows_with({'u': 'R', 's': 'middle_it', 'sd': DESC, 'm': 'hire', 'sd2': 'null', 'mr': '  '}),
    'texts_html': rows_with({'u': 'R', 's': 'middle_it', 'sd': DESC, 'm': 'hire', 'sd2': '<b>жирно</b> & «кавычки»',
                             'mr': 'текст со **звёздами**'}),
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
        # карточка сегмента: нет обрезки, шрифт не мельче 12, кнопка внутри, ничего не наложено, страница не едет вбок
        fit = lambda pg: pg.evaluate("""()=>{const n=document.querySelector('#segNote'),a=n.querySelector('[data-setup]').getBoundingClientRect(),
          nb=n.getBoundingClientRect(),cs=getComputedStyle(n),hits=[...document.querySelectorAll('.rh-side .btn,#chips .chip')]
          .map(e=>e.getBoundingClientRect()).filter(r=>r.width&&!(r.bottom<=nb.top||r.top>=nb.bottom||r.right<=nb.left||r.left>=nb.right));
          return {ov:n.scrollWidth>n.clientWidth+1,fs:parseFloat(cs.fontSize),aw:a.width,inside:a.right<=nb.right+3&&a.left>=nb.left-3,hits:hits.length,
          doc:document.documentElement.scrollWidth>innerWidth+1}}""")
        fits = lambda r: not r['ov'] and r['fs'] >= 12 and r['aw'] > 0 and r['inside'] and r['hits'] == 0 and not r['doc']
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
            r = fit(pg)
            assert fits(r), (w, r)
            pg.screenshot(path=f'/tmp/seg_note_{w}.png', clip={'x': 0, 'y': 0, 'width': w, 'height': 360})
            assert not errs, (w, errs); pg.close()
        # 5. 21.12 (владелец): описания сегмента — ⓘ у названия в карточке (высота та же) и две строки в окне настройки
        sizes = lambda pg: pg.evaluate("""()=>{const c=document.querySelector('#segNote .seg-card'),h=document.querySelector('#segNote').parentElement;
          return [c.getBoundingClientRect().height,h.getBoundingClientRect().height]}""")
        same = lambda a, b: all(abs(x - y) <= 0.5 for x, y in zip(a, b))
        pg0, errs0 = open_page('seg'); base_sizes = sizes(pg0); m0 = pg0.locator('#segNote .seg-m').inner_text()
        assert pg0.locator('#segNote .seg-info').count() == 0                # прежний ответ без sd2 / mr — значка нет
        pg0.locator('#segNote [data-setup="met"]').click()
        assert pg0.locator('#segPick .seg-pick').count() == 1 and pg0.locator('#segPick .seg-dl').count() == 0
        assert not errs0, errs0; pg0.close()
        # оба текста или один: значок на месте, название и строка про метрики прежние, карточка и шапка той же высоты
        for name in ('texts', 'texts_why', 'texts_about'):
            pg, errs = open_page(name); assert pg.locator('#segNote .seg-info').count() == 1, name
            assert pg.locator('#segNote .seg-nm').inner_text() == DESC and pg.locator('#segNote .seg-m').inner_text() == m0, name
            s = sizes(pg); assert same(s, base_sizes), (name, s, base_sizes)
            assert not errs, (name, errs); pg.close()
        # «null» и пробелы в полях — текстов нет: карточка и окно как при прежнем ответе
        pg, errs = open_page('texts_null')
        assert pg.locator('#segNote .seg-info').count() == 0 and same(sizes(pg), base_sizes) and 'null' not in note(pg)
        pg.locator('#segNote [data-setup="met"]').click(); assert pg.locator('#segPick .seg-dl').count() == 0
        assert not errs, errs; pg.close()
        plain = lambda h: re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', ' ', h)))
        # подсказка по ⓘ: заголовок, две подписи жирным, оба текста целиком; переносы и двойные пробелы — одинарным пробелом
        pg, errs = open_page('texts'); ico = pg.locator('#segNote .seg-info'); tp = pg.locator('.tip.on')
        assert ico.get_attribute('aria-label') == 'О сегменте и почему вы в нём' and ico.get_attribute('tabindex') == '0'
        tip = unescape(ico.get_attribute('data-tip'))
        assert tip.count('<b>') == 2 and '<b>О сегменте.</b>' in tip and '<b>Почему вы в нём.</b>' in tip, tip
        assert all(x in plain(tip) for x in (ABOUT, WHY)) and WHY_RAW not in tip and '\n' not in tip, plain(tip)
        # наведение: подсказка видна, оба текста на месте, целиком в окне
        ico.hover(); tp.wait_for(state='visible')
        tt = re.sub(r'\s+', ' ', tp.inner_text())
        assert all(x in tt for x in ('Ваш сегмент', 'О сегменте.', ABOUT, 'Почему вы в нём.', WHY)), tt
        r = tp.evaluate('e=>{const b=e.getBoundingClientRect();return [b.left,b.top,b.right,b.bottom,innerWidth,innerHeight]}')
        assert r[0] >= 0 and r[1] >= 0 and r[2] <= r[4] and r[3] <= r[5], r
        # клавиатура и касание: фокус и клик показывают ту же подсказку, уход фокуса и курсор мимо — прячут
        pg.mouse.move(2, 2); tp.wait_for(state='hidden')
        ico.focus(); tp.wait_for(state='visible'); assert WHY in tp.inner_text()
        pg.keyboard.press('Tab'); tp.wait_for(state='hidden')
        pg.evaluate("()=>document.querySelector('#segNote .seg-info').click()"); tp.wait_for(state='visible')
        pg.mouse.move(2, 2); tp.wait_for(state='hidden')
        # окно настройки: те же два текста строками — подпись слева, текст справа, без обрезки и наложения
        pg.locator('#segNote [data-setup="met"]').click(); rows = pg.locator('#segPick .seg-pick .seg-dl')
        assert rows.count() == 2 and rows.locator('.seg-dt').all_inner_texts() == ['О сегменте', 'Почему вы в нём'], rows.all_inner_texts()
        assert rows.locator('.seg-dd').all_inner_texts() == [ABOUT, WHY]
        for row in rows.all():
            g = row.evaluate("""e=>{const t=e.querySelector('.seg-dt').getBoundingClientRect(),d=e.querySelector('.seg-dd');
              b=d.getBoundingClientRect();return [t.right,b.left,d.scrollWidth,d.clientWidth]}""")
            assert g[0] <= g[1] + 1 and g[2] <= g[3] + 1, (g, row.inner_text())
        pg.screenshot(path='/tmp/seg_text_setup.png')
        pg.locator('#btnCancel').click(); assert not errs, errs; pg.close()
        # только один текст: одна подпись в подсказке и одна строка в окне
        for name, label, text in (('texts_why', 'Почему вы в нём', WHY), ('texts_about', 'О сегменте', ABOUT)):
            pg, errs = open_page(name); ico = pg.locator('#segNote .seg-info'); tip = unescape(ico.get_attribute('data-tip'))
            assert tip.count('<b>') == 1 and f'<b>{label}.</b>' in tip and text in plain(tip), (name, plain(tip))
            pg.locator('#segNote [data-setup="met"]').click()
            assert pg.locator('#segPick .seg-dl .seg-dt').all_inner_texts() == [label] and pg.locator('#segPick .seg-dl .seg-dd').all_inner_texts() == [text]
            assert not errs, (name, errs); pg.close()
        # теги и «**» в тексте из данных — показываются как текст: ни исполненных тегов, ни жирного в тексте
        pg, errs = open_page('texts_html'); tip = unescape(pg.locator('#segNote .seg-info').get_attribute('data-tip'))
        assert '<b>О сегменте.</b>' in tip and '<b>Почему вы в нём.</b>' in tip and '<b>жирно</b>' not in tip, tip   # жирным только подписи
        assert '**' not in tip and 'жирно' in plain(tip) and 'звёздами' in plain(tip), plain(tip)
        pg.locator('#segNote [data-setup="met"]').click()
        assert pg.locator('#segPick .seg-dd b, #segPick .seg-dd script').count() == 0
        assert pg.locator('#segPick .seg-dd').all_inner_texts() == ['текст со **звёздами**', '<b>жирно</b> & «кавычки»']
        assert not errs, errs; pg.close()
        # тур: шаг «О сегменте» объявлен после «Фильтры и сравнение», его цель на экране есть (нет описаний — шаг пропускается)
        pg, errs = open_page('texts')
        tour = pg.evaluate("()=>tourSteps('onepager').map(s=>s.sel||'*')")
        assert tour.count('#segNote .seg-info') == 1 and tour[tour.index('#segNote .seg-info') - 1] == '#chips', tour
        assert pg.locator('#segNote .seg-info').count() == 1; assert not errs, errs; pg.close()
        # ширины с описаниями: карточка и шапка той же высоты, что без них; без обрезки и наложений
        for w in (1440, 768, 420):
            p0, e0 = open_page('seg', w=w); s0 = sizes(p0); assert not e0, e0; p0.close()
            pg, errs = open_page('texts', w=w); assert same(sizes(pg), s0), (w, sizes(pg), s0)
            r = fit(pg); assert fits(r), (w, r)
            pg.screenshot(path=f'/tmp/seg_text_{w}.png', clip={'x': 0, 'y': 0, 'width': w, 'height': 360})
            assert not errs, (w, errs); pg.close()
        b.close()
    print('PASS: четвёртая строка шапки — описание сегмента логина на любом юните или только общий текст (пусто, пробелы, '
          'null, нет seg), название = кнопка, клик/Enter/пробел открывают окно настроек, перенос на 1440/768/420 без наложений; '
          'описания сегмента — ⓘ у названия (подсказка по наведению, фокусу и клику, оба текста, теги и «**» как текст), '
          'две строки в окне настройки, без текстов и на старом ответе — как раньше, высота карточки и шапки та же, шаг тура')
finally:
    srv.shutdown(); srv.server_close()
