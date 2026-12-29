"""Leader segment in the prod (split) delivery against fixture_server.py (port 8767 or TP_BASE); Playwright + Chromium.

29.12 (owner): leader segments are ported here. meta.seg rides in the meta row of the core part; «Смотреть как
пользователем» asks the dataset through another login's eyes (the cross-filter as_f), and parts of different viewers do
not merge. Every step runs on the same synthetic responses in the stand's single chart (single=1) and the state is
compared: metric set, preset, tabs, header card, the chip of the viewed login. The absolute expectations are those of
the stand's as_segment_browser.py. Start fixture_server.py first.
"""
import json
import os
from playwright.sync_api import sync_playwright

BASE = os.environ.get('TP_BASE', 'http://127.0.0.1:8767/')
OWN = 'Руководитель IT среднего звена'            # the admin's own segment (login '' in the fixture)
STATE = """() => {
  const t=(sel)=>{const e=document.querySelector(sel);return e?e.innerText.replace(/\\s+/g,' ').trim():''};
  return {as:window.TP_REAL.asLogin || '', tabs:[...document.querySelectorAll('.nav-i[data-tab]')].map(x=>x.dataset.tab),
    hidden:window.__pvtState.tp.S.hiddenMetrics.slice().sort(),
    preset:window.TPDATA.activePreset(window.__pvtState.tp.S), seg:window.TPDATA.segSet(),
    card:t('#segNote'), navH:t('#navBlocksH'), chip:t('.chip.as'),
    chipTip:(document.querySelector('.chip.as.seg')||{getAttribute:()=>''}).getAttribute('data-tip') || '',
    cardName:t('#segNote .seg-n'), cardCount:t('#segNote .seg-m')};
}"""
ON = "[...document.querySelectorAll('#metricPick [data-mtoggle].on')].map(e=>e.dataset.mtoggle).sort()"
ALL = "[...document.querySelectorAll('#metricPick [data-mtoggle]')].map(e=>e.dataset.mtoggle).sort()"
VIEW = """e => {const n=e.cloneNode(true);
  n.querySelectorAll('.dev-note,.dev-tag,.in-chip.dev,.st-dev').forEach(x=>x.remove());
  return n.textContent.replace(/\\s+/g,' ').trim();}"""


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        errors = []

        def open_page(query):
            page = browser.new_page(viewport={'width': 1440, 'height': 950})
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(BASE + '?' + query)
            frame = next(f for f in page.frames if 'c=dict' in f.url or 'c=all' in f.url)
            frame.wait_for_selector('.nav-i[data-tab="onepager"]')
            return page, frame

        sp, split = open_page('rich=1&seg=1')
        op, ordinary = open_page('single=1&rich=1&seg=1')
        frames = [split, ordinary]

        def settle(login):
            for frame in frames:
                frame.wait_for_function('a=>window.TP_REAL&&TP_REAL.asLogin===a&&!__pvtState.tp.pending', arg=login)
                frame.wait_for_function("!window.TP_PARTS || ['people','flow','aux'].every(k=>window.TP_PARTS.have[k])")

        def same(label, what=None):
            a = dict(split.evaluate(STATE)); b = dict(ordinary.evaluate(STATE))
            if what:
                a = {k: a[k] for k in what}; b = {k: b[k] for k in what}
            assert a == b, (label, 'split != single', json.dumps(a, ensure_ascii=False)[:400], json.dumps(b, ensure_ascii=False)[:400])
            return a

        def view_as(login):
            for frame in frames:
                frame.locator('#btnSetup').click()
                frame.locator('#asQ').fill(login)
                frame.locator('[data-asgo]').click()
            settle(login)

        def setup_on():
            """open the setup window, read the toggles, close it — on both charts"""
            out = []
            for frame in frames:
                frame.locator('#btnSetup').click()
                out.append((frame.evaluate(ON), frame.evaluate(ALL)))
                frame.locator('#btnCancel, [data-close]').first.click()
            assert out[0] == out[1], ('setup toggles', out)
            return out[0]

        def screens(label):
            tabs = ordinary.evaluate("[...document.querySelectorAll('.nav-i[data-tab]')].map(x=>x.dataset.tab)")
            for tab in tabs:
                for frame in frames:
                    frame.locator('.nav-i[data-tab="'+tab+'"]').click()
                assert split.locator('#view').evaluate(VIEW) == ordinary.locator('#view').evaluate(VIEW), label + ' ' + tab
            return len(tabs)

        # 0. own entry: the metrics of the own segment; the admin takes «Всё» — the own set
        settle('')
        tabs_admin_seg = same('own entry')['tabs']
        assert 'review' in tabs_admin_seg and 'ai' not in tabs_admin_seg, ('the own segment has no AI metric — no AI tab', tabs_admin_seg)
        assert split.locator('.chip.as').count() == 0, 'no viewer chips outside «Смотреть как»'
        on, allk = setup_on()
        assert on == ['regret', 'turnover_y'], on
        assert split.locator('#segNote .seg-n').inner_text() == OWN
        n = screens('own segment')
        for frame in frames:
            frame.locator('#btnSetup').click()
            frame.locator('#optPreset [data-mpreset="all"]').click()
            frame.locator('#btnApply').click()
        settle('')
        tabs_all = same('own «Всё»')['tabs']
        assert len(tabs_all) > len(tabs_admin_seg), (tabs_all, tabs_admin_seg)

        # 1. through ivanov's eyes: the tabs and metrics of his segment, the chip with his segment
        view_as('ivanov')
        st = same('ivanov')
        assert 'turnover' not in st['tabs'] and 'hiring' in st['tabs'] and 'ai' not in st['tabs'] and 'review' in st['tabs'], st['tabs']
        on, _ = setup_on()
        assert on == ['hire', 'vac_open'], on
        assert split.locator('#segNote .seg-n').inner_text() == 'Руководитель с активным наймом'
        assert split.locator('#segNote .seg-m').inner_text() == 'Под сегмент включено 4 метрики на 4 вкладках'
        nav_h = [f.locator('#navBlocksH').inner_text().replace('\n', ' ').strip().upper() for f in frames]   # innerText: caps as rendered
        assert nav_h[0] == nav_h[1] and 'ДЛЯ ВАШЕГО СЕГМЕНТА' in nav_h[0], ('nav heading', nav_h)
        assert 'выключен' in split.locator('#navOff .nav-off').inner_text()
        chip = ' '.join(split.locator('.chip.as.seg').inner_text().split())
        assert 'Сегмент: Руководитель с активным наймом' in chip, ('viewer chip', chip)
        assert 'hiring_lead' in st['chipTip'] and 'метрики сегмента' in st['chipTip'], st['chipTip'][:200]
        # the setup window: the viewed login's line with his segment, the segment set as a block above the other sets, the preset on
        as_now = []
        for frame in frames:
            frame.locator('#btnSetup').click()
            as_now.append(' '.join(frame.locator('#asNow').inner_text().split()).lower())
        assert as_now[0] == as_now[1] and 'сегмент: руководитель с активным наймом' in as_now[0], ('setup window, viewed login line', as_now)
        assert split.locator('#segPick .seg-pick.on').count() == 1
        assert split.locator('#segPick .seg-pick .seg-n').inner_text() == 'Руководитель с активным наймом'
        assert 'Сейчас показан набор вашего сегмента — 4 метрики' in split.locator('#segPick .sp-st.ok').inner_text()
        assert split.locator('#optPreset [data-mpreset="seg"]').count() == 0
        assert split.locator('#metricPick [data-mtoggle="hire"] .mp-seg').count() == 1
        assert split.locator('#metricPick [data-mtoggle="regret"] .mp-seg').count() == 0
        for frame in frames:
            frame.locator('#btnCancel, [data-close]').first.click()
        screens('ivanov')

        # 2. through petrov's eyes (not a leader): all tabs, «не определён»
        view_as('petrov')
        st = same('petrov')
        assert st['tabs'] == tabs_all, st['tabs']
        on, allk = setup_on()
        assert on == allk, 'without a segment — everything is on'
        chip = ' '.join(split.locator('.chip.as.seg').inner_text().split())
        assert 'Сегмент: не определён' in chip, ('viewer chip, not a leader', chip)
        assert 'сегмент' not in split.locator('#segNote').inner_text().lower()
        assert 'не руководитель' in st['chipTip']
        for frame in frames:
            frame.locator('#btnSetup').click()
        assert split.locator('#optPreset [data-mpreset="seg"]').count() == 0 and split.locator('#segPick .seg-pick').count() == 0
        for frame in frames:
            frame.locator('#btnCancel, [data-close]').first.click()
        screens('petrov')

        # 3. through sidorov's eyes (a segment without known metrics): all tabs, the segment code and the explanation
        view_as('sidorov')
        st = same('sidorov')
        assert st['tabs'] == tabs_all, st['tabs']
        chip = ' '.join(split.locator('.chip.as.seg').inner_text().split())
        assert 'Сегмент: line' in chip, ('viewer chip, segment without metrics', chip)
        assert 'Рекомендованных метрик у сегмента нет' in st['chipTip']

        # 4. through aiuser's eyes: the segment with an AI key — the AI tab is on
        view_as('aiuser')
        st = same('aiuser')
        assert 'ai' in st['tabs'] and 'review' in st['tabs'] and 'turnover' not in st['tabs'], st['tabs']
        assert split.locator('#segNote .seg-n').inner_text() == 'Руководитель AI-направления'
        n += screens('aiuser')

        # 5. ivanov again after another login — his set again; then «Вернуться к себе» — the own «Всё»
        view_as('ivanov')
        assert 'turnover' not in same('ivanov again')['tabs']
        for frame in frames:
            frame.locator('.chip.as [data-asoff]').click()
        settle('')
        st = same('back to own')
        assert st['tabs'] == tabs_all, ('the admin\'s own set did not return', st['tabs'])
        assert split.locator('.chip.as').count() == 0
        on, allk = setup_on()
        assert on == allk, on
        # the admin's own segment: the preset holds its keys, the card shows its description
        for frame in frames:
            frame.locator('#btnSetup').click()
            frame.locator('#segPick [data-mpreset="seg"]').click()
        assert split.evaluate(ON) == ['regret', 'turnover_y'], split.evaluate(ON)
        for frame in frames:
            frame.locator('#btnCancel, [data-close]').first.click()
        assert split.locator('#segNote .seg-n').inner_text() == OWN
        assert not errors, json.dumps(errors, ensure_ascii=False)
        browser.close()
    print('PASS: leader segment — own entry, view-as (segment, not a leader, segment without metrics, AI segment), '
          'back to own: metric set, preset, tabs, card, chip and %d screens match the single chart; no browser errors' % n)


if __name__ == '__main__':
    main()
