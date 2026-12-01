"""Разбор аргументов неинтерактивного CLI."""

import argparse
from collections.abc import Sequence
from typing import Any, cast

from domain.battery import BATTERY_PRODUCT_TYPE
from parsers.strategies.product_types import CANONICAL_TYPES
from parsers.writer.templates.all_templates import (
    all_writer_templates,
    writer_template_name,
    writer_templates_by_name,
)
from services.drom_prices import DROM_SELECTIONS

PARSE = 'parse'
DOUBLES = 'doubles'
ZAPASKA_LOAD_API_DATA = 'zapaska_load_api_data'
FOUR_TOCHKI_LOAD_API_DATA = 'four_tochki_load_api_data'
MIM_LOAD_API_DATA = 'mim_load_api_data'
FETCH_MAIL_PRICES = 'fetch_mail_prices'
UPDATE_ALL_SUPPLIER_PRICES = 'update_all_supplier_prices'
GET_SUPLIERS = 'get_supliers'
GET_PRODUCT_TYPES = 'get_product_types'
PRODUCT_TYPES_BY_GROUP = {'tire': CANONICAL_TYPES, 'akb': (BATTERY_PRODUCT_TYPE,)}
PAYLOAD_ARG = 'payload_arg'
GET_VENDORS = 'get_vendors'
TOGGLE_VENDOR = 'toggle_vendor'
LOAD_SUPPLIER_PRICES = 'load_supplier_prices'
LOAD_CONFIG = 'load_config'
CLEAR_RESULT = 'clear_result'
SEND_DROM_PRICES = 'send_drom_prices'
MACHINE_COMMANDS = (
    PARSE,
    DOUBLES,
    ZAPASKA_LOAD_API_DATA,
    FOUR_TOCHKI_LOAD_API_DATA,
    MIM_LOAD_API_DATA,
    FETCH_MAIL_PRICES,
    UPDATE_ALL_SUPPLIER_PRICES,
    GET_SUPLIERS,
    GET_PRODUCT_TYPES,
    GET_VENDORS,
    TOGGLE_VENDOR,
    LOAD_SUPPLIER_PRICES,
    LOAD_CONFIG,
    CLEAR_RESULT,
    SEND_DROM_PRICES,
)
JSON_ONLY_COMMANDS = frozenset(
    (GET_SUPLIERS, GET_PRODUCT_TYPES, GET_VENDORS, TOGGLE_VENDOR, LOAD_SUPPLIER_PRICES, LOAD_CONFIG, CLEAR_RESULT),
)
_LOAD_INLINE_PREFIX = f'{LOAD_SUPPLIER_PRICES}='
_CONFIG_INLINE_PREFIX = f'{LOAD_CONFIG}='
_PRICES_HELP = 'JSON-объект {"ИД или sup_code": "путь" или ["путь", ...]}: xls, xlsx, json или zip.'
_CONFIG_HELP = 'Полный путь к файлу или папке настроек (*.json, *.xlsx или black_list).'
_VENDOR_FOLDER_HELP = 'Папка поставщика из get_vendors (имя файла конфига без .json).'

# Подкоманды без собственных аргументов: только общие флаги (--json и др.).
_PLAIN_COMMANDS = (
    (CLEAR_RESULT, 'Очистить папку результатов разбора.'),
    (DOUBLES, 'Разобрать прайсы и записать отчёт о дублях.'),
    (ZAPASKA_LOAD_API_DATA, 'Выгрузить прайсы запаски по API.'),
    (FOUR_TOCHKI_LOAD_API_DATA, 'Выгрузить данные Форточек по API.'),
    (MIM_LOAD_API_DATA, 'Выгрузить данные МИМ по API.'),
    (FETCH_MAIL_PRICES, 'Скачать прайсы поставщиков из почты.'),
    (UPDATE_ALL_SUPPLIER_PRICES, 'Обновить прайсы всех поставщиков: API и почта.'),
    (GET_SUPLIERS, 'Получить названия поставщиков.'),
    (GET_VENDORS, 'Получить поставщиков (файлы конфигов) с признаком активности.'),
)

_HELP_FLAGS = ('-h', '--help')
_JSON_HELP = 'JSON в stdout; прайсы в jsonl; логи не печатаются (для Django и других скриптов).'
_ALL_RESULT_HELP = 'Включить позиции разбора в JSON; без флага — только статистика процесса.'
_CLEAR_RESULT_HELP = 'Удалить всё из папки result перед записью новых файлов.'


def is_machine_argv(argv: Sequence[str]) -> bool:
    """Есть подкоманда или --help: не открывать интерактивное меню."""
    expanded = _expand_inline_prices(argv)
    if not expanded:
        return False
    command = expanded[0]
    return command in MACHINE_COMMANDS or command in _HELP_FLAGS


def parse_machine_args(argv: Sequence[str]) -> argparse.Namespace:
    """parse / doubles / zapaska / get_supliers / load_supplier_prices / load_config и флаг --json."""
    json_flag = _json_flags()
    parser = argparse.ArgumentParser(
        description='Неинтерактивный запуск разбора прайсов для сторонних скриптов.',
    )
    _attach_commands(parser, json_flag)
    return parser.parse_args(_expand_inline_prices(argv))


def _json_flags() -> argparse.ArgumentParser:
    json_flag = argparse.ArgumentParser(add_help=False)
    json_flag.add_argument('--json', action='store_true', help=_JSON_HELP)
    json_flag.add_argument('--all-result', action='store_true', help=_ALL_RESULT_HELP)
    json_flag.add_argument('--clear-previous-result', action='store_true', help=_CLEAR_RESULT_HELP)
    return json_flag


def _attach_commands(parser: argparse.ArgumentParser, json_flag: argparse.ArgumentParser) -> None:
    subparsers = parser.add_subparsers(dest='command', required=True)
    parse_cmd = _json_parser(subparsers, json_flag, PARSE, 'Разобрать прайсы поставщиков и записать файлы.')
    parse_cmd.add_argument(
        '--result-template',
        default=None,
        metavar='NAME',
        help=_result_template_help(),
    )
    for plain_command in _PLAIN_COMMANDS:
        _json_parser(subparsers, json_flag, *plain_command)
    _json_parser(
        subparsers,
        json_flag,
        TOGGLE_VENDOR,
        'Переключить активность поставщика (файла конфига) по папке.',
    ).add_argument(PAYLOAD_ARG, metavar='folder', help=_VENDOR_FOLDER_HELP)
    _json_parser(
        subparsers,
        json_flag,
        GET_PRODUCT_TYPES,
        'Получить типы товара выбранной группы.',
    ).add_argument(PAYLOAD_ARG, choices=PRODUCT_TYPES_BY_GROUP, help='Товарная группа.')
    _json_parser(subparsers, json_flag, SEND_DROM_PRICES, 'Отправить сформированные XLSX-прайсы на Дром.').add_argument(
        PAYLOAD_ARG, choices=DROM_SELECTIONS
    )
    load_cmd = _json_parser(
        subparsers,
        json_flag,
        LOAD_SUPPLIER_PRICES,
        'Загрузить прайсы поставщиков в file_prices.',
    )
    load_cmd.add_argument(PAYLOAD_ARG, metavar='prices', help=_PRICES_HELP)
    config_cmd = _json_parser(
        subparsers,
        json_flag,
        LOAD_CONFIG,
        'Загрузить файл или папку настроек в parse_config.',
    )
    config_cmd.add_argument(PAYLOAD_ARG, metavar='config', help=_CONFIG_HELP)


def _json_parser(
    subparsers: Any,
    json_flag: argparse.ArgumentParser,
    command: str,
    help_text: str,
) -> argparse.ArgumentParser:
    return cast(argparse.ArgumentParser, subparsers.add_parser(command, parents=[json_flag], help=help_text))


def _expand_inline_prices(argv: Sequence[str]) -> list[str]:
    """load_supplier_prices={...} / load_config=path → команда и аргумент."""
    if not argv:
        return []
    first = argv[0]
    for command, marker in (
        (LOAD_SUPPLIER_PRICES, _LOAD_INLINE_PREFIX),
        (LOAD_CONFIG, _CONFIG_INLINE_PREFIX),
    ):
        if first.startswith(marker):
            return [command, first.removeprefix(marker), *argv[1:]]
    return list(argv)


def _result_template_help() -> str:
    available = ', '.join(writer_templates_by_name())
    defaults = ', '.join(writer_template_name(template) for template in all_writer_templates())
    return f'Шаблон записи результата ({available}). Без флага — {defaults}.'
