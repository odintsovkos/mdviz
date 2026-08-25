"""Карта объектов: определяемые типы, подсистемы, полезная нагрузка HTML."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from mdviz.errors import reset_warnings
from mdviz.kinds import MAP_DIRS
from mdviz.renderers import render
from mdviz.resolver import build_graph, expand


@pytest.fixture
def map_graph(dump_root: Path):
    reset_warnings()
    return build_graph(dump_root, MAP_DIRS, subsystems=True)


def test_defined_type_expands_to_concrete_ref(map_graph):
    """cfg:DefinedType.Партнер -> Catalog.Контрагенты.

    В УТ11 это вторая по частоте ссылка; без раскрытия теряется треть графа.
    """
    src = map_graph.get("Document.ЗаказКлиента")
    dst = map_graph.get("Catalog.Контрагенты")
    assert src is not None and dst is not None
    assert any(e.src == src.id and e.dst == dst.id and e.kind == "ref" for e in map_graph.edges)
    # Промежуточный DefinedType узлом графа не становится.
    assert not any(n.kind == "DefinedType" for n in map_graph.nodes)


def test_expand_survives_cyclic_defined_types():
    cyclic = {"A": ["DefinedType.B"], "B": ["DefinedType.A"]}
    assert expand("DefinedType.A", cyclic) == []


def test_tabular_section_attributes_are_followed(map_graph):
    """Реквизит табличной части — такая же ссылка, как реквизит шапки."""
    src = map_graph.get("Document.ЗаказКлиента")
    dst = map_graph.get("Catalog.Склады")
    assert any(e.src == src.id and e.dst == dst.id for e in map_graph.edges)


def test_subsystem_attached(map_graph):
    assert map_graph.get("Document.ЗаказКлиента").sub == "Продажи"


def test_nested_subsystem_folds_into_parent(map_graph):
    """Склады лежат в Продажи/Отчеты — панель должна быть родительской."""
    assert map_graph.get("Catalog.Склады").sub == "Продажи"


def test_ext_folder_is_not_parsed_as_subsystem(map_graph, capsys):
    """Subsystems/X/Ext/CommandInterface.xml — не метаданные объекта."""
    assert "CommandInterface" not in capsys.readouterr().err


def test_html_payload_has_types_and_subs(map_graph):
    text = render(map_graph, "html")
    data = json.loads(
        re.search(r'id="data">(.*?)</script>', text, re.S).group(1).replace(r"<\/", "</")
    )
    assert len(data["nodes"]) == len(map_graph.nodes)
    # Рёбра едут двумя плоскими списками пар: ref (ссылки) и mov (движения).
    assert len(data["ref"]) + len(data["mov"]) == 2 * len(map_graph.edges)
    assert any(t[0] == "Catalog" for t in data["types"])
    assert any(s[0] == "Продажи" for s in data["subs"])
    # Индексы узлов и рёбер должны попадать в диапазон.
    n = len(data["nodes"])
    assert all(0 <= a < n for a in data["ref"] + data["mov"])


def test_movement_edges_flagged_separately(map_graph):
    text = render(map_graph, "html")
    data = json.loads(
        re.search(r'id="data">(.*?)</script>', text, re.S).group(1).replace(r"<\/", "</")
    )
    assert data["mov"], "движения не выделены в свой список"
    assert data["ref"], "ссылки не выделены в свой список"
    # Списки не пересекаются: одно ребро не может быть и тем и другим.
    pairs = lambda seq: {(seq[k], seq[k + 1]) for k in range(0, len(seq), 2)}
    assert not pairs(data["mov"]) & pairs(data["ref"])


def test_html_has_collapse_controls(map_graph):
    """Сворачивание панелей: кнопка, CSS-правило и обработчик заголовка."""
    text = render(map_graph, "html")
    assert 'id="t-fold"' in text
    assert ".pan.collapsed .grp{display:none}" in text
    # Клик по заголовку ловится делегированием на общем контейнере: своих
    # обработчиков у 27 панелей и 3276 плашек больше нет.
    assert 'const h2 = e.target.closest("h2")' in text
    assert 'pan.classList.toggle("collapsed")' in text
    # Найденное в свёрнутой панели должно раскрываться, иначе поиск немой.
    assert 'if (filtering && has) p.classList.remove("collapsed")' in text
    # Переход по строке карточки — через reveal, он тоже раскрывает панель.
    assert "function reveal(" in text


def test_collapsed_panels_keep_links_visible(map_graph):
    """Свёрнутая панель не должна прятать связь — только агрегировать её.

    Иначе картина недостоверна: объект выглядит менее связанным, чем есть.
    """
    text = render(map_graph, "html")
    # Якорь связи: плашка, а если её панель свёрнута — заголовок панели.
    assert "function anchorEl(" in text
    assert 'return pan.querySelector("h2")' in text
    # Счётчик агрегированных связей на заголовке.
    assert "function badge(" in text
    assert ".fcnt{" in text
    # Скрытое фильтром — осознанное исключение, его агрегировать нельзя.
    assert "function filteredOut(" in text


def test_layout_uses_fixed_columns_not_css_multicolumn(map_graph):
    """CSS columns пересобирает поток и перебрасывает панели между колонками.

    Панель должна быть приписана к своей колонке навсегда: пользователь
    сворачивает большой блок — соседние остаются на месте.
    """
    text = render(map_graph, "html")
    assert "columns:340px" not in text, "вернулся CSS-многоколоночник"
    assert ".cols{display:flex" in text
    assert "function layoutColumns(" in text
    # Высоты меряются, а не оцениваются: оценка по числу объектов давала
    # разброс колонок в 87%.
    assert "function measureWeights(" in text
    assert "item.weight = item.el.offsetHeight" in text
    # LPT: сначала самые высокие панели, иначе гигант перекашивает колонку.
    assert "panels_[b].weight - panels_[a].weight" in text


def test_mutual_links_drawn_in_both_directions(map_graph):
    """A -> B и B -> A: одна линия скрыла бы одно из направлений."""
    text = render(map_graph, "html")
    assert 'const mutual = dir === "usedby" && seen.uses.has(j)' in text
    assert "seen[dir].has(j)" in text


def test_help_button_and_panel(map_graph):
    """Кнопка «?» со всплывающей подсказкой и справка в выезжающем блоке."""
    text = render(map_graph, "html")
    assert 'id="t-help"' in text
    assert 'data-tip="Справка"' in text
    assert ".tip:hover::after" in text
    # Форма как у остальных кнопок, отличается только прижатием вправо:
    # своей геометрии у правила #t-help быть не должно.
    rule = re.search(r"#t-help\{([^}]*)\}", text).group(1)
    # Комментарии внутри правила — не объявления: слово padding в пояснении
    # не должно считаться переопределением.
    rule = re.sub(r"/\*.*?\*/", "", rule, flags=re.S)
    assert "margin-left:auto" in rule
    for own_geometry in ("border-radius", "width", "padding"):
        assert own_geometry not in rule, f"кнопка переопределяет {own_geometry}"
    # Заливка тем же оранжевым, что и линии «на него ссылаются»: кнопку надо
    # находить взглядом мгновенно.
    assert "background:var(--usedby)" in rule
    # Знак центрируется по обеим осям, а увеличенный кегль компенсируется
    # line-height, иначе кнопка станет выше соседних.
    assert "justify-content:center" in rule and "align-items:center" in rule
    assert "font-size:16px" in rule and "line-height:17px" in rule
    # У правого края подсказка выравнивается по кромке, иначе обрежется.
    assert ".tip-r:hover::after{left:auto;right:0" in text
    assert "function openHelp(" in text
    # Справка живёт в той же панели, что и карточка объекта.
    assert 'detail.innerHTML =\n    \'<button class="close" id="dclose3">' in text
    # Esc и клик по фону закрывают её наравне с карточкой.
    assert "state.pinned !== null || state.help" in text


def test_help_replaces_the_footer(map_graph):
    """Легенда переехала из футера в справку — дублировать её незачем."""
    text = render(map_graph, "html")
    assert "<footer>" not in text
    assert "foot-meta" not in text
    for section in ("Как читать связи", "Управление", "Обозначения",
                    "Чего здесь нет", "Источник данных"):
        assert section in text


def test_help_is_built_from_real_data(map_graph):
    """Справка показывает фактические числа выгрузки, а не заглушки."""
    text = render(map_graph, "html")
    assert '"cfg":"ДемоКонфигурация"' in text
    assert "refEdges" in text and "movEdges" in text
    # Легенда типов собирается из тех же счётчиков, что и чипы.
    assert "typeCount[i]" in text


def test_header_has_no_duplicate_counts(map_graph):
    """Числа объектов и подсистем — только в правом счётчике.

    Там они ещё и живые: при фильтрации показывают «57 / 3276».
    Дубль возле заголовка был статичным и расходился с ним.
    """
    text = render(map_graph, "html")
    assert 'class="sub"' not in text
    assert "__SUBTITLE__" not in text
    assert 'id="s-obj"' in text and 'id="s-sub"' in text


def test_chip_rows_are_titled(map_graph):
    """Без подписи непонятно, по чему фильтрует каждый ряд чипов."""
    text = render(map_graph, "html")
    assert '<div class="chips-title">Подсистемы</div>' in text
    assert '<div class="chips-title">Объекты метаданных</div>' in text
    assert ".chips-title{" in text


def test_card_squeezes_the_map_instead_of_covering_it(map_graph):
    """Карточка перекрывала крайнюю колонку — треть объектов на широком экране."""
    text = render(map_graph, "html")
    assert "body.squeezed #board{padding-right:calc(var(--panel-w) + 38px)}" in text
    assert "function setSqueeze(" in text
    # Анимировать padding на 3276 плашках — пересчёт раскладки каждый кадр,
    # плюс браузер не интерполирует переход в calc() и застревает на старте.
    assert "transition:padding-right" not in text


def test_panel_shrinks_with_the_window(map_graph):
    """Порога, ниже которого карта закрывалась, быть не должно:
    карточка ужимается вместе с окном и место карте остаётся всегда."""
    text = render(map_graph, "html")
    assert "--panel-w:min(400px, 42vw)" in text
    assert "SQUEEZE_MIN" not in text, "вернулось исключение по ширине окна"
    assert "function panelW(" in text


def test_column_count_ignores_the_card(map_graph):
    """Иначе при открытии карточки колонок станет меньше и панели поедут."""
    text = render(map_graph, "html")
    assert "width + (squeezed() ? panelW() + PANEL_GAP : 0)" in text
    assert "function availWidth(" in text


def test_lines_redrawn_after_panel_opens(map_graph):
    """focusOn рисует линии до появления карточки — без пересчёта
    перекрытые связи остались бы нарисованными под ней."""
    text = render(map_graph, "html")
    assert "function redrawLines(" in text
    assert text.count("redrawLines();") >= 3


def test_header_and_footer_squeeze_with_the_board(map_graph):
    """Сжиматься должна вся страница, а не только карта.

    Иначе чипы-фильтры и кнопка справки остаются во всю ширину
    и уходят под выехавшую карточку.
    """
    text = render(map_graph, "html")
    assert "body.squeezed header,\nbody.squeezed footer{padding-right:calc(var(--panel-w) + 16px)}" in text
    # У шапки отступ на 22px меньше: её содержимое имеет собственные поля,
    # и правый край должен сойтись с картой.
    assert "body.squeezed #board{padding-right:calc(var(--panel-w) + 38px)}" in text


def test_selection_is_click_only(map_graph):
    """Связи показываются по клику и только по нему.

    По наведению карта мигала на каждой плашке под курсором: гашение
    остальных — это класс на body, то есть пересчёт стиля всех 3276 плашек,
    плюс перестроение линий. Искать объект глазами в такой ряби невозможно.

    Заодно клик обязан быть ровно один: при слиянии правок обработчиков
    оказалось два, они срабатывали оба и выбор тут же снимался повторным pin().
    """
    text = render(map_graph, "html")
    assert text.count('cols.addEventListener("click"') == 1
    assert 'cols.addEventListener("mouseover"' not in text, "подсветка вернулась на наведение"
    assert 'cols.addEventListener("mouseenter"' not in text
    # Обратная связь на наведении остаётся, но чисто на CSS и только у плашки.
    assert ".node:hover{border-color:var(--ink3)}" in text


def test_filter_tables_declared_outside_build_block(map_graph):
    """Построение обёрнуто в блок ради сборки мусора, но таблицы
    принадлежности читает фильтрация всё время работы страницы."""
    text = render(map_graph, "html")
    decl = text.index("let grpEls = []")
    probe = text.index('const probe = document.createElement("div")')
    build = text.index("probe.innerHTML = html.join")
    assert decl < probe < build, "объявления снова уехали внутрь блока построения"
