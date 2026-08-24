"""Рендеры модели. Каждый: Graph -> str, без обратных зависимостей на парсер."""

from __future__ import annotations

from typing import Callable

from ..model import Graph
from . import dot, html, json_out, mermaid

Renderer = Callable[..., str]

RENDERERS: dict[str, Renderer] = {
    "mermaid": mermaid.render,
    "dot": dot.render,
    "json": json_out.render,
    "html": html.render,
}

FORMATS = tuple(RENDERERS)

#: Расширение по умолчанию для --out.
EXTENSIONS = {"mermaid": ".mmd", "dot": ".dot", "json": ".json", "html": ".html"}


def render(graph: Graph, fmt: str, **options) -> str:
    try:
        renderer = RENDERERS[fmt]
    except KeyError:
        raise ValueError(f"неизвестный формат: {fmt}") from None
    return renderer(graph, **options)
