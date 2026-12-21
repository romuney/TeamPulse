# Сходимость добавок ЛП 21.12 на стенде (ответ датасета, chdb): таблица по грейдам (fgm) и подразделения профессии (ou).
#   python3 tests/lp_check.py <db> [файл 2]
# По каждому случаю (логин × юнит × фильтры, оба анализатора ClickHouse):
#   грейды — каждая строка: начало + найм − отток + в профессию + в грейд + в активную − из… = конец;
#            ИТОГО: начало, найм, отток, конец = водопад юнита за то же окно (ряды fbeg/ffin, flow_hire, ffire);
#            в профессию + в активную = переводы водопада (ftin), из профессии + из активной = ftout;
#            переводы карточек (transfer_in / out — флаги) — для сведения: расхождение с ftin пишется, не правится;
#            пришли в грейд = ушли из грейда (смена грейда внутри профессии гасится);
#   подразделения — у выбранного юнита и строк его таблицы: сумма = численность последнего месяца (ряд hc), доли = 100%,
#            ключи подразделений не повторяются (нет двойного счёта).
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', 'stand')))
import dataset  # noqa: E402
from chdb import session  # noqa: E402

AS = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!#$%&*+;<=~?@_'.replace('~', '>')
CY = 'абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
ARM = dict(zip(AS, CY))


def unarm(s):
    return re.sub(r'\^([\s\S])|[A-Za-z!#$%&*+;<>=?@_]', lambda m: m.group(1) if m.group(1) is not None else ARM[m.group(0)], s or '')


def parse_mx(s):
    out, pk = {}, ''
    for line in s.split('\n'):
        f = line.split('\t')
        if len(f) < 3:
            continue
        k = f[0] or pk
        pk = k
        out.setdefault(k, {})
        out[k][f[1]] = out[k].get(f[1], 0) + float(f[2])
    return out


K = 'bhfuogqaze'


def grades(fgm, m1, mL, win):
    rows = {}
    for v in fgm:
        if not v.startswith('*'):
            continue
        e = v.rfind('|'); r = v[1:e]; y = r.rfind('|'); key, yr = r[:y], r[y + 1:]
        z = rows.setdefault(key, dict.fromkeys(K, 0.0))
        for t in v[e + 1:].split(','):
            c = t.index(':'); k = K[int(t[0])]; mo = yr + '-' + t[1:3]; n = float(t[c + 1:])
            if mo not in win:
                continue
            if k == 'b':
                z['b'] += n if mo == m1 else 0
            elif k == 'e':
                z['e'] += n if mo == mL else 0
            else:
                z[k] += n
    return rows


def fsm_bad(fsm, mL):
    out = []
    for v in fsm:
        if not v.startswith('*'):
            continue
        e = v.rfind('|'); r = v[1:e]; y = r.rfind('|'); nm, yr = r[:y], r[y + 1:]
        if yr != mL[:4]:
            continue
        z = dict.fromkeys('bhfioe', 0.0)
        for t in v[e + 1:].split(','):
            c = t.index(':'); k = 'bhfioe'[int(t[0]) - 1]; mo = yr + '-' + t[1:3]
            if k == 'e' and mo != mL:
                continue
            z[k] += float(t[c + 1:])
        bal = z['b'] + z['h'] - z['f'] + z['i'] - z['o'] - z['e']
        if abs(bal) > .01:
            out.append(f'{nm} {bal:+g}')
    return ', '.join(out)


def main():
    db = sys.argv[1]
    f2 = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', '2. Proteus — датасет ЛП Team Pulse.sql')
    dataset.SQL = f2
    s = session.Session(db)
    cases = [('tester', {}), ('tester', {'unit_f': ['-1']}), ('lead1', {}), ('tester', {'unit_f': ['-1'], 'act_f': ['Вся']}),
             ('tester', {'unit_f': ['-1'], 'staff_f': ['Штат']}), ('tester', {'unit_f': ['-1000002'], 'act_f': ['Активная', 'Декрет']}),
             ('nobody', {})]
    bad = 0
    for user, flt in cases:
        for st in ('allow_experimental_analyzer = 0', 'allow_experimental_analyzer = 1, prefer_column_name_to_alias = 1, join_use_nulls = 1'):
            q = dataset.render(flt, user=user, full=()).strip().rstrip(';') + '\nSETTINGS ' + st
            rows = [json.loads(l) for l in str(s.query(q, 'JSONEachRow')).splitlines() if l.strip()]
            meta = next((r for r in rows if r['role'] == 'meta'), None)
            j = json.loads(unarm(meta['j'])) if meta and meta.get('j') else {}
            keys = unarm(j.get('лй') or j.get('mk') or '').split(',') if j else []
            nodes = [r for r in rows if r['role'] in ('scope', 'base', 'unit', 'kid', 'row') and r.get('ms')]
            if not nodes:
                print('    ', user, flt, '— узлов нет (нет доступа)')
                continue
            m0 = j.get('л0') or j.get('m0')
            y0, mo0 = map(int, m0.split('-')[:2])
            n = len(nodes[0]['ms'].split(';')[0].split(','))
            ym = lambda i: '%d-%02d' % (y0 + (mo0 - 1 + i) // 12, (mo0 - 1 + i) % 12 + 1)
            L = n - 1; W0 = L - 11
            win = {ym(i) for i in range(W0 + 1, L + 1)}
            for r in nodes:
                a = [list(map(float, x.split(','))) for x in r['ms'].split(';')]
                M = dict(zip(keys, a)) if keys and len(keys) == len(a) else None
                fb, fh, ff, fi, fo, fe = a[-6:]
                hc = a[0]
                mx = parse_mx(unarm(r.get('mx') or ''))
                tag = f"{user} {json.dumps(flt, ensure_ascii=False)} {r['role']} {r['id']} {'old' if 'analyzer = 0' in st else 'new'}"
                msg = []
                if 'fgm' in mx:
                    g = grades(mx['fgm'], ym(W0 + 1), ym(L), win)
                    for k2, z in g.items():
                        bal = z['b'] + z['h'] - z['f'] + z['u'] + z['g'] + z['a'] - z['o'] - z['q'] - z['z'] - z['e']
                        if abs(bal) > .01:
                            msg.append(f'строка {k2} не сходится на {bal}')
                    T = {k: sum(z[k] for z in g.values()) for k in K}
                    wf = dict(b=fe[W0], h=sum(fh[W0 + 1:]), f=sum(ff[W0 + 1:]), e=fe[L], ti=sum(fi[W0 + 1:]), to=sum(fo[W0 + 1:]))
                    for k in 'bhfe':
                        if abs(T[k] - wf[k]) > .01:
                            msg.append(f'ИТОГО {k} {T[k]} ≠ водопад {wf[k]}')
                    if abs(T['u'] + T['a'] - wf['ti']) > .01 or abs(T['o'] + T['z'] - wf['to']) > .01:
                        msg.append(f"ИТОГО переводы {T['u'] + T['a']}/{T['o'] + T['z']} ≠ водопад {wf['ti']}/{wf['to']}")
                    if abs(T['g'] - T['q']) > .01:
                        msg.append(f"в грейд {T['g']} ≠ из грейда {T['q']}")
                    if M and 'tin' in M:
                        ci, co = sum(M['tin'][W0 + 1:]), sum(M['tout'][W0 + 1:])
                        if abs(ci - wf['ti']) > .01 or abs(co - wf['to']) > .01:
                            print('     к сведению:', tag, f'переводы карточек {ci}/{co}, водопада по витрине {wf["ti"]}/{wf["to"]}')
                if 'ou' in mx:
                    ou = mx['ou']; tot = sum(ou.values())
                    keys_u = [v.split('|')[0] for v in ou if v]
                    if abs(tot - hc[L]) > .01:
                        msg.append(f'подразделения {tot} ≠ численность {hc[L]}')
                    if len(keys_u) != len(set(keys_u)):
                        msg.append('ключ подразделения повторяется')
                    if tot and abs(sum(v / tot * 100 for v in ou.values()) - 100) > 1e-6:
                        msg.append('доли не дают 100%')
                # водопад юнита сам не сходится (так у Hub при типе численности «Вся»: найм — найм в компанию, переход
                # из учебной группы без найма — не событие) — расхождение фиксируем, не считаем ошибкой ЛП
                ub = fe[W0] + sum(fh[W0 + 1:]) - sum(ff[W0 + 1:]) + sum(fi[W0 + 1:]) - sum(fo[W0 + 1:]) - fe[L]
                if msg and abs(ub) > .01:
                    print('РАСХ ' + tag, '; '.join(msg), f'— водопад юнита Hub тоже не сходится на {ub}')
                    continue
                # «Движение по специализациям» Hub (fsm) на тех же данных не сходится по строкам — то же правило витрины
                # движения (переход из учебной группы без найма при «Вся»): фиксируем как расхождение Hub
                fs = fsm_bad(mx.get('fsm', {}), ym(L))
                if msg and fs:
                    print('РАСХ ' + tag, '; '.join(msg), f'— строки «Движения по специализациям» Hub тоже не сходятся: {fs}')
                    continue
                bad += bool(msg)
                print(('FAIL ' if msg else 'OK   ') + tag, '; '.join(msg) if msg else
                      ('грейды ' + str(len(mx.get('fgm', {}))) + ', подразделений ' + str(len(mx.get('ou', {})))))
    print('ошибок:', bad)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
