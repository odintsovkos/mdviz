"""Разбор метаданных: имя, синоним, движения."""

from __future__ import annotations

from pathlib import Path

from mdviz.parser import parse_file, read_configuration_name


def test_parses_name_synonym_and_movements(dump_root: Path):
    obj = parse_file(
        dump_root / "Documents" / "ПоступлениеТоваров.xml",
        "Document",
        "Documents/ПоступлениеТоваров.xml",
    )

    assert obj is not None
    assert obj.name == "ПоступлениеТоваров"
    assert obj.title == "Поступление товаров"  # ru, а не en
    assert [r for r, k in obj.refs if k == "movement"] == [
        "AccumulationRegister.ТоварыНаСкладах",
        "AccumulationRegister.ВзаиморасчётыСКонтрагентами",
        "InformationRegister.ЦеныНоменклатуры",
    ]
    # Реквизит Контрагент типа cfg:CatalogRef.Контрагенты — ссылочное ребро.
    assert [r for r, k in obj.refs if k == "ref"] == ["Catalog.Контрагенты"]


def test_empty_synonym_falls_back_to_name(dump_root: Path):
    obj = parse_file(
        dump_root / "Documents" / "УстановкаЦен.xml",
        "Document",
        "Documents/УстановкаЦен.xml",
    )
    assert obj is not None
    assert obj.title == ""
    assert obj.refs == []


def test_broken_xml_warns_and_returns_none(tmp_path: Path):
    broken = tmp_path / "Битый.xml"
    broken.write_text("<MetaDataObject><Document>", encoding="utf-8")
    assert parse_file(broken, "Document", "Documents/Битый.xml") is None


def test_configuration_name(dump_root: Path):
    assert read_configuration_name(dump_root) == "ДемоКонфигурация"


def test_movement_tag_name_is_not_hardcoded(tmp_path: Path):
    """Имя тега внутри RegisterRecords разное у релизов платформы.

    В УТ11 это <xr:Item xsi:type="xr:MDObjectRef">, в ТЗ было описано как
    <RegisterRecord>. Парсер обязан брать всех потомков блока, не глядя на имя.
    """
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<MetaDataObject xmlns="http://v8.1c.ru/8.3/MDClasses">
  <Document>
    <Properties>
      <Name>Проверка</Name>
      <RegisterRecords>
        <RegisterRecord>AccumulationRegister.Старый</RegisterRecord>
        <НеизвестныйТег>AccumulationRegister.Новый</НеизвестныйТег>
      </RegisterRecords>
    </Properties>
  </Document>
</MetaDataObject>
"""
    path = tmp_path / "Проверка.xml"
    path.write_text(xml, encoding="utf-8")

    obj = parse_file(path, "Document", "Documents/Проверка.xml")
    assert obj is not None
    assert [ref for ref, _ in obj.refs] == [
        "AccumulationRegister.Старый",
        "AccumulationRegister.Новый",
    ]
