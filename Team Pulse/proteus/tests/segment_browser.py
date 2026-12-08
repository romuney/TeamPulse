"""Segment metrics (owner's decision 07.12-б): at login the segment's metrics are on and the rest are off; in «Настрой свой
дашборд» → «Метрики» the user can take «Всё», «По вашему сегменту» or any own set. Uses chart rows from review.cjs
(REVIEW_BROWSER_ROWS) with meta.seg added.
usage: python segment_browser.py rows.json
"""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import json, os, shutil, sys, threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
base = json.loads(Path(sys.argv[1]).read_text())
def rows_with(seg):
    r = json.loads(json.dumps(base)); m = json.loads(r[0]['j'])
    if seg is None: m.pop('seg', None)
    else: m['seg'] = seg
    r[0]['j'] = json.dumps(m, ensure_ascii=False); return r
PAGES = {
    'seg': rows_with({'u': '11', 's': 'middle_it', 'sd': 'Руководитель IT среднего звена', 'm': 'hc_total,turnover_y,hire,hire,ai_penetration,unknown_key'}),
    'braces': rows_with({'u': '11', 's': 'middle_it', 'sd': '', 'm': '{"hire","turnover_y"}'}),
    'garbage': rows_with({'u': '11', 's': 'middle_it', 'sd': '', 'm': '%%%;;'}),
    'empty': rows_with({'u': '11', 's': '', 'sd': '', 'm': ''}),
    'nometrics': rows_with({'u': '11', 's': 'line_ops', 'sd': 'Линейный', 'm': 'nothing_known'}),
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
        b = p.chromium.launch(headless=True, executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'), args=['--no-sandbox'])
        def open_page(name, q=''):
            pg = b.new_page(viewport={'width': 1440, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(f'http://127.0.0.1:{srv.server_port}/{name}.html?tour=0{q}'); pg.locator('#btnSetup').wait_for()
            return pg, errs
        on = lambda pg: sorted(pg.locator('#metricPick [data-mtoggle].on').evaluate_all('es=>es.map(e=>e.dataset.mtoggle)'))
        allk = lambda pg: sorted(pg.locator('#metricPick [data-mtoggle]').evaluate_all('es=>es.map(e=>e.dataset.mtoggle)'))
        # 1. segment: at login only the segment's known keys are on (hc_total is locked: always on, not a toggle)
        pg, errs = open_page('seg')
        assert 'hide=' not in pg.url
        pg.locator('#btnSetup').click()
        assert on(pg) == ['ai_penetration', 'hire', 'turnover_y'], on(pg)
        assert pg.locator('#optPreset .opt.on').inner_text() == 'По вашему сегменту'
        assert 'Руководитель IT среднего звена' not in pg.locator('#setupOvl').inner_text() and 'middle_it' not in pg.locator('#setupOvl').inner_text()
        # «Всё» + Apply: everything on, the link keeps it (hide= empty) and a reload of that link stays on «всё»
        pg.locator('#optPreset [data-mpreset="all"]').click(); pg.locator('#btnApply').click(); pg.wait_for_timeout(200)
        assert 'hide=&' in pg.url + '&', pg.url
        url = pg.url; pg.goto(url); pg.locator('#btnSetup').click()
        assert on(pg) == allk(pg), 'link with «всё» does not fall back to the segment'
        # own set: segment + one more metric by hand
        pg.locator('#optPreset [data-mpreset="seg"]').click(); pg.locator('[data-mtoggle="turnover_m"]').click()
        pg.locator('#btnApply').click(); pg.wait_for_timeout(200)
        pg.locator('#btnSetup').click()
        assert on(pg) == ['ai_penetration', 'hire', 'turnover_m', 'turnover_y'], on(pg)
        # «Сбросить» returns to the default — the segment set
        pg.locator('#btnReset').click()
        assert on(pg) == ['ai_penetration', 'hire', 'turnover_y'], on(pg)
        assert not errs, errs; pg.close()
        # 1б. other serialisations of the list are read; an unreadable list changes nothing
        pg, errs = open_page('braces'); pg.locator('#btnSetup').click()
        assert on(pg) == ['hire', 'turnover_y'], on(pg); assert not errs, errs; pg.close()
        # 2. a saved link with its own set (hide=…) wins over the segment
        pg, errs = open_page('seg', '&hide=hire')
        pg.locator('#btnSetup').click()
        assert 'hire' not in on(pg) and 'turnover_m' in on(pg), on(pg)
        assert not errs, errs; pg.close()
        # 3. empty segment, segment without known keys, dataset without seg: settings as before (all on, no segment preset)
        for name in ('empty', 'nometrics', 'old', 'garbage'):
            pg, errs = open_page(name)
            pg.locator('#btnSetup').click()
            assert on(pg) == allk(pg) and pg.locator('#optPreset [data-mpreset="seg"]').count() == 0, name
            assert not errs, (name, errs); pg.close()
        b.close()
    print('PASS: segment metrics on at login (known keys, locked untouched), «Всё» / segment / own set via settings and the '
          'link, reset back to the segment, saved link wins, empty / unknown / absent segment as before')
finally:
    srv.shutdown(); srv.server_close()
