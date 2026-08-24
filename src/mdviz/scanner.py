"""Обход выгрузки (ТЗ §5, Ф-1).

Читаем только `<Тип>/<Имя>.xml` — файлы второго уровня. В папки объектов
(`Documents/ПоступлениеТоваров/`) не заходим: там 90% файлов выгрузки ERP
и ничего нужного для схемы.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from .errors import DumpNotFoundError, UnsupportedDumpFormatError, warn
from .kinds import DIR_TO_KIND


@dataclass(slots=True)
class MetaFile:
    """Файл метаданных второго уровня."""

    path: Path
    kind: str
    #: Путь относительно корня выгрузки — попадает в Node.file.
    rel: str


def check_dump_root(root: Path) -> None:
    """Убедиться, что это выгрузка DumpConfigToFiles, а не EDT (ТЗ §8.3)."""
    if not root.exists():
        raise DumpNotFoundError(f"путь не существует: {root}")
    if not root.is_dir():
        raise DumpNotFoundError(f"путь не является каталогом: {root}")

    if (root / "DT-INF").exists() or (root / "src" / "Configuration.mdo").exists():
        raise UnsupportedDumpFormatError(
            "похоже на проект EDT (.mdo / DT-INF). В v0.1 поддерживается только "
            "выгрузка конфигуратора (DumpConfigToFiles)."
        )
    if any(root.glob("*.mdo")) or any(root.glob("*/*.mdo")):
        raise UnsupportedDumpFormatError(
            "в каталоге найдены файлы .mdo (формат EDT). В v0.1 поддерживается "
            "только выгрузка конфигуратора (DumpConfigToFiles)."
        )

    if not (root / "Configuration.xml").exists():
        warn(
            f"в корне нет Configuration.xml — {root} может не быть выгрузкой "
            "конфигурации; продолжаю по найденным папкам типов"
        )


def scan(root: Path, dirs: tuple[str, ...]) -> Iterator[MetaFile]:
    """Отдать файлы метаданных из указанных папок типов.

    Отсутствие папки типа — норма (в конфигурации может не быть, например,
    регистров расчёта), не ошибка.
    """
    for dir_name in dirs:
        kind = DIR_TO_KIND[dir_name]
        type_dir = root / dir_name
        if not type_dir.is_dir():
            continue
        try:
            entries = sorted(os.scandir(type_dir), key=lambda e: e.name)
        except OSError as exc:
            warn(f"не удалось прочитать каталог {dir_name}: {exc}")
            continue
        for entry in entries:
            # Папки объектов пропускаем не рекурсивно, а целиком.
            if not entry.is_file():
                continue
            if not entry.name.endswith(".xml"):
                continue
            yield MetaFile(
                path=Path(entry.path),
                kind=kind,
                rel=f"{dir_name}/{entry.name}",
            )


def scan_flat(root: Path, dir_name: str, kind: str) -> Iterator[MetaFile]:
    """Рекурсивный обход одной папки типа.

    Нужен подсистемам: вложенные лежат в Subsystems/Родитель/Subsystems/Дочерняя.xml,
    то есть глубже второго уровня. Для остальных типов рекурсия запрещена —
    там внутри папок объектов десятки тысяч файлов форм и модулей.
    """
    type_dir = root / dir_name
    if not type_dir.is_dir():
        return
    for path in sorted(type_dir.rglob("*.xml")):
        # Ext/CommandInterface.xml, Ext/Help.xml — не метаданные объекта.
        if "Ext" in path.parts:
            continue
        yield MetaFile(
            path=path, kind=kind, rel=str(path.relative_to(root)).replace("\\", "/")
        )
