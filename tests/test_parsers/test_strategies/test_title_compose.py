"""Обёртка `title.compose`: название шины из полей позиции в каноническом порядке."""

from collections.abc import Callable
from unittest.mock import MagicMock

import pytest

from domain.row_item.row_item import RowItem
from parsers.base_parser.alias_container import AliasContainer
from parsers.base_parser.base_finder import BaseFinder
from parsers.strategies.normalize import NormalizeTitle
from parsers.strategies.title import DiskComposeTochki
from parsers.strategies.title_compose import TitleFromFields, titles_not_composed_message
from parsers.strategies.title_params import ParamsFromTitle
from parsers.strategies.title_registry import make_title_strategy
from parsers.strategies.tube_title import compose_tube_title_from_text
from parsers.vendor_config.slot_configs import TitleConfig

_FINDER = BaseFinder(
    AliasContainer(
        {
            'Ikon Tyres': ('ikon (nokian tyres)',),
            'Nokian': ('nokian tyres',),
            'Nordman': (),
            'Gislaved': (),
            'Cordiant': (),
            'Bridgestone': (),
        },
    ),
)

_PROVIDER = MagicMock(config_file=MagicMock(return_value='/nonexistent/aliases.json'))


def _probe(title: str | None) -> str | None:
    """Производитель по алиасам — тем же поиском, что и ``ManufacturerFinder``."""
    return _FINDER.find_word_in_title(title)[0]


def _compose(row: RowItem) -> str | None:
    return TitleFromFields(ParamsFromTitle(NormalizeTitle()), _probe).prepare(row)


@pytest.mark.parametrize(
    ('fields', 'expected'),
    [
        pytest.param(
            {
                'title': '205/50R17 Kumho WinterCraft Ice WI32 93 T XL шип',
                'manufacturer_name': 'Kumho',
                'model': 'WinterCraft Ice WI32',
                'index_load': '93',
                'index_velocity': 'T',
            },
            '205/50R17 Kumho WinterCraft Ice WI32 93T XL',
            id='zapaska-load-and-speed-in-columns-spike-dropped',
        ),
        pytest.param(
            {
                'title': '255/35R19 Ikon (Nokian Tyres) Autograph Ice 9 96T XL шип',
                'manufacturer_name': 'Ikon (Nokian Tyres)',
                'model': 'Autograph Ice 9',
            },
            '255/35R19 Ikon Tyres Autograph Ice 9 96T XL',
            id='zapaska-owner-dropped-when-brand-is-canonical',
        ),
        pytest.param(
            {'title': '275/45R20 Gislaved ArcticControl 110T XL FR', 'model': 'ArcticControl'},
            '275/45R20 Gislaved ArcticControl 110T XL',
            id='zapaska-model-from-column-drops-fr',
        ),
        pytest.param(
            {'title': '17.5-25 Rockbuster H108C E3/L3 28PR TT (прерывистая волна)'},
            '17.5-25 Rockbuster H108C E3/L3 28PR TT',
            id='pioner-description-in-brackets-dropped',
        ),
        pytest.param(
            {'title': '285/70R19.5 Triangle TRD02 146/144L 18PR TL ведущая'},
            '285/70R19.5 Triangle TRD02 146/144L 18PR TL Ведущая',
            id='pioner-axis-from-dictionary-truck-keeps-tl',
        ),
        pytest.param(
            {'title': '195/75 R16C Triangle TRIN LL01 8PR 107/105Q'},
            '195/75R16C Triangle TRIN LL01 107/105Q 8PR',
            id='autosnab-space-before-r-and-order',
        ),
        pytest.param(
            {
                'title': '295/80R22.5 Blackhawk (Sailun Group Co., LTD) BDR75 TL M+S 3PMSF 152/149M 18PR',
                'model': 'BDR75',
            },
            '295/80R22.5 Blackhawk BDR75 152/149M 18PR TL M+S 3PMSF',
            id='autosnab-sidewall-marks-kept-owner-dropped',
        ),
        pytest.param(
            {'title': '265/70R16 Sailun Ice Blazer WST3 TL 112T шип'},
            '265/70R16 Sailun Ice Blazer WST3 112T TL',
            id='passenger-tl-kept',
        ),
        pytest.param(
            {'title': '31X10.50R15LT Maxxis Bighorn MT-764 109Q'},
            '31x10.5R15LT Maxxis Bighorn MT-764 109Q',
            id='inch-radial-size',
        ),
        pytest.param(
            {
                'title': '245/35R21 Hankook Ventus S1 evo 3 K127B Run-Flat 96Y XL',
                'model': 'Ventus S1 evo3 K127B',
            },
            '245/35R21 Hankook Ventus S1 evo3 K127B 96Y XL RunFlat',
            id='run-flat-from-title',
        ),
        pytest.param(
            {
                'title': '315/35R20 Maxxis Victra Run-Flat M36+ 110W',
                'model': 'Victra Run-Flat M36+',
            },
            '315/35R20 Maxxis Victra Run-Flat M36+ 110W',
            id='run-flat-already-in-model-not-repeated',
        ),
    ],
)
def test_compose_tire_title(fields: dict[str, str], expected: str) -> None:
    assert _compose(RowItem(fields)) == expected


@pytest.mark.parametrize(
    ('raw', 'expected'),
    [
        (
            '175/70R13    Gislaved (Bridgestone) SpikeControl  82T шип',
            '175/70R13 Gislaved (Bridgestone) SpikeControl 82T',
        ),
        (
            '175/70R13    Cordiant (Bridgestone) Sno-Max 7000  82T шип',
            '175/70R13 Cordiant (Bridgestone) Sno-Max 7000 82T',
        ),
    ],
)
def test_owner_in_brackets_stays_in_title_and_is_not_the_brand(raw: str, expected: str) -> None:
    """Владелец в скобках остаётся в названии, но брендом становится слово перед скобками."""
    title = _compose(RowItem({'title': raw}))

    assert title == expected
    assert _probe(title) == expected.split()[1]


def test_column_first_unknown_manufacturer_drops_owner_without_placeholder() -> None:
    """Владелец в скобках удаляется из неизвестной колонки без вставки служебного текста."""
    composer = TitleFromFields(ParamsFromTitle(NormalizeTitle()), _ikon_probe, column_first=True)
    row = RowItem({'title': '205/55R16 Foo Bar 91V', 'manufacturer_name': 'Unknown (Bridgestone)'})

    assert composer.prepare(row) == '205/55R16 Unknown Bar 91V'


def test_brand_without_probe_comes_from_manufacturer_field_then_title() -> None:
    with_field = RowItem({'title': '205/55R16 Foo Bar 91V', 'manufacturer_name': 'Baz'})
    without_field = RowItem({'title': '205/55R16 Foo Bar 91V'})

    assert TitleFromFields(NormalizeTitle()).prepare(with_field) == '205/55R16 Baz Bar 91V'
    assert TitleFromFields(NormalizeTitle()).prepare(without_field) == '205/55R16 Foo Bar 91V'


def test_compose_is_stable_on_second_pass() -> None:
    """Название собирается дважды (обогащение и шаг pipeline): второй проход ничего не меняет."""
    row = RowItem(
        {
            'title': '10.00R20 ИД-304 У-4 18PR 154/149J TT Кама',
            'manufacturer_name': 'Кама',
            'model': 'ИД-304 У-4',
        },
    )

    first = _compose(row)
    row.set_field('title', first)
    second = _compose(row)

    assert first == second == '10.00R20 Кама ИД-304 У-4 154/149J 18PR TT'


def test_fields_win_over_parsed_title() -> None:
    """Заполненные поля главнее разбора названия: слойность, камерность и ось (индексы название и так перебивает)."""
    row = RowItem(
        {
            'title': '11R22.5 Taitong HS103 146/143M 16PR TL',
            'layering': 'PR18',
            'intimacy': 'TT',
            'axis': 'прицепная',
        },
    )

    assert _compose(row) == '11R22.5 Taitong HS103 146/143M 18PR TT Прицепная'


def test_sidewall_marks_and_run_flat_column_stay_in_title() -> None:
    """Свойства шины из отдельных полей не теряются при канонической сборке."""
    row = RowItem(
        {
            'title': '285/70R19.5 Triangle TRD02 146/144L 18PR TL ведущая',
            'inscription_on_the_side': 'XL M+S 3PMSF',
            'run_flat': 'да',
        },
    )

    assert _compose(row) == '285/70R19.5 Triangle TRD02 146/144L XL 18PR TL M+S 3PMSF RunFlat Ведущая'


@pytest.mark.parametrize(
    'title',
    ['Уплотнительное кольцо 6x70'],
)
def test_not_a_tire_is_left_alone(title: str) -> None:
    """Кольцо не шина: название не меняется, пометки «не собрано» нет."""
    row = RowItem({'title': title})

    assert _compose(row) == title
    assert row.vendor.title_not_composed is None


def test_unparsable_tire_keeps_supplier_text_and_is_marked() -> None:
    """Размер в полях есть, а в названии не разобрался: остаётся текст поставщика, позиция помечена для статистики."""
    row = RowItem({'title': '215/40ZR18 Maxxis Victra Sport VS5 89Y', 'width': '215', 'diameter': '18'})

    assert _compose(row) == '215/40ZR18 Maxxis Victra Sport VS5 89Y'
    assert row.vendor.title_not_composed is True


def test_empty_title_is_passed_through() -> None:
    row = RowItem({})

    assert TitleFromFields(NormalizeTitle()).prepare(row) is None
    assert row.vendor.title_not_composed is None


@pytest.mark.parametrize(
    ('count', 'expected'),
    [
        (0, ''),
        (3, 'Название шины, диска, камеры или ленты не собрано из полей (оставлен текст поставщика), позиций: 3'),
    ],
)
def test_titles_not_composed_message(count: int, expected: str) -> None:
    assert titles_not_composed_message(count) == expected


def test_compose_flag_builds_wrapper_that_composes() -> None:
    """Флаг `compose` конфига оборачивает стратегию: она собирает название по полям, разобранным из названия."""
    config = TitleConfig(strategy='normalize_title', params_from_title=True, compose=True)
    row = RowItem({'title': '195/75 R16C Triangle TRIN LL01 8PR 107/105Q', 'manufacturer_name': 'Triangle'})

    strategy = make_title_strategy(config, 'zapaska.json → title', config_provider=_PROVIDER)

    assert isinstance(strategy, TitleFromFields)
    assert strategy.prepare(row) == '195/75R16C Triangle TRIN LL01 107/105Q 8PR'


def _zapaska_disk(title: str, **fields: str) -> RowItem:
    """Диск Запаски: размер, крепёж, ET, DIA и цвет приходят колонками прайса, название — текст поставщика."""
    return RowItem({'title': title, 'type_production': 'Диск', **fields})


def test_disk_is_composed_from_fields_in_canonical_order() -> None:
    """Диск Запаски собирается как диск Форточек: размер, крепёж, ET, DIA, цвет, бренд, модель."""
    row = _zapaska_disk(
        '15 СКАД Порту 6.0*15 4*98 ET35 D58.6 графит',
        manufacturer_name='СКАД',
        model='Порту',
        width='6.0',
        diameter='15',
        slot_count='4',
        pcd1='98',
        eet='35',
        central_diameter='58.6',
        color='графит',
    )

    assert _compose(row) == '6.0x15 4x98 ET35 58.6 Графит СКАД Порту'


def test_disk_title_has_no_dia_letter_and_color_starts_with_capital() -> None:
    """`D58.5` из названия поставщика не попадает в DIA, цвет пишется с заглавной, остальные буквы цвета не меняются."""
    row = _zapaska_disk(
        '14 КиК Флэш 5.0*14 4*98 ET35 D58.5 дарк платинум',
        manufacturer_name='КиК',
        model='Флэш',
        width='5.0',
        diameter='14',
        slot_count='4',
        pcd1='98',
        eet='35',
        central_diameter='58.5',
        color='дарк платинум',
    )

    assert _compose(row) == '5.0x14 4x98 ET35 58.5 Дарк платинум КиК Флэш'


def test_disk_title_keeps_suffix_from_supplier_text() -> None:
    """Хвост поставщика (усиление) дописывается к собранному названию."""
    row = _zapaska_disk(
        '16 Replay HND369 7.5*16 5*114.3 ET49.5 D67.1 MGMF усил.',
        manufacturer_name='Replay',
        model='HND369',
        width='7.5',
        diameter='16',
        slot_count='5',
        pcd1='114.3',
        eet='49.5',
        central_diameter='67.1',
        color='MGMF',
    )

    assert _compose(row) == '7.5x16 5x114.3 ET49.5 67.1 MGMF Replay HND369 усил.'


@pytest.mark.parametrize('compose', [_compose, DiskComposeTochki().prepare])
def test_disk_model_brackets_are_not_duplicated_in_suffix(compose: Callable[[RowItem], str | None]) -> None:
    """Обе стратегии сохраняют толщину и включают скобки модели только один раз."""
    row = _zapaska_disk(
        '5,5x14/4x100 ET43 D60,1 R004 (Logan) BL (12,5   мм) (ABC)',
        manufacturer_name='RST',
        model='R004 (Logan)',
        width='5.5',
        diameter='14',
        slot_count='4',
        pcd1='100',
        eet='43',
        central_diameter='60.1',
        color='BL',
    )

    assert compose(row) == '5.5x14 4x100 ET43 60.1 BL RST R004 (Logan) (12.5 мм) (ABC)'
    assert row.disk.disk_thickness == '12.5'


def test_disk_without_prepared_title_or_required_fields_keeps_empty_title() -> None:
    row = _zapaska_disk('Диск 6.0x15 4x98 ET35', width='6.0', diameter='15')
    strategy = TitleFromFields(MagicMock(prepare=MagicMock(return_value=None)))

    assert strategy.prepare(row) == ''
    assert row.vendor.title_not_composed is True


def test_disk_without_model_keeps_supplier_text_and_is_marked() -> None:
    """Без модели диск собрать нельзя: остаётся текст поставщика, позиция помечена для статистики."""
    row = _zapaska_disk('Диск 6.0x15 4x98 ET35', manufacturer_name='СКАД', width='6.0', diameter='15')

    assert _compose(row) == 'Диск 6.0x15 4x98 ET35'
    assert row.vendor.title_not_composed is True


def test_compose_flag_composes_disk_section() -> None:
    """Слот `compose` у секции дисков собирает название диска, а не только шины."""
    config = TitleConfig(strategy='normalize_title', params_from_title=True, compose=True)
    row = _zapaska_disk(
        '15 СКАД Порту 6.0*15 4*98 ET35 D58.6 графит',
        manufacturer_name='СКАД',
        model='Порту',
        width='6.0',
        diameter='15',
        slot_count='4',
        pcd1='98',
        eet='35',
        central_diameter='58.6',
        color='графит',
    )

    assert (
        make_title_strategy(config, 'zapaska.json → title', config_provider=_PROVIDER).prepare(row)
        == '6.0x15 4x98 ET35 58.6 Графит СКАД Порту'
    )


@pytest.mark.parametrize(
    ('title', 'expected'),
    [
        ('Автокамера 11.2-20', 'Камера 11.2-20'),
        ('Ободная лента 20.5-25', 'Ободная лента 20.5-25'),
        ('Автокамера 175/185-16 Ecotech', 'Камера 175/185-16 Nordman'),
    ],
)
def test_tube_is_composed_from_size(title: str, expected: str) -> None:
    """Камера и лента получают канонический префикс и размер; бренд ищет probe в тексте."""
    row = RowItem({'title': title})

    def ecotech_probe(text: str | None) -> str | None:
        return 'Nordman' if 'Ecotech' in (text or '') else None

    assert TitleFromFields(ParamsFromTitle(NormalizeTitle()), ecotech_probe).prepare(row) == expected
    assert row.vendor.title_not_composed is None


def test_tube_profile_and_valve_are_composed_without_probe() -> None:
    """Профиль камеры и вентиль сохраняются даже без детектора производителя."""
    title = 'Автокамера 12.5/80-18 с вентилем ЛК'
    row = RowItem({'title': title})

    assert compose_tube_title_from_text(row, title) == 'Камера 12.5/80-18 с вентилем'
    assert TitleFromFields(NormalizeTitle()).prepare(row) == 'Камера 12.5/80-18 с вентилем'


def test_tube_without_size_keeps_supplier_text_and_is_marked() -> None:
    """Камера без размера (`УК-14-02 ОШЗ`) остаётся текстом поставщика и считается в «не собрано»."""
    row = RowItem({'title': 'Камера УК-14-02 ОШЗ'})

    assert _compose(row) == 'Камера УК-14-02 ОШЗ'
    assert row.vendor.title_not_composed is True


_NORDMAN_TITLE = '195/55R15 89R XL Nordman RS2 (Character Snow 2) TL'


_IKON_FINDER = BaseFinder(AliasContainer({'Ikon Tyres': ('ikon',), 'Nordman': ()}))


def _ikon_probe(title: str | None) -> str | None:
    return _IKON_FINDER.find_word_in_title(title)[0]


def _nordman_row(manufacturer: str) -> RowItem:
    return RowItem(
        {'title': _NORDMAN_TITLE, 'manufacturer_name': manufacturer, 'model': 'Nordman RS2 (Character Snow 2)'},
    )


def test_title_owner_is_kept_without_model_column() -> None:
    """Известный владелец из названия сохраняется при отсутствии колонки модели."""
    row = RowItem({'title': '175/70R13 Gislaved (Bridgestone) SpikeControl 82T'})

    assert TitleFromFields(NormalizeTitle(), _probe).prepare(row) == '175/70R13 Gislaved (Bridgestone) SpikeControl 82T'


def test_owner_is_removed_when_brand_is_canonicalized() -> None:
    """После канонизации бренда владелец из модели удаляется, а не остаётся повторно в модели."""
    row = RowItem({'title': '205/55R16 Ikon Bar 91V', 'model': '(Nokian) Bar'})

    def probe(text: str | None) -> str | None:
        if text == '(Nokian)':
            return 'Nokian'
        return 'Ikon Tyres' if text and 'Ikon' in text else None

    assert TitleFromFields(NormalizeTitle(), probe).prepare(row) == '205/55R16 Ikon Tyres Bar 91V'


def test_column_first_brand_comes_from_manufacturer_column() -> None:
    """Колонка `Ikon` приоритетнее модели `Nordman` из названия: бренд — Ikon Tyres, модель остаётся целой."""
    composer = TitleFromFields(ParamsFromTitle(NormalizeTitle()), _ikon_probe, column_first=True)

    title = composer.prepare(_nordman_row('Ikon'))

    assert title == '195/55R15 Ikon Tyres Nordman RS2 (Character Snow 2) 89R XL TL'


def test_column_first_brand_from_title_when_column_empty() -> None:
    """Колонка пуста — производителя определяет поиск по названию."""
    composer = TitleFromFields(ParamsFromTitle(NormalizeTitle()), _ikon_probe, column_first=True)

    title = composer.prepare(_nordman_row(''))

    assert title == '195/55R15 Nordman Nordman RS2 (Character Snow 2) 89R XL TL'


def test_column_first_brand_falls_back_without_known_manufacturer() -> None:
    """При пустой колонке бренд берётся из разбора, при неизвестной — сохраняется текст колонки."""
    composer = TitleFromFields(ParamsFromTitle(NormalizeTitle()), _ikon_probe, column_first=True)

    assert composer.prepare(RowItem({'title': '205/55R16 Foo Bar 91V'})) == '205/55R16 Foo Bar 91V'
    assert composer.prepare(RowItem({'title': '205/55R16 Ikon Bar 91V'})) == '205/55R16 Ikon Tyres Bar 91V'
    row = RowItem({'title': '205/55R16 Foo Bar 91V', 'manufacturer_name': 'Unknown'})
    assert composer.prepare(row) == '205/55R16 Unknown Bar 91V'
