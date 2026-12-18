# Датасет (файл 2) на ClickHouse (chdb) при обоих анализаторах: таблицы-копии с синтетикой, Jinja подставлен,
# ответ разбирается моделью чарта. Ожидание: логин видит только свои профессии, строки m/f/h — без потерь, meta — одна.
import chdb, re, sys, os, json, subprocess
from chdb import session
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
sql = open(os.path.join(root, '2. Proteus — датасет ЛП Team Pulse.sql'), encoding='utf-8').read()
sql = re.sub(r'\{#-.*?-#\}', '', sql, flags=re.S)
def render(login):
    esc = login.strip().replace('\\', '\\\\').replace("'", "''")
    return re.sub(r"\{\{ \(current_username\(\) or ''\)[^}]*\}\}", esc, sql)
s = session.Session()
s.query("CREATE DATABASE IF NOT EXISTS prod_proteus")
s.query("""CREATE TABLE prod_proteus.lp_teampulse (kind String, month_dt Date, profession_name String, grade String, seniority String,
  paint_cd String, it_cd String, staff_cd String, act_cd String, cat1 String, cat2 String, hc Float64, hire Float64, tin_prof Float64,
  tin_act Float64, fire Float64, tout_prof Float64, tout_act Float64, gin Float64, gout Float64, cnt Float64) ENGINE = Memory""")
s.query("CREATE TABLE prod_proteus.access_to_digest_lp (profession_name String, type_leader String, login String) ENGINE = Memory")
s.query("""INSERT INTO prod_proteus.lp_teampulse VALUES
 ('m','2026-12-01','BI Analyst','13','Junior','HQ','IT','Штат','Активная','','',10,1,0,0,0,0,0,0,0,0),
 ('m','2026-11-01','BI Analyst','13','Junior','HQ','IT','Штат','Активная','','',9,0,0,0,0,0,0,0,0,0),
 ('f','2026-12-01','BI Analyst','13','Junior','HQ','IT','Штат','Активная','Инициатива работника','Переезд\tв другой город',0,0,0,0,0,0,0,0,0,1),
 ('h','2026-12-01','BI Analyst','13','Junior','HQ','IT','Штат','Активная','Приведи друга','',0,0,0,0,0,0,0,0,0,1),
 ('m','2026-12-01','Golang','14','Middle','Line','NonIT','Не штат','Активная','','',5,0,0,0,0,0,0,0,0,0),
 ('meta','2026-12-01','','','','','','','Активная','2026-12-18','',0,0,0,0,0,0,0,0,0,0)""")
s.query("INSERT INTO prod_proteus.access_to_digest_lp VALUES ('BI Analyst','Leader','O''Neil.A'),('Golang','Leader','dev.x'),('BI Analyst','разработчик','dev.x')")
bad = 0
for an in (0, 1):
    for login, want in (("o'neil.a", ['BI Analyst']), ('DEV.X ', ['BI Analyst', 'Golang']), ('nobody', [])):
        q = render(login) + ' SETTINGS allow_experimental_analyzer = %d, prefer_column_name_to_alias = 1, join_use_nulls = 1' % an
        rows = json.loads(str(s.query(q, 'JSON')))['data']
        profs = sorted(r['profession_name'] for r in rows if r['profession_name'])
        meta = [r for r in rows if not r['profession_name']]
        ok = profs == want and len(meta) == 1 and meta[0]['j'].startswith('meta\t2026-12-01')
        tabs = all(len(l.split('\t')) == 20 for r in rows if r['profession_name'] for l in r['j'].split('\n'))
        print('analyzer=%d login=%r → %s, meta=%d, 20 полей: %s %s' % (an, login, profs, len(meta), tabs, 'ok' if ok and tabs else 'FAIL'))
        bad += not (ok and tabs)
        if an == 1 and login == 'DEV.X ': json.dump(rows, open('/tmp/lp_ds_answer.json', 'w'), ensure_ascii=False)
# ответ датасета → модель чарта (в синтетике только ноябрь и декабрь: итоги с начала года — «нет данных», не неполная сумма)
r = subprocess.run(['node', '-e', """
var fs=require('fs'),vm=require('vm');var c={window:{}};vm.createContext(c);
c.data=JSON.parse(fs.readFileSync('/tmp/lp_ds_answer.json','utf8'));
vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);
var P=c.lpParse(c.data),st=c.lpState0(P);st.prof='BI Analyst';var M=c.lpModel(P,st);
console.log(JSON.stringify({ok:P.ok,names:P.names,rep:P.meta.rep,hc:M.hcEnd,hire:M.hireYtd,fire:M.fireYtd,reason:M.byReason.map(function(x){return x.name})}));
""", os.path.join(root, '3. Proteus — чарт ЛП Team Pulse.js')], capture_output=True, text=True)
print(r.stdout.strip() or r.stderr)
m = json.loads(r.stdout)
if not (m['ok'] and m['hc'] == 10 and m['hire'] is None and m['fire'] is None and m['reason'] == ['Переезд в другой город']): bad += 1; print('FAIL модель на ответе')
print('Ошибок: %d' % bad); sys.exit(1 if bad else 0)
