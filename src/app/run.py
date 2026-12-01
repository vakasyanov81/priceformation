"""
Точка входа пользовательского интерфейса.
1. разбор позиций всех активных поставщиков
2. Формирование прайсов (для внутреннего использования, для дрома и т.д.)
3. Отчёт о дублях
4...

Неинтерактивно (для Django и других скриптов)::

    uv run pf parse --json
    uv run pf parse --json --all-result
    uv run pf parse --json --result-template for_drom
    uv run pf doubles --json
    uv run pf clear_result
    uv run pf zapaska_load_api_data --json
    uv run pf four_tochki_load_api_data --json
    uv run pf mim_load_api_data --json
    uv run pf fetch_mail_prices --json
    uv run pf get_supliers --json
    uv run pf get_product_types tire --json
    uv run pf get_product_types akb --json
    uv run pf get_vendors --json
    uv run pf toggle_vendor poshk --json
    uv run pf load_supplier_prices={"1": "/full/path/any_price_name.xls"}
    uv run pf load_config=/full/path/settings_dir

JSON печатается в stdout, логи в этом режиме не выводятся. Прайсы пишутся в jsonl вместо xlsx.
Код выхода 0 при успехе, 1 при ошибке.
"""

import logging
import pydoc
import sys
from collections.abc import Callable

from app.run_argv import (
    CLEAR_RESULT,
    DOUBLES,
    FETCH_MAIL_PRICES,
    FOUR_TOCHKI_LOAD_API_DATA,
    JSON_ONLY_COMMANDS,
    MIM_LOAD_API_DATA,
    PARSE,
    PAYLOAD_ARG,
    SEND_DROM_PRICES,
    UPDATE_ALL_SUPPLIER_PRICES,
    ZAPASKA_LOAD_API_DATA,
    is_machine_argv,
    parse_machine_args,
)
from app.run_dialog import AnswerResult, ask_action, colorize_markdown
from app.run_drom import run_drom_command, run_drom_menu
from app.run_machine import fail_unknown_result_template, machine_json, upload_four_tochki_data
from cfg import init_cfg
from cfg.services import configure_services
from domain.exceptions import CoreExceptionError
from infrastructure.config.result_folder import clear_result_folder
from services.async_utils import try_call, try_call_with_result
from services.doubles_service import DoublesService
from services.help_service import HelpService
from services.mail_service import MailService
from services.mim_service import MimService
from services.parse_orchestrator import ParseOrchestrator
from services.price_report import PriceReportService
from services.price_schema_service import PriceSchemaService
from services.service_provider import ServiceProvider
from services.zapaska_service import ZapaskaService

logger = logging.getLogger(__name__)


def main() -> None:
    """entry point"""
    init_cfg()
    configure_services()
    argv = sys.argv[1:]
    if is_machine_argv(argv):
        sys.exit(_run_machine(argv))
    while True:
        if not response_processing():
            break
    sys.exit(0)


def _run_machine(argv: list[str]) -> int:
    """Неинтерактивная команда: JSON или человекочитаемый вывод."""
    args = parse_machine_args(argv)
    command = args.command
    if not isinstance(command, str):
        return 1
    result_template = getattr(args, 'result_template', None)
    json_mode = bool(args.json or args.all_result or command in JSON_ONLY_COMMANDS)
    if command == SEND_DROM_PRICES:
        return run_drom_command(args.payload_arg, json_mode=json_mode)
    rejected = fail_unknown_result_template(command, result_template, json_mode=json_mode)
    if rejected is not None:
        return rejected
    if args.clear_previous_result and command != CLEAR_RESULT:
        clear_result_folder()
    if json_mode:
        return machine_json(
            command,
            all_result=bool(args.all_result),
            result_template=result_template,
            payload_arg=getattr(args, PAYLOAD_ARG, None),
        )
    return _machine_human(command, result_template)


def _machine_human(command: str, result_template: str | None) -> int:
    """Те же действия, что в меню, без JSON."""
    handlers: dict[str, Callable[..., object]] = {
        PARSE: run_make_price_by_supplier,
        DOUBLES: run_report_doubles,
        ZAPASKA_LOAD_API_DATA: run_upload_zapaska_data,
        FOUR_TOCHKI_LOAD_API_DATA: run_upload_four_tochki_data,
        MIM_LOAD_API_DATA: run_upload_mim_data,
        FETCH_MAIL_PRICES: run_fetch_mail_prices,
        UPDATE_ALL_SUPPLIER_PRICES: run_update_all_supplier_prices,
    }
    extra: dict[str, str | None] = {}
    if command == PARSE:
        extra['result_template'] = result_template
    return 0 if try_call(handlers[command], **extra) else 1


def response_processing() -> bool:
    """Ask questions"""
    action = ask_action()
    if action is AnswerResult.EXIT:
        return False
    handlers = {
        AnswerResult.MAKE_PRICE_BY_SUPPLIER: run_make_price_by_supplier,
        AnswerResult.UPDATE_ALL_SUPPLIER_PRICES: run_update_all_supplier_prices,
        AnswerResult.SHOW_HELP: run_show_help,
        AnswerResult.SEND_DROM: run_drom_menu,
    }
    try_call(handlers[action])
    return True


def run_make_price_by_supplier(*, result_template: str | None = None) -> None:
    """Make common price list by price list supplier's"""
    parse_result = ServiceProvider.resolve(ParseOrchestrator).parse_all()
    ServiceProvider.resolve(PriceReportService).write_result(parse_result, template=result_template)


def run_upload_zapaska_data(*, log_success: bool = True) -> bool:
    """Load zapaska data from api"""
    with ServiceProvider.resolve(PriceSchemaService).guard():
        uploaded = ServiceProvider.resolve(ZapaskaService).upload_data()
    if uploaded and log_success:
        logger.info('*** Данные Запаски (API) успешно загружены. ***\n')
    return uploaded


def run_upload_four_tochki_data(*, log_success: bool = True) -> bool:
    """Load Four Tochki data from api"""
    with ServiceProvider.resolve(PriceSchemaService).guard():
        uploaded = upload_four_tochki_data()
    if uploaded and log_success:
        logger.info('*** Данные Форточек (API) успешно загружены. ***\n')
    return uploaded


def run_upload_mim_data(*, log_success: bool = True) -> bool:
    """Load MIM data from api"""
    with ServiceProvider.resolve(PriceSchemaService).guard():
        uploaded = ServiceProvider.resolve(MimService).upload_data()
    if uploaded and log_success:
        logger.info('*** Данные МИМ (API) успешно загружены. ***\n')
    return uploaded


def run_report_doubles() -> None:
    """Parse supplier prices and write duplicates report."""
    report = ServiceProvider.resolve(DoublesService).make_report()
    logger.info(f'*** Отчёт о дублях сформирован. ***\n{report.path}\n')


def _log_prices_received(source: str, folders: list[str]) -> None:
    suppliers = ', '.join(folders)
    logger.info(f'*** Прайсы {source} получены: {len(folders)} ({suppliers}). ***\n')


def run_fetch_mail_prices() -> None:
    """Download supplier prices from the mail box."""
    with ServiceProvider.resolve(PriceSchemaService).guard():
        fetched = ServiceProvider.resolve(MailService).fetch_prices()
    _log_prices_received('из почты', [price.folder for price in fetched])


def _try_api_update(update: Callable[..., bool]) -> tuple[bool, bool | None]:
    """Вернуть отсутствие ошибки и факт загрузки, подавив отдельное сообщение поставщика."""
    return try_call_with_result(update, log_success=False)


def _update_api_sources() -> tuple[list[str], list[str]]:
    """Обновить API-источники и вернуть загруженные папки и имена источников с ошибкой."""
    uploaded_folders: list[str] = []
    failed: list[str] = []
    for folder, update in (
        ('zapaska', run_upload_zapaska_data),
        ('four_tochki', run_upload_four_tochki_data),
        ('mim', run_upload_mim_data),
    ):
        outcome = _try_api_update(update)
        if outcome[1]:
            uploaded_folders.append(folder)
        if not outcome[0]:
            failed.append(update.__name__)
    return uploaded_folders, failed


def run_update_all_supplier_prices() -> None:
    """Обновить прайсы всех поставщиков: запаска, Форточки и МИМ по API, затем почта.

    Сбой одного источника не отменяет остальные (ошибка логируется в try_call), но в конце
    поднимается ошибка домена, чтобы код возврата не скрывал частичный сбой.
    Схемы прайсов сравниваются один раз: копия до первого источника, проверка после последнего.
    """
    with ServiceProvider.resolve(PriceSchemaService).guard():
        uploaded, failed = _update_api_sources()
        if not try_call(run_fetch_mail_prices):
            failed.append(run_fetch_mail_prices.__name__)
    _log_prices_received('по API', uploaded)
    if failed:
        names = ', '.join(failed)
        raise CoreExceptionError(f'Не обновлены источники прайсов: {names}')


def run_show_help() -> None:
    """Show user documentation (README.md) on screen, paged in a terminal."""
    text = ServiceProvider.resolve(HelpService).readme()
    if sys.stdout.isatty():
        pydoc.pager(colorize_markdown(text))
    else:
        sys.stdout.write(text)


if __name__ == '__main__':
    main()
