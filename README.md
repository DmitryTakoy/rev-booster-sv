# SmartVend Vending Analytics Trial Bot

Telegram-бот для аналитики вендинговых автоматов SmartVend.
Подключается к SmartVend API, собирает данные о продажах,
считает метрики и генерирует рекомендации через OpenAI.

## Возможности

- **Onboarding**: подключение через SmartVend public key, выбор контроллера
  (inline keyboard с пагинацией и поиском)
- **Стартовый отчёт**: выгрузка продаж за 2 года, вычисление метрик,
  генерация отчёта с рекомендациями через GPT
- **Daily-отчёт**: ежедневно в 10:05 по TZ автомата — пик/провал/действие
  с кнопками фидбека
- **Отслеживание выполнения**: автоматическая проверка, выполнена ли
  вчерашняя рекомендация
- **Trial feedback**: сбор обратной связи (👍/🤷/👎 + текст)

## Стек

- Python 3.12+
- aiogram 3.x
- SQLAlchemy 2.x + Alembic
- SQLite (aiosqlite) для MVP
- httpx (async HTTP)
- pydantic v2 + pydantic-settings
- pendulum (timezone-aware datetime)
- OpenAI Python SDK (Responses API)
- tenacity (retry/backoff)

## Быстрый старт

### 1. Клонировать и установить зависимости

```bash
# С uv (рекомендуется)
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"

# Или с pip
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Настроить окружение

```bash
cp .env.example .env
# Заполнить BOT_TOKEN и OPENAI_API_KEY в .env
```

### 3. Применить миграции

```bash
alembic upgrade head
```

### 4. Запустить бота

```bash
python -m app.main
```

## Переменные окружения

| Переменная         | Обязательна | По умолчанию                       | Описание                  |
|--------------------|-------------|------------------------------------|---------------------------|
| `BOT_TOKEN`        | ✅           | —                                  | Telegram Bot Token        |
| `DATABASE_URL`     | ❌           | `sqlite+aiosqlite:///./dev.db`     | URL базы данных           |
| `OPENAI_API_KEY`   | ✅           | —                                  | OpenAI API ключ           |
| `OPENAI_MODEL`     | ❌           | `gpt-5.2`                          | Модель OpenAI             |
| `SMARTVEND_BASE_URL`| ❌          | `https://api.smartvend.ru`         | Базовый URL SmartVend API |
| `LOG_LEVEL`        | ❌           | `INFO`                             | Уровень логирования       |

## Команды бота

| Команда       | Описание                              |
|---------------|---------------------------------------|
| `/start`      | Приветствие + запрос publicKey         |
| `/controller` | Сменить контроллер                    |
| `/settings`   | Настройки рекомендаций                |
| `/report`     | Пересобрать стартовый отчёт (2 года)  |
| `/daily`      | Daily-отчёт за вчера                  |
| `/help`       | Краткая справка                       |

## Тесты

```bash
pytest
```

Тесты покрывают:
- `test_sessions.py` — sessionization (gap ≤ 120 сек)
- `test_hourly.py` — hourly weekday/weekend агрегация
- `test_money.py` — конвертация копейки ↔ рубли

## Архитектура

```
app/
├── main.py              # Entrypoint
├── config.py            # Pydantic Settings
├── logging_config.py    # Structured logging, secret masking
├── bot/
│   ├── dispatcher.py    # Bot + Dispatcher setup
│   ├── middlewares.py   # DB session middleware
│   ├── states.py        # FSM states
│   ├── keyboards.py     # Inline keyboards + CallbackData
│   └── routers/         # Handler modules
│       ├── start.py     # /start, onboarding
│       ├── controllers.py # Controller selection + backfill
│       ├── settings.py  # /settings wizard
│       ├── report.py    # /report generation
│       ├── daily.py     # /daily reports
│       └── callbacks.py # Feedback callbacks
├── smartvend/
│   ├── client.py        # httpx client + retry
│   ├── schemas.py       # Pydantic response models
│   └── sync.py          # Backfill + pagination + upsert
├── analytics/
│   ├── compute.py       # Metrics computation
│   └── types.py         # Pydantic metric models
├── llm/
│   ├── openai_client.py # OpenAI Responses API
│   └── prompts.py       # System prompts + templates
├── jobs/
│   └── scheduler.py     # Daily report scheduler
├── db/
│   ├── base.py          # Engine + session factory
│   ├── models.py        # SQLAlchemy models
│   └── repo.py          # CRUD repository
└── utils/
    ├── time.py          # Pendulum helpers
    ├── money.py         # Kopecks ↔ rubles
    └── pagination.py    # Text splitting, pagination
```

## Безопасность

- Секреты (publicKey, OPENAI_API_KEY) маскируются в логах
- Organization key хранится plaintext в SQLite (MVP) — TODO: шифрование
- `store=false` при вызовах OpenAI
