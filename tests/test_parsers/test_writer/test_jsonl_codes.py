"""Прямые проверки выдачи кодов JSONL с внешним лимитом времени."""

import contextlib
import signal
from collections.abc import Iterator
from types import FrameType

import pytest

from parsers.writer.jsonl_codes import _next_code


@contextlib.contextmanager
def _fail_on_stuck_code(seconds: float = 1.0) -> Iterator[None]:
    """Сторожевой таймер: зависший поиск свободного кода падает по AssertionError, а не висит в тесте."""

    def _raise(_signum: int, _frame: FrameType | None) -> None:
        raise AssertionError('_next_code не завершил поиск: индекс не продвигается')

    previous = signal.signal(signal.SIGALRM, _raise)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


requires_sigalrm = pytest.mark.skipif(not hasattr(signal, 'SIGALRM'), reason='сторожевой таймер требует SIGALRM')


@requires_sigalrm
def test_next_code_starts_from_one_without_reserved() -> None:
    """Пустые used и reserved дают первый свободный код @1."""
    with _fail_on_stuck_code():
        assert _next_code(set(), set()) == '@1'


@requires_sigalrm
def test_next_code_continues_after_maximum_used() -> None:
    """Следующий код идёт за максимальным занятым, а не за количеством или минимумом."""
    with _fail_on_stuck_code():
        assert _next_code({'@2', '@5', '@3'}, set()) == '@6'


@requires_sigalrm
def test_next_code_skips_consecutive_reserved() -> None:
    """Несколько подряд зарезервированных номеров пропускаются до первого свободного."""
    with _fail_on_stuck_code():
        assert _next_code(set(), {'@1', '@2', '@3'}) == '@4'


@requires_sigalrm
def test_next_code_skips_reserved_after_used() -> None:
    """Резерв продолжается после занятых номеров: @4 и @5 пропускаются, выдаётся @6."""
    with _fail_on_stuck_code():
        assert _next_code({'@2', '@3'}, {'@4', '@5'}) == '@6'
