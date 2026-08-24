from __future__ import annotations

from pathlib import Path

import pytest

from mdviz.errors import reset_warnings
from mdviz.kinds import DEFAULT_DIRS
from mdviz.resolver import build_graph

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def dump_root() -> Path:
    return FIXTURES / "sample_dump"


@pytest.fixture
def graph(dump_root: Path):
    reset_warnings()
    return build_graph(dump_root, DEFAULT_DIRS)
