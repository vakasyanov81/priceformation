"""Стратегии слота `category`: назначение `type_production` строки."""

from typing import Any

import pytest

from domain.row_item.row_item import RowItem
from parsers.strategies.category import (
    ColumnCanonicalCategory,
    FieldMapCategory,
    FixedCategory,
    HeaderRowsCategory,
    NoCategory,
    TitleKeywordsCategory,
)
from parsers.strategies.tire_category import TireSizeCategory
from parsers.vendor_config.slot_configs import CategoryConfig


class _FakeContext:
    """Дуб-контекст: фиксирует сработавшие пропуски и отдаёт готовый ответ."""

    def __init__(self, resolved: str | None = None) -> None:
        self._resolved = resolved
        self.skips: list[str] = []
        self.seen: list[str | None] = []

    def find_canonical_category(self, raw_type: str | None) -> str | None:
        self.seen.append(raw_type)
        return self._resolved

    def record_unknown_category(self, raw_label: str) -> None:
        self.skips.append(raw_label)


def _config(**overrides: Any) -> CategoryConfig:
    return CategoryConfig(**overrides)


def test_no_category_returns_none() -> None:
    strategy = NoCategory.from_config(_config())

    assert strategy.resolve(RowItem({'title': 'Шина'})) is None


def test_fixed_category_returns_value() -> None:
    strategy = FixedCategory.from_config(_config(fixed_value='Диск'))

    assert strategy.resolve(RowItem({})) == 'Диск'


def test_title_keywords_matches_first_in_order() -> None:
    strategy = TitleKeywordsCategory.from_config(
        _config(mapping={'ободная лента': 'Ободная лента', 'шина': 'Легковая шина'}),
    )

    assert strategy.resolve(RowItem({'title': 'Шина ободная лента'})) == 'Ободная лента'


def test_title_keywords_falls_back_to_default() -> None:
    strategy = TitleKeywordsCategory.from_config(
        _config(mapping={'камера': 'Автокамера'}, default_value='Разное'),
    )

    assert strategy.resolve(RowItem({'title': 'Болты'})) == 'Разное'


def test_title_keywords_is_case_insensitive() -> None:
    strategy = TitleKeywordsCategory.from_config(_config(mapping={'диск': 'Диск'}))

    assert strategy.resolve(RowItem({'title': 'ЛИТОЙ ДИСК R16'})) == 'Диск'


def test_field_map_reads_normalized_field() -> None:
    strategy = FieldMapCategory.from_config(
        _config(field_name='tire_type', mapping={'грузовая': 'Грузовая шина'}, default_value='Легковая шина'),
    )

    assert strategy.resolve(RowItem({'tire_type': '  Грузовая '})) == 'Грузовая шина'


def test_field_map_falls_back_to_default() -> None:
    strategy = FieldMapCategory.from_config(
        _config(field_name='tire_type', mapping={'грузовая': 'Грузовая шина'}, default_value='Легковая шина'),
    )

    assert strategy.resolve(RowItem({})) == 'Легковая шина'


@pytest.mark.parametrize(
    ('tire_type', 'diameter', 'expected'),
    [
        ('vned', '15C', 'Легкогрузовая шина'),
        ('vned', '16LT', 'Легкогрузовая шина'),
        ('vned', '16c', 'Легкогрузовая шина'),
        ('vned', '15', 'Легковая шина'),
        ('vned', '', 'Легковая шина'),
        ('грузовая', '22.5', 'Грузовая шина'),
        ('грузовая', '15C', 'Грузовая шина'),
    ],
)
def test_field_map_light_truck_by_diameter(tire_type: str, diameter: str, expected: str) -> None:
    """Суффикс C/LT в диаметре делает легковую шину поставщика легкогрузовой; другие типы не трогает."""
    strategy = FieldMapCategory.from_config(
        _config(
            field_name='tire_type',
            mapping={'vned': 'Легковая шина', 'грузовая': 'Грузовая шина'},
            default_value='Легковая шина',
            light_truck_by_diameter=True,
        ),
    )

    assert strategy.resolve(RowItem({'tire_type': tire_type, 'diameter': diameter})) == expected


def test_field_map_constructor_does_not_refine_by_diameter_by_default() -> None:
    """Прямой конструктор по умолчанию не уточняет легковую шину по суффиксу диаметра."""
    strategy = FieldMapCategory('tire_type', {}, 'Легковая шина')

    assert strategy.resolve(RowItem({'diameter': '15C'})) == 'Легковая шина'


def test_field_map_empty_value_does_not_match_literal_placeholder_key() -> None:
    """Пустое поле использует default, даже если справочник содержит ключ xxxx."""
    strategy = FieldMapCategory('tire_type', {'xxxx': 'Диск'}, 'Легковая шина')

    assert strategy.resolve(RowItem({})) == 'Легковая шина'


def test_title_keywords_empty_title_does_not_match_literal_placeholder_key() -> None:
    """Пустое название использует default, даже если справочник содержит ключ xxxx."""
    strategy = TitleKeywordsCategory({'xxxx': 'Диск'}, 'Прочие')

    assert strategy.resolve(RowItem({})) == 'Прочие'


def test_field_map_ignores_diameter_suffix_without_flag() -> None:
    strategy = FieldMapCategory.from_config(
        _config(field_name='tire_type', mapping={'vned': 'Легковая шина'}, default_value='Легковая шина'),
    )

    assert strategy.resolve(RowItem({'tire_type': 'vned', 'diameter': '15C'})) == 'Легковая шина'


def test_column_canonical_uses_context() -> None:
    strategy = ColumnCanonicalCategory.from_config(_config(unknown_skip=True))
    context = _FakeContext(resolved='Грузовая шина')

    assert strategy.resolve(RowItem({'type_production': 'Грузовая'}), context) == 'Грузовая шина'


def test_column_canonical_records_unknown_when_requested() -> None:
    strategy = ColumnCanonicalCategory.from_config(_config(unknown_skip=True))
    context = _FakeContext()

    assert strategy.resolve(RowItem({'type_production': 'Марсианская'}), context) == ''
    assert context.skips == ['Марсианская']


def test_column_canonical_ignores_unknown_without_flag() -> None:
    strategy = ColumnCanonicalCategory.from_config(_config(unknown_skip=False))
    context = _FakeContext()

    assert strategy.resolve(RowItem({'type_production': 'Марсианская'}), context) == ''
    assert context.skips == []


def test_column_canonical_without_context_uses_default_finder() -> None:
    strategy = ColumnCanonicalCategory.from_config(_config())

    assert strategy.resolve(RowItem({'type_production': 'Грузовая'})) == 'Грузовая шина'


@pytest.mark.parametrize('raw_type', [None, ''])
def test_column_canonical_resolves_missing_type_from_empty_mapping_key(raw_type: str | None) -> None:
    config = CategoryConfig.from_dict({'map': {'': 'Грузовая шина'}}, 'category')
    strategy = ColumnCanonicalCategory.from_config(config)

    assert strategy.resolve(RowItem({'type_production': raw_type})) == 'Грузовая шина'


def test_header_rows_updates_state_on_category_row() -> None:
    strategy = HeaderRowsCategory()

    assert strategy.resolve(RowItem({'title': 'автошины TRIANGLE'})) == 'Автошина'
    assert strategy.resolve(RowItem({'title': 'Tigar', 'price_opt': 1200})) == 'Автошина'


def test_header_rows_splits_slash_and_space() -> None:
    strategy = HeaderRowsCategory()

    assert strategy.resolve(RowItem({'title': 'диски r16/шины'})) == 'Диск'


def test_header_rows_canonicalizes_via_builtin_map() -> None:
    """Встроенная карта приводит падеж/число/регистр к типу товара."""
    strategy = HeaderRowsCategory()

    assert strategy.resolve(RowItem({'title': 'Автошины TAITONG'})) == 'Автошина'
    assert strategy.resolve(RowItem({'title': 'Автошина ECOTECH'})) == 'Автошина'
    assert strategy.resolve(RowItem({'title': 'Автокамеры/Ободная лента'})) == 'Автокамера'


def test_header_rows_refines_mixed_section_by_title() -> None:
    """Смешанный раздел «Автокамеры/Ободная лента» уточняется по названию строки."""
    strategy = HeaderRowsCategory()
    strategy.resolve(RowItem({'title': 'Автокамеры/Ободная лента'}))

    assert strategy.resolve(RowItem({'title': 'Автокамера 11.2-20', 'price_opt': 2000})) == 'Автокамера'
    assert strategy.resolve(RowItem({'title': 'Ободная лента 17.5-25', 'price_opt': 2300})) == 'Ободная лента'
    assert (
        strategy.resolve(RowItem({'title': 'Уплотнительное кольцо R25 d=6.6мм', 'price_opt': 800}))
        == 'Уплотнительное кольцо'
    )


def test_header_rows_single_section_keeps_section_type() -> None:
    """Однозначный раздел не переопределяется ключевыми словами строки."""
    strategy = HeaderRowsCategory()
    strategy.resolve(RowItem({'title': 'Автошины TAITONG'}))

    assert strategy.resolve(RowItem({'title': '11.00R20 Taitong HS801Q', 'price_opt': 24000})) == 'Автошина'


def test_header_rows_keeps_manufacturer_and_zero_rest() -> None:
    """Производитель раздела и признак нулевого остатка сохраняются."""
    strategy = HeaderRowsCategory(zero_rest_categories=('прочие',))
    strategy.resolve(RowItem({'title': 'Автошины РОКБАСТЕР на СПЕЦТЕХНИКУ'}))

    assert strategy.current_manufacturer() == 'рокбастер'
    strategy.resolve(RowItem({'title': 'Прочие автошины'}))
    assert strategy.is_zero_rest_category() is True


def test_header_rows_config_map_overrides_builtin() -> None:
    strategy = HeaderRowsCategory.from_config(_config(mapping={'автошины': 'Шина'}))

    assert strategy.resolve(RowItem({'title': 'автошины TRIANGLE'})) == 'Шина'


def test_header_rows_falls_back_to_raw_chunk_without_map_key() -> None:
    strategy = HeaderRowsCategory()

    assert strategy.resolve(RowItem({'title': 'Шипы колёсные'})) == 'шипы'


def test_header_rows_uses_default_when_no_map_key() -> None:
    strategy = HeaderRowsCategory.from_config(_config(default_value='Прочее'))

    assert strategy.resolve(RowItem({'title': 'Шипы колёсные'})) == 'Прочее'


@pytest.mark.parametrize(
    ('title', 'expected'),
    [
        ('автошины triangle', 'triangle'),
        ('автошина ecotech', 'ecotech'),
        ('автошины рокбастер на спецтехнику', 'рокбастер'),
        ('автошины', None),
        ('прочие автошины', None),
        ('автокамеры/ободная лента', None),
    ],
)
def test_header_rows_current_manufacturer(title: str, expected: str | None) -> None:
    """Производитель берётся из подписи раздела после слова «автошин...»."""
    strategy = HeaderRowsCategory()
    strategy.resolve(RowItem({'title': title}))

    assert strategy.current_manufacturer() == expected


def test_header_rows_zero_rest_flag() -> None:
    strategy = HeaderRowsCategory.from_config(_config(zero_rest_categories=('прочие',)))
    strategy.resolve(RowItem({'title': 'прочие товары'}))

    assert strategy.is_zero_rest_category() is True

    strategy.resolve(RowItem({'title': 'автошины'}))
    assert strategy.is_zero_rest_category() is False


@pytest.mark.parametrize(
    ('title', 'expected'),
    [
        ('Камера СВК 18.4-26 ТК', 'Автокамера'),
        ('Литые диски R16 Replay', 'Диск'),
        ('130-12 об/лента', 'Ободная лента'),
        ('уплотнительное кольцо 180-12', 'Уплотнительное кольцо'),
        ('12.5/80-18 NEXT R-4 спецпокрышка', 'Спецшина'),
        ('16.9-28 NEXT R-4', 'Спецшина'),
        ('33х12.5-15 FORWARD Safari', 'Спецшина'),
        ('28LR26 NORTEC H-23', 'Спецшина'),
        ('30.5L-32 Nortec H-04 16PR 169A8 TT', 'Спецшина'),
        ('12.4L-16 Бел-160М 8PR', 'Спецшина'),
        ('520/70 R38 169A8', 'Спецшина'),
        ('10.00 R20 DOUBLEROAD унив.ось', 'Грузовая шина'),
        ('11 R22.5 TAITONG руль.ось', 'Грузовая шина'),
        ('12.00-18 К-70 ОШЗ', 'Грузовая шина'),
        ('Кама-310 16PR', 'Грузовая шина'),
        ('Nortec прицепная', 'Грузовая шина'),
        ('10.00-20 Nortec ER-109 146B 16PR TT', 'Спецшина'),
        ('195/75 R16C TRIANGLE TRIN', 'Легкогрузовая шина'),
        ('215/65R16C Triangle Connex Van TV701 109/107T 8PR TL', 'Легкогрузовая шина'),
        ('185/75R16C Three-A TRACVAN IMP 104/102R 8PR TL', 'Легкогрузовая шина'),
        ('265/80-16 NORTEC ET-500', 'Легкогрузовая шина'),
        ('285/75 R16LT Rapid Mud', 'Легкогрузовая шина'),
        ('185 R14C Rapid EffiVan', 'Легкогрузовая шина'),
        ('175/70 R13 Rapid P309', 'Легковая шина'),
        ('Шина 165-13 АИ-168У', 'Легковая шина'),
        ('Nortec без размера', 'Легковая шина'),
    ],
)
def test_tire_size_category(title: str, expected: str) -> None:
    strategy = TireSizeCategory.from_config(_config())

    assert strategy.resolve(RowItem({'title': title})) == expected


def test_tire_size_category_without_title_is_default() -> None:
    strategy = TireSizeCategory.from_config(_config())

    assert strategy.resolve(RowItem({})) == 'Легковая шина'


def test_column_canonical_passes_raw_type_to_context() -> None:
    """Канон категории ищется по исходному типу, а не по None."""
    context = _FakeContext(resolved='Диск')
    strategy = ColumnCanonicalCategory.from_config(_config())

    assert strategy.resolve(RowItem({'type_production': 'Грузовая'}), context) == 'Диск'
    assert context.seen == ['Грузовая']


def test_header_rows_before_any_header_returns_default() -> None:
    """До первого заголовка и без default категория пустая, а не заглушка."""
    strategy = HeaderRowsCategory()

    assert strategy.resolve(RowItem({'title': 'x', 'price_opt': 10})) == ''


def test_ring_word_alone_is_not_ring_category() -> None:
    """«кольцо» без «уплотнительн» не делает категорию уплотнительным кольцом."""
    strategy = TireSizeCategory.from_config(_config())

    assert strategy.resolve(RowItem({'title': 'кольцо стопорное'})) == 'Легковая шина'


def test_metric_width_at_light_truck_boundary() -> None:
    """Ширина ровно 245 (без C) — уже легкогрузовая, граница включительна."""
    strategy = TireSizeCategory.from_config(_config())

    assert strategy.resolve(RowItem({'title': '245/40R16'})) == 'Легкогрузовая шина'


def test_inch_size_without_c_is_passenger() -> None:
    """Дюймовый размер без `C` — легковая, а не легкогрузовая."""
    strategy = TireSizeCategory.from_config(_config())

    assert strategy.resolve(RowItem({'title': '165 R13'})) == 'Легковая шина'


def test_header_rows_mixed_section_falls_back_to_first_chunk() -> None:
    """Смешанный раздел без уточнения по строке — тип по первому куску до `/`."""
    strategy = HeaderRowsCategory()
    strategy.resolve(RowItem({'title': 'Автошины/Прочее'}))

    assert strategy.resolve(RowItem({'title': '11.00R20 Taitong HS801Q', 'price_opt': 24000})) == 'Автошина'


def test_header_rows_initial_state_is_empty() -> None:
    """До первого заголовка раздела нет: ни производителя, ни нулевого остатка, тип по умолчанию."""
    strategy = HeaderRowsCategory(zero_rest_categories=('прочие',), default='Прочие')

    assert strategy.current_category == ''
    assert strategy.current_manufacturer() is None
    assert strategy.is_zero_rest_category() is False
    assert strategy.resolve(RowItem({'title': '11.00R20 Taitong', 'price_opt': 24000})) == 'Прочие'


def test_tire_size_category_reads_original_title_not_composed() -> None:
    """Слово «сельхозшина» есть только в названии поставщика: собранное название категорию уже не покажет."""
    row = RowItem({'title': '360/70 R24 Бел-89  БШК сельхозшина, шт'})
    row.set_field('source_title', row.identity.title)
    row.set_field('title', '360/70R24 Белшина Бел-89 TT')

    assert TireSizeCategory.from_config(_config()).resolve(row) == 'Спецшина'
