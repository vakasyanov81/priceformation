"""Главное меню: навигация стрелками в терминале, ввод строкой в остальных случаях."""

import sys

from app.run_dialog.items import AnswerResult
from app.run_dialog.line_fallback import ask_by_line, read_action
from app.run_dialog.navigation import MenuView, navigate
from app.run_dialog.readers import raw_terminal
from app.run_dialog.rows import MenuRow, build_rows
from services.service_provider import ServiceProvider
from services.vendor_activation import VendorActivationService


def ask_action() -> AnswerResult:
    """Главное меню: стрелки в терминале, иначе ввод строки."""
    if not sys.stdin.isatty():
        return ask_by_line()
    return _ask_with_arrows()


def _ask_with_arrows() -> AnswerResult:
    """Интерактивное меню с разворотом списка поставщиков."""
    service = ServiceProvider.resolve(VendorActivationService)
    view = MenuView(service, build_rows(service.list_vendors(), expanded=False))
    view.redraw()
    with raw_terminal():
        return navigate(view)


_DROM_ROWS = [
    MenuRow('1 — Отправить прайс Автошины', '1', AnswerResult.SEND_DROM_TIRE),
    MenuRow('2 — Отправить прайс Аккумуляторы', '2', AnswerResult.SEND_DROM_AKB),
    MenuRow('3 — Отправить все прайсы', '3', AnswerResult.SEND_DROM_ALL),
    MenuRow('q — Назад', 'q', AnswerResult.EXIT),
]
_DROM_ANSWERS = {row.shortcut: row.action for row in _DROM_ROWS if row.action is not None}
_DROM_PROMPT = '\n'.join([*(row.text for row in _DROM_ROWS), ''])


def ask_drom_action() -> AnswerResult:
    """Подменю отправки с тем же управлением, что и у главного меню."""
    if not sys.stdin.isatty():
        return read_action(_DROM_PROMPT, _DROM_ANSWERS)
    service = ServiceProvider.resolve(VendorActivationService)
    view = MenuView(service, _DROM_ROWS)
    view.redraw()
    with raw_terminal():
        return navigate(view)
