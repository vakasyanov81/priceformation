"""Выбор и отправка сформированных прайсов для Дрома."""

import logging
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from domain.config_context import get_config_provider
from domain.exceptions import CoreExceptionError
from infrastructure.mail.smtp import SmtpAccount, get_drom_account, get_drom_recipient, send_workbook

logger = logging.getLogger(__name__)

_TIRE = 'tire'
_AKB = 'akb'
DROM_SELECTIONS = {_TIRE: (_TIRE,), _AKB: (_AKB,), 'all': (_TIRE, _AKB)}
_TITLES = {_TIRE: 'Автошины', _AKB: 'Аккумуляторы'}


@dataclass(frozen=True, slots=True)
class DromDelivery:
    """Результат попытки отправки одного прайса."""

    group: str
    ok: bool
    message: str


def send_drom_prices(selection: str) -> tuple[DromDelivery, ...]:
    """Отправить свежий XLSX каждой выбранной группы отдельным письмом."""
    account = get_drom_account()
    folder = Path(get_config_provider().result_folder())
    return tuple(_send_group(folder, account, group) for group in DROM_SELECTIONS[selection])


def _send_group(folder: Path, account: SmtpAccount, group: str) -> DromDelivery:
    try:
        return _deliver(folder, account, group)
    except CoreExceptionError as exc:
        return DromDelivery(group, False, f'{_TITLES[group]}: {exc}')
    except (OSError, ValueError) as exc:
        logger.warning('Ошибка отправки прайса на Дром (%s): %s', group, type(exc).__name__)
        return DromDelivery(group, False, f'{_TITLES[group]}: ошибка отправки. Подробности в журнале.')


def _deliver(folder: Path, account: SmtpAccount, group: str) -> DromDelivery:
    path = _latest_workbook(folder, group)
    title = _TITLES[group]
    if path is None:
        return DromDelivery(group, False, f'{title}: файл не найден. Сначала сформируйте прайс для Дрома.')
    send_workbook(account, get_drom_recipient(group), path)
    return DromDelivery(group, True, f'{title}: письмо с {path.name} принято SMTP-сервером.')


def _latest_workbook(folder: Path, group: str) -> Path | None:
    pattern = re.compile(rf'price_drom_{group}_(\d{{4}}-\d{{2}}-\d{{2}})\.xlsx')
    candidates = folder.glob(f'price_drom_{group}_*.xlsx')
    dated = (path for path in candidates if _has_calendar_date(path.name, pattern))
    workbooks = (path for path in dated if path.is_file())
    return max(workbooks, key=lambda path: path.name, default=None)


def _has_calendar_date(name: str, pattern: re.Pattern[str]) -> bool:
    match = pattern.fullmatch(name)
    if match is None:
        return False
    try:
        date.fromisoformat(match[1])
    except ValueError:
        return False
    return True
