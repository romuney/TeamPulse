"""Run against fixture_server.py (port 8767 or TP_PORT); Playwright + Chromium required.
29.12 (owner): weekly monitoring and leader segments are ported to this delivery — «Месяц | Неделя» with the «mw» rows of aux
and meta.seg of the core meta row; both are checked here against the stand's single chart on the same synthetic responses."""
from playwright.sync_api import sync_playwright
import json
import os

BASE = os.environ.get('TP_BASE', 'http://127.0.0.1:8767/')
TABS = ['onepager', 'structure', 'movement', 'turnover', 'hiring', 'tgrowth', 'monitor', 'office', 'ai', 'review']
# 29.12 (owner): weekly monitoring is ported — the «Неделя» model on Monitor (rows «mw» arrive with aux)
WEEKLY = 'JSON.stringify(window.TPDATA.monWeekly(window.TPDATA.reportLeaves(window.__pvtState.tp.S)))'
HIDDEN = 'JSON.stringify(window.__pvtState.tp.S.hiddenMetrics.slice().sort())'
TABS_ON = '[...document.querySelectorAll(".nav-i[data-tab]")].map(x=>x.dataset.tab)'
SEG_NOTE = '(document.querySelector("#segNote")||{innerText:""}).innerText.replace(/\\s+/g," ").trim()'


def main():
    with sync_playwright() as p:
        launch = {'headless': True}
        if os.environ.get('CHROMIUM_PATH'):
            launch['executable_path'] = os.environ['CHROMIUM_PATH']
        b = p.chromium.launch(**launch)
        errors = []

        def open_page(query=''):
            page = b.new_page(viewport={'width': 1440, 'height': 950})
            page.on('pageerror', lambda e: errors.append(e.stack))
            page.goto(BASE + '?' + query)
            page.wait_for_timeout(900)
            f = next(f for f in page.frames if 'c=dict' in f.url or 'c=all' in f.url)
            f.wait_for_selector('.nav-i[data-tab="onepager"]')
            return page, f

        def settled(f):
            f.wait_for_function('!document.querySelector(".chip.part") && !document.querySelector(".tp-busy")')

        def go(f, tab):
            f.locator('.nav-i[data-tab="'+tab+'"]').click()

        def compare(a, c, tabs=TABS):
            # Only obsolete availability copy differs. The weekly «Месяц | Неделя» switch is ported here (29.12)
            # and stays in the comparison. Keep every metric, chart label, table cell and conclusion in it.
            # tabs — what to walk (TABS; with a leader segment only the tabs the segment keeps on)
            def content(f):
                return f.locator('#view').evaluate('''e => {
                  const n=e.cloneNode(true);
                  n.querySelectorAll('.dev-note,.dev-tag,.in-chip.dev,.st-dev').forEach(x=>x.remove());
                  n.querySelectorAll('.op-stp').forEach(x=>{
                    if(/^(Метрика в разработке|Данные показателя не получены)/.test(x.textContent))x.remove();
                  });
                  return n.textContent.replace(/\\s+/g,' ').trim();
                }''')
            for tab in tabs:
                for f in [a, c]:
                    go(f, tab)
                assert content(a) == content(c), tab
                subs = a.locator('[data-subtab]').evaluate_all('(xs)=>[...new Set(xs.map(x=>x.dataset.subtab))]')
                for sub in subs:
                    for f in [a, c]:
                        f.locator('[data-subtab="'+sub+'"]').first.click()
                    assert content(a) == content(c), tab+'/'+sub

        # Real delivered minified JS in opaque iframes, staggered arrivals.
        page, f = open_page('delay=people:3000,flow:4500,aux:6000')
        f.evaluate('window.keepRoot=document.querySelector(".tp-overlay");window.keepView=document.querySelector("#view")')
        go(f, 'monitor')
        assert f.locator('.tp-core-preview .svgchart').count() == 2
        assert f.locator('.part-wait').count() == 1
        f.wait_for_function('window.TP_PARTS.have.people')
        assert f.locator('.part-wait').count() == 1, 'facts available; comparisons still await aux'
        f.evaluate('window.keepContent=document.querySelector("#view").firstElementChild')
        f.wait_for_function('window.TP_PARTS.have.flow')
        assert f.evaluate('window.keepContent===document.querySelector("#view").firstElementChild'), 'unrelated flow redrew monitor'
        settled(f)
        assert f.evaluate('keepRoot===document.querySelector(".tp-overlay")&&keepView===document.querySelector("#view")')
        single, sf = open_page('single=1')
        compare(f, sf)
        print('PASS: partial charts, stable root, unrelated flow, all tabs/subtabs match ordinary chart', flush=True)
        # 10.12: annual review is moved here. 29.12 (owner): weekly monitoring and leader segments are moved here too.
        go(f, 'review')
        assert f.evaluate('window.TPDATA.reviewData(window.TPDATA.reportLeaves(window.__pvtState.tp.S)).state') == 'ready'
        assert f.locator('#view .review-screen').count() == 1 and 'Eligible' in f.locator('#view').inner_text()
        # 10.12: no «звезда» in the selection — no star column in the grade/tenure/specialization tables
        cols = f.evaluate("""[0,1].map(s=>{const h=window.TPUI.ratingTable({title:'Грейд',kind:'grade',
            rows:[{name:'10',n:10,missing:2,cells:[1,2,3,2,s]},{name:'12',n:5,missing:1,cells:[0,1,2,1,0]}]});
            return [(h.match(/class="rv-h /g)||[]).length,(h.match(/<col>/g)||[]).length,/rv-nostar/.test(h)]})""")
        assert cols == [[4, 9, True], [5, 10, False]], cols
        go(f, 'monitor')
        go(sf, 'monitor')
        assert f.locator('[data-monper]').count() == 2, '«Месяц | Неделя» switch in the split delivery'
        assert sf.locator('[data-monper]').count() == 2, 'the single delivery keeps it'
        for fr in (f, sf):
            fr.locator('[data-monper="w"]').click()
        assert 'Неделя к неделе не сравнивается' in f.locator('#view').inner_text(), 'weekly mode is shown'
        weekly = f.evaluate(WEEKLY)
        assert weekly and weekly != 'null', 'weekly model is built from the «mw» rows of aux'
        assert weekly == sf.evaluate(WEEKLY), 'weekly model matches the ordinary chart'
        assert f.locator('[data-monper="w"]').get_attribute('aria-pressed') == 'true'
        for fr in (f, sf):
            fr.locator('[data-monper="m"]').click()
        assert f.locator('[data-monper="m"]').get_attribute('aria-pressed') == 'true', 'back to months'
        # no meta.seg in the response (an old dataset): no segment card, all metrics on — as in the ordinary chart.
        # (TPDATA.segSet(), not TPDATA.SEG: in this build the SEG name is pruned — nothing refers to it)
        assert not f.evaluate('window.TPDATA.segSet()'), 'no leader-segment preset without meta.seg'
        assert f.evaluate('window.TPDATA.activePreset(window.__pvtState.tp.S)') != 'seg', 'no active segment preset without meta.seg'
        assert f.evaluate(SEG_NOTE) == '' and sf.evaluate(SEG_NOTE) == '', 'no segment card without meta.seg'
        assert f.evaluate(HIDDEN) == sf.evaluate(HIDDEN), 'metric set without a segment matches the ordinary chart'
        print('PASS: review tab with data; weekly switch and «Неделя» match the ordinary chart; no segment without meta.seg', flush=True)

        # 29.12: weekly rows «mw» ride in aux. Until aux lands, Monitor stays in the preview state and has no
        # «Месяц | Неделя» switch at all — weeks cannot be switched on without their data; the switch comes with them.
        wp, wf = open_page('delay=people:800,flow:1200,aux:6000')
        go(wf, 'monitor')
        wf.wait_for_function('window.TP_PARTS.have.people')
        assert not wf.evaluate('window.TP_PARTS.have.aux'), 'fixture must exercise aux pending'
        assert wf.locator('.tp-core-preview,.part-wait').count() >= 1, 'preview until aux'
        assert wf.locator('[data-monper]').count() == 0, 'no weekly switch before its data (aux) arrives'
        wf.wait_for_function('window.TP_PARTS.have.aux && !window.__pvtState.tp.pending')
        wf.wait_for_selector('[data-monper="w"]').click()
        view = wf.locator('#view').inner_text()
        assert 'Неделя к неделе не сравнивается' in view and 'Нет недельных данных' not in view, view[:300]
        # The choice survives a new unit: while its parts are in flight the tab is a preview again (no weekly
        # numbers, no switch), then the weekly screen of the new unit returns with «Неделя» still on.
        # The moment «people of the new unit is here, its aux is not» is observed inside the page (every 25 ms):
        # in a slow single-process browser a round trip can be longer than the gap between people and aux,
        # and an assert made after a wait would miss it.
        wf.evaluate("""()=>{window.__obs=[];(function tick(){const P=window.TP_PARTS||{have:{}},R=window.TP_REAL;
          window.__obs.push([!!(R&&R.req[0]==='A'),!!P.have.people,!!P.have.aux,document.querySelectorAll('[data-monper]').length,
            window.__pvtState.tp.S.monPer]);if(window.__obs.length<600)setTimeout(tick,25)})()}""")
        wp.evaluate('DELAY.core=300;DELAY.people=1500;DELAY.flow=2500;DELAY.aux=3500')
        wf.locator('#btnSetup').click()
        wf.locator('[data-upick="T/A"]').click()
        wf.locator('#btnApply').click()
        wf.wait_for_function('["people","flow","aux"].every(k=>window.TP_PARTS.have[k]) && !window.__pvtState.tp.pending')
        mid = [o for o in wf.evaluate('window.__obs') if o[0] and o[1] and not o[2]]
        assert mid, 'people of the new unit must be ready before its aux (observed in the page)'
        assert all(o[3] == 0 and o[4] == 'w' for o in mid), mid[:3]   # no weekly numbers before aux; the choice is kept
        assert wf.locator('[data-monper="w"]').get_attribute('aria-pressed') == 'true', 'still «Неделя» for the new unit'
        assert 'Неделя к неделе не сравнивается' in wf.locator('#view').inner_text()
        wp.close()
        print('PASS: no weekly switch before aux; «Неделя» after aux; the choice survives a new unit without zeros', flush=True)

        # 29.12: the leader segment is ported. meta.seg rides in the meta row of core, and the report first runs only
        # when core has arrived — so the very first paint already shows the segment preset: the header card, the metric
        # set by default and the tabs the segment switches on/off. All of it matches the ordinary chart on the same response.
        sp, sf2 = open_page('rich=1&seg=1')
        op, of = open_page('single=1&rich=1&seg=1')
        settled(sf2); settled(of)
        seg = 'JSON.stringify(window.TPDATA.segSet())'
        assert sf2.evaluate(seg) and sf2.evaluate(seg) != 'null', 'segment preset is built from meta.seg of the core part'
        assert sf2.evaluate(seg) == of.evaluate(seg), 'segment preset matches the ordinary chart'
        assert sf2.evaluate(HIDDEN) == of.evaluate(HIDDEN), 'default metric set by segment matches the ordinary chart'
        preset = 'window.TPDATA.activePreset(window.__pvtState.tp.S)'
        assert preset and sf2.evaluate(preset) == of.evaluate(preset) == 'seg', 'segment preset is the active one'
        card_split, card_ord = sf2.evaluate(SEG_NOTE), of.evaluate(SEG_NOTE)
        assert card_split and card_split == card_ord, ('header segment card', card_split[:200], card_ord[:200])
        assert 'ВАШ СЕГМЕНТ' in card_split.upper() and 'Руководитель IT среднего звена' in card_split and 'Почему так?' in card_split, card_split[:200]   # innerText: caps as rendered
        assert sf2.evaluate(TABS_ON) == of.evaluate(TABS_ON), 'tabs by segment match the ordinary chart'
        # the admin's own segment (turnover_y, regret) has no AI metric — the AI tab is off in both charts;
        # the AI-by-segment case (login aiuser) is covered by segment.py
        assert 'review' in sf2.evaluate(TABS_ON) and 'ai' not in sf2.evaluate(TABS_ON), sf2.evaluate(TABS_ON)
        compare(sf2, of, sf2.evaluate(TABS_ON))
        # the setup window: the segment block with the preset on, as in the ordinary chart
        for fr in (sf2, of):
            fr.locator('#btnSetup').click()
        assert sf2.locator('#segPick .seg-pick.on').count() == 1, 'segment block in the setup window'
        assert 'Руководитель IT среднего звена' in sf2.locator('#segPick').inner_text()
        for fr in (sf2, of):
            fr.locator('#btnCancel, [data-close]').first.click()
        assert not errors, json.dumps(errors, ensure_ascii=False)
        sp.close(); op.close()
        print('PASS: leader segment at first paint — preset, metric set, header card, tabs and all screens match the ordinary chart', flush=True)

        # Applying a new unit on Monitor: core alone must not reset the old view;
        # core+people unlock it before flow/aux arrive.
        go(f, 'monitor')
        page.evaluate('DELAY.core=300;DELAY.people=2200;DELAY.flow=6000;DELAY.aux=7000')
        f.locator('#btnSetup').click()
        f.locator('[data-upick="T/A"]').click()
        f.locator('#btnApply').click()
        page.wait_for_timeout(800)
        assert f.locator('.tp-busy').count() == 1
        assert f.evaluate('keepRoot===document.querySelector(".tp-overlay")'), 'core applied before monitor ready'
        f.wait_for_function('!document.querySelector(".tp-busy") && window.TP_REAL.req[0]==="A"')
        assert f.locator('.nav-i.active').get_attribute('data-tab') == 'monitor'
        assert f.locator('.part-wait').count() == 1, 'new-unit facts ready before comparisons'
        assert not f.evaluate('window.TP_PARTS.have.flow || window.TP_PARTS.have.aux')
        assert f.evaluate('window.TPDATA.lastVal(window.TPDATA.reportLeaves(window.__pvtState.tp.S),"hc_total")') == 40
        f.evaluate('window.filterRoot=document.querySelector(".tp-overlay")')
        # Keep settings open while remaining responses arrive.
        f.locator('#btnSetup').click()
        page.wait_for_timeout(5500)
        assert f.locator('#btnApply').is_visible()
        assert f.evaluate('filterRoot===document.querySelector(".tp-overlay")')
        f.locator('#btnApply').click()
        settled(f)
        filtered, ff = open_page('single=1&unit=A')
        compare(f, ff)
        print('PASS: Monitor filter waits only core+people, 40 people shown, settings retained, filtered parity', flush=True)

        # Regression: the late response of an earlier selection cannot undo B.
        race, rf = open_page()
        settled(rf)
        go(rf, 'monitor')
        def choose(unit, delay):
            race.evaluate('(d)=>{DELAY.core=d;DELAY.people=d;DELAY.flow=d;DELAY.aux=d}', delay)
            rf.locator('#btnSetup').click()
            rf.locator('[data-upick="T/'+unit+'"]').click()
            rf.locator('#btnApply').click()
        choose('A', 3500)
        race.wait_for_timeout(300)
        choose('B', 700)
        rf.wait_for_function('window.TP_REAL.req[0]==="B" && !window.__pvtState.tp.pending')
        race.wait_for_timeout(3500)
        assert rf.evaluate('window.TP_REAL.req[0]') == 'B'
        assert rf.evaluate('window.TPDATA.lastVal(window.TPDATA.reportLeaves(window.__pvtState.tp.S),"hc_total")') == 60
        # A new active tab uses data already received; it need not await people.
        nav, nf = open_page()
        settled(nf)
        go(nf, 'monitor')
        nav.evaluate('DELAY.core=200;DELAY.people=5000;DELAY.flow=6000;DELAY.aux=7000')
        nf.locator('#btnSetup').click()
        nf.locator('[data-upick="T/A"]').click()
        nf.locator('#btnApply').click()
        nav.wait_for_timeout(700)
        go(nf, 'onepager')
        nf.wait_for_function('window.TP_REAL.req[0]==="A" && !window.__pvtState.tp.pending', timeout=1500)
        assert not nf.evaluate('window.TP_PARTS.have.people')
        # Return to the already displayed B while A is pending (same core hash).
        choose('A', 3500)
        race.wait_for_timeout(300)
        choose('B', 700)
        rf.wait_for_function('!window.__pvtState.tp.pending', timeout=1500)
        race.wait_for_timeout(3500)
        assert rf.evaluate('window.TP_REAL.req[0]') == 'B'
        print('PASS: late old filter ignored; changing active tab immediately rechecks readiness', flush=True)

        focus, fof = open_page('delay=aux:4500')
        fof.wait_for_function('window.TP_PARTS.have.people && window.TP_PARTS.have.flow')
        go(fof, 'monitor')
        fof.locator('[data-tsearch]').fill('Отдел')
        fof.locator('[data-tsearch]').evaluate('(e)=>{e.focus();e.setSelectionRange(2,4)}')
        settled(fof)
        assert fof.evaluate('document.activeElement.hasAttribute("data-tsearch")')
        assert fof.evaluate('[document.activeElement.selectionStart,document.activeElement.selectionEnd]') == [2,4]
        # Reading a core chart must not be replaced by another layout mid-scroll.
        reading, readf = open_page('delay=people:4500,flow:5000,aux:5500')
        reading.set_viewport_size({'width': 1440, 'height': 700})
        reading.wait_for_timeout(150)
        go(readf, 'monitor')
        readf.evaluate('window.readChart=document.querySelector(".tp-core-preview .panel");document.querySelector(".tp-overlay").scrollTop=240;window.readTop=readChart.getBoundingClientRect().top')
        assert readf.evaluate('document.querySelector(".tp-overlay").scrollTop') > 80
        readf.wait_for_selector('[data-tp-details]', timeout=7000, state='attached')
        assert readf.evaluate('readChart===document.querySelector(".tp-core-preview .panel")')
        assert readf.evaluate('Math.abs(readChart.getBoundingClientRect().top-readTop)') < 3
        assert readf.locator('[data-tp-details]').evaluate('(e)=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}')
        readf.locator('[data-tp-details]').click()
        assert readf.locator('.tp-core-preview').count() == 0
        assert readf.locator('.nav-i.active').get_attribute('data-tab') == 'monitor'
        print('PASS: search focus/selection and scrolled chart preserved during background updates', flush=True)

        keyboard, kf = open_page('delay=aux:3500')
        kf.locator('#op-movement button').focus()
        settled(kf)
        assert kf.evaluate('!!document.activeElement.closest("#op-movement")'), 'background replaced keyboard focus'
        assert kf.locator('.tp-quick-table,[data-tp-details]').count() == 0
        assert kf.locator('.op-keep .mtable').count() > 0
        print('PASS: normal One-pager and keyboard focus retained during automatic updates', flush=True)

        # Timeout is visible; available charts remain useful.
        missing, mf = open_page('drop=people')
        go(mf, 'monitor')
        assert mf.locator('.tp-core-preview .svgchart').count() == 2
        go(mf, 'ai')
        # aux normally arrives quickly; a dedicated absent-aux page checks wording.
        noai, af = open_page('drop=aux')
        go(af, 'ai')
        assert 'Готовые показатели уже доступны' not in af.locator('#view').inner_text()
        assert 'Загружаю данные' in af.locator('.part-wait').inner_text()
        go(mf, 'monitor')
        mf.wait_for_selector('.part-wait.late', timeout=25000)
        assert 'Не удалось загрузить подробности' in mf.locator('.part-wait.late').inner_text()
        assert mf.locator('.tp-core-preview .svgchart').count() == 2
        print('PASS: missing response reports error without hiding available metrics', flush=True)

        stale, stf = open_page('stale=people')
        settled(stf)
        masks = stale.evaluate('window.__stand.masks')
        assert len(masks) == 1 and any(m['column'] == 'tp_nonce' for m in masks[0])
        assert not stf.evaluate('window.TP_PARTS.mixed')
        assert not errors, json.dumps(errors, ensure_ascii=False)
        print('PASS: stale cache repaired; no browser errors', flush=True)
        b.close()


if __name__ == '__main__':
    main()
