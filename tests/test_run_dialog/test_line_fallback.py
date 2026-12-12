"""tests for line-based menu fallback"""

import logging
from typing import Any
from unittest.mock import patch

import pytest

from app.run_dialog import line_fallback
from app.run_dialog.items import ANSWER_MAP, MENU_ITEMS, AnswerResult
from cfg.color import Colors

_INPUT = 'builtins.input'
_DIALOG_LOGGER = 'app.run_dialog.line_fallback'
_RETRY_MSG = 'Не понял'
_ACTION_ONE = '1'


def _dialog_input(*answers: str) -> Any:
    """input с ограниченным числом ответов: зациклившийся диалог падает, а не висит."""
    queue = list(answers)

    def _next(_msg: str = '') -> str:
        if not queue:
            raise AssertionError('диалог запросил ответ больше раз, чем их есть в тесте')
        return queue.pop(0)

    return _next


def _retry_messages(caplog: pytest.LogCaptureFixture) -> list[str]:
    """Подсказки диалога, записанные его логгером."""
    caplog.set_level(logging.INFO, logger=_DIALOG_LOGGER)
    return [record.getMessage() for record in caplog.records if record.name == _DIALOG_LOGGER]


def _ask(caplog: pytest.LogCaptureFixture, *answers: str) -> tuple[AnswerResult, int, list[str]]:
    """Один прогон диалога: ответы, число запросов ввода и подсказки."""
    with patch(_INPUT, side_effect=_dialog_input(*answers)) as mock_input:
        action = line_fallback.ask_by_line()
        calls = mock_input.call_count
    return action, calls, _retry_messages(caplog)


@pytest.mark.parametrize(
    ('answer', 'expected'),
    [
        ('1', AnswerResult.MAKE_PRICE_BY_SUPPLIER),
        ('2', AnswerResult.UPDATE_ALL_SUPPLIER_PRICES),
        ('4', AnswerResult.SHOW_HELP),
        ('q', AnswerResult.EXIT),
        ('Q', AnswerResult.EXIT),
        (' q ', AnswerResult.EXIT),
    ],
)
def test_ask_by_line_returns_action(
    caplog: pytest.LogCaptureFixture,
    answer: str,
    expected: AnswerResult,
) -> None:
    """Регистр и пробелы не важны: ответ приводится к нижнему регистру и обрезается."""
    action, calls, retries = _ask(caplog, answer)
    assert action == expected
    assert calls == 1
    assert not retries


def test_ask_by_line_retries_then_answers(caplog: pytest.LogCaptureFixture) -> None:
    """неверный ввод повторяется, затем возвращается действие."""
    action, calls, retries = _ask(caplog, 'x', 'y', f'  {_ACTION_ONE} ')
    assert action == AnswerResult.MAKE_PRICE_BY_SUPPLIER
    assert calls == 3
    assert len(retries) == 2
    assert all(_RETRY_MSG in message for message in retries)


def test_ask_by_line_accepts_quit_without_retry() -> None:
    """Конечная последовательность: после q цикл выходит, не читая ввод и не повторяя запрос."""
    unexpected_retry = AssertionError('диалог повторил запрос после допустимого ответа')
    with (
        patch(_INPUT, side_effect=_dialog_input('q')) as mock_input,
        patch(f'{_DIALOG_LOGGER}.logger.info', side_effect=unexpected_retry),
    ):
        assert line_fallback.ask_by_line() is AnswerResult.EXIT

    mock_input.assert_called_once()


def test_ask_by_line_menu_lists_every_answer() -> None:
    """В подсказке перечислены все действия из ANSWER_MAP."""
    seen: list[str] = []

    def _capture(msg: str = '') -> str:
        seen.append(msg)
        if len(seen) > 1:
            raise AssertionError('диалог запросил ответ больше раз, чем их есть в тесте')
        return 'q'

    with patch(_INPUT, side_effect=_capture):
        assert line_fallback.ask_by_line() == AnswerResult.EXIT
    for key in ANSWER_MAP:
        assert key in seen[0]


def test_menu_text_exact() -> None:
    """Подсказка — полный текст из MENU_ITEMS, пункты разделены переводом строки."""
    labels = (f'{menu_item.key} — {menu_item.label}' for menu_item in MENU_ITEMS)
    lines = '\n'.join(labels)
    assert line_fallback._menu_text() == f'{Colors.BOLD}{lines}{Colors.END_COLOR}\n'
