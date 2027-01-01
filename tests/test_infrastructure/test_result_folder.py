"""Очистка папки result."""

from pathlib import Path
from unittest.mock import patch

import pytest

from infrastructure.config.fake_config_provider import FakeConfigProvider
from infrastructure.config.result_folder import clear_result_folder


def test_clear_result_folder_removes_contents(tmp_path: Path, fake_config_provider: FakeConfigProvider) -> None:
    """файлы и подпапки удаляются, сама result остаётся."""
    result_dir = Path(fake_config_provider.result_folder())
    (result_dir / 'old.xlsx').write_text('x', encoding='utf-8')
    nested = result_dir / 'nested'
    nested.mkdir()
    (nested / 'inner.jsonl').write_text('{}', encoding='utf-8')

    clear_result_folder()

    assert result_dir.is_dir()
    assert list(result_dir.iterdir()) == []


def test_clear_result_folder_missing_is_noop(fake_config_provider: FakeConfigProvider) -> None:
    """нет папки — ничего не делаем."""
    missing = Path(fake_config_provider.result_folder())
    missing.rmdir()

    clear_result_folder()

    assert not missing.exists()


def test_clear_result_folder_tolerates_disappeared_file(fake_config_provider: FakeConfigProvider) -> None:
    """Файл мог исчезнуть после перечисления каталога, до удаления."""
    result_dir = Path(fake_config_provider.result_folder())
    vanished = result_dir / 'removed.xlsx'
    with patch.object(Path, 'iterdir', return_value=iter((vanished,))):
        clear_result_folder()

    assert result_dir.is_dir()
    assert list(result_dir.iterdir()) == []


def test_clear_result_folder_unlinks_symlink(tmp_path: Path, fake_config_provider: FakeConfigProvider) -> None:
    """симлинк удаляется, цель снаружи не трогаем."""
    result_dir = Path(fake_config_provider.result_folder())
    outside = tmp_path / 'keep.txt'
    outside.write_text('keep', encoding='utf-8')
    try:
        (result_dir / 'link.txt').symlink_to(outside)
    except OSError as exc:
        if getattr(exc, 'winerror', None) != 1314:
            raise
        pytest.skip('Для создания симлинка нужны права Windows или режим разработчика')

    clear_result_folder()

    assert list(result_dir.iterdir()) == []
    assert outside.read_text(encoding='utf-8') == 'keep'
