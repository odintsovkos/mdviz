"""Фильтры выборки (ТЗ §5, Ф-6).

Применяются к готовому графу, а не к обходу: так одну и ту же модель можно
перерисовать под разные срезы без повторного чтения выгрузки.
"""

from __future__ import annotations

from fnmatch import fnmatch

from .kinds import DIR_TO_KIND
from .model import Graph, Node


def apply_filters(
    graph: Graph,
    *,
    kinds: tuple[str, ...] | None = None,
    name_mask: str | None = None,
    drop_orphans: bool = False,
) -> Graph:
    """Вернуть новый граф с оставленными узлами и их рёбрами."""
    keep: set[str] = {node.id for node in graph.nodes}

    if kinds:
        allowed = {DIR_TO_KIND.get(k, k) for k in kinds}
        keep &= {n.id for n in graph.nodes if n.kind in allowed}

    if name_mask:
        matched = {n.id for n in graph.nodes if _matches(n, name_mask)}
        # Маска отбирает документы, но регистры-приёмники должны остаться,
        # иначе схема рвётся. Дотягиваем соседей по рёбрам.
        neighbours = {
            (e.dst if e.src in matched else e.src)
            for e in graph.edges
            if e.src in matched or e.dst in matched
        }
        keep &= matched | neighbours

    result = Graph(meta=dict(graph.meta))
    edges = [e for e in graph.edges if e.src in keep and e.dst in keep]

    if drop_orphans:
        linked = {e.src for e in edges} | {e.dst for e in edges}
        keep &= linked
        edges = [e for e in edges if e.src in keep and e.dst in keep]

    for node in graph.nodes:
        if node.id in keep:
            result.nodes.append(node)
            result._by_key[node.key] = node
    result.edges = edges
    return result


def _matches(node: Node, mask: str) -> bool:
    """Маска без спецсимволов работает как подстрока: --filter Поступление."""
    if any(ch in mask for ch in "*?["):
        return fnmatch(node.name, mask) or fnmatch(node.label, mask)
    return mask.lower() in node.name.lower() or mask.lower() in node.label.lower()
