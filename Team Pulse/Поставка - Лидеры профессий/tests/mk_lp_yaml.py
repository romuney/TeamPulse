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
    execute 'drop table if exists lp_hr_day';
    execute 'create table lp_hr_day as select ' || cols || ' from ('
         || ' select h.*, l.login as lead_login, coalesce(p.prof_key, -2) as prof_key, coalesce(p.prof_nm, ''NO_PROF'') as prof_nm,'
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
        if p['title'] == 'hub · 2 логины и AI':
            q['code'] = q['code'].replace("HUB_HEAD_SRC = [('lp_hr_day', 'calendar_dt'),\n                ('prod_v_emart.mdm_employee_structure_d', 'business_dt')]",
                                          "HUB_HEAD_SRC = [('lp_hr_day', 'calendar_dt')]   # ЛП: руководитель узла — лидер профессии")
        q['sid'] = str(uuid.uuid4())
        out.append(q)
        if p['title'] == 'step1: tables_wait':
            q['code'] = q['code'].replace('lp_hr_day', 'usr_cross_data.hr_executive_proteus')
            q['code'] = re.sub(r"(awaited_tables\s*=\s*\[)", r'\1\n    "usr_cross_data.access_to_digest_lp",', q['code'], count=1)
        if p['title'] == 'step2: Проверка готовности таблиц через DAL':
            q['code'] = q['code'].replace("lp_hr_day", "usr_cross_data.hr_executive_proteus")
            out.append({'sid': str(uuid.uuid4()), 'title': 'lp · источник по профессиям', 'shebang': 'gp',
                        'code': SRC_SQL.strip('\n') + '\n', 'isEnabled': True})
    titles = [p['title'] for p in out]
    if 'lp · источник по профессиям' not in titles:
        sys.exit('нет шага step2 — источник ЛП некуда вставить')
    nd = dict(d); nd['paragraphs'] = out; nd['title'] = 'ЛП — ноут Team Pulse'
    for k in ('id', 'noteId'):
        nd.pop(k, None)
    with open(OUT, 'w', encoding='utf-8') as f:
        yaml.safe_dump(nd, f, allow_unicode=True, sort_keys=False, width=10000)
    left = [t for t in ('teampulse_hub', 'usr_cross_data.hr_executive_proteus') if any(t in (p.get('code') or '') for p in out
            if p['title'] not in ('lp · источник по профессиям', 'step1: tables_wait', 'step2: Проверка готовности таблиц через DAL')
            and p['shebang'] != 'md')]
    print(OUT, len(out), 'параграфов; переименовано таблиц:', len(local), '; остались ссылки на Hub:', left or 'нет')


if __name__ == '__main__':
    main()
