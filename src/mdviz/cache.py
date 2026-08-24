"""Кеш карты рядом с выгрузкой и определение её изменений.

Карта и манифест лежат в самой папке выгрузки: перенесли выгрузку — карта
поехала с ней, чистить отдельный кеш не нужно.

Хешируется не содержимое файлов, а их опись: путь, размер и время изменения.
Прочитать 3255 файлов ради одной лишь проверки — это те же секунды, что и
полная сборка, тогда как `stat` по ним занимает доли секунды. Цена решения:
повторная выгрузка конфигуратором переписывает файлы целиком, поэтому карта
пересоберётся, даже если метаданные не менялись.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .kinds import DIR_TO_KIND

#: Имена артефактов в папке выгрузки.
MAP_NAME = "mdviz-map.html"
MANIFEST_NAME = "mdviz-map.json"

#: Папки, которые участвуют в сборке карты и, значит, в хеше.
EXTRA_DIRS = ("DefinedTypes", "Subsystems")


@dataclass(slots=True)
class Manifest:
    hash: str
    version: str
    generated_at: str
    nodes: int = 0
    edges: int = 0
    subsystems: int = 0

    def to_dict(self) -> dict:
        return {
            "hash": self.hash,
            "version": self.version,
            "generated_at": self.generated_at,
            "nodes": self.nodes,
            "edges": self.edges,
            "subsystems": self.subsystems,
        }


def map_path(root: Path) -> Path:
    return root / MAP_NAME


def manifest_path(root: Path) -> Path:
    return root / MANIFEST_NAME


def inventory_hash(root: Path, dirs: tuple[str, ...]) -> str:
    """Отпечаток выгрузки по описи файлов, влияющих на карту.

    В хеш входит версия mdviz и список папок: обновили утилиту или сменили
    охват — карта обязана пересобраться, даже если выгрузка та же.
    """
    h = hashlib.sha256()
    h.update(f"mdviz {__version__}\n".encode())
    h.update((",".join(sorted(dirs)) + "\n").encode())

    for name in sorted(set(dirs) | set(EXTRA_DIRS)):
        folder = root / name
        if not folder.is_dir():
            continue
        # Подсистемы вложенные, остальные типы — только второй уровень.
        paths = folder.rglob("*.xml") if name == "Subsystems" else folder.glob("*.xml")
        for path in sorted(paths):
            _feed(h, path, root)

    config = root / "Configuration.xml"
    if config.is_file():
        _feed(h, config, root)

    return h.hexdigest()


def _feed(h, path: Path, root: Path) -> None:
    try:
        st = path.stat()
    except OSError:
        return
    rel = path.relative_to(root).as_posix()
    h.update(f"{rel}|{st.st_size}|{st.st_mtime_ns}\n".encode())


def read_manifest(root: Path) -> Manifest | None:
    path = manifest_path(root)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return Manifest(
            hash=data["hash"],
            version=data.get("version", ""),
            generated_at=data.get("generated_at", ""),
            nodes=data.get("nodes", 0),
            edges=data.get("edges", 0),
            subsystems=data.get("subsystems", 0),
        )
    except (OSError, ValueError, KeyError):
        # Битый манифест — не повод падать, просто пересоберём карту.
        return None


def write_manifest(root: Path, digest: str, nodes: int, edges: int, subs: int) -> Manifest:
    manifest = Manifest(
        hash=digest,
        version=__version__,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        nodes=nodes,
        edges=edges,
        subsystems=subs,
    )
    manifest_path(root).write_text(
        json.dumps(manifest.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def is_fresh(root: Path, dirs: tuple[str, ...]) -> tuple[bool, str, Manifest | None]:
    """Готова ли карта. Возвращает (готова, актуальный хеш, манифест)."""
    digest = inventory_hash(root, dirs)
    manifest = read_manifest(root)
    fresh = (
        manifest is not None
        and manifest.hash == digest
        and map_path(root).is_file()
    )
    return fresh, digest, manifest
