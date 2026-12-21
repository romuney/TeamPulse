"""18.12: «Смотреть как пользователь» учитывает сегментацию. Собранный чарт единой поставки (файл 3) на синтетическом ответе
fixture_server раздельной поставки; датасет имитируется: ответ выбирается по логину из кросс-фильтра as_f, meta.as и meta.seg —
как их отдал бы датасет глазами этого логина (me()).
Проверяет: вкладки (меню слева) и галочки метрик — как при входе выбранного логина (метрики его сегмента; сегмента нет — всё);
чип «Сегмент: …» рядом с «Глазами: логин» и строка в окне настройки; при «Вернуться к себе» — свой набор администратора.
usage: python as_segment_browser.py   (CHROMIUM_PATH — необязательный путь к браузеру)
"""
import json, os, runpy, shutil, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
fx = runpy.run_path(str(ROOT / 'Поставка — TeamPulse Hub (по частям)' / 'tests' / 'fixture_server.py'))
chart = next((ROOT / 'Поставка — TeamPulse Hub').glob('3. *.js')).read_text()

SEGS = {
    '': {'u': 'R', 's': 'top', 'sd': 'Топ-руководитель', 'm': 'turnover_y,regret'},       # сам администратор
    'ivanov': {'u': 'A', 's': 'hiring_lead', 'sd': 'Руководитель с активным наймом', 'm': 'hire,vac_open'},
    'petrov': {'u': '', 's': '', 'sd': '', 'm': ''},                                        # не руководитель
    'sidorov': {'u': 'A', 's': 'line', 'sd': '', 'm': 'nothing_known'},                    # сегмент без известных метрик
    'aiuser': {'u': 'A', 's': 'ai_lead', 'sd': 'Руководитель AI-направления', 'm': 'hire,ai__wau'},  # ключ как в ТЗ: ai__wau
}
def response(login):
    rows = fx['dataset']('all', [], rich=True)
    for r in rows:
        if r['role'] == 'meta':
            m = json.loads(r['j']); m['adm'] = 1; m['as'] = login; m['seg'] = SEGS[login]
            r['j'] = json.dumps(m, ensure_ascii=False)
    return rows
js = lambda v: json.dumps(v, ensure_ascii=False).replace('<', '\\u003c')
frame = """<!doctype html><meta charset=utf-8><style>*{box-sizing:border-box}body{margin:0}#cell{height:100vh}</style>
<div id=cell _echarts_instance_="preview"></div><script>
const renderChart=new Function('data','applyCrossFilter',SOURCE);
const responses=RESPONSES;
function apply(mask){
  const as=((mask||[]).find(x=>x.column==='as_f')||{value:['']}).value[0]||'';
  window.requestCount=(window.requestCount||0)+1;window.lastAs=as;
  setTimeout(()=>renderChart(responses[as],apply),120);
}
apply([]);
</script>""".replace('SOURCE', js(chart)).replace('RESPONSES', js({k: response(k) for k in SEGS}))

# внешняя страница — по http (как борд): у srcdoc-песочницы на about:blank Chromium падает (site_instance_impl: has_site_)
OUTER = ('<!doctype html><meta charset=utf-8><body style="margin:0"><iframe sandbox="allow-scripts" style="display:block;width:100%;height:100vh;border:0">'
         '</iframe><script>document.querySelector("iframe").srcdoc=' + js(frame) + ';</script>').encode()
class H(BaseHTTPRequestHandler):
    def do_GET(s): s.send_response(200); s.send_header('Content-Type', 'text/html; charset=utf-8'); s.end_headers(); s.wfile.write(OUTER)
    def log_message(s, *a): pass
srv = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('google-chrome'), args=['--no-sandbox'])
    pg = b.new_page(viewport={'width': 1440, 'height': 960}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(f'http://127.0.0.1:{srv.server_port}/')
    ch = pg.frame_locator('iframe')
    expect(ch.locator('#btnSetup')).to_be_visible()
    fr = pg.frames[1]
    tabs = lambda: ch.locator('#navBlocks [data-tab]').evaluate_all('es=>es.map(e=>e.dataset.tab)')
    on = lambda: sorted(ch.locator('#metricPick [data-mtoggle].on').evaluate_all('es=>es.map(e=>e.dataset.mtoggle)'))
    allk = lambda: sorted(ch.locator('#metricPick [data-mtoggle]').evaluate_all('es=>es.map(e=>e.dataset.mtoggle)'))
    def settle(login):
        fr.wait_for_function('a=>window.TP_REAL&&TP_REAL.asLogin===a&&!__pvtState.tp.pending', arg=login)
        pg.wait_for_timeout(150)
    def view_as(login):
        ch.locator('#btnSetup').click(); ch.locator('#asQ').fill(login); ch.locator('[data-asgo]').click(); settle(login)
    def setup_on():
        ch.locator('#btnSetup').click(); r = on(); a = allk(); ch.locator('#btnCancel, [data-close]').first.click(); return r, a

    # 0. свой вход: метрики своего сегмента; администратор берёт «Всё» — свой набор
    settle('')
    tabs_admin_seg = tabs()
    assert ch.locator('.chip.as').count() == 0, 'вне «Смотреть как» чипов нет'
    ch.locator('#btnSetup').click(); assert on() == ['regret', 'turnover_y'], on()
    ch.locator('#optPreset [data-mpreset="all"]').click(); ch.locator('#btnApply').click(); pg.wait_for_timeout(300)
    tabs_all = tabs()
    assert len(tabs_all) > len(tabs_admin_seg), (tabs_all, tabs_admin_seg)

    # 1. глазами ivanov: вкладки и метрики его сегмента, чип с сегментом
    view_as('ivanov')
    assert 'turnover' not in tabs() and 'hiring' in tabs(), tabs()
    r, a = setup_on(); assert r == ['hire', 'vac_open'], r
    # 18.12-б: юнит отчёта (по умолчанию — R) не совпадает с юнитом сегмента (A) — строка про настройку всё равно с сегментом
    assert fr.evaluate('TPDATA.REAL.pick.path("A")') != fr.evaluate('TPDATA.DEFAULT_STATE.unit')
    expect(ch.locator('#segNote .seg-n')).to_have_text('Руководитель с активным наймом')
    # 21.12, карточка в шапке: число метрик и вкладок набора сегмента; меню — «Для вашего сегмента» и «Ещё N вкладок выключено»
    expect(ch.locator('#segNote .seg-m')).to_have_text('Под сегмент включено 4 метрики на 4 вкладках')   # 2 обязательные + hire, vac_open; вкладки как в меню, с ревью
    expect(ch.locator('#navBlocksH')).to_have_text('Для вашего сегмента')
    expect(ch.locator('#navOff .nav-off')).to_contain_text('выключен')
    # «Изменить набор» — окно настройки; набор сегмента — блоком над остальными наборами, «Определили по» нет
    ch.locator('#segNote [data-setup="met"]').click(); expect(ch.locator('#setupOvl')).not_to_have_class('ovl hidden')
    pre = lambda: ch.locator('#optPreset [data-mpreset].on').evaluate_all('es=>es.map(e=>e.dataset.mpreset)')
    sp = ch.locator('#segPick .seg-pick')
    expect(sp.locator('.seg-n')).to_have_text('Руководитель с активным наймом')
    assert 'on' in sp.get_attribute('class') and ch.locator('#optPreset [data-mpreset="seg"]').count() == 0
    expect(sp.locator('.sp-st.ok')).to_contain_text('Сейчас показан набор вашего сегмента — 4 метрики')
    assert 'Определили' not in sp.inner_text()
    assert ch.locator('#metricPick [data-mtoggle="hire"] .mp-seg').count() == 1 and ch.locator('#metricPick [data-mtoggle="regret"] .mp-seg').count() == 0
    ch.locator('#optPreset [data-mpreset="all"]').click(); assert pre() == ['all'] and on() == allk()
    expect(sp.locator('.sp-st.ch')).to_contain_text('+')
    sp.locator('[data-mpreset="seg"]').click(); assert on() == ['hire', 'vac_open'], on()
    ch.locator('#metricPick [data-mtoggle="hire"]').click(); ch.locator('#metricPick [data-mtoggle="regret"]').click()
    expect(sp.locator('.sp-st.ch')).to_contain_text('Набор изменён: −1 метрика сегмента, +1 своя')
    sp.locator('[data-mpreset="seg"]').click(); expect(sp.locator('.sp-st.ok')).to_be_visible()
    ch.locator('#btnApply').click(); pg.wait_for_timeout(300)
    assert 'turnover' not in tabs() and 'hiring' in tabs(), tabs()
    assert fr.evaluate('TPDATA.activePreset({hiddenMetrics:__pvtState.tp.S.hiddenMetrics})') == 'seg'
    seg = ch.locator('.chip.as.seg')
    expect(seg).to_have_text('Сегмент: Руководитель с активным наймом')
    if os.getenv('SHOT'):
        seg.hover(); pg.wait_for_timeout(400); pg.screenshot(path=os.getenv('SHOT'), clip={'x': 0, 'y': 0, 'width': 1440, 'height': 420})
    tip = seg.get_attribute('data-tip')
    assert 'hiring_lead' in tip and 'метрики сегмента' in tip and 'Найм' in tip, tip
    assert 'Текучесть' not in tip.split('видны вкладки')[1], tip
    ch.locator('#btnSetup').click()
    expect(ch.locator('#asNow')).to_contain_text('сегмент: Руководитель с активным наймом')
    ch.locator('#btnCancel, [data-close]').first.click()
    # «Сбросить фильтры» в чужих глазах — к набору ЕГО сегмента
    ch.locator('#btnSetup').click(); ch.locator('#optPreset [data-mpreset="all"]').click(); ch.locator('#btnReset').click()
    assert on() == ['hire', 'vac_open'], on(); ch.locator('#btnCancel, [data-close]').first.click()

    # 2. глазами petrov (не руководитель): все вкладки, «не определён»
    view_as('petrov')
    assert tabs() == tabs_all, tabs()
    r, a = setup_on(); assert r == a, 'без сегмента — всё'
    expect(ch.locator('.chip.as.seg')).to_have_text('Сегмент: не определён')
    ch.locator('#btnSetup').click(); assert ch.locator('#optPreset [data-mpreset="seg"]').count() == 0 and ch.locator('#segPick .seg-pick').count() == 0, 'без сегмента набора нет'
    ch.locator('#btnCancel, [data-close]').first.click()
    assert 'сегмент' not in ch.locator('#segNote').inner_text()
    assert 'не руководитель' in ch.locator('.chip.as.seg').get_attribute('data-tip')

    # 3. глазами sidorov (сегмент без известных метрик): все вкладки, код сегмента и пояснение
    view_as('sidorov')
    assert tabs() == tabs_all, tabs()
    expect(ch.locator('.chip.as.seg')).to_have_text('Сегмент: line')
    assert 'Рекомендованных метрик у сегмента нет' in ch.locator('.chip.as.seg').get_attribute('data-tip')

    # 4. снова ivanov после другого логина — опять его набор; затем «Вернуться к себе» — свой «Всё»
    view_as('ivanov'); assert 'turnover' not in tabs(), tabs()
    ch.locator('.chip.as [data-asoff]').click(); settle('')
    assert tabs() == tabs_all, ('свой набор администратора не вернулся', tabs())
    assert ch.locator('.chip.as').count() == 0
    r, a = setup_on(); assert r == a, r
    # свой сегмент администратора: пресет — его ключи, строка — его описание
    ch.locator('#btnSetup').click(); ch.locator('#segPick [data-mpreset="seg"]').click(); assert on() == ['regret', 'turnover_y'], on()
    ch.locator('#btnCancel, [data-close]').first.click()
    expect(ch.locator('#segNote .seg-n')).to_have_text('Топ-руководитель')

    # 18.12-в, «AI инструменты»: вкладка — по галочкам своих графиков и по сегменту
    assert 'ai' not in tabs_admin_seg, 'у сегмента администратора нет метрик AI — вкладки нет'
    assert 'ai' in tabs_all and 'review' in tabs_all
    view_as('ivanov'); assert 'ai' not in tabs() and 'review' in tabs(), tabs()     # в сегменте нет AI; ревью — всегда
    view_as('aiuser'); assert 'ai' in tabs(), tabs()                                  # ai__wau в сегменте
    ch.locator('#btnSetup').click()
    st = lambda k: 'on' in (ch.locator(f'#metricPick [data-mtoggle="{k}"]').get_attribute('class') or '')
    assert st('ai_wau') and not st('ai_penetration'), 'галочки AI — по сегменту'
    ch.locator('#btnCancel, [data-close]').first.click()
    ch.locator('#navBlocks [data-tab="ai"]').click(); pg.wait_for_timeout(200)
    assert fr.evaluate('__pvtState.tp.S.tab') == 'ai'
    def toggle(*keys):
        ch.locator('#btnSetup').click()
        for k in keys: ch.locator(f'#metricPick [data-mtoggle="{k}"]').click()
        ch.locator('#btnApply').click(); pg.wait_for_timeout(300)
    toggle('ai_wau')                                                                  # ни одной галочки AI
    assert 'ai' not in tabs() and fr.evaluate('__pvtState.tp.S.tab') == 'onepager', (tabs(), 'активная AI → One-pager')
    toggle('ai_penetration'); assert 'ai' in tabs(), 'одна галочка — вкладка есть'
    ch.locator('#btnSetup').click(); assert st('ai_penetration') and not st('ai_wau'), 'состояние галочек сохранилось'
    ch.locator('#btnCancel, [data-close]').first.click()
    toggle('ai_wau'); assert 'ai' in tabs()                                           # обе
    ch.locator('#navBlocks [data-tab="ai"]').click(); pg.wait_for_timeout(200)
    expect(ch.locator('#view')).to_contain_text('Проникновение AI по неделям')
    ch.locator('.chip.as [data-asoff]').click(); settle('')

    # 5. открытая вкладка, которой у сегмента нет, уводит на One-pager без ошибок
    ch.locator('#navBlocks [data-tab="turnover"]').click()
    view_as('ivanov')
    assert not ch.locator('#navBlocks [data-tab="turnover"]').count()
    assert not errs, errs
    b.close()
srv.shutdown()
print('PASS: AI — по своим галочкам и сегменту (ни одной — нет вкладки и уход на One-pager, одна — есть), ревью всегда; '
      '«Смотреть как»: вкладки и метрики — по сегменту выбранного логина (нет сегмента или ключей — всё), чип «Сегмент: …» '
      'с кодом, юнитом и вкладками, строка в окне настройки, «Сбросить» — к его сегменту, возврат к себе — свой набор')
