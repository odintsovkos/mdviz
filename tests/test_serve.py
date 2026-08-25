"""Запуск: кеш карты рядом с выгрузкой, определение изменений, HTTP-слой."""

from __future__ import annotations

import json
import shutil
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from mdviz import cache, serve
from mdviz.kinds import MAP_DIRS


@pytest.fixture
def dump(tmp_path: Path, dump_root: Path) -> Path:
    """Копия выгрузки во временной папке: сборка пишет в неё артефакты."""
    target = tmp_path / "dump"
    shutil.copytree(dump_root, target)
    return target


# --------------------------- кеш ---------------------------

def test_hash_is_stable_between_calls(dump: Path):
    assert cache.inventory_hash(dump, MAP_DIRS) == cache.inventory_hash(dump, MAP_DIRS)


def test_hash_changes_when_metadata_changes(dump: Path):
    before = cache.inventory_hash(dump, MAP_DIRS)
    doc = dump / "Documents" / "ЗаказКлиента.xml"
    doc.write_text(doc.read_text(encoding="utf-8") + "\n<!-- правка -->", encoding="utf-8")
    assert cache.inventory_hash(dump, MAP_DIRS) != before


def test_hash_ignores_files_outside_the_map(dump: Path):
    """Модули и формы на карту не влияют — трогать их не повод пересобирать."""
    before = cache.inventory_hash(dump, MAP_DIRS)
    junk = dump / "Documents" / "ПоступлениеТоваров" / "Ext" / "ObjectModule.bsl"
    junk.write_text("// правка кода", encoding="utf-8")
    assert cache.inventory_hash(dump, MAP_DIRS) == before


def test_hash_changes_with_tool_version(dump: Path, monkeypatch):
    """Обновили mdviz — карта старого формата больше не годится."""
    before = cache.inventory_hash(dump, MAP_DIRS)
    monkeypatch.setattr(cache, "__version__", "9.9.9")
    assert cache.inventory_hash(dump, MAP_DIRS) != before


def test_is_fresh_requires_both_manifest_and_map(dump: Path):
    digest = cache.inventory_hash(dump, MAP_DIRS)
    cache.write_manifest(dump, digest, 10, 20, 3)
    # Манифест есть, карты нет — свежей считать нельзя.
    assert cache.is_fresh(dump, MAP_DIRS)[0] is False

    cache.map_path(dump).write_text("<html></html>", encoding="utf-8")
    assert cache.is_fresh(dump, MAP_DIRS)[0] is True


def test_broken_manifest_is_not_fatal(dump: Path):
    cache.manifest_path(dump).write_text("{не json", encoding="utf-8")
    assert cache.read_manifest(dump) is None
    assert cache.is_fresh(dump, MAP_DIRS)[0] is False


# --------------------------- сборка ---------------------------

def test_build_writes_map_and_manifest(dump: Path):
    serve.build(dump)
    job = serve.read_job()

    assert job["phase"] == "ready"
    assert job["cached"] is False
    assert cache.map_path(dump).is_file()
    manifest = cache.read_manifest(dump)
    assert manifest.nodes == job["stats"]["nodes"] > 0
    assert manifest.hash == cache.inventory_hash(dump, MAP_DIRS)


def test_second_build_uses_cache(dump: Path):
    serve.build(dump)
    stamp = cache.map_path(dump).stat().st_mtime_ns

    serve.build(dump)
    job = serve.read_job()
    assert job["cached"] is True
    assert cache.map_path(dump).stat().st_mtime_ns == stamp, "карту переписали зря"


def test_force_rebuilds_even_when_fresh(dump: Path):
    serve.build(dump)
    serve.build(dump, force=True)
    assert serve.read_job()["cached"] is False


def test_changed_dump_triggers_rebuild(dump: Path):
    serve.build(dump)
    doc = dump / "Documents" / "ЗаказКлиента.xml"
    doc.write_text(doc.read_text(encoding="utf-8") + "\n<!-- правка -->", encoding="utf-8")

    serve.build(dump)
    assert serve.read_job()["cached"] is False


def test_progress_is_monotonic_and_complete(dump: Path):
    seen: list[tuple[str, float]] = []
    from mdviz.resolver import build_graph

    build_graph(dump, MAP_DIRS, subsystems=True,
                progress=lambda text, done: seen.append((text, done)))

    assert seen, "прогресс не сообщался"
    values = [done for _, done in seen]
    assert values == sorted(values), "прогресс шёл назад"
    assert 0 < values[0] <= values[-1] <= 1


def test_build_reports_error_instead_of_crashing(tmp_path: Path):
    serve.build(tmp_path / "нет-такой-папки")
    job = serve.read_job()
    assert job["phase"] == "error"
    assert job["error"]


# --------------------------- HTTP ---------------------------

@pytest.fixture
def server():
    httpd = ThreadingHTTPServer((serve.HOST, serve.free_port()), serve.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://{serve.HOST}:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def post(base: str, path: str, data: dict) -> dict:
    req = urllib.request.Request(
        base + path, data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
    )
    return json.load(urllib.request.urlopen(req))


def test_launcher_page_served(server: str):
    body = urllib.request.urlopen(server + "/").read().decode("utf-8")
    assert "Карта объектов 1С" in body
    assert 'id="path"' in body and 'id="prog"' in body


def test_empty_path_rejected(server: str):
    assert "error" in post(server, "/build", {"path": "   "})


def test_missing_folder_rejected(server: str):
    assert "Папка не найдена" in post(server, "/build", {"path": "Q:/нет"})["error"]


def test_build_and_serve_map(server: str, dump: Path):
    assert post(server, "/build", {"path": str(dump)}) == {"ok": True}

    deadline = time.time() + 30
    while time.time() < deadline:
        status = json.load(urllib.request.urlopen(server + "/status"))
        if status["phase"] in ("ready", "error"):
            break
        time.sleep(0.05)

    assert status["phase"] == "ready", status.get("error")
    body = urllib.request.urlopen(server + "/map").read().decode("utf-8")
    assert body.startswith("<!doctype html>")
    assert "flex" in body    # это карта, а не страница запуска


def test_quit_endpoint_is_gone(server: str):
    """Эндпоинт остановки сервера никто не вызывал, а POST принимал от кого
    угодно: любая открытая в браузере страница могла погасить сервер."""
    req = urllib.request.Request(server + "/quit", data=b"{}", method="POST")
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req)
    assert exc.value.code == 404


def test_foreign_folder_does_not_get_a_map(tmp_path: Path):
    """Указали не ту папку — должна быть ошибка, а не «Готово: 0 объектов».

    Раньше утилита молча клала mdviz-map.html в произвольную папку
    и рапортовала об успехе.
    """
    (tmp_path / "Просто документы").mkdir()
    serve.build(tmp_path)

    job = serve.read_job()
    assert job["phase"] == "error"
    assert "не выгрузка конфигурации" in job["error"]
    assert not cache.map_path(tmp_path).exists(), "файл карты создан в чужой папке"
    assert not cache.manifest_path(tmp_path).exists()


def test_build_reports_to_console(dump: Path, capsys):
    """Консоль — единственное место, где видно результат, если браузер закрыт."""
    serve.build(dump)
    out = capsys.readouterr().out
    assert "Выгрузка:" in out
    assert "Карта:" in out
    assert str(cache.map_path(dump)) in out


def test_banner_explains_the_window(capsys):
    serve.banner("http://127.0.0.1:1234/")
    out = capsys.readouterr().out
    assert "локальный веб-сервер" in out
    assert "можно закрыть" in out
    assert "mdviz-map.html" in out
