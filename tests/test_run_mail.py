"""Обработчик меню: получение прайсов поставщиков из почты."""

import logging
from unittest.mock import MagicMock, patch

import pytest
from log_watch import LoggerWatcher, texts_at

from app.run_dialog import AnswerResult
from domain.exceptions import CoreExceptionError
from services.mail_service import MailService
from services.price_schema_service import PriceSchemaService

_ASK_ACTION = 'app.run.ask_action'
_RUN_LOGGER = 'app.run'
_RESOLVE = 'app.run.ServiceProvider.resolve'


def test_run_fetch_mail_prices(watch_logger: LoggerWatcher) -> None:
    """выгрузка прайсов из почты через сервис и сообщение о количестве файлов и поставщиках"""
    mail_service = MagicMock()
    mail_service.fetch_prices.return_value = [MagicMock(folder='stk'), MagicMock(folder='pioner')]
    entries = watch_logger(_RUN_LOGGER)

    with patch(
        _RESOLVE,
        side_effect={MailService: mail_service, PriceSchemaService: MagicMock()}.__getitem__,
    ):
        from app.run import run_fetch_mail_prices

        run_fetch_mail_prices()

    mail_service.fetch_prices.assert_called_once_with()
    assert texts_at(entries(), logging.INFO) == ['*** Прайсы из почты получены: 2 (stk, pioner). ***\n']


def test_response_update_all_supplier_prices() -> None:
    """пункт «обновить прайсы всех поставщиков» вызывает try_call"""
    with (
        patch(_ASK_ACTION, return_value=AnswerResult.UPDATE_ALL_SUPPLIER_PRICES),
        patch('app.run.try_call') as mock_try,
    ):
        from app.run import response_processing

        assert response_processing() is True
        assert mock_try.call_args.args[0].__name__ == 'run_update_all_supplier_prices'


def test_run_update_all_prices_order(watch_logger: LoggerWatcher) -> None:
    """источники вызываются по порядку; сводка API содержит только реально загруженных поставщиков"""
    calls = MagicMock()
    calls.zapaska.return_value = True
    calls.four_tochki.return_value = True
    calls.mim.return_value = True
    entries = watch_logger(_RUN_LOGGER)
    with (
        patch(_RESOLVE, side_effect={PriceSchemaService: MagicMock()}.__getitem__),
        patch('app.run.run_upload_zapaska_data', calls.zapaska),
        patch('app.run.run_upload_four_tochki_data', calls.four_tochki),
        patch('app.run.run_upload_mim_data', calls.mim),
        patch('app.run.run_fetch_mail_prices', calls.mail),
    ):
        from app.run import run_update_all_supplier_prices

        run_update_all_supplier_prices()
        assert [call[0] for call in calls.mock_calls] == ['zapaska', 'four_tochki', 'mim', 'mail']
    assert texts_at(entries(), logging.INFO) == ['*** Прайсы по API получены: 3 (zapaska, four_tochki, mim). ***\n']


def test_update_all_single_schema_guard() -> None:
    """сравнение схем — один раз на весь пакет обновлений, а не на каждый источник"""
    schema_service = MagicMock()
    with (
        patch(_RESOLVE, side_effect={PriceSchemaService: schema_service}.__getitem__),
        patch('app.run.run_upload_zapaska_data'),
        patch('app.run.run_upload_four_tochki_data'),
        patch('app.run.run_upload_mim_data'),
        patch('app.run.run_fetch_mail_prices'),
    ):
        from app.run import run_update_all_supplier_prices

        run_update_all_supplier_prices()

    schema_service.guard.assert_called_once_with()
    schema_service.guard.return_value.__enter__.assert_called_once_with()


def test_update_api_sources_without_new_files() -> None:
    from app.run import _update_api_sources

    outcomes = [(True, True), (True, False), (False, None)]
    with patch('app.run._try_api_update', side_effect=outcomes):
        uploaded, failed = _update_api_sources()

    assert uploaded == ['zapaska']
    assert failed == ['run_upload_mim_data']


def test_update_all_raises_on_failed_source() -> None:
    """сбой одного источника не отменяет остальные, но итог — ошибка домена, а не тихий успех"""
    mim = MagicMock()

    def run_upload_zapaska_data(*, log_success: bool = True) -> None:
        raise CoreExceptionError('zapaska down')

    with (
        patch(_RESOLVE, side_effect={PriceSchemaService: MagicMock()}.__getitem__),
        patch('app.run.run_upload_zapaska_data', run_upload_zapaska_data),
        patch('app.run.run_upload_four_tochki_data'),
        patch('app.run.run_upload_mim_data', mim),
        patch('app.run.run_fetch_mail_prices'),
        patch('services.async_utils.logger'),
    ):
        from app.run import run_update_all_supplier_prices

        with pytest.raises(CoreExceptionError, match='run_upload_zapaska_data'):
            run_update_all_supplier_prices()
    mim.assert_called_once_with(log_success=False)


def test_update_all_error_names_exact() -> None:
    with (
        patch(_RESOLVE, side_effect={PriceSchemaService: MagicMock()}.__getitem__),
        patch('app.run._update_api_sources', return_value=([], ['zapaska', 'mim'])),
        patch('app.run.try_call', return_value=True),
    ):
        from app.run import run_update_all_supplier_prices

        with pytest.raises(CoreExceptionError) as error:
            run_update_all_supplier_prices()
    assert str(error.value) == 'Не обновлены источники прайсов: zapaska, mim'
