"""Локальный запуск: выбор выгрузки, прогресс сборки и показ карты.

Весь диалог идёт в браузере — там же, где потом откроется карта, так что
отдельного окна с прогрессом не нужно. Сервер поднимается на 127.0.0.1 и
живёт, пока открыта вкладка.

Собранная карта кладётся рядом с выгрузкой и переиспользуется, пока опись
файлов не изменилась (см. cache.py).
"""

from __future__ import annotations

import json
import socket
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from datetime import datetime
from pathlib import Path

from . import __version__
from .cache import is_fresh, map_path, write_manifest
from .errors import DumpNotFoundError, MdvizError, reset_warnings, warning_count
from .kinds import MAP_DIRS
from .renderers import render
from .resolver import build_graph

HOST = "127.0.0.1"

#: Состояние текущей сборки, читается опросом из браузера.
JOB = {
    "phase": "idle",       # idle | building | ready | error
    "text": "",
    "pct": 0,
    "root": "",
    "error": "",
    "stats": {},
    "cached": False,
}
_lock = threading.Lock()


def set_job(**fields) -> None:
    with _lock:
        JOB.update(fields)


def read_job() -> dict:
    with _lock:
        return dict(JOB)


def say(text: str) -> None:
    """Строка в консоль с отметкой времени.

    Консоль — единственное место, где видно, что происходит, если браузер
    закрыли или страница не открылась.
    """
    print(f"  [{datetime.now():%H:%M:%S}] {text}", flush=True)


def build(root: Path, force: bool = False) -> None:
    """Собрать карту для выгрузки. Выполняется в отдельном потоке."""
    try:
        reset_warnings()
        set_job(phase="building", pct=1, text="Проверка выгрузки",
                root=str(root), error="", cached=False, stats={})

        say(f"Выгрузка: {root}")
        fresh, digest, manifest = is_fresh(root, MAP_DIRS)
        if fresh and not force:
            set_job(
                phase="ready", pct=100, text="Карта уже собрана", cached=True,
                stats={"nodes": manifest.nodes, "edges": manifest.edges,
                       "subsystems": manifest.subsystems,
                       "generated_at": manifest.generated_at},
            )
            say("Выгрузка не менялась — открываю готовую карту")
            say(f"Карта: {map_path(root)}")
            return

        def progress(text: str, done: float) -> None:
            set_job(text=text, pct=max(1, min(99, round(done * 100))))

        graph = build_graph(root, MAP_DIRS, subsystems=True, progress=progress)

        # Пустой граф означает, что папку выбрали не ту: в выгрузке
        # конфигурации объекты есть всегда. Молча положить туда файл карты —
        # худшее, что можно сделать: пользователь получит «Готово» и мусор
        # в случайной папке.
        if not graph.nodes:
            raise DumpNotFoundError(
                f"в папке не найдено ни одного объекта метаданных: {root}. "
                "Похоже, это не выгрузка конфигурации. Нужна папка, в которой "
                "лежат Configuration.xml и каталоги вида Documents, Catalogs."
            )

        say("Разбор завершён, отрисовываю карту")
        set_job(text="Отрисовка карты", pct=95)
        html = render(graph, "html")
        map_path(root).write_text(html, encoding="utf-8")

        subs = len({n.sub for n in graph.nodes})
        write_manifest(root, digest, len(graph.nodes), len(graph.edges), subs)
        set_job(
            phase="ready", pct=100, text="Готово", cached=False,
            stats={"nodes": len(graph.nodes), "edges": len(graph.edges),
                   "subsystems": subs, "warnings": warning_count()},
        )
        say(f"Готово: {len(graph.nodes)} объектов, {len(graph.edges)} связей, "
            f"{subs} подсистем")
        if warning_count():
            say(f"Предупреждений при разборе: {warning_count()} (см. выше)")
        say(f"Карта: {map_path(root)}")
    except MdvizError as exc:
        set_job(phase="error", error=str(exc), text="", pct=0)
        say(f"Ошибка: {exc}")
    except Exception as exc:  # noqa: BLE001 — в браузер лучше текст, чем пустая страница
        set_job(phase="error", error=f"{type(exc).__name__}: {exc}", text="", pct=0)
        say(f"Сбой: {type(exc).__name__}: {exc}")


def pick_folder() -> str:
    """Родной диалог выбора папки. Без tkinter — просто ничего не вернём."""
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        return ""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)   # иначе диалог уедет за окно браузера
    try:
        return filedialog.askdirectory(title="Папка с выгрузкой конфигурации") or ""
    finally:
        root.destroy()


class Handler(BaseHTTPRequestHandler):
    server_version = f"mdviz/{__version__}"

    def log_message(self, *args) -> None:
        pass    # консоль нужна для сообщений запуска, а не для лога запросов

    # --- GET ---
    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            self._html(LAUNCHER)
        elif self.path == "/status":
            self._json(read_job())
        elif self.path == "/map":
            self._serve_map()
        else:
            self.send_error(404)

    def _serve_map(self) -> None:
        job = read_job()
        root = Path(job["root"]) if job["root"] else None
        if root is None or not map_path(root).is_file():
            self.send_error(404, "map not built")
            return
        self._html(map_path(root).read_text(encoding="utf-8"))

    # --- POST ---
    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            payload = {}

        if self.path == "/pick":
            self._json({"path": pick_folder()})
        elif self.path == "/build":
            self._start_build(payload)
        else:
            self.send_error(404)

    def _start_build(self, payload: dict) -> None:
        raw = str(payload.get("path", "")).strip().strip('"')
        if not raw:
            self._json({"error": "Укажите путь к папке выгрузки"})
            return
        root = Path(raw)
        if not root.is_dir():
            self._json({"error": f"Папка не найдена: {root}"})
            return
        if read_job()["phase"] == "building":
            self._json({"error": "Сборка уже идёт"})
            return
        threading.Thread(
            target=build, args=(root, bool(payload.get("force"))), daemon=True
        ).start()
        self._json({"ok": True})

    # --- ответы ---
    def _html(self, text: str) -> None:
        body = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def banner(url: str) -> None:
    """Объяснение при старте.

    Раньше здесь было «Закройте это окно, когда закончите» — из чего
    непонятно ни зачем окно нужно, ни когда «закончите» наступает.
    """
    print(f"""
  mdviz {__version__} — карта объектов конфигурации 1С

  Это окно — локальный веб-сервер. Он нужен, чтобы показать страницу
  выбора папки, ход сборки и саму карту:

      {url}

  Готовая карта сохраняется рядом с выгрузкой файлом mdviz-map.html.
  Она самодостаточна и к серверу не обращается, поэтому:

    * окно можно закрыть, как только карта открылась в браузере —
      вкладка продолжит работать;
    * в следующий раз карту можно открыть двойным кликом по файлу,
      не запуская start.bat. Он нужен, только если выгрузка изменилась
      и карту надо пересобрать.

  Остановить сервер: закройте это окно или нажмите Ctrl+C.
""", flush=True)


def free_port() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        prog="mdviz-serve",
        description="Запуск карты объектов: выбор выгрузки, сборка, показ.",
    )
    parser.add_argument("dump", nargs="?", help="папка выгрузки (можно указать сразу)")
    parser.add_argument("--port", type=int, default=0, help="порт (по умолчанию свободный)")
    parser.add_argument("--no-browser", action="store_true", help="не открывать браузер")
    args = parser.parse_args(argv)

    port = args.port or free_port()
    httpd = ThreadingHTTPServer((HOST, port), Handler)
    url = f"http://{HOST}:{port}/"

    if args.dump:
        # Путь передали сразу — начинаем сборку, не дожидаясь браузера.
        threading.Thread(target=build, args=(Path(args.dump),), daemon=True).start()

    banner(url)
    if not args.no_browser:
        threading.Timer(0.3, webbrowser.open, args=(url,)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


LAUNCHER = r"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>mdviz — карта объектов 1С</title>
<style>
:root{
  --bg:#f6f7f9; --ink:#14181f; --ink2:#5b6472; --ink3:#8b95a3;
  --line:#e3e7ed; --line2:#cfd6e0; --accent:#2f6df6; --usedby:#e2872b;
  --shadow:0 1px 2px rgba(16,24,40,.05),0 4px 14px rgba(16,24,40,.06);
}
*{box-sizing:border-box}
body{
  margin:0;background:var(--bg);color:var(--ink);
  font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;
  display:flex;align-items:center;justify-content:center;min-height:100vh;padding:24px
}
.card{
  background:#fff;border:1px solid var(--line);border-radius:12px;box-shadow:var(--shadow);
  width:100%;max-width:560px;padding:26px 28px 24px
}
h1{margin:0 0 4px;font-size:18px;font-weight:650;letter-spacing:-.01em}
.sub{margin:0 0 20px;color:var(--ink2);font-size:13px}
label{display:block;font-size:12px;font-weight:600;color:var(--ink2);margin-bottom:6px}
.row{display:flex;gap:8px}
input[type=text]{
  flex:1;min-width:0;font:inherit;padding:8px 11px;border:1px solid var(--line2);
  border-radius:8px;outline:none
}
input[type=text]:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(47,109,246,.12)}
button{font:inherit;cursor:pointer;border-radius:8px;border:1px solid var(--line2);background:#fff;padding:8px 13px}
button:hover{border-color:var(--ink3)}
button.primary{background:var(--accent);border-color:var(--accent);color:#fff;font-weight:560}
button.primary:hover{background:#245ad6;border-color:#245ad6}
button[disabled]{opacity:.5;cursor:default}
.opts{margin:12px 0 18px;color:var(--ink2);font-size:12.5px;display:flex;align-items:center;gap:7px}
.actions{display:flex;gap:8px;align-items:center}
.hint{margin-top:14px;color:var(--ink3);font-size:12px;line-height:1.5}
.err{margin-top:14px;color:#b3261e;background:#fdecea;border:1px solid #f6cbc6;border-radius:8px;padding:9px 11px;font-size:12.5px;white-space:pre-wrap}
.recent{margin-top:16px}
.recent h2{font-size:10px;letter-spacing:.07em;text-transform:uppercase;color:var(--ink3);margin:0 0 6px;font-weight:600}
.recent button{
  display:block;width:100%;text-align:left;border:1px solid var(--line);background:#fbfcfd;
  padding:6px 10px;margin-bottom:4px;font-size:12px;color:var(--ink2);
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap
}
/* прогресс */
.prog{display:none}
.prog.on{display:block}
.bar{height:8px;background:#eceff4;border-radius:99px;overflow:hidden;margin:14px 0 9px}
.bar i{display:block;height:100%;width:0;background:var(--accent);border-radius:99px;transition:width .25s}
.pline{display:flex;justify-content:space-between;font-size:12.5px;color:var(--ink2)}
.pline b{color:var(--ink);font-weight:600;font-variant-numeric:tabular-nums}
.form.off{display:none}
</style>
</head>
<body>
<div class="card">
  <h1>Карта объектов 1С</h1>
  <p class="sub">Постройте схему связей метаданных по выгрузке конфигуратора.</p>

  <div class="form" id="form">
    <label for="path">Папка с выгрузкой (<code>DumpConfigToFiles</code>)</label>
    <div class="row">
      <input type="text" id="path" placeholder="C:\dumps\УТ" autocomplete="off" spellcheck="false">
      <button id="pick" title="Выбрать папку">Обзор…</button>
    </div>
    <label class="opts"><input type="checkbox" id="force"> Пересобрать, даже если карта уже есть</label>
    <div class="actions">
      <button class="primary" id="go">Построить карту</button>
      <span id="last"></span>
      <span class="hint" id="cachehint"></span>
    </div>
    <div class="recent" id="recent"></div>
    <p class="hint">Карта и её отпечаток сохраняются в самой папке выгрузки
      (<code>mdviz-map.html</code>). Если выгрузка не менялась, карта откроется сразу.</p>
    <div class="err" id="err" style="display:none"></div>
  </div>

  <div class="prog" id="prog">
    <div class="bar"><i id="fill"></i></div>
    <div class="pline"><span id="stage">Запуск…</span><b id="pct">0%</b></div>
    <p class="hint" id="pinfo"></p>
  </div>
</div>

<script>
const $ = id => document.getElementById(id);
const RECENT_KEY = "mdviz.recent";

function recent() {
  try { return JSON.parse(localStorage.getItem(RECENT_KEY)) || []; } catch { return []; }
}
function remember(p) {
  const list = [p, ...recent().filter(x => x !== p)].slice(0, 5);
  localStorage.setItem(RECENT_KEY, JSON.stringify(list));
}
function paintRecent() {
  const list = recent();
  $("recent").innerHTML = list.length
    ? "<h2>Недавние</h2>" + list.map(p =>
        '<button data-p="' + p.replace(/"/g, "&quot;") + '">' + p + "</button>").join("")
    : "";
  $("recent").querySelectorAll("button").forEach(b => {
    b.onclick = () => { $("path").value = b.dataset.p; start(); };
  });
}
paintRecent();

function fail(msg) {
  $("err").style.display = "block";
  $("err").textContent = msg;
  $("form").classList.remove("off");
  $("prog").classList.remove("on");
  $("go").disabled = false;
}

$("pick").onclick = async () => {
  $("pick").disabled = true;
  try {
    const r = await (await fetch("/pick", { method: "POST" })).json();
    if (r.path) $("path").value = r.path;
    else $("cachehint").textContent = "Диалог недоступен — впишите путь вручную";
  } catch (e) { fail(String(e)); }
  $("pick").disabled = false;
};

async function start() {
  const path = $("path").value.trim();
  if (!path) { fail("Укажите путь к папке выгрузки"); return; }
  $("err").style.display = "none";
  $("go").disabled = true;
  const r = await (await fetch("/build", {
    method: "POST",
    body: JSON.stringify({ path, force: $("force").checked })
  })).json();
  if (r.error) { fail(r.error); return; }
  remember(path);
  $("form").classList.add("off");
  $("prog").classList.add("on");
  poll();
}
$("go").onclick = start;
$("path").addEventListener("keydown", e => { if (e.key === "Enter") start(); });

async function poll() {
  let s;
  try { s = await (await fetch("/status")).json(); }
  catch (e) { fail("Сервер не отвечает: " + e); return; }

  $("fill").style.width = s.pct + "%";
  $("pct").textContent = s.pct + "%";
  if (s.text) $("stage").textContent = s.text;

  if (s.phase === "error") { fail(s.error); return; }
  if (s.phase === "ready") {
    const st = s.stats || {};
    $("stage").textContent = s.cached ? "Карта уже собрана — открываю" : "Готово — открываю";
    $("pinfo").textContent = st.nodes
      ? st.nodes + " объектов, " + st.edges + " связей, " + st.subsystems + " подсистем"
      : "";
    setTimeout(() => { location.href = "/map"; }, 450);
    return;
  }
  setTimeout(poll, 250);
}

// Подхватываем только идущую сборку (путь могли передать аргументом).
// На готовую карту не переключаемся: иначе с этой страницы уже не выбрать
// другую выгрузку — она бы всегда бросала на прошлый результат.
fetch("/status").then(r => r.json()).then(s => {
  if (s.phase === "building") {
    $("form").classList.add("off");
    $("prog").classList.add("on");
    poll();
  } else if (s.phase === "ready" && s.root) {
    $("path").value = s.root;
    const b = document.createElement("button");
    b.textContent = "Открыть последнюю карту";
    b.onclick = () => { location.href = "/map"; };
    $("last").appendChild(b);
  }
});
</script>
</body>
</html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
