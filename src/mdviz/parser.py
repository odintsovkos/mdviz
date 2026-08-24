"""Разбор одного файла метаданных (ТЗ §5, Ф-2).

Модули (BSL) не парсим — только метаданные. Результат: ParsedObject
с именем, синонимом и списком сырых ссылок вида 'AccumulationRegister.X'.
Резолв ссылок в рёбра — отдельным проходом в resolver.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from xml.etree.ElementTree import Element, ParseError
import xml.etree.ElementTree as ET

from .errors import warn
from .kinds import REF_SUFFIX
from .model import EdgeKind
from .xmlutil import find, find_all, find_path, local, strip_prefix, text

#: Язык синонима по умолчанию (ТЗ §3).
PREFERRED_LANG = "ru"


@dataclass(slots=True)
class ParsedObject:
    kind: str
    name: str
    title: str = ""
    file: str = ""
    comment: str = ""
    #: ('AccumulationRegister.ТоварыНаСкладах', 'movement')
    refs: list[tuple[str, EdgeKind]] = field(default_factory=list)

    @property
    def key(self) -> str:
        return f"{self.kind}.{self.name}"


def parse_file(path: Path, kind: str, rel: str) -> ParsedObject | None:
    """Разобрать `<Тип>/<Имя>.xml`. Битый файл — предупреждение и None."""
    try:
        root = ET.parse(path).getroot()
    except ParseError as exc:
        warn(f"{rel}: не удалось разобрать XML ({exc})")
        return None
    except OSError as exc:
        warn(f"{rel}: не удалось прочитать файл ({exc})")
        return None

    obj_node = _object_node(root, kind)
    if obj_node is None:
        warn(f"{rel}: не найден узел {kind} внутри MetaDataObject, пропускаю")
        return None

    props = find(obj_node, "Properties")
    name = text(find(props, "Name")) if props is not None else ""
    if not name:
        # Фолбэк на имя файла: без имени объект не адресуется.
        name = path.stem
        warn(f"{rel}: пустое Properties/Name, беру имя из файла")

    parsed = ParsedObject(
        kind=kind,
        name=name,
        title=extract_synonym(props),
        file=rel,
    )
    parsed.refs.extend(extract_register_records(props))
    parsed.refs.extend(extract_type_refs(obj_node))
    parsed.comment = text(find(props, "Comment")) if props is not None else ""
    return parsed


def _object_node(root: Element, kind: str) -> Element | None:
    """Узел по типу объекта внутри корневого MetaDataObject."""
    if local(root.tag) == kind:
        return root
    node = find(root, kind)
    if node is not None:
        return node
    # Корень мог оказаться не MetaDataObject — ищем на уровень глубже.
    for child in root:
        found = find(child, kind)
        if found is not None:
            return found
    return None


def extract_synonym(props: Element | None) -> str:
    """Properties/Synonym: item/lang + item/content, брать ru (ТЗ §3).

    Синоним часто пустой — тогда пустая строка, фолбэк на имя делает
    Node.label (ТЗ §8.2).
    """
    synonym = find(props, "Synonym")
    if synonym is None:
        return ""
    first = ""
    for item in find_all(synonym, "item"):
        lang = text(find(item, "lang"))
        content = text(find(item, "content"))
        if not content:
            continue
        if lang == PREFERRED_LANG:
            return content
        if not first:
            first = content
    return first


def extract_register_records(props: Element | None) -> list[tuple[str, EdgeKind]]:
    """Properties/RegisterRecords — состав движений документа (ТЗ §2)."""
    records = find(props, "RegisterRecords")
    if records is None:
        return []
    refs: list[tuple[str, EdgeKind]] = []
    for item in records:
        value = strip_prefix(text(item))
        if value and "." in value:
            refs.append((value, "movement"))
    return refs


def read_configuration_name(root_dir: Path) -> str:
    """Имя конфигурации из Configuration.xml — для meta графа.

    Файл может быть крупным (состав всей конфигурации), поэтому iterparse
    с ранним выходом, а не ET.parse (ТЗ §7).
    """
    path = root_dir / "Configuration.xml"
    if not path.is_file():
        return ""
    try:
        for _, elem in ET.iterparse(path, events=("end",)):
            if local(elem.tag) == "Name" and elem.text:
                return elem.text.strip()
            elem.clear()
    except (ParseError, OSError) as exc:
        warn(f"Configuration.xml: не удалось прочитать ({exc})")
    return ""


def extract_type_refs(node: Element) -> list[tuple[str, EdgeKind]]:
    """Ссылочные типы реквизитов, измерений, ресурсов и табличных частей.

    Обходим все узлы <Type> на любой глубине, а не только ChildObjects/Attribute:
    у регистров это Dimension и Resource, у документов — реквизиты табличных
    частей, и глубина вложенности между релизами платформы разная.

    'cfg:DefinedType.X' оставляем как есть — раскрывает resolver, у него есть
    полная карта определяемых типов.
    """
    refs: list[tuple[str, EdgeKind]] = []
    seen: set[str] = set()
    for type_node in node.iter():
        if local(type_node.tag) != "Type":
            continue
        value = strip_prefix(text(type_node))
        target = _ref_target(value)
        if target and target not in seen:
            seen.add(target)
            refs.append((target, "ref"))
    return refs


def _ref_target(value: str) -> str:
    """'CatalogRef.Контрагенты' -> 'Catalog.Контрагенты'. Не ссылка -> ''."""
    prefix, _, name = value.partition(".")
    if not name:
        return ""
    if prefix == "DefinedType":
        return f"DefinedType.{name}"
    kind = REF_SUFFIX.get(prefix)
    return f"{kind}.{name}" if kind else ""


def parse_defined_type(path: Path, rel: str) -> tuple[str, list[str]] | None:
    """DefinedTypes/X.xml -> ('X', ['Catalog.Партнеры', ...])."""
    try:
        root = ET.parse(path).getroot()
    except (ParseError, OSError) as exc:
        warn(f"{rel}: не удалось прочитать ({exc})")
        return None
    node = _object_node(root, "DefinedType")
    if node is None:
        return None
    props = find(node, "Properties")
    name = text(find(props, "Name")) if props is not None else path.stem
    return name, [target for target, _ in extract_type_refs(node)]


def parse_subsystem(path: Path, rel: str) -> ParsedObject | None:
    """Подсистема: имя, синоним и состав (Properties/Content)."""
    try:
        root = ET.parse(path).getroot()
    except (ParseError, OSError) as exc:
        warn(f"{rel}: не удалось прочитать ({exc})")
        return None
    node = _object_node(root, "Subsystem")
    if node is None:
        return None
    props = find(node, "Properties")
    name = text(find(props, "Name")) if props is not None else path.stem
    parsed = ParsedObject(
        kind="Subsystem", name=name, title=extract_synonym(props), file=rel
    )
    content = find(props, "Content")
    if content is not None:
        for item in content:
            value = strip_prefix(text(item))
            if value and "." in value:
                parsed.refs.append((value, "ref"))
    return parsed
