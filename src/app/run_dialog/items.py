"""Пункты главного меню: действия, подписи и клавиши строкового ввода."""

import dataclasses
from enum import Enum


class AnswerResult(Enum):
    """Main actions"""

    MAKE_PRICE_BY_SUPPLIER = 'MakePriceBySupplier'
    UPDATE_ALL_SUPPLIER_PRICES = 'UpdateAllSupplierPrices'
    SHOW_HELP = 'ShowHelp'
    SEND_DROM = 'SendDrom'
    SEND_DROM_TIRE = 'SendDromTire'
    SEND_DROM_AKB = 'SendDromAkb'
    SEND_DROM_ALL = 'SendDromAll'
    EXIT = 'Exit'


@dataclasses.dataclass(frozen=True)
class MenuItem:
    """Пункт меню: действие и подпись. Клавиша назначается по порядку расположения."""

    action: AnswerResult
    label: str

    @property
    def key(self) -> str:
        """Клавиша быстрого выбора: номер по порядку, для выхода — 'q'."""
        return MENU_KEYS[self.action]

    @property
    def text(self) -> str:
        """Подпись пункта меню с клавишей быстрого выбора."""
        return f'{self.key} — {self.label}'


MENU_ITEMS: tuple[MenuItem, ...] = (
    MenuItem(AnswerResult.MAKE_PRICE_BY_SUPPLIER, 'сформировать общий прайс по прайсам поставщиков'),
    MenuItem(AnswerResult.UPDATE_ALL_SUPPLIER_PRICES, 'обновить прайсы всех поставщиков (API и почта)'),
    MenuItem(AnswerResult.SHOW_HELP, 'справка (README)'),
    MenuItem(AnswerResult.SEND_DROM, 'Отправить прайс на дром'),
    MenuItem(AnswerResult.EXIT, 'выход'),
)

EXIT_KEY = 'q'


def _assign_keys() -> tuple[dict[AnswerResult, str], str]:
    """Номера по порядку расположения; активация поставщиков стоит перед справкой и получает свой номер."""
    keys: dict[AnswerResult, str] = {}
    number = 0
    activation_key = ''
    for menu_item in MENU_ITEMS:
        if menu_item.action is AnswerResult.SHOW_HELP:
            number += 1
            activation_key = str(number)
        if menu_item.action is AnswerResult.EXIT:
            keys[menu_item.action] = EXIT_KEY
            continue
        number += 1
        keys[menu_item.action] = str(number)
    return keys, activation_key


MENU_KEYS, ACTIVATION_KEY = _assign_keys()

ANSWER_MAP: dict[str, AnswerResult] = {menu_item.key: menu_item.action for menu_item in MENU_ITEMS}


def index_by_key(char: str) -> int | None:
    """Индекс пункта по клавише быстрого выбора, если клавиша известна."""
    if not char:
        return None
    for index, menu_item in enumerate(MENU_ITEMS):
        if menu_item.key == char:
            return index
    return None
