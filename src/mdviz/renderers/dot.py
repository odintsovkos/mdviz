"""Graphviz DOT. В отличие от Mermaid держит тысячи узлов."""

from __future__ import annotations

from ..kinds import REGISTER_KINDS
from ..model import Graph, UNKNOWN_KIND

_SHAPES = {
    "Document": "box",
    "Catalog": "cylinder",
    "EventSubscription": "cds",
    "ScheduledJob": "hexagon",
    "ExchangePlan": "parallelogram",
    UNKNOWN_KIND: "ellipse",
}
_REGISTER_SHAPE = "box3d"

_STYLES = {
    "movement": "solid",
    "ref": "dashed",
    "subscription": "bold",
    "job": "dotted",
    "exchange": "solid",
}


def render(graph: Graph, **_options) -> str:
    lines = [
        "digraph mdviz {",
        "    rankdir=LR;",
        '    node [fontname="Segoe UI", style=filled, fillcolor=white];',
        '    edge [fontname="Segoe UI"];',
    ]
    for node in graph.nodes:
        shape = _REGISTER_SHAPE if node.kind in REGISTER_KINDS else _SHAPES.get(node.kind, "box")
        lines.append(f'    {node.id} [label="{escape(node.label)}", shape={shape}];')
    if graph.edges:
        lines.append("")
    for edge in graph.edges:
        style = _STYLES.get(edge.kind, "solid")
        lines.append(f"    {edge.src} -> {edge.dst} [style={style}];")
    lines.append("}")
    return "\n".join(lines) + "\n"


def escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')
