# Ноутбук ЛП = ноутбук TeamPulse Hub как есть, но дерево — профессии (решение владельца 18.12: «как текущий Team Pulse»).
# Генерируется из «Поставка — TeamPulse Hub/1. Helicopter — ноут TeamPulse Hub.yaml» — логика чисел Hub не меняется:
#   1. новый первый шаг «lp · источник по профессиям»: дневной источник lp_hr_day = usr_cross_data.hr_executive_proteus,
#      где уровень 1 — «Лидеры профессий», уровень 2 — профессия (специализация → профессия, как в ноутбуках ЛП),
#      уровни 3–12 пустые; флаги переводов уровня 2 — смена профессии (день прихода / последний день в прежней);
#      права lp_access_line = usr_cross_data.access_to_digest_lp (логин → профессия), в форме источника прав Hub;
#   2. все таблицы ноутбука — с префиксом lp_ (teampulse_hub_* → teampulse_lp_*), чтобы ноутбук ЛП под тем же
#      пользователем Helicopter не затёр таблицы Hub; выгрузка — prod_proteus.teampulse_lp_*;
#   3. источник людей и прав подменён на lp_hr_day / lp_access_line.
#
#   python3 tests/mk_lp_yaml.py      → «1. Helicopter — ноут ЛП Team Pulse.yaml» в папке поставки ЛП
import os, re, sys, uuid
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
HUB = os.path.normpath(os.path.join(ROOT, '..', 'Поставка — TeamPulse Hub', '1. Helicopter — ноут TeamPulse Hub.yaml'))
OUT = os.path.join(ROOT, '1. Helicopter — ноут ЛП Team Pulse.yaml')

ROOT_NM = 'Лидеры профессий'
NO_PROF = 'Без профессии'

SRC_SQL = r"""
-- =============================================================================
-- ЛП · источник по профессиям. Дальше весь ноутбук — ноутбук TeamPulse Hub без изменений логики:
-- он строит дерево по уровням дневного источника, здесь уровни — «Лидеры профессий» → профессия.
--   профессия дня   — специализация сотрудника → профессия (действующие версии справочников, как в ноутбуках ЛП);
--                     нет профессии — узел «Без профессии» (переход оттуда в профессию — перевод «в», как в ЛП)
--   ключ узла       — «Лидеры профессий» −1, «Без профессии» −2, профессия −(1 000 000 + ключ профессии): ключи
--                     подразделений положительные, поэтому вакансии, AI и посещения подразделений к профессиям не пристают
--   руководитель    — логин руководителя у всех строк профессии = лидер профессии (права ЛП, тип Leader)
--   флаги переводов — уровень 2: «в» — первый день в профессии, если накануне была другая; «из» — последний день,
--                     если на следующий день другая; уровни 1, 3–12 — без переводов
-- Окно — с ноября позапрошлого года: ноутбук Hub читает источник с января прошлого года, два месяца — запас.
-- =============================================================================
drop table if exists lp_prof;
create table lp_prof as
select s.employee_specialization_dk::text as spec_dk,
       p.employee_profession_dk           as prof_rk,
       -(1000000 + p.employee_profession_dk) as prof_key,   -- ключ узла: отрицательный, у подразделений таких нет
       p.employee_profession_nm::text     as prof_nm
from prod_v_dds_dic.employee_specialization s
join prod_v_dds_dic.employee_profession p
  on p.employee_profession_dk = s.employee_profession_dk
 and p.valid_to_dttm = '5999-01-01 00:00:00' and p.deleted_flg = 0
where s.valid_to_dttm = '5999-01-01 00:00:00' and s.deleted_flg = 0 and s.employee_profession_dk is not null
distributed by (spec_dk);

-- лидер профессии — «руководитель» узла в таблице слева (у Hub — руководитель подразделения): логин типа Leader из прав ЛП
drop table if exists lp_lead;
create table lp_lead as
select p.prof_key, min(lower(trim(a.login::text))) as login
from usr_cross_data.access_to_digest_lp a
join (select distinct prof_key, prof_nm from lp_prof) p on p.prof_nm = a.profession_name::text
where a.type_leader::text = 'Leader' and a.login is not null
group by p.prof_key
distributed by (prof_key);

do $$
declare cols text; flg text;
begin
    if exists (select 1 from lp_prof group by spec_dk having count(*) > 1) then
        raise exception 'ЛП: у специализации больше одной профессии — двойной счёт';
    end if;
    select string_agg(
             case
               when c.column_name ~ '^lvl1_mapped_management_unit_rk$' then format('(-1)::%s as %I', c.data_type, c.column_name)
               when c.column_name ~ '^lvl1_mapped_management_unit_nm$' then format('%L::%s as %I', 'ROOT_NM', c.data_type, c.column_name)
               when c.column_name ~ '^lvl2_mapped_management_unit_rk$' then format('d.prof_key::%s as %I', c.data_type, c.column_name)
               when c.column_name ~ '^lvl2_mapped_management_unit_nm$' then format('d.prof_nm::%s as %I', c.data_type, c.column_name)
               when c.column_name ~ '^lvl2_mngt_unit_in_trsf_flg$'
                 then format('(case when d.prev_key is not null and d.prev_key <> d.prof_key then 1 else 0 end)::%s as %I', c.data_type, c.column_name)
               when c.column_name ~ '^lvl2_mngt_unit_out_trsf_flg$'
                 then format('(case when d.next_key is not null and d.next_key <> d.prof_key then 1 else 0 end)::%s as %I', c.data_type, c.column_name)
               when c.column_name ~ '^lvl[0-9]+_mapped_management_unit_(rk|nm)$' then format('null::%s as %I', c.data_type, c.column_name)
               when c.column_name ~ '^lvl[0-9]+_mngt_unit_(in|out)_trsf_flg$' then format('0::%s as %I', c.data_type, c.column_name)
               when c.column_name = 'management_head_ad_login' then format('d.lead_login::%s as %I', c.data_type, c.column_name)
               else format('d.%I', c.column_name)
             end, ', ' order by c.ordinal_position)
      into cols
      from information_schema.columns c
     where c.table_schema = 'usr_cross_data' and c.table_name = 'hr_executive_proteus';
    if cols is null then raise exception 'ЛП: нет доступа к usr_cross_data.hr_executive_proteus'; end if;
    -- колонки руководителя нужны всегда: «руководитель» узла — только лидер профессии, не структура подразделений
    if not exists (select 1 from information_schema.columns where table_schema = 'usr_cross_data'
                   and table_name = 'hr_executive_proteus' and column_name = 'management_head_ad_login') then
        cols := cols || ', d.lead_login::text as management_head_ad_login'; end if;
    if not exists (select 1 from information_schema.columns where table_schema = 'usr_cross_data'
                   and table_name = 'hr_executive_proteus' and column_name = 'management_head_flg') then
        cols := cols || ', 0::int as management_head_flg'; end if;
    if not exists (select 1 from information_schema.columns where table_schema = 'usr_cross_data'
                   and table_name = 'hr_executive_proteus' and column_name = 'ad_login') then
        cols := cols || ', null::text as ad_login'; end if;
    -- 21.12 (задание «подразделения профессии»): подразделение человека в оргструктуре — уровень 4, как в ноутбуке
    -- «Отток ЛП» (lp_tekuchest_unit: lvl4_mapped_management_unit). Дерево отчёта — профессии, поэтому оргструктура
    -- сохраняется отдельной колонкой «ключ|название|родитель уровня 3»; нет подразделения уровня 4 — пусто («Не указано»)
    cols := cols || ', d.lp_org_unit';
    execute 'drop table if exists lp_hr_day';
    execute 'create table lp_hr_day as select ' || cols || ' from ('
         || ' select h.*, l.login as lead_login,'
         || '   case when nullif(trim(h.lvl4_mapped_management_unit_rk::text), '''') is not null'
         || '         and trim(h.lvl4_mapped_management_unit_rk::text) <> ''-'''
         || '        then trim(h.lvl4_mapped_management_unit_rk::text) || ''|'''
         || '          || translate(coalesce(nullif(trim(h.lvl4_mapped_management_unit_nm::text), ''''), ''-''), chr(9) || chr(10) || ''|'', ''  /'') || ''|'''
         || '          || translate(coalesce(nullif(trim(h.lvl3_mapped_management_unit_nm::text), ''''), ''''), chr(9) || chr(10) || ''|'', ''  /'')'
         || '   end as lp_org_unit,'
         || '   coalesce(p.prof_key, -2) as prof_key, coalesce(p.prof_nm, ''NO_PROF'') as prof_nm,'
         || '   lag(coalesce(p.prof_key, -2))  over (partition by h.mdm_employee_rk order by h.calendar_dt) as prev_key,'
         || '   lead(coalesce(p.prof_key, -2)) over (partition by h.mdm_employee_rk order by h.calendar_dt) as next_key'
         || ' from usr_cross_data.hr_executive_proteus h'
         || ' left join lp_prof p on p.spec_dk = h.emp_specialization_dk::text'
         || ' left join lp_lead l on l.prof_key = p.prof_key'
         || ' where h.calendar_dt::date >= (date_trunc(''year'', current_date) - interval ''14 months'')::date'
         || ') d distributed by (mdm_employee_rk)';
end $$;

-- права: логин → профессия, в форме источника прав Hub (usr_cross_data.new_access_to_digest_line)
drop table if exists lp_access_line;
create table lp_access_line as
select distinct lower(trim(a.login::text)) as login, p.prof_key::text as mngt_unit_rk, null::text as leader_login
from usr_cross_data.access_to_digest_lp a
join (select distinct prof_key, prof_nm from lp_prof) p on p.prof_nm = a.profession_name::text
where a.login is not null
distributed by (login);

-- проверка: один человек — одна строка в день, профессия есть у большинства строк
select count(*) as rows_n, count(distinct mdm_employee_rk) as people,
       sum(case when lvl2_mapped_management_unit_nm = 'NO_PROF' then 1 else 0 end) as rows_no_prof,
       (select count(*) from (select mdm_employee_rk, calendar_dt from lp_hr_day group by 1, 2 having count(*) > 1) x) as dup_days
from lp_hr_day;
""".replace('ROOT_NM', ROOT_NM).replace('NO_PROF', NO_PROF)

MD = """### Team Pulse · Лидеры профессий — ноутбук

Ноутбук TeamPulse Hub без изменений логики, дерево — профессии: «Лидеры профессий» → профессия
(специализация сотрудника → профессия, как в ноутбуках ЛП). Таблицы — `lp_*` и `teampulse_lp_*`,
выгрузка — `prod_proteus.teampulse_lp_*`; таблицы Hub ноутбук не трогает. Доступ — `usr_cross_data.access_to_digest_lp`
(ноутбук «RLS и ссылки ЛП»). Собран генератором `tests/mk_lp_yaml.py` из ноутбука Hub — правки логики вносить в Hub
и пересобирать.
"""

# 21.12, задание «грейды в движении и подразделения профессии» — добавки ЛП к ноутбуку Hub (логика чисел Hub не меняется):
# 1) поле org_unit (подразделение уровня 4 из lp_hr_day) в build_all_metrics — на конец месяца, как остальные разрезы;
OU_FIELD = "    {'name': 'lp_org_unit', 'alias': 'org_unit'},   # ЛП, 21.12: подразделение уровня 4 (ключ|название|родитель)\n"
# 2) разрез ou в teampulse_lp_mix — численность последнего месяца по подразделению (как sp1: те же строки и фильтры, что
#    численность и разбивки структуры), значение «ключ|название|родитель», пусто — «Не указано»;
OU_SQL = """
-- ЛП, 21.12 (задание «подразделения выбранной профессии»): численность последнего месяца данных по подразделению
-- оргструктуры уровня 4 (как в «Отток ЛП» lp_tekuchest_unit). Те же строки, месяц и срезы, что разбивки структуры (g, sp1):
-- сумма по подразделениям = численность профессии. Значение — «ключ|название|родитель уровня 3»; нет подразделения
-- уровня 4 — пусто («Не указано» в отчёте). Датасет отдаёт выбранному юниту и строкам его таблицы
insert into teampulse_lp_mixr
select e.node_rk, e.paint_c, e.it_c, e.staff_c, e.act_c, 'ou' as mx_key, coalesce(nullif(e.org_unit::text, '-'), '') as mx_val,
       coalesce(e.hc_total_cnt, 0) as mx_n
from (
    select x.*, unnest(string_to_array(x.cp, '|')) as node_rk
    from (
        select s.hc_total_cnt, s.org_unit,
               (select pre from teampulse_lp_cal) || coalesce(u.cp,
                   array_to_string((ARRAY[s.lvl1_rk::text, s.lvl2_rk::text, s.lvl3_rk::text, s.lvl4_rk::text,
                                      s.lvl5_rk::text, s.lvl6_rk::text, s.lvl7_rk::text, s.lvl8_rk::text,
                                      s.lvl9_rk::text, s.lvl10_rk::text, s.lvl11_rk::text])[1:s.leaf_lvl], '|')) as cp,
               coalesce(nullif(s.paint_cd::text, ''), '-') AS paint_c, coalesce(nullif(s.emp_specialization_it_code::text, ''), '-') AS it_c,
               case when s.employment_relation_type = 'Штатный сотрудник' then 'Штат' else 'Не штат' end as staff_c,
               coalesce(nullif(trim(s.act_type_nm::text), ''), '-') as act_c
        from lp_all_metrics_with_performance_and_office_traffic_and_grt s
        left join teampulse_lp_upath u on u.unit_rk = s.mng_unit_rk::text
        where s.leaf_lvl > 0 and s.report_month = (select lm from teampulse_lp_cal)
    ) x
) e
where coalesce(e.hc_total_cnt, 0) > 0;
"""
OU_ANCHOR = "-- 09.11 (владелец: найм — событие дня найма): разбивки найма"
# 3) движение по грейдам — замкнутый водопад Hub (параграф «hub · 4в»), где вместо специализации строки — «грейд|сеньорность»
#    (сеньорность сведена в Junior / Middle / Senior/Lead, как в «ЛП-Динамика численности»): таблицы teampulse_lp_g*,
#    витрина teampulse_lp_flgr. Те же правила принадлежности, найма, оттока и переводов; смена грейда внутри узла —
#    chg_sp = 1 (как смена специализации у Hub)
FLOW_TITLE = 'hub · 4в водопад (движение, замкнутое)'
GR_TITLE = 'lp · движение по грейдам (замкнутое)'
SP_EXPR = "translate(coalesce(nullif(trim(x.employee_specialization_desc::text), ''), '-'), E'\\t\\n|', '  /')"
GR_EXPR = ("(translate(coalesce(nullif(nullif(trim(x.grade::text), ''), '-'), 'n/a'), E'\\t\\n|', '  /') || '|' ||\n"
           "            case when trim(x.seniority::text) in ('Intern', 'Junior+', 'Junior') then 'Junior'\n"
           "                 when trim(x.seniority::text) in ('Middle+', 'Middle') then 'Middle'\n"
           "                 when trim(x.seniority::text) in ('Senior+', 'Lead', 'Senior', 'Chief') then 'Senior/Lead'\n"
           "                 else translate(coalesce(nullif(nullif(trim(x.seniority::text), ''), '-'), 'n/a'), E'\\t\\n|', '  /') end)")
GR_HEAD = """-- =============================================================================
-- ЛП · движение по грейдам (21.12, задание «восстановить таблицу по грейдам в «Движении персонала»»).
-- Таблица по грейдам была в дашборде ЛП (ноутбук «ЛП-Динамика численности», dinamika_chislennosti_lp): по грейду —
-- на начало, найм, пришли в грейд, в профессию, в активную, отток, ушли из грейда, из профессии, из активной, на конец.
-- Дашборд ЛП собран на движке Hub, а в «Движении персонала» Hub таблицы по грейдам нет — она пропала при переходе.
-- Здесь — замкнутый водопад Hub (параграф «hub · 4в», те же правила), строка — «грейд|сеньорность» вместо специализации:
--   начало + найм − отток + в − из = конец по построению; «в / из» датасет делит на смену грейда внутри профессии
--   (chg_sp = 1), приход из другой профессии или в численность (chg_unit = 1) и смену типа численности / среза фильтров.
-- Генератор: tests/mk_lp_yaml.py (копия «hub · 4в» с заменой выражения специализации и имён таблиц).
-- =============================================================================
"""


def main():
    d = yaml.safe_load(open(HUB, encoding='utf-8'))
    created = set()
    for p in d['paragraphs']:
        for m in re.finditer(r'(?i)create\s+(?:temp(?:orary)?\s+)?(?:table|view)\s+(?:if\s+not\s+exists\s+)?(\w+)\b', p.get('code') or ''):
            created.add(m.group(1))
    created.add('all_metrics')
    local = sorted(n for n in created if not n.startswith('teampulse_hub'))

    def tr(code):
        code = code.replace('usr_cross_data.hr_executive_proteus', 'lp_hr_day')
        code = code.replace('usr_cross_data.new_access_to_digest_line', 'lp_access_line')
        code = code.replace('teampulse_hub', 'teampulse_lp')
        for n in local:
            code = re.sub(r'(?<![\w.])' + re.escape(n) + r'(?!\w)', 'lp_' + n, code)
        return code

    out = []
    HEAD_SRC = "HUB_HEAD_SRC = [('usr_cross_data.hr_executive_proteus', 'calendar_dt'),\n                ('prod_v_emart.mdm_employee_structure_d', 'business_dt')]"
    for p in d['paragraphs']:
        if p['title'] == 'hub · 2 логины и AI' and HEAD_SRC not in (p.get('code') or ''):
            sys.exit('в «hub · 2» Hub изменился список источников руководителя — проверить вручную')
        q = dict(p)
        if p['shebang'] == 'md' and p is d['paragraphs'][0]:
            q['code'] = MD
            q['title'] = 'Team Pulse · Лидеры профессий — что собирает ноутбук'
        elif p['shebang'] != 'md':
            q['code'] = tr(p.get('code') or '')
        if p['title'] == 'EXEC build_all_metrics':
            if 'HUB_FIELDS = [\n]' not in q['code']:
                sys.exit('в EXEC build_all_metrics Hub изменился HUB_FIELDS — проверить вручную')
            q['code'] = q['code'].replace('HUB_FIELDS = [\n]', 'HUB_FIELDS = [\n' + OU_FIELD + ']')
        if p['title'] == 'hub · 4 разрезы':
            if q['code'].count(OU_ANCHOR) != 1:
                sys.exit('в «hub · 4 разрезы» не найдено место для разреза ou — проверить вручную')
            q['code'] = q['code'].replace(OU_ANCHOR, OU_SQL.strip('\n') + '\n\n' + OU_ANCHOR)
        if p['title'] == 'to click':
            a = "    'teampulse_lp_flow': 'prod_proteus.teampulse_lp_flow',\n"
            if a not in q['code']:
                sys.exit('в «to click» не найдена выгрузка teampulse_lp_flow — проверить вручную')
            q['code'] = q['code'].replace(a, a + "    # ЛП, 21.12: движение по грейдам (замкнутый водопад, строка — грейд|сеньорность)\n"
                                          "    'teampulse_lp_flgr': 'prod_proteus.teampulse_lp_flgr',\n")
        if p['title'] == 'hub · 2 логины и AI':
            q['code'] = q['code'].replace("HUB_HEAD_SRC = [('lp_hr_day', 'calendar_dt'),\n                ('prod_v_emart.mdm_employee_structure_d', 'business_dt')]",
                                          "HUB_HEAD_SRC = [('lp_hr_day', 'calendar_dt')]   # ЛП: руководитель узла — лидер профессии")
        q['sid'] = str(uuid.uuid5(uuid.NAMESPACE_URL, 'lp-teampulse/' + q['title']))
        out.append(q)
        if p['title'] == FLOW_TITLE:
            g = q['code']
            if g.count(SP_EXPR) != 2:
                sys.exit('в «hub · 4в» выражение специализации встречается не дважды — проверить вручную')
            g = g.replace(SP_EXPR, GR_EXPR)
            for a, b in (('teampulse_lp_fdts', 'teampulse_lp_gfdts'), ('teampulse_lp_flp', 'teampulse_lp_gflp'),
                         ('teampulse_lp_flg', 'teampulse_lp_gflg'), ('teampulse_lp_flh', 'teampulse_lp_gflh'),
                         ('teampulse_lp_fle', 'teampulse_lp_gfle'), ('teampulse_lp_flow', 'teampulse_lp_flgr')):
                g = re.sub(r'\b' + a + r'\b', b, g)
            g = GR_HEAD + g + (
                "\n\n-- строки юнитов (sp_cd = '-') у грейдов не нужны: в отчёте их даёт teampulse_lp_flow\n"
                "delete from teampulse_lp_flgr where sp_cd = '-';\nanalyze teampulse_lp_flgr;\n\n"
                "-- проверка: у каждой строки «грейд × узел × месяц × срез» начало + найм − отток + в − из = конец\n"
                "select count(*) as rows_n, count(distinct node_rk) as nodes_n,\n"
                "       sum(case when beg_cnt + hire_cnt - fire_cnt + tin_cnt - tout_cnt <> fin_cnt then 1 else 0 end) as unbalanced_keys\n"
                "from (select node_rk, report_month, sp_cd, paint_cd, it_cd, staff_cd, act_cd,\n"
                "             sum(beg_cnt) as beg_cnt, sum(hire_cnt) as hire_cnt, sum(fire_cnt) as fire_cnt,\n"
                "             sum(tin_cnt) as tin_cnt, sum(tout_cnt) as tout_cnt, sum(fin_cnt) as fin_cnt\n"
                "      from teampulse_lp_flgr group by 1, 2, 3, 4, 5, 6, 7) t;\n")
            out.append({'sid': str(uuid.uuid5(uuid.NAMESPACE_URL, 'lp-teampulse/' + GR_TITLE)), 'title': GR_TITLE,
                        'shebang': 'gp', 'code': g, 'isEnabled': True})
        if p['title'] == 'step1: tables_wait':
            q['code'] = q['code'].replace('lp_hr_day', 'usr_cross_data.hr_executive_proteus')
            q['code'] = re.sub(r"(awaited_tables\s*=\s*\[)", r'\1\n    "usr_cross_data.access_to_digest_lp",', q['code'], count=1)
        if p['title'] == 'step2: Проверка готовности таблиц через DAL':
            q['code'] = q['code'].replace("lp_hr_day", "usr_cross_data.hr_executive_proteus")
            out.append({'sid': str(uuid.uuid5(uuid.NAMESPACE_URL, 'lp-teampulse/lp-source')), 'title': 'lp · источник по профессиям', 'shebang': 'gp',
                        'code': SRC_SQL.strip('\n') + '\n', 'isEnabled': True})
    titles = [p['title'] for p in out]
    if GR_TITLE not in titles:
        sys.exit('нет параграфа «hub · 4в» — движение по грейдам некуда вставить')
    if 'lp · источник по профессиям' not in titles:
        sys.exit('нет шага step2 — источник ЛП некуда вставить')
    nd = dict(d); nd['paragraphs'] = out; nd['title'] = 'ЛП — ноут Team Pulse'
    for k in ('id', 'noteId'):
        nd.pop(k, None)
    with open(OUT, 'w', encoding='utf-8') as f:
        yaml.safe_dump(nd, f, allow_unicode=True, sort_keys=False, width=10000)
    left = [t for t in ('teampulse_hub', 'usr_cross_data.hr_executive_proteus') if any(t in (p.get('code') or '') for p in out
            if p['title'] not in ('lp · источник по профессиям', GR_TITLE, 'step1: tables_wait', 'step2: Проверка готовности таблиц через DAL')
            and p['shebang'] != 'md')]
    print(OUT, len(out), 'параграфов; переименовано таблиц:', len(local), '; остались ссылки на Hub:', left or 'нет')


if __name__ == '__main__':
    main()
