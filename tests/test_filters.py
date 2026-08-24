"""Фильтры выборки."""

from __future__ import annotations

from mdviz.filters import apply_filters
from mdviz.model import Graph


def test_filter_by_mask_keeps_neighbours(graph: Graph):
    result = apply_filters(graph, name_mask="Поступление*")
    names = {n.name for n in result.nodes}

    assert "ПоступлениеТоваров" in names
    assert "РеализацияТоваров" not in names
    # Регистры-приёмники остаются, иначе схема рвётся.
    assert "ТоварыНаСкладах" in names


def test_no_orphans_drops_unlinked(graph: Graph):
    assert any(n.name == "УстановкаЦен" for n in graph.nodes)
    result = apply_filters(graph, drop_orphans=True)
    assert not any(n.name == "УстановкаЦен" for n in result.nodes)


def test_filter_by_kind(graph: Graph):
    result = apply_filters(graph, kinds=("Documents",))
    assert {n.kind for n in result.nodes} == {"Document"}
    assert result.edges == []
