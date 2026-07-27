---
name: smart-classification-telegram-bot
status: in-progress
created: 2026-07-25T23:45:20Z
updated: 2026-07-26T04:12:24Z
progress: 0%
prd: .claude/prds/smart-classification-telegram-bot.md
github: https://github.com/PsyTaktikScout/tg_bot_crm2/issues/1
---

# Epic: Smart Classification Telegram Bot

## Overview

Модульный Telegram-бот на aiogram 3.x с FSM, который классифицирует входящие сообщения, динамически генерирует сценарий диалога через LLM, собирает необходимую информацию и выполняет целевые действия (Stripe payment link, Google Sheets запись). Процессы визуализируются прямо в чате.

Чистая архитектура с DI: `core/` не импортирует aiogram, stripe или google-клиенты. Внешние зависимости внедряются через конструкторы.

## Architecture Decisions

- **AD1 (Modules)**: Каждый блок диалога — отдельная папка `modules/<name>/` с `config.yaml`, `prompts.yaml`, `tools.py`, `actions.py`. Система сканирует папку при старте. `config.yaml` содержит: блок `tasks` (список задач-целей с обязательными полями), `max_validation_attempts`.
- **AD2 (FSM)**: Ядро использует aiogram FSM для управления диалогом. Состояние хранится в памяти (для демо), но слой абстракции позволяет переключиться на Redis.
- **AD3 (LLM layer)**: Тонкая обёртка над OpenAI-compatible API. Все промпты — в `prompts.yaml` модулей (5 типов: router, script_generator, response_generator, validator, editor). LLM клиент внедряется через DI.
- **AD4 (Tools)**: Python-функции, которые LLM может вызвать. Описания генерируются из сигнатуры + docstring. Регистрируются в модуле.
- **AD5 (Actions)**: Результат диалога (Stripe link, Sheets запись). Выполняются после сбора информации.
- **AD6 (Visualization)**: `bot.edit_message_text()` в Telegram. Бот присылает "thinking" и обновляет по мере обработки.
- **AD7 (DI)**: Все зависимости (LLM клиент, Stripe, Sheets, логгер) передаются через конструкторы. Никаких `import stripe` в `core/`.
- **AD8 (Logging)**: Структурированное логирование в JSON (через structlog). Каждый шаг цикла — отдельное событие.
- **AD9 (Configuration)**: pydantic-settings для .env. Все конфиги валидируются при старте.
- **AD10 (Code quality)**: Ruff (линтер + форматтер + сортировка импортов), mypy --strict.

## Technical Approach

### Directory Structure
```
tg_bot_crm2/
├── bot.py                       # Entry point (DI composition root)
├── .env                         # Secrets (not committed)
├── pyproject.toml               # Ruff, mypy strict, dependencies
├── Dockerfile                   # Multi-stage build
├── docker-compose.yml           # For demo
├── core/
│   ├── __init__.py
│   ├── exceptions.py            # BotError → ClassificationError, ActionError
│   ├── types.py                 # Shared Pydantic models
│   ├── loader.py                # Module scanner & registry
│   └── engine.py                # Conversation engine (FSM + cyclet)
├── llm/
│   ├── __init__.py
│   ├── client.py                # OpenAI-compatible async client (DI-ready)
│   └── schemas.py               # Request/response schemas
├── modules/
│   ├── greeting/
│   │   ├── config.yaml           # tasks, required_fields, max_validation_attempts
│   │   ├── prompts.yaml          # router, script_generator, response_generator, validator, editor
│   │   ├── tools.py              # LLM-callable functions for this module
│   │   └── actions.py            # post-dialog actions (e.g. save to sheets)
│   └── sales/
│       ├── config.yaml
│       ├── prompts.yaml
│       ├── tools.py
│       └── actions.py
├── integrations/
│   ├── stripe/
│   │   ├── __init__.py
│   │   └── client.py
│   └── google_sheets/
│       ├── __init__.py
│       └── client.py
├── tests/
│   ├── conftest.py
│   ├── test_classification.py
│   ├── test_sales_cycle.py
│   └── test_greeting.py
└── logs/                        # JSON logs (gitignored)
```

### Example Module Structure

**`modules/sales/config.yaml`**:
```yaml
name: sales
priority: 10
max_validation_attempts: 3
tasks:
  - id: send_quote
    name: Отправить коммерческое предложение
    required_fields:
      - name: client_name
        description: Имя клиента
        ask: "Как к вам обращаться?"
      - name: email
        description: Email для отправки КП
        ask: "На какой email отправить предложение?"
      - name: product_interest
        description: Что интересует
        ask: "Какой товар или услугу вы ищете?"
  - id: schedule_consultation
    name: Назначить консультацию
    required_fields:
      - name: client_name
      - name: phone
      - name: preferred_time
```

**`modules/sales/prompts.yaml`**:
```yaml
router: |
  Ты классификатор сообщений для бизнес-мессенджера.
  Блоки: {blocks_info}
  История диалога: {history}
  Последнее сообщение: {last_message}
  Определи JSON: {{ language, active_block, tasks[], filled_fields[], client_info }}

script_generator: |
  Ты ведущий менеджер, тебе нужно составить скрипт диалога.
  Задачи: {tasks_with_unfilled_fields}
  Клиент: {client_info}
  Компания: {company_info}
  Структура: приветствие, идентификация, выяснение потребности, обработка возражений, завершение.

response_generator: |
  Ты ведущий менеджер, ты отвечаешь клиенту.
  Цели: {tasks_with_unfilled_fields}
  Пример диалога: {script}
  Язык: {language}
  Компания: {company_info}
  Диалог: {history}
  {action_result}

validator: |
  Проверь сообщение менеджера:
  {message}
  - Соответствует ли язык {language}?
  - Соответствует ли информации о компании {company_info}?
  - Список несоответствий с указанием как правильно: []

editor: |
  Отредактируй сообщение менеджера:
  {message}
  Сохрани смысл, исправь несоответствия:
  {inconsistencies}
```

### Clean Architecture Layers
```
[Telegram UI] ← aiogram handlers
       ↓
[Conversation Engine] ← core/ (FSM, 7-step dialog cycle)
       │  ├─ Router
       │  ├─ Sufficiency Checker
       │  ├─ Script Generator
       │  ├─ Response Generator
       │  ├─ Validator
       │  ├─ Editor
       │  └─ Loop Controller
       ↓
[Module Layer] ← modules/* (config, prompts, tools, actions)
       ↓
[Action Layer] ← integrations/* (Stripe, Sheets)
       ↓
[External World] ← LLM API, Stripe API, Google API
```

`core/` импортирует только Pydantic модели и абстракции. Все конкретные реализации (aiogram, stripe, httpx) внедряются через DI.

### Dialog Cycle (Core Loop — 7 Steps)

Каждое сообщение пользователя запускает полный цикл:

```
User Message
    ↓
[1. Router (Classifier)] ──────────────────────────────
    Получает: история диалога, промпт оценки сообщения,
    список блоков с их задачами-целями и обязательными полями.
    Возвращает JSON:
    - language: язык последнего сообщения
    - active_block: актуальный блок диалога
    - tasks: подходящие задачи из блока
    - filled_fields: массив заполненных полей (без сомнений)
    - client_info: краткая информация о клиенте
    ↓
[2. Data Sufficiency Check] ───────────────────────────
    Сравнивает filled_fields с обязательными полями для tasks.
    Если данных достаточно → выполняем action → на выходе
    информация о выполненной задаче → идём в [3].
    Если недостаточно → сразу в [3].
    ↓
[3. Script Generator] ─────────────────────────────────
    Промпт: "Ты ведущий менеджер, составь скрипт диалога.
    Задачи: {tasks с незаполненными полями}.
    Клиент: {client_info}. Компания: {company_info}.
    Структура: приветствие, идентификация, выяснение
    потребности, возражения, завершение."
    Возвращает: {script} — пример диалога (реплики).
    ↓
[4. Response Generator] ───────────────────────────────
    Промпт: "Ты ведущий менеджер, ответь клиенту.
    Цели: {tasks с незаполненными полями}.
    Пример: {script}. Язык: {language}. Компания: {company_info}.
    Диалог: {history}. {action_result}."
    Возвращает: {message} + {action_result}
    ↓
[5. Validation] ───────────────────────────────────────
    Проверяет {message} по категориям:
    - Соответствие языка {language}
    - Соответствие информации о компании {company_info}
    - Список несоответствий
    Если соответствует → отправка.
    Если нет → в [6].
    ↓
[6. Editor] ───────────────────────────────────────────
    Редактирует {message}, сохраняя смысл, исправляя
    несоответствия из [5].
    → обратно в [5].
    ↓
[7. Loop Control] ─────────────────────────────────────
    [5] ↔ [6] повторяются до N раз (из конфига).
    Если не прошло за N попыток — отправляем с пометкой.
    ────────────→ Сообщение отправлено.

Следующее сообщение пользователя → снова с шага [1].
```

### Data Flow
- Каждый модуль регистрирует: `name`, `priority`, `classification_prompt`, `info_requirements`, `tasks` (список задач-целей с обязательными полями)
- Conversation engine хранит: `conversation_history`, `collected_info`, `active_tasks`, `active_module`, `action_results`
- После каждого сообщения — все 7 шагов цикла через LLM с контекстом
- Каждый шаг логируется (structlog) и визуализируется в Telegram (bot.edit_message_text)

## Implementation Strategy

### Phase 1: Core (Tasks 001-004)
- Скелетон + стандарты, LLM клиент, модульный лоадер, 7-шаговый движок диалога
- Движок можно тестировать в консоли (без Telegram) на этом этапе

### Phase 2: Modules & Integrations (Tasks 005-008)
- Greeting module, Sales module, Stripe, Google Sheets
- Параллельно: 005+007 / 006+008

### Phase 3: Polish (Tasks 009-010)
- E2E тесты, Docker, демо-сценарий

## Task Breakdown Preview

### Group A (Parallel — Setup)
- **001** — Scaffolding: pyproject.toml (Ruff, mypy strict), `core/exceptions.py`, `core/types.py`, pydantic-settings, dir structure, `conftest.py`
- **002** — LLM client: async OpenAI-compatible client, schemas, tool calling, structlog integration
- **007** — Stripe integration: payment intent, checkout link generation (test mode), DI-ready
- **008** — Google Sheets integration: service account auth, append rows, DI-ready

### Group B (Depends on 001)
- **003** — Module loader: scan `modules/`, parse `config.yaml`/`prompts.yaml`, validate structure, build in-memory registry of blocks/tasks/fields/prompts

### Group C (Depends on 002, 003)
- **004** — Conversation engine: full 7-step dialog cycle as FSM states.
  *Sub-steps:*
  - `RouterStep` — классификация через LLM, парсинг JSON
  - `SufficiencyCheck` — сравнение filled_fields с required_fields для задач
  - `ActionExecutor` — вызов actions.py модуля при достаточных данных
  - `ScriptGeneratorStep` — генерация скрипта через LLM
  - `ResponseGeneratorStep` — генерация ответа через LLM
  - `ValidationStep` — проверка ответа через LLM
  - `EditorStep` — редактирование через LLM с циклом до N попыток
  - Context manager, visualizer (Telegram edit_message_text), structlog

### Group D (Depends on 003, 004 — Parallel)
- **005** — Greeting module: config.yaml (task: presentation), prompts.yaml (router, script, response, validator, editor), actions.py (save contact to Sheets)
- **006** — Sales module: config.yaml (tasks: send_quote, schedule_consultation), prompts.yaml (all 5 prompts), actions.py (Stripe payment link + Sheets record)

### Group E (Depends on 005, 006, 007, 008)
- **009** — Integration tests & demo: fixtures for LLM mock, Stripe mock, Sheets mock; E2E test for full Sales cycle; E2E test for Greeting; classification accuracy tests

### Group F (Depends on 001)
- **010** — Docker: multi-stage Dockerfile, docker-compose.yml, .dockerignore, entrypoint script

### Parallelization Map
```
    ┌── 002 ─┐
    ├── 007   │
001 ┼── 008   ├── 004 ─┐
    ├── 010   │        │
    └── 003 ──┘        │
                  ┌────┤
                  │    │
            005 ──┤    │
            006 ──┤    │
                  │    │
                  └────┼── 009
                       │
                 010 ──┘
```

## Dependencies

- Python 3.12+
- aiogram 3.x
- stripe
- google-api-python-client + google-auth
- httpx
- pydantic + pydantic-settings
- structlog
- pyyaml
- ruff (dev)
- mypy (dev)
- pytest + pytest-asyncio (dev)

## Success Criteria (Technical)

- TC1: `ruff check .` и `mypy --strict src/` проходят без ошибок
- TC2: `pytest tests/` проходит — 3+ теста, покрывающих полный цикл
- TC3: Бот консистентно классифицирует 5 тестовых сообщений для Greeting и 5 для Sales
- TC4: Полный цикл Sales: сообщение → классификация → сбор полей → ссылка Stripe → запись в Sheets
- TC5: Приветствие без запроса → корректная презентация бота
- TC6: Модуль можно скопировать, переименовать, изменить config.yaml — подхватится при рестарте
- TC7: `docker compose up` запускает бота без дополнительных действий

## Tasks Created

- [ ] #4 — Project Scaffolding & Standards (parallel: true)
- [ ] #2 — LLM Client Module (parallel: true)
- [ ] #3 — Module Loader (parallel: true)
- [ ] #5 — Conversation Engine 7-Step Cycle (parallel: false)
- [ ] #7 — Greeting Module (parallel: true)
- [ ] #8 — Sales Module (parallel: true)
- [ ] #9 — Stripe Integration (parallel: true)
- [ ] #10 — Google Sheets Integration (parallel: true)
- [ ] #11 — Integration Tests & Demo (parallel: false)
- [ ] #6 — Docker Setup (parallel: true)

Total tasks: 10
Parallel tasks: 8
Sequential tasks: 2
Estimated total effort: 45-55 hours

## Estimated Effort

- Total: ~45-55 hours
- Scaffolding & Standards: 10h
- Core Engine: 15h
- Modules: 10h
- Integrations: 10h
- Docker & Tests: 10h
