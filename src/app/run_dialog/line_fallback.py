"""Ввод действия строкой, когда stdin не терминал (пайп, перенаправление)."""

import logging
from collections.abc import Mapping

from app.run_dialog.items import ANSWER_MAP, MENU_ITEMS, AnswerResult
from cfg.color import Colors

logger = logging.getLogger(__name__)


def ask_by_line() -> AnswerResult:
    """Спросить действие цифрой/буквой, повторяя запрос при неверном вводе."""
    return read_action(_menu_text(), ANSWER_MAP)


def read_action(prompt: str, answers: Mapping[str, AnswerResult]) -> AnswerResult:
    """Ждать ввода одного из указанных шорткатов."""
    while True:
        answer = answers.get(input(prompt).strip().lower())
        if answer:
            return answer
        logger.info('Не понял, давай ещё раз. \n')


def _menu_text() -> str:
    """Пункты меню одной строкой-подсказкой для input()."""
    lines = '\n'.join(f'{menu_item.key} — {menu_item.label}' for menu_item in MENU_ITEMS)
    return f'{Colors.BOLD}{lines}{Colors.END_COLOR}\n'
