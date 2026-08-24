"""CLI end-to-end."""

from __future__ import annotations

from pathlib import Path

from mdviz.cli import main


def test_writes_mermaid_and_json(dump_root: Path, tmp_path: Path):
    out = tmp_path / "schema.mmd"
    model = tmp_path / "graph.json"

    code = main([str(dump_root), "--out", str(out), "--json", str(model), "--quiet"])

    assert code == 0
    assert out.read_text(encoding="utf-8").startswith("flowchart LR")
    assert model.exists()


def test_bad_root_exits_with_code_2(tmp_path: Path, capsys):
    code = main([str(tmp_path / "нет-такого"), "--quiet"])
    assert code == 2
    assert "ошибка" in capsys.readouterr().err


def test_unknown_kind_exits_with_code_2(dump_root: Path, capsys):
    code = main([str(dump_root), "--kinds", "Абракадабра", "--quiet"])
    assert code == 2
    assert "неизвестный тип" in capsys.readouterr().err


def test_warns_about_edge_limit(dump_root: Path, tmp_path: Path, capsys):
    """Рёбра, а не узлы, роняют mermaid.live с 'Edge limit exceeded'."""
    main([str(dump_root), "--out", str(tmp_path / "s.mmd"), "--edge-limit", "2", "--quiet"])
    err = capsys.readouterr().err
    assert "Edge limit exceeded" in err
    assert "--format dot" in err


def test_no_size_warning_when_fits(dump_root: Path, tmp_path: Path, capsys):
    main([str(dump_root), "--out", str(tmp_path / "s.mmd"), "--quiet"])
    err = capsys.readouterr().err
    assert "Edge limit" not in err
    assert "порог" not in err
