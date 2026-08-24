"""Сборка графа и резолв ссылок."""

from __future__ import annotations

from mdviz.model import Graph, UNKNOWN_KIND


def test_documents_and_registers_become_nodes(graph: Graph):
    keys = {n.key for n in graph.nodes}
    assert "Document.ПоступлениеТоваров" in keys
    assert "AccumulationRegister.ТоварыНаСкладах" in keys
    # Справочники в выборку v0.1 не входят.
    assert "Catalog.Контрагенты" not in keys


def test_movement_edges(graph: Graph):
    src = graph.get("Document.ПоступлениеТоваров")
    dst = graph.get("AccumulationRegister.ТоварыНаСкладах")
    assert any(
        e.src == src.id and e.dst == dst.id and e.kind == "movement" for e in graph.edges
    )


def test_missing_target_becomes_stub(graph: Graph):
    stub = graph.get(f"{UNKNOWN_KIND}.НетВВыгрузке")
    assert stub is not None
    assert stub.kind == UNKNOWN_KIND


def test_node_ids_are_surrogate_and_unique(graph: Graph):
    ids = [n.id for n in graph.nodes]
    assert len(ids) == len(set(ids))
    assert all(i.startswith("N") and i[1:].isdigit() for i in ids)


def test_key_includes_kind():
    # Справочник.Организации и Документ.Организации — разные узлы (ТЗ §8.4).
    graph = Graph()
    a = graph.add_node("Catalog", "Организации")
    b = graph.add_node("Document", "Организации")
    assert a.id != b.id


def test_roundtrip_json(graph: Graph):
    restored = Graph.from_dict(graph.to_dict())
    assert len(restored.nodes) == len(graph.nodes)
    assert len(restored.edges) == len(graph.edges)
    assert restored.get("Document.ПоступлениеТоваров") is not None


def test_excluded_kind_is_not_a_broken_link(dump_root, capsys):
    """--kinds исключает регистры сведений — это выбор пользователя.

    Ссылка на исключённый тип не должна давать ни заглушку, ни предупреждение,
    иначе на УТ11 стderr тонет в сотнях сообщений.
    """
    from mdviz.errors import reset_warnings
    from mdviz.resolver import build_graph

    reset_warnings()
    capsys.readouterr()
    graph = build_graph(dump_root, ("Documents", "AccumulationRegisters"))
    err = capsys.readouterr().err

    assert "ЦеныНоменклатуры" not in err
    assert not any(n.kind == UNKNOWN_KIND and "Цены" in n.name for n in graph.nodes)
    assert graph.meta["skipped_edges"] > 0
    # А вот регистр, которого правда нет в выгрузке, по-прежнему заглушка.
    assert graph.get(f"{UNKNOWN_KIND}.НетВВыгрузке") is not None
