/* Team Pulse · Лидеры профессий — кастомный чарт Proteus (ES5, без библиотек).
   Датасет — «2. Proteus — датасет ЛП Team Pulse.sql»: строка на профессию, поле j — строки lp_teampulse.
   Вкладки: Структура численности · Отток · Найм. Фильтры — как в Team Pulse Hub, подразделение заменено профессией.
   Правила (как в Hub): нет знаменателя — «нет данных», а не 0; текучесть — отток / среднесписочная, накопительная —
   сумма месячных с января; изменение — к названному месяцу. Окно водопада — CFG.window: 'lp12' (как в ЛП,
   12 мес. до месяца отчёта) или 'ytd' (как в Hub, от 31 декабря). */

var CFG = { ns: 'lptp', window: 'lp12', title: 'Team Pulse · Лидеры профессий',
  F: ['kind', 'month', 'grade', 'sen', 'paint', 'it', 'staff', 'act', 'cat1', 'cat2',
      'hc', 'hire', 'tin_prof', 'tin_act', 'fire', 'tout_prof', 'tout_act', 'gin', 'gout', 'cnt'],
  NUMF: 10, SEN: ['Junior', 'Middle', 'Senior/Lead', 'n/a'],
  ACT_ALL: 'Вся численность', ACT_DEF: 'Активная',
  MON: ['янв.', 'февр.', 'март', 'апр.', 'май', 'июнь', 'июль', 'авг.', 'сент.', 'окт.', 'нояб.', 'дек.'],
  MONG: ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
  C: { act: '#245FD4', soft: '#7FA2E6', hire: '#14A38B', hireS: '#66C8AE', fire: '#8A4FD8', fireS: '#A88AD9',
       tin: '#2E9BE0', tout: '#2448A8', ink: '#1f1f1f', ink2: '#3a3f4a', muted: '#6b717c', line: '#e7e9ee', track: '#f1f3f6' } };

/* ---------- данные: разбор ответа ---------- */
function lpNum(v) { var x = parseFloat(v); return isFinite(x) ? x : 0; }
function lpParse(raw) {
  var out = { ok: true, err: '', missing: [], meta: { rep: '', built: '' }, profs: {}, names: [] };
  if (!raw || !raw.length) { out.ok = false; out.err = 'empty'; return out; }
  var need = ['profession_name', 'j'], i, k;
  for (i = 0; i < need.length; i++) if (!(need[i] in raw[0])) out.missing.push(need[i]);
  if (out.missing.length) { out.ok = false; out.err = 'fields'; return out; }
  for (i = 0; i < raw.length; i++) {
    var p = String(raw[i].profession_name == null ? '' : raw[i].profession_name), j = String(raw[i].j == null ? '' : raw[i].j);
    if (!p) { var mt = j.split('\t'); if (mt[0] === 'meta') { out.meta.rep = (mt[1] || '').slice(0, 10); out.meta.built = mt[2] || ''; } continue; }
    var lines = j ? j.split('\n') : [], rows = [];
    for (k = 0; k < lines.length; k++) {
      var a = lines[k].split('\t');
      if (a.length < CFG.F.length) { out.ok = false; out.err = 'format'; continue; }
      var r = {}, f;
      for (f = 0; f < CFG.F.length; f++) r[CFG.F[f]] = f < CFG.NUMF ? a[f] : lpNum(a[f]);
      r.month = r.month.slice(0, 7);
      rows.push(r);
    }
    if (!out.profs[p]) { out.profs[p] = []; out.names.push(p); }
    out.profs[p] = out.profs[p].concat(rows);
  }
  out.names.sort(function (a, b) { return a.localeCompare(b, 'ru'); });
  if (!out.names.length && out.ok) { out.ok = false; out.err = 'noaccess'; }
  if (!out.meta.rep && out.ok) { out.ok = false; out.err = 'nometa'; }
  if (out.meta.rep) out.meta.rep = out.meta.rep.slice(0, 7);
  return out;
}

/* ---------- месяцы ---------- */
function lpShift(ym, d) { var y = +ym.slice(0, 4), m = +ym.slice(5, 7) - 1 + d; y += Math.floor(m / 12); m = ((m % 12) + 12) % 12; return y + '-' + (m < 9 ? '0' : '') + (m + 1); }
function lpMonName(ym, gen) { var m = +ym.slice(5, 7) - 1; return (gen ? CFG.MONG[m] : CFG.MON[m]) + ' ' + ym.slice(0, 4); }

/* ---------- модель ---------- */
function lpSum(rows, kind, test, field) { var s = 0, i; for (i = 0; i < rows.length; i++) { var r = rows[i]; if (r.kind === kind && (!test || test(r))) s += r[field]; } return s; }
function lpPass(st) { return function (r) { return (st.paint === 'all' || r.paint === st.paint) && (st.it === 'all' || r.it === st.it) && (st.staff === 'all' || r.staff === st.staff); }; }
function lpModel(P, st) {
  var all = P.profs[st.prof] || [], pass = lpPass(st), rows = [], i;
  for (i = 0; i < all.length; i++) if (pass(all[i])) rows.push(all[i]);
  var have = {}; for (i = 0; i < all.length; i++) if (all[i].kind === 'm') have[all[i].month] = 1; /* месяц есть в данных профессии — 0 под фильтром настоящий */
  var rep = st.month, M = { rep: rep, rows: rows, empty: rows.length === 0, act: st.act === CFG.ACT_DEF };
  function hc(m, t) { return have[m] ? lpSum(rows, 'm', function (r) { return r.month === m && (!t || t(r)); }, 'hc') : null; }
  function flow(a, b, f, t) { var s = 0, n = 0, j; for (j = 0; j < rows.length; j++) { var r = rows[j]; if (r.kind === 'm' && r.month > a && r.month <= b && (!t || t(r))) { s += r[f]; } } for (var m = lpShift(a, 1); m <= b; m = lpShift(m, 1)) if (have[m]) n++; return n ? s : null; }
  M.hcEnd = hc(rep); M.hcPrev = hc(lpShift(rep, -1)); M.hcDec = hc(lpShift(rep.slice(0, 4) + '-01', -1));
  var s0 = CFG.window === 'ytd' ? lpShift(rep.slice(0, 4) + '-01', -1) : lpShift(rep, -11);
  M.s0 = s0; M.hcStart = hc(s0);
  M.wf = { start: M.hcStart, end: M.hcEnd, hire: flow(s0, rep, 'hire'), tin: lpAdd(flow(s0, rep, 'tin_prof'), flow(s0, rep, 'tin_act')),
           fire: flow(s0, rep, 'fire'), tout: lpAdd(flow(s0, rep, 'tout_prof'), flow(s0, rep, 'tout_act')) };
  M.trend = []; for (i = -12; i <= 0; i++) { var mm = lpShift(rep, i); M.trend.push({ m: mm, v: hc(mm) }); }
  /* грейды × сеньорность на месяц отчёта и потоки окна */
  var g = {}, key;
  for (i = 0; i < rows.length; i++) { var r = rows[i]; if (r.kind !== 'm') continue; key = r.grade + '|' + r.sen;
    if (!g[key]) g[key] = { grade: r.grade, sen: r.sen, hc: 0, hc0: 0, hire: 0, fire: 0, gin: 0, gout: 0 };
    if (r.month === rep) g[key].hc += r.hc; if (r.month === s0) g[key].hc0 += r.hc;
    if (r.month > s0 && r.month <= rep) { g[key].hire += r.hire; g[key].fire += r.fire; g[key].gin += r.gin; g[key].gout += r.gout; } }
  M.grades = []; for (key in g) if (g.hasOwnProperty(key)) M.grades.push(g[key]);
  M.grades.sort(function (a, b) { var x = parseFloat(a.grade), y = parseFloat(b.grade); if (isFinite(x) && isFinite(y) && x !== y) return x - y; return a.grade < b.grade ? -1 : a.grade > b.grade ? 1 : 0; });
  /* текучесть: отток «Отток ЛП» (строки f) / среднесписочная по численности m; нет прошлого месяца — численность месяца (как в ЛП) */
  function turn(m, t, tf) { var c = hc(m, t); if (c == null) return null; var p = hc(lpShift(m, -1), t), sp = p == null ? c : (p + c) / 2;
    var f = lpSum(rows, 'f', function (r) { return r.month === m && (!tf || tf(r)); }, 'cnt'); return sp > 0 ? f / sp : null; }
  /* итог периода — только когда в данных есть все его месяцы; иначе «нет данных», а не неполная сумма */
  function cover(y, last) { for (var m = y + '-01'; m <= last; m = lpShift(m, 1)) if (!have[m]) return false; return true; }
  function ytd(y, last, fn) { if (!cover(y, last)) return null; var s = 0, n = 0; for (var m = y + '-01'; m <= last; m = lpShift(m, 1)) { var v = fn(m); if (v != null) { s += v; n++; } } return n ? s : null; }
  var y = rep.slice(0, 4), py = String(+y - 1), plast = py + rep.slice(4);
  function fsum(yy, last, t) { var s = 0, n = 0, j; for (j = 0; j < rows.length; j++) { var r = rows[j]; if (r.kind === 'f' && r.month >= yy + '-01' && r.month <= last && (!t || t(r))) s += r.cnt; }
    return cover(yy, last) ? s : null; }
  M.y = y; M.py = py;
  M.fireYtd = fsum(y, rep); M.firePy = fsum(py, plast);
  M.turnYtd = ytd(y, rep, function (m) { return turn(m); }); M.turnPy = ytd(py, plast, function (m) { return turn(m); });
  M.turnM = turn(rep);
  M.turnCum = []; M.turnCumPy = [];
  for (i = 1; i <= 12; i++) { var mo = (i < 10 ? '0' : '') + i; M.turnCum.push(y + '-' + mo <= rep ? ytd(y, y + '-' + mo, function (m) { return turn(m); }) : null);
    M.turnCumPy.push(ytd(py, py + '-' + mo, function (m) { return turn(m); })); }
  M.bySen = CFG.SEN.map(function (s) { var t = function (r) { return r.sen === s; };
    return { name: s, fire: fsum(y, rep, t), turn: ytd(y, rep, function (m) { return turn(m, t, t); }), turnPy: ytd(py, plast, function (m) { return turn(m, t, t); }) }; })
    .filter(function (x) { return x.fire || x.turn; });
  function cats(kind, field, yy, last) { var o = {}, j; for (j = 0; j < rows.length; j++) { var r = rows[j]; if (r.kind === kind && r.month >= yy + '-01' && r.month <= last) o[r[field]] = (o[r[field]] || 0) + r.cnt; } return o; }
  function list(o, oPy, tot, mk) { var a = [], k; for (k in o) if (o.hasOwnProperty(k)) a.push(mk(k, o[k], oPy ? (oPy[k] || 0) : null, tot)); a.sort(function (p, q) { return q.v - p.v; }); return a; }
  var ini = cats('f', 'cat1', y, rep), rea = cats('f', 'cat2', y, rep), reaPy = cover(py, plast) ? cats('f', 'cat2', py, plast) : null, gr = cats('f', 'grade', y, rep);
  M.byInit = list(ini, null, M.fireYtd, function (k, v) { var t = function (r) { return r.cat1 === k; };
    return { name: k, v: v, turn: ytd(y, rep, function (m) { var c = hc(m); if (c == null) return null; var p = hc(lpShift(m, -1)), sp = p == null ? c : (p + c) / 2;
      return sp > 0 ? lpSum(rows, 'f', function (r) { return r.month === m && t(r); }, 'cnt') / sp : null; }) }; });
  M.byReason = list(rea, reaPy, M.fireYtd, function (k, v, vp) { return { name: k, v: v, py: vp }; });
  M.byGradeFire = list(gr, null, M.fireYtd, function (k, v) { return { name: k, v: v }; });
  /* найм: строки h («Найм - ЛП») */
  function hsum(yy, last, t) { var s = 0, j; for (j = 0; j < rows.length; j++) { var r = rows[j]; if (r.kind === 'h' && r.month >= yy + '-01' && r.month <= last && (!t || t(r))) s += r.cnt; }
    return cover(yy, last) ? s : null; }
  var hasPy = cover(py, plast);
  M.hireYtd = hsum(y, rep); M.hirePy = hasPy ? hsum(py, plast) : null;
  var jun = function (r) { return r.sen === 'Junior'; };
  M.junYtd = hsum(y, rep, jun); M.junPy = hasPy ? hsum(py, plast, jun) : null;
  M.junShare = M.hireYtd ? 100 * M.junYtd / M.hireYtd : null; M.junSharePy = M.hirePy ? 100 * M.junPy / M.hirePy : null;
  M.hireMon = []; for (i = -11; i <= 0; i++) { var hm = lpShift(rep, i), o = { m: hm, tot: 0 };
    CFG.SEN.forEach(function (s) { o[s] = lpSum(rows, 'h', function (r) { return r.month === hm && r.sen === s; }, 'cnt'); o.tot += o[s]; }); o.has = !!have[hm]; M.hireMon.push(o); }
  M.byChannel = list(cats('h', 'cat1', y, rep), hasPy ? cats('h', 'cat1', py, plast) : null, M.hireYtd, function (k, v, vp) { return { name: k, v: v, py: vp }; });
  M.hasPy = hasPy;
  return M;
}
function lpAdd(a, b) { return a == null && b == null ? null : (a || 0) + (b || 0); }

/* ---------- формат (как TPDATA.fmtNumber: одна десятичная, запятая, без «,0»; null — «нет данных») ---------- */
function lpFmt(v, signed, dec) { if (v == null || !isFinite(v)) return null; var d = dec == null ? 1 : dec, x = Math.round(v * Math.pow(10, d)) / Math.pow(10, d);
  if (x === 0) x = 0; var s = String(Math.abs(x)).replace('.', ','), int = s.split(',')[0].replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0');
  s = int + (s.indexOf(',') >= 0 ? ',' + s.split(',')[1] : ''); return (x < 0 ? '\u2212' : signed && x > 0 ? '+' : '') + s; }
function lpV(v, unit, signed) { var s = lpFmt(v, signed); return s == null ? '<span class="lp-na">нет данных</span>' : s + (unit || ''); }
function lpEsc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
function lpLabel(v) { return v === 'n/a' || v === '-' || v === '' ? 'не указано' : v; }

/* ---------- разметка ---------- */
function lpKpi(name, val, sub, tip) { return '<div class="lp-kpi" title="' + lpEsc(tip || '') + '"><div class="lp-kn">' + lpEsc(name) + '</div><div class="lp-kv">' + val + '</div><div class="lp-ks">' + (sub || '&nbsp;') + '</div></div>'; }
function lpDelta(cur, prev, label, unit, pp) { if (cur == null || prev == null) return ''; var d = cur - prev; return lpFmt(d, true) + (pp ? ' п.п.' : unit || '') + ' ' + label; }
function lpTable(head, rows, foot) { return '<table class="lp-t"><thead><tr>' + head.map(function (h, i) { return '<th' + (i ? ' class="n"' : '') + '>' + h + '</th>'; }).join('') + '</tr></thead><tbody>' +
  (foot || '') + rows.join('') + '</tbody></table>'; }
function lpBar(v, max, col) { var w = max > 0 && v > 0 ? Math.max(1, Math.round(100 * v / max)) : 0; return '<div class="lp-bar"><i style="width:' + w + '%;background:' + col + '"></i></div>'; }
function lpPanel(title, sub, body) { return '<section class="lp-p"><h3>' + lpEsc(title) + '</h3>' + (sub ? '<div class="lp-ps">' + sub + '</div>' : '') + body + '</section>'; }

/* SVG: водопад */
function lpWaterfall(w, wf) {
  if (wf.start == null || wf.end == null) return '<div class="lp-empty">Нет данных для водопада за это окно</div>';
  var steps = [['Начало', wf.start, 'tot'], ['Найм', wf.hire, '+'], ['Переводы в', wf.tin, '+'], ['Отток', wf.fire, '-'], ['Переводы из', wf.tout, '-'], ['Конец', wf.end, 'tot']];
  var H = 230, top = 26, bot = H - 40, x0 = 12, n = steps.length, bw = (w - 24) / n, lvl = 0, mx = 0, i, out = [];
  var run = wf.start; mx = Math.max(wf.start, wf.end); for (i = 1; i < 5; i++) { run += (steps[i][2] === '+' ? 1 : -1) * (steps[i][1] || 0); mx = Math.max(mx, run, run + (steps[i][2] === '-' ? (steps[i][1] || 0) : 0)); }
  var y = function (v) { return bot - (bot - top) * v / (mx || 1); };
  out.push('<svg class="lp-svg" width="' + w + '" height="' + H + '" viewBox="0 0 ' + w + ' ' + H + '">');
  out.push('<line x1="' + x0 + '" x2="' + (w - 12) + '" y1="' + bot + '" y2="' + bot + '" stroke="' + CFG.C.line + '"/>');
  lvl = 0;
  for (i = 0; i < n; i++) { var s = steps[i], v = s[1] || 0, a, b, col;
    if (s[2] === 'tot') { a = 0; b = v; col = CFG.C.soft; lvl = v; } else if (s[2] === '+') { a = lvl; b = lvl + v; lvl = b; col = CFG.C.hireS; } else { a = lvl - v; b = lvl; lvl = a; col = CFG.C.fireS; }
    var bx = x0 + i * bw + bw * 0.18, ww = bw * 0.64, yt = y(Math.max(a, b)), yb = y(Math.min(a, b));
    out.push('<rect x="' + bx.toFixed(1) + '" y="' + yt.toFixed(1) + '" width="' + ww.toFixed(1) + '" height="' + Math.max(1, yb - yt).toFixed(1) + '" rx="2" fill="' + col + '"><title>' + lpEsc(s[0] + ': ' + (s[1] == null ? 'нет данных' : lpFmt(s[1]))) + '</title></rect>');
    out.push('<text x="' + (bx + ww / 2).toFixed(1) + '" y="' + (yt - 6).toFixed(1) + '" text-anchor="middle" class="lp-tv">' + (s[1] == null ? '—' : (s[2] === 'tot' ? '' : s[2] === '+' ? '+' : '\u2212') + lpFmt(s[1])) + '</text>');
    out.push('<text x="' + (bx + ww / 2).toFixed(1) + '" y="' + (bot + 16) + '" text-anchor="middle" class="lp-tl">' + s[0] + '</text>'); }
  out.push('</svg>'); return out.join('');
}
/* SVG: столбики по месяцам (одна серия или стопка сеньорностей) */
function lpBars(w, items, opt) {
  var H = 200, top = 22, bot = H - 26, n = items.length, bw = (w - 24) / n, mx = 0, i, out = [];
  for (i = 0; i < items.length; i++) if (items[i].v != null) mx = Math.max(mx, items[i].v);
  out.push('<svg class="lp-svg" width="' + w + '" height="' + H + '" viewBox="0 0 ' + w + ' ' + H + '"><line x1="12" x2="' + (w - 12) + '" y1="' + bot + '" y2="' + bot + '" stroke="' + CFG.C.line + '"/>');
  for (i = 0; i < n; i++) { var it = items[i], cx = 12 + i * bw + bw / 2, ww = Math.min(34, bw * 0.62);
    out.push('<text x="' + cx.toFixed(1) + '" y="' + (bot + 15) + '" text-anchor="middle" class="lp-tl">' + CFG.MON[+it.m.slice(5, 7) - 1] + '</text>');
    if (it.v == null) { out.push('<text x="' + cx.toFixed(1) + '" y="' + (bot - 6) + '" text-anchor="middle" class="lp-tl">—</text>'); continue; }
    var yb = bot, parts = it.parts || [[it.v, opt.col]], k, tip = lpMonName(it.m) + ': ' + lpFmt(it.v);
    for (k = 0; k < parts.length; k++) { var h = (bot - top) * (parts[k][0] / (mx || 1)); if (h <= 0) continue;
      out.push('<rect x="' + (cx - ww / 2).toFixed(1) + '" y="' + (yb - h).toFixed(1) + '" width="' + ww.toFixed(1) + '" height="' + h.toFixed(1) + '" fill="' + parts[k][1] + '"><title>' + lpEsc(tip + (parts[k][2] ? ' · ' + parts[k][2] + ' ' + lpFmt(parts[k][0]) : '')) + '</title></rect>'); yb -= h; }
    out.push('<text x="' + cx.toFixed(1) + '" y="' + (yb - 5).toFixed(1) + '" text-anchor="middle" class="lp-tv">' + lpFmt(it.v) + '</text>'); }
  out.push('</svg>'); return out.join('');
}
/* SVG: накопительная текучесть, этот год и прошлый (янв.–дек.) */
function lpYoy(w, cur, prev, y, py) {
  var H = 210, top = 24, bot = H - 26, mx = 0, i, out = [], x = function (i) { return 24 + i * (w - 48) / 11; };
  for (i = 0; i < 12; i++) { if (cur[i] != null) mx = Math.max(mx, cur[i]); if (prev[i] != null) mx = Math.max(mx, prev[i]); }
  var yy = function (v) { return bot - (bot - top) * v / (mx || 1); };
  function path(a) { var d = '', pen = false; for (var j = 0; j < 12; j++) { if (a[j] == null) { pen = false; continue; } d += (pen ? 'L' : 'M') + x(j).toFixed(1) + ' ' + yy(a[j]).toFixed(1); pen = true; } return d; }
  out.push('<svg class="lp-svg" width="' + w + '" height="' + H + '" viewBox="0 0 ' + w + ' ' + H + '"><line x1="12" x2="' + (w - 12) + '" y1="' + bot + '" y2="' + bot + '" stroke="' + CFG.C.line + '"/>');
  out.push('<path d="' + path(prev) + '" fill="none" stroke="' + CFG.C.act + '" stroke-opacity=".32" stroke-width="2"/>');
  out.push('<path d="' + path(cur) + '" fill="none" stroke="' + CFG.C.act + '" stroke-width="2.4"/>');
  for (i = 0; i < 12; i++) { out.push('<text x="' + x(i).toFixed(1) + '" y="' + (bot + 15) + '" text-anchor="middle" class="lp-tl">' + CFG.MON[i] + '</text>');
    if (cur[i] != null) out.push('<circle cx="' + x(i).toFixed(1) + '" cy="' + yy(cur[i]).toFixed(1) + '" r="3" fill="' + CFG.C.act + '"><title>' + CFG.MON[i] + ' ' + y + ': ' + lpFmt(100 * cur[i]) + '%' + (prev[i] != null ? ' · ' + py + ': ' + lpFmt(100 * prev[i]) + '%' : '') + '</title></circle>' +
      '<text x="' + x(i).toFixed(1) + '" y="' + (yy(cur[i]) - 8).toFixed(1) + '" text-anchor="middle" class="lp-tv">' + lpFmt(100 * cur[i]) + '</text>'); }
  out.push('<g class="lp-tl"><rect x="' + (w - 150) + '" y="4" width="14" height="3" fill="' + CFG.C.act + '"/><text x="' + (w - 132) + '" y="9">' + y + '</text><rect x="' + (w - 90) + '" y="4" width="14" height="3" fill="' + CFG.C.act + '" fill-opacity=".32"/><text x="' + (w - 72) + '" y="9">' + py + '</text></g>');
  out.push('</svg>'); return out.join('');
}

/* ---------- экраны ---------- */
function lpFilters(P, st) {
  var all = P.profs[st.prof] || [];
  function vals(f) { var o = {}, a = [], i; for (i = 0; i < all.length; i++) o[all[i][f]] = 1; for (var k in o) if (o.hasOwnProperty(k)) a.push(k); return a.sort(); }
  function sel(id, label, cur, opts, note) { return '<label class="lp-f"><span>' + label + '</span><select data-f="' + id + '">' + opts.map(function (o) {
    return '<option value="' + lpEsc(o[0]) + '"' + (o[0] === cur ? ' selected' : '') + (o[2] ? ' disabled' : '') + '>' + lpEsc(o[1]) + '</option>'; }).join('') + '</select>' + (note ? '<em>' + note + '</em>' : '') + '</label>'; }
  var all3 = function (f) { return [['all', 'Все']].concat(vals(f).map(function (v) { return [v, lpLabel(v)]; })); };
  var months = []; for (var i = 0; i < 13; i++) { var m = lpShift(P.meta.rep, -i); months.push([m, lpMonName(m)]); }
  return '<div class="lp-filters">' +
    sel('prof', 'Профессия', st.prof, P.names.map(function (n) { return [n, n]; })) +
    sel('paint', 'Покраска', st.paint, all3('paint')) + sel('it', 'IT-разрез', st.it, all3('it')) + sel('staff', 'Занятость', st.staff, all3('staff')) +
    sel('act', 'Тип численности', st.act, [[CFG.ACT_DEF, CFG.ACT_DEF], [CFG.ACT_ALL, CFG.ACT_ALL + ' — нет в данных ЛП', true]], 'другие типы — нет в данных ЛП') +
    sel('month', 'Месяц отчёта', st.month, months) +
    '<button class="lp-reset" data-action="reset">Сбросить</button></div>';
}
function lpStructure(M) {
  var wf = M.wf, rep = M.rep, s = lpMonName(M.s0, true), maxg = 0, rows = [];
  M.grades.forEach(function (g) { if (g.hc > maxg) maxg = g.hc; });
  M.grades.forEach(function (g) { if (!g.hc && !g.hc0 && !g.hire && !g.fire && !g.gin && !g.gout) return;
    rows.push('<tr><td><b class="nm">' + lpEsc(lpLabel(g.grade)) + '</b> <span class="lp-mt">' + lpEsc(lpLabel(g.sen)) + '</span></td><td class="n lead">' + lpFmt(g.hc) + '</td><td class="n">' + (M.hcEnd ? lpFmt(100 * g.hc / M.hcEnd) + '%' : '—') +
      '</td><td class="n">' + lpFmt(g.hc - g.hc0, true) + '</td><td class="n">' + lpFmt(g.hire) + '</td><td class="n">' + lpFmt(g.fire) + '</td><td class="n">' + lpFmt(g.gin) + '</td><td class="n">' + lpFmt(g.gout) + '</td><td class="bar">' + lpBar(g.hc, maxg, CFG.C.soft) + '</td></tr>'); });
  var tot = M.grades.reduce(function (a, g) { a.hc += g.hc; a.hc0 += g.hc0; a.hire += g.hire; a.fire += g.fire; a.gin += g.gin; a.gout += g.gout; return a; }, { hc: 0, hc0: 0, hire: 0, fire: 0, gin: 0, gout: 0 });
  var itog = '<tr class="tot"><td>ИТОГО</td><td class="n lead">' + lpFmt(tot.hc) + '</td><td class="n">100%</td><td class="n">' + lpFmt(tot.hc - tot.hc0, true) + '</td><td class="n">' + lpFmt(tot.hire) + '</td><td class="n">' + lpFmt(tot.fire) + '</td><td class="n">' + lpFmt(tot.gin) + '</td><td class="n">' + lpFmt(tot.gout) + '</td><td></td></tr>';
  return '<div class="lp-kpis">' +
    lpKpi('Численность', lpV(M.hcEnd), lpDelta(M.hcEnd, M.hcPrev, 'к ' + lpMonName(lpShift(rep, -1), true).replace(/ \d+$/, '')), 'Активная численность на конец месяца отчёта') +
    lpKpi('Прирост с начала года', lpV(M.hcEnd != null && M.hcDec != null ? M.hcEnd - M.hcDec : null, '', true), 'к 31 декабря ' + (+M.y - 1), 'Численность месяца отчёта минус численность на 31 декабря') +
    lpKpi('Найм за 12 месяцев', lpV(wf.hire), 'с ' + s, 'Найм в профессию за окно водопада') +
    lpKpi('Отток за 12 месяцев', lpV(wf.fire), 'с ' + s, 'Увольнения за окно водопада') + '</div>' +
    '<div class="lp-grid">' +
    lpPanel('Из чего сложилось изменение', 'конец ' + lpMonName(M.s0, true) + ' → конец ' + lpMonName(rep, true) + '. Переводы — смена профессии и переход в активную численность или из неё', '<div data-cw="wf"></div>') +
    lpPanel('Численность по месяцам', 'на конец месяца', '<div data-cw="hc"></div>') + '</div>' +
    lpPanel('Грейды', 'на конец ' + lpMonName(rep, true) + '; изменение, найм, отток и переходы между грейдами — с ' + s,
      lpTable(['', 'Чел.', 'Доля', 'Изм.', 'Найм', 'Отток', 'Пришли в грейд', 'Ушли из грейда', ''], rows, itog));
}
function lpTurnover(M) {
  var maxS = 0, maxR = 0, maxI = 0, top = M.byReason.slice(0, 12);
  M.bySen.forEach(function (x) { if (x.turn > maxS) maxS = x.turn; }); top.forEach(function (x) { if (x.v > maxR) maxR = x.v; }); M.byInit.forEach(function (x) { if (x.v > maxI) maxI = x.v; });
  var py = ' ' + M.py;
  return '<div class="lp-kpis">' +
    lpKpi('Отток с начала года', lpV(M.fireYtd), M.firePy != null ? lpFmt(M.firePy) + ' за тот же период' + py : 'нет данных за' + py, 'Увольнения с 1 января по месяц отчёта') +
    lpKpi('Текучесть накопительная', lpV(M.turnYtd == null ? null : 100 * M.turnYtd, '%'), lpDelta(M.turnYtd == null ? null : 100 * M.turnYtd, M.turnPy == null ? null : 100 * M.turnPy, 'к тому же периоду' + py, '', true), 'Текучесть с 1 января: сумма месячной. Лучше, когда ниже') +
    lpKpi('Текучесть месячная', lpV(M.turnM == null ? null : 100 * M.turnM, '%'), lpMonName(M.rep), 'Отток месяца к среднесписочной численности. Лучше, когда ниже') + '</div>' +
    lpPanel('Текучесть накопительная', 'этот год и прошлый, янв.–дек.', '<div data-cw="yoy"></div>') +
    '<div class="lp-grid">' +
    lpPanel('Кто уходит: сеньорность', 'с начала года', lpTable(['', 'Ушли', 'Текучесть', M.py, ''], M.bySen.map(function (x) {
      return '<tr><td><b class="nm">' + lpEsc(lpLabel(x.name)) + '</b></td><td class="n lead">' + lpFmt(x.fire) + '</td><td class="n">' + lpV(x.turn == null ? null : 100 * x.turn, '%') + '</td><td class="n">' + lpV(x.turnPy == null ? null : 100 * x.turnPy, '%') + '</td><td class="bar">' + lpBar(x.turn, maxS, CFG.C.fireS) + '</td></tr>'; }))) +
    lpPanel('Инициатор увольнения', 'с начала года', lpTable(['', 'Ушли', 'Доля', 'Текучесть', ''], M.byInit.map(function (x) {
      return '<tr><td><b class="nm">' + lpEsc(lpLabel(x.name)) + '</b></td><td class="n lead">' + lpFmt(x.v) + '</td><td class="n">' + (M.fireYtd ? lpFmt(100 * x.v / M.fireYtd) + '%' : '—') + '</td><td class="n">' + lpV(x.turn == null ? null : 100 * x.turn, '%') + '</td><td class="bar">' + lpBar(x.v, maxI, CFG.C.fireS) + '</td></tr>'; }))) + '</div>' +
    lpPanel('Почему уходят', 'с начала года' + (M.byReason.length > top.length ? ' · первые ' + top.length + ' из ' + M.byReason.length : ''), lpTable(['', 'Ушли', 'Доля', M.py, ''], top.map(function (x) {
      return '<tr><td><b class="nm" title="' + lpEsc(x.name) + '">' + lpEsc(lpLabel(x.name)) + '</b></td><td class="n lead">' + lpFmt(x.v) + '</td><td class="n">' + (M.fireYtd ? lpFmt(100 * x.v / M.fireYtd) + '%' : '—') + '</td><td class="n">' + (x.py == null ? '<span class="lp-na">нет данных</span>' : lpFmt(x.py)) + '</td><td class="bar">' + lpBar(x.v, maxR, CFG.C.fireS) + '</td></tr>'; })));
}
function lpHiring(M) {
  var maxC = 0; M.byChannel.forEach(function (x) { if (x.v > maxC) maxC = x.v; });
  var py = ' ' + M.py;
  return '<div class="lp-kpis">' +
    lpKpi('Найм с начала года', lpV(M.hireYtd), M.hirePy != null ? lpFmt(M.hirePy) + ' за тот же период' + py : 'нет данных за' + py, 'Найм в компанию, из учебной группы и стажёры в штат') +
    lpKpi('Доля джунов в найме', lpV(M.junShare, '%'), lpDelta(M.junShare, M.junSharePy, 'к тому же периоду' + py, '', true), 'Принятые Junior к найму с начала года (Intern, Junior, Junior+)') +
    lpKpi('Приняли джунов', lpV(M.junYtd), M.junPy != null ? lpFmt(M.junPy) + ' за тот же период' + py : '', 'С начала года') + '</div>' +
    lpPanel('Найм по месяцам', 'за 12 месяцев, по сеньорности: <i class="lp-k" style="background:' + CFG.C.hire + '"></i>Junior <i class="lp-k" style="background:' + CFG.C.hireS + '"></i>Middle <i class="lp-k" style="background:#B9E4D7"></i>Senior/Lead', '<div data-cw="hire"></div>') +
    lpPanel('Каналы найма', 'с начала года', lpTable(['', 'Приняли', 'Доля', M.py, ''], M.byChannel.map(function (x) {
      return '<tr><td><b class="nm">' + lpEsc(lpLabel(x.name)) + '</b></td><td class="n lead">' + lpFmt(x.v) + '</td><td class="n">' + (M.hireYtd ? lpFmt(100 * x.v / M.hireYtd) + '%' : '—') + '</td><td class="n">' + (x.py == null ? '<span class="lp-na">нет данных</span>' : lpFmt(x.py)) + '</td><td class="bar">' + lpBar(x.v, maxC, CFG.C.hireS) + '</td></tr>'; })));
}

var LP_TABS = [['structure', 'Структура численности'], ['turnover', 'Отток'], ['hiring', 'Найм']];
function lpState0(P) {
  var best = P.names[0] || '', bv = -1, i;
  for (i = 0; i < P.names.length; i++) { var s = lpSum(P.profs[P.names[i]], 'm', function (r) { return r.month === P.meta.rep; }, 'hc'); if (s > bv) { bv = s; best = P.names[i]; } }
  return { prof: best, paint: 'all', it: 'all', staff: 'all', act: CFG.ACT_DEF, month: P.meta.rep, tab: 'structure' };
}
function lpErr(P) {
  var t = { empty: 'Датасет не вернул строк. Проверьте, что ноутбук «ЛП — ноут Team Pulse» отработал и таблица lp_teampulse выгружена.',
    fields: 'В ответе датасета нет полей: ' + P.missing.join(', ') + '. Проверьте «Измерения» чарта: profession_name, n_rows, j.',
    format: 'Строки ответа не того формата (ждём 20 полей через табуляцию). Замените датасет из файла 2 целиком.',
    noaccess: 'У этого логина нет доступа ни к одной профессии (таблица access_to_digest_lp).',
    nometa: 'В ответе нет строки meta с месяцем отчёта — ноутбук не дописал её в lp_teampulse.' };
  return '<div class="lp-msg"><b>Отчёт не может показать данные.</b><br>' + lpEsc(t[P.err] || P.err) + '</div>';
}
function lpHTML(P, st) {
  if (!P.ok) return lpErr(P);
  var M = lpModel(P, st), body;
  if (M.empty) body = '<div class="lp-msg">Нет данных под выбранные фильтры. Нажмите «Сбросить», чтобы вернуться к значениям по умолчанию.</div>';
  else body = st.tab === 'turnover' ? lpTurnover(M) : st.tab === 'hiring' ? lpHiring(M) : lpStructure(M);
  return '<header class="lp-h"><div class="lp-ttl">' + CFG.title + '<span>' + lpEsc(st.prof) + ' · данные на ' + lpEsc(P.meta.built || lpMonName(P.meta.rep)) + '</span></div>' + lpFilters(P, st) +
    '<nav class="lp-tabs">' + LP_TABS.map(function (t) { return '<button data-view="' + t[0] + '" class="' + (st.tab === t[0] ? 'on' : '') + '">' + t[1] + '</button>'; }).join('') + '</nav></header>' +
    '<main class="lp-b">' + body + '</main>';
}
function lpCharts(P, st) {
  if (!P.ok) return {}; var M = lpModel(P, st);
  return { wf: function (w) { return lpWaterfall(w, M.wf); },
    hc: function (w) { return lpBars(w, M.trend.map(function (x) { return { m: x.m, v: x.v }; }), { col: CFG.C.soft }); },
    yoy: function (w) { return lpYoy(w, M.turnCum, M.turnCumPy, M.y, M.py); },
    hire: function (w) { var cols = { 'Junior': CFG.C.hire, 'Middle': CFG.C.hireS, 'Senior/Lead': '#B9E4D7', 'n/a': '#d3d8e0' };
      return lpBars(w, M.hireMon.map(function (x) { return { m: x.m, v: x.has ? x.tot : null, parts: CFG.SEN.map(function (s) { return [x[s], cols[s], s]; }) }; }), {}); } };
}
var LP_CSS = '.lptp-overlay{position:absolute;inset:0;overflow:auto;background:#f6f7f8;font-family:Arial,Helvetica,sans-serif;color:#1f1f1f;font-size:12.5px}' +
  '.lptp-overlay *{box-sizing:border-box;font-family:Arial,Helvetica,sans-serif}.lp-h{background:#fff;border-bottom:1px solid #e7e9ee;padding:12px 20px 0;position:sticky;top:0;z-index:2}' +
  '.lp-ttl{font-size:16px;font-weight:700}.lp-ttl span{font-weight:400;color:#6b717c;font-size:12.5px;margin-left:10px}' +
  '.lp-filters{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:flex-end;margin:10px 0}.lp-f{display:flex;flex-direction:column;gap:3px;font-size:10.5px;color:#6b717c}.lp-f em{font-style:normal;font-size:9.5px;color:#8a909c}' +
  '.lp-f select{font-size:12.5px;padding:5px 8px;border:1px solid #e7e9ee;border-radius:6px;background:#fff;color:#1f1f1f;min-width:120px}' +
  '.lp-reset{font-size:12.5px;padding:6px 12px;border:1px solid #C8D8F6;border-radius:6px;background:#fff;color:#1545A3;cursor:pointer}' +
  '.lp-tabs{display:flex;gap:4px}.lp-tabs button{border:0;background:none;padding:9px 12px;font-size:13.5px;color:#3a3f4a;cursor:pointer;border-bottom:2px solid transparent}' +
  '.lp-tabs button.on{font-weight:700;color:#1f1f1f;border-bottom-color:#245FD4}.lp-b{padding:16px 20px 32px}' +
  '.lp-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-bottom:14px}.lp-kpi{background:#fff;border:1px solid #e7e9ee;border-radius:9px;padding:12px 14px}' +
  '.lp-kn{color:#6b717c;font-size:11.5px}.lp-kv{font-size:24px;font-weight:700;margin:4px 0}.lp-ks{color:#6b717c;font-size:11.5px}.lp-na{color:#8a909c;font-weight:400;font-size:13.5px}' +
  '.lp-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:14px}.lp-p{background:#fff;border:1px solid #e7e9ee;border-radius:9px;padding:14px 16px;margin-bottom:14px;min-width:0}' +
  '.lp-p h3{margin:0;font-size:13.5px;font-weight:700}.lp-ps{color:#6b717c;font-size:11.5px;margin:3px 0 8px}.lp-svg{display:block}.lp-tv{font-size:11px;fill:#1f1f1f}.lp-tl{font-size:10.5px;fill:#6b717c}' +
  '.lp-t{width:100%;border-collapse:collapse}.lp-t th{font-size:10.5px;font-weight:700;color:#6b717c;text-align:left;padding:6px 8px;border-bottom:1px solid #e7e9ee}.lp-t th.n,.lp-t td.n{text-align:right}' +
  '.lp-t td{height:36px;padding:0 8px;border-bottom:1px solid #eef0f3;white-space:nowrap}.lp-t td.lead,.lp-t tr.tot td{font-weight:700}.lp-t tr.tot td{border-bottom:1px solid #e7e9ee}' +
  '.lp-t .nm{font-weight:400;-webkit-text-stroke:.25px currentColor;color:#111318;max-width:320px;overflow:hidden;text-overflow:ellipsis;display:inline-block;vertical-align:middle}.lp-mt{color:#6b717c;font-size:11px}' +
  '.lp-t td.bar{width:28%;min-width:80px}.lp-bar{height:10px;background:#f1f3f6;border-radius:2px;overflow:hidden}.lp-bar i{display:block;height:100%;border-radius:2px}' +
  '.lp-k{display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 4px 0 8px;vertical-align:-1px}' +
  '.lp-msg,.lp-empty{background:#fff;border:1px solid #e7e9ee;border-radius:9px;padding:18px 20px;color:#3a3f4a;line-height:1.5;margin:16px 20px}.lp-empty{margin:0;border:0}';

/* ---------- монтаж (Proteus: глобал data, option последним) ---------- */
function mount() {
  var rawData = (typeof data !== 'undefined' && Array.isArray(data)) ? data : [];
  var hosts = document.querySelectorAll('[_echarts_instance_]'), host = hosts.length ? hosts[hosts.length - 1] : document.body;
  host.style.overflow = 'hidden'; document.documentElement.style.overflow = 'hidden'; if (document.body) document.body.style.overflow = 'hidden';
  var onErr0 = window.onerror;
  if (!(onErr0 && onErr0.__roSkip)) { var onErr = function (msg) { if (/ResizeObserver loop/i.test(String(msg))) return true; return typeof onErr0 === 'function' ? onErr0.apply(this, arguments) : false; }; onErr.__roSkip = true; window.onerror = onErr; }
  if (!window.__pvtState) window.__pvtState = {};
  var state = window.__pvtState[CFG.ns] || (window.__pvtState[CFG.ns] = {});
  var cv = host.querySelector('canvas'); if (cv) cv.style.display = 'none';
  var old = host.querySelector('.' + CFG.ns + '-overlay'); if (old && old.parentNode) old.parentNode.removeChild(old);
  if (getComputedStyle(host).position === 'static') host.style.position = 'relative';
  var st = document.querySelector('style[data-lptp]'); if (!st) { st = document.createElement('style'); st.setAttribute('data-lptp', '1'); st.textContent = LP_CSS; document.head.appendChild(st); }
  var ov = document.createElement('div'); ov.className = CFG.ns + '-overlay'; host.appendChild(ov);
  var fp = rawData.length + '|' + (rawData.length ? String(rawData[0].j || '').length : 0);
  if (!(state.cache && state.cache.fp === fp)) state.cache = { fp: fp, P: lpParse(rawData) };
  var P = state.cache.P;
  if (!state.s || (P.ok && !P.profs[state.s.prof])) state.s = P.ok ? lpState0(P) : { tab: 'structure' };
  function draw() { var reg = lpCharts(P, state.s), els = ov.querySelectorAll('[data-cw]'), i;
    for (i = 0; i < els.length; i++) { var k = els[i].getAttribute('data-cw'), w = Math.max(280, els[i].clientWidth || 600); if (reg[k]) els[i].innerHTML = reg[k](w); } }
  function render() { var sc = ov.scrollTop; ov.innerHTML = lpHTML(P, state.s); ov.scrollTop = sc; draw(); }
  ov.addEventListener('change', function (e) { var f = e.target && e.target.getAttribute('data-f'); if (!f) return; state.s[f] = e.target.value; render(); });
  ov.addEventListener('click', function (e) { var t = e.target; while (t && t !== ov && !t.getAttribute('data-view') && !t.getAttribute('data-action')) t = t.parentNode;
    if (!t || t === ov) return; if (t.getAttribute('data-view')) { state.s.tab = t.getAttribute('data-view'); render(); } else if (t.getAttribute('data-action') === 'reset') { var tab = state.s.tab; state.s = lpState0(P); state.s.tab = tab; render(); } });
  if (state.ro && state.ro.disconnect) state.ro.disconnect();
  if (typeof ResizeObserver !== 'undefined') { var tm = null; state.ro = new ResizeObserver(function () { clearTimeout(tm); tm = setTimeout(function () { if (ov.parentNode) draw(); }, 150); }); state.ro.observe(host); }
  state.rerender = render;
  render();
}
try { if (typeof document !== 'undefined' && document.querySelector) mount(); } catch (e) {
  try { var h0 = document.querySelectorAll('[_echarts_instance_]'), hh = h0.length ? h0[h0.length - 1] : document.body, d0 = document.createElement('div');
    d0.className = 'lptp-overlay'; d0.style.cssText = 'position:absolute;inset:0;padding:20px;font-family:Arial;background:#fff'; d0.textContent = 'Ошибка графика: ' + (e && e.message ? e.message : e); hh.appendChild(d0); } catch (e2) {} }

option = { animation: false, xAxis: { show: false, type: 'value' }, yAxis: { show: false, type: 'value' }, series: [{ type: 'scatter', data: [] }] };
