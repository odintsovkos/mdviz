"""Соответствие папок выгрузки, XML-узлов и видов узлов графа.

Единственное место, где перечислены типы метаданных. Добавление типа
в v0.2+ (EventSubscriptions, ScheduledJobs, ExchangePlans) — правка здесь
плюс extractor в parser.py.
"""

from __future__ import annotations

#: Папка выгрузки -> имя XML-узла внутри MetaDataObject.
#: Оно же — kind узла графа (ТЗ §4).
DIR_TO_KIND: dict[str, str] = {
    "Documents": "Document",
    "Catalogs": "Catalog",
    "AccumulationRegisters": "AccumulationRegister",
    "InformationRegisters": "InformationRegister",
    "AccountingRegisters": "AccountingRegister",
    "CalculationRegisters": "CalculationRegister",
    "EventSubscriptions": "EventSubscription",
    "ScheduledJobs": "ScheduledJob",
    "ExchangePlans": "ExchangePlan",
    "Enums": "Enum",
    "Reports": "Report",
    "DataProcessors": "DataProcessor",
    "DocumentJournals": "DocumentJournal",
    "BusinessProcesses": "BusinessProcess",
    "Tasks": "Task",
    "ChartsOfCharacteristicTypes": "ChartOfCharacteristicTypes",
    "ChartsOfAccounts": "ChartOfAccounts",
    "ChartsOfCalculationTypes": "ChartOfCalculationTypes",
    "Constants": "Constant",
}

KIND_TO_DIR: dict[str, str] = {v: k for k, v in DIR_TO_KIND.items()}

#: Область v0.1 (ТЗ §2): документы и регистры.
DEFAULT_DIRS: tuple[str, ...] = (
    "Documents",
    "AccumulationRegisters",
    "InformationRegisters",
    "AccountingRegisters",
    "CalculationRegisters",
)

REGISTER_KINDS: frozenset[str] = frozenset(
    {
        "AccumulationRegister",
        "InformationRegister",
        "AccountingRegister",
        "CalculationRegister",
    }
)


def normalize_dirs(names: list[str] | None) -> tuple[str, ...]:
    """Привести --kinds к именам папок. Принимает и папку, и kind."""
    if not names:
        return DEFAULT_DIRS
    result: list[str] = []
    for raw in names:
        name = raw.strip()
        if not name:
            continue
        if name in DIR_TO_KIND:
            result.append(name)
        elif name in KIND_TO_DIR:
            result.append(KIND_TO_DIR[name])
        else:
            raise ValueError(f"неизвестный тип объекта: {raw}")
    return tuple(dict.fromkeys(result))


#: Суффикс ссылочного типа -> вид объекта. 'cfg:CatalogRef.X' -> Catalog.X
REF_SUFFIX: dict[str, str] = {
    "CatalogRef": "Catalog",
    "DocumentRef": "Document",
    "EnumRef": "Enum",
    "ChartOfCharacteristicTypesRef": "ChartOfCharacteristicTypes",
    "ChartOfAccountsRef": "ChartOfAccounts",
    "ChartOfCalculationTypesRef": "ChartOfCalculationTypes",
    "BusinessProcessRef": "BusinessProcess",
    "TaskRef": "Task",
    "ExchangePlanRef": "ExchangePlan",
    "Characteristic": "ChartOfCharacteristicTypes",
}

#: Полный охват для карты объектов: всё, что образует связи.
#: Картинки, роли, стили и общие модули графа не образуют.
MAP_DIRS: tuple[str, ...] = (
    "Catalogs",
    "Documents",
    "DocumentJournals",
    "Enums",
    "ChartsOfCharacteristicTypes",
    "ChartsOfAccounts",
    "ChartsOfCalculationTypes",
    "AccumulationRegisters",
    "InformationRegisters",
    "AccountingRegisters",
    "CalculationRegisters",
    "BusinessProcesses",
    "Tasks",
    "Reports",
    "DataProcessors",
    "ExchangePlans",
)

#: Короткая метка и цвет для UI. Порядок задаёт сортировку внутри панели.
TYPE_UI: dict[str, tuple[str, str, str]] = {
    "Catalog": ("Спр", "Справочник", "#6b7cff"),
    "Document": ("Док", "Документ", "#d64545"),
    "AccumulationRegister": ("РН", "Регистр накопления", "#16a34a"),
    "InformationRegister": ("РС", "Регистр сведений", "#0ea5e9"),
    "AccountingRegister": ("РБ", "Регистр бухгалтерии", "#0d9488"),
    "CalculationRegister": ("РР", "Регистр расчёта", "#65a30d"),
    "ChartOfCharacteristicTypes": ("ПВХ", "План видов характеристик", "#c026d3"),
    "ChartOfAccounts": ("ПС", "План счетов", "#7c3aed"),
    "ChartOfCalculationTypes": ("ПВР", "План видов расчёта", "#9333ea"),
    "Enum": ("Пер", "Перечисление", "#a1a1aa"),
    "BusinessProcess": ("БП", "Бизнес-процесс", "#db2777"),
    "Task": ("Зад", "Задача", "#be185d"),
    "DocumentJournal": ("ЖД", "Журнал документов", "#94a3b8"),
    "Report": ("Отч", "Отчёт", "#8a63d2"),
    "DataProcessor": ("Обр", "Обработка", "#e2872b"),
    "ExchangePlan": ("ПО", "План обмена", "#0891b2"),
    "?": ("?", "Не найден в выгрузке", "#a33"),
}
