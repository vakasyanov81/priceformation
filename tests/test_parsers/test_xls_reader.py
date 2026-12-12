"""
tests parse xlsx file
"""

from pathlib import Path
from typing import Any

import pytest
from xlsxwriter import Workbook

from domain.config_context import get_config_provider
from domain.exceptions import CoreExceptionError
from parsers.xls_reader import MaxRowsReachedError, ParamsHelper, XlsReader, read_raw_tables
from parsers.xls_reader_row import __SKIPPED_EMPTY_ROW__

_PROJECT_ROOT = get_config_provider().project_root
_FILE_PATH = f'{_PROJECT_ROOT}/tests/test_parsers/fixtures/price.xlsx'
_OLD_FILE_PATH = f'{_PROJECT_ROOT}/tests/test_parsers/fixtures/price_old.xls'
_PIONER_FILE_PATH = f'{_PROJECT_ROOT}/tests/test_parsers/fixtures/price_pioner.xlsx'
_PARSE_PARAMS = {'start_row': 1, 'columns': {0: 'col_0', 1: 'col_1'}}

_PIONER_PARSE_PARAMS = {
    'start_row': 12,
    'columns': {1: 'c1', 2: 'c2', 4: 'c4', 5: 'c5'},
}


class _EmptyBook:
    """Книга без вкладок для проверки ошибки sheets()."""

    def __init__(self) -> None:
        self.sheet_names: list[str] = []


SHEET_1 = [
    {'col_0': 87674341266.0, 'col_1': 'CROSSLEADER  225/40/18  Y 92 DSU02'},
    {
        'col_0': 88538061200.0,
        'col_1': 'HIFLY  185/60/14  T 82 Win-turi 212  старше 3-х лет',
    },
]

SHEET_2 = [
    {'col_0': 89311526789.0, 'col_1': 'GoodNord 315/70R22.5 BAND'},
    {'col_0': 89217774527.0, 'col_1': 'GoodNord 315/70R22.5'},
]

SHEET_3 = [
    {
        'col_0': 86015679120.0,
        'col_1': 'LEMMERZ  11,75\\R22,5 10*335 ET0  d281  [2920687 alive]',
    },
    {
        'col_0': 86348478178.0,
        'col_1': 'LEMMERZ  11,75\\R22,5 10*335 ET120  d281  [2920695 alive]',
    },
]


def make_reader() -> XlsReader:
    """make reader"""
    return XlsReader.get_instance(_FILE_PATH, _PARSE_PARAMS)


def make_old_reader() -> XlsReader:
    """make old reader"""
    return XlsReader.get_instance(_OLD_FILE_PATH, _PARSE_PARAMS)


@pytest.mark.parametrize(
    'sheets, rows_count, expected_rows, reader',
    [
        ([0], 2, SHEET_1, make_reader()),
        ([0, 1], 4, SHEET_1 + SHEET_2, make_reader()),
        ([0, 1, 2], 6, SHEET_1 + SHEET_2 + SHEET_3, make_reader()),
        ([0], 2, SHEET_1, make_old_reader()),
        ([0, 1], 4, SHEET_1 + SHEET_2, make_old_reader()),
        ([0, 1, 2], 6, SHEET_1 + SHEET_2 + SHEET_3, make_old_reader()),
    ],
)
def test_xls_rows_count_and_result(sheets: Any, rows_count: Any, expected_rows: Any, reader: Any) -> None:
    """test rows count and result"""
    parse_res = reader.parse(sheets)

    assert len(parse_res) == rows_count
    assert reader.skipped_empty_rows == __SKIPPED_EMPTY_ROW__
    assert parse_res == expected_rows


def test_xlsx_with_skipped_first_column() -> None:
    """test rows count and result"""
    reader = XlsReader.get_instance(_PIONER_FILE_PATH, _PIONER_PARSE_PARAMS)
    parse_res = reader.parse([0])

    assert len(parse_res) == 2
    assert parse_res[0] == {
        'c1': 'Автокамера 16.9-24',
        'c2': 5000.0,
        'c4': 16.0,
        'c5': '',
    }
    assert parse_res[1] == {
        'c1': 'Автокамера 16.9-28',
        'c2': 5500.0,
        'c4': 16.0,
        'c5': '',
    }


def test_xls_reader_stores_parse_params() -> None:
    reader = make_reader()
    assert reader.reader_params.columns == _PARSE_PARAMS['columns']
    assert reader.reader_params.start_row == _PARSE_PARAMS['start_row']
    assert reader.cur_row == 0
    assert reader.skipped_empty_rows == 0


def _row_reader(**reader_params: Any) -> XlsReader:
    merged = {'start_row': 0, 'columns': {0: 'col_0'}, **reader_params}
    reader = XlsReader.get_instance(_FILE_PATH, merged)
    reader.cur_row = 0
    reader.skipped_empty_rows = 0
    reader.cur_row_values = None
    return reader


@pytest.mark.parametrize('row', [['a', 'b'], ['a', 'b', 'c']])
def test_next_row_values_keeps_at_most_max_columns(row: list[str]) -> None:
    reader = _row_reader(max_columns=2)
    assert reader.next_row_values([row]) == ['a', 'b']


def test_next_row_values_allows_exactly_max_rows() -> None:
    reader = _row_reader(max_rows=2)
    sheet = [['a'], ['b'], ['c']]
    assert reader.next_row_values(sheet) == ['a']
    assert reader.next_row_values(sheet) == ['b']
    with pytest.raises(MaxRowsReachedError) as exc:
        reader.next_row_values(sheet)
    assert str(exc.value) == 'maximum rows (2) reached'


def _read_until_end(reader: XlsReader, sheet: list[Any]) -> list[Any]:
    collected: list[Any] = []
    nxt: Any = True
    while nxt:
        nxt = reader.next_row_values(sheet)
        if isinstance(nxt, list):
            collected.append(nxt)
    return collected


def _blank_then_data(data_row: list[Any], empty_count: int = 6) -> list[list[Any]]:
    rows: list[list[Any]] = []
    while len(rows) < empty_count:
        rows.append([None])
    rows.append(data_row)
    return rows


def test_next_row_values_counts_empty_rows_by_one() -> None:
    reader = _row_reader()
    assert _read_until_end(reader, _blank_then_data(['data'])) == [['data']]


def test_parse_resets_skipped_empty_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    reader = _row_reader(max_rows=1)
    reader.skipped_empty_rows = 5

    def fake_sheets() -> list[Any]:
        return [[['a'], ['b']]]

    monkeypatch.setattr(reader, 'sheets', fake_sheets)
    with pytest.raises(MaxRowsReachedError):
        reader.parse([0])
    assert reader.skipped_empty_rows == 0


def test_ixls_reader_parse_raises_not_implemented() -> None:
    """IXlsReader.parse() по умолчанию — NotImplementedError."""
    from parsers.xls_reader import IXlsReader

    with pytest.raises(NotImplementedError):
        IXlsReader().parse()


def test_get_instance_raises_on_missing_file() -> None:
    """get_instance с несуществующим файлом — FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        XlsReader.get_instance('/nonexistent/file.xlsx', {})


def test_params_helper_cur_row_falls_back_to_start_row() -> None:
    """Пустой cur_row берётся из start_row, заданный — сохраняется."""
    assert ParamsHelper(start_row=5).cur_row == 5
    assert ParamsHelper(start_row=5, cur_row=2).cur_row == 2


def test_reader_cur_row_values_is_none_before_first_read() -> None:
    """До первого чтения буфер строки пуст (`None`, а не пустая строка)."""
    assert make_reader().cur_row_values is None


def test_next_row_values_end_row_guard_uses_current_values() -> None:
    """Счётчик пустых строк не обрывает чтение, пока текущая строка не пуста."""
    reader = _row_reader()
    reader.cur_row_values = ['row']
    reader.skipped_empty_rows = __SKIPPED_EMPTY_ROW__
    assert reader.next_row_values([['a'], ['b']]) == ['a']


def test_next_row_values_truncates_to_header_width() -> None:
    """Ширина берётся из шапки, если она уже лимита колонок."""
    reader = _row_reader(max_columns=5)
    reader.cur_row = 1
    assert reader.next_row_values([['h'], ['a', 'b', 'c']]) == ['a']


def test_parse_defaults_to_all_sheets() -> None:
    """parse() без индексов читает все вкладки."""
    assert len(make_reader().parse()) == 6


def test_sheets_raises_on_empty_book(monkeypatch: pytest.MonkeyPatch) -> None:
    """Книга без вкладок — ошибка с текстом, а не пустой список."""
    reader = make_reader()
    monkeypatch.setattr(reader, 'book', _EmptyBook())
    with pytest.raises(CoreExceptionError) as exc_info:
        reader.sheets()
    assert str(exc_info.value) == 'В прайсе отсутствуют вкладки!'


class _SpyBook:
    """Книга-обёртка: запоминает, какие вкладки разбирались."""

    def __init__(self, book: Any) -> None:
        self._book = book
        self.sheet_names: list[str] = book.sheet_names
        self.loaded: list[str] = []

    def get_sheet_by_name(self, name: str) -> Any:
        self.loaded.append(name)
        return self._book.get_sheet_by_name(name)


def test_parse_loads_only_requested_sheets(monkeypatch: pytest.MonkeyPatch) -> None:
    """parse() с индексами разбирает только эти вкладки: у МИМ три поставщика на одной большой книге."""
    reader = make_reader()
    spy = _SpyBook(reader.book)
    monkeypatch.setattr(reader, 'book', spy)
    assert reader.parse([1]) == SHEET_2
    assert spy.loaded == [spy.sheet_names[1]]


def test_next_row_values_past_sheet_end_is_empty_row() -> None:
    """Строка за концом листа считается пустой; серия пустых строк завершает чтение."""
    reader = _row_reader()
    sheet = [['a']]
    assert reader.next_row_values(sheet) == ['a']
    assert reader.next_row_values(sheet) is True
    assert reader.cur_row_values == [None]
    assert reader.skipped_empty_rows == 1
    assert _read_until_end(reader, sheet) == []
    assert reader.skipped_empty_rows == __SKIPPED_EMPTY_ROW__
    assert reader.next_row_values(sheet) is False


def test_raw_tables_keep_source_values_sheet_and_row_numbers() -> None:
    reader = make_reader()

    tables = read_raw_tables(reader, [1])
    rows = tables[0].rows
    header = rows[0]
    first_data_row = rows[1]

    assert len(tables) == 1
    assert tables[0].sheet_index == 1
    assert header.row_number == 1
    assert header.fields['1'] == 'Наименование'
    assert first_data_row.row_number == 2
    assert first_data_row.fields['1'] == SHEET_2[0]['col_1']
    assert 'col_1' not in first_data_row.fields


def test_sheets_reads_each_named_sheet() -> None:
    """Полное чтение сохраняет порядок и содержимое всех вкладок книги."""
    sheets = make_reader().sheets()
    titles = [sheet[1][1] for sheet in sheets]
    expected = [rows[0]['col_1'] for rows in (SHEET_1, SHEET_2, SHEET_3)]

    assert len(sheets) == 3
    assert titles == expected


def test_raw_tables_allow_exact_row_limit_and_limit_columns() -> None:
    """Ровно max_rows строк допустимы, колонки за max_columns не читаются."""
    reader = _row_reader(max_rows=3, max_columns=1)

    rows = read_raw_tables(reader, [1])[0].rows

    assert len(rows) == 3
    assert rows[1].fields == {'0': SHEET_2[0]['col_0']}


def test_raw_tables_keep_empty_sheet(tmp_path: Path) -> None:
    """Пустая вкладка реальной XLSX-книги возвращает пустую таблицу."""
    path = tmp_path / 'empty_sheet.xlsx'
    with Workbook(str(path)) as workbook:
        workbook.add_worksheet('Данные').write(0, 0, 'Позиция')
        workbook.add_worksheet('Пусто')
    reader = XlsReader.get_instance(str(path), _PARSE_PARAMS)

    tables = read_raw_tables(reader, [1])

    assert len(tables) == 1
    assert tables[0].sheet_index == 1
    assert tables[0].rows == ()
