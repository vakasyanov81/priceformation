# Быстрые команды проекта: `just` — список рецептов, `just unit -k цена` — аргументы pytest.
# Аргументы передаются без `--`, иначе он уходит в pytest как позиционный путь.
# Инструменты запускаются через `uv run`, настройки берутся из pyproject.toml / setup.cfg,
# поэтому рецепты повторяют команды из .github/workflows/python-app.yml и .pre-commit-config.yaml.

# Список рецептов
help:
    @just --list

# --- Тесты ---

# Юнит-тесты (tests/) без покрытия: быстрый цикл правки
unit *ARGS:
    uv run pytest tests --no-cov {{ARGS}}

# Интеграционные тесты (integration_tests/) без покрытия
integration *ARGS:
    uv run pytest integration_tests --no-cov {{ARGS}}

# Точечный запуск: путь файла/теста, -k, -m — без покрытия
pick *ARGS:
    uv run pytest {{ARGS}} --no-cov

# Полный прогон с покрытием (порог 95%) — как в CI
test *ARGS:
    uv run pytest {{ARGS}}

# Нагрузочные тесты (load_tests/) без xdist и порога покрытия
load *ARGS:
    uv run pytest load_tests -n0 {{ARGS}} --no-cov

# --- Мутационное тестирование (mutmut) ---

# Полный прогон mutmut. Чистит __pycache__ до и после и запрещает bytecode
# (см. pipelines/run_mutation_test.sh). Не запускать параллельно с pytest.
# Аргументы уходят в `mutmut run`: just mutate --paths-to-mutate src/parsers
mutate *ARGS:
    bash pipelines/run_mutation_test.sh {{ARGS}}

# Отчёт по выжившим мутантам из mutants/ → mutmut-analysis.md/.json
mutate-stats *ARGS:
    uv run python -m pipelines.mutmut_stats {{ARGS}}

# Краткая сводка статусов последнего прогона mutmut
mutate-results *ARGS:
    uv run mutmut results {{ARGS}}

# --- Приложение ---

# Интерактивное меню: just run. С аргументами — подкоманда CLI: just run parse --json
# Без --no-dev: рецепт не должен выгонять тестовые зависимости из venv.
run *ARGS:
    uv run priceformation {{ARGS}}

# --- Проверки ---

# Автоформат: ruff check --fix + ruff format
format:
    uv run ruff check --fix .
    uv run ruff format .

# Стиль: ruff format --check, ruff, flake8
lint:
    uv run ruff format --check --diff .
    uv run ruff check .
    uv run flake8 .

# Типы и границы слоёв: mypy, import-linter
types:
    uv run mypy .
    uv run lint-imports

# Мёртвый код и безопасность: vulture, bandit, pip-audit
audit:
    uv run vulture
    uv run bandit -r src -c pyproject.toml
    uv run pip-audit

# Все проверки без тестов
check: lint types audit

# Полный набор перед коммитом: проверки + тесты
ci: check test

# Полный набор CI: только ошибки, при успехе — check is ok
ci-compact:
    #!/usr/bin/env bash
    set -eu
    log_file=$(mktemp)
    trap 'rm -f "$log_file"' EXIT
    failed=0

    check() {
        if "$@" >"$log_file" 2>&1; then
            return 0
        else
            code=$?
            printf '\nFAILED: %s (exit %s)\n' "$*" "$code"
            cat "$log_file"
            failed=1
        fi
    }

    check uv run pytest
    check uv run ruff format --check --diff .
    check uv run ruff check .
    check uv run flake8 .
    check uv run mypy .
    check uv run lint-imports
    check uv run vulture
    check uv run bandit -r src -c pyproject.toml
    check uv run pip-audit

    if [ "$failed" -ne 0 ]; then
        exit 1
    fi
    printf 'check is ok\n'
