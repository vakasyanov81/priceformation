# Задача 27. Исправить ошибки формирования прайсов и закрыть пробелы в тестах по отчёту mutmut

## Основание и границы

Проверен локальный отчёт `mutants/mutmut-analysis.{json,md}` от 12.12.2026. Сверка с рабочим деревом на `e3006da`. Все удаляемые строки из 376 diff найдены в текущих исходниках. У отчёта нет привязки к коммиту, повторный прогон мутаций не выполнялся.

| Статус | Количество | Проверка по `mutants/src/**/*.meta` |
|---|---:|---|
| Всего | 16 377 | Сумма всех статусов |
| Убиты | 16 001 | 15 944 с кодом 1 и 57 с кодом 3 |
| Выжили | 367 | Код 0, 111 файлов |
| Тайм-аут | 9 | Код −24 |

Все 376 имён и статусов совпали с сырыми данными. Оценка 16 001 / 16 368 = **97,76 %** (97,8 % в отчёте). Тайм-ауты исключены. По `pyproject.toml` mutmut берёт только покрытые строки и `tests/`. Интеграционные тесты в этот результат не входят. Список тестов у функции показывает её вызовы, но не гарантирует проверку каждой ветки.

Числа в квадратных скобках — позиции в массиве `interesting` с единицы, включая тайм-ауты. В конце дан указатель по исходникам и номерам mutmut. Группировка по общей причине. Один пункт может закрыть несколько вариантов мутации. Приоритеты предложены по влиянию на цены, дубли и отправку файлов.

## P1. Расхождения в исходном коде

Ниже приведены результаты отдельных проверок исходного кода без подмены мутантами. Мутации указаны как ориентир для поиска. Для каждого исправления сначала воспроизвести расхождение тестом.

- [x] **К1. Сохранить явный отрицательный признак шипов до группировки** [163–167]. По README, раздел о дублях, явный конфликт должен попасть в «Спорная». Для двух `RowItem` с `spike` «Да» и «Нет» функция `dispute_note` вернула «шип». После присваивания из `get_spike_title`, как в `RowEnricher._enrich_row_item`, значения стали «Да» и пустой строкой, метка исчезла. Также теряется «yes». Тест `tests/test_base_parser/test_spike_title.py` закрепляет пустую строку для «нет», а `tests/test_parsers/test_common_price_dispute.py` передаёт сырые значения напрямую. Разделить данные для сравнения и отображения. Сохранить принятый формат выгрузки. Проверить через обогащение и группировку пары да/нет, yes/no, ш./нет, да/пропуск, да/yes. Только первые три дают «шип».
  Исходный признак сохраняется при обогащении. В выгрузке «Да» выводится для да/yes/ш., для остальных значений колонка остаётся пустой. Все пять пар проходят через обогащение и группировку в `test_grouping_keeps_explicit_spike_conflict_after_enrichment`.

- [x] **К2. Устранить деление на ноль при наличии РРЦ без закупа** [110, соседняя ветка]. Вызов `MarkupPolicy(MarkupRulesConfig(max_recommended_percent_markup=0.2), ()).apply(0, 1500)` дал `ZeroDivisionError`. `RowProcessor.add_price_markup` подставляет 0 при отсутствии закупа, а `recommended_percent` проверяет только РРЦ. Деление происходит уже при проверке минимума. Согласовать обработку такой строки (отклонение с диагностикой или расчёт без процента), проверить нулевой и отсутствующий закуп с РРЦ и без неё. Исключить аварийное завершение расчёта остальных строк. Охватить базовую политику в `tests/test_base_parser/test_markup_policy.py`.
  При нулевом закупе базовая политика возвращает РРЦ или 0 и не считает наценку. Финальный отбор прайса по-прежнему требует закуп. Тесты `test_apply_without_purchase_price_uses_rrc_only` и `test_add_price_markup_continues_after_row_without_purchase_price` воспроизводят падение и проверяют расчёт следующей позиции.

- [x] **К3. Согласовать верхнюю границу РРЦ с правилами бизнеса** [110]. Согласовано сохранение РРЦ при превышении порога. При закупе 1000, РРЦ 1500 и пороге 0,2 отпускная цена равна 1500, если правила подмены РРЦ и абсолютного минимума не срабатывают. README уточнён.
  Мутация `MarkupPolicy.apply` № 23 эквивалентна. При заданной РРЦ ветка исключалась проверкой наличия РРЦ, а при её отсутствии подстановка `None` сохраняла процент 0. Сравнение исходной, мутированной и новой политики дало одинаковые цены на 504 комбинациях входов. Убрана проверка превышения, отрицательный порог при отсутствии РРЦ применяется по прежнему правилу. `test_apply_keeps_rrc_regardless_of_maximum` покрывает значения ниже, на границе и выше порога, а также нулевой и отрицательный пороги. `test_apply_max_on_no_rrc_uses_map`, `test_apply_max_off_uses_map` и `test_apply_without_rrc_keeps_negative_maximum` проверяют расчёт без РРЦ.

- [x] **К4. Исключить невозможные даты при выборе XLSX для Дрома** [366–368]. Временная папка с `price_drom_tire_2026-12-01.xlsx` и `price_drom_tire_2026-13-40.xlsx` дала второй файл. В `services/drom_prices.py::_latest_workbook` регулярное выражение проверяет форму, затем сравниваются имена. По README нужен последний по дате файл. Проверять календарную дату до выбора максимума. Добавить в `tests/test_cli/test_drom_delivery.py` несуществующий день, корректный високосный день, только неверные имена и пустую папку. При отсутствии подходящей книги SMTP не вызывается для этой группы, вторая отправляется. Удаление ключа сортировки само по себе эквивалентно для путей одной папки с одинаковым префиксом.
  Дата проверяется через `date.fromisoformat` перед отбором файлов. Тесты в `test_drom_delivery.py` покрывают високосный день, неверный день и месяц, неверный формат имени, папку вместо файла, пустую папку и продолжение отправки АКБ.

## P1. Пробелы в проверках внешних контрактов

- [x] **Т1. Отсутствующие настройки почты** [52–65]. Фикстура `result_folder` задаёт все переменные, тесты подставляют пустую строку. Изолировать загрузку .env, удалять по одному ключу через monkeypatch. Проверить доменную ошибку с именем ключа вместо AttributeError, пробелы в адресе и хосте, отсутствие отправки. Отдельно проверить обе группы. Для пароля None и пустая строка одинаково ложны.
  В `test_drom_delivery.py` загрузка .env изолирована. Тесты проверяют отсутствие каждого ключа SMTP, пустые адреса обеих групп и пробелы вокруг реальных адресов и хоста. При неполных настройках соединения нет.
- [x] **Т2. Параметры SMTP и содержимое письма** [66–83]. В `test_drom_delivery.py` проверяются хост, авторизация, адресат, тема и байты. Добавить проверки From, полного MIME-типа XLSX, порта 465, тайм-аута 30 и передачи контекста из `ssl.create_default_context` в SMTP_SSL. Использовать подмену без сети. Сравнивать заголовки и тип содержимого с учётом правил регистра.
  `test_json_sends_latest_workbooks_to_separate_recipients` проверяет параметры обоих SMTP_SSL-соединений, передачу TLS-контекста, заголовки и MIME-тип вложений. Сеть не используется.
- [x] **Т3. Результат каждой отправки** [362–365, 369–373]. Общий статус скрывает потерю группы, None вместо False и испорченное сообщение. Для успеха, отсутствия файла, адреса и OSError проверить точный group, булев ok, смысл сообщения, имя книги при успехе и продолжение второй отправки.
  `test_service_reports_each_delivery` проверяет статус и сообщение для каждой группы при успехе, отсутствии файла или адреса и ошибке SMTP. После каждого отказа проверяется отправка АКБ.
- [x] **Т4. Машинный ответ Дрома** [14–26]. В `app/run_drom.py` подменить монотонные часы, проверить action и длительность на успехе и ошибке настроек, тип и текст ошибки, набор полей компактного ответа. Текущая проверка подстроки MAIL_PASSWORD пропускает порчу остального ответа.
  Тесты машинного ответа проверяют набор ключей, действие и округлённую длительность с управляемыми монотонными часами. Ошибка настроек сверяется по типу и сообщению.
- [x] **Т5. Обычная команда Дрома** [27–30]. Успех меню не проверяет код возврата CLI. Вызвать команду без --json при полном успехе и частичном отказе. Ожидать 0 и 1 соответственно, INFO для успеха и ERROR для ошибки.
  `test_human_cli_logs_success_and_failure` проверяет коды возврата 0 и 1 и уровни INFO/ERROR для двух групп при обычном запуске.
- [x] **Т6. Обновление API без новых файлов** [2]. В `tests/test_run_mail.py` передать результат `(True, False)` между успешной загрузкой и сбоем. Проверить оба списка `_update_api_sources`. Источник без обновлений не должен попасть в ошибки.
  `test_update_api_sources_without_new_files` проверяет, что в списке загрузок только «Запаска», а в списке ошибок только МИМ. Точечная проверка мутации `app.run.x__update_api_sources__mutmut_14` падает из-за лишних «Форточек» в списке ошибок.
- [x] **Т7. Форматы общего прайса** [194–201]. В `tests/test_parsers/test_common_price_output.py` передать фиксированную дату, отличную от сегодняшней, и включить JSONL. Проверить имена и формат для каждого пути записи, отдельно XLSX по умолчанию. Значения по умолчанию скрывают потерю аргументов.
  `test_jsonl_template_names_use_one_date` проверяет три выбранных шаблона, отчёт дублей и метаданные; `test_default_output_is_xlsx_with_one_date` проверяет три файла по умолчанию. В обоих случаях дата фиксирована как 2000-01-02, файлы записываются во временную папку. `just ci-compact` прошёл.
- [x] **Т8. Координаты заголовков XLSX** [241]. В тесте схемы создать книгу с пустыми верхней строкой и левой колонкой. Проверить заголовок по исходному номеру колонки и start_row. На плотном листе сдвиг от skip_empty_area незаметен.
  `test_xlsx_head_keeps_empty_top_row_and_left_column` читает реальную книгу с шапкой в B2/C2 и данными с третьей строки; проверяет сохранение пустой первой строки и номера колонок 1/2. `just ci-compact` прошёл.
- [x] **Т9. Передача правил сезона** [101–103, 115–119]. Провести строку через фабрику с непустым model_seasons. Проверить совпадение только в source_title, приоритет явного сезона, «ЗИМА», «ЛЕТО» и сохранение неизвестного значения. Прямой тест нормализатора пропускает потерянные hooks.
  `test_factory_passes_model_seasons_to_enrichment` проводит строку через `make_row_enricher` с заменой собранного title и проверяет оба правила модели, приоритет явного сезона, нормализацию «ЗИМА»/«лето» и неизвестное значение. `just ci-compact` прошёл.
- [x] **Т10. Повторный разбор названия** [120–122, 134–137]. Для ParamsFromTitle и ParamsBeforeTitle пройти обогащение и шаг title. Проверить, что параметры извлекаются один раз и уточнённые поля сохраняются при повторной сборке. Одинаковое название после двух разборов скрывает ошибку.
  `test_title_step_does_not_repeat_parameter_extraction` проводит обе стратегии через первичную подготовку и шаг `title` pipeline, считает вызовы извлечения и проверяет сохранение уточнённой модели. `just ci-compact` прошёл.
- [x] **Т11. Приоритет колонки** [304–307]. Через make_title_strategy и wrap_with_params передать конфликтующие значения из колонки и названия при включённой сборке. Проверить оба значения column_first и итоговое поле.
  `test_compose_column_priority_reaches_wrapped_strategy` проверяет оба значения `column_first`: итоговое название берёт бренд из нужного источника, поле производителя сохраняет исходную колонку. `just ci-compact` прошёл.
- [x] **Т12. Диск из API без префикса** [298–302]. Проверить путь через title_params для строки без слова «Диск» с размером и крепежом, затем без крепежа. Проверить разобранные поля и отказ во втором случае. Обычный заголовок не отличает bare=True.
  `test_before_title_parses_disk_without_disk_prefix` дополнен проверками размера и DIA; `test_before_title_rejects_bare_disk_without_fasteners` проверяет отказ при отсутствии крепежа. `just ci-compact` прошёл.
- [x] **Т13. Синонимы сезона** [155–162]. В test_common_price_dispute сравнить «зима» с «Зимняя» и «лето» с «Летняя» внутри одной группы. Сейчас зимние варианты сравниваются с летом, разные строки остаются разными даже при поломке нормализации.
  `test_season_synonyms_within_same_group_do_not_conflict` проверяет обе пары внутри одной группы. `just ci-compact` прошёл.
- [x] **Т14. Изоляция дублей** [173–175]. Смешать две товарные группы с одинаковым номером дубля. Проверить порядок и исключение отдельно для каждой, включая отсутствие номера. Одна группа маскирует потерю product_group.
  Контракт сохраняет `list[RowItem]`: `RowItem.product_group` всегда `ProductGroup.TIRE_AND_DISK`, поэтому сценарий двух товарных групп недостижим. Мутации удаления `product_group` из `_group_of` и `_double_group` проверены отдельно: на допустимых строках обе эквивалентны. `test_priority_missing_group_id_does_not_collide_with_group_one` ловит подмену отсутствующего номера на 1 в `_group_of`; тест падал под этой мутацией. `test_unassigned_duplicates_remain_separate_from_zero_group` проверяет, что `exclude_doubles` не объединяет строки без номера с группой 0. `just ci-compact` прошёл.
- [x] **Т15. Диагностика конфигов** [311–319, 321–329, 331–334]. Для defaults, секции АКБ, шин, категорий, правил сезона и неизвестной стратегии испортить по одному полю. Проверять файл, группу, индекс секции и путь ключа в ConfigValidationError. Проверка только типа ошибки пропускает подмену where и id. Использовать тестовые копии.
  Существующие `test_error_path` и `test_product_groups` проверяют defaults и слоты шин. Новые `test_group_section_error_names_source_and_key`, `test_group_error_names_source_and_key` и `test_model_season_error_names_section_and_pattern` закрепляют полный путь для секций АКБ, группы, категории, неизвестной стратегии и правил сезона. `just ci-compact` прошёл.

## P2. Проверки отдельных компонентов

Здесь перечислены сценарии для проверки. Если на допустимых данных изменение нельзя наблюдать, записать доказательство эквивалентности. Не вводить проверки приватного состояния ради счётчика.

- [x] **Т16. Навигация** [9–12]. Проверить приглашение подменю Дрома и неподдерживаемую клавишу в середине списка. Выделение должно сохраниться.
  `test_drom_line_menu_passes_full_prompt_and_answers` проверяет приглашение и действия, `test_unknown_key_keeps_middle_selection` — сохранение выделения. `just ci-compact` прошёл.
- [x] **Т17. Ошибки IMAP** [44–50]. Подать несколько фрагментов ответа, повреждённые байты и пустой ответ. Проверить разделение причин, замещающий символ и резервное сообщение.
  `test_connect_folder_error` проверяет полное сообщение об отказе SELECT и закрытие соединения. Изолированная проверка тех же ответов выявила мутации [44–45, 47–50]. В [46] `UTF-8` и `utf-8` разрешаются в один кодек Python. `just ci-compact` прошёл.
- [x] **Т18. Диагностика сети** [41–43, 111]. Проверить сообщение DoH с несколькими разделителями и наличие traceback при ошибке чтения исправлений. Сравнить существенные части через watch_logger.
  `test_doh_failure_logs_endpoint_without_query` передаёт шаблон с двумя `?`: замена `split` на `rsplit` в [42] оставляет часть запроса в диагностике. Мутации [41, 43] эквивалентны, поскольку первый фрагмент `split` не зависит от положительного лимита или его отсутствия. `test_invalid_file_raises_error` проверяет путь и traceback в записи об ошибке чтения XLSX. Подмена traceback на `None` в [111] убирает проверяемые строки. `just ci-compact` прошёл.
- [x] **Т19. Декодирование письма** [215–217]. Передать необъявленную кодировку и кириллицу в теле письма. Проверить текст после декодирования по умолчанию.
  Сценарии уже покрыты тестами `test_undeclared_charset_falls_back_to_utf8`, `test_undeclared_charset_replaces_invalid_bytes` и `test_unknown_charset_falls_back_to_utf8_with_replace`. В [215] при отсутствии charset неизвестное имя `XXutf-8XX` вызывает `LookupError`, после которого применяются те же UTF-8 и замена повреждённых байтов; при заданном charset подстановка не используется. В [216–217] `UTF-8` и `utf-8` обозначают один кодек. Изолированная проверка исходника и всех трёх мутаций дала одинаковый текст. `just ci-compact` прошёл.
- [x] **Т20. Сборка парсера** [97–100, 108–109, 129–132, 150]. Передать отличающиеся от стандартных настройки, политику наценки и общий счётчик. Проверить цену и увеличение статистики у владельца после обработки строки, создание обработчика без готового pipeline.
  `test_make_parser_uses_explicit_policy_and_shares_statistics` проверяет настройки обработчика, итоговую цену по явно переданной политике и счётчик у парсера [97–100]. `test_handler_records_rejected_title_in_own_stats` проверяет обработчик с pipeline из фабрики и без готового pipeline [129–132]. В изолированном прогоне обе группы мутаций выявлены. В [108–109] настройки берутся из переданного обработчика, а в [150] наценка АКБ использует только неизменную карту процентов, поэтому эти мутации эквивалентны. `just ci-compact` прошёл.
- [x] **Т21. Нулевой остаток** [107, 123, 354]. Для неизвестной категории и остатка ниже минимума проверить значение после приведения RowItem. Отдельно проверить выгрузку АКБ для None, пустой строки, нуля и положительного остатка. Зафиксировать, где значения становятся одинаковыми.
  В [107, 123] передача `None` и `0` в `RowItem.set_field` даёт целый 0 после приведения. Это значение уже проверяется в `test_zero_rest_without_category_only_when_flag_and_no_type` и `test_apply_min_rest_zeroes_below_min`. В [354] пустая строка становится `None` в `BatteryItem.from_fields`, а передаваемый фильтру остаток имеет тип `int | None`, поэтому замена `''` на `'XXXX'` эквивалентна. Дополненный `test_drom_battery_defaults_format_and_empty_stock_filter` проверяет все четыре входа: `None` и пустая строка исключаются, положительный остаток записывается, строка с 0 сохраняется с пустой ячейкой по общему правилу записи. `just ci-compact` прошёл.
- [x] **Т22. Выбор секции и маршрутизация** [112–114, 124–125]. Проверить отсутствие колонки селектора, состояние до разрешения файлов и повторный вызов. Сравнить результат отбора и диагностический контекст.
  `test_initial_routing_state_requires_resolved_files` проверяет полную диагностику [114], восстановление после вызова до разрешения путей и повторный результат без нового чтения. `test_selection_rejects_products_before_root_and_preserves_zero_stock` проверяет возврат булева `False` до заголовка [124] и отбрасывание строки без колонки селектора после заголовка. В [112–113] оба флага читаются только через `not`, где `None` и `False` равнозначны. В [125] до `pop` доходит только строка с непустым значением колонки, поэтому ключ уже есть в словаре. `just ci-compact` прошёл.
- [x] **Т23. Настройки АКБ** [151–152, 320]. Проверить выбор XLS при отсутствии vendor и значение catalog_name без явного поля. Если путь доступен только в тестовом конструкторе, отметить это.
  `test_battery_parser_without_vendor_reads_workbook` читает реальный XLSX через прямой вызов конструктора без vendor. Штатная сборка через реестр всегда передаёт конфиг поставщика. Мутации [151–152] эквивалентны: `data_reader_for` выбирает JSON только для точного значения `json`, остальные варианты выбирают `XlsReader`. `test_battery_only_config_has_no_tire_sections` проверяет пустое `catalog_name` у секции без этого поля и выявляет подмену [320]. `just ci-compact` прошёл.
- [ ] **Т24. Ключи дублей** [176–191]. Сравнить пары с TL/TT в поле и названии, разной слойностью, пустым диаметром и разными хвостами дисков. Проверять равенство и различие групп. Единая смена регистра внутреннего ключа может сохранять разбиение.
- [x] **Т25. Склейка модели** [192–193]. Для `can_join(frozenset({'ice', 'max'}), ('other', 'icemax'))` ожидать True. Проверить запрет повторного использования слов. Перестановка порядка найденной пары при вычитании из множества эквивалентна.
  `test_join_skips_unrelated_word_before_match` выявляет [193], а `test_join_cannot_reuse_word_in_two_pairs` проверяет запрет повторного использования слова. В [192] замена направления разбиения переставляет слова пары, которые затем вычитаются из множества. `just ci-compact` прошёл.
- [x] **Т26. Алиасы производителя** [209–211, 303]. Проверить запись с group без aliases, пустую карту, совпадение в начале названия и отсутствие совпадения. Сопоставить результаты поиска и группировки.
  `test_group_without_aliases_keeps_brand_searchable` сопоставляет поиск имени и выбор группы, в том числе отсутствие совпадения внутри слова. Тест пустой карты и `None` выявляет [211]. В [209–210] `[]` и `None` дают пустой кортеж, а в [303] поиск возвращает либо пару строк, либо пару `None`, поэтому результат не меняется. `just ci-compact` прошёл.
- [x] **Т27. Автоснабжение** [244–247]. Проверить дробный размер с запятой и последовательные разные manufacturer и brand перед моделью. Убедиться, что удалены оба префикса, дробные части сохранены. В [245–246] меняется только ext. По _SIZE_INCH внешний диаметр состоит из 2–3 цифр, в остальных ветках он пуст. Замена запятой здесь избыточна.
  Новый тест с размером `31x10,5R15,5` и двумя префиксами выявляет [244]: мутант оставляет бренд в модели. В [245–246] внешний диаметр пуст либо содержит только цифры, поэтому замена запятой не влияет на результат. В [247] ни пустая строка, ни резервная строка не начинаются с размера. `just ci-compact` прошёл.
- [x] **Т28. Размер и толщина диска** [248–250, 289–290, 294–296]. Передать толщину с пробелами и модель с хвостом. Проверить извлечение и однократное включение хвоста при обеих стратегиях сборки.
  Тесты в `test_title_compose.py` и `test_disk_title_parser.py` проверяют дробную толщину и однократное включение хвоста. Контракт вложенной стратегии выявляет [296]. [248] даёт тот же результат для раздельных параметров, но расходится на некорректной строке `16 10 26мм мм`, где удаление блока отверстий создаёт ложное совпадение `16 мм` в исходной реализации. [249] меняет неиспользуемое значение по умолчанию. В [250, 289, 290, 294] резервная строка не содержит распознаваемых хвостов, а путь [295] недостижим для пустого названия. `just ci-compact` прошёл.
- [x] **Т29. Маркеры и ось шины** [233–240, 251–255, 293]. Проверить M+S отдельно от 3PMSF, смешанный регистр, пропуски, ось спецшины и грузовой шины. Проверить отсутствие лишних токенов. Подмена 'Mm' на 'XXMmXX' сохраняет попадание всех допустимых первых букв.
  Пять сценариев `TireCompose` в `test_title.py` проверяют раздельный вывод M+S и 3PMSF, ось спецшин и грузовых шин и отсутствие лишних токенов. Для [233–236, 238–239, 251] резервная строка не распознаётся, в [237] регулярное выражение гарантирует первую букву M/m либо цифру 3. В [240, 253–255, 293] обе подстановки дают пустой токен оси, а в [252] сборщик размера отбрасывает и пустую строку, и `None`. `just ci-compact` прошёл.
- [x] **Т30. Токены названия** [266–272]. Проверить пробелы после размера внутри строки, регистр PR и разделителя камеры, вложенные и незакрытые скобки в конце. Проверять поля до и после сборки, отметить нормализацию регистра.
  Тесты в `test_tire_title_parser.py` сверяют поля и итоговое название. [266] пропускает запрет открывающей скобки в хвосте после суффикса размера, а [270] оставляет описание назначения внутри модели. [267–268] эквивалентны из-за регистронезависимого поиска PR и последующего `upper()`. При [269] регулярное выражение всё равно отклоняет внутреннюю закрывающую скобку. [271–272] эквивалентны из-за регистронезависимого сопоставления `x/X`. `just ci-compact` прошёл.
- [x] **Т31. Двойники** [276–283]. Проверить символ между «А» и «а» вне русского алфавита, например «[», смешанное слово с разделителем и пустой title. Проверить отсутствие ложной правки. С захватывающей группой split даёт 1, 3, 5… частей, поэтому пороги >1 и >2 совпадают.
  Тесты в `test_homoglyphs.py` проверяют границы алфавита и сохранение отсутствующего `title` при исправлении технического поля, что выявляет [283]. [276] эквивалентна для всех кодовых точек Unicode после `lower()`. В [277] без разделителя латинский сосед совпал бы с самой исправляемой частью, [278] эквивалентна при всегда нечётном числе частей, [279–281] при гарантированных парах из `fix_part`, а в [282] резервная строка не содержит исправляемых двойников. `just ci-compact` прошёл.
- [ ] **Т32. Выбор стратегии названия** [284–285, 291–292, 308–309]. Проверить шину с упоминанием камеры, отдельную камеру и ленту, одиночный «шип» и пустой остаток после бренда. Сравнить выбранный тип и отсутствие лишнего префикса.
- [ ] **Т33. Параметры чтения** [330]. Проверить, используется ли результат read_int при пропущенном start_row. Если это только валидация, смена допустимого значения по умолчанию не влияет на загруженную модель.
- [ ] **Т34. Имена и коллизии результатов** [343–350]. Проверить суффикс JSONL, недопустимое имя, повтор пути в одной группе и разрешённую общую книгу с разными листами. Сверить владельца в диагностике. Окончание точкой или пробелом уже несовместимо с обязательным .xlsx.
- [ ] **Т35. Выбор шаблона** [351–353]. Использовать реальный вложенный модуль и проверить последнее имя, например for_drom. При maxsplit=1 и наличии точки индексы +1 и −1 выбирают второй элемент. Изменение лимита при сохранении −1 тоже не влияет на имя.
- [ ] **Т36. Повреждение метаданных** [340]. Проверить, что ошибка check_existing указывает конкретный файл и каталог результата.
- [ ] **Т37. Запись XLSX** [335–337, 355–358]. Проверить номер строки заголовка по умолчанию, первую пустую ячейку, увеличение ширины и независимость колонок. Выяснить, читаются ли начальные значения до перезаписи.
- [ ] **Т38. Чтение XLSX** [359–361]. Проверить пустой лист, ровно max_columns и завершение после пустых строк. При равенстве cols и лимита обе ветки выбирают одно число.
- [ ] **Т39. Схемы прайсов** [242, 374–376]. Проверить пустой источник, JSON и книгу, вложенный guard и повторяющиеся предупреждения. Для взаимоисключающих форматов проверить инвариант входа. Начальное значение _copied перезаписывается при входе во внешний guard.

## P3. Отделить эквивалентные изменения от недостающих сценариев

- [ ] **Э1. Регистр и стандартные функции** [39–40, 51, 87–89, 142–143, 218–232]. Регистр имён почтовых и HTTP-заголовков, названий кодировок и бесконечности обычно не меняет результат. Для url_filename последний элемент rsplit при любом положительном лимите одинаков. Подтвердить на используемых типах.
- [ ] **Э2. Ограничение количества замен** [84–86, 202–205, 256–265]. В canon_diameter и _strip_size_noise шаблоны привязаны к краю, повторного совпадения нет. Отдельно проверить принятие строчной r и допустимость нескольких закрывающих скобок в XML-имени для _local.
- [ ] **Э3. Строгий zip** [104–106, 126–128, 139–141, 144–149, 212–214, 279–281]. Проверить происхождение длин пар. Если они равны по построению, сохранить strict как защиту. Для независимых списков добавить случай расхождения.
- [ ] **Э4. Внутренние метки конфликта** [155–172]. _conflict_label считает число различных непустых значений. Последовательное переименование «да» в другую уникальную строку для XL не наблюдается. Проверять разные и одинаковые признаки, включая отсутствие XL у обеих строк. Отделить это от К1 и Т13.
- [ ] **Э5. Начальные значения, флаги и недостижимые альтернативы** [1, 3–6, 31–34, 90, 95–96, 243, 286, 310, 341–342]. Проверить, различает ли потребитель None и False, читается ли значение до присваивания. В _assign_keys выход стоит последним, поэтому break и continue сейчас равнозначны. В _supplier_order первая компонента отделяет текстовые коды от числовых, вторая постоянна для всех текстовых кодов. Замена 0 на 1 порядок не меняет.
- [ ] **Э6. Пустые строки и резервные значения** [35–38, 133, 138, 153–154, 206–208, 273–275, 287–288, 297]. Для каждой функции проверить допустимые None и пустую строку. Если 'XXXX' также не совпадает с регулярным выражением или отбрасывается до вызова, отметить эквивалентность. Для _canon сравнить конфликт двух реально разных значений и пару, различающуюся только регистром.

## Тайм-ауты и достоверность отчёта

- [ ] **А1. Ввод и навигация** [7–8, 13]. Подмена результата чтения или обработки клавиши лишает цикл условия выхода. Повторить с конечной последовательностью ответов и явным провалом при лишнем чтении.
- [ ] **А2. Поиск алиаса** [91–94]. Проверить совпадение внутри слова перед допустимым вхождением и случай без отдельного слова. Потеря продвижения позиции может зациклить поиск. В [91] цикл ждёт −2 вместо возвращаемого find значения −1. В [92–94] поиск снова захватывает прежнее совпадение.
- [ ] **А3. Выдача кода JSONL** [338–339]. Проверить свободный первый номер и несколько подряд зарезервированных номеров. Инверсия условия или сброс индекса может зациклить поиск. Повторять изолированно с внешним лимитом времени.
- [ ] **А4. Уточнить 57 завершений с кодом 3**. В pipelines/mutmut_stats/models.py они отнесены к killed. Проверить причину по протоколу запуска и повторить подозрительные случаи. По одному коду нельзя подтвердить падение проверяемого утверждения.

## Приёмка

- [ ] Для К1–К4 записаны решения и воспроизводимые проверки. Исправления закрывают причину в соответствующем слое. Формат вывода и изменение цен согласованы.
- [ ] Для каждой группы указать добавленный тест и пойманные мутации либо основание эквивалентности на допустимых входах. Не проверять произвольное написание внутренних строк. Не расширять исключения mutmut ради процента.
- [ ] После правок выполнить `just ci-compact`, затем `just mutate` и обновить отчёт командой `uv run python -m pipelines.mutmut_stats`. Сохранить исходную сводку до перезапуска. Сравнить по функциям и diff, отдельно показать остаток выживших и тайм-аутов.

## Указатель к исходному прогону

В последнем столбце указаны номера после `__mutmut_` в порядке отчёта. Знак ⏱ отмечает тайм-ауты. Для остальных записей статус survived.

| Позиции | Файл относительно src/ | Функция | Номера |
|---|---|---|---|
| 1 | `app/parse_report.py` | `dump_json` | 2 |
| 2 | `app/run.py` | `_update_api_sources` | 14 |
| 3 | `app/run_dialog/help_format.py` | `colorize_markdown` | 2 |
| 4–6 | `app/run_dialog/items.py` | `_assign_keys` | 4, 5, 14 |
| 7–8 ⏱ | `app/run_dialog/line_fallback.py` | `read_action` | 2, 3 |
| 9 | `app/run_dialog/menu.py` | `ask_drom_action` | 2 |
| 10–12 | `app/run_dialog/navigation.py` | `_handle_press` | 5, 7, 8 |
| 13 ⏱ | `app/run_dialog/navigation.py` | `navigate` | 2 |
| 14–26 | `app/run_drom.py` | `_emit_deliveries` | 1, 5, 7, 8, 9, 11, 15, 16, 18, 23, 25, 26, 27 |
| 27–28 | `app/run_drom.py` | `_show_deliveries` | 4, 5 |
| 29–30 | `app/run_drom.py` | `run_drom_command` | 7, 9 |
| 31 | `app/run_machine.py` | `_reference_payload` | 9 |
| 32–34 | `domain/battery/offer.py` | `BatteryOffer.__post_init__` | 3, 12, 21 |
| 35 | `domain/row_item/disk_name_extras.py` | `disk_name_extras` | 1 |
| 36 | `domain/row_item/markdown_title.py` | `is_markdown_title` | 5 |
| 37 | `domain/row_item/production_plant.py` | `production_plant` | 4 |
| 38 | `domain/row_item/production_year.py` | `production_year` | 3 |
| 39–40 | `infrastructure/mail/doh.py` | `_doh_addresses` | 8, 9 |
| 41–43 | `infrastructure/mail/doh.py` | `_log_doh_failure` | 5, 6, 8 |
| 44–50 | `infrastructure/mail/imap.py` | `_select_failure_reason` | 3, 10, 12, 13, 14, 15, 16 |
| 51 | `infrastructure/mail/imap.py` | `_unquote` | 7 |
| 52–62 | `infrastructure/mail/smtp.py` | `get_drom_account` | 3, 5, 8, 11, 13, 16, 19, 21, 24, 28, 30 |
| 63–65 | `infrastructure/mail/smtp.py` | `get_drom_recipient` | 12, 14, 15 |
| 66–83 | `infrastructure/mail/smtp.py` | `send_workbook` | 2, 3, 4, 5, 8, 9, 12, 13, 22, 23, 24, 25, 27, 28, 29, 31, 32, 33 |
| 84–86 | `infrastructure/remote/four_tochki_client.py` | `_local` | 4, 5, 7 |
| 87 | `infrastructure/remote/four_tochki_client.py` | `_raise_on_http_status` | 9 |
| 88 | `infrastructure/remote/zapaska_client.py` | `_request_zapaska` | 21 |
| 89 | `infrastructure/remote/zapaska_client.py` | `basic_auth` | 5 |
| 90 | `parsers/all_vendors.py` | `_supplier_order` | 5 |
| 91–94 ⏱ | `parsers/base_parser/alias_search.py` | `find_bounded` | 12, 21, 23, 25 |
| 95 | `parsers/base_parser/base_finder.py` | `BaseFinder.__init__` | 2 |
| 96 | `parsers/base_parser/base_finder.py` | `BaseFinder._search` | 9 |
| 97–99 | `parsers/base_parser/base_parser.py` | `BaseParser.__init__` | 26, 27, 30 |
| 100 | `parsers/base_parser/base_parser.py` | `make_parser` | 3 |
| 101–103 | `parsers/base_parser/base_parser_title.py` | `replace_season` | 3, 4, 5 |
| 104–106 | `parsers/base_parser/category_finder.py` | `skipped_unknown_categories_message` | 3, 5, 6 |
| 107 | `parsers/base_parser/category_service.py` | `CategoryService.zero_rest_without_category` | 6 |
| 108–109 | `parsers/base_parser/config_driven_parser.py` | `make_config_driven_parser` | 1, 4 |
| 110 | `parsers/base_parser/markup_policy.py` | `MarkupPolicy.apply` | 23 |
| 111 | `parsers/base_parser/nomenclature_correction.py` | `_read_corrections` | 3 |
| 112–113 | `parsers/base_parser/routing.py` | `VendorRouting.__init__` | 14, 16 |
| 114 | `parsers/base_parser/routing.py` | `VendorRouting._route_all` | 4 |
| 115 | `parsers/base_parser/row_enricher.py` | `RowEnricher.__init__` | 6 |
| 116 | `parsers/base_parser/row_enricher.py` | `RowEnricher._enrich_row_item` | 23 |
| 117–119 | `parsers/base_parser/row_enricher.py` | `make_row_enricher` | 6, 12, 28 |
| 120–122 | `parsers/base_parser/row_pipeline.py` | `RowPipeline._run_step` | 13, 15, 16 |
| 123 | `parsers/base_parser/row_processor.py` | `apply_min_rest` | 5 |
| 124 | `parsers/base_parser/section_selection.py` | `SectionSelection.__init__` | 2 |
| 125 | `parsers/base_parser/section_selection.py` | `SectionSelection.accepts` | 14 |
| 126–128 | `parsers/base_parser/section_selection.py` | `_selected_sections` | 4, 7, 8 |
| 129–130 | `parsers/base_parser/tire_and_disk_handler.py` | `TireAndDiskHandler.__init__` | 5, 8 |
| 131–132 | `parsers/base_parser/tire_and_disk_handler.py` | `make_handler` | 5, 8 |
| 133 | `parsers/base_parser/title_filter.py` | `TitleFilter.is_valid_title` | 6 |
| 134–135 | `parsers/base_parser/title_service.py` | `TitleService._pipeline_title` | 1, 2 |
| 136–137 | `parsers/base_parser/title_service.py` | `TitleService.set_prepared_title` | 1, 5 |
| 138 | `parsers/base_parser/warehouse_order.py` | `apply_warehouse_order` | 3 |
| 139–141 | `parsers/battery/group_keys.py` | `resolve_optional` | 4, 7, 8 |
| 142–143 | `parsers/battery/grouping.py` | `offer_price` | 6, 7 |
| 144–149 | `parsers/battery/grouping.py` | `split_optional` | 9, 11, 12, 16, 19, 20 |
| 150 | `parsers/battery/handler.py` | `BatteryHandler.__init__` | 4 |
| 151–152 | `parsers/battery/parser.py` | `BatteryParser.__init__` | 14, 15 |
| 153 | `parsers/battery/title.py` | `normalize_title` | 30 |
| 154 | `parsers/common_price/availability.py` | `is_on_order` | 4 |
| 155–162 | `parsers/common_price/dispute.py` | `_season_label` | 9, 10, 11, 12, 16, 17, 18, 19 |
| 163–167 | `parsers/common_price/dispute.py` | `_spike_label` | 5, 13, 14, 20, 21 |
| 168–172 | `parsers/common_price/dispute.py` | `_xl_label` | 3, 4, 7, 8, 9 |
| 173–174 | `parsers/common_price/doubles_order.py` | `_group_of` | 1, 6 |
| 175 | `parsers/common_price/exclude_doubles.py` | `_double_group` | 6 |
| 176 | `parsers/common_price/group_fields.py` | `camera_from_field` | 4 |
| 177 | `parsers/common_price/group_fields.py` | `camera_key` | 6 |
| 178–179 | `parsers/common_price/group_fields.py` | `disk_extras_key` | 4, 10 |
| 180 | `parsers/common_price/group_fields.py` | `yes_flag` | 5 |
| 181–182 | `parsers/common_price/group_key.py` | `_group_key_parts` | 7, 11 |
| 183–184 | `parsers/common_price/group_key.py` | `_layering_key` | 3, 5 |
| 185–187 | `parsers/common_price/group_key.py` | `define_intimacy` | 8, 18, 30 |
| 188 | `parsers/common_price/group_key.py` | `group_key` | 6 |
| 189–190 | `parsers/common_price/grouper.py` | `CommonPriceGrouper.__init__` | 3, 11 |
| 191 | `parsers/common_price/grouper.py` | `_optional_parts` | 8 |
| 192 | `parsers/common_price/model_word_join.py` | `_split_pairs` | 3 |
| 193 | `parsers/common_price/model_word_join.py` | `can_join` | 19 |
| 194 | `parsers/common_price/output.py` | `CommonPriceOut._write_with_template` | 1 |
| 195–201 | `parsers/common_price/output.py` | `CommonPriceOut.write_all_prices` | 7, 10, 13, 19, 23, 26, 28 |
| 202–205 | `parsers/common_price/size.py` | `canon_diameter` | 13, 15, 22, 24 |
| 206 | `parsers/common_price/title_flags.py` | `_kind` | 3 |
| 207 | `parsers/common_price/title_flags.py` | `has_valve` | 4 |
| 208 | `parsers/common_price/title_flags.py` | `tube_model_from_title` | 7 |
| 209–210 | `parsers/data_provider/manufacturer_aliases.py` | `aliases_for_finder` | 5, 7 |
| 211 | `parsers/data_provider/manufacturer_group.py` | `manufacturer_group` | 4 |
| 212–214 | `parsers/load_supplier_prices.py` | `_supplier_folders` | 13, 16, 17 |
| 215–217 | `parsers/mail/body.py` | `_part_text` | 10, 11, 19 |
| 218 | `parsers/mail/client.py` | `_epoch` | 4 |
| 219–220 | `parsers/mail/client.py` | `_price_from_link` | 17, 18 |
| 221–222 | `parsers/mail/client.py` | `_price_from_message` | 39, 40 |
| 223–224 | `parsers/mail/dates.py` | `format_date` | 7, 8 |
| 225–226 | `parsers/mail/dates.py` | `message_datetime` | 4, 5 |
| 227–228 | `parsers/mail/links.py` | `url_filename` | 5, 9 |
| 229–230 | `parsers/mail/message.py` | `sender_matches` | 6, 7 |
| 231–232 | `parsers/mail/message.py` | `subject_matches` | 5, 6 |
| 233 | `parsers/nomenclature/labels.py` | `axis_label` | 5 |
| 234 | `parsers/nomenclature/labels.py` | `layering_label` | 5 |
| 235–236 | `parsers/nomenclature/labels.py` | `run_flat_label` | 5, 15 |
| 237–238 | `parsers/nomenclature/labels.py` | `season_marks_label` | 9, 17 |
| 239 | `parsers/nomenclature/labels.py` | `xl_label` | 6 |
| 240 | `parsers/nomenclature/title.py` | `compose_tire_title` | 2 |
| 241 | `parsers/price_schema/schema.py` | `_sheet_head` | 9 |
| 242 | `parsers/price_schema/schema.py` | `build_schema` | 1 |
| 243 | `parsers/registry.py` | `all_vendors_from_registry` | 2 |
| 244 | `parsers/strategies/_autosnab_helper.py` | `_lstrip_name` | 14 |
| 245–246 | `parsers/strategies/_autosnab_helper.py` | `_parse_size` | 33, 34 |
| 247 | `parsers/strategies/_autosnab_helper.py` | `fill_from_title` | 4 |
| 248 | `parsers/strategies/_disk_title_parser.py` | `_thickness` | 15 |
| 249 | `parsers/strategies/_four_tochki_disk_helper.py` | `disk_name_suffix` | 1 |
| 250 | `parsers/strategies/_four_tochki_disk_helper.py` | `fill_disk_thickness` | 4 |
| 251 | `parsers/strategies/_four_tochki_tire_helper.py` | `_camera` | 5 |
| 252 | `parsers/strategies/_four_tochki_tire_helper.py` | `_compose_title` | 8 |
| 253–254 | `parsers/strategies/_four_tochki_tire_helper.py` | `default_tire_title` | 18, 19 |
| 255 | `parsers/strategies/_four_tochki_tire_helper.py` | `truck_title` | 12 |
| 256–261 | `parsers/strategies/_four_tochki_tire_size.py` | `_strip_size_noise` | 7, 9, 16, 18, 24, 26 |
| 262–264 | `parsers/strategies/_four_tochki_tire_size.py` | `fill_size_from_title` | 20, 22, 23 |
| 265 | `parsers/strategies/_four_tochki_tire_size.py` | `fill_size_suffix` | 4 |
| 266 | `parsers/strategies/_tire_size_parts.py` | `find_size` | 11 |
| 267–268 | `parsers/strategies/_tire_title_tokens.py` | `prepare_text` | 25, 38 |
| 269–270 | `parsers/strategies/_tire_title_usage.py` | `trailing_paren_start` | 27, 30 |
| 271–272 | `parsers/strategies/_tube_title_parser.py` | `parse_tube_title` | 11, 18 |
| 273 | `parsers/strategies/category.py` | `ColumnCanonicalCategory.resolve` | 7 |
| 274 | `parsers/strategies/category.py` | `FieldMapCategory._has_light_truck_suffix` | 4 |
| 275 | `parsers/strategies/category_fields.py` | `CategoryFields.apply` | 7 |
| 276 | `parsers/strategies/homoglyph_alphabet.py` | `is_cyrillic` | 3 |
| 277–281 | `parsers/strategies/homoglyph_tokens.py` | `_fix_word` | 5, 6, 18, 20, 21 |
| 282–283 | `parsers/strategies/homoglyphs.py` | `fix_row_homoglyphs` | 5, 6 |
| 284 | `parsers/strategies/poshk_stk_title.py` | `PoshkStkTireCompose._camera_for_kind` | 4 |
| 285 | `parsers/strategies/poshk_stk_title.py` | `PoshkStkTireCompose.prepare` | 6 |
| 286 | `parsers/strategies/pricing.py` | `PercentByThresholdMarkupPolicy.__init__` | 1 |
| 287 | `parsers/strategies/tire_category.py` | `_category_by_title` | 6 |
| 288 | `parsers/strategies/tire_category.py` | `non_tire_product_type` | 4 |
| 289–290 | `parsers/strategies/title.py` | `DiskComposeTochki.prepare` | 3, 14 |
| 291 | `parsers/strategies/title.py` | `ManufacturerFromCategory._prepend_manufacturer` | 13 |
| 292 | `parsers/strategies/title.py` | `NormalizeSizeChunks._replace_leading_ship` | 12 |
| 293 | `parsers/strategies/title.py` | `TireCompose._mim_truck` | 37 |
| 294 | `parsers/strategies/title_compose.py` | `TitleFromFields._compose_disk` | 20 |
| 295–296 | `parsers/strategies/title_compose.py` | `TitleFromFields.prepare` | 13, 30 |
| 297 | `parsers/strategies/title_conflicts.py` | `_canon` | 2 |
| 298–302 | `parsers/strategies/title_params.py` | `_parse_bare_disk` | 1, 2, 3, 4, 5 |
| 303 | `parsers/strategies/title_registry.py` | `_brand_probe` | 8 |
| 304–305 | `parsers/strategies/title_registry.py` | `make_title_strategy` | 28, 32 |
| 306–307 | `parsers/strategies/title_wrap.py` | `wrap_with_params` | 8, 11 |
| 308–309 | `parsers/strategies/tube_title.py` | `compose_tube_title_from_text` | 6, 29 |
| 310 | `parsers/vendor_config/activation.py` | `set_vendor_enabled` | 11 |
| 311 | `parsers/vendor_config/group_defaults.py` | `_read_defaults` | 35 |
| 312–320 | `parsers/vendor_config/group_loading.py` | `_read_battery_section` | 9, 59, 77, 97, 101, 105, 116, 121, 129 |
| 321–323 | `parsers/vendor_config/group_loading.py` | `read_group` | 5, 65, 70 |
| 324 | `parsers/vendor_config/group_schema.py` | `_inherit_group` | 5 |
| 325 | `parsers/vendor_config/group_schema.py` | `read_group_payloads` | 13 |
| 326–329 | `parsers/vendor_config/group_validation.py` | `_validate_tire_settings` | 17, 29, 41, 53 |
| 330 | `parsers/vendor_config/group_validation.py` | `validate_reading_settings` | 11 |
| 331 | `parsers/vendor_config/section_models.py` | `VendorSection.from_dict` | 173 |
| 332 | `parsers/vendor_config/slot_configs.py` | `CategoryConfig.from_dict` | 107 |
| 333 | `parsers/vendor_config/slot_configs.py` | `_read_model_seasons` | 4 |
| 334 | `parsers/vendor_config/strategy_names.py` | `validate_strategy_names` | 44 |
| 335–336 | `parsers/writer/group_files.py` | `GroupFileWriter._write_book` | 16, 17 |
| 337 | `parsers/writer/ixlsx_driver.py` | `IXlsDriver.write_head` | 1 |
| 338–339 ⏱ | `parsers/writer/jsonl_codes.py` | `_next_code` | 12, 13 |
| 340 | `parsers/writer/jsonl_meta.py` | `check_existing` | 7 |
| 341 | `parsers/writer/jsonl_packing.py` | `_serialize_row` | 3 |
| 342 | `parsers/writer/jsonl_publish.py` | `publish_jsonl` | 19 |
| 343 | `parsers/writer/jsonl_writer.py` | `_template_name` | 6 |
| 344–345 | `parsers/writer/output_names.py` | `output_file_name` | 18, 19 |
| 346 | `parsers/writer/output_paths.py` | `_register_path` | 1 |
| 347–350 | `parsers/writer/output_plan.py` | `_place_sheets` | 6, 11, 28, 33 |
| 351–353 | `parsers/writer/templates/all_templates.py` | `writer_template_name` | 4, 7, 8 |
| 354 | `parsers/writer/templates/group_templates.py` | `_drom_batteries` | 118 |
| 355–356 | `parsers/writer/xlsxwriter_adapter.py` | `XlsxWriterAdapter.__init__` | 4, 5 |
| 357–358 | `parsers/writer/xlsxwriter_adapter.py` | `_update_width` | 1, 7 |
| 359–360 | `parsers/xls_reader.py` | `XlsReader.next_row_values` | 10, 32 |
| 361 | `parsers/xls_reader.py` | `_raw_table` | 12 |
| 362–365 | `services/drom_prices.py` | `_deliver` | 6, 8, 10, 24 |
| 366–368 | `services/drom_prices.py` | `_latest_workbook` | 9, 11, 12 |
| 369–373 | `services/drom_prices.py` | `_send_group` | 7, 8, 14, 15, 16 |
| 374–375 | `services/price_schema_service.py` | `PriceSchemaService.__init__` | 6, 7 |
| 376 | `services/price_schema_service.py` | `PriceSchemaService._vendor_warnings` | 20 |
