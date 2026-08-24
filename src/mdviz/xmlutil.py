"""Утилиты для развесистых пространств имён выгрузки (ТЗ §3).

Namespace'ы (MDClasses, xcf/readable, data/core, current-config) руками не
прописываем: ищем узлы по локальному имени. Отсутствие узла — норма, а не
падение (ТЗ §8.1).
"""

from __future__ import annotations

from xml.etree.ElementTree import Element
from typing import Iterator


def local(tag: str) -> str:
    """'{ns}Name' -> 'Name'."""
    return tag.rpartition("}")[2]


def find(parent: Element | None, name: str) -> Element | None:
    """Первый прямой потомок с локальным именем name."""
    if parent is None:
        return None
    for child in parent:
        if local(child.tag) == name:
            return child
    return None


def find_all(parent: Element | None, name: str) -> Iterator[Element]:
    """Все прямые потомки с локальным именем name."""
    if parent is None:
        return
    for child in parent:
        if local(child.tag) == name:
            yield child


def find_path(parent: Element | None, *names: str) -> Element | None:
    """find по цепочке: find_path(root, 'Properties', 'Name')."""
    node = parent
    for name in names:
        node = find(node, name)
        if node is None:
            return None
    return node


def text(node: Element | None) -> str:
    if node is None or node.text is None:
        return ""
    return node.text.strip()


def strip_prefix(value: str) -> str:
    """'cfg:CatalogRef.Контрагенты' -> 'CatalogRef.Контрагенты' (ТЗ §3)."""
    return value.rpartition(":")[2].strip()
