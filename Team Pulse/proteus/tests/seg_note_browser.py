"""17.12 (исправления в интерфейс.md): четвёртая строка шапки — описание сегмента и подсказка про настройку.
18.12-б: сегмент — свойство логина, показывается на любом юните (у логина с полным доступом юнит по умолчанию — компания).
21.12 (владелец): карточка «Ваш сегмент» вместо текста; описания сегмента из датасета — sd2 (почему руководитель отнесён к
сегменту) и mr (описание сегмента) — строками в блоке «Набор по вашему сегменту» окна настройки.
22.12 (правки.md, макеты «Сегмент руководителя», вариант A, стр. 3): подсказка «Ты всегда можешь переключить юнит…» под
заголовком снята — без описания сегмента строка пустая и места не занимает; ⓘ у названия заменён описанием сегмента строкой
(mr) и кнопкой «Почему так?» — панель под кнопкой с текстом sd2: повторный клик, клик мимо и Esc закрывают, при открытии фокус
в панели, при закрытии — на кнопке; наведение не раскрывает. Нет mr — нет строки, нет sd2 — нет кнопки.
Синтетический ответ fixture_server раздельной поставки (без корпоративных данных) + meta.seg; макет на real.js.
usage: python seg_note_browser.py   (CHROMIUM_PATH — необязательный путь к браузеру; SEG_SHOT_DIR — куда класть снимки,
по умолчанию /tmp). В песочнице агента — через pw_sandbox.py: python proteus/tests/pw_sandbox.py proteus/tests/seg_note_browser.py
"""
from html import unescape
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import importlib.util, json, os, re, shutil, sys, threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SHOT = os.environ.get('SEG_SHOT_DIR') or '/tmp'          # снимки шапки; в песочнице агента общий /tmp не пишется — задать папку
spec = importlib.util.spec_from_file_location('fx', ROOT / 'Поставка — TeamPulse Hub (по частям)' / 'tests' / 'fixture_server.py')
fx = importlib.util.module_from_spec(spec); spec.loader.exec_module(fx)
base = fx.dataset('all', [], rich=True)
DESC = 'Руководитель IT среднего звена'
OLD_HINT = 'переключить юнит'                             # 22.12: общая подсказка под заголовком снята
ABOUT = 'Руководители IT-команд, в фокусе — найм, текучесть и рост'      # mr — описание сегмента
WHY_RAW = 'Руководит   подразделением\nв IT-направлении'                # sd2 — почему руководитель в сегменте; переносы и двойные пробелы
WHY = 'Руководит подразделением в IT-направлении'                       # на экране — одинарные пробелы
LONG_ABOUT = ('Руководители IT-команд среднего звена: в фокусе найм, текучесть и рост команды. Отчёт открывается с метриками, '
              'которые чаще всего важны руководителям похожих команд — например, «Движение персонала» и 30 человек.')
LONG_WHY = ('Вы руководитель подразделения «Тестовая компания», оно отнесено к направлению IT. По уровню управления — среднее '
            'звено, в команде больше 30 человек. Таким руководителям чаще всего важны найм, текучесть накопительная и '
            'нежелательная текучесть HQ, поэтому набор метрик собран из блоков «Движение персонала» и «Отток и текучесть». '
            'Если подходит несколько сегментов, берём основной.')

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
                             'mr': 'текст со **звёздами** и <i>тегом</i> & амперсандом'}),
    # 22.12: длинные тексты — карточка растёт, ничего не обрезается
    'texts_long': rows_with({'u': 'R', 's': 'middle_it', 'sd': DESC, 'm': 'hc_total,turnover_y,hire', 'sd2': LONG_WHY, 'mr': LONG_ABOUT}),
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
        # 22.12: без сегмента #segNote пустая (display:none) — ждём не её видимости, а первого рендера шапки
        def open_page(name, q='', w=1440):
            pg = b.new_page(viewport={'width': w, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(f'http://127.0.0.1:{srv.server_port}/{name}.html?tour=0{q}'); pg.wait_for_function("()=>document.querySelector('#unitTitle').textContent.length>0")
            return pg, errs
        note = lambda pg: pg.locator('#segNote').inner_text()
        def clean(t, name):
            for bad in ('null', 'undefined', '{segment_desc}', 'segment_desc'):
                assert bad not in t, (name, bad, t)
        ws = lambda s: re.sub(r'\s+', ' ', s)                  # текст с экрана: tidyText ставит неразрывный пробел после числа («30 человек»)
        # карточка сегмента: нет обрезки, шрифт не мельче 12, кнопка внутри, ничего не наложено, страница не едет вбок
        fit = lambda pg: pg.evaluate("""()=>{const n=document.querySelector('#segNote'),a=n.querySelector('[data-setup]').getBoundingClientRect(),
          nb=n.getBoundingClientRect(),cs=getComputedStyle(n),hits=[...document.querySelectorAll('.rh-side .btn,#chips .chip')]
          .map(e=>e.getBoundingClientRect()).filter(r=>r.width&&!(r.bottom<=nb.top||r.top>=nb.bottom||r.right<=nb.left||r.left>=nb.right));
          return {ov:n.scrollWidth>n.clientWidth+1,fs:parseFloat(cs.fontSize),aw:a.width,inside:a.right<=nb.right+3&&a.left>=nb.left-1,hits:hits.length,
          doc:document.documentElement.scrollWidth>innerWidth+1}}""")
        fits = lambda r: not r['ov'] and r['fs'] >= 12 and r['aw'] > 0 and r['inside'] and r['hits'] == 0 and not r['doc']
        shot = lambda pg, name, h=360: pg.screenshot(path=os.path.join(SHOT, name), clip={'x': 0, 'y': 0, 'width': pg.viewport_size['width'], 'height': h})
        # 1. описание есть, юнит — тот самый: карточка «Ваш сегмент», общего текста про настройку под заголовком нет
        pg, errs = open_page('seg')
        t = note(pg); btn = pg.locator('#btnSetup').inner_text().strip()
        # 21.12: при описании сегмента — карточка «Ваш сегмент» вместо текста; кнопка «Изменить набор» — окно на колонке «Метрики»
        assert pg.locator('#segNote .seg-card .seg-n').inner_text() == DESC and OLD_HINT not in t, t
        assert re.search(r'включено \d+ метри\w* на \d+ вкладк', t), t
        act = pg.locator('#segNote [data-setup]')
        assert act.count() == 1 and act.inner_text() == 'Изменить набор', act.inner_text(); clean(t, 'seg')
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
        pg.evaluate("p=>{history.replaceState(null,'','?tour=0&unit='+encodeURIComponent(p))}", pa); pg.reload(); pg.locator('#segNote .seg-card').wait_for()
        t = note(pg); assert pg.locator('#segNote .seg-n').inner_text() == DESC, t; clean(t, 'seg→A')
        assert not errs, errs; pg.close()
        # 2. описание при пустом наборе метрик и юнит сегмента не тот, что открыт по умолчанию, — описание всё равно есть
        for name in ('nokeys', 'other'):
            pg, errs = open_page(name); assert pg.locator('#segNote .seg-n').inner_text() == DESC, (name, note(pg)); assert not errs, errs; pg.close()
        # 3. 22.12: пусто, пробелы, «null», NULL, нет seg — строки под чипами нет: пустая, места не занимает, общего текста нет
        for name in ('empty', 'spaces', 'nullstr', 'nullval', 'old'):
            pg, errs = open_page(name); t = note(pg)
            assert t == '' and pg.locator('#segNote').inner_html() == '' and OLD_HINT not in t, (name, t); clean(t, name)
            assert pg.locator('#segNote [data-setup], #segNote .seg-card, #segNote [data-segwhy]').count() == 0, name
            assert pg.locator('#segNote').evaluate("e=>getComputedStyle(e).display") == 'none', name
            # заголовок и чипы на месте, под чипами — сразу край шапки (её поле снизу), без пустого промежутка
            gap = pg.evaluate("""()=>{const h=document.querySelector('.reporthead'),b=h.getBoundingClientRect(),c=document.querySelector('#chips').getBoundingClientRect();
              return Math.round(b.bottom-c.bottom-parseFloat(getComputedStyle(h).paddingBottom))}""")
            assert abs(gap) <= 1, (name, gap); clean(t, name)
            assert not errs, (name, errs); pg.close()
        pg, errs = open_page('empty'); shot(pg, 'seg_note_empty.png'); assert not errs, errs; pg.close()
        # раскладка карточки (22.12, по стр. 3 макета): слева значок и текст, справа строка про метрики и кнопки — всё внутри
        # карточки и окна, колонки и кнопки не наложены, ничего не обрезано
        geo = lambda pg: pg.evaluate("""()=>{const n=document.querySelector('#segNote'),r=e=>{const b=e.getBoundingClientRect();return [b.left,b.top,b.right,b.bottom,b.width,b.height]},
          q=s=>n.querySelector(s);return {card:r(q('.seg-card')),tx:r(q('.seg-tx')),rt:r(q('.seg-r')),btns:[...n.querySelectorAll('.seg-btns .seg-act')].map(r),
            d:q('.seg-d')?r(q('.seg-d')):null,pop:q('#segWhy')?r(q('#segWhy')):null,why:q('[data-segwhy]')?r(q('[data-segwhy]')):null,
            ov:q('.seg-card').scrollWidth>q('.seg-card').clientWidth+1,doc:document.documentElement.scrollWidth>innerWidth+1,win:innerWidth}}""")
        hit = lambda a, b: a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 1 and b[1] < a[3] - 1
        inside = lambda a, b: a[0] >= b[0] - 1 and a[1] >= b[1] - 1 and a[2] <= b[2] + 1 and a[3] <= b[3] + 1
        def layout(pg, label):
            g = geo(pg); c = g['card']
            assert not g['ov'] and not g['doc'] and c[0] >= 0 and c[2] <= g['win'], (label, g)
            assert inside(g['tx'], c) and inside(g['rt'], c) and not hit(g['tx'], g['rt']) and all(inside(x, c) for x in g['btns']), (label, g)
            assert all(not hit(x, y) for x in g['btns'] for y in g['btns'] if x is not y), (label, g)
            return g
        def panel(pg, label):
            """панель «Почему так?»: в окне и не шире карточки; шире 780 — лист 340 px под кнопкой, уже — в потоке на всю ширину карточки"""
            g = geo(pg); c, p, w = g['card'], g['pop'], g['why']
            assert p[0] >= c[0] and p[0] >= 0 and p[2] <= min(c[2], g['win']), (label, g)
            if g['win'] > 780: assert p[1] >= c[3] - 1 and abs(p[2] - w[2]) <= 2 and abs(p[4] - 340) <= 1, (label, g)
            else: assert inside(p, c) and p[4] >= c[4] - 60, (label, g)
            return g
        # 4. ширины: перенос без обрезки и без наложения на кнопки шапки — без текстов, с текстами и с длинными текстами
        for name, png in (('seg', 'seg_note'), ('texts', 'seg_text'), ('texts_long', 'seg_text_long')):
            for w in (1440, 768, 420):
                pg, errs = open_page(name, w=w)
                r = fit(pg); assert fits(r), (name, w, r); layout(pg, (name, w))
                shot(pg, f'{png}_{w}.png')
                if name != 'seg':
                    got = pg.locator('#segNote .seg-d').inner_text()
                    assert ws(got) == (ABOUT if name == 'texts' else ws(LONG_ABOUT)), (name, w, got)     # ws: tidyText ставит неразрывный пробел после числа («30 человек»)
                assert not errs, (name, w, errs); pg.close()
        # 5. 22.12 (правки.md, п. 2): описания сегмента — строка под названием (mr) и кнопка «Почему так?» (sd2); ⓘ у названия нет
        m0 = {}
        for ref in ('seg', 'other'):                       # карточка без текстов на том же наборе метрик: строка про метрики — как в ней
            pg0, errs0 = open_page(ref); m0[ref] = pg0.locator('#segNote .seg-m').inner_text()
            assert pg0.locator('#segNote .seg-card').count() == 1 and pg0.locator('#segNote .seg-d, #segNote [data-segwhy], #segNote .seg-info').count() == 0   # прежний ответ без sd2 / mr
            pg0.locator('#segNote [data-setup="met"]').click()
            assert pg0.locator('#segPick .seg-pick').count() == 1 and pg0.locator('#segPick .seg-dl').count() == 0
            assert not errs0, (ref, errs0); pg0.close()
        # оба текста, только «почему», только описание: строка и кнопка — по наличию текста; название и строка про метрики прежние
        for name, ref, has_d, has_b in (('texts', 'seg', 1, 1), ('texts_why', 'other', 0, 1), ('texts_about', 'other', 1, 0)):
            pg, errs = open_page(name)
            assert pg.locator('#segNote .seg-d').count() == has_d and pg.locator('#segNote [data-segwhy]').count() == has_b and pg.locator('#segNote .seg-info').count() == 0, name
            if has_d: assert pg.locator('#segNote .seg-d').inner_text() == ABOUT, name
            assert pg.locator('#segNote .seg-nm').inner_text() == DESC and pg.locator('#segNote .seg-m').inner_text() == m0[ref], name
            layout(pg, name); assert not errs, (name, errs); pg.close()
        # начертание по стр. 3 макета: подпись — капсом, жирным, акцентом; название — жирным 17 px (та же ширина строки, что в макете);
        # описание — серым (токен --muted); строка про метрики — 20 px; кнопки 34 px: синяя и белая с синей рамкой (в макете 119 и 93).
        # Те же подпись и название — в блоке набора окна настройки (правила .seg-k / .seg-n общие)
        style = lambda pg, sel, props: pg.locator(sel).first.evaluate("(e,p)=>p.map(k=>getComputedStyle(e)[k])", props)
        token = lambda pg, name: pg.evaluate("n=>{const s=document.createElement('span');s.style.color='var('+n+')';document.body.appendChild(s);const c=getComputedStyle(s).color;s.remove();return c}", name)
        pg, errs = open_page('texts')
        assert style(pg, '#segNote .seg-k', ['textTransform', 'fontWeight', 'color', 'fontSize']) == ['uppercase', '700', 'rgb(36, 95, 212)', '11px']
        assert style(pg, '#segNote .seg-n', ['fontWeight', 'color', 'fontSize']) == ['700', 'rgb(31, 31, 31)', '17px']
        assert style(pg, '#segNote .seg-d', ['fontWeight', 'color', 'fontSize']) == ['400', token(pg, '--muted'), '12.5px'], style(pg, '#segNote .seg-d', ['fontWeight', 'color', 'fontSize'])
        assert style(pg, '#segNote .seg-m', ['color', 'fontSize', 'lineHeight']) == ['rgb(58, 63, 74)', '12.5px', '20px']
        assert style(pg, '#segNote .seg-btns .seg-act', ['backgroundColor', 'color']) == ['rgb(36, 95, 212)', 'rgb(255, 255, 255)']
        assert style(pg, '#segNote .seg-act.why', ['backgroundColor', 'borderTopColor', 'color']) == ['rgb(255, 255, 255)', 'rgb(200, 216, 246)', 'rgb(21, 69, 163)']
        b1 = pg.locator('#segNote .seg-btns .seg-act').first.bounding_box(); b2 = pg.locator('#segNote .seg-act.why').bounding_box()
        assert b1['height'] == 34 and b2['height'] == 34 and abs(b1['width'] - 119) <= 3 and abs(b2['width'] - 98) <= 4, (b1, b2)
        assert abs(pg.locator('#segNote .seg-card').bounding_box()['height'] - 110.5) <= 1, 'высота карточки не по макету'      # короткое описание, 1440
        pg.locator('#segNote [data-setup="met"]').click()
        assert style(pg, '#segPick .sp-h .seg-k', ['textTransform', 'fontWeight', 'color']) == ['uppercase', '700', 'rgb(36, 95, 212)']
        assert style(pg, '#segPick .seg-pick .seg-n', ['fontWeight', 'color', 'fontSize']) == ['700', 'rgb(31, 31, 31)', '13.5px']
        pg.locator('#btnCancel').click(); assert not errs, errs; pg.close()
        # «null» и пробелы в полях — текстов нет: карточка и окно как при прежнем ответе
        pg, errs = open_page('texts_null')
        assert pg.locator('#segNote .seg-d, #segNote [data-segwhy]').count() == 0 and 'null' not in note(pg)
        pg.locator('#segNote [data-setup="met"]').click(); assert pg.locator('#segPick .seg-dl').count() == 0
        assert not errs, errs; pg.close()
        plain = lambda h: re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', ' ', h)))
        # панель «Почему так?» раскрывается кликом по кнопке, не наведением: лист под кнопкой, заголовок, полный текст
        pg, errs = open_page('texts'); bt = pg.locator('#segNote [data-segwhy]'); pp = pg.locator('#segWhy')
        assert bt.inner_text() == 'Почему так?' and bt.get_attribute('aria-expanded') == 'false' and bt.get_attribute('aria-controls') is None and pp.count() == 0
        bt.hover(); pg.wait_for_timeout(400)
        assert pp.count() == 0 and bt.get_attribute('aria-expanded') == 'false' and pg.locator('.tip.on').count() == 0, 'наведение раскрыло панель или подсказку'
        bt.click(); pp.wait_for(state='visible')
        assert bt.get_attribute('aria-expanded') == 'true' and bt.get_attribute('aria-controls') == 'segWhy'
        assert pp.get_attribute('role') == 'region' and pp.get_attribute('aria-labelledby') == 'segWhyH'
        assert pp.locator('.seg-ph').inner_text() == 'Почему так?' and pp.locator('.seg-px').inner_text() == WHY and WHY_RAW not in pp.inner_text(), pp.inner_text()
        style = pp.evaluate("e=>{const s=getComputedStyle(e);return [s.backgroundColor,s.boxShadow,s.color,s.fontSize]}")
        assert style[0] == 'rgb(255, 255, 255)' and style[1] != 'none' and style[3] == '13px', style      # белый лист с тенью, текст 13 px
        panel(pg, 'open 1440')
        assert pg.evaluate("()=>document.activeElement.id") == 'segWhy', 'при открытии фокус — в панели'
        shot(pg, 'seg_text_open_1440.png', 760)
        # клик по тексту панели — не закрытие
        pp.locator('.seg-px').click(); assert pp.count() == 1 and bt.get_attribute('aria-expanded') == 'true'
        # Esc: панель закрыта, фокус — на кнопке
        pg.keyboard.press('Escape'); pp.wait_for(state='detached')
        assert bt.get_attribute('aria-expanded') == 'false' and bt.get_attribute('aria-controls') is None
        assert pg.evaluate("()=>document.activeElement.hasAttribute('data-segwhy')"), 'после Esc фокус не на кнопке'
        # клик мимо: по заголовку — закрыта; по «Изменить набор» — закрыта, и окно настройки открылось (клик сработал по назначению)
        bt.click(); pp.wait_for(state='visible'); pg.locator('#unitTitle').click(); pp.wait_for(state='detached')
        assert bt.get_attribute('aria-expanded') == 'false'
        bt.click(); pp.wait_for(state='visible'); pg.locator('#segNote [data-setup="met"]').click()
        assert pp.count() == 0 and bt.get_attribute('aria-expanded') == 'false' and not pg.locator('#setupOvl').evaluate("e=>e.classList.contains('hidden')")
        pg.locator('#btnCancel').click()
        # повторный клик по кнопке: закрыта, фокус на кнопке
        bt.click(); pp.wait_for(state='visible'); bt.click(); pp.wait_for(state='detached')
        assert bt.get_attribute('aria-expanded') == 'false' and pg.evaluate("()=>document.activeElement.hasAttribute('data-segwhy')")
        # клавиатура: за «Изменить набор» — «Почему так?»; Enter открывает (фокус в панели, рамка видна), Esc закрывает и возвращает фокус
        pg.locator('#segNote [data-setup="met"]').focus(); pg.keyboard.press('Tab')
        assert pg.evaluate("()=>document.activeElement.hasAttribute('data-segwhy')"), 'Tab не привёл на «Почему так?»'
        pg.keyboard.press('Enter'); pp.wait_for(state='visible')
        assert pg.evaluate("()=>document.activeElement.id") == 'segWhy' and pp.evaluate("()=>getComputedStyle(document.activeElement).outlineStyle") != 'none'
        pg.keyboard.press('Escape'); pp.wait_for(state='detached')
        assert pg.evaluate("()=>document.activeElement.hasAttribute('data-segwhy')")
        # перерисовка шапки с открытой панелью (смена вкладки, новый ответ): панель на месте, фокус был в ней — вернулся в неё
        bt.click(); pp.wait_for(state='visible'); pg.evaluate("()=>render(true)")
        assert pp.count() == 1 and bt.get_attribute('aria-expanded') == 'true' and pp.locator('.seg-px').inner_text() == WHY
        assert pg.evaluate("()=>document.activeElement.id") == 'segWhy', 'после перерисовки фокус потерян'
        pg.keyboard.press('Escape'); pp.wait_for(state='detached')
        assert not errs, errs; pg.close()
        # после перезагрузки карточка на месте: сегмент приходит с ответом датасета по логину, хранить между сессиями нечего
        pg, errs = open_page('texts'); pg.reload(); pg.locator('#segNote .seg-d').wait_for()
        assert pg.locator('#segNote .seg-d').inner_text() == ABOUT and pg.locator('#segNote [data-segwhy]').count() == 1 and pg.locator('#segWhy').count() == 0
        # открытая панель, текст «почему» пропал из ответа, потом вернулся: панель не висит над карточкой без кнопки и не
        # раскрывается сама
        pg.locator('#segNote [data-segwhy]').click(); pg.locator('#segWhy').wait_for(state='visible')
        pg.evaluate("()=>{TPDATA.REAL.seg.why='';render(true)}")
        assert pg.locator('#segWhy').count() == 0 and pg.locator('#segNote [data-segwhy]').count() == 0 and pg.locator('#segNote .seg-d').count() == 1, 'панель осталась без текста sd2'
        pg.evaluate("w=>{TPDATA.REAL.seg.why=w;render(true)}", WHY_RAW); bt = pg.locator('#segNote [data-segwhy]')
        assert pg.locator('#segWhy').count() == 0 and bt.count() == 1 and bt.get_attribute('aria-expanded') == 'false', 'панель раскрылась сама'
        assert not errs, errs; pg.close()
        # теги и «**» в текстах из данных — как текст: ни исполненных тегов, ни жирного; клик по кнопке всё равно открывает панель
        pg, errs = open_page('texts_html')
        assert pg.locator('#segNote .seg-d').inner_text() == 'текст со **звёздами** и <i>тегом</i> & амперсандом', pg.locator('#segNote .seg-d').inner_html()
        assert pg.locator('#segNote .seg-d b, #segNote .seg-d i, #segNote .seg-d script').count() == 0
        pg.locator('#segNote [data-segwhy]').click(); pp = pg.locator('#segWhy'); pp.wait_for(state='visible')
        assert pp.locator('.seg-px').inner_text() == '<b>жирно</b> & «кавычки»' and pp.locator('.seg-px b, .seg-px i, .seg-px strong, .seg-px script').count() == 0, pp.inner_html()
        assert not errs, errs; pg.close()
        # окно настройки (не менялось): те же два текста строками — подпись слева, текст справа, без обрезки и наложения
        pg, errs = open_page('texts'); pg.locator('#segNote [data-setup="met"]').click(); rows = pg.locator('#segPick .seg-pick .seg-dl')
        assert rows.count() == 2 and rows.locator('.seg-dt').all_inner_texts() == ['О сегменте', 'Почему вы в нём'], rows.all_inner_texts()
        assert rows.locator('.seg-dd').all_inner_texts() == [ABOUT, WHY]
        for row in rows.all():
            g = row.evaluate("""e=>{const t=e.querySelector('.seg-dt').getBoundingClientRect(),d=e.querySelector('.seg-dd');
              b=d.getBoundingClientRect();return [t.right,b.left,d.scrollWidth,d.clientWidth]}""")
            assert g[0] <= g[1] + 1 and g[2] <= g[3] + 1, (g, row.inner_text())
        shot(pg, 'seg_text_setup.png')
        pg.locator('#btnCancel').click(); assert not errs, errs; pg.close()
        for name, label, text in (('texts_why', 'Почему вы в нём', WHY), ('texts_about', 'О сегменте', ABOUT)):      # только один текст — одна строка
            pg, errs = open_page(name); pg.locator('#segNote [data-setup="met"]').click()
            assert pg.locator('#segPick .seg-dl .seg-dt').all_inner_texts() == [label] and pg.locator('#segPick .seg-dl .seg-dd').all_inner_texts() == [text]
            assert not errs, (name, errs); pg.close()
        pg, errs = open_page('texts_html'); pg.locator('#segNote [data-setup="met"]').click()
        assert pg.locator('#segPick .seg-dd b, #segPick .seg-dd i, #segPick .seg-dd script').count() == 0
        assert pg.locator('#segPick .seg-dd').all_inner_texts() == ['текст со **звёздами** и <i>тегом</i> & амперсандом', '<b>жирно</b> & «кавычки»']
        assert not errs, errs; pg.close()
        # тур: шаг «Почему так?» объявлен после «Фильтры и сравнение»; цель есть — тур показывает его шаг с рамкой на кнопке,
        # текста «почему» нет — шаг пропускается, сразу «Настрой свой дашборд»
        def tour_title(pg):
            pg.locator('#btnHelp').click()
            for _ in range(6):
                title = pg.locator('.tr-ct').inner_text()
                if title in ('Почему так?', 'Настрой свой дашборд'): return title
                pg.locator('.tr-card [data-tact="next"]').click()
            raise AssertionError(title)
        pg, errs = open_page('texts')
        tour = pg.evaluate("()=>tourSteps('onepager').map(s=>s.sel||'*')")
        assert tour.count('#segNote [data-segwhy]') == 1 and tour[tour.index('#segNote [data-segwhy]') - 1] == '#chips', tour
        assert tour_title(pg) == 'Почему так?'
        text = pg.locator('.tr-card').inner_text(); assert 'почему вы отнесены к этому сегменту' in text and 'ⓘ' not in text, text
        pg.wait_for_timeout(400)                                  # рамка тура переезжает к цели 0,2 с
        ring = pg.locator('.tr-ring').bounding_box(); bb = pg.locator('#segNote [data-segwhy]').bounding_box()
        assert all(abs(ring[k] - v) <= 1.5 for k, v in (('x', bb['x'] - 6), ('y', bb['y'] - 6), ('width', bb['width'] + 12), ('height', bb['height'] + 12))), (ring, bb)   # поле тура — 6 px
        shot(pg, 'seg_text_tour.png', 420)
        pg.keyboard.press('Escape'); assert pg.locator('.tr-layer').is_hidden(); assert not errs, errs; pg.close()
        pg, errs = open_page('seg'); assert tour_title(pg) == 'Настрой свой дашборд', 'без текста «почему» шаг тура не пропущен'
        pg.keyboard.press('Escape'); assert not errs, errs; pg.close()
        # ширины с текстами и открытой панелью: без обрезки и наложений; панель — под кнопкой (340 px) или во всю ширину карточки
        for name, png in (('texts', 'seg_text_open'), ('texts_long', 'seg_text_long_open')):
            for w in (1440, 768, 420):
                pg, errs = open_page(name, w=w)
                pg.locator('#segNote [data-segwhy]').click(); pg.locator('#segWhy').wait_for(state='visible')
                g = panel(pg, (name, w)); r = fit(pg); assert fits(r), (name, w, r)
                assert ws(pg.locator('#segWhy .seg-px').inner_text()) == (LONG_WHY if name == 'texts_long' else WHY), (name, w)
                if name == 'texts_long':
                    # tidyText (тот же проход, что в render()): названия в «ёлочках» — цельные (.nw), в описании и в панели, открытой кликом;
                    # ни одно не шире своего блока, текст тот же
                    d_n, p_n = pg.locator('#segNote .seg-d .nw'), pg.locator('#segWhy .nw')
                    assert d_n.count() == 1 and p_n.count() >= 3 and '«' in p_n.first.inner_text(), (w, d_n.count(), p_n.count())
                    assert all(x <= 1 for x in pg.evaluate("""()=>[...document.querySelectorAll('#segNote .seg-d .nw, #segWhy .nw')].map(e=>e.scrollWidth-e.clientWidth)"""))
                if w > 780: assert g['pop'][1] >= g['card'][3] and g['card'][5] <= 112, (name, w, g['card'])     # лист не растягивает шапку
                shot(pg, f'{png}_{w}.png', 760)
                assert not errs, (name, w, errs); pg.close()
        b.close()
    print('PASS: четвёртая строка шапки — карточка сегмента логина на любом юните; без сегмента (пусто, пробелы, null, нет seg) '
          'строки нет и места она не занимает; название = кнопка, клик/Enter/пробел открывают окно настроек; раскладка на 1440/768/420 '
          'без обрезки и наложений; описания сегмента: строка под названием (mr) и кнопка «Почему так?» (sd2) — по наличию текста, ⓘ нет; '
          'панель: клик (не наведение), полный текст, теги и «**» как текст, фокус в панели и обратно на кнопку, закрытие — повторный клик, '
          'клик мимо, Esc; перерисовка и перезагрузка; длинные тексты; две строки в окне настройки; шаг тура и его пропуск без цели')
finally:
    srv.shutdown(); srv.server_close()
