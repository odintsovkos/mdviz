"""Mermaid flowchart LR (ТЗ §5, Ф-5; §6).

Стиль узла зависит от вида: документ [..], регистр ([..]), справочник [(..)].
Кириллица только в подписи и только в кавычках, id — суррогатные.
"""

from __future__ import annotations

from ..kinds import REGISTER_KINDS
from ..model import Graph, Node, UNKNOWN_KIND

#: Порог читаемости схемы (ТЗ §6): выше — Mermaid разваливается.
NODE_LIMIT = 150

#: Жёсткий лимит рендерера: mermaid.live отказывается рисовать больше.
#: Поднимается только через mermaid.initialize({maxEdges}), из самой
#: диаграммы недоступен — это secure config. Значит, лечится фильтрами.
EDGE_LIMIT = 500

_SHAPES = {
    "Document": ("[", "]"),
    "Catalog": ("[(", ")]"),
    "EventSubscription": (">", "]"),
    "ScheduledJob": ("{{", "}}"),
    "ExchangePlan": ("[/", "/]"),
    UNKNOWN_KIND: ("((", "))"),
}
_REGISTER_SHAPE = ("([", "])")

_ARROWS = {
    "movement": "-->",
    "ref": "-.->",
    "subscription": "==>",
    "job": "-.->",
    "exchange": "-->",
}

_EDGE_LABELS = {
    "movement": "движения",
    "ref": "",
    "subscription": "подписка",
    "job": "задание",
    "exchange": "обмен",
}


def render(graph: Graph, *, subgraphs: bool = False, edge_labels: bool = False) -> str:
    lines = ["flowchart LR"]

    if subgraphs:
        lines.extend(_grouped_nodes(graph))
    else:
        lines.extend(f"    {_node_line(n)}" for n in graph.nodes)

    if graph.nodes and graph.edges:
        lines.append("")
    for edge in graph.edges:
        arrow = _ARROWS.get(edge.kind, "-->")
        label = _EDGE_LABELS.get(edge.kind, "") if edge_labels else ""
        if label:
            lines.append(f"    {edge.src} {arrow}|{label}| {edge.dst}")
        else:
            lines.append(f"    {edge.src} {arrow} {edge.dst}")

    return "\n".join(lines) + "\n"


def _grouped_nodes(graph: Graph) -> list[str]:
    """Группировка по видам через subgraph (ТЗ §6, опционально флагом)."""
    lines: list[str] = []
    by_kind: dict[str, list[Node]] = {}
    for node in graph.nodes:
        by_kind.setdefault(node.kind, []).append(node)
    for index, (kind, nodes) in enumerate(by_kind.items(), start=1):
        lines.append(f'    subgraph SG{index}["{escape(kind)}"]')
        lines.extend(f"        {_node_line(n)}" for n in nodes)
        lines.append("    end")
    return lines


def _node_line(node: Node) -> str:
    open_br, close_br = shape(node.kind)
    return f'{node.id}{open_br}"{escape(node.label)}"{close_br}'


def shape(kind: str) -> tuple[str, str]:
    if kind in REGISTER_KINDS:
        return _REGISTER_SHAPE
    return _SHAPES.get(kind, ("[", "]"))


def escape(value: str) -> str:
    """Кавычки в синониме ломают подпись (ТЗ §4); угловые скобки — разметку."""
    return (
        value.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
