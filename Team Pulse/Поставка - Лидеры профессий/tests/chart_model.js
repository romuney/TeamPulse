// Модель чарта (файл 3) на стенде BI Analyst против эталона csv/. Без браузера: mount() не запускается (нет document).
// Запуск: node tests/chart_model.js   → таблица «показатель · эталон · дашборд · расхождение», код выхода 1 при расхождении.
var fs = require('fs'), vm = require('vm'), path = require('path');
var dir = path.join(__dirname, '..');
var ctx = { console: console, window: {} };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(dir, 'stand', 'bi_analyst_data.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(dir, '3. Proteus — чарт ЛП Team Pulse.js'), 'utf8'), ctx);
var P = ctx.lpParse(ctx.data), st = ctx.lpState0(P), M = ctx.lpModel(P, st);
var g = M.grades.reduce(function (a, x) { a.hc += x.hc; a.hc0 += x.hc0; a.gin += x.gin; a.gout += x.gout; return a; }, { hc: 0, hc0: 0, gin: 0, gout: 0 });
var r1 = function (v) { return v == null ? null : Math.round(v * 10) / 10; };
var checks = [
  ['Структура', 'Численность на конец периода (дек 2026)', 394, M.hcEnd],
  ['Структура', 'Численность на начало водопада (янв 2026)', 361, M.wf.start],
  ['Структура', 'Найм в водопаде (фев–дек)', 63, M.wf.hire],
  ['Структура', 'Переводы «в» (фев–дек)', 72, M.wf.tin],
  ['Структура', 'Отток в водопаде (фев–дек)', 48, M.wf.fire],
  ['Структура', 'Переводы «из» (фев–дек)', 54, M.wf.tout],
  ['Структура', 'Баланс водопада', 0, M.wf.end - M.wf.start - (M.wf.hire + M.wf.tin - M.wf.fire - M.wf.tout)],
  ['Структура', 'Сумма грейдов на декабрь', 394, g.hc],
  ['Структура', 'Сумма грейдов на январь', 361, g.hc0],
  ['Структура', 'Пришли в грейд / ушли из грейда', '101 / 101', g.gin + ' / ' + g.gout],
  ['Отток', 'Отток с начала года', 52, M.fireYtd],
  ['Отток', 'Текучесть накопительная, %', 13.5, r1(100 * M.turnYtd)],
  ['Найм', 'Найм с начала года', 70, M.hireYtd],
  ['Найм', 'Найм джунов', 37, M.junYtd],
  ['Найм', 'Доля джунов, %', 52.9, r1(M.junShare)],
  ['Найм', 'Найм тот же период 2025 (нет на стенде — ждём «нет данных»)', null, M.hirePy],
  ['Отток', 'Текучесть 2025 (нет на стенде — ждём «нет данных»)', null, M.turnPy == null ? null : M.turnPy]
];
var bad = 0;
console.log('Вкладка | Показатель | Эталон | Дашборд | Расхождение');
checks.forEach(function (c) { var ok = String(c[2]) === String(c[3]); if (!ok) bad++;
  var d = typeof c[2] === 'number' && typeof c[3] === 'number' ? Math.round((c[3] - c[2]) * 10) / 10 : (ok ? 0 : '≠');
  console.log(c[0] + ' | ' + c[1] + ' | ' + (c[2] == null ? 'нет данных' : c[2]) + ' | ' + (c[3] == null ? 'нет данных' : c[3]) + ' | ' + d + (ok ? '' : '  ← FAIL')); });
// фильтр: значение, которого нет в данных, — пустая выборка, а не нули
var M2 = ctx.lpModel(P, Object.assign({}, st, { paint: 'HQ' }));
if (!M2.empty) { bad++; console.log('FAIL: фильтр по отсутствующему значению не дал пустую выборку'); } else console.log('Фильтр «Покраска = HQ» на стенде без покраски → пустая выборка: ok');
// ошибки ответа
[['empty', []], ['fields', [{ x: 1 }]], ['nometa', [{ profession_name: 'A', j: '' }]]].forEach(function (c) { var p = ctx.lpParse(c[1]); if (p.err !== c[0] && !(c[0] === 'nometa' && p.err)) { bad++; console.log('FAIL: состояние ' + c[0] + ' → ' + p.err); } });
console.log(bad ? bad + ' расхождений' : 'Все проверки сошлись');
process.exit(bad ? 1 : 0);
