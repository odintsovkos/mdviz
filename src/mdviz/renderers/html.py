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
  /* Карточка ужимается вместе с окном, чтобы карте всегда
     оставалось место: перекрывать её нельзя ни при какой ширине. */
  --panel-w:min(400px, 42vw);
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
/* Карточка не накрывает карту, а отжимает её: иначе под панелью пропадает
   целая колонка — на 1345px это треть всех объектов.
   Сдвиг мгновенный: padding — свойство раскладки, его анимация заставляет
   браузер пересчитывать положение трёх тысяч плашек каждый кадр. Панель при
   этом выезжает плавно — у неё анимируется transform, он раскладку не трогает. */
body.squeezed #board{padding-right:calc(var(--panel-w) + 38px)}
/* Шапка и подвал отжимаются вместе с картой: иначе чипы-фильтры и кнопка
   справки остаются во всю ширину и уходят под карточку.
   Отступ на 22px меньше, чем у доски, потому что у их содержимого свои
   боковые поля в 22px — правый край в итоге сходится с картой. */
body.squeezed header,
body.squeezed footer{padding-right:calc(var(--panel-w) + 16px)}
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
  /* opacity намеренно НЕ анимируется. Гашение включается правилом
     `body.focus .node`, то есть меняет прозрачность разом у всех 3276
     плашек: с transition это три тысячи одновременных переходов, которые
     браузер интерполирует и перерисовывает каждый кадр на протяжении
     .12s — и так на каждое наведение. Остальные три свойства меняются
     только у нескольких подсвеченных плашек, их анимировать дёшево. */
  transition:border-color .12s,background .12s,box-shadow .12s
}
.node .tag{font-size:8.5px;font-weight:700;color:#fff;border-radius:3px;padding:1px 3px;flex:none}
.node .lbl{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.node .deg{color:var(--ink3);font-size:9.5px;font-variant-numeric:tabular-nums}
.node:hover{border-color:var(--ink3)}
.node.hub{box-shadow:inset 0 0 0 1px rgba(47,109,246,.25)}

/* Панель — самостоятельный остров отрисовки. Страница высотой ~33000px,
   и без изоляции гашение или фильтрация внутри одной панели заставляют
   браузер перепроверять раскладку и перекрашивать всё полотно. С
   containment панели вне экрана не перекрашиваются вовсе, а перерасчёт
   внутренней раскладки не выходит за границы панели.
   Свойства безопасны: у .pan уже есть overflow:hidden (то же отсечение)
   и position:relative + z-index (тот же контекст наложения), геометрия
   и getBoundingClientRect не меняются — линии связей рисуются как прежде.
   Отдельным правилом, а не внутри .pan{...}: там своя зона правок.
   content-visibility:auto здесь НЕ годится — она отключает раскладку
   невидимых панелей, и якоря линий (getBoundingClientRect, offsetHeight)
   поехали бы. */
.pan{contain:layout paint}

body.focus .node{opacity:.16}
body.focus .pan>h2{opacity:.5}
.node.is-focus{opacity:1 !important;border-color:var(--accent);background:#eef3ff;box-shadow:0 0 0 3px rgba(47,109,246,.18)}
.node.is-uses{opacity:1 !important;border-color:var(--uses);background:#eaf7fe}
.node.is-usedby{opacity:1 !important;border-color:var(--usedby);background:#fdf3e7}
.node.hit{outline:2px solid #facc15;outline-offset:1px}
body.filtered .node.miss{display:none}
.pan.empty,.grp.empty{display:none}

#detail{
  position:fixed;right:0;top:0;bottom:0;width:var(--panel-w);background:#fff;border-left:1px solid var(--line);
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
// Исходящие связи (ссылки + движения) склеиваем один раз при загрузке.
// outOf зовётся в подсветке и в отрисовке линий, то есть на каждое движение
// мыши, а concat каждый раз лепил новый массив: на хабе вроде «Партнеров»
// это 213 элементов мусора на кадр. Когда движений нет, переиспользуем сам
// deps[i] — копия не нужна. Массивы out[i] только читаются, менять их нельзя:
// они могут быть тем же объектом, что и deps[i].
const out = deps.map((d, i) => (mov[i].length ? d.concat(mov[i]) : d));
const outOf = i => out[i];

const nm = i => D.nodes[i][2];
const lbl = i => D.nodes[i][3] || D.nodes[i][2];
const kindIdx = i => D.nodes[i][0];
const subIdx = i => D.nodes[i][1];

const el = new Array(N);
const state = { hover: null, pinned: null, help: false, lines: true, selSub: new Set(), selType: new Set() };

/* Зазор между карточкой и картой — то же число, что в CSS. */
const PANEL_GAP = 38;

/** Фактическая ширина карточки: она задана как min(400px, 42vw) и в узком
 *  окне меньше 400. Меряем, а не считаем, чтобы не расходиться с CSS. */
function panelW() { return detail.getBoundingClientRect().width; }
function squeezed() { return document.body.classList.contains("squeezed"); }

/** Провести линии заново.
 *
 *  Нужна после каждого открытия и закрытия карточки: focusOn рисует линии
 *  раньше, чем панель появится на экране, и без пересчёта в узком окне
 *  перекрытые связи остались бы нарисованными под панелью.
 */
function redrawLines() {
  if (state.hover !== null) drawLines(state.hover);
}

/** Отжать карту под карточку (или вернуть обратно) и провести линии следом. */
function setSqueeze(on) {
  const want = on;
  if (want === squeezed()) return;
  document.body.classList.toggle("squeezed", want);
  redrawLines();   // плашки переехали, координаты изменились
}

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
// Объявлены вне блока построения: блок нужен, чтобы разметка стала мусором
// сразу после разбора, но эти таблицы читает фильтрация всё время работы.
const grpOf = new Int32Array(N);      // плашка -> индекс группы
const panOf = new Int32Array(N);      // плашка -> индекс панели
let grpEls = [];                      // .grp по индексу группы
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
// Принадлежность плашки к группе и панели фиксируем прямо при выпуске
// разметки: фильтрация иначе выясняла бы её заново на каждый ввод символа
// обходом поддеревьев, уже пройденных её собственным циклом.
let panSeq = -1, grpSeq = -1;
const html = [];
SB.forEach((s, si) => {
  const list = bySub[si];
  if (!list.length) return;
  panSeq++;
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
    grpSeq++;
    html.push('<div class="grp"><h3>', esc(TP[k][2]), '</h3><div class="nodes">');
    const tag = TP[k][1], color = TP[k][3];
    for (const i of groups.get(k).sort((a, b) => lbl(a).localeCompare(lbl(b), "ru"))) {
      emitted.push(i);
      grpOf[i] = grpSeq; panOf[i] = panSeq;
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
// Порядок .grp в дереве совпадает с порядком выпуска — индексы grpOf сходятся.
grpEls = [...probe.querySelectorAll(".grp")];
}

// Обработчики на контейнере вместо трёх на каждую плашку.
// Наведение обрабатывается ниже — с троттлингом по кадрам и сглаживанием.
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
/** Доступная ширина БЕЗ учёта выехавшей карточки.
 *
 *  Карточка отжимает доску, и если считать колонки по суженной ширине, их
 *  станет меньше — панели поедут между колонками. Число колонок обязано
 *  зависеть только от окна, поэтому отступ под карточку возвращаем обратно.
 */
function availWidth() {
  const width = cols.clientWidth || document.body.clientWidth;
  return width + (squeezed() ? panelW() + PANEL_GAP : 0);
}

function colCount() {
  return Math.max(1, Math.floor((availWidth() + COL_GAP) / (MIN_COL + COL_GAP)));
}

/** Ширина одной колонки при таком числе колонок — ровно та, что даст флекс. */
function colWidth(n) {
  return Math.max(MIN_COL, (availWidth() - (n - 1) * COL_GAP) / n);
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

const panEls = panelEls;   // то же самое под именем, которое знает фильтрация
function panels() { return panelEls; }


/* ---------- подсветка ---------- */
const svg = document.getElementById("links");
const board = document.getElementById("board");
const finfo = document.getElementById("focusinfo");

// Индексы плашек, на которых сейчас висят классы подсветки. Раньше их
// искали заново через document.querySelectorAll(".node.is-focus,…") —
// обход всех 3276 плашек ради снятия классов с десятка. Помним сами.
const marked = [];

function focusOn(i) {
  cancelHover();               // явная смена фокуса отменяет отложенную
  // Закреплённый выбор снимается только явно (повторный клик, Esc, крестик,
  // клик по фону). Уход курсора его не трогает, иначе карточка и подсветка
  // разъезжаются.
  if (i === null && state.pinned !== null) return;
  state.hover = i;
  for (const j of marked) {
    const b = el[j];
    if (b) b.classList.remove("is-focus", "is-uses", "is-usedby");
  }
  marked.length = 0;
  if (i === null) {
    document.body.classList.remove("focus");
    clearLines();
    finfo.textContent = "";
    return;
  }
  document.body.classList.add("focus");
  if (el[i]) { el[i].classList.add("is-focus"); marked.push(i); }
  outOf(i).forEach(d => { if (el[d]) { el[d].classList.add("is-uses"); marked.push(d); } });
  usedBy[i].forEach(u => { if (el[u]) { el[u].classList.add("is-usedby"); marked.push(u); } });
  const m = mov[i].length ? ", движения в " + mov[i].length : "";
  finfo.textContent = lbl(i) + " — ссылается на " + deps[i].length +
                      m + ", используется в " + usedBy[i].length;
  drawLines(i);
}

/* ---------- наведение: делегирование + сглаживание ---------- */

/** Индекс плашки под целью события или null. */
function nodeAt(t) {
  const b = t && t.nodeType === 1 ? t.closest(".node") : null;
  return b ? +b.dataset.id : null;
}

/* Гашение включается классом body.focus, а это правило `body.focus .node`
   по всем 3276 плашкам — пересчёт стиля всего полотна. Пока курсор идёт
   по плашкам, класс держится и меняются только несколько подсветок; беда
   в зазорах между плашками: mouseout гасил карту, следующий mouseenter
   зажигал заново — два полных пересчёта на каждые 4px пути курсора.
   Поэтому наведение применяем раз в кадр, а СНЯТИЕ откладываем на GRACE.
   Отклик не страдает: подсветка появляется в ближайшем кадре, задержка
   есть только у исчезновения. */
const GRACE = 90;
let hoverRaf = 0, hoverWant = null, blurTimer = 0;

function cancelHover() {
  if (hoverRaf) { cancelAnimationFrame(hoverRaf); hoverRaf = 0; }
  if (blurTimer) { clearTimeout(blurTimer); blurTimer = 0; }
}

function hoverNode(i) {
  if (state.pinned !== null) return;   // закреплённый выбор наведением не сбить
  if (blurTimer) { clearTimeout(blurTimer); blurTimer = 0; }
  if (i === state.hover && !hoverRaf) return;   // курсор всё в той же плашке
  hoverWant = i;
  if (hoverRaf) return;                // в этом кадре вызов уже запланирован
  hoverRaf = requestAnimationFrame(() => { hoverRaf = 0; focusOn(hoverWant); });
}

function hoverOut() {
  if (state.pinned !== null || blurTimer) return;
  if (state.hover === null && !hoverRaf) return;
  blurTimer = setTimeout(() => { blurTimer = 0; focusOn(null); }, GRACE);
}

// Обработчики на контейнер вместо трёх на каждую из 3276 плашек.
// Клик обрабатывается выше, вместе со сворачиванием панели по заголовку:
// два обработчика клика на одном элементе stopPropagation не разводит,
// они срабатывали оба и выбор тут же снимался повторным pin().
cols.addEventListener("mouseover", e => {
  const i = nodeAt(e.target);
  if (i === null) hoverOut(); else hoverNode(i);
});
cols.addEventListener("mouseleave", hoverOut);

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
const SVGNS = "http://www.w3.org/2000/svg";
const C_USES = "#0ea5e9", C_USEDBY = "#e2872b";

/* Все связи узла рисуются шестью ПОСТОЯННЫМИ <path>, а не тремя SVG-узлами на
   каждую связь. Для хаба «Партнеры» (213 связей) это 6 элементов вместо 639:
   число DOM-узлов больше не зависит от степени, а перерисовка сводится к
   присваиванию атрибута d. Создание/удаление элементов — самая дорогая часть
   работы с DOM, атрибут дешевле на порядки. */
function layer(stroke, width, opacity) {
  const p = document.createElementNS(SVGNS, "path");
  p.setAttribute("fill", "none");
  p.setAttribute("stroke", stroke);
  p.setAttribute("stroke-width", width);
  p.setAttribute("stroke-opacity", opacity);
  p.setAttribute("stroke-linecap", "round");
  svg.appendChild(p);
  return p;
}
/* Порядок создания = порядок наложения. Белая подложка теперь одним нижним
   слоем: раньше halo рисовался перед каждой линией и подрезал уже нарисованные
   соседние. Заявленная задача halo — читаемость поверх плашек и текста —
   сохраняется полностью, а «нарезка» соседних линий уходит. */
const LN_HALO = layer("#fff", "3.4", ".85");
const LN_USES = layer(C_USES, "1.4", ".8");
const LN_USEDBY = layer(C_USEDBY, "1.4", ".8");
/* Кружок на конце — точка того же path-слоя: "M x,y l .01 0" с круглым торцом
   даёт круг радиуса stroke-width/2 (2.8 цветной + белая кайма до 3.3, как у
   прежнего <circle r=2.8 stroke-width=1>). 213 <circle> сжимаются в 3 строки. */
const DT_HALO = layer("#fff", "6.6", "1");
const DT_USES = layer(C_USES, "5.6", "1");
const DT_USEDBY = layer(C_USEDBY, "5.6", "1");
const LAYERS = [LN_HALO, LN_USES, LN_USEDBY, DT_HALO, DT_USES, DT_USEDBY];

/* Буферы path-данных: [0] — «ссылается на», [1] — «на него ссылаются».
   Копим строками и отдаём в DOM одним присваиванием на слой. */
const bufLn = ["", ""], bufDt = ["", ""];
const badges = [];          // созданные .fcnt — чтобы снимать их без обхода документа
let svgW = -1, svgH = -1;   // последний выставленный размер полотна

/* Видимая полоса в координатах доски, с запасом. Кривая Безье целиком лежит
   между ординатами своих концов: у всех четырёх контрольных точек y равен либо
   a.y, либо b.y (см. curve — по горизонтали смещаются только x). Значит связь,
   у которой ОБА конца по одну сторону от полосы, не даёт ни одного видимого
   пикселя, и её можно не строить без потери информации. */
let vTop = -Infinity, vBot = Infinity;
const VMARGIN = 700;        // запас, он же порог «пора пересчитать отсечение»
let drawnAtY = 0;           // scrollY на момент последней отрисовки

/* Инвариант виден в консоли как drawLines.stats:
   drawn + culled + folded + hidden + dup === deg, то есть каждая связь узла
   учтена ровно одним способом. Отсечённые (culled) — связи, целиком лежащие вне
   экрана: пользователь их и не увидел бы. Полные числа ему всё равно показывают
   подпись фокуса и счётчики .fcnt, так что информация не теряется.
   hdr — служебные линии к заголовкам свёрнутых панелей, они не связи, а
   агрегаты, и в инвариант не входят. */
const stats = { deg: 0, drawn: 0, culled: 0, folded: 0, hidden: 0, dup: 0, hdr: 0 };

/* Троттлинг: scroll на странице в 33000px и mouseenter при проводке мышью над
   картой дают десятки событий на кадр, а осмысленная отрисовка нужна одна.
   drawLines только регистрирует заявку, реальная работа — раз в кадр, перед
   отрисовкой браузера. Заявки схлопываются: держим последнюю. */
const NODRAW = -1;
let pendingDraw = NODRAW, rafId = 0;

function clearLines() {
  pendingDraw = NODRAW;                 // отменяем заявку, если она ещё висит
  bufLn[0] = bufLn[1] = bufDt[0] = bufDt[1] = "";
  for (const p of LAYERS) p.removeAttribute("d");
  for (const b of badges) b.remove();
  badges.length = 0;
}

function drawLines(i) {
  pendingDraw = i;
  if (!rafId) rafId = requestAnimationFrame(runDraw);
}
drawLines.stats = stats;

function runDraw() {
  rafId = 0;
  const i = pendingDraw;
  pendingDraw = NODRAW;
  if (i !== NODRAW && i !== null && i !== undefined) drawLinesNow(i);
}

/* Плашка -> её панель (DOM-элемент). Связь структурная и не меняется никогда,
   а closest() для каждой из 213 целей хаба — 213 обходов дерева вверх на кадр.
   Имя отличается от panOf в фильтрации: там индекс панели, здесь сам узел. */
const panElOf = new Array(N);

/** Куда физически вести линию: к самой плашке, а если её панель свёрнута —
 *  к заголовку панели. Возвращает null, если объект не виден вообще. */
function anchorEl(j) {
  const b = el[j];
  if (!b) return null;
  if (b.offsetParent !== null) return b;
  let pan = panElOf[j];
  if (pan === undefined) pan = panElOf[j] = b.closest(".pan");
  if (!pan || pan.offsetParent === null) return null;
  return pan.querySelector("h2");
}

/** Узел скрыт фильтром — это осознанное исключение пользователем,
 *  в отличие от сворачивания, которое лишь складывает панель.
 *  filtering передаётся снаружи: читать класс body на каждую из сотен целей
 *  незачем, за один кадр он не меняется. */
function filteredOut(j, filtering) {
  if (filtering === undefined) filtering = document.body.classList.contains("filtered");
  return filtering && el[j].classList.contains("miss");
}

function drawLinesNow(i) {
  clearLines();
  if (!state.lines) return;

  /* --- ФАЗА ЧТЕНИЯ ---
     Ни одной записи в DOM до самого конца функции. Раньше drawLines чередовал
     getBoundingClientRect с appendChild, и каждое чтение после записи заставляло
     браузер заново считать раскладку страницы в 33000px (layout thrashing).
     Теперь единственная запись перед чтениями — clearLines выше, то есть один
     пересчёт раскладки на всю перерисовку вместо сотен. */
  const br = board.getBoundingClientRect();
  const bw = board.offsetWidth, bh = board.offsetHeight;
  drawnAtY = window.scrollY;
  vTop = -br.top - VMARGIN;
  vBot = -br.top + window.innerHeight + VMARGIN;

  const srcEl = anchorEl(i);
  if (!srcEl) return;
  const A = ctr(srcEl, br);

  const filtering = document.body.classList.contains("filtered");
  stats.deg = 0; stats.drawn = 0; stats.culled = 0;
  stats.folded = 0; stats.hidden = 0; stats.dup = 0; stats.hdr = 0;

  const seen = { uses: new Set(), usedby: new Set() };
  const folded = new Map();   // заголовок панели -> счётчики по направлениям

  const route = (j, color, dir) => {
    stats.deg++;
    if (filteredOut(j, filtering)) { stats.hidden++; return; }
    const target = anchorEl(j);
    if (!target) { stats.hidden++; return; }
    if (target !== el[j]) {
      // Цель внутри свёрнутой панели: связь не теряем, а копим на заголовке.
      // Агрегация идёт ДО всякого отсечения по видимости — счётчик .fcnt
      // обязан быть полным независимо от того, видна панель или нет.
      let rec = folded.get(target);
      if (!rec) folded.set(target, rec = { uses: 0, usedby: 0 });
      rec[dir]++;
      stats.folded++;
      return;
    }
    if (seen[dir].has(j)) { stats.dup++; return; }
    seen[dir].add(j);
    // Взаимная ссылка (A->B и B->A) — две линии со сдвигом, иначе одно
    // направление молча пропадёт и картина снова врёт.
    const mutual = dir === "usedby" && seen.uses.has(j);
    // curve возвращает false, если связь отсечена как заведомо невидимая:
    // она не пропала, а честно посчитана в culled.
    if (curve(A, ctr(target, br), color, mutual ? 4 : 0)) stats.drawn++;
    else stats.culled++;
  };

  outOf(i).forEach(j => route(j, C_USES, "uses"));
  usedBy[i].forEach(j => route(j, C_USEDBY, "usedby"));

  const foldedList = [];
  for (const [h2, rec] of folded) {
    const B = ctr(h2, br);
    // Разводим по вертикали, иначе две линии к одному заголовку сливаются.
    if (rec.uses && curve(A, B, C_USES, -4)) stats.hdr++;
    if (rec.usedby && curve(A, B, C_USEDBY, 4)) stats.hdr++;
    foldedList.push([h2, rec]);
  }

  /* --- ФАЗА ЗАПИСИ --- всё, что трогает DOM, собрано здесь. */
  if (bw !== svgW) svg.setAttribute("width", svgW = bw);
  if (bh !== svgH) svg.setAttribute("height", svgH = bh);
  const allLn = bufLn[0] + bufLn[1];
  if (allLn) LN_HALO.setAttribute("d", allLn);
  if (bufLn[0]) LN_USES.setAttribute("d", bufLn[0]);
  if (bufLn[1]) LN_USEDBY.setAttribute("d", bufLn[1]);
  const allDt = bufDt[0] + bufDt[1];
  if (allDt) DT_HALO.setAttribute("d", allDt);
  if (bufDt[0]) DT_USES.setAttribute("d", bufDt[0]);
  if (bufDt[1]) DT_USEDBY.setAttribute("d", bufDt[1]);
  // Значки на заголовках создаются последними и всегда все: их максимум по два
  // на панель (27 панелей), зато они и есть та информация, которую нельзя терять.
  for (const [h2, rec] of foldedList) badge(h2, rec);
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
    badges.push(s);
  };
  add(rec.uses, C_USES);
  add(rec.usedby, C_USEDBY);
}

const rp = v => Math.round(v * 10) / 10;

/** Возвращает true, если линия построена, и false, если отсечена как невидимая. */
function curve(A, B0, color, dy) {
  const B = { x: B0.x, y: B0.y + dy, w: B0.w, h: B0.h };
  // Отсечение по видимой полосе: оба конца выше или оба ниже — вся кривая
  // гарантированно вне экрана (её y-размах равен размаху концов), рисовать
  // нечего. Ни один видимый пиксель при этом не пропадает.
  if ((A.y < vTop && B.y < vTop) || (A.y > vBot && B.y > vBot)) return false;
  const a = anchor(A, B.x, B.y, 3), b = anchor(B, A.x, A.y, 5);
  const dx = Math.abs(b.x - a.x), off = Math.max(26, Math.min(dx * 0.45, 130));
  // Координаты округляются до десятой пикселя: getBoundingClientRect отдаёт
  // числа вида 123.45678901234567, и без округления строка d раздувается втрое
  // на пустом месте — браузеру её ещё разбирать. Глазу 0.1px недоступен.
  const d = "M" + rp(a.x) + "," + rp(a.y) +
            "C" + rp(a.x + (b.x > a.x ? off : -off)) + "," + rp(a.y) +
            " " + rp(b.x + (b.x > a.x ? -off : off)) + "," + rp(b.y) +
            " " + rp(b.x) + "," + rp(b.y);
  const k = color === C_USES ? 0 : 1;
  bufLn[k] += d;
  bufDt[k] += "M" + rp(b.x) + "," + rp(b.y) + "l.01 0";
  return true;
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
    svgW = svgH = -1;                 // ширина доски поменялась — размер полотна пересчитать
    if (state.hover !== null) drawLines(state.hover);
  }, 120);
});
window.addEventListener("scroll", () => {
  if (state.hover === null || !state.lines) return;
  /* Координаты линий отсчитываются от доски, а не от окна, и от прокрутки не
     зависят — сама по себе перерисовка при скролле не нужна. Единственное, что
     меняется, — набор отсечённых связей, и пока страница уехала меньше чем на
     VMARGIN, он не мог измениться: отсекали с запасом. Отсюда 0 работы на
     подавляющем большинстве событий вместо полной перерисовки на каждое. */
  if (Math.abs(window.scrollY - drawnAtY) < VMARGIN) return;
  drawLines(state.hover);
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
  setSqueeze(true);
  redrawLines();   // теперь карточка на экране: учесть перекрытие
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
  setSqueeze(false);
  redrawLines();   // перекрытия больше нет, счётчики на кромке не нужны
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

    block("Карточка не закрывает карту", [
      "<p>Пока карточка открыта, карта отжимается влево, а не уходит под неё: " +
      "иначе крайняя колонка пропадала бы целиком — на широком экране это " +
      "треть всех объектов. Колонки при этом сужаются, но панели остаются " +
      "каждая в своей — ничего не перескакивает.</p>",
      "<p>В узком окне карточка ужимается вместе с ним, так что место карте " +
      "остаётся при любой ширине.</p>",
    ]),

    block("Свёрнутые панели", [
      "<p>Связь в свёрнутую панель не теряется: линия идёт к её заголовку, " +
      "а на заголовке появляется счётчик — сколько связей туда " +
      '(<span class="sw" style="background:' + C_USES + '"></span>) ' +
      'и оттуда (<span class="sw" style="background:' + C_USEDBY + '"></span>). ' +
      "Сумма счётчиков и прямых линий всегда равна полному числу связей " +
      "объекта — где бы они ни прятались.</p>",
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
  // Считаем счётчиком, а не filter(): функция зовётся из applyFilter,
  // то есть на каждый ввод символа, а промежуточный массив здесь не нужен.
  const all = panels();
  let open = 0;
  for (const p of all) if (!p.classList.contains("collapsed")) open++;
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
const sObj = document.getElementById("s-obj");

// Подписи для поиска складываем один раз, в нижнем регистре. Раньше на
// каждый введённый символ карта прогоняла 2 x 3276 вызовов toLowerCase,
// то есть заново создавала 6552 строки.
const lcLbl = new Array(N), lcNm = new Array(N);
for (let i = 0; i < N; i++) { lcLbl[i] = lbl(i).toLowerCase(); lcNm[i] = nm(i).toLowerCase(); }

// Текущее состояние классов плашек. DOM трогаем, только когда состояние
// реально меняется: при наборе в поиске подавляющее большинство плашек
// остаётся как было, а classList.toggle — это инвалидация стиля, даже
// когда класс уже стоит (или уже снят).
const missOn = new Uint8Array(N), hitOn = new Uint8Array(N);
const grpVis = new Int32Array(grpEls.length), panVis = new Int32Array(panEls.length);

function applyFilter() {
  const term = q.value.trim().toLowerCase();
  qclr.style.display = term ? "block" : "none";
  const anySub = state.selSub.size > 0, anyType = state.selType.size > 0;
  const filtering = term || anySub || anyType;
  document.body.classList.toggle("filtered", !!filtering);
  grpVis.fill(0); panVis.fill(0);
  let shown = 0;
  for (let i = 0; i < N; i++) {
    const b = el[i];
    if (!b) continue;
    const ok =
      (!anySub || state.selSub.has(subIdx(i))) &&
      (!anyType || state.selType.has(kindIdx(i))) &&
      (!term || lcLbl[i].includes(term) || lcNm[i].includes(term));
    const miss = ok ? 0 : 1, hit = (term && ok) ? 1 : 0;
    if (missOn[i] !== miss) { missOn[i] = miss; b.classList.toggle("miss", !ok); }
    if (hitOn[i] !== hit) { hitOn[i] = hit; b.classList.toggle("hit", !!hit); }
    // Видимость групп и панелей копим в том же проходе: принадлежность
    // плашки известна с построения (grpOf / panOf).
    if (ok) { shown++; grpVis[grpOf[i]]++; panVis[panOf[i]]++; }
  }
  // Заголовок типа без единого видимого объекта — визуальный мусор,
  // панель целиком без объектов тем более. Считаем по накопленным
  // счётчикам: прежние querySelector(".node:not(.miss)") на каждую из
  // ~230 групп и 27 панелей заново обходили поддеревья, уже пройденные
  // циклом выше.
  for (let gi = 0; gi < grpEls.length; gi++) {
    grpEls[gi].classList.toggle("empty", !grpVis[gi]);
  }
  for (let pi = 0; pi < panEls.length; pi++) {
    const p = panEls[pi], has = panVis[pi] > 0;
    p.classList.toggle("empty", !has);
    // Найденное в свёрнутой панели осталось бы невидимым.
    if (filtering && has) p.classList.remove("collapsed");
  }
  syncFoldButton();
  sObj.textContent = filtering ? shown + " / " + N : N;
  if (state.hover !== null) drawLines(state.hover);
}

// Ввод приходит пачками (удержание клавиши, вставка, автозамена): полный
// пересчёт фильтра делаем раз в кадр, а не на каждое событие.
let filterRaf = 0;
q.addEventListener("input", () => {
  if (filterRaf) return;
  filterRaf = requestAnimationFrame(() => { filterRaf = 0; applyFilter(); });
});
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
