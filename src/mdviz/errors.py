"""Ошибки и предупреждения.

Предупреждения — в stderr, работа продолжается (ТЗ §5, Ф-1).
Фатальны только ситуации, когда парсить нечего.
"""

from __future__ import annotations

import sys


class MdvizError(Exception):
    """Базовая ошибка утилиты. CLI ловит её и печатает без стектрейса."""


class DumpNotFoundError(MdvizError):
    """Корень выгрузки не существует или не похож на выгрузку."""


class UnsupportedDumpFormatError(MdvizError):
    """Формат EDT (.mdo / DT-INF) — в v0.1 не поддерживается (ТЗ §8.3)."""


_warn_count = 0


def warn(message: str) -> None:
    global _warn_count
    _warn_count += 1
    print(f"mdviz: предупреждение: {message}", file=sys.stderr)


def warning_count() -> int:
    return _warn_count


def reset_warnings() -> None:
    global _warn_count
    _warn_count = 0
