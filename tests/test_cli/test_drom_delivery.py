"""От меню и CLI до SMTP без обращения к сети."""

import json
import logging
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import Mock, call, patch

import pytest
from log_watch import LoggerWatcher

from app.run import _run_machine, response_processing
from domain.exceptions import CoreExceptionError
from infrastructure.config.fake_config_provider import FakeConfigProvider
from services.drom_prices import send_drom_prices

_TIRE = 'price_drom_tire_2026-12-01.xlsx'
_AKB = 'price_drom_akb_2026-12-01.xlsx'
_COMMAND = 'send_drom_prices'
_TIRE_RECIPIENT = 'tires@example.org'
_AKB_RECIPIENT = 'batteries@example.org'
_SMTP_HOST = 'smtp.example.org'
_MAIL_LOGIN = 'bot@example.org'
_SMTP_FIXTURE = 'fixture'
_SMTP = 'infrastructure.mail.smtp.smtplib.SMTP_SSL'
_XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
_SMTP_SSL_PORT = 465
_SMTP_TIMEOUT = 30
_ELAPSED_SECONDS = 1.23


@pytest.fixture
def result_folder(fake_config_provider: FakeConfigProvider, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Результаты и настройки SMTP в изолированном окружении."""
    monkeypatch.setattr('infrastructure.mail.smtp.load_dotenv', Mock(return_value=False))
    monkeypatch.setenv('MAIL_SMTP_HOST', _SMTP_HOST)
    monkeypatch.setenv('MAIL_LOGIN', _MAIL_LOGIN)
    monkeypatch.setenv('MAIL_PASSWORD', _SMTP_FIXTURE)
    monkeypatch.setenv('DROM_TIRE_RECIPIENT', _TIRE_RECIPIENT)
    monkeypatch.setenv('DROM_AKB_RECIPIENT', _AKB_RECIPIENT)
    folder = Path(fake_config_provider.result_folder())
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@pytest.fixture
def drom_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Mock()
    clock.monotonic.side_effect = [100.0, 101.234]
    monkeypatch.setattr('app.run_drom.time', clock)
    monkeypatch.setattr('app.parse_report.time', clock)


@pytest.mark.usefixtures('drom_clock')
def test_json_sends_latest_workbooks_to_separate_recipients(
    result_folder: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for name in (_TIRE, _AKB, 'price_drom_tire_2026-11-30.xlsx', 'price_drom_tire_archive.xlsx'):
        (result_folder / name).write_bytes(name.encode())
    with patch(_SMTP) as smtp, patch('infrastructure.mail.smtp.ssl.create_default_context') as create_context:
        server = smtp.return_value.__enter__.return_value
        assert _run_machine([_COMMAND, 'all', '--json']) == 0
    assert create_context.call_args_list == [call(), call()]
    connection = call(_SMTP_HOST, _SMTP_SSL_PORT, timeout=_SMTP_TIMEOUT, context=create_context.return_value)
    assert smtp.call_args_list == [connection, connection]
    login = call(_MAIL_LOGIN, _SMTP_FIXTURE)
    assert server.login.call_args_list == [login, login]
    messages = [call.args[0] for call in server.send_message.call_args_list]
    assert [message['From'] for message in messages] == [_MAIL_LOGIN, _MAIL_LOGIN]
    assert [message['To'] for message in messages] == [_TIRE_RECIPIENT, _AKB_RECIPIENT]
    assert [message['Subject'] for message in messages] == [_TIRE, _AKB]
    assert [_attachment(message) for message in messages] == [
        (_TIRE, _XLSX_MIME, _TIRE.encode()),
        (_AKB, _XLSX_MIME, _AKB.encode()),
    ]
    report = json.loads(capsys.readouterr().out)
    assert set(report) == {'action', 'ok', 'deliveries', 'elapsed_seconds'}
    assert report['action'] == _COMMAND
    assert report['ok'] is True
    assert report['elapsed_seconds'] == _ELAPSED_SECONDS
    assert [delivery['group'] for delivery in report['deliveries']] == ['tire', 'akb']


def _attachment(message: EmailMessage) -> tuple[str | None, str, object]:
    attachment = next(message.iter_attachments())
    return attachment.get_filename(), attachment.get_content_type(), attachment.get_payload(decode=True)


def test_json_reports_partial_failure_and_still_sends_other_group(
    result_folder: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (result_folder / _AKB).touch()
    with patch(_SMTP) as smtp:
        server = smtp.return_value.__enter__.return_value
        assert _run_machine([_COMMAND, 'all', '--json']) == 1
    server.send_message.assert_called_once()
    report = json.loads(capsys.readouterr().out)
    assert report['ok'] is False
    assert [delivery['ok'] for delivery in report['deliveries']] == [False, True]


def test_sends_latest_workbook_with_valid_calendar_date(result_folder: Path) -> None:
    leap_day = 'price_drom_tire_2028-02-29.xlsx'
    names = (_TIRE, leap_day, 'price_drom_tire_2029-02-29.xlsx', 'price_drom_tire_2029-13-40.xlsx')
    for name in names:
        (result_folder / name).touch()
    (result_folder / 'price_drom_tire_2030-01-01.xlsx').mkdir()

    with patch(_SMTP) as smtp:
        assert _run_machine([_COMMAND, 'tire']) == 0

    server = smtp.return_value.__enter__.return_value
    server.send_message.assert_called_once()
    message = server.send_message.call_args.args[0]
    assert message['Subject'] == leap_day


@pytest.mark.parametrize('bad_name', [None, 'price_drom_tire_2026-04-31.xlsx', 'price_drom_tire_20261201.xlsx'])
def test_missing_dated_workbook_skips_smtp_for_group(result_folder: Path, bad_name: str | None) -> None:
    if bad_name:
        (result_folder / bad_name).touch()
    (result_folder / _AKB).touch()

    with patch(_SMTP) as smtp:
        assert _run_machine([_COMMAND, 'all']) == 1

    smtp.assert_called_once()
    server = smtp.return_value.__enter__.return_value
    message = server.send_message.call_args.args[0]
    assert message['Subject'] == _AKB


def test_empty_result_folder_skips_smtp(result_folder: Path) -> None:
    with patch(_SMTP) as smtp:
        assert _run_machine([_COMMAND, 'all']) == 1

    smtp.assert_not_called()


@pytest.mark.parametrize(
    ('failure', 'expected_message'),
    [
        (None, f'письмо с {_TIRE} принято SMTP-сервером.'),
        ('file', 'файл не найден. Сначала сформируйте прайс для Дрома.'),
        ('address', 'Укажите DROM_TIRE_RECIPIENT в .env.'),
        ('smtp', 'ошибка отправки. Подробности в журнале.'),
    ],
)
def test_service_reports_each_delivery(
    result_folder: Path, monkeypatch: pytest.MonkeyPatch, failure: str | None, expected_message: str
) -> None:
    (result_folder / _AKB).touch()
    if failure != 'file':
        (result_folder / _TIRE).touch()
    if failure == 'address':
        monkeypatch.delenv('DROM_TIRE_RECIPIENT')

    with patch(_SMTP) as smtp:
        server = smtp.return_value.__enter__.return_value
        if failure == 'smtp':
            server.send_message.side_effect = [OSError('SMTP недоступен'), None]
        deliveries = send_drom_prices('all')

    tire, akb = deliveries
    assert (tire.group, akb.group) == ('tire', 'akb')
    assert tire.ok is (failure is None)
    assert tire.message == f'Автошины: {expected_message}'
    assert akb.ok is True
    assert akb.message == f'Аккумуляторы: письмо с {_AKB} принято SMTP-сервером.'
    last_message = server.send_message.call_args.args[0]
    assert last_message['To'] == _AKB_RECIPIENT


@pytest.mark.usefixtures('drom_clock')
def test_requires_smtp_settings(
    result_folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (result_folder / _TIRE).touch()
    monkeypatch.setenv('MAIL_PASSWORD', '')
    with patch(_SMTP) as smtp:
        assert _run_machine([_COMMAND, 'tire', '--json']) == 1
    smtp.assert_not_called()
    report = json.loads(capsys.readouterr().out)
    assert report == {
        'ok': False,
        'action': _COMMAND,
        'elapsed_seconds': _ELAPSED_SECONDS,
        'error': {
            'kind': 'CoreExceptionError',
            'message': 'Укажите MAIL_SMTP_HOST, MAIL_LOGIN и MAIL_PASSWORD в .env.',
        },
    }
    assert report['ok'] is False


@pytest.mark.parametrize(
    ('key', 'env_value'),
    [
        ('MAIL_SMTP_HOST', None),
        ('MAIL_LOGIN', None),
        ('MAIL_PASSWORD', None),
        ('MAIL_SMTP_HOST', '   '),
        ('MAIL_LOGIN', '   '),
    ],
)
def test_missing_smtp_setting_raises_domain_error(
    result_folder: Path, monkeypatch: pytest.MonkeyPatch, key: str, env_value: str | None
) -> None:
    (result_folder / _TIRE).touch()
    if env_value is None:
        monkeypatch.delenv(key)
    else:
        monkeypatch.setenv(key, env_value)

    with patch(_SMTP) as smtp, pytest.raises(CoreExceptionError, match=key):
        send_drom_prices('tire')

    smtp.assert_not_called()


@pytest.mark.parametrize(
    ('group', 'key', 'workbook'),
    [('tire', 'DROM_TIRE_RECIPIENT', _TIRE), ('akb', 'DROM_AKB_RECIPIENT', _AKB)],
)
@pytest.mark.parametrize('address', [None, '   '])
def test_missing_drom_address_prevents_sending(
    result_folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    group: str,
    key: str,
    workbook: str,
    address: str | None,
) -> None:
    (result_folder / workbook).touch()
    if address is None:
        monkeypatch.delenv(key)
    else:
        monkeypatch.setenv(key, address)

    with patch(_SMTP) as smtp:
        deliveries = send_drom_prices(group)

    smtp.assert_not_called()
    assert len(deliveries) == 1
    delivery = deliveries[0]
    assert delivery.ok is False
    assert key in delivery.message


def test_smtp_trims_host_and_mail_addresses(result_folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (result_folder / _AKB).touch()
    monkeypatch.setenv('MAIL_SMTP_HOST', f' {_SMTP_HOST} ')
    monkeypatch.setenv('MAIL_LOGIN', f' {_MAIL_LOGIN} ')
    monkeypatch.setenv('DROM_AKB_RECIPIENT', f' {_AKB_RECIPIENT} ')

    with patch(_SMTP) as smtp:
        assert _run_machine([_COMMAND, 'akb']) == 0

    assert smtp.call_args.args[0] == _SMTP_HOST
    server = smtp.return_value.__enter__.return_value
    server.login.assert_called_once_with(_MAIL_LOGIN, _SMTP_FIXTURE)
    message = server.send_message.call_args.args[0]
    assert message['To'] == _AKB_RECIPIENT


def test_human_cli_returns_error_on_smtp_failure(result_folder: Path) -> None:
    (result_folder / _TIRE).touch()
    with patch(_SMTP, side_effect=OSError('SMTP недоступен')):
        assert _run_machine([_COMMAND, 'tire']) == 1


@pytest.mark.parametrize(
    ('has_tire_workbook', 'exit_code', 'tire_level', 'tire_message'),
    [
        (True, 0, logging.INFO, _TIRE),
        (False, 1, logging.ERROR, 'файл не найден'),
    ],
)
def test_human_cli_logs_success_and_failure(
    result_folder: Path,
    watch_logger: LoggerWatcher,
    has_tire_workbook: bool,
    exit_code: int,
    tire_level: int,
    tire_message: str,
) -> None:
    (result_folder / _AKB).touch()
    if has_tire_workbook:
        (result_folder / _TIRE).touch()
    records = watch_logger('app.run_drom')

    with patch(_SMTP):
        assert _run_machine([_COMMAND, 'all']) == exit_code

    (tires_level, tires_text), (akb_level, akb_text) = records()
    assert tires_level == tire_level
    assert tire_message in tires_text
    assert akb_level == logging.INFO
    assert _AKB in akb_text


@pytest.mark.parametrize(
    ('shortcut', 'names'),
    [
        ('1', [_TIRE]),
        ('2', [_AKB]),
        ('3', [_TIRE, _AKB]),
        ('q', []),
    ],
)
def test_main_menu_opens_drom_submenu(result_folder: Path, shortcut: str, names: list[str]) -> None:
    for name in (_TIRE, _AKB):
        (result_folder / name).touch()
    with patch('builtins.input', side_effect=['5', shortcut]), patch(_SMTP) as smtp:
        assert response_processing() is True
    server = smtp.return_value.__enter__.return_value
    assert [call.args[0]['Subject'] for call in server.send_message.call_args_list] == names


def test_reports_missing_recipient_without_blocking_other_group(
    result_folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for name in (_TIRE, _AKB):
        (result_folder / name).touch()
    monkeypatch.setenv('DROM_TIRE_RECIPIENT', '')
    with patch(_SMTP) as smtp:
        server = smtp.return_value.__enter__.return_value
        assert _run_machine([_COMMAND, 'all', '--json']) == 1
    server.send_message.assert_called_once()
    message = server.send_message.call_args.args[0]
    assert message['To'] == _AKB_RECIPIENT
    report = json.loads(capsys.readouterr().out)
    assert 'DROM_TIRE_RECIPIENT' in report['deliveries'][0]['message']
