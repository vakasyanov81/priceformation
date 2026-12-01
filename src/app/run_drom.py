"""Подменю и неинтерактивная команда отправки прайсов на Дром."""

import logging
import time
from dataclasses import asdict

from app import parse_report
from app.run_argv import SEND_DROM_PRICES
from app.run_dialog.items import AnswerResult
from app.run_dialog.menu import ask_drom_action
from domain.exceptions import CoreExceptionError
from infrastructure.logging.json_mode import quiet_console
from services.async_utils import try_call_with_result
from services.drom_prices import send_drom_prices

logger = logging.getLogger(__name__)


def run_drom_menu() -> None:
    """Выбрать прайс для отправки и вернуться в главное меню."""
    selection = {
        AnswerResult.SEND_DROM_TIRE: 'tire',
        AnswerResult.SEND_DROM_AKB: 'akb',
        AnswerResult.SEND_DROM_ALL: 'all',
    }.get(ask_drom_action())
    if selection is not None:
        _show_deliveries(selection)


def run_drom_command(selection: str, *, json_mode: bool) -> int:
    """Вернуть 0, только если отправлены все выбранные прайсы."""
    if json_mode:
        with quiet_console():
            return _emit_deliveries(selection)
    ok, sent = try_call_with_result(_show_deliveries, selection=selection)
    return 0 if ok and sent else 1


def _show_deliveries(selection: str) -> bool:
    deliveries = send_drom_prices(selection)
    for delivery in deliveries:
        level = logging.INFO if delivery.ok else logging.ERROR
        logger.log(level, delivery.message)
    return all(outcome.ok for outcome in deliveries)


def _emit_deliveries(selection: str) -> int:
    started = time.monotonic()
    try:
        deliveries = send_drom_prices(selection)
    except CoreExceptionError as exc:
        parse_report.emit_json(
            parse_report.error_payload(SEND_DROM_PRICES, type(exc).__name__, str(exc), compact=True),
            started=started,
        )
        return 1
    ok = all(delivery.ok for delivery in deliveries)
    parse_report.emit_json(
        {'action': SEND_DROM_PRICES, 'ok': ok, 'deliveries': [asdict(delivery) for delivery in deliveries]},
        started=started,
    )
    return 0 if ok else 1
