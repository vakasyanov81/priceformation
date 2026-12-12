"""RowEnricher: отсев и подготовка строк на заглушках сервисов — без BaseParser."""

import logging
import re
from typing import NamedTuple
from unittest.mock import MagicMock, patch

import pytest

from domain.row_item.row_item import RowItem
from parsers.base_parser.parse_statistic import ParserStats
from parsers.base_parser.row_enricher import RowEnricher, make_row_enricher
from parsers.base_parser.strategy_hooks import StrategyHooks
from parsers.common_price.grouper import CommonPriceGrouper
from parsers.strategies.homoglyphs import HomoglyphFix

_SUPPLIER = 'Поставщик'
_START_ROW = 3
_TITLE = '205/55R16 Test'
_BAD_TITLE = 'bad'


class _Setup(NamedTuple):
    enricher: RowEnricher
    titles: MagicMock
    categories: MagicMock
    manufacturers: MagicMock
    stats: ParserStats


def _setup() -> _Setup:
    settings = MagicMock()
    settings.title.return_value = _SUPPLIER
    settings.parser_params.return_value.start_row = _START_ROW
    settings.parser_params.return_value.supplier.name = _SUPPLIER
    titles = MagicMock()
    titles.is_valid_title.side_effect = lambda title: bool(title) and title != _BAD_TITLE
    categories = MagicMock()
    manufacturers = MagicMock()
    stats = ParserStats()
    enricher = RowEnricher(settings, titles, categories, manufacturers, stats)
    return _Setup(enricher, titles, categories, manufacturers, stats)


def test_enrich_runs_services_and_sets_service_fields() -> None:
    setup = _setup()
    row = RowItem({'title': _TITLE, 'season': 'зима', 'spike': 'ш.'})

    assert setup.enricher.enrich([row]) == [row]

    setup.titles.set_prepared_title.assert_called_once_with(row)
    setup.manufacturers.apply_manufacturer.assert_called_once_with(row)
    setup.categories.lookup.correction_category.assert_called_once_with(row)
    assert row.vendor.supplier_name == _SUPPLIER
    assert row.tire.spike == 'Да'
    assert row.tire.season == 'Зимняя'


@pytest.mark.parametrize(
    ('season', 'source_title', 'expected'),
    [
        (None, 'Шина MODEL-W', 'Зимняя'),
        (None, 'Шина MODEL-S', 'Летняя'),
        ('лето', 'Шина MODEL-W', 'Летняя'),
        ('ЗИМА', 'Шина MODEL-S', 'Зимняя'),
        ('Всесезонная', 'Шина MODEL-W', 'Всесезонная'),
        (None, 'Шина без модели', ''),
    ],
)
def test_factory_passes_model_seasons_to_enrichment(
    season: str | None, source_title: str, expected: str | None
) -> None:
    settings = MagicMock()
    title_filter = MagicMock()
    title_filter.get_prepared_title.return_value = 'Собранное название'
    hooks = StrategyHooks(
        find_manufacturer_on_enrich=False,
        model_seasons=((re.compile('model-w'), 'Зимняя'), (re.compile('model-s'), 'Летняя')),
    )
    enricher = make_row_enricher(settings, ParserStats(), hooks, title_filter)
    row = RowItem({'title': source_title, 'season': season})

    assert enricher.enrich([row]) == [row]
    assert row.identity.title == 'Собранное название'
    assert row.tire.season == expected


@pytest.mark.parametrize(
    ('first', 'second', 'dispute', 'second_display'),
    [
        ('да', 'нет', 'шип', ''),
        ('yes', 'no', 'шип', ''),
        ('ш.', 'нет', 'шип', ''),
        ('да', None, None, ''),
        ('да', 'yes', None, 'Да'),
    ],
)
def test_grouping_keeps_explicit_spike_conflict_after_enrichment(
    first: str, second: str | None, dispute: str | None, second_display: str
) -> None:
    product = {'title': _TITLE, 'model': 'Test'}
    rows = [RowItem(dict(product, spike=spike)) for spike in (first, second)]
    enriched = _setup().enricher.enrich(rows)

    grouped = CommonPriceGrouper(enriched).get_double_row_items()

    assert grouped == rows
    assert [row.duplicate.disputed for row in grouped] == [dispute, dispute]
    assert [row.to_dict()['spike'] for row in grouped] == ['Да', second_display]


def test_enrich_accumulates_homoglyph_statistics_across_rows() -> None:
    setup = _setup()
    rows = [RowItem({'title': _TITLE}) for _ in range(3)]
    fixes = (
        HomoglyphFix(fixed=[('R16С', 'R16C'), ('ЕТ35', 'ET35')]),
        HomoglyphFix(suspects=['АБВabc']),
        HomoglyphFix(),
    )

    with patch('parsers.base_parser.row_enricher.fix_row_homoglyphs', side_effect=fixes):
        assert setup.enricher.enrich(rows) == rows

    assert setup.stats.homoglyph_fixes == 2
    assert setup.stats.homoglyph_suspects == 1


def test_enrich_drops_invalid_title_and_counts_only_non_empty() -> None:
    setup = _setup()
    kept = RowItem({'title': _TITLE})

    dropped = [RowItem({'title': _BAD_TITLE}), RowItem({})]

    assert setup.enricher.enrich([*dropped, kept]) == [kept]
    assert setup.stats.black_list_skips == 1


def test_enrich_logs_title_error_with_row_number(caplog: pytest.LogCaptureFixture) -> None:
    setup = _setup()
    setup.titles.set_prepared_title.side_effect = ValueError('boom')

    with caplog.at_level(logging.ERROR):
        assert setup.enricher.enrich([RowItem({'title': _TITLE})]) == []

    assert f'(№ {_START_ROW})' in caplog.text
    assert _SUPPLIER in caplog.text


def test_enrich_drops_rows_with_parse_errors(caplog: pytest.LogCaptureFixture) -> None:
    setup = _setup()
    broken = RowItem({'title': _TITLE, 'rest_count': 'много'})

    with caplog.at_level(logging.ERROR):
        assert setup.enricher.enrich([broken]) == []

    assert f'(№ {_START_ROW})' in caplog.text
    assert _SUPPLIER in caplog.text


def test_keep_requires_price_when_rest_present() -> None:
    setup = _setup()
    priced = RowItem({'title': _TITLE, 'rest_count': 5, 'price_opt': 100})
    no_price = RowItem({'title': _TITLE, 'rest_count': 5})
    blacklisted = RowItem({'title': _BAD_TITLE, 'rest_count': 5, 'price_opt': 100})

    assert setup.enricher.keep([priced, no_price, blacklisted]) == [priced]
    assert setup.stats.black_list_skips == 1
