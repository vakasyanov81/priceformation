"""Прямые проверки выдачи кодов JSONL с внешним лимитом времени."""

from parsers.writer.jsonl_codes import _next_code
from tests.loop_guard import fail_on_timeout


def test_next_code_starts_from_one_without_reserved() -> None:
    """Пустые used и reserved дают первый свободный код @1."""
    with fail_on_timeout('_next_code не завершил поиск'):
        assert _next_code(set(), set()) == '@1'


def test_next_code_continues_after_maximum_used() -> None:
    """Следующий код идёт за максимальным занятым, а не за количеством или минимумом."""
    with fail_on_timeout('_next_code не завершил поиск'):
        assert _next_code({'@2', '@5', '@3'}, set()) == '@6'


def test_next_code_skips_consecutive_reserved() -> None:
    """Несколько подряд зарезервированных номеров пропускаются до первого свободного."""
    with fail_on_timeout('_next_code не завершил поиск'):
        assert _next_code(set(), {'@1', '@2', '@3'}) == '@4'


def test_next_code_skips_reserved_after_used() -> None:
    """Резерв продолжается после занятых номеров: @4 и @5 пропускаются, выдаётся @6."""
    with fail_on_timeout('_next_code не завершил поиск'):
        assert _next_code({'@2', '@3'}, {'@4', '@5'}) == '@6'
