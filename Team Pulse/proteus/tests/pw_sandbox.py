"""22.12: обёртка для запуска браузерных тестов в песочнице агента (tclaude) — код самих тестов не меняется.

В песочнице полный Chrome падает на TransformProcessType (регистрация в WindowServer), headless-шелл Playwright 1.56 — на IOKit
и MachPortRendezvous (bootstrap_check_in); запускается только chrome-headless-shell новой сборки с --single-process --no-zygote.
В этом режиме браузер закрывается вместе с последним контекстом и падает на втором, поэтому все страницы теста открываются
в одном контексте, а viewport ставится на страницу. Обёртка подменяет исполняемый файл и флаги у BrowserType.launch() и
оборачивает Browser.new_page(). Страницы теста делят хранилище контекста — тестам на локальном хранилище она не подходит.

usage: python proteus/tests/pw_sandbox.py proteus/tests/seg_note_browser.py [аргументы теста]
       вне песочницы — как раньше: python proteus/tests/seg_note_browser.py
env:   HS            — путь к chrome-headless-shell (по умолчанию сборка 1259 в ~/Library/Caches/ms-playwright)
       SEG_SHOT_DIR  — куда класть снимки; обёртка задаёт временную папку, если не задана (общий /tmp в песочнице закрыт)
"""
import os, runpy, sys, tempfile
from playwright.sync_api import BrowserType

HS = os.environ.get('HS') or os.path.expanduser(
    '~/Library/Caches/ms-playwright/chromium_headless_shell-1259/chrome-headless-shell-mac-arm64/chrome-headless-shell')
EXTRA = ['--single-process', '--no-zygote']
if len(sys.argv) < 2:
    sys.exit(__doc__)
if not os.path.exists(HS):
    sys.exit('нет chrome-headless-shell: ' + HS + ' — задайте HS; вне песочницы тест запускается без обёртки')
_launch = BrowserType.launch


class SharedBrowser:
    """один контекст на все страницы теста: в single-process режиме второй контекст убивает браузер"""
    def __init__(self, browser): self._b = browser; self._ctx = None
    def new_page(self, **kw):
        if self._ctx is None: self._ctx = self._b.new_context()
        pg = self._ctx.new_page()
        if kw.get('viewport'): pg.set_viewport_size(kw['viewport'])
        return pg
    def close(self): return self._b.close()
    def __getattr__(self, name): return getattr(self._b, name)


def launch(self, **kw):
    kw['executable_path'] = HS
    kw['args'] = list(kw.get('args') or []) + EXTRA
    return SharedBrowser(_launch(self, **kw))


BrowserType.launch = launch
path = os.path.abspath(sys.argv[1])
sys.argv = [path] + sys.argv[2:]
sys.path.insert(0, os.path.dirname(path))
os.environ.setdefault('SEG_SHOT_DIR', tempfile.gettempdir())
if 'SEG_SHOT_DIR' in os.environ and any('seg_note' in a for a in sys.argv):
    print('снимки: ' + os.environ['SEG_SHOT_DIR'], flush=True)
runpy.run_path(path, run_name='__main__')
