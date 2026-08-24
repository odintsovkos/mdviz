"""Сериализация модели в graph.json (ТЗ §5, Ф-4).

Тот же формат читается обратно через Graph.from_dict — можно перерисовать
схему, не перечитывая выгрузку.
"""

from __future__ import annotations

from ..model import Graph


def render(graph: Graph, *, indent: int = 2, **_options) -> str:
    return graph.to_json(indent=indent) + "\n"
