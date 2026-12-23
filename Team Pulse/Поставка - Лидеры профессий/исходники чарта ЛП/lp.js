/* ============================================================================
   lp.js — добавки дашборда «Лидеры профессий» к чарту TeamPulse Hub (21.12.2026, задание «грейды в движении
   персонала и подразделения по профессиям»). Подключается сборкой ЛП (tests/mk_lp_chart.py) перед app.js;
   исходники Hub не меняются.

   1. «Движение персонала» → «Обзор за год»: таблица по грейдам — как в дашборде ЛП (ноутбук «ЛП-Динамика
      численности»): на начало, найм, пришли в грейд, в профессию, в активную, отток, ушли из грейда, из профессии,
      из активной, на конец. Данные — разрез fgm датасета (замкнутый водопад ноутбука teampulse_lp_flgr), окно —
      как у водопада над таблицей и как в дашборде ЛП (12 месяцев отчёта). В каждой строке:
      начало + найм + пришли − отток − ушли = конец; ИТОГО = водопад над таблицей.
   2. «Структура численности», «Отток», «Найм»: справа от содержимого вкладки — подразделения, где работают люди
      выбранной профессии: подразделение (уровень 4 оргструктуры), человек, доля. Разрез ou датасета — численность
      последнего месяца данных под теми же фильтрами, что карточка «Численность»: на всех трёх вкладках одно и то же.
   3. Шапка (23.12.2026, владелец: «убрать»): в ЛП нет четвёртой строки Hub под заголовком — описания сегмента
      («Твой сегмент определился как …») и подсказки «Ты всегда можешь переключить юнит…». Сегмент датасета ЛП
      («Лидеры профессий») — общий для всех логинов набор метрик при входе, а не сегмент руководителя.
   ============================================================================ */
(function(){
const D=window.TPDATA, U=window.TPUI, SC=window.TPSCREENS, esc=U.esc;
const NA='Не указано';

/* разрез узла — как selMix в data.js: свой разрез выбранного узла ответа */
function mixOf(path,k){
  if(!D.REAL||!path)return null;
  const m=(D.REAL.nodeMix&&D.REAL.nodeMix(path))||D.REAL.mix(path);
  return m&&m[k]?m[k]:null;
}
function nodeOf(ctx){return D.NODE_BY_PATH[ctx.sel]||null}
function kidsOf(path){return D.NODES.filter(n=>n.parent===path&&!n.direct).length}
function pct(v){return v==null?'—':D.fmtNumber(v)+'%'}

/* ---------- 1. Таблица по грейдам ---------- */
const GK=['b','h','f','u','o','g','q','a','z','e'];
const GCOLS=[
  ['b','На начало','Численность на начало окна — как «Начало» водопада выше.'],
  ['h','Найм','Найм за окно — в грейде на день найма.'],
  ['g','Пришли в грейд','Сменили грейд внутри профессии и пришли в этот.'],
  ['u','Пришли в профессию','Пришли из другой профессии или вернулись в численность не наймом.'],
  ['a','Пришли в активную','Перешли из другого типа численности (или из значения фильтров, которое не выбрано) без смены профессии.'],
  ['in','Пришли всего','Найм + пришли в грейд + в профессию + в активную.'],
  ['f','Отток','Уволились за окно — в грейде на день увольнения.'],
  ['q','Ушли из грейда','Сменили грейд внутри профессии и ушли из этого.'],
  ['o','Ушли из профессии','Перешли в другую профессию или выбыли из численности не увольнением.'],
  ['z','Ушли из активной','Перешли в другой тип численности (или в значение фильтров, которое не выбрано) без смены профессии.'],
  ['out','Ушли всего','Отток + ушли из грейда + из профессии + из активной.'],
  ['e','На конец','Численность на дату данных.'],
  ['d','Изменение','На конец − на начало.']
];
function gradeRows(path){
  const t=mixOf(path,'fgm');
  if(!t)return null;
  /* окно — как у водопада над таблицей (12 месяцев отчёта): начало — начало второго месяца окна (= конец первого, «на конец
     <WIN_FROM>»), события — месяцы со второго по последний, конец — последний месяц */
  const ym=i=>D.MONTHS[i].y+'-'+String(D.MONTHS[i].m+1).padStart(2,'0');
  const m1=ym(1), mL=ym(D.LAST), win={};
  for(let i=1;i<=D.LAST;i++)win[ym(i)]=1;
  const by={};
  Object.keys(t).forEach(v=>{
    if(v.charAt(0)!=='*')return;
    const e=v.lastIndexOf('|'), r=v.slice(1,e), y=r.lastIndexOf('|'), key=r.slice(0,y), yr=r.slice(y+1);
    const z=by[key]||(by[key]={key:key,b:0,h:0,f:0,u:0,o:0,g:0,q:0,a:0,z:0,e:0});
    v.slice(e+1).split(',').forEach(s=>{
      const c=s.indexOf(':'), k=GK[+s.charAt(0)], mo=yr+'-'+s.slice(1,3), n=+s.slice(c+1)||0;
      if(c<3||!k||!win[mo])return;
      if(k==='b'){if(mo===m1)z.b+=n;return}
      if(k==='e'){if(mo===mL)z.e+=n;return}
      z[k]+=n;
    });
  });
  const rows=Object.keys(by).map(k=>{
    const z=by[k], p=k.split('|'), g=p[0], sen=p.slice(1).join('|');
    GK.forEach(x=>{z[x]=Math.round(z[x])});
    z.in=z.h+z.g+z.u+z.a;z.out=z.f+z.q+z.o+z.z;z.d=z.e-z.b;
    z.grade=g;z.sen=sen==='n/a'?'':sen;
    z.name=g==='n/a'?'Грейд не указан':'Грейд '+g;
    z.num=/^\d+(\.\d+)?$/.test(g)?+g:Infinity;
    z.senRank={'Junior':1,'Middle':2,'Senior/Lead':3}[z.sen]||4;
    return z;
  }).filter(z=>GK.some(x=>z[x]));
  /* порядок грейдов — как в дашборде ЛП: по номеру грейда, внутри — по сеньорности; без грейда — в конце */
  rows.sort((a,b)=>a.num-b.num||a.senRank-b.senRank||a.grade.localeCompare(b.grade,'ru'));
  return rows;
}
function gradeTable(ctx){
  const rows=gradeRows(ctx.sel);
  const cap='<div class="bt-cap">Движение по грейдам<span class="bt-sub">с '+esc(D.WIN_START)+' по '+esc(D.ASOF_LABEL)+', чел</span></div>';
  if(rows==null)return '<div class="bt-group spm lp-gr">'+cap+'<div class="tbl-note">Нет данных о движении по грейдам: '+
    'таблица появится после прогона ноутбука ЛП с витриной teampulse_lp_flgr.</div></div>';
  if(!rows.length)return '<div class="bt-group spm lp-gr">'+cap+'<div class="tbl-note">В выбранной профессии '+
    'нет ни численности, ни движения за окно при выбранных фильтрах.</div></div>';
  const tot={name:'ИТОГО',total:1};
  GCOLS.forEach(c=>{tot[c[0]]=rows.reduce((s,z)=>s+z[c[0]],0)});
  const hc=k=>k==='b'||k==='e';
  const unb=rows.filter(z=>Math.abs(z.b+z.in-z.out-z.e)>0.01);
  const row=z=>'<tr'+(z.total?' class="total top"':'')+'><td class="txt">'+(z.total?'ИТОГО':
      '<span class="row-body">'+esc(z.name)+(z.sen?'<span class="unit-sub">'+esc(z.sen)+'</span>':'')+'</span>')+'</td>'+
    GCOLS.map(c=>'<td class="num'+(hc(c[0])?' spm-hc':'')+(c[0]==='in'||c[0]==='out'||c[0]==='d'?' lp-sum':'')+'">'+
      D.fmtNumber(z[c[0]],c[0]==='d')+'</td>').join('')+'</tr>';
  return '<div class="bt-group spm lp-gr">'+cap+
    '<div class="mx-wrap"><table class="ptable btable compact spm4 lp-gr-t"><colgroup><col>'+GCOLS.map(()=>'<col>').join('')+
    '</colgroup><thead><tr><th class="txt"></th>'+GCOLS.map(c=>'<th class="num'+(hc(c[0])?' spm-hc':'')+'"'+
      U.tipAttr({title:c[1],text:c[2]})+'>'+esc(c[1])+'</th>').join('')+'</tr></thead><tbody>'+
    row(tot)+rows.map(row).join('')+'</tbody></table></div>'+
    '<div class="tbl-note">'+(unb.length?'Строк, где на конец ≠ на начало + пришли − ушли: <b>'+unb.length+'</b> ('+
      unb.map(z=>esc(z.name)+' '+D.fmtNumber(z.e-z.b-z.in+z.out,true)).join(', ')+'). Так считает витрина движения отчёта при '+
      'выбранных фильтрах (например, переход стажёра в штат при типе численности «Вся») — так же в «Движении по специализациям». '
      :'В каждой строке: на начало + пришли всего − ушли всего = на конец. ')+
      'На начало, найм, отток и на конец в ИТОГО — как в водопаде выше. «В профессию» + «в активную» и «из профессии» + «из активной» — '+
      'переводы по витрине движения; с переводами водопада (флаги источника) могут расходиться на единицы. '+
      'Смена грейда внутри профессии в ИТОГО гасится: сколько пришли в грейды, столько из них ушли. '+
      'Грейд — на конец месяца, у найма — на день найма.</div></div>';
}

/* ---------- 2. Подразделения выбранной профессии ---------- */
const OU_TOP=8;
function unitBlock(ctx){
  const n=nodeOf(ctx), path=ctx.sel;
  if(!n)return '';
  const kids=kidsOf(path);
  const scope=kids>0?'Все профессии в отчёте · '+kids+' '+U.plural(kids,['профессия','профессии','профессий']):'Профессия «'+n.name+'»';
  const when='на '+(D.PER_PART?D.ASOF_LABEL:'конец '+D.MONTH_GEN[D.PER_C]);
  const head='<div class="st-cap">Где работают</div><div class="lp-ou-scope">'+esc(scope)+' · '+esc(when)+'</div>';
  const t=mixOf(path,'ou');
  if(t==null&&!(D.REAL&&Object.keys(D.REAL.mixVals('ou')||{}).length))
    return '<div class="st-sec lp-ou">'+head+'<p class="lp-ou-empty">Нет данных о подразделениях: блок появится после прогона '+
      'ноутбука ЛП с разрезом подразделений.</p></div>';
  const items=[];let na=0;
  Object.keys(t||{}).forEach(v=>{
    const x=Math.round(t[v]);if(!x)return;
    if(!v){na+=x;return}
    const p=v.split('|');
    items.push({key:p[0],name:p[1]||p[0],note:p[2]||'',value:x});
  });
  items.sort((a,b)=>b.value-a.value||a.name.localeCompare(b.name,'ru'));
  /* одинаковые названия в разных ветках — с родителем в подписи, в ключе — ключ подразделения */
  const sum=items.reduce((s,x)=>s+x.value,0)+na;
  if(!sum)return '<div class="st-sec lp-ou">'+head+'<p class="lp-ou-empty">В профессии нет людей при выбранных фильтрах — '+
    'долю считать не от чего.</p></div>';
  const K='rest:lpou', open=!!(ctx.mixOpen&&ctx.mixOpen.has(K));
  let shown=items, rest=[];
  if(items.length>OU_TOP+1){shown=items.slice(0,OU_TOP);rest=items.slice(OU_TOP)}
  const row=(x,cls,attr)=>'<tr'+(cls?' class="'+cls+'"':'')+(attr||'')+'><td class="txt"><span class="row-body">'+esc(x.name)+
    (x.note?'<span class="unit-sub">'+esc(x.note)+'</span>':'')+'</span></td><td class="lead">'+D.fmtInt(x.value)+'</td>'+
    '<td>'+pct(x.value/sum*100)+'</td></tr>';
  let body=shown.map(x=>row(x)).join('');
  if(rest.length){
    const rv=rest.reduce((s,x)=>s+x.value,0);
    body+=row({name:'Остальные'+(open?' ▾':' ▸'),note:rest.length+' '+U.plural(rest.length,['подразделение','подразделения','подразделений']),
      value:rv},'urow lp-rest',' data-btexp="'+K+'"'+U.tipAttr({title:'Остальные',text:open?'Клик — свернуть.':'Кликни, чтобы посмотреть остальные.'}));
    if(open)body+=rest.map(x=>row(x,'lvl2')).join('');
  }
  if(na)body+=row({name:NA,note:'нет подразделения 4-го уровня',value:na},'lp-na');
  return '<div class="st-sec lp-ou">'+head+
    '<table class="ptable btable lp-ou-t"><colgroup><col><col style="width:44px"><col style="width:54px"></colgroup>'+
    '<thead><tr><th class="txt">Подразделение</th><th'+U.tipAttr({title:'Человек',text:'Численность профессии в подразделении.'})+'>Чел.</th>'+
    '<th'+U.tipAttr({title:'Доля',text:'Доля подразделения в численности профессии: человек в подразделении ÷ всего '+D.fmtInt(sum)+
      ' × 100. Знаменатель один для всех строк, вместе с «Остальными» и «Не указано».'})+'>Доля</th></tr></thead>'+
    '<tbody><tr class="total top"><td class="txt">Всего</td><td class="lead">'+D.fmtInt(sum)+'</td><td>100%</td></tr>'+body+
    '</tbody></table><div class="lp-ou-note">Подразделение — 4-й уровень оргструктуры, как в дашборде ЛП. Численность — '+
    'как в карточке «Численность», под теми же фильтрами; на вкладках «Структура», «Отток» и «Найм» блок один и тот же.</div></div>';
}

/* ---------- подключение к экранам Hub ---------- */
const mv=SC.blocks.movement, mvView=mv.view;
mv.view=function(ctx){
  const h=mvView.call(this,ctx);
  return (ctx.sub||ctx.S.subTab)==='balance'?h+gradeTable(ctx):h;
};
let CUR=null;
['structure','turnover','hiring'].forEach(k=>{
  const b=SC.blocks[k];if(!b)return;
  const v=b.view;
  b.view=function(ctx){CUR=ctx;return v.call(this,ctx)};
});
/* блок подразделений — своей колонкой справа от содержимого вкладки (под степпером глав): «Что важно» Hub остаётся под
   графиками, как в Hub (31.10). Узкая панель — колонка уходит под содержимое (lp.css, @container stp) */
const story=U.story;
U.story=function(o){
  const c=CUR;CUR=null;
  const r=story(o), add=c?unitBlock(c):'';
  const i=r.indexOf('<div class="st-grid');
  if(!add||i<0||r.slice(-12)!=='</div></div>')return r;
  return r.slice(0,i)+'<div class="lp-cols"><div class="lp-main">'+r.slice(i,-6)+'</div><aside class="lp-side">'+add+'</aside></div></div>';
};

/* ---------- 3. Строка шапки про сегмент (23.12.2026, владелец: «убрать») ---------- */
/* В Hub под заголовком четвёртая строка #segNote (.rh-note): описание сегмента текущего логина и подсказка «Ты всегда можешь
   переключить юнит…» с кнопкой окна настройки. В ЛП сегмент датасета — общий для всех («Лидеры профессий»): он задаёт набор
   метрик при входе, а не сегмент руководителя, и строка под заголовком не нужна. Исходники Hub не меняются: строка снимается
   здесь — после prelude.js (разметка уже на странице) и до app.js (renderHead заполняет #segNote, только если элемент есть).
   Снимается целиком, вместе с подсказкой: элемента нет — места не занимает */
Array.prototype.forEach.call(document.querySelectorAll('#segNote'),n=>{if(n.parentNode)n.parentNode.removeChild(n)});
window.TPLP={gradeRows,unitBlock,gradeTable};
})();
