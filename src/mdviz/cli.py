"""CLI (ТЗ §5, Ф-7).

    mdviz <путь_к_выгрузке> [--out schema.mmd] [--format mermaid|dot|json]
                            [--kinds Documents,AccumulationRegisters]
                            [--filter "маска"] [--no-orphans]

Схема пишется в файл, а не в stdout: Windows-консоль калечит кириллицу (ТЗ §7).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .errors import MdvizError, warn, warning_count
from .filters import apply_filters
from .kinds import DIR_TO_KIND, MAP_DIRS, normalize_dirs
from .model import Graph
from .renderers import EXTENSIONS, FORMATS, render
from .renderers.mermaid import EDGE_LIMIT, NODE_LIMIT
from .resolver import build_graph

DEFAULT_OUT = "schema"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mdviz",
        description="Граф связей объектов метаданных по XML-выгрузке конфигурации 1С.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Примеры:\n"
            "  mdviz C:/dump --out schema.mmd\n"
            '  mdviz C:/dump --filter "Поступление*" --no-orphans\n'
            "  mdviz C:/dump --format dot --out schema.dot\n"
            f"\nТипы: {', '.join(DIR_TO_KIND)}"
        ),
    )
    parser.add_argument("dump", type=Path, help="корень выгрузки DumpConfigToFiles")
    parser.add_argument(
        "--out",
        type=Path,
        help="файл результата (по умолчанию schema с расширением формата)",
    )
    parser.add_argument(
        "--format",
        choices=FORMATS,
        default="mermaid",
        help="формат вывода (по умолчанию mermaid; html — свой рендер без лимитов)",
    )
    parser.add_argument(
        "--kinds",
        help="типы объектов через запятую (по умолчанию документы и регистры)",
    )
    parser.add_argument(
        "--map",
        action="store_true",
        help="карта объектов: все связеобразующие типы плюс группировка "
             "по подсистемам (подразумевается для --format html)",
    )
    parser.add_argument("--filter", dest="mask", help='маска имени: "Поступление*"')
    parser.add_argument(
        "--no-orphans",
        action="store_true",
        help="выбросить узлы без связей",
    )
    parser.add_argument(
        "--subgraphs",
        action="store_true",
        help="группировать узлы по видам (mermaid)",
    )
    parser.add_argument(
        "--edge-labels",
        action="store_true",
        help="подписи на рёбрах (mermaid)",
    )
    parser.add_argument(
        "--json",
        dest="json_path",
        type=Path,
        help="дополнительно сохранить модель в graph.json",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=NODE_LIMIT,
        help=f"порог предупреждения о размере схемы (по умолчанию {NODE_LIMIT})",
    )
    parser.add_argument(
        "--edge-limit",
        type=int,
        default=EDGE_LIMIT,
        help=f"лимит рёбер рендерера mermaid (по умолчанию {EDGE_LIMIT})",
    )
    parser.add_argument("--quiet", action="store_true", help="не печатать сводку")
    parser.add_argument("--version", action="version", version=f"mdviz {__version__}")
    return parser


def configure_streams() -> None:
    """Консоль Windows по умолчанию в cp866 — кириллица в предупреждениях
    превращается в кракозябры. Схема всё равно уходит в файл (ТЗ §7),
    но диагностику хочется читать.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def main(argv: list[str] | None = None) -> int:
    configure_streams()
    args = build_arg_parser().parse_args(argv)

    full_map = args.map or (args.format == "html" and not args.kinds)
    try:
        if args.kinds:
            dirs = normalize_dirs(args.kinds.split(","))
        else:
            dirs = MAP_DIRS if full_map else normalize_dirs(None)
        graph = build_graph(args.dump, dirs, subsystems=full_map)
    except MdvizError as exc:
        print(f"mdviz: ошибка: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"mdviz: ошибка: {exc}", file=sys.stderr)
        return 2

    filtered = apply_filters(
        graph,
        name_mask=args.mask,
        drop_orphans=args.no_orphans,
    )

    if args.format == "mermaid":
        check_mermaid_size(filtered, args.limit, args.edge_limit)

    out_path = args.out or Path(DEFAULT_OUT + EXTENSIONS[args.format])
    text = render(
        filtered,
        args.format,
        subgraphs=args.subgraphs,
        edge_labels=args.edge_labels,
    )
    write_text(out_path, text)

    if args.json_path:
        write_text(args.json_path, render(filtered, "json"))

    if not args.quiet:
        report(filtered, out_path, args.json_path)
    return 0


def check_mermaid_size(graph: Graph, node_limit: int, edge_limit: int) -> None:
    """Предупредить, если схема не отрисуется.

    Рёбра важнее узлов: mermaid.live падает с 'Edge limit exceeded' жёстко,
    тогда как избыток узлов лишь портит читаемость.
    """
    if len(graph.edges) > edge_limit:
        warn(
            f"рёбер: {len(graph.edges)} — mermaid.live рисует максимум "
            f"{edge_limit} и откажет с 'Edge limit exceeded'. "
            "Сузьте выборку (--filter, --kinds, --no-orphans) "
            "или возьмите --format dot"
        )
    if len(graph.nodes) > node_limit:
        warn(
            f"узлов после фильтров: {len(graph.nodes)} (порог {node_limit}). "
            "Схема будет нечитаемой — сузьте выборку через "
            "--kinds / --filter / --no-orphans или используйте --format dot"
        )


def write_text(path: Path, text: str) -> None:
    """Явный UTF-8, не полагаясь на локаль Windows (ТЗ §7)."""
    if path.parent != Path(""):
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def report(graph: Graph, out_path: Path, json_path: Path | None) -> None:
    warnings = warning_count()
    parts = [
        f"узлов: {len(graph.nodes)}",
        f"рёбер: {len(graph.edges)}",
        f"файл: {out_path}",
    ]
    if json_path:
        parts.append(f"модель: {json_path}")
    if warnings:
        parts.append(f"предупреждений: {warnings}")
    print("mdviz: " + ", ".join(parts))


if __name__ == "__main__":
    raise SystemExit(main())
