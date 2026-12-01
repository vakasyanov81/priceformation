"""Отправка XLSX через SMTP с TLS."""

import os
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from pathlib import Path

from domain.exceptions import CoreExceptionError
from infrastructure.config.dotenv import load_dotenv

_SMTP_PORT = 465
_SMTP_TIMEOUT = 30


@dataclass(frozen=True, slots=True)
class SmtpAccount:
    """Подключение для отправки прайсов."""

    host: str
    login: str
    password: str = field(repr=False)


def get_drom_account() -> SmtpAccount:
    """Прочитать настройки SMTP из окружения и .env проекта."""
    load_dotenv()
    host = os.getenv('DROM_SMTP_HOST', '').strip()
    login = os.getenv('DROM_SMTP_LOGIN', '').strip()
    password = os.getenv('DROM_SMTP_PASSWORD', '')
    if not all((host, login, password)):
        raise CoreExceptionError('Укажите DROM_SMTP_HOST, DROM_SMTP_LOGIN и DROM_SMTP_PASSWORD в .env.')
    return SmtpAccount(host, login, password)


def get_drom_recipient(group: str) -> str:
    """Прочитать адрес группы после загрузки настроек SMTP."""
    env_key = {'tire': 'DROM_TIRE_RECIPIENT', 'akb': 'DROM_AKB_RECIPIENT'}[group]
    recipient = os.getenv(env_key, '').strip()
    if not recipient:
        raise CoreExceptionError(f'Укажите {env_key} в .env.')
    return recipient


def send_workbook(account: SmtpAccount, recipient: str, path: Path) -> None:
    """Отправить один XLSX одному получателю."""
    message = EmailMessage()
    message['From'] = account.login
    message['To'] = recipient
    message['Subject'] = path.name
    message.add_attachment(
        path.read_bytes(),
        maintype='application',
        subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        filename=path.name,
    )
    with smtplib.SMTP_SSL(
        account.host, _SMTP_PORT, timeout=_SMTP_TIMEOUT, context=ssl.create_default_context()
    ) as server:
        server.login(account.login, account.password)
        server.send_message(message)
