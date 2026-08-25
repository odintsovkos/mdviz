"""Рендеры: синтаксис Mermaid, экранирование, формы узлов."""

from __future__ import annotations

from mdviz.model import Graph
from mdviz.renderers import render
from mdviz.renderers.mermaid import escape


def test_mermaid_header_and_shapes(graph: Graph):
    text = render(graph, "mermaid")
    lines = text.splitlines()

    assert lines[0] == "flowchart LR"
    doc = graph.get("Document.ПоступлениеТоваров")
    reg = graph.get("AccumulationRegister.ТоварыНаСкладах")
    assert f'{doc.id}["Поступление товаров"]' in text
    assert f'{reg.id}(["Товары на складах"])' in text
    assert f"{doc.id} --> {reg.id}" in text


def test_cyrillic_only_in_labels(graph: Graph):
    for line in render(graph, "mermaid").splitlines():
        outside = line.split('"')[0]
        assert all(ord(ch) < 128 for ch in outside), line


def test_quotes_are_escaped(graph: Graph):
    # В фикстуре синоним содержит кавычки: Реализация товаров "розница".
    text = render(graph, "mermaid")
    assert "&quot;розница&quot;" in text
    assert '"Реализация товаров "розница""' not in text


def test_escape_handles_markup():
    assert escape('<a & "b">') == "&lt;a &amp; &quot;b&quot;&gt;"


def test_subgraphs_flag(graph: Graph):
    text = render(graph, "mermaid", subgraphs=True)
    assert "subgraph SG1" in text
    assert text.count("    end") >= 1


def test_dot_is_wellformed(graph: Graph):
    text = render(graph, "dot")
    assert text.startswith("digraph mdviz {")
    assert text.rstrip().endswith("}")
    assert text.count("->") == len(graph.edges)


def test_json_render(graph: Graph):
    import json

    data = json.loads(render(graph, "json"))
    assert data["meta"]["configuration"] == "ДемоКонфигурация"
    assert len(data["nodes"]) == len(graph.nodes)


def test_html_is_self_contained(graph: Graph):
    """Файл должен открываться офлайн: ни CDN, ни внешних ресурсов."""
    import re

    text = render(graph, "html")
    urls = re.findall(r'https?://[^"\'\s]+', text)
    # Единственный допустимый URL — пространство имён SVG, оно не загружается.
    assert set(urls) <= {"http://www.w3.org/2000/svg"}
    assert "<script" in text and "src=" not in text
    assert "<link" not in text


def test_html_embeds_all_nodes_and_edges(graph: Graph):
    import json
    import re

    text = render(graph, "html")
    payload = re.search(
        r'<script type="application/json" id="data">(.*?)</script>', text, re.S
    )
    data = json.loads(payload.group(1).replace(r"<\/", "</"))
    assert len(data["nodes"]) == len(graph.nodes)
    # Рёбра — двумя плоскими списками пар: ссылки и движения.
    assert len(data["ref"]) + len(data["mov"]) == 2 * len(graph.edges)


def test_html_escapes_closing_script_tag():
    """Строка </script> в данных закрыла бы тег раньше времени."""
    g = Graph()
    g.add_node("Document", "Хитрый", title="</script><img onerror=1>")
    text = render(g, "html")
    payload = text.split('id="data">')[1].split("</script>")[0]
    assert r"<\/script>" in payload


def test_html_title_from_configuration(graph: Graph):
    assert "<title>ДемоКонфигурация</title>" in render(graph, "html")
