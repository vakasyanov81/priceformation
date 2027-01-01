"""Ограничение времени для проверок циклов на Python."""

import contextlib
import sys
import time
from collections.abc import Iterator
from types import FrameType
from typing import Any


@contextlib.contextmanager
def fail_on_timeout(message: str, seconds: float = 1.0) -> Iterator[None]:
    """Сторожевой таймер: поиск без продвижения позиции падает по AssertionError, а не висит в тесте."""

    deadline = time.monotonic() + seconds

    def _check_deadline(_frame: FrameType, _event: str, _arg: object) -> Any:
        if time.monotonic() > deadline:
            raise AssertionError(message)
        return _check_deadline

    previous = sys.gettrace()
    sys.settrace(_check_deadline)
    try:
        yield
    finally:
        sys.settrace(previous)
