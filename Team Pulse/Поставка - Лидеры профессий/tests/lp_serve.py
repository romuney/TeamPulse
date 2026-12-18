# Стенд чарта: страница-хост Proteus из stand/serve.py, датасет и чарт — переданные файлы, база — chdb-папка прогона.
#   python3 tests/lp_serve.py <db> <файл 2> <файл 3> [порт]
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', 'stand')))
import dataset, serve  # noqa: E402
from chdb import session  # noqa: E402
from http.server import HTTPServer  # noqa: E402
import json  # noqa: E402


class H(serve.H):
    """ответ как в Proteus: записи датасета как есть (колонка ms не разворачивается)"""
    def do_POST(self):
        if self.path != '/data':
            return self.send(404, 'нет', 'text/plain; charset=utf-8')
        n = int(self.headers.get('Content-Length') or 0)
        mask = json.loads(self.rfile.read(n) or b'[]')
        flt = {m['column']: [str(v) for v in m.get('value') or []] for m in mask}
        out = str(serve.S.query(dataset.render(flt, user=USER).strip().rstrip(';'), 'JSONEachRow'))
        rows = [json.loads(l) for l in out.splitlines() if l.strip()]
        self.send(200, json.dumps(rows, ensure_ascii=False), 'application/json; charset=utf-8')


USER = os.environ.get('LP_USER', 'tester')

if __name__ == '__main__':
    db, f2, f3 = sys.argv[1:4]
    port = int(sys.argv[4]) if len(sys.argv) > 4 else 8766
    dataset.SQL, serve.CHART = f2, f3
    serve.S = session.Session(db)
    print(f'стенд: http://localhost:{port}/', flush=True)
    HTTPServer(('127.0.0.1', port), H).serve_forever()
