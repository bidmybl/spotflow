# Spotflow

Асинхронный REST API для бронирования ресурсов коворкинга. Стартовая реализация содержит инфраструктурную основу и критичную защиту бронирований от пересечений в PostgreSQL.

## Архитектура

```text
app/api/          HTTP-маршруты, зависимости и преобразование ошибок
app/schemas/      Pydantic DTO и валидация входных данных
app/services/     бизнес-сценарии, транзакционные границы
app/repositories/ запросы к БД (добавлять при появлении повторного/сложного доступа)
app/models/       SQLAlchemy-модели и ограничения БД
app/db/           engine, session factory, declarative base
app/core/         настройки и общая инфраструктура
app/tasks/        фоновые задачи и расписание
alembic/          версионируемые миграции
tests/            unit и PostgreSQL integration тесты
```

Поток запроса: API → service → SQLAlchemy session/модель. Сервис владеет транзакцией бизнес-операции; целостность дублируется ограничениями PostgreSQL, чтобы оставаться верной при нескольких процессах API.

## Схема данных

- `users`: UUID PK, `email` UNIQUE, `password_hash`, `role` (`user|admin`), `is_active`, timestamps.
- `resources`: UUID PK, `name`, `kind` (`room|desk`), `capacity`, `equipment` JSONB, локальная `timezone`, `opens_at`/`closes_at`, `is_active`, timestamps.
- `bookings`: UUID PK, `user_id` → users, `resource_id` → resources, `starts_at`/`ends_at` timestamptz, `status`, timestamps. CHECK `starts_at < ends_at`; индексы `(resource_id, starts_at)`, `(user_id, starts_at)`.
- `refresh_tokens`: UUID PK, `user_id` FK, только хэш токена UNIQUE, `expires_at`, `revoked_at`, `created_at`.

Для пересечений — `btree_gist` extension и частичное exclusion constraint: равный `resource_id` и пересекающийся `tstzrange(starts_at, ends_at, '[)')` запрещены для `confirmed`. Полуоткрытый интервал позволяет бронировать следующий слот ровно в момент окончания предыдущего. Отменённые брони не конфликтуют. Применённая модель брони уже задаёт этот constraint; production-схему нужно создавать Alembic-миграциями, включающими `CREATE EXTENSION btree_gist`.

## План веток и PR

Каждый пункт начинается отдельной веткой от актуальной `main`, заканчивается PR в `main`; следующий пункт — после мержа предыдущего. CI обязателен перед merge. Коммиты только атомарные Conventional Commits на английском.

| Ветка | Объём PR | Примеры коммитов |
|---|---|---|
| `chore/project-bootstrap` | конфиг, Docker, health, CI | `chore: bootstrap FastAPI project`; `ci: add pull request checks` |
| `feat/database-schema` | пользователи, ресурсы, миграции, exclusion constraint | `feat: add coworking database schema`; `test: verify booking exclusion constraint` |
| `feat/auth` | регистрация, JWT access/refresh, роли и permissions | `feat: add user registration`; `feat: add jwt refresh flow`; `test: cover role permissions` |
| `feat/resources` | admin CRUD ресурсов и часы работы | `feat: add resource management endpoints`; `test: cover admin resource access` |
| `feat/booking-logic` | доступность, создание/отмена/история, гонки | `feat: add booking availability search`; `feat: add booking creation`; `test: add concurrent booking test` |
| `feat/booking-cache` | Redis cache расписания/ресурсов, инвалидирование | `feat: cache resource availability`; `fix: invalidate booking cache on writes` |
| `feat/background-jobs` | Taskiq reminder и завершение старых броней | `feat: schedule booking reminders`; `feat: complete expired bookings` |
| `chore/quality-gates` | закрыть Ruff/Mypy и расширить CI | `chore: enforce strict typing`; `ci: run integration tests with postgres` |

PR содержит цель, API/схемные изменения, способ проверки, последствия миграции; для поведения бронирования — доказательство интеграционным тестом. Не коммитить и не пушить напрямую в `main`.

## Запуск

```bash
cp .env.example .env
docker compose up --build
```

API: `http://localhost:8000`, документация: `/docs`, проверка: `/health`. Перед полноценным запуском подключить миграции Alembic; `create_all` не используется приложением.

Локальные проверки: `pip install -e '.[dev]'`, затем `ruff check .`, `mypy app`, `pytest`. Интеграционный тест требует PostgreSQL и `TEST_DATABASE_URL`.
