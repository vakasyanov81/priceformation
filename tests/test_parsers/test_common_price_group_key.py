"""tests for price grouping key helpers."""

from typing import Any

import pytest

from domain.row_item.row_item import RowItem
from parsers.common_price.group_key import (
    MODEL_KEY_INDEX,
    define_intimacy,
    group_key,
    sanitize_value,
)
from parsers.common_price.model import clear_model, model_tokens


def _row(**fields: Any) -> RowItem:
    payload: dict[str, Any] = {
        'title': 'no marker',
        'type_production': 'легковая',
        'diameter': '16',
    }
    payload.update(fields)
    return RowItem(payload)


def test_sanitize_none() -> None:
    assert sanitize_value([None, 1]) == ('', '1')


@pytest.mark.parametrize(
    ('model', 'expected'),
    [
        (None, ''),
        ('', ''),
        ('КАМА-NU 701', 'nu701'),
        ('NU701', 'nu701'),
        ('NU 701', 'nu701'),
        ('A-B-C', 'abc'),
        ('PW-1', 'pw1'),
        ('PS-1', 'ps1'),
        ('CW-2', 'cw2'),
        ('CA-2', 'ca2'),
        ('Кама-1260-1', '12601'),
        ('Кама-1260-2', '12602'),
        ('Breeze (НК-132)', 'breezehk132'),
        ('BREEZE НК-132', 'breezehk132'),
        ('BluEarth-GT AE-51', 'bluearthgtae51'),
        ("N'Blue HD Plus", 'nbluehdplus'),
        ('N\u2019Fera SU1', 'nferasu1'),
        ('WP52+', 'wp52+'),
        ('Кама', ''),
        ('SNOW CROSS 2', 'snowcross2'),
        ('Snow Cross 2', 'snowcross2'),
        ('KAMAZ-X', 'kamazx'),
    ],
)
def test_clear_model(model: str | None, expected: str) -> None:
    assert clear_model(model) == expected


def test_clear_model_kama_nu_variants_match() -> None:
    assert clear_model('КАМА-NU 701') == clear_model('NU701') == clear_model('NU 701')


def test_clear_model_cyrillic_homoglyph_matches_latin() -> None:
    """В прайсе Запаски `Asimmetriсo` с кириллической `с` — та же модель, что у латинской."""
    assert clear_model('Strada Asimmetri\u0441o V-130') == clear_model('Strada Asimmetrico V-130')


def test_group_key_ignores_homoglyph_and_tl_in_title() -> None:
    """Дубль: `TL` в названии и кириллическая `с` в модели ключ не меняют."""
    with_tl = _row(title='175/70R13 Viatti Strada Asimmetrico V-130 TL 82H', model='Strada Asimmetrico V-130')
    without_tl = _row(title='175/70R13 Viatti Strada Asimmetri\u0441o V-130 82H', model='Strada Asimmetri\u0441o V-130')
    assert group_key(with_tl, {}) == group_key(without_tl, {})


def test_clear_model_ignores_punctuation_variants() -> None:
    """Скобки, дефисы и апострофы в модели разные у поставщиков, на ключ не влияют."""
    assert clear_model('Breeze (НК-132)') == clear_model('BREEZE НК-132')
    assert clear_model('AE-51') == clear_model('AE51')
    assert clear_model("N'Blue") == clear_model('Nblue')


def test_clear_model_plus_is_significant() -> None:
    """`+` отличает модель (`WP52+` — не `WP52`)."""
    assert clear_model('WP52+') != clear_model('WP52')


def test_clear_model_distinct_hyphen_suffixes() -> None:
    assert clear_model('PW-1') != clear_model('PS-1')
    assert clear_model('CW-2') != clear_model('CA-2')
    assert clear_model('Кама-1260-1') != clear_model('Кама-1260-2')


def test_clear_model_strips_manufacturer() -> None:
    assert clear_model('НКШЗ-NU701', 'НКШЗ') == 'nu701'
    assert clear_model('НКШЗ', 'НКШЗ') == ''


def test_clear_model_strips_brand() -> None:
    assert clear_model('Brand PW-1', brand='Brand') == 'pw1'


@pytest.mark.parametrize(
    ('title', 'expected'),
    [
        ('tyre TL extra', 'TL'),
        ('tyre tt extra', 'TT'),
        ('tyre TTF extra', 'TTF'),
    ],
)
def test_intimacy_from_title_word(title: str, expected: str) -> None:
    assert define_intimacy(_row(title=title)) == expected


def test_intimacy_requires_separate_word() -> None:
    assert define_intimacy(_row(title='TLextra')) is None


def test_intimacy_truck_float_diameter() -> None:
    row = _row(type_production='грузовая', diameter='22.5')
    assert define_intimacy(row) == 'TL'


def test_intimacy_truck_comma_diameter() -> None:
    row = _row(type_production='грузовая', diameter='22,5')
    assert define_intimacy(row) == 'TL'


def test_intimacy_truck_integer_diameter() -> None:
    row = _row(type_production='грузовая', diameter='22')
    assert define_intimacy(row) is None


def test_intimacy_truck_blank_diameter() -> None:
    assert define_intimacy(_row(type_production='грузовая', diameter='')) is None
    assert define_intimacy(_row(type_production='грузовая', diameter=None)) is None


def test_intimacy_not_truck_float_diameter() -> None:
    row = _row(type_production='легковая', diameter='22.5')
    assert define_intimacy(row) is None


def test_intimacy_invalid_diameter() -> None:
    row = _row(type_production='грузовая', diameter='xx')
    assert define_intimacy(row) is None


def test_group_key_hides_matching_brand() -> None:
    shared = {'manufacturer_name': 'НКШЗ', 'model': 'X'}
    same_brand = RowItem({**shared, 'brand': 'НКШЗ'})
    blank_brand = RowItem(shared)
    other_brand = RowItem({**shared, 'brand': 'Other'})

    assert group_key(same_brand) == group_key(blank_brand)
    assert group_key(same_brand) != group_key(other_brand)


def test_group_key_empty_manufacturer_and_type() -> None:
    key = group_key(_row(manufacturer_name='', type_production=''))
    assert 'xxxx' not in key


def test_group_key_type_production_lower() -> None:
    key = group_key(_row(type_production='Легковая'))
    assert 'легковая' in key
    assert 'ЛЕГКОВАЯ' not in key


def test_group_key_tl_matches_missing_intimacy() -> None:
    assert group_key(_row(intimacy='TL')) == group_key(_row())
    assert group_key(_row(title='tyre TL extra')) == group_key(_row())
    assert group_key(_row(camera_type='TL')) == group_key(_row())


def test_define_intimacy_cyrillic_homoglyph_in_title() -> None:
    """Запаска пишет `TТ` с кириллической `Т`: это та же камерность, что у латинской."""
    assert define_intimacy(_row(title='10.00R20 Кама NU903 149/146K T\u0422 НкШЗ')) == 'TT'
    assert group_key(_row(title='10.00R20 Кама NU903 T\u0422')) == group_key(_row(title='10.00R20 Кама NU903 TT'))


def test_group_key_tt_differs_from_tl() -> None:
    assert group_key(_row(intimacy='TT')) != group_key(_row(intimacy='TL'))
    assert group_key(_row(title='tyre TT extra')) != group_key(_row(title='tyre TL extra'))


def test_group_key_camera_field_and_title_match_without_diameter() -> None:
    from_field = _row(camera_type='tt', diameter=None)
    from_title = _row(title='tyre TT extra', diameter='')
    tubeless = _row(camera_type='TL', title='tyre TL extra', diameter=None)

    assert group_key(from_field) == group_key(from_title)
    assert group_key(from_field) != group_key(tubeless)
    assert group_key(tubeless) == group_key(_row(diameter=None))


def test_group_key_ttf_differs_from_tt() -> None:
    assert group_key(_row(intimacy='TTF')) != group_key(_row(intimacy='TT'))


def test_group_key_ignores_axis() -> None:
    assert group_key(_row(axis='Рулевая')) == group_key(_row())


def test_group_key_includes_cleared_model() -> None:
    assert 'nu701' in group_key(_row(model='КАМА-NU 701'))


_KAMA_ALIASES = {
    'НКШЗ': ['НК.ШЗ', 'Нк.шз', 'Кама', 'Kama'],
    'Aeolus': ['Аеолус'],
    'Triangle': [],
}


def test_group_key_nkshz_matches_kama() -> None:
    nkshz = _row(manufacturer_name='НКШЗ', model='NU701')
    kama = _row(manufacturer_name='Кама', model='NU 701')
    assert group_key(nkshz, _KAMA_ALIASES) == group_key(kama, _KAMA_ALIASES)


def test_group_key_nkshz_not_triangle() -> None:
    nkshz = _row(manufacturer_name='НКШЗ', model='NU701')
    triangle = _row(manufacturer_name='Triangle', model='NU701')
    assert group_key(nkshz, _KAMA_ALIASES) != group_key(triangle, _KAMA_ALIASES)


def test_group_key_kama_brand_same_group() -> None:
    with_brand = _row(manufacturer_name='НКШЗ', brand='Кама', model='NU701')
    without = _row(manufacturer_name='НКШЗ', model='NU701')
    assert group_key(with_brand, _KAMA_ALIASES) == group_key(without, _KAMA_ALIASES)


def test_group_key_list_alias_uses_key() -> None:
    assert 'aeolus' in group_key(_row(manufacturer_name='Aeolus'), {'Aeolus': ['Аеолус']})


def test_group_key_r_diameter_matches_plain() -> None:
    assert group_key(_row(diameter='R16')) == group_key(_row(diameter='16'))
    assert group_key(_row(diameter='ZR18')) == group_key(_row(diameter='18'))
    assert 'R16' not in group_key(_row(diameter='R16'))


def test_group_key_comma_diameter_matches_dot() -> None:
    assert group_key(_row(diameter='22,5')) == group_key(_row(diameter='22.5'))


def test_group_key_inch_outer_diameter_from_title() -> None:
    item_35 = _row(title='35X12.50R17 Maxxis Trepador', model='Trepador', width='12.50', diameter='17')
    item_33 = _row(title='33X12.50R17 Maxxis Trepador', model='Trepador', width='12.50', diameter='17')
    assert group_key(item_35) != group_key(item_33)


def test_group_key_inch_lt_suffix_and_ext_field() -> None:
    from_title = _row(title='35x12.50R17LT Maxxis', model='Trepador', width='', diameter='')
    from_field = _row(title='Maxxis Trepador', model='Trepador', width='12.5', diameter='17', ext_diameter=35)
    assert group_key(from_title) == group_key(from_field)


def test_group_key_ignores_season_and_spike() -> None:
    filled = _row(season='Зимняя', spike='Да')
    blank = _row()
    assert group_key(filled) == group_key(blank)


def test_group_key_ignores_optional_disk_fields() -> None:
    blank = _row(type_production='диск', model='Rebel')
    filled = _row(
        type_production='диск',
        model='Rebel',
        slot_count=5,
        pcd1=114.3,
        eet=40,
        central_diameter=66.6,
        color='BKF',
    )
    assert group_key(blank) == group_key(filled)


def test_group_key_disk_thickness_splits() -> None:
    thin = _row(type_production='диск', disk_thickness='13.5', model='SRW')
    thick = _row(type_production='диск', disk_thickness='15,5', model='SRW')
    assert group_key(thin) != group_key(thick)


def test_group_key_run_flat_splits() -> None:
    plain = _row(model='Scorpion Verde All-Season')
    runflat = _row(model='Scorpion Verde All-Season', run_flat='Да')
    assert group_key(plain) != group_key(runflat)


def test_group_key_run_flat_aliases_match() -> None:
    yes_flag_row = _row(model='Scorpion Verde All-Season', run_flat='YES')
    da_flag_row = _row(model='Scorpion Verde All-Season', run_flat='да')
    assert group_key(yes_flag_row) == group_key(da_flag_row)


def test_group_key_sidewall_splits() -> None:
    mud = _row(model='TRD06', inscription_on_the_side='M+S')
    winter = _row(model='TRD06', inscription_on_the_side='3PMSF')
    assert group_key(mud) != group_key(winter)


def test_group_key_tt_only_tire_splits_from_tt() -> None:
    tube = _row(camera_type='TT', title='no marker')
    tire_only = _row(camera_type='TT (только шина)', title='no marker')
    assert group_key(tube) != group_key(tire_only)


def test_group_key_camera_ttf_splits_from_tt() -> None:
    ttf = _row(camera_type='TTF', title='no marker')
    tube = _row(camera_type='TT', title='no marker')
    assert group_key(ttf) != group_key(tube)


def test_group_key_camera_tt_case_matches() -> None:
    lower = _row(camera_type='tt', title='no marker')
    upper = _row(camera_type='TT', title='no marker')
    assert group_key(lower) == group_key(upper)


_ZEPP_TITLE = '9.0x22.5 10x335 ET175 281 Sil Zepp 10/335/281/175 (16 мм) б/к'


def _zepp_disk(**fields: Any) -> RowItem:
    payload: dict[str, Any] = {
        'type_production': 'диск',
        'model': '10/335/281/175',
        'width': '9.0',
        'diameter': '22.5',
        'manufacturer_name': 'ZEPP',
        'disk_thickness': '16',
        'title': _ZEPP_TITLE,
    }
    payload.update(fields)
    return _row(**payload)


def test_group_key_disk_factory_splits() -> None:
    yz = _zepp_disk(title=f'{_ZEPP_TITLE} (YZ)')
    hap = _zepp_disk(title=f'{_ZEPP_TITLE} (HAP)')
    assert group_key(yz) != group_key(hap)


def test_group_key_disk_valve_splits() -> None:
    outer = _zepp_disk(title=f'{_ZEPP_TITLE} (HAP) alive наруж. вентиль')
    inner = _zepp_disk(title=f'{_ZEPP_TITLE} (HAP) внутр. вентиль')
    assert group_key(outer) != group_key(inner)


def test_group_key_same_disk_extras_match() -> None:
    first = _zepp_disk(title=f'{_ZEPP_TITLE} (YZ)')
    second = _zepp_disk(title=f'{_ZEPP_TITLE} (YZ)')
    assert group_key(first) == group_key(second)


def test_group_key_ignores_numeric_disk_code() -> None:
    coded = _zepp_disk(title=f'{_ZEPP_TITLE} (HAP) (5221105)')
    plain = _zepp_disk(title=f'{_ZEPP_TITLE} (HAP)')
    assert group_key(coded) == group_key(plain)


def test_group_key_passenger_disk_without_extras() -> None:
    with_model_code = _row(
        type_production='диск',
        model='Ягуар (КЛ147)',
        manufacturer_name='СКАД',
        width='5.5',
        diameter='14',
        title='5.5x14 4x98 ET38 58.6 Алмаз Скад Ягуар (КЛ147)',
    )
    same_model = _row(
        type_production='диск',
        model='Ягуар (КЛ147)',
        manufacturer_name='СКАД',
        width='5.5',
        diameter='14',
        title='5.5x14 Скад Ягуар (КЛ147)',
    )
    assert group_key(with_model_code) == group_key(same_model)


def test_group_key_exact() -> None:
    """Буквальный ключ: форма и порядок частей — контракт, а не «равны между собой»."""
    row = RowItem(
        {
            'title': '225/40R18 KAMA PRO 205 TL',
            'manufacturer_name': 'KAMA',
            'brand': 'KAMA',
            'model': 'KAMA PRO 205',
            'width': '225',
            'height_percent': '40',
            'diameter': 'ZR18',
            'type_production': 'Легковая',
            'index_velocity': 'Y',
            'index_load': '92',
        },
    )
    assert group_key(row, {}) == (
        'легковая',
        '225',
        '18',
        '',
        'Y',
        '92',
        'pro205',
        'kama',
        '',
        '',
        '',
        '',
        '',
        '',
        '',
        '',
    )


def test_group_key_exact_strips_own_brand_prefixes() -> None:
    """Бренд срезается раньше производителя: длинный префикс проверяется первым."""
    row = RowItem(
        {
            'title': '225/40R18 Cordiant Premium Cordiant B200',
            'manufacturer_name': 'Cordiant',
            'brand': 'Cordiant Premium',
            'model': 'Cordiant Premium Cordiant B200',
            'width': '225',
            'height_percent': '40',
            'diameter': '18',
            'type_production': 'Легковая',
        },
    )
    assert group_key(row, {}) == (
        'легковая',
        '225',
        '18',
        '',
        '',
        '',
        'b200',
        'cordiant',
        '',
        'cordiant premium',
        '',
        '',
        '',
        '',
        '',
        '',
    )


def test_group_key_exact_blank_row() -> None:
    """Пустая строка без размеров в title: все части ключа — пустые строки."""
    assert group_key(RowItem({'title': 'no marker'}), {}) == ('',) * 16


@pytest.mark.parametrize(
    ('fields', 'expected'),
    [
        ({'intimacy': 'tt'}, 'TT'),
        ({'intimacy': 'ttf'}, 'TTF'),
        ({'title': 'tyre tt extra'}, 'TT'),
        ({'camera_type': 'ttf'}, 'TTF'),
        ({'camera_type': 'только шина'}, 'TT-ONLY'),
        ({'camera_type': 'tl'}, ''),
        ({'intimacy': 'tl'}, ''),
    ],
)
def test_group_key_camera_part(fields: dict[str, Any], expected: str) -> None:
    """Камерность приводится к верхнему регистру и попадает в свою часть ключа."""
    assert group_key(_row(**fields), {})[10] == expected


def test_group_key_uses_passed_aliases_and_empty_by_default() -> None:
    """Карта алиасов приходит аргументом; без неё — пустая, файлы не читаются."""
    aliases = {'ZZZTEST': {'aliases': [], 'group': 'zzz-canon'}}
    assert group_key(_row(manufacturer_name='ZZZTEST'), aliases)[7] == 'zzz-canon'
    assert group_key(_row(manufacturer_name='ZZZTEST'))[7] == 'zzztest'


def test_clear_model_applies_prefixes_longest_first() -> None:
    """Префиксы применяются от длинного к короткому, а не в алфавитном порядке."""
    assert clear_model('AABCD ZZ 205', 'ZZ', 'AABCD') == '205'


@pytest.mark.parametrize(
    ('title', 'valve'),
    [
        ('425/85R21 Nortec TR-184-1 156J 18PR TT с вентилем РК-5А-145 (15)', 'с вент'),
        ('425/85R21 Nortec TR-184-1 156J 18PR TT', ''),
    ],
)
def test_group_key_splits_valve(title: str, valve: str) -> None:
    """«С вентилем» в названии — последняя часть ключа: шина с вентилем и без — разные товары."""
    row = RowItem({'title': title, 'type_production': 'легковая'})

    assert group_key(row, {})[-1] == valve


def test_group_key_ignores_xl() -> None:
    """XL в ключ не входит: Мим и Форточки его не пишут, а цены те же — это одна шина."""
    plain = RowItem({'title': '245/45R20 Compasal Winter Stud 103T', 'type_production': 'легковая'})
    reinforced = RowItem({'title': '245/45R20 Compasal Winter Stud 103T XL', 'type_production': 'легковая'})

    assert group_key(plain, {}) == group_key(reinforced, {})


def test_model_key_index_points_to_cleared_model() -> None:
    """Группировщик подменяет модель в ключе по `MODEL_KEY_INDEX`: индекс обязан указывать на неё."""
    row = _row(model='КАМА-NU 701', manufacturer_name='НКШЗ')
    assert group_key(row, {})[MODEL_KEY_INDEX] == 'nu701'


@pytest.mark.parametrize(
    ('model', 'expected'),
    [
        (None, ()),
        ('', ()),
        ('Gravity SUV', ('gravity', 'suv')),
        ('Breeze (НК-132)', ('breeze', 'hk132')),
        ('НК-241 GRANT', ('hk241', 'grant')),
        ("N'Blue HD Plus", ('nblue', 'hd', 'plus')),
    ],
)
def test_model_tokens(model: str | None, expected: tuple[str, ...]) -> None:
    assert model_tokens(model) == frozenset(expected)


def test_model_tokens_strip_brand_prefix() -> None:
    assert model_tokens('Кама Alga НК-531', 'Кама') == frozenset(('alga', 'hk531'))


def test_model_tokens_strip_separate_brand_prefix() -> None:
    assert model_tokens('Alga НК-531', 'Кама', 'Alga') == frozenset(('hk531',))


@pytest.mark.parametrize('layering', ['8', '8PR', 'PR8', 8])
def test_group_key_layering_written_differently_is_same_group(layering: Any) -> None:
    """слойность `8`, `8PR`, `PR8` — одна шина: ключ берёт каноническое `8PR`, а не сырое поле"""
    assert group_key(_row(layering=layering)) == group_key(_row(layering='8PR'))


def test_group_key_different_layering_is_different_group() -> None:
    assert group_key(_row(layering='8')) != group_key(_row(layering='10'))


def test_model_tokens_transliterate_cyrillic_words() -> None:
    """`Бел-298` — кириллическая запись `BEL-298`: слова для слияния моделей совпадают."""
    assert model_tokens('Бел-298') == model_tokens('BEL-298') == frozenset(('bel298',))


@pytest.mark.parametrize('type_production', ['Спецшина', 'Грузовая шина'])
def test_group_key_layering_ignored_for_special_and_truck(type_production: str) -> None:
    """у спецшины и грузовой слойность не в ключе: `162A6 TT` и `162A6 12PR TT` — одна группа"""
    with_layering = _row(type_production=type_production, layering='12')
    assert group_key(with_layering) == group_key(_row(type_production=type_production))
    assert group_key(with_layering) == group_key(_row(type_production=type_production, layering='16'))
