"""Карта объектов: панели по подсистемам, чипы-фильтры, карточка объекта.

Раскладка вместо графа: узел-точка в общем клубке нечитаем на тысячах объектов,
а плашка в панели своей подсистемы — читается. Связи не рисуются постоянно,
они появляются линиями только для объекта под курсором.

Направление связи важнее её вида, поэтому цвет кодирует направление:
голубой — на что ссылается, оранжевый — кто ссылается на него.

Файл самодостаточный: ни библиотек, ни CDN, работает офлайн.
"""

from __future__ import annotations

import json

from ..kinds import TYPE_UI
from ..model import Graph

#: Порядок типов внутри панели: от справочных к прикладным.
TYPE_ORDER = (
    "Catalog",
    "Document",
    "DocumentJournal",
    "AccumulationRegister",
    "InformationRegister",
    "AccountingRegister",
    "CalculationRegister",
    "ChartOfCharacteristicTypes",
    "ChartOfAccounts",
    "ChartOfCalculationTypes",
    "BusinessProcess",
    "Task",
    "DataProcessor",
    "Report",
    "ExchangePlan",
    "Enum",
    "?",
)

_TEMPLATE = r"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{
  --bg:#f6f7f9; --panel:#fff; --ink:#14181f; --ink2:#5b6472; --ink3:#8b95a3;
  --line:#e3e7ed; --line2:#cfd6e0; --accent:#2f6df6; --uses:#0ea5e9; --usedby:#e2872b;
  --shadow:0 1px 2px rgba(16,24,40,.05),0 4px 14px rgba(16,24,40,.06);
  --r:10px;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
/* Полоса прокрутки резервируется сразу. Панели меряются, пока доска пуста и
   полосы ещё нет; появившись, она сузила бы колонку на свою ширину, и все
   замеры высот (а с ними и балансировка колонок) оказались бы от другой
   ширины. Карта в любом случае длиннее экрана, полоса всё равно будет. */
html{overflow-y:scroll}
body{
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,"Helvetica Neue",Arial,sans-serif;
  background:var(--bg); color:var(--ink); font-size:13px; line-height:1.45;
  -webkit-font-smoothing:antialiased;
}
button,input{font-family:inherit;font-size:inherit}

header{
  position:sticky; top:0; z-index:40; background:rgba(246,247,249,.92);
  backdrop-filter:saturate(1.6) blur(10px); border-bottom:1px solid var(--line);
}
.hd{display:flex;align-items:baseline;gap:14px;padding:14px 22px 8px;flex-wrap:wrap}
.hd h1{font-size:16px;margin:0;font-weight:650;letter-spacing:-.01em}
.hd .stat{margin-left:auto;display:flex;gap:16px;color:var(--ink2);font-size:12px;font-variant-numeric:tabular-nums}
.hd .stat b{color:var(--ink);font-weight:650}

.tools{display:flex;gap:8px;align-items:center;padding:0 22px 10px;flex-wrap:wrap}
.search{position:relative}
.search input{width:250px;padding:6px 28px 6px 30px;border:1px solid var(--line2);border-radius:8px;background:#fff;color:var(--ink);outline:none}
.search input:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(47,109,246,.12)}
.search .ic{position:absolute;left:9px;top:6px;color:var(--ink3)}
.search .clr{position:absolute;right:6px;top:4px;border:0;background:none;color:var(--ink3);cursor:pointer;padding:2px 4px;display:none}
.btn{border:1px solid var(--line2);background:#fff;border-radius:8px;padding:6px 11px;cursor:pointer;color:var(--ink2)}
.btn:hover{border-color:var(--ink3);color:var(--ink)}
.btn.on{background:var(--accent);border-color:var(--accent);color:#fff}
#focusinfo{color:var(--ink3);font-size:11.5px}

.chips-title{
  padding:0 22px 4px;font-size:10px;font-weight:600;letter-spacing:.07em;
  text-transform:uppercase;color:var(--ink3)
}
.chips{display:flex;gap:5px;flex-wrap:wrap;padding:0 22px 11px}
.chip{
  border:1px solid var(--line2);background:#fff;border-radius:999px;padding:3px 10px;cursor:pointer;
  font-size:11.5px;color:var(--ink2);display:inline-flex;align-items:center;gap:6px;user-select:none
}
.chip .dot{width:7px;height:7px;border-radius:50%;flex:none}
.chip.off{opacity:.32;text-decoration:line-through;text-decoration-thickness:1px}
.chip.pick{border-color:var(--accent);background:#eef3ff;color:var(--ink);font-weight:560;box-shadow:0 0 0 2px rgba(47,109,246,.14)}
.chip:hover{border-color:var(--ink3)}
.chip .cnt{color:var(--ink3);font-variant-numeric:tabular-nums}
.hintmode{font-size:11px;color:var(--ink3);align-self:center}

#board{position:relative;padding:16px 22px 90px}
#links{position:absolute;inset:0;pointer-events:none;z-index:20;overflow:visible}
/* Флекс-колонки, а не CSS columns: многоколоночник пересобирает поток при
   любом изменении высоты, и раскрытие большой панели перебрасывает соседние
   в другие колонки. Здесь панель закреплена за своей колонкой навсегда. */
.cols{display:flex;align-items:flex-start;gap:16px}
.col{flex:1 1 0;min-width:0;display:flex;flex-direction:column;gap:16px}
.pan{
  background:var(--panel);border:1px solid var(--line);border-radius:var(--r);
  box-shadow:var(--shadow);overflow:hidden;position:relative;z-index:2
}
/* Отрисовка того, что не на экране, откладывается: страница высотой в 33000px
   с тремя тысячами плашек иначе целиком проходит стиль, раскладку и отрисовку
   при открытии и заново при каждой прокрутке. Высота пропущенной панели
   берётся из contain-intrinsic-height — его проставляет hintHeights() по
   фактическому замеру, поэтому длина страницы и полоса прокрутки честные.
   Класс cv навешивается после замеров: до них пропуск исказил бы offsetHeight.
   Значение 600px здесь — страховка: если браузер знает content-visibility, но
   не понимает ключевое слово auto в contain-intrinsic-height, точное значение
   из style будет отброшено как невалидное и подхватится это.

   Свёрнутую панель пропускать нечего — от неё остался один заголовок, зато
   исключение избавляет от устаревших подсказок высоты после «Свернуть все». */
.cols.cv .pan:not(.collapsed){content-visibility:auto;contain-intrinsic-height:600px}
/* Линии связей строятся по фактическим координатам плашек
   (getBoundingClientRect). Внутри пропущенного поддерева координат нет —
   раскладка там не считалась, и линии уехали бы в левый верхний угол.
   Поэтому панель, где есть хоть одна подсвеченная плашка, отрисовывается
   принудительно. Это надёжно по построению: focusOn() расставляет классы
   is-focus/is-uses/is-usedby ровно на те плашки, к которым потом ведутся
   линии, и делает это ДО вызова drawLines. Стиль пересчитывается перед
   принудительной раскладкой, которую вызывает первое же getBoundingClientRect,
   так что к моменту замера панель уже разложена. Свёрнутая панель-цель
   попадает под то же правило: класс на скрытой плашке всё равно стоит, и
   заголовок, к которому ведётся линия, оказывается размеченным.
   Специфичность правила выше, чем у правила с auto, — порядок не важен. */
.cols.cv .pan:has(.node.is-focus,.node.is-uses,.node.is-usedby){content-visibility:visible}
.pan>h2{
  margin:0;padding:9px 12px;font-size:12.5px;font-weight:640;cursor:pointer;user-select:none;
  display:flex;align-items:center;gap:8px;border-bottom:1px solid var(--line);background:#fbfcfd
}
.pan>h2:hover{background:#f2f5f9}
.pan>h2 .fold{
  color:var(--ink3);font-size:9px;flex:none;width:9px;text-align:center;
  transition:transform .15s
}
.pan.collapsed>h2{border-bottom-color:transparent}
.pan.collapsed>h2 .fold{transform:rotate(-90deg)}
.pan.collapsed .grp{display:none}
/* счётчик связей, спрятанных внутри свёрнутой панели */
.fcnt{
  font-size:9.5px;font-weight:700;color:#fff;border-radius:9px;padding:1px 6px;flex:none;
  font-variant-numeric:tabular-nums;margin-left:2px
}
body.focus .pan.collapsed:has(.fcnt)>h2{opacity:1}
body.focus .pan.collapsed:has(.fcnt){box-shadow:var(--shadow),0 0 0 2px rgba(47,109,246,.22)}
.pan>h2 .bar{width:3px;height:14px;border-radius:2px;flex:none}
.pan>h2 .nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pan>h2 .n{margin-left:auto;color:var(--ink3);font-weight:500;font-variant-numeric:tabular-nums;flex:none}
.grp{padding:7px 10px 2px}
.grp>h3{margin:0 0 5px;font-size:10px;font-weight:600;letter-spacing:.07em;text-transform:uppercase;color:var(--ink3)}
.nodes{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:8px}
.node{
  border:1px solid var(--line2);background:#fff;border-radius:7px;padding:3px 8px 3px 6px;cursor:pointer;
  font-size:11.5px;color:var(--ink);display:inline-flex;align-items:center;gap:5px;max-width:100%;
  transition:opacity .12s,border-color .12s,background .12s,box-shadow .12s
}
.node .tag{font-size:8.5px;font-weight:700;color:#fff;border-radius:3px;padding:1px 3px;flex:none}
.node .lbl{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.node .deg{color:var(--ink3);font-size:9.5px;font-variant-numeric:tabular-nums}
.node:hover{border-color:var(--ink3)}
.node.hub{box-shadow:inset 0 0 0 1px rgba(47,109,246,.25)}

body.focus .node{opacity:.16}
body.focus .pan>h2{opacity:.5}
.node.is-focus{opacity:1 !important;border-color:var(--accent);background:#eef3ff;box-shadow:0 0 0 3px rgba(47,109,246,.18)}
.node.is-uses{opacity:1 !important;border-color:var(--uses);background:#eaf7fe}
.node.is-usedby{opacity:1 !important;border-color:var(--usedby);background:#fdf3e7}
.node.hit{outline:2px solid #facc15;outline-offset:1px}
body.filtered .node.miss{display:none}
.pan.empty,.grp.empty{display:none}

#detail{
  position:fixed;right:0;top:0;bottom:0;width:400px;max-width:92vw;background:#fff;border-left:1px solid var(--line);
  box-shadow:-8px 0 30px rgba(16,24,40,.10);transform:translateX(102%);transition:transform .22s cubic-bezier(.4,0,.2,1);
  z-index:60;display:flex;flex-direction:column
}
#detail.open{transform:none}
#detail .dh{padding:16px 18px 12px;border-bottom:1px solid var(--line)}
#detail .dh .kicker{display:flex;align-items:center;gap:7px;margin-bottom:7px;flex-wrap:wrap}
#detail .dh h3{margin:0;font-size:16px;font-weight:650;letter-spacing:-.01em;word-break:break-word}
#detail .dh p{margin:8px 0 0;color:var(--ink2);font-size:12.5px}
#detail .dh code{font-size:11.5px;color:var(--ink3);word-break:break-all}
#detail .db{padding:14px 18px 40px;overflow:auto;flex:1}
#detail .sec{margin-bottom:18px}
#detail .sec h4{
  margin:0 0 7px;font-size:10px;letter-spacing:.07em;text-transform:uppercase;color:var(--ink3);font-weight:600;
  display:flex;align-items:center;gap:6px
}
#detail .sec h4 .sq{width:8px;height:8px;border-radius:2px}
#detail .sec h4 .n{margin-left:auto;font-variant-numeric:tabular-nums}
#detail .list{display:flex;flex-direction:column;gap:3px}
#detail .row{display:flex;align-items:center;gap:7px;padding:5px 8px;border-radius:6px;cursor:pointer;border:1px solid transparent}
#detail .row:hover{background:#f3f6fa;border-color:var(--line)}
#detail .row .lbl{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#detail .row .sc{font-size:10px;color:var(--ink3);flex:none}
#detail .close{position:absolute;right:12px;top:12px;border:0;background:#f0f2f6;border-radius:6px;width:26px;height:26px;cursor:pointer;color:var(--ink2);font-size:15px;line-height:1}
#detail .empty{color:var(--ink3);font-style:italic;padding:2px 8px}
.badge{font-size:9px;font-weight:700;color:#fff;border-radius:3px;padding:2px 5px}
.sbadge{font-size:10.5px;color:var(--ink2);display:inline-flex;align-items:center;gap:5px}
.sbadge .dot{width:8px;height:8px;border-radius:50%}

/* Форма и отступы — как у остальных кнопок. Отличается прижатием к правому
   краю и заливкой: оранжевый среди белых кнопок находится взглядом сразу. */
#t-help{
  margin-left:auto;flex:none;
  /* Центрирование по обеим осям: при line-height:normal глиф «?» садится
     выше середины. line-height в пикселях держит высоту кнопки равной
     соседним при увеличенном кегле: 17 + padding 12 + border 2 = 31. */
  display:inline-flex;align-items:center;justify-content:center;
  font-size:16px;line-height:17px;font-weight:700;
  background:var(--usedby);border-color:var(--usedby);color:#fff
}
#t-help:hover{background:#c9741f;border-color:#c9741f;color:#fff}
#t-help.on{background:#a95f16;border-color:#a95f16;color:#fff}

/* всплывающая подсказка */
.tip{position:relative}
.tip:hover::after{
  content:attr(data-tip);position:absolute;left:50%;transform:translateX(-50%);
  top:calc(100% + 7px);background:var(--ink);color:#fff;font-size:11px;font-weight:400;
  padding:3px 8px;border-radius:5px;white-space:nowrap;z-index:70;pointer-events:none
}
.tip:hover::before{
  content:"";position:absolute;left:50%;transform:translateX(-50%);top:calc(100% + 2px);
  border:5px solid transparent;border-bottom-color:var(--ink);z-index:70;pointer-events:none
}
/* у правого края окна подсказка по центру вылезла бы за экран */
.tip-r:hover::after{left:auto;right:0;transform:none}
.tip-r:hover::before{left:auto;right:9px;transform:none}

/* справка */
.help p{margin:0 0 9px;color:var(--ink2);font-size:12.5px}
.help p:last-child{margin-bottom:0}
.help dl{margin:0;display:grid;grid-template-columns:auto 1fr;gap:6px 10px;align-items:baseline}
.help dt{color:var(--ink);font-weight:560;font-size:12px;white-space:nowrap}
.help dd{margin:0;color:var(--ink2);font-size:12px}
.help .sw{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px;vertical-align:baseline}
.help ul{margin:0;padding-left:17px;color:var(--ink2);font-size:12.5px}
.help li{margin-bottom:5px}
.help .legend{display:flex;flex-wrap:wrap;gap:4px}
.help .legend span{
  display:inline-flex;align-items:center;gap:4px;border:1px solid var(--line2);
  border-radius:6px;padding:2px 7px 2px 5px;font-size:11px;color:var(--ink2)
}
.help .legend b{font-size:8.5px;font-weight:700;color:#fff;border-radius:3px;padding:1px 3px}
.help code{background:#f0f2f6;border-radius:4px;padding:1px 4px;font-size:11px}
kbd{background:#eef0f4;border:1px solid var(--line2);border-bottom-width:2px;border-radius:4px;padding:0 4px;font-size:10.5px;font-family:inherit}
@media (max-width:760px){ .hd .stat{display:none} .search input{width:150px} }
</style>
</head>
<body>

<header>
  <div class="hd">
    <h1>__TITLE__</h1>
    <div class="stat">
      <span><b id="s-obj">0</b> объектов</span>
      <span><b id="s-lnk">0</b> связей</span>
      <span><b id="s-sub">0</b> подсистем</span>
    </div>
  </div>
  <div class="tools">
    <div class="search">
      <span class="ic">⌕</span>
      <input id="q" type="search" placeholder="Поиск объекта…" autocomplete="off">
      <button class="clr" id="qclr">✕</button>
    </div>
    <button class="btn" id="t-fold">Свернуть все</button>
    <button class="btn on" id="t-lines">Линии связей</button>
    <button class="btn" id="t-all">Сбросить фильтры</button>
    <span id="focusinfo"></span>
    <button class="btn tip tip-r" id="t-help" data-tip="Справка" aria-label="Справка">?</button>
  </div>
  <div class="chips-title">Подсистемы</div>
  <div class="chips" id="chips-sub"></div>
  <div class="chips-title">Объекты метаданных</div>
  <div class="chips" id="chips-type"></div>
</header>

<div id="board">
  <svg id="links"></svg>
  <div class="cols" id="cols"></div>
</div>

<div id="detail"><button class="close" id="dclose">✕</button></div>

<script type="application/json" id="data">__DATA__</script>
<script>
(function () {
"use strict";
const D = JSON.parse(document.getElementById("data").textContent);

/* ---------- индексы ---------- */
// nodes: [kindIdx, subIdx, name, label, comment] — хвостовые пустые поля
// в данных опущены, обращение к ним даёт undefined и работает как "".
// Рёбра приходят двумя плоскими списками пар: D.ref (ссылки) и D.mov
// (движения). Плоский список вместо массива троек — это и десятки килобайт
// файла, и 13 тысяч несозданных временных массивов при разборе JSON.
const N = D.nodes.length;
const TP = D.types;            // [[kind, abbr, title, color], ...]
const SB = D.subs;             // [[name, label], ...]
const REF_N = D.ref.length >> 1, MOV_N = D.mov.length >> 1;
const EDGE_N = REF_N + MOV_N;
const deps = Array.from({length:N}, () => []);
const usedBy = Array.from({length:N}, () => []);
const mov = Array.from({length:N}, () => []);
for (let k = 0; k < D.ref.length; k += 2) {
  const a = D.ref[k], b = D.ref[k + 1];
  deps[a].push(b); usedBy[b].push(a);
}
for (let k = 0; k < D.mov.length; k += 2) {
  const a = D.mov[k], b = D.mov[k + 1];
  mov[a].push(b); usedBy[b].push(a);
}
// Степень считается один раз в типизированный массив: её читают и сортировка
// хабов (N log N обращений), и разметка каждой плашки, и каждая строка
// карточки. Обёртка degOf сохранена, чтобы не трогать вызовы в других местах.
const DEG = new Int32Array(N);
for (let i = 0; i < N; i++) DEG[i] = deps[i].length + mov[i].length + usedBy[i].length;
const degOf = i => DEG[i];
const outOf = i => deps[i].concat(mov[i]);

const nm = i => D.nodes[i][2];
const lbl = i => D.nodes[i][3] || D.nodes[i][2];
const kindIdx = i => D.nodes[i][0];
const subIdx = i => D.nodes[i][1];

const el = new Array(N);
const state = { hover: null, pinned: null, help: false, lines: true, selSub: new Set(), selType: new Set() };

function esc(s) {
  return String(s).replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
}

/* Цвет подсистемы: детерминированный, из палитры по индексу. */
const PALETTE = ["#6b7cff","#22a06b","#e2872b","#8a63d2","#d64545","#c026d3","#0ea5e9",
                 "#0d9488","#b45309","#64748b","#16a34a","#db2777","#7c3aed","#0891b2"];
function subColor(i) { return PALETTE[i % PALETTE.length]; }


/* ---------- шапка ---------- */
document.getElementById("s-obj").textContent = N;
document.getElementById("s-lnk").textContent = EDGE_N;
document.getElementById("s-sub").textContent = SB.length;

/* ---------- чипы ---------- */
const chipSub = {}, chipType = {};
const subCount = new Array(SB.length).fill(0);
const typeCount = new Array(TP.length).fill(0);
for (let i = 0; i < N; i++) { subCount[subIdx(i)]++; typeCount[kindIdx(i)]++; }

const hintSub = document.createElement("span");
hintSub.className = "hintmode";
const hintType = document.createElement("span");
hintType.className = "hintmode";

function mkChip(host, store, idx, color, name, count, sel, repaint) {
  const b = document.createElement("button");
  b.className = "chip";
  b.innerHTML = '<span class="dot" style="background:' + color + '"></span>' +
                esc(name) + '<span class="cnt">' + count + "</span>";
  b.onclick = () => {
    sel.has(idx) ? sel.delete(idx) : sel.add(idx);
    repaint(); applyFilter();
  };
  store[idx] = b;
  host.appendChild(b);
}

const hostSub = document.getElementById("chips-sub");
SB.forEach((s, i) => {
  if (!subCount[i]) return;
  mkChip(hostSub, chipSub, i, subColor(i), s[1] || s[0], subCount[i], state.selSub, paintChips);
});
hostSub.appendChild(hintSub);

const hostType = document.getElementById("chips-type");
TP.forEach((t, i) => {
  if (!typeCount[i]) return;
  mkChip(hostType, chipType, i, t[3], t[2], typeCount[i], state.selType, paintChips);
});
hostType.appendChild(hintType);

function paintChips() {
  const paint = (store, sel, hint, word) => {
    const active = sel.size > 0;
    Object.keys(store).forEach(k => {
      store[k].classList.toggle("pick", active && sel.has(+k));
      store[k].classList.toggle("off", active && !sel.has(+k));
    });
    hint.textContent = active ? "показаны только: " + sel.size + " " + word : "";
  };
  paint(chipSub, state.selSub, hintSub, "подсистем");
  paint(chipType, state.selType, hintType, "типов");
}

/* ---------- панели ---------- */
const cols = document.getElementById("cols");
const panels_ = [];
const panelEls = [];           // тот же список без обёрток: panels() зовут часто
const MIN_COL = 340, COL_GAP = 16;
const bySub = Array.from({length: SB.length}, () => []);
for (let i = 0; i < N; i++) bySub[subIdx(i)].push(i);

const HUB = new Set();
{
  const sorted = Array.from({length: N}, (_, i) => i).sort((a, b) => DEG[b] - DEG[a]);
  sorted.slice(0, Math.ceil(N * 0.03)).forEach(i => HUB.add(i));
}

// Мерная колонка, она же контейнер, в котором разбирается вся разметка.
const probe = document.createElement("div");
probe.className = "col";

/* Разметка всех панелей собирается одной строкой и разбирается парсером
   браузера за один проход. Раньше на каждую из 3276 плашек приходился свой
   createElement + innerHTML: каждый innerHTML — отдельный запуск парсера
   HTML со своим фрагментом, плюс по три замыкания-обработчика на плашку,
   то есть около десяти тысяч подписок на события. Теперь обработчики висят
   на общем контейнере и разбирают событие по всплытию.

   Всё построение — в блоке: строка разметки и массив её кусков после разбора
   не нужны, и в блоке они становятся мусором сразу, а не живут до закрытия
   вкладки, как жили бы переменные внешней функции. */
{
const order = new Map(D.typeOrder.map((k, i) => [k, i]));
const emitted = [];            // порядок плашек в разметке -> индекс узла
const html = [];
SB.forEach((s, si) => {
  const list = bySub[si];
  if (!list.length) return;
  html.push('<section class="pan" data-sub="', si, '">',
            '<h2><span class="bar" style="background:', subColor(si), '"></span>',
            '<span class="fold">▼</span>',
            '<span class="nm">', esc(s[1] || s[0]), '</span>',
            '<span class="n">', list.length, '</span></h2>');
  const groups = new Map();
  for (const i of list) {
    const k = kindIdx(i);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(i);
  }
  const keys = [...groups.keys()].sort(
    (a, b) => (order.get(TP[a][0]) ?? 99) - (order.get(TP[b][0]) ?? 99)
  );
  for (const k of keys) {
    html.push('<div class="grp"><h3>', esc(TP[k][2]), '</h3><div class="nodes">');
    const tag = TP[k][1], color = TP[k][3];
    for (const i of groups.get(k).sort((a, b) => lbl(a).localeCompare(lbl(b), "ru"))) {
      emitted.push(i);
      // data-sub и data-type на плашке никто не читал — ни CSS, ни код:
      // три тысячи лишних атрибутов в дереве и в строке разметки.
      html.push('<button class="node', HUB.has(i) ? " hub" : "", '" data-id="', i, '">',
                '<span class="tag" style="background:', color, '">', esc(tag), '</span>',
                '<span class="lbl">', esc(lbl(i)), '</span>',
                '<span class="deg">', DEG[i], '</span></button>');
    }
    html.push("</div></div>");
  }
  html.push("</section>");
});

probe.innerHTML = html.join("");     // один разбор разметки на всю карту
// Порядок .node в дереве совпадает с порядком выпуска, так что таблицу
// el[] заполняем без разбора data-id.
const list = probe.querySelectorAll(".node");
for (let k = 0; k < emitted.length; k++) el[emitted[k]] = list[k];
probe.querySelectorAll(".pan").forEach(p => {
  panels_.push({ el: p, weight: 0 });
  panelEls.push(p);
});
}

// Обработчики на контейнере вместо трёх на каждую плашку.
cols.addEventListener("mouseover", e => {
  if (state.pinned !== null) return;
  const b = e.target.closest(".node");
  const i = b ? +b.dataset.id : null;
  if (i !== state.hover) focusOn(i);
});
cols.addEventListener("mouseleave", () => { if (state.pinned === null) focusOn(null); });
cols.addEventListener("click", e => {
  const b = e.target.closest(".node");
  if (b) { e.stopPropagation(); pin(+b.dataset.id); return; }
  const h2 = e.target.closest("h2");
  const pan = h2 && h2.parentElement;
  if (!pan || !pan.classList.contains("pan")) return;
  e.stopPropagation();         // сворачивание не должно снимать закреплённый выбор
  pan.classList.toggle("collapsed");
  syncFoldButton();
  if (state.hover !== null) drawLines(state.hover);  // плашки уехали
});

measureWeights();
layoutColumns();
// Пропуск отрисовки невидимых панелей включаем только после замеров: иначе
// offsetHeight вернул бы не настоящую высоту, а подставную.
cols.classList.add("cv");

/** Сколько колонок влезает по ширине. Ширина берётся без учёта выехавшей
 *  карточки — она накрывает карту, а не сужает её. */
function colCount() {
  const width = cols.clientWidth || document.body.clientWidth;
  return Math.max(1, Math.floor((width + COL_GAP) / (MIN_COL + COL_GAP)));
}

/** Ширина одной колонки при таком числе колонок — ровно та, что даст флекс. */
function colWidth(n) {
  const width = cols.clientWidth || document.body.clientWidth;
  return Math.max(MIN_COL, (width - (n - 1) * COL_GAP) / n);
}

/** Измерить реальную высоту панелей в развёрнутом виде.
 *
 *  Оценка по числу объектов не работает: плашки переносятся по строкам, а
 *  длина подписей у всех разная — ошибка доходила до 8 крат и колонки выходили
 *  с разбросом 87%. Меряем один раз, до раскладки.
 *
 *  Мерная колонка теперь шириной ровно в будущую колонку (было — треть
 *  ширины окна независимо от того, сколько колонок получится: при пяти
 *  колонках панели мерились вдвое шире реальных и переносы строк выходили
 *  другие). И все панели измеряются за один заход: сначала DOM не трогаем,
 *  потом читаем высоты подряд. Первое чтение вызывает пересчёт раскладки,
 *  остальные берут готовое — один пересчёт вместо двадцати семи, каждый из
 *  которых раньше шёл после своей вставки и удаления из дерева.
 */
function measureWeights() {
  probe.style.cssText = "position:absolute;visibility:hidden;width:" +
                        colWidth(colCount()) + "px";
  cols.appendChild(probe);
  for (const item of panels_) item.weight = item.el.offsetHeight;
  hintHeights();
}

/** Подсказать браузеру высоту панели, чьё содержимое он пропустит.
 *  Без неё пропущенная панель считается нулевой высоты, страница схлопывается
 *  и прыгает полоса прокрутки. Значение — фактический замер, поэтому в момент
 *  отрисовки панели ничего не сдвигается. Ключевое слово auto означает
 *  «а если панель уже рисовалась — взять её настоящую высоту». */
function hintHeights(remeasure) {
  if (remeasure) {
    // Ширина колонок изменилась — прежние подсказки врут. Замер требует
    // настоящей раскладки, поэтому пропуск отрисовки на время замера снимаем.
    // Дорого, но случается только при смене числа колонок.
    cols.classList.remove("cv");
    const h = panels_.map(item => item.el.offsetHeight);
    panels_.forEach((item, k) => {
      item.el.style.containIntrinsicHeight = "auto " + h[k] + "px";
    });
    cols.classList.add("cv");
    return;
  }
  for (const item of panels_) {
    item.el.style.containIntrinsicHeight = "auto " + item.weight + "px";
  }
}

/** Разложить панели по колонкам. Приписка постоянная: пока не изменилась
 *  ширина окна, панель остаётся в своей колонке при любом сворачивании. */
function layoutColumns() {
  const n = colCount();
  if (n === layoutColumns.n) return;
  layoutColumns.n = n;

  const load = new Array(n).fill(0);
  // Жадно от самой высокой панели к самой низкой (LPT): в исходном порядке
  // панель-гигант приходит поздно и перекашивает колонку на 40-90%.
  const order = panels_.map((_, i) => i).sort((a, b) => panels_[b].weight - panels_[a].weight);
  const pick = Array.from({length: n}, () => []);
  for (const idx of order) {
    let k = 0;
    for (let j = 1; j < n; j++) if (load[j] < load[k]) k = j;
    pick[k].push(idx);
    load[k] += panels_[idx].weight;
  }
  // Колонки набираются в отсоединённом фрагменте и вставляются одним куском:
  // раньше каждая из 27 панелей переносилась внутри живого дерева, и на
  // каждый перенос браузер помечал раскладку устаревшей.
  cols.textContent = "";
  const frag = document.createDocumentFragment();
  for (let k = 0; k < n; k++) {
    const box = document.createElement("div");
    box.className = "col";
    // Внутри колонки — снова исходный (алфавитный) порядок: искать подсистему
    // глазами удобнее по алфавиту, чем по размеру.
    pick[k].sort((a, b) => a - b).forEach(idx => box.appendChild(panels_[idx].el));
    frag.appendChild(box);
  }
  cols.appendChild(frag);
  if (cols.classList.contains("cv")) hintHeights(true);
}

function panels() { return panelEls; }

/* ---------- подсветка ---------- */
const svg = document.getElementById("links");
const board = document.getElementById("board");
const finfo = document.getElementById("focusinfo");

function focusOn(i) {
  // Закреплённый выбор снимается только явно (повторный клик, Esc, крестик,
  // клик по фону). Уход курсора его не трогает, иначе карточка и подсветка
  // разъезжаются.
  if (i === null && state.pinned !== null) return;
  state.hover = i;
  document.querySelectorAll(".node.is-focus,.node.is-uses,.node.is-usedby")
    .forEach(n => n.classList.remove("is-focus", "is-uses", "is-usedby"));
  if (i === null) {
    document.body.classList.remove("focus");
    clearLines();
    finfo.textContent = "";
    return;
  }
  document.body.classList.add("focus");
  if (el[i]) el[i].classList.add("is-focus");
  outOf(i).forEach(d => el[d] && el[d].classList.add("is-uses"));
  usedBy[i].forEach(u => el[u] && el[u].classList.add("is-usedby"));
  const m = mov[i].length ? ", движения в " + mov[i].length : "";
  finfo.textContent = lbl(i) + " — ссылается на " + deps[i].length +
                      m + ", используется в " + usedBy[i].length;
  drawLines(i);
}

function pin(i) {
  if (state.pinned === i) { state.pinned = null; focusOn(null); closeDetail(); return; }
  state.pinned = i;
  focusOn(i);
  openDetail(i);
}
document.addEventListener("click", e => {
  if (e.target.closest("#detail") || e.target.closest("header")) return;
  if (state.pinned !== null || state.help) {
    state.pinned = null; focusOn(null); closeDetail();
  }
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") { state.pinned = null; focusOn(null); closeDetail(); }
  if (e.key === "?" || (e.key === "F1")) { e.preventDefault(); openHelp(); }
});

/* ---------- линии ---------- */
function clearLines() {
  while (svg.firstChild) svg.removeChild(svg.firstChild);
  document.querySelectorAll(".fcnt").forEach(b => b.remove());
}

const SVGNS = "http://www.w3.org/2000/svg";
const C_USES = "#0ea5e9", C_USEDBY = "#e2872b";

/** Куда физически вести линию: к самой плашке, а если её панель свёрнута —
 *  к заголовку панели. Возвращает null, если объект не виден вообще. */
function anchorEl(j) {
  const b = el[j];
  if (!b) return null;
  if (b.offsetParent !== null) return b;
  const pan = b.closest(".pan");
  if (!pan || pan.offsetParent === null) return null;
  return pan.querySelector("h2");
}

/** Узел скрыт фильтром — это осознанное исключение пользователем,
 *  в отличие от сворачивания, которое лишь складывает панель. */
function filteredOut(j) {
  return document.body.classList.contains("filtered") && el[j].classList.contains("miss");
}

function drawLines(i) {
  clearLines();
  if (!state.lines) return;
  const br = board.getBoundingClientRect();
  svg.setAttribute("width", board.offsetWidth);
  svg.setAttribute("height", board.offsetHeight);
  const srcEl = anchorEl(i);
  if (!srcEl) return;
  const A = ctr(srcEl, br);

  const seen = { uses: new Set(), usedby: new Set() };
  const folded = new Map();   // заголовок панели -> счётчики по направлениям

  const route = (j, color, dir) => {
    if (filteredOut(j)) return;
    const target = anchorEl(j);
    if (!target) return;
    if (target !== el[j]) {
      // Цель внутри свёрнутой панели: связь не теряем, а копим на заголовке.
      let rec = folded.get(target);
      if (!rec) folded.set(target, rec = { uses: 0, usedby: 0 });
      rec[dir]++;
      return;
    }
    if (seen[dir].has(j)) return;
    seen[dir].add(j);
    // Взаимная ссылка (A->B и B->A) — две линии со сдвигом, иначе одно
    // направление молча пропадёт и картина снова врёт.
    const mutual = dir === "usedby" && seen.uses.has(j);
    curve(A, ctr(target, br), color, mutual ? 4 : 0);
  };

  outOf(i).forEach(j => route(j, C_USES, "uses"));
  usedBy[i].forEach(j => route(j, C_USEDBY, "usedby"));

  for (const [h2, rec] of folded) {
    const B = ctr(h2, br);
    // Разводим по вертикали, иначе две линии к одному заголовку сливаются.
    if (rec.uses) curve(A, B, C_USES, -4);
    if (rec.usedby) curve(A, B, C_USEDBY, 4);
    badge(h2, rec);
  }
}

/** Счётчик свёрнутых связей прямо в заголовке панели. */
function badge(h2, rec) {
  const add = (n, color) => {
    if (!n) return;
    const s = document.createElement("span");
    s.className = "fcnt";
    s.style.background = color;
    s.textContent = n;
    s.title = n + (color === C_USES ? " ссылок отсюда" : " ссылок сюда") +
              " — разверните панель";
    h2.insertBefore(s, h2.querySelector(".n"));
  };
  add(rec.uses, C_USES);
  add(rec.usedby, C_USEDBY);
}

function curve(A, B0, color, dy) {
  const B = { x: B0.x, y: B0.y + dy, w: B0.w, h: B0.h };
  const a = anchor(A, B.x, B.y, 3), b = anchor(B, A.x, A.y, 5);
  const dx = Math.abs(b.x - a.x), off = Math.max(26, Math.min(dx * 0.45, 130));
  const d = "M" + a.x + "," + a.y +
            " C" + (a.x + (b.x > a.x ? off : -off)) + "," + a.y +
            " " + (b.x + (b.x > a.x ? -off : off)) + "," + b.y +
            " " + b.x + "," + b.y;
  // Белая подложка: линия читается поверх плашек и текста.
  const halo = document.createElementNS(SVGNS, "path");
  halo.setAttribute("d", d); halo.setAttribute("fill", "none");
  halo.setAttribute("stroke", "#fff"); halo.setAttribute("stroke-width", "3.4");
  halo.setAttribute("stroke-opacity", ".85"); halo.setAttribute("stroke-linecap", "round");
  svg.appendChild(halo);
  const p = document.createElementNS(SVGNS, "path");
  p.setAttribute("d", d); p.setAttribute("fill", "none");
  p.setAttribute("stroke", color); p.setAttribute("stroke-width", "1.4");
  p.setAttribute("stroke-opacity", ".8"); p.setAttribute("stroke-linecap", "round");
  svg.appendChild(p);
  const c = document.createElementNS(SVGNS, "circle");
  c.setAttribute("cx", b.x); c.setAttribute("cy", b.y); c.setAttribute("r", "2.8");
  c.setAttribute("fill", color); c.setAttribute("stroke", "#fff"); c.setAttribute("stroke-width", "1");
  svg.appendChild(c);
}
function ctr(node, br) {
  const r = node.getBoundingClientRect();
  return { x: r.left - br.left + r.width / 2, y: r.top - br.top + r.height / 2, w: r.width, h: r.height };
}
function anchor(r, tx, ty, pad) {
  const dx = tx - r.x, dy = ty - r.y;
  if (!dx && !dy) return { x: r.x, y: r.y };
  const sx = dx ? (r.w / 2 + (pad || 0)) / Math.abs(dx) : Infinity;
  const sy = dy ? (r.h / 2 + (pad || 0)) / Math.abs(dy) : Infinity;
  const s = Math.min(sx, sy, 1);
  return { x: r.x + dx * s, y: r.y + dy * s };
}
let rt;
window.addEventListener("resize", () => {
  clearTimeout(rt);
  rt = setTimeout(() => {
    layoutColumns();
    if (state.hover !== null) drawLines(state.hover);
  }, 120);
});
window.addEventListener("scroll", () => {
  if (state.hover !== null) drawLines(state.hover);
}, { passive: true });

/* ---------- карточка ---------- */
const detail = document.getElementById("detail");
document.getElementById("dclose").onclick = () => {
  state.pinned = null; focusOn(null); closeDetail();
};

function openDetail(i) {
  const t = TP[kindIdx(i)], s = SB[subIdx(i)];
  const sections = [
    sec("Движения", "#16a34a", mov[i]),
    sec("Ссылается на", "#0ea5e9", deps[i]),
    sec("На него ссылаются", "#e2872b", usedBy[i]),
  ].join("");
  const comment = D.nodes[i][4]
    ? "<p>" + esc(D.nodes[i][4]) + "</p>" : "";
  detail.innerHTML =
    '<button class="close" id="dclose2">✕</button>' +
    '<div class="dh">' +
      '<div class="kicker">' +
        '<span class="badge" style="background:' + t[3] + '">' + esc(t[2]) + "</span>" +
        '<span class="sbadge"><span class="dot" style="background:' + subColor(subIdx(i)) + '"></span>' +
        esc(s[1] || s[0]) + "</span>" +
      "</div>" +
      "<h3>" + esc(lbl(i)) + "</h3>" +
      comment +
      "<p><code>" + esc(t[0] + "." + nm(i)) + "</code></p>" +
    "</div>" +
    '<div class="db">' + sections + "</div>";
  detail.classList.add("open");
  detail.querySelector("#dclose2").onclick = () => {
    state.pinned = null; focusOn(null); closeDetail();
  };
  detail.querySelectorAll(".row").forEach(r => {
    r.onclick = () => {
      const j = +r.dataset.go;
      reveal(j);
      pin(j);
    };
  });
}

function sec(title, color, list) {
  const rows = list.length
    ? list.slice().sort((a, b) => lbl(a).localeCompare(lbl(b), "ru")).map(j =>
        '<div class="row" data-go="' + j + '">' +
        '<span class="tag badge" style="background:' + TP[kindIdx(j)][3] + '">' +
        esc(TP[kindIdx(j)][1]) + "</span>" +
        '<span class="lbl">' + esc(lbl(j)) + "</span>" +
        '<span class="sc">' + degOf(j) + "</span></div>"
      ).join("")
    : '<div class="empty">нет</div>';
  return '<div class="sec"><h4><span class="sq" style="background:' + color + '"></span>' +
         title + '<span class="n">' + list.length + "</span></h4>" +
         '<div class="list">' + rows + "</div></div>";
}
function closeDetail() {
  detail.classList.remove("open");
  state.help = false;
  helpBtn.classList.remove("on");
}

/* ---------- справка ---------- */
const helpBtn = document.getElementById("t-help");

function openHelp() {
  if (state.help) { closeDetail(); return; }   // повторный клик закрывает
  state.pinned = null;
  focusOn(null);
  state.help = true;
  helpBtn.classList.add("on");
  detail.innerHTML =
    '<button class="close" id="dclose3">✕</button>' +
    '<div class="dh"><h3>Справка</h3>' +
    "<p>Карта объектов метаданных: что с чем связано в конфигурации.</p></div>" +
    '<div class="db help">' + helpBody() + "</div>";
  detail.classList.add("open");
  detail.querySelector("#dclose3").onclick = closeDetail;
}
helpBtn.onclick = e => { e.stopPropagation(); openHelp(); };

function helpBody() {
  const movEdges = MOV_N;      // рёбра приходят уже разделёнными по виду
  const refEdges = REF_N;
  const legend = TP.map((t, i) => typeCount[i]
    ? '<span><b style="background:' + t[3] + '">' + esc(t[1]) + "</b>" +
      esc(t[2]) + " " + typeCount[i] + "</span>"
    : "").join("");

  return [
    block("Как читать связи", [
      '<p>Наведите курсор на объект — карта гаснет, кроме него и всего, ' +
      "с чем он связан:</p>",
      "<dl>" +
      dt('<span class="sw" style="background:' + C_USES + '"></span>Голубой',
         "объекты, <b>на которые он ссылается</b>: типы реквизитов, " +
         "реквизиты табличных частей, измерения и ресурсы регистров, движения") +
      dt('<span class="sw" style="background:' + C_USEDBY + '"></span>Оранжевый',
         "объекты, <b>которые ссылаются на него</b>") +
      "</dl>",
      "<p>Взаимная ссылка рисуется двумя линиями со сдвигом — оба направления " +
      "видно отдельно. Число на плашке справа — общее количество связей.</p>",
    ]),

    block("Свёрнутые панели", [
      "<p>Связь в свёрнутую панель не теряется: линия идёт к её заголовку, " +
      "а на заголовке появляется счётчик — сколько связей туда " +
      '(<span class="sw" style="background:' + C_USES + '"></span>) ' +
      'и оттуда (<span class="sw" style="background:' + C_USEDBY + '"></span>). ' +
      "Сумма счётчиков и прямых линий всегда равна полному числу связей объекта.</p>",
      "<p>Панель закреплена за своей колонкой: сворачивание не переставляет " +
      "соседние панели.</p>",
    ]),

    block("Управление", [
      "<dl>" +
      dt("Наведение", "подсветить связи объекта") +
      dt("Клик", "закрепить выбор и открыть карточку") +
      dt("Клик в карточке", "перейти к связанному объекту; панель раскроется сама") +
      dt("Клик по фону", "снять выбор") +
      dt("<kbd>Esc</kbd>", "снять выбор, закрыть карточку и справку") +
      dt("Заголовок панели", "свернуть или развернуть подсистему") +
      dt("<b>Свернуть все</b>", "карта превращается в оглавление из подсистем") +
      dt("<b>Линии связей</b>", "выключить линии, оставив только подсветку плашек") +
      dt("<b>Сбросить фильтры</b>", "снять чипы и поиск") +
      "</dl>",
    ]),

    block("Фильтры и поиск", [
      "<p>Чипы верхнего ряда фильтруют по подсистемам, нижнего — по типам " +
      "объектов. Выбранные чипы работают как «показать только их», " +
      "выбирать можно несколько. Число на чипе — количество объектов.</p>",
      "<p>Поиск идёт по имени и по синониму, панели с попаданиями " +
      "разворачиваются сами. Найденное обведено жёлтым.</p>",
      "<p>Скрытые фильтром объекты из линий исключаются — в отличие от " +
      "сворачивания, фильтр считается осознанным исключением.</p>",
    ]),

    block("Обозначения", [
      '<div class="legend">' + legend + "</div>",
      "<p style=\"margin-top:9px\">Рамка вокруг плашки — хаб: топ 3% по числу " +
      "связей, через них проходит основной трафик ссылок. Курсив и красный " +
      "цвет — объект, на который есть ссылка, но которого нет в выгрузке.</p>",
    ]),

    block("Чего здесь нет", [
      "<ul>" +
      "<li>Код модулей не разбирается — только метаданные. Поэтому запись " +
      "в регистр из обработки или подписки на карте не видна: в УТ11 " +
      "три четверти регистров не принимают движений ни от одного документа " +
      "именно поэтому.</li>" +
      "<li>Объект отнесён к одной подсистеме — первой, в которой найден, " +
      "хотя в 1С он может входить в несколько.</li>" +
      "<li>Вложенные подсистемы сведены к родительской.</li>" +
      "<li>Роли, общие модули, картинки, элементы стиля и прочее, не " +
      "образующее связей, в карту не попадает.</li>" +
      "</ul>",
    ]),

    block("Источник данных", [
      "<dl>" +
      dt("Конфигурация", esc(D.cfg || "—")) +
      dt("Объектов", N + " в " + SB.length + " подсистемах") +
      dt("Связей", EDGE_N + ": ссылок " + refEdges + ", движений " + movEdges) +
      dt("Выгрузка", "<code>" + esc(D.root) + "</code>") +
      dt("Собрано", esc(D.at)) +
      "</dl>",
      "<p style=\"margin-top:9px\">Построено утилитой <b>mdviz</b> по выгрузке " +
      "конфигуратора (<code>DumpConfigToFiles</code>).</p>",
    ]),
  ].join("");
}

function block(title, parts) {
  return '<div class="sec"><h4>' + title + "</h4>" + parts.join("") + "</div>";
}
function dt(term, desc) { return "<dt>" + term + "</dt><dd>" + desc + "</dd>"; }

/* ---------- сворачивание ---------- */
const foldBtn = document.getElementById("t-fold");

function syncFoldButton() {
  const all = panels();
  const open = all.filter(p => !p.classList.contains("collapsed")).length;
  foldBtn.textContent = open ? "Свернуть все" : "Развернуть все";
  foldBtn.classList.toggle("on", open === 0);
}

foldBtn.onclick = () => {
  const all = panels();
  const collapse = all.some(p => !p.classList.contains("collapsed"));
  all.forEach(p => p.classList.toggle("collapsed", collapse));
  syncFoldButton();
  if (state.hover !== null) drawLines(state.hover);
};
syncFoldButton();

/** Развернуть панель, в которой лежит узел, и доскроллить до него. */
function reveal(i) {
  const b = el[i];
  if (!b) return;
  const pan = b.closest(".pan");
  if (pan && pan.classList.contains("collapsed")) {
    pan.classList.remove("collapsed");
    syncFoldButton();
  }
  b.scrollIntoView({ block: "center", behavior: "smooth" });
}

/* ---------- фильтры и поиск ---------- */
const q = document.getElementById("q");
const qclr = document.getElementById("qclr");

function applyFilter() {
  const term = q.value.trim().toLowerCase();
  qclr.style.display = term ? "block" : "none";
  const anySub = state.selSub.size > 0, anyType = state.selType.size > 0;
  const filtering = term || anySub || anyType;
  document.body.classList.toggle("filtered", !!filtering);
  let shown = 0;
  for (let i = 0; i < N; i++) {
    const b = el[i];
    if (!b) continue;
    const ok =
      (!anySub || state.selSub.has(subIdx(i))) &&
      (!anyType || state.selType.has(kindIdx(i))) &&
      (!term || lbl(i).toLowerCase().includes(term) || nm(i).toLowerCase().includes(term));
    b.classList.toggle("miss", !ok);
    b.classList.toggle("hit", !!term && ok);
    if (ok) shown++;
  }
  // Заголовок типа без единого видимого объекта — визуальный мусор,
  // панель целиком без объектов тем более.
  document.querySelectorAll(".grp").forEach(g => {
    g.classList.toggle("empty", !g.querySelector(".node:not(.miss)"));
  });
  document.querySelectorAll(".pan").forEach(p => {
    const has = !!p.querySelector(".node:not(.miss)");
    p.classList.toggle("empty", !has);
    // Найденное в свёрнутой панели осталось бы невидимым.
    if (filtering && has) p.classList.remove("collapsed");
  });
  syncFoldButton();
  document.getElementById("s-obj").textContent = filtering ? shown + " / " + N : N;
  if (state.hover !== null) drawLines(state.hover);
}

q.addEventListener("input", applyFilter);
qclr.onclick = () => { q.value = ""; applyFilter(); q.focus(); };
document.getElementById("t-all").onclick = () => {
  state.selSub.clear(); state.selType.clear(); q.value = "";
  paintChips(); applyFilter();
};
const tl = document.getElementById("t-lines");
tl.onclick = () => {
  state.lines = !state.lines;
  tl.classList.toggle("on", state.lines);
  if (state.hover !== null) drawLines(state.hover); else clearLines();
};
})();
</script>
</body>
</html>
"""


def render(graph: Graph, *, title: str = "", **_options) -> str:
    heading = title or graph.meta.get("configuration") or "Схема объектов конфигурации"

    kinds = [k for k in TYPE_ORDER if any(n.kind == k for n in graph.nodes)]
    kinds += sorted({n.kind for n in graph.nodes} - set(kinds))
    kind_idx = {k: i for i, k in enumerate(kinds)}
    types = [[k, *TYPE_UI.get(k, (k[:3], k, "#94a3b8"))] for k in kinds]

    sub_labels: dict[str, str] = graph.meta.get("subsystems", {})
    subs = sorted({n.sub for n in graph.nodes})
    sub_idx = {s: i for i, s in enumerate(subs)}
    subs_out = [[s, sub_labels.get(s, s) or s or "Вне подсистем"] for s in subs]

    node_idx = {n.id: i for i, n in enumerate(graph.nodes)}
    nodes = []
    for n in graph.nodes:
        # Синоним, дословно повторяющий имя, — чистый дубль в файле: на карте
        # подпись всё равно берётся через фолбэк `label || name`.
        title = "" if n.title == n.name else n.title
        row = [kind_idx[n.kind], sub_idx[n.sub], n.name, title, n.comment]
        # Хвостовые пустые поля не пишем вовсе: обращение к отсутствующему
        # элементу массива в JS даёт undefined, а он так же ложен, как "".
        # Комментарий есть у сотни объектов из трёх тысяч — экономия заметная.
        while len(row) > 3 and not row[-1]:
            row.pop()
        nodes.append(row)
    # Рёбра — двумя плоскими списками пар вместо массива троек [src,dst,флаг].
    # Скобки, запятые и флаг стоили на ребро больше, чем сами номера узлов, а
    # JSON.parse на каждой тройке заводил отдельный массив: 13 тысяч объектов
    # в куче только ради того, чтобы один раз пробежать их при построении
    # индексов. Разделение по виду связи заодно убирает сам флаг.
    ref: list[int] = []
    mov: list[int] = []
    for e in graph.edges:
        if e.src in node_idx and e.dst in node_idx:
            (mov if e.kind == "movement" else ref).extend(
                (node_idx[e.src], node_idx[e.dst])
            )

    payload = {
        "nodes": nodes,
        "ref": ref,
        "mov": mov,
        "types": types,
        "subs": subs_out,
        "typeOrder": list(TYPE_ORDER),
        "cfg": graph.meta.get("configuration", ""),
        "root": graph.meta.get("root", ""),
        "at": graph.meta.get("parsed_at", ""),
    }
    # </script> внутри данных закрыл бы тег раньше времени.
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    return (
        _TEMPLATE.replace("__DATA__", data)
        .replace("__TITLE__", _escape(heading))
    )


def _escape(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
