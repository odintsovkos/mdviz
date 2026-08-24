"""Обход выгрузки: только второй уровень, внутрь папок объектов не заходим."""

from __future__ import annotations

from pathlib import Path

import pytest

from mdviz.errors import DumpNotFoundError, UnsupportedDumpFormatError
from mdviz.kinds import DEFAULT_DIRS
from mdviz.scanner import check_dump_root, scan


def test_scan_reads_only_second_level(dump_root: Path):
    files = list(scan(dump_root, DEFAULT_DIRS))
    rels = {f.rel for f in files}

    assert "Documents/ПоступлениеТоваров.xml" in rels
    # Ключевое требование производительности: ни одного файла из папки объекта.
    assert not any("/Ext/" in rel or rel.count("/") > 1 for rel in rels)


def test_scan_skips_missing_type_dir(dump_root: Path):
    # Регистров расчёта в фикстуре нет — это норма, не ошибка.
    files = list(scan(dump_root, ("CalculationRegisters",)))
    assert files == []


def test_missing_root_raises(tmp_path: Path):
    with pytest.raises(DumpNotFoundError):
        check_dump_root(tmp_path / "нет-такого")


def test_edt_project_reports_clearly(tmp_path: Path):
    (tmp_path / "DT-INF").mkdir()
    with pytest.raises(UnsupportedDumpFormatError, match="EDT"):
        check_dump_root(tmp_path)
