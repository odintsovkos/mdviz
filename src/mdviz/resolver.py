"""Сборка графа: файлы -> узлы -> рёбра (ТЗ §5, Ф-2, Ф-3).

Два прохода: сначала все объекты становятся узлами, потом строковые ссылки
превращаются в рёбра. Иначе ссылка на ещё не прочитанный объект породила бы
лишнюю заглушку.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from .errors import warn
from .kinds import DIR_TO_KIND
from .model import Graph, UNKNOWN_KIND
from .parser import (
    ParsedObject,
    parse_defined_type,
    parse_file,
    parse_subsystem,
    read_configuration_name,
)
from .scanner import check_dump_root, scan, scan_flat


def build_graph(
    root: Path,
    dirs: tuple[str, ...],
    *,
    subsystems: bool = False,
    progress: Callable[[str, float], None] | None = None,
) -> Graph:
    """Прочитать выгрузку и собрать модель.

    progress(текст, доля) вызывается по ходу сборки — чтобы полоса в браузере
    отражала реальные этапы, а не крутилась вхолостую.
    """
    report = progress or (lambda text, done: None)
    report("Проверка выгрузки", 0.01)
    check_dump_root(root)

    report("Поиск файлов метаданных", 0.03)
    files = list(scan(root, dirs))
    total = len(files) or 1

    parsed: list[ParsedObject] = []
    for index, meta_file in enumerate(files, start=1):
        obj = parse_file(meta_file.path, meta_file.kind, meta_file.rel)
        if obj is not None:
            parsed.append(obj)
        # Обновляем не чаще чем раз в 50 файлов: на 3255 файлах вызов
        # обработчика чаще стоит дороже самого разбора.
        if index % 50 == 0 or index == total:
            report(
                f"Разбор метаданных: {index} из {total}",
                0.05 + 0.50 * index / total,
            )

    report("Определяемые типы", 0.57)
    defined = read_defined_types(root)

    report("Построение узлов", 0.62)
    graph = Graph()
    # Проход 1: узлы.
    for obj in parsed:
        graph.add_node(obj.kind, obj.name, obj.title, obj.file, obj.comment)

    report("Резолв связей", 0.70)
    # Проход 2: рёбра.
    selected = {DIR_TO_KIND[d] for d in dirs}
    skipped = 0
    seen: set[tuple[str, str, str]] = set()
    for obj in parsed:
        src = graph.get(obj.key)
        if src is None:  # недостижимо: узел добавлен выше
            continue
        for target, edge_kind in obj.refs:
            for resolved in expand(target, defined):
                # Цель вне выбранных типов — это осознанный выбор пользователя
                # через --kinds, а не битая ссылка. Молча пропускаем, иначе
                # на УТ11 получаем сотни предупреждений на ровном месте.
                if resolved.partition(".")[0] not in selected:
                    skipped += 1
                    continue
                if resolved == obj.key:  # ссылка на себя графу не нужна
                    continue
                dst = resolve(graph, resolved, obj.key)
                key = (src.id, dst.id, edge_kind)
                if key in seen:
                    continue
                seen.add(key)
                graph.add_edge(src.id, dst.id, edge_kind)

    if subsystems:
        report("Подсистемы", 0.88)
        attach_subsystems(root, graph)

    graph.stamp(str(root))
    graph.meta["configuration"] = read_configuration_name(root)
    graph.meta["kinds"] = list(dirs)
    graph.meta["skipped_edges"] = skipped
    report("Модель готова", 0.94)
    return graph


def read_defined_types(root: Path) -> dict[str, list[str]]:
    """Карта определяемых типов: имя -> на что раскрывается.

    В УТ11 'cfg:DefinedType.X' — вторая по частоте ссылка после справочников,
    без раскрытия теряется треть ссылочного графа.
    """
    result: dict[str, list[str]] = {}
    folder = root / "DefinedTypes"
    if not folder.is_dir():
        return result
    for path in sorted(folder.glob("*.xml")):
        parsed = parse_defined_type(path, f"DefinedTypes/{path.name}")
        if parsed is not None:
            result[parsed[0]] = parsed[1]
    return result


def expand(target: str, defined: dict[str, list[str]], depth: int = 0) -> list[str]:
    """Раскрыть DefinedType.X в конкретные ссылочные типы.

    Определяемый тип может ссылаться на другой определяемый, поэтому рекурсия
    с ограничением глубины — на случай циклической ссылки в метаданных.
    """
    kind, _, name = target.partition(".")
    if kind != "DefinedType":
        return [target]
    if depth > 5:
        return []
    result: list[str] = []
    for inner in defined.get(name, ()):
        result.extend(expand(inner, defined, depth + 1))
    return result


def attach_subsystems(root: Path, graph: Graph) -> None:
    """Проставить узлам подсистему верхнего уровня.

    Объект может входить в несколько подсистем; берём первую по алфавиту —
    для группировки в панели нужна одна, а не список.
    """
    names: dict[str, str] = {}
    for meta_file in scan_flat(root, "Subsystems", "Subsystem"):
        parsed = parse_subsystem(meta_file.path, meta_file.rel)
        if parsed is None:
            continue
        # Вложенные подсистемы относим к родителю верхнего уровня: панелей
        # по числу всех подсистем было бы слишком много.
        parts = meta_file.rel.split("/")
        top = parts[1].removesuffix(".xml") if len(parts) > 1 else parsed.name
        label = parsed.title or parsed.name
        for target, _ in parsed.refs:
            node = graph.get(target)
            if node is not None and not node.sub:
                node.sub = top
                names[top] = names.get(top, label if top == parsed.name else "")
    # Подписи для панелей: синоним подсистемы верхнего уровня.
    for meta_file in scan_flat(root, "Subsystems", "Subsystem"):
        if meta_file.rel.count("/") != 1:
            continue
        parsed = parse_subsystem(meta_file.path, meta_file.rel)
        if parsed is not None:
            names[parsed.name] = parsed.title or parsed.name
    graph.meta["subsystems"] = names


def resolve(graph: Graph, target: str, source_key: str):
    """Строка-ссылка -> узел. Нет такого объекта — заглушка (ТЗ §5, Ф-3).

    Ключ всегда 'Тип.Имя': Справочник.Организации и Документ.Организации —
    разные узлы (ТЗ §8.4).
    """
    node = graph.get(target)
    if node is not None:
        return node

    kind, _, name = target.partition(".")
    warn(f"{source_key}: ссылка на объект {target}, которого нет в выгрузке")
    return graph.add_node(UNKNOWN_KIND, name or target, title=target)
