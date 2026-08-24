"""mdviz — визуализатор конфигурации 1С по XML-выгрузке.

Читает выгрузку DumpConfigToFiles, строит граф связей объектов метаданных
и рендерит его в Mermaid / DOT / JSON. Модули (BSL) не парсит.
"""

from __future__ import annotations

__version__ = "0.1.0"

from .model import Edge, Graph, Node

__all__ = ["Graph", "Node", "Edge", "__version__"]
