"""Промежуточная модель графа (ТЗ §4).

Парсер не рисует: он собирает Graph, рендер — отдельный слой.
Тот же граф уходит в Mermaid, DOT или JSON без переписывания парсера.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Iterator, Literal

EdgeKind = Literal["movement", "ref", "subscription", "job", "exchange"]

#: Вид узла для неразрезолвленной ссылки (ТЗ §5, Ф-3).
UNKNOWN_KIND = "?"


@dataclass(slots=True)
class Node:
    """Объект метаданных.

    id — суррогатный (N1, N2, ...): кириллица в идентификаторах Mermaid
    ведёт себя непредсказуемо, она живёт только в подписи.
    key — 'Тип.Имя' (ТЗ §8.4): имена уникальны только внутри типа.
    """

    id: str
    kind: str
    name: str
    title: str = ""
    file: str = ""
    comment: str = ""
    #: Имя подсистемы верхнего уровня. Пустое — объект вне подсистем.
    sub: str = ""

    @property
    def key(self) -> str:
        return f"{self.kind}.{self.name}"

    @property
    def label(self) -> str:
        """Подпись для рендера: синоним, фолбэк на имя (ТЗ §8.2)."""
        return self.title or self.name


@dataclass(slots=True)
class Edge:
    src: str
    dst: str
    kind: EdgeKind = "movement"


@dataclass(slots=True)
class RawRef:
    """Сырая ссылка до резолва: 'AccumulationRegister.ТоварыНаСкладах'."""

    src_key: str
    target: str
    kind: EdgeKind = "movement"


@dataclass(slots=True)
class Graph:
    nodes: list[Node] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    _by_key: dict[str, Node] = field(default_factory=dict, repr=False)
    _seq: int = field(default=0, repr=False)

    def add_node(
        self, kind: str, name: str, title: str = "", file: str = "",
        comment: str = "",
    ) -> Node:
        """Добавить узел или вернуть существующий по ключу 'Тип.Имя'."""
        key = f"{kind}.{name}"
        existing = self._by_key.get(key)
        if existing is not None:
            # Заглушка, для которой нашёлся настоящий файл, — дозаполняем.
            if existing.kind == UNKNOWN_KIND and kind != UNKNOWN_KIND:
                existing.kind, existing.title, existing.file = kind, title, file
            return existing
        self._seq += 1
        node = Node(
            id=f"N{self._seq}", kind=kind, name=name, title=title, file=file,
            comment=comment,
        )
        self.nodes.append(node)
        self._by_key[key] = node
        return node

    def get(self, key: str) -> Node | None:
        return self._by_key.get(key)

    def add_edge(self, src: str, dst: str, kind: EdgeKind = "movement") -> Edge:
        edge = Edge(src=src, dst=dst, kind=kind)
        self.edges.append(edge)
        return edge

    def degree(self) -> dict[str, int]:
        """Число инцидентных рёбер по id узла — для --no-orphans."""
        counts = {node.id: 0 for node in self.nodes}
        for edge in self.edges:
            if edge.src in counts:
                counts[edge.src] += 1
            if edge.dst in counts:
                counts[edge.dst] += 1
        return counts

    def stamp(self, root: str) -> None:
        self.meta["root"] = root
        self.meta["parsed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def to_dict(self) -> dict:
        return {
            "nodes": [asdict(n) for n in self.nodes],
            "edges": [asdict(e) for e in self.edges],
            "meta": self.meta,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)

    @classmethod
    def from_dict(cls, data: dict) -> "Graph":
        graph = cls(meta=data.get("meta", {}))
        for raw in data.get("nodes", []):
            node = Node(**raw)
            graph.nodes.append(node)
            graph._by_key[node.key] = node
            graph._seq = max(graph._seq, int(node.id.lstrip("N") or 0))
        for raw in data.get("edges", []):
            graph.edges.append(Edge(**raw))
        return graph

    def __iter__(self) -> Iterator[Node]:
        return iter(self.nodes)
