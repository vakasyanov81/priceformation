"""Источник файлов прайса: glob по каталогу поставщика, без cfg."""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from domain.exceptions import SupplierNotHavePricesError
from domain.protocols import ConfigProvider
from parsers.base_parser.base_parser_config import ParserParams


def missing_prices_error(parser_params: ParserParams) -> SupplierNotHavePricesError:
    """Подсказать папку поставщика и маски файлов нужной секции."""
    supplier = parser_params.supplier
    templates = ', '.join(parser_params.file_templates)
    return SupplierNotHavePricesError(
        f'Прайсов у поставщика ({supplier.name}) не обнаружено! '
        f'Положите файлы в папку «file_prices/{supplier.folder_name}» в каталоге приложения. '
        f'Имена файлов с расширениями должны соответствовать одной из масок: {templates}.'
    )


class PriceSource(Protocol):
    """Список путей прайсов для папки поставщика и glob-шаблонов."""

    def list_files(self, folder_name: str, templates: Sequence[str]) -> list[str]:
        """Пути файлов в порядке шаблонов; внутри шаблона — порядок pathlib."""
        ...


class FilePricesSource:
    """Прайсы на диске: glob шаблонов в file_prices/<folder_name>/."""

    def __init__(self, config_provider: ConfigProvider) -> None:
        self._config_provider = config_provider

    def list_files(self, folder_name: str, templates: Sequence[str]) -> list[str]:
        supplier_folder = Path(self._config_provider.price_folder(folder_name))
        return _glob_price_files(supplier_folder, templates)


def _glob_price_files(supplier_folder: Path, templates: Sequence[str]) -> list[str]:
    """Собрать пути прайсов по glob-шаблонам."""
    found: list[str] = []
    for template in templates:
        found.extend(str(path) for path in supplier_folder.glob(template))
    return found
