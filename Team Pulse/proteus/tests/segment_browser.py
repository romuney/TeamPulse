"""Segment checkboxes in «Настрой свой дашборд» → «Метрики» (owner's decision 07.12: only the settings draft is prefilled,
the report changes after «Применить»). Uses chart rows from review.cjs (REVIEW_BROWSER_ROWS) with meta.seg added.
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
    'seg': rows_with({'u': '11', 's': 'middle_it', 'sd': 'Руководитель IT среднего звена', 'm': 'hc_total,turnover_y,hire,ai_penetration,unknown_key'}),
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
        # 1. segment: first opening — only suggested (known keys) checked; locked ones stay on (disabled); preset highlighted
        pg, errs = open_page('seg')
        cards0 = pg.locator('#view').inner_text()
        pg.locator('#btnSetup').click()
        assert on(pg) == ['ai_penetration', 'hire', 'turnover_y'], on(pg)        # hc_total is locked: always on, not a toggle
        assert pg.locator('#optPreset .opt.on').inner_text() == 'По вашему сегменту'
        assert 'Руководитель IT среднего звена' in pg.locator('#metricCount').inner_text()
        # close without applying: the report is unchanged; reopening keeps the current (applied) set — no second prefill
        pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
        assert 'hide=' not in pg.url and pg.locator('#view').inner_text() == cards0
        pg.locator('#btnSetup').click()
        assert on(pg) == allk(pg), 'second opening in the session does not prefill again'
        # apply the segment preset by hand: the report follows («Применить»)
        pg.locator('#optPreset [data-mpreset="seg"]').click(); pg.locator('#btnApply').click(); pg.wait_for_timeout(200)
        assert 'hide=' in pg.url
        assert not errs, errs; pg.close()
        # 2. a saved link with its own set (hide=…) wins over the segment
        pg, errs = open_page('seg', '&hide=hire')
        pg.locator('#btnSetup').click()
        assert 'hire' not in on(pg) and 'turnover_m' in on(pg), on(pg)
        assert not errs, errs; pg.close()
        # 3. empty segment, segment without known keys, dataset without seg: settings as before (all on, no segment preset)
        for name in ('empty', 'nometrics', 'old'):
            pg, errs = open_page(name)
            pg.locator('#btnSetup').click()
            assert on(pg) == allk(pg) and pg.locator('#optPreset [data-mpreset="seg"]').count() == 0, name
            assert not errs, (name, errs); pg.close()
        b.close()
    print('PASS: segment metrics — first settings opening prefilled (known keys, locked untouched), report unchanged until '
          'Apply, no second prefill, saved link wins, empty / unknown / absent segment as before')
finally:
    srv.shutdown(); srv.server_close()
