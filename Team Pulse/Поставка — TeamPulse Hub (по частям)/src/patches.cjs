const fs=require('fs'), path=require('path');
const local=f=>fs.readFileSync(path.join(__dirname,f),'utf8');
function replace(src,from,to){
  if(src.split(from).length!==2)throw new Error('Split build: incompatible source anchor: '+from.slice(0,90));
  return src.replace(from,to);
}
function read(root,file){
  if(file==='proteus/parts.js')return local('parts.js');
  if(file==='proteus/loader.js')return local('loader.js');
  let src=fs.readFileSync(path.join(root,file),'utf8');
  if(file==='proteus/real.js')src=require('./dict-cache.cjs').patch(src,replace);
  if(file==='proteus/prelude.js'){
    src=require('./frame-ready.cjs')(src,replace);
    src=replace(src,"window.TP_REAL=window.TPREAL.build(typeof data!=='undefined'?data:[]);",
      "window.TP_REAL=window.TP_TIMING.measure('model',()=>window.TPREAL.build(typeof data!=='undefined'?data:[]));");
  }
  if(file==='index.html'){
    // 10.12 (owner): «Team Pulse» instead of «Сводка» in the nav is a single-delivery change only.
    src=replace(src,'<div class="nav-h nav-brand">Team Pulse</div>','<div class="nav-h">Сводка</div>');
  }
  if(file==='data.js'){
    // Rendering readiness only. The scheduler still applies a new core as soon
    // as the active tab's own data is ready; facts remain usable in preview.
    // 10.12: annual review rows (rvc/rvyear/…) arrive in people; meta.rv in core.
    src=replace(src,"ai:['aux']};","ai:['aux'],review:['people']};");
    src=replace(src,"const PART_NAMES=", "Object.keys(BLOCK_PARTS).forEach(k=>{if(BLOCK_PARTS[k].indexOf('aux')<0)BLOCK_PARTS[k].push('aux')});\nconst PART_NAMES=");
    // 29.12 (owner): leader segments are ported to the split delivery. meta.seg rides in the meta row of the core
    // part, and the report first runs only once core has arrived (parts.js), so DEFAULT_STATE already carries the
    // segment preset at the first paint. The replace only pins the anchor: a changed source fails the build instead
    // of silently dropping the preset.
    src=replace(src,'const g=REAL&&REAL.seg;','const g=REAL&&REAL.seg;');
  }
  if(file==='screens/monitor.js'){
    // 29.12 (owner): weekly monitoring is ported to the split delivery. The «Месяц | Неделя» switch comes from the
    // common source unchanged; the replace only pins its anchor, so a changed source fails the build instead of
    // silently dropping the switch. Weekly rows «mw» arrive in aux (build-sql.py keeps the mw branch); every block
    // already waits for aux (BLOCK_PARTS above), so the weekly screen is never drawn before its rows.
    src=replace(src,"panelEnd(S){return (S.subTab||'activity')==='activity'?perSwitch(S.monPer==='w'):''},",
      "panelEnd(S){return (S.subTab||'activity')==='activity'?perSwitch(S.monPer==='w'):''},");
  }
  // Readiness is presentation state, not a change to the golden data model.
  // Recompute from the current API after each background merge.
  if(file==='screens/_block.js'){
    src=replace(src,'const DEV_TABS={','function devOf(bk,sub){\nconst DEV_TABS={');
    src=replace(src,'function devOf(bk,sub){\n  const lv=DEV_LIVE[bk];','  const lv=DEV_LIVE[bk];');
  }
  if(file==='screens/structure.js'){
    // The stream dimension arrives in people, after the screen module first
    // runs on core. Read the current model rather than freezing a four-tab list.
    src=replace(src,"  subTabs:[['portrait','Портрет сотрудника'],['level','Уровень позиции'],['work','Оформление']]\n    .concat(D.MIX_BY_KEY.stream?[['stream','Стримы']]:[]).concat([['custom','Конструктор']]),",
      "  get subTabs(){return [['portrait','Портрет сотрудника'],['level','Уровень позиции'],['work','Оформление']]\n    .concat(D.MIX_BY_KEY.stream?[['stream','Стримы']]:[]).concat([['custom','Конструктор']]);},");
  }
  if(file==='story.js'){
    // Group keys are static, but their dimensions are populated by people.
    // A captured empty dims array otherwise leaves the restored stream chapter
    // saying 'нет людей' even though the table already contains live rows.
    src=replace(src,'    const tops=g.dims.map(dk=>mixTop(c.lp,dk)).filter(Boolean);',
      '    const current=D.MIX_GROUPS.find(x=>x.key===g.key)||g;\n    const tops=current.dims.map(dk=>mixTop(c.lp,dk)).filter(Boolean);');
  }
  if(file==='app.js'){
    // 29.12 (owner): weekly monitoring is ported — S.monPer from the link («mper=w») and the switch click handler
    // stay as in the common source; both replaces only pin their anchors.
    src=replace(src,"S.monPer=q.get('mper')==='w'?'w':'m';","S.monPer=q.get('mper')==='w'?'w':'m';");
    src=replace(src,"if(mpr){S.monPer=mpr.dataset.monper==='w'?'w':'m';render(true);return}",
      "if(mpr){S.monPer=mpr.dataset.monper==='w'?'w':'m';render(true);return}");
    // Single-chart load diagnostics (82d32b4) are not part of this delivery; TP_TIMING covers the parts.
    src=replace(src,"const diag=$('#reportTiming');","const diag=null;");
    src=replace(src,'function navDev(bk){','function navDev(bk){return "";');
    src=replace(src,"  html+=pe0?", "  html+=D.partsWait('onepager').indexOf('aux')>=0?'<span class=\"chip bench\" role=\"status\">'+(D.partsLate('onepager').indexOf('aux')>=0?'Не удалось загрузить базу сравнения':'База сравнения загружается')+'</span>':pe0?");
    src=replace(src,"+' чел.<br>'+(band?", "+' чел.<br>'+(D.partsWait('onepager').indexOf('aux')>=0?'База сравнения загружается.':band?");
    src=replace(src,"if(D.partsWait(bk).length)return null;","if(D.partsWait(bk).length||D.partsWait('onepager').indexOf('aux')>=0)return null;");
    src=replace(src,': D.partsWait(S.tab).length ? partWaitView(S.tab)',
      ': (D.partsWait(S.tab).length || STORE.previewTab===S.tab) ? partWaitView(S.tab)+SC.corePreview(S)');
    src=replace(src,'/* ---------- старт ---------- */',local('refresh.js')+'\n/* ---------- старт ---------- */');
    const start=src.indexOf('function partWaitView(tab){'), end=src.indexOf('/*:split*/',start);
    if(start<0||end<0)throw new Error('Split build: missing partWaitView');
    src=src.slice(0,start)+local('status.js')+'\n'+src.slice(end);
    src=replace(src,'  const mask=maskOf(next);','  const mask=maskOf(next);\n  window.TP_TIMING.intent();\n  STORE.latestRequestedSig=sig;\n  if(STORE.recheckParts)STORE.recheckParts();');
    src=replace(src,'    if(changed){if(next.unit!==S.unit)',
      '    if(changed||(STORE.pending&&STORE.pending.sig!==sigOf(next))){if(next.unit!==S.unit)');
    src=replace(src,"    STORE.warn='Фильтры не применились:","    STORE.latestRequestedSig=echoSig();\n    STORE.warn='Фильтры не применились:");
    src=replace(src,'function render(keepScroll,quiet){',`function render(keepScroll,quiet){
  if(STORE.previewTab&&STORE.previewTab!==S.tab)STORE.previewTab=null;
  const tpRenderStart=window.TP_TIMING.now();
  if(STORE.pending&&STORE.recheckParts)STORE.recheckParts();`);
    src=replace(src,'Догружаю детали…','Отчёт доступен · остальные данные загружаются');
    src=replace(src,'  if(STORE){STORE.S=S;STORE.ui={tq,splitMode,splitUnit,splitShare}}',
      '  if(STORE){STORE.S=S;STORE.ui={tq,splitMode,splitUnit,splitShare}}\n  window.TP_TIMING.record("render",tpRenderStart);');
    src=replace(src,'function renderNav(){','function renderNav(){\n  const tpNavStart=window.TP_TIMING.now();');
    src=replace(src,"    navBtn(b.key,b.name,navSig(b.key),navDev(b.key))).join('');",
      "    navBtn(b.key,b.name,navSig(b.key),navDev(b.key))).join('');\n  window.TP_TIMING.record('nav',tpNavStart);");
  }
  if(file==='screens/onepager.js'){
    src=require('./onepager.cjs')(src,replace);
    src=replace(src,'function blockDevTag(bk){','function blockDevTag(bk){return "";');
    src=src.replaceAll('Метрики без источника: цифры условные, выводов по ним нет.','Данные этих показателей не получены. Выводы по ним не строятся.')
      .replaceAll('В разработке','Нет данных').replaceAll(' в разработке',' без данных');
  }
  if(file==='ui.js'){
    const a=src.indexOf('function devTip(stage){'), b=src.indexOf('/* План по каталогу',a);
    if(a<0||b<0)throw new Error('Split build: missing availability UI');
    src=src.slice(0,a)+`function devTip(){return {title:'Нет данных',text:'Ответ для этого показателя не получен. Выводы по нему не строятся.'}}
function devTag(){return ''}
function devNote(){return ''}
`+src.slice(b);
    src=src.replaceAll('Метрика в разработке: цифры условные, поэтому выводов нет.','Данные показателя не получены, поэтому выводов нет.')
      .replaceAll('В разработке: цифры условные.','Данные не получены.')
      .replaceAll('в разработке','нет данных').replaceAll('в разраб.','без данных');
  }
  if(file==='styles.css')src+='\n.part-wait.tp-part-status{min-height:0;align-items:flex-start;text-align:left;padding:16px;margin-bottom:16px;gap:8px}.tp-details-ready{position:fixed;right:24px;bottom:24px;z-index:20;max-width:calc(100% - 48px)}\n';
  if(file==='screens/_block.js')src+='\n'+local('preview.js');
  if(file==='insights.js'||file==='app.js')src=require('./insight-cache.cjs').patch(src,replace);
  return src;
}
module.exports={read};
