"""Стратегия полей по категории-размеру названия (`category.size_fields`)."""

import pytest

from domain.row_item.row_item import RowItem
from parsers.strategies.category_fields import CategoryFields
from parsers.vendor_config.slot_configs import CategoryConfig

_MAPPING = {'Грузовая шина': {'season': 'Всесезонная'}, 'Спецшина': {'season': 'Всесезонная'}}


@pytest.mark.parametrize(
    'title',
    [
        '10.00 R20 DOUBLEROAD DR-801 18PR унив.ось',
        '12.4L-16 Бел-160М 8PR сельхозшина',
        '17.5-25 Rockbuster H108A E3/L3 28PR спецшина',
    ],
)
def test_category_fields_sets_season_for_truck_and_special(title: str) -> None:
    """Грузовые и спецшины получают сезон из конфига."""
    row = RowItem({'title': title})

    CategoryFields(_MAPPING).apply(row)

    assert row.tire.season == 'Всесезонная'


@pytest.mark.parametrize(
    'title',
    [
        '175/70 R13 КАМА ALGA НК-531',
        '185/75 R16C Кама НК-243 104/102Q',
        'Диск штамп NORTEC-16 11.75x22.5',
    ],
)
def test_category_fields_ignores_other_sizes(title: str) -> None:
    """Легковые и нешинные позиции сезон не получают."""
    row = RowItem({'title': title})

    CategoryFields(_MAPPING).apply(row)

    assert row.tire.season is None


def test_category_fields_keeps_existing_season() -> None:
    """Уже проставленный сезон не перетирается."""
    row = RowItem({'title': '10.00 R20 DOUBLEROAD DR-801 18PR унив.ось', 'season': 'Зимняя'})

    CategoryFields(_MAPPING).apply(row)

    assert row.tire.season == 'Зимняя'


def test_category_fields_empty_mapping_is_noop() -> None:
    """Пустая карта ничего не меняет."""
    row = RowItem({'title': '10.00 R20 DOUBLEROAD DR-801 18PR унив.ось'})

    CategoryFields({}).apply(row)

    assert row.tire.season is None


@pytest.mark.parametrize(
    ('raw_type', 'season'),
    [(None, None), ('', None), ('XXXX', 'Зимняя')],
)
def test_category_fields_requires_actual_type_key(raw_type: str | None, season: str | None) -> None:
    config = CategoryConfig.from_dict({'type_fields': {'XXXX': {'season': 'Зимняя'}}}, 'category')
    row = RowItem({'type_production': raw_type})

    CategoryFields(config.size_fields, config.type_fields).apply(row)

    assert row.tire.season == season
