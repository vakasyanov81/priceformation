"""Стратегии слота `title`: подготовка названия строки."""

import pytest

from domain.row_item.row_item import RowItem
from parsers.strategies.normalize import NormalizeTitle
from parsers.strategies.title import (
    DefaultTitle,
    DiskComposeTochki,
    FillFieldsFromTitle,
    ManufacturerFromCategory,
    NormalizeSizeChunks,
    TireCompose,
    TitleWithAliases,
)
from parsers.strategies.title_markers import TitleWithMarkers


def test_default_returns_original_title() -> None:
    assert DefaultTitle().prepare(RowItem({'title': 'Шина'})) == 'Шина'


@pytest.mark.parametrize(
    ('raw', 'expected'),
    [
        ('14 iFree Майами лайт 5.5*14 4*98 ET40 D58,5 Хай вэй', '14 iFree Майами лайт 5.5*14 4*98 ET40 D58.5 Хай вэй'),
        ('22 FF 8124 10,0*22 5*130 ET30 D84.1 BMF', '22 FF 8124 10.0*22 5*130 ET30 D84.1 BMF'),
        ('10.00R20 И-281, У-4 TT', '10.00R20 И-281, У-4 TT'),
        ('Nortec   ER-218', 'Nortec ER-218'),
    ],
)
def test_normalize_title_decimal_commas(raw: str, expected: str) -> None:
    """Десятичная запятая становится точкой; запятая не между цифрами не трогается."""
    assert NormalizeTitle().prepare(RowItem({'title': raw})) == expected


@pytest.mark.parametrize(
    ('raw', 'expected'),
    [
        ('385/65 R22.5 ...', '385/65R22.5 ...'),
        ('6.00*17.5 , , шт', '6.00x17.5'),
        ('Nortec   ER-218', 'Nortec ER-218'),
        ('31x10,50R15', '31x10.50R15'),
        ('Шина 155/65R13 Armstrong 73T, шт', '155/65R13 Armstrong 73T'),
        ('шина 155/65R13 Armstrong 73T , шт', '155/65R13 Armstrong 73T'),
        ('Шина Nortec', 'Nortec'),
        ('10.00R20 И-281 н.с.8', '10.00R20 И-281 PR8'),
        ('10.00R20 И-281 Н. С. 16', '10.00R20 И-281 PR16'),
        ('а/п 425/85R21 NORTEC TR-184-1 18PR 156J TT, шт', '425/85R21 NORTEC TR-184-1 18PR 156J TT'),
        (
            '10.00 R20 DOUBLEROAD DR-801 н.с.18 149/146K унив.ось с об/л автошина, шт',
            '10.00R20 DOUBLEROAD DR-801 PR18 149/146K унив.ось с об/л',
        ),
        ('175/70 R13 КАМА ALGA НК-531 шипы НКШЗ автопокрышка, шт', '175/70R13 КАМА ALGA НК-531 шипы НКШЗ'),
        (
            '185/75 R16С Sonix Winter X Pro Studs 77 104/102R шип.автопокрышка, шт',
            '185/75R16С Sonix Winter X Pro Studs 77 104/102R шип.',
        ),
        (
            '11 R22.5 TAITONG HS103 н.с.16 146/143M вед.ось автопокрышка, (1 шт)',
            '11R22.5 TAITONG HS103 PR16 146/143M вед.ось (1 шт)',
        ),
    ],
)
def test_normalize_size_chunks(raw: str, expected: str) -> None:
    assert NormalizeSizeChunks().prepare(RowItem({'title': raw})) == expected


@pytest.mark.parametrize(
    ('raw', 'has_brand', 'expected'),
    [
        ('Шина 155/65R13 Armstrong 73T', False, 'Алтайшина 155/65R13 Armstrong 73T'),
        ('Шина Nortec', True, 'Nortec'),
        ('Шина', False, 'Алтайшина'),
        ('шип', False, 'шип'),
        ('155/65R13 Armstrong', False, '155/65R13 Armstrong'),
    ],
)
def test_normalize_size_chunks_fallback_brand(raw: str, has_brand: bool, expected: str) -> None:
    """Без бренда ведущая «Шина» → fallback_brand; с брендом — срезается как раньше."""
    strategy = NormalizeSizeChunks('Алтайшина', brand_probe=lambda _title: has_brand)

    assert strategy.prepare(RowItem({'title': raw})) == expected


def test_normalize_size_chunks_without_fallback_strips_ship() -> None:
    """Без fallback_brand поведение прежнее даже при отсутствии бренда."""
    strategy = NormalizeSizeChunks(brand_probe=lambda _title: False)

    assert strategy.prepare(RowItem({'title': 'Шина 155/65R13 Armstrong 73T'})) == '155/65R13 Armstrong 73T'


def test_tire_compose_mim_simple_size() -> None:
    strategy = TireCompose('mim_simple')
    row = RowItem({'width': '205', 'height_percent': '55', 'diameter': '16'})

    assert strategy.prepare(row) == '205/55R16'


def test_tire_compose_mim_simple_non_numeric_profile() -> None:
    strategy = TireCompose('mim_simple')
    row = RowItem({'width': '205', 'height_percent': 'R', 'diameter': '16'})

    assert strategy.prepare(row) == '205/RR16'


def test_tire_compose_mim_truck_size() -> None:
    strategy = TireCompose('mim_truck')
    row = RowItem({'width': '295', 'height_percent': '75', 'diameter': '22.5'})

    assert strategy.prepare(row) == '295/75R22.5'


@pytest.mark.parametrize(
    ('construction', 'expected'),
    [('-', '11.2-20'), ('R', '11.2R20'), (None, '11.2R20'), ('L-', '11.2R20')],
)
def test_tire_compose_mim_truck_construction(construction: str | None, expected: str) -> None:
    """диагональная шина (`-`) пишется через дефис, остальные конструкции — как прежде через R"""
    strategy = TireCompose('mim_truck')
    row = RowItem({'width': '11.2', 'diameter': '20', 'construction_type': construction})

    assert strategy.prepare(row) == expected


def test_tire_compose_four_tochki_delegates() -> None:
    strategy = TireCompose('four_tochki')
    row = RowItem({'width': '205', 'diameter': 'R18'})

    assert strategy.prepare(row) == '205R18'


@pytest.mark.parametrize(
    ('raw_size', 'diameter', 'size'),
    [('245/45r17', '17', '245/45R17'), ('P245/45zr17', 'ZR17', '245/45ZR17')],
)
def test_tire_compose_four_tochki_accepts_lowercase_radial_size(raw_size: str, diameter: str, size: str) -> None:
    row = RowItem({'title': f'{raw_size} Brand Model 99W', 'manufacturer_name': 'Brand'})

    assert TireCompose('four_tochki').prepare(row) == f'{size} Brand Model 99W'
    assert row.tire.width == '245'
    assert row.tire.height_percent == '45'
    assert row.tire.diameter == diameter


@pytest.mark.parametrize(
    ('tire_type', 'axis', 'marks', 'expected_suffix'),
    [
        ('loader', 'КаРьЕрная', 'm&s', ' M+S Карьерная'),
        ('грузовая', 'РуЛ.ось', '3pMsF', ' 3PMSF Рулевая'),
        ('легковая', 'ведущая', None, ''),
        ('loader', None, None, ''),
        ('грузовая', None, None, ''),
    ],
)
def test_tire_compose_four_tochki_season_markers_and_axis(
    tire_type: str,
    axis: str | None,
    marks: str | None,
    expected_suffix: str,
) -> None:
    row = RowItem(
        {
            'width': '11',
            'diameter': '16',
            'manufacturer_name': 'Armour',
            'model': 'TI300',
            'tire_type': tire_type,
            'axis': axis,
            'inscription_on_the_side': marks,
        },
    )

    assert TireCompose('four_tochki').prepare(row) == f'11R16 Armour TI300{expected_suffix}'


def test_disk_compose_builds_disk_title() -> None:
    strategy = DiskComposeTochki()
    row = RowItem(
        {
            'title': 'Replay HND369',
            'manufacturer_name': 'Replay',
            'model': 'HND369',
            'width': '7.5',
            'diameter': '20',
            'slot_count': '5',
            'pcd1': '114.3',
            'eet': '49.5',
            'central_diameter': '67.1',
            'color': 'MGMF',
        },
    )

    assert strategy.prepare(row) == '7.5x20 5x114.3 ET49.5 67.1 MGMF Replay HND369'


def test_fill_fields_from_title_fills_size() -> None:
    strategy = FillFieldsFromTitle()
    row = RowItem({'title': '205/55R16'})

    assert strategy.prepare(row) == '205/55R16'
    assert row.tire.width == '205'
    assert row.tire.height_percent == '55'
    assert row.tire.diameter == '16'


def test_manufacturer_from_category_prepends_name() -> None:
    strategy = ManufacturerFromCategory(lambda: 'Triangle')
    row = RowItem({'title': 'Nortec ER-218', 'price_opt': 1000})

    strategy.prepare(row)

    assert row.identity.brand == 'Triangle'
    assert row.identity.title == 'Nortec Triangle ER-218'


def test_manufacturer_from_category_maps_alias() -> None:
    strategy = ManufacturerFromCategory(lambda: 'рокбастер')
    row = RowItem({'title': 'Nomex', 'price_opt': 1000})

    strategy.prepare(row)

    assert row.identity.title == 'Nomex RockBuster'


def test_manufacturer_from_category_skips_when_present() -> None:
    strategy = ManufacturerFromCategory(lambda: 'Triangle')
    row = RowItem({'title': 'Triangle Sportex', 'price_opt': 1000})

    strategy.prepare(row)

    assert row.identity.title == 'Triangle Sportex'


@pytest.mark.parametrize('title', ['', 'Triangle'])
def test_manufacturer_from_category_can_return_brand_alone(title: str) -> None:
    strategy = ManufacturerFromCategory(lambda: 'Triangle')
    row = RowItem({'title': title, 'price_opt': 1000})

    assert strategy.prepare(row) == 'Triangle'
    assert row.identity.brand == 'Triangle'


def test_manufacturer_from_category_without_price_keeps_title() -> None:
    strategy = ManufacturerFromCategory(lambda: 'Triangle')
    row = RowItem({'title': 'Nortec ER-218'})

    strategy.prepare(row)

    assert row.identity.title == 'Nortec ER-218'


def test_title_with_aliases_replaces() -> None:
    strategy = TitleWithAliases(DefaultTitle(), {'Replay HND': 'Replay Honda'})

    assert strategy.prepare(RowItem({'title': 'Replay HND'})) == 'Replay Honda'


def test_title_with_aliases_keeps_unknown() -> None:
    strategy = TitleWithAliases(DefaultTitle(), {})

    assert strategy.prepare(RowItem({'title': 'Other'})) == 'Other'


def test_title_with_aliases_none_stays_none() -> None:
    strategy = TitleWithAliases(DefaultTitle(), {})

    assert strategy.prepare(RowItem({})) is None


def test_tire_compose_mim_simple_decimal_profile_uses_x() -> None:
    """Дробный профиль склеивается через `x`, а не через `/`."""
    strategy = TireCompose('mim_simple')
    row = RowItem({'width': '31', 'height_percent': '10.5', 'diameter': '15'})

    assert strategy.prepare(row) == '31x10.5R15'


def test_tire_compose_mim_simple_without_profile() -> None:
    """Пустой профиль не подменяется заглушкой: размер — ширина/R/диаметр."""
    strategy = TireCompose('mim_simple')
    row = RowItem({'width': '205', 'diameter': '16'})

    assert strategy.prepare(row) == '205/R16'


def test_tire_compose_mim_simple_includes_load_velocity() -> None:
    """Индекс нагрузки и скорости попадает в собранный title."""
    strategy = TireCompose('mim_simple')
    row = RowItem(
        {
            'width': '205',
            'height_percent': '55',
            'diameter': '16',
            'index_load': '91',
            'index_velocity': 'V',
        },
    )

    assert strategy.prepare(row) == '205/55R16 91V'


def test_tire_compose_mim_truck_without_optional_parts() -> None:
    """Без профиля и диаметра truck-сборка не подставляет заглушек."""
    strategy = TireCompose('mim_truck')
    row = RowItem({'width': '295'})

    assert strategy.prepare(row) == '295'


def test_tire_compose_mim_truck_includes_load_velocity() -> None:
    """Индекс нагрузки и скорости попадает в truck-title."""
    strategy = TireCompose('mim_truck')
    row = RowItem(
        {
            'width': '295',
            'height_percent': '75',
            'diameter': '22.5',
            'index_load': '152',
            'index_velocity': 'M',
        },
    )

    assert strategy.prepare(row) == '295/75R22.5 152M'


def test_tire_compose_mim_truck_includes_camera_and_axis() -> None:
    """Камерность и ось грузовой шины сохраняются в каноническом названии."""
    strategy = TireCompose('mim_truck')
    row = RowItem(
        {
            'width': '295',
            'height_percent': '75',
            'diameter': '22.5',
            'intimacy': 'tt',
            'axis': 'ведущая',
        },
    )

    assert strategy.prepare(row) == '295/75R22.5 TT Ведущая'


def test_normalize_size_chunks_empty_title_stays_empty() -> None:
    """Пустой title не превращается в заглушку."""
    assert NormalizeSizeChunks().prepare(RowItem({})) == ''


def test_normalize_size_chunks_replaces_star_only_for_size_chunk() -> None:
    """`*` → `x` только в куске, начинающемся с числа."""
    assert NormalizeSizeChunks().prepare(RowItem({'title': 'a*b'})) == 'a*b'


def test_normalize_size_chunks_pops_radius_into_width_chunk() -> None:
    """Диаметр `R…` приклеивается ко второму куску только при двух кусках."""
    assert NormalizeSizeChunks().prepare(RowItem({'title': '385/65 R22.5'})) == '385/65R22.5'


def test_disk_compose_keeps_suffix_from_original_name() -> None:
    """Хвост исходного наименования (усил.) дописывается к собранному title."""
    strategy = DiskComposeTochki()
    row = RowItem(
        {
            'title': 'Replay HND369 усил.',
            'manufacturer_name': 'Replay',
            'model': 'HND369',
            'width': '7.5',
            'diameter': '20',
            'slot_count': '5',
            'pcd1': '114.3',
            'eet': '49.5',
            'central_diameter': '67.1',
            'color': 'MGMF',
        },
    )

    assert strategy.prepare(row) == '7.5x20 5x114.3 ET49.5 67.1 MGMF Replay HND369 усил.'


def test_title_with_markers_empty_title_does_not_match_placeholder() -> None:
    """Пустое название не активирует пользовательский маркер XXXX."""
    strategy = TitleWithMarkers(DefaultTitle(), {'XXXX': {'spike': 'да'}})
    row = RowItem({})

    strategy.prepare(row)

    assert row.tire.spike is None


def test_title_with_markers_sets_fields_on_match() -> None:
    """Маркер в исходном названии проставляет незаполненные поля позиции."""
    strategy = TitleWithMarkers(DefaultTitle(), {'шип': {'season': 'зима', 'spike': 'да'}})
    row = RowItem({'title': '175/70 R13 КАМА ALGA НК-531 шипы НКШЗ, шт'})

    assert strategy.prepare(row) == '175/70 R13 КАМА ALGA НК-531 шипы НКШЗ, шт'
    assert row.tire.season == 'зима'
    assert row.tire.spike == 'да'


def test_title_with_markers_ignores_absent_marker() -> None:
    """Без маркера в названии поля не трогаются."""
    strategy = TitleWithMarkers(DefaultTitle(), {'шип': {'season': 'зима', 'spike': 'да'}})
    row = RowItem({'title': '10.00 R20 DOUBLEROAD DR-801, шт'})

    strategy.prepare(row)

    assert row.tire.season is None
    assert row.tire.spike is None


def test_title_with_markers_case_insensitive() -> None:
    """Маркер сравнивается без учёта регистра."""
    strategy = TitleWithMarkers(DefaultTitle(), {'ШИП': {'spike': 'да'}})
    row = RowItem({'title': '205/55 R16 Torero MP30 шипы 94T XL'})

    strategy.prepare(row)

    assert row.tire.spike == 'да'


def test_title_with_markers_keeps_existing_fields() -> None:
    """Уже заполненные поля маркер не перетирает."""
    strategy = TitleWithMarkers(DefaultTitle(), {'шип': {'season': 'зима', 'spike': 'да'}})
    row = RowItem({'title': 'шип', 'season': 'лето', 'spike': 'нет'})

    strategy.prepare(row)

    assert row.tire.season == 'лето'
    assert row.tire.spike == 'нет'


def test_title_with_markers_delegates_title() -> None:
    """Собранное название возвращает вложенная стратегия, а не обёртка."""
    strategy = TitleWithMarkers(NormalizeSizeChunks(), {})
    row = RowItem({'title': '10.00R20 И-281 н.с.8'})

    assert strategy.prepare(row) == '10.00R20 И-281 PR8'


def test_title_with_markers_checks_every_marker() -> None:
    """Несовпавший первый маркер не мешает следующим."""
    markers = {'липучка': {'spike': 'нет'}, 'шип': {'spike': 'да'}}
    strategy = TitleWithMarkers(DefaultTitle(), markers)
    row = RowItem({'title': '205/55 R16 Torero MP30 шипы 94T XL'})

    strategy.prepare(row)

    assert row.tire.spike == 'да'


_WINTER_MARKERS = {
    'шип': {'season': 'зима', 'spike': 'да'},
    'зимняя': {'season': 'зима'},
    'arctic': {'season': 'зима'},
    'ice knight': {'season': 'зима'},
    'winter': {'season': 'зима'},
    '(snow)': {'season': 'зима'},
}


@pytest.mark.parametrize(
    'title',
    [
        '175/80R16 Forward Arctic-511 88Q TT',
        '215/65R16 Rapid ICE KNIGHT 98T',
        '7.00R16LT Rapid Winter Defender 111/107M',
        '225/75R16 Forward Professional-153 (snow) 108R TT',
        'Forward Professional 153 а/ш 225/75R16 кам зимняя',
    ],
)
def test_winter_markers_set_season_without_spike(title: str) -> None:
    """Зимние слова (набор из `poshk.json`) дают сезон, но не шип."""
    row = RowItem({'title': title})

    TitleWithMarkers(DefaultTitle(), _WINTER_MARKERS).prepare(row)

    assert row.tire.season == 'зима'
    assert row.tire.spike is None


def test_winter_markers_keep_season_empty_for_plain_model() -> None:
    """Модель без зимнего слова остаётся без сезона: по отсутствию маркера сезон не угадываем."""
    row = RowItem({'title': '175/70R13 Rapid P309 82T'})

    TitleWithMarkers(DefaultTitle(), _WINTER_MARKERS).prepare(row)

    assert row.tire.season is None


def test_disk_compose_is_idempotent_with_brackets_in_model() -> None:
    """Скобка модели не дописывается в хвост, а повторный вызов (title-шаг дважды) не плодит её."""
    strategy = DiskComposeTochki()
    row = RowItem(
        {
            'title': '5,5x14/4x100 ET43 D60,1 R004 (Logan) BL',
            'manufacturer_name': 'RST',
            'model': 'R004 (Logan)',
            'width': '5.5',
            'diameter': '14',
            'slot_count': '4',
            'pcd1': '100',
            'eet': '43',
            'central_diameter': '60.1',
            'color': 'BL',
        },
    )
    first = strategy.prepare(row)
    row.set_field('title', first)

    assert first == '5.5x14 4x100 ET43 60.1 BL RST R004 (Logan)'
    assert strategy.prepare(row) == first
