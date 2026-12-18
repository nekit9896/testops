# Testops

## Методы и их описание

/upload - метод загрузки результатов прогона автотеста:
- принимает массив файлов (allure-results);
- сохраняет их в уникальную папку (allure-results/run1_{date_of_run});
- создавать запись о новом прогоне в локальной базе данных (SQLAlchemy).
- поле run_name является обязательным.
- проверяет, что файлы не пустые.

/upload_html - метод загрузки готового html-отчёта (прогоны без Allure, например Cucumber):
- принимает ровно один файл: `*.tar.gz` с ровно одним `*.html` внутри (основной формат)
  или `*.html` (self-contained страница отчёта — сервер упакует её в tar.gz сам);
  посторонние файлы в архиве игнорируются с warning;
- form-параметры:
  - `stand` — обязательный;
  - `description` — опциональный (до 512 символов);
  - `start_time`, `end_time` — опциональные даты ISO 8601 с таймзоной (`Z` или `±HH:MM`);
    отсутствуют → время приёма отчёта; не парсятся / без таймзоны / `start_time > end_time` → `400`;
  - `status` — опциональный итоговый статус прогона (`passed`, `failed`, `broken`, `skipped`,
    `undefined`, `pending`, `ambiguous`, `no_data`); отсутствует или неизвестное значение →
    `no_data` + warning в ответе;
  - `passed_count`, `failed_count`, `broken_count`, `skipped_count`, `undefined_count`,
    `pending_count`, `ambiguous_count` — опциональные неотрицательные целые счётчики
    сценариев по статусам; нечисловые/отрицательные → `400`;
- сохраняет архив в бакет вечного хранения `html-reports-archive-bucket` и распакованную
  страницу — в `html-reports-bucket` (TTL 30 дней, чистится ILM);
- создаёт запись о прогоне: `report_type = html`, `run_name = run_{id}_{дата}`;
  даты хранятся в UTC, на экране отображаются по Москве;
- ответ зеркален `/upload`: `201` + `{"success": true, "run_id": ..., "message": "Файлы успешно загружены"}`;
  при наличии предупреждений добавляется поле `"warnings": ["..."]`;
- лимит размера — 50 МБ на запрос;
- ссылка на прогон: `http://<host>/reports/<run_id>`; если распакованная страница очищена
  ILM, она автоматически восстанавливается из архива при открытии.

#### Спецификация для команды html-отчётов (извлечение из Cucumber JSON)

Команда генерирует Cucumber JSON (форматтер `json`) и извлекает из него параметры:

- `start_time` = `min(start_timestamp)` по всем сценариям всех features;
- `end_time` = `max(start_timestamp + Σ duration по steps + after/before хукам)`;
  `duration` в Cucumber JSON — в наносекундах;
- `status` = итоговый статус прогона, приоритет:
  `failed > ambiguous > undefined > pending > skipped > passed`;
- счётчики `*_count` = количество сценариев по каждому статусу;
- `stand` — стенд прогона; `description` — произвольное описание (опционально).

## Миграции
```bash
flask db init
flask db migrate -m "Initial Migration"
flask db upgrade

flask db stamp <stamp_id>
```

Для отладки:
внутри контейнера скриптом можно чекнуть текущие таблицы:
```
python - <<'PY'
from app import create_app, db
app = create_app()
with app.app_context():
    print(sorted(db.metadata.tables.keys()))
PY
```

## Быстродокер
```bash
docker build -t nekit9896/testops-flask-app:v1.0.18 -f Dockerfile .
docker push nekit9896/testops-flask-app:v1.0.18
docker exec -it testops-flask-app bash

docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy image nekit9896/system-dependencies:v0.1
```


## Примеры запросов
```bash
curl -X POST 'http://localhost:5000/upload' -F "files=@C:\Users\nekit\PycharmProjects\test_pets\allure-results\0477e9be-9f9a-4301-9792-784ae94c08bb-result.json"      -F "files=@C:\Users\nekit\PycharmProjects\test_pets\allure-results\3383fa62-dce1-4ac2-abc6-ead40f3f4b7a-attachment.txt" -F "files=@C:\Users\nekit\PycharmProjects\test_pets\allure-results\11327270-8aab-4d37-81b4-6488855be7f4-attachment.txt" -F "files=@C:\Users\nekit\PycharmProjects\test_pets\allure-results\a66c33e6-bb8c-4fa2-b268-0d47342c76a3-result.json" -F "files=@C:\Users\nekit\PycharmProjects\test_pets\allure-results\b33d1db4-fc93-460f-925e-e4e1535b0c9e-attachment.txt" -F "files=@C:\Users\nekit\PycharmProjects\test_pets\allure-results\ba852533-61b6-45f4-ae51-483aaedb8871-attachment.txt" -F "files=@C:\Users\nekit\PycharmProjects\test_pets\allure-results\d3c09ae1-4f16-400b-a70e-abfb701ea0de-container.json" -v
```
Загрузка готового html-отчёта (tar.gz-архивом с одной html-страницей — основной формат):
```bash
curl -X POST 'http://localhost:5000/upload_html' \
  -F "files=@C:\path\to\report.tar.gz" \
  -F "stand=dev03" \
  -F "description=Прогон cucumber" \
  -F "start_time=2026-12-18T07:40:00.164Z" \
  -F "end_time=2026-12-18T07:45:00.000Z" \
  -F "status=failed" \
  -F "passed_count=2" -F "failed_count=3" -F "skipped_count=0" \
  -F "undefined_count=0" -F "pending_count=0" -F "ambiguous_count=0" \
  -v
```
Загрузка готового html-отчёта (отдельной страницей — сервер упакует её в tar.gz сам):
```bash
curl -X POST 'http://localhost:5000/upload_html' -F "files=@C:\path\to\cucumber-report.html" -F "stand=dev03" -v
```
Ответ (и для /upload, и для /upload_html):
```json
{"success": true, "run_id": 42, "message": "Файлы успешно загружены"}
```
Ссылка на прогон: `http://<host>/reports/42`.
```bash
export LANG=en_US.UTF-8
cat > payload.json <<'JSON'
{
  "name": "Созданный через curl тест-кейс",
  "preconditions": "Авторизация: пользователь залогинен",
  "description": "Пошаговая проверка входа и создания записи",
  "expected_result": "Запись создаётся, данные отображаются в списке",
  "steps": [
    {"position": 1, "action": "Открыть поле ввода", "expected": "Поле ввода открылось"},
    {"position": 2, "action": "Ввести текст и отправить", "expected": "Текст введен и отправлен"},
    {"action": "Заполнить форму и отправить", "expected": "Появилось подтверждение", "attachments": "screenshot-1.png"}
  ],
  "tags": ["smoke", {"name": "regression"}],
  "suite_links": [{"suite_name": "API Suite", "position": 2}]
}
JSON
curl -v -i -X POST 'http://localhost:5000/test_cases' \
  -H 'Content-Type: application/json; charset=utf-8' \
  --data-binary @payload.json
```
```bash
curl -i -X GET "http://localhost:5000/test_cases/<id>"
```
Обновление тест кейса PUT
```bash
curl -i -X PUT "http://localhost:5000/test_cases/<id>" \   -H "Content-Type: application/json"   --data '{
    "name": "Обновлённый тест-кейс через curl",
    "preconditions": "Новое Авторизация: пользователь залогинен",
    "description": "Обновлённое описание",
    "expected_result": "Ожидаемый результат обновлён",
    "steps": [
      {"position": 1, "action": "Новое", "expected": "Новое открылось"},
      {"position": 2, "action": "Новое текст", "expected": "Текст введён"}
    ],
    "tags": [
      "smoke",
      {"name":"regression"}
    ],
    "suite_links": [
      {"suite_name": "API Suite", "position": 1}
    ]
  }'
```
Удаление тест кейса
```bash
curl -i -X DELETE "http://localhost:5000/test_cases/<id>"
```

Сохранение вложений:
```bash
curl -i -X POST "http://localhost:5000/test_cases/<id>/attachments" \
  -F "file=@path/to/file" \
  -H "Accept: application/json"
```
Получение списка вложений:
```bash
curl -i "http://localhost:5000/test_cases/<id>/attachments"
```
Скачать файл из MinIO 
```bash
curl -L -O -J "http://localhost:5000/test_cases/<id>/attachments/<id_attachment>?download=1"
```
Получить полную информацию по вложению
```bash
curl -s "http://localhost:5000/test_cases/<id>/attachments/<id_attachment>"
```
Удалить attachment:
```bash
curl -i -X DELETE "http://localhost:5000/test_cases/<id>/attachments/<id_attachment>"
```


# Хранение данных

## Кратко про таблицы testops

- **TestCase** — тест-кейс (metadata, steps, tags, привязки к сьютам).  
- **TestCaseStep** — шаги тест-кейса (позиция, действие, ожидаемый результат).  
- **TestSuite** — группа / папка тест-кейсов (иерархия через `parent_id`).  
- **TestCaseSuite** — ассоциативный объект между `TestCase` и `TestSuite` (содержит `position` — порядок кейса в сьюте).  
- **Tag + test_case_tags** — простая M:N-таблица для тегов.  
- **TestResult** — результаты прогонов.

**База:** Postgres. **ORM:** Flask-SQLAlchemy / SQLAlchemy. **Миграции:** Alembic (Flask-Migrate). **Файлы:** MinIO (S3-type)

---

## ER / Структура
- **test_cases** (1 — N) test_case_steps
- **test_cases** (M — N) test_suites через test_case_suites (association-class)
- **test_cases** (M — N) tags через test_case_tags (plain table)
- **test_suites** рекурсивно: parent_id -> test_suites.id
- **testrun_results** — отдельная сущность, хранит прогоны


## Описание моделей и полей

### TestCase
- `id` — PK  
- `name` — строка (255)  
- `preconditions`, `description`, `expected_result` — текстовые поля  
- `created_at`, `updated_at`, `deleted_at`, `is_deleted` — временные метки и soft-delete  
- `steps` — relationship к `TestCaseStep`, упорядочены по `position`  
- `suites` — `association_proxy` к `TestSuite` через `TestCaseSuite`  
- `tags` — M:N через `test_case_tags`  
- `UniqueConstraint('name', 'is_deleted')` — уникальность среди активных записей

---

### TestCaseStep
- `id` — PK  
- `test_case_id` — FK -> `test_cases.id` (`ON DELETE CASCADE`)  
- `position` — integer (порядок шага)  
- `action`, `expected`, `attachments` — текст  
- `UniqueConstraint('test_case_id', 'position')` — уникальная позиция в кейсе

---

### TestSuite
- `id` — PK  
- `name` — строка (255)  
- `description` — текст  
- `parent_id` — FK -> `test_suites.id` (смежные), `ondelete=SET NULL`  
- `children` — relationship для под-папок  
- `case_links` — relationship к `TestCaseSuite`  
- `test_cases` — `association_proxy("case_links", "test_case")`  
- `is_deleted` — bool  
- `created_at`, `updated_at` — timestamps

---

### TestCaseSuite (association object)
- `test_case_id`, `suite_id` — составной PK  
- `position` — порядок кейса в сьюте  
- `test_case`, `suite` — relationship с `back_populates`/`backref`  

> Это полноценный ORM-класс — `position` доступен как `link.position`.

---

### Tag + test_case_tags
- `Tag.name` уникален  
- `test_case_tags` — plain table с PK (`test_case_id`, `tag_id`)

---

### TestResult
- `id`, `run_name`, `start_date`, `end_date`, `stand`, `description`, `status`, `report_type`, `created_at`, `is_deleted`  
- Хранит метаданные прогонов тестов (используется в `reports/UI`).
- `report_type`: `allure` (по умолчанию) или `html` (готовый html-отчёт, загружается через `POST /upload_html`).

---

## Особенности реализации хранения

### Ассоциационная модель `TestCaseSuite`
**Причина:** нужно хранить порядок кейсов внутри сьюта (`position`) и, возможно, другие атрибуты связи в будущем.  
**Следствие:** используем `association-class` (класс-модель). Это даёт удобный доступ в ORM: `link.position`, простое обновление порядка и нормальные запросы.

---

### Plain table для тегов (`test_case_tags`)
**Причина:** теги не требуют дополнительных полей в связи.  
**Следствие:** простая и быстрая M:N таблица — меньше кода и индексации.

---

### Soft-delete (`is_deleted`, `deleted_at`) + уникальность `name, is_deleted`
**Причина:** нужно сохранять историю или давать возможность восстановить удалённые кейсы.  
**Следствие:** уникальность применяется среди активных записей; фильтрация `WHERE is_deleted = false` обязательна при запросах в UI.

---

### FK `ON DELETE CASCADE` + ORM `passive_deletes=True` / `cascade="all, delete-orphan"`
**Причина:** необходимо обеспечить целостность данных при реальном удалении (DB-level cascade) и оптимизировать работу ORM.  
**Следствие:** при `DELETE` родителя СУБД удалит дочерние записи; ORM не генерирует лишние DELETE-запросы.

---

### `parent_id` с `SET NULL` у `TestSuite`
**Причина:** при удалении родителя не хочется массово удалять все дочерние сьюты автоматически.  
**Следствие:** дочерние получат `NULL` и могут быть обработаны вручную/перемещены.

---


### POST /test_cases — Создание тест-кейса

#### Описание

POST /test_cases — создаёт TestCase и опционально связанные сущности: `steps`, `tags`, `suite_links`.
Принимает JSON, вызывает `create_test_case_from_payload`, мапит доменные исключения на HTTP-статусы и возвращает сериализованный созданный объект.

#### Правила поведения

##### Теги (tags):
- Строка "smoke" или объект `{"name": "regression"}` → ищем по имени, если нет — создаём новый тег.
- Объект `{"id": N}` → если тег с таким id есть — привяжем; если нет — элемент будет пропущен и в логах появится warning. (Терпимое поведение по умолчанию.)
- Suite links (suite_links):
    - `{"suite_name": "API Suite"}` → ищем по имени, если нет — создаём новый TestSuite.
    - `{"suite_id": N}` → если suite с таким id есть — привяжем; если нет — элемент будет пропущен и логируется warning.

##### Шаги (steps):
Каждый шаг обязателтно имеет action (не пустая строка).
`position` опционален — если отсутствует, позиции назначаются автоматически (последовательные).
Дубликат `position` в рамках одного тест-кейса → ошибка валидации (400).

##### Уникальность имени:
Constraint на `name` + `is_deleted`. Попытка создать активный тест-кейс с уже существующим именем вернёт 409 Conflict.

##### Ожидаемый JSON-body (пример)
```json
{
  "name": "string (required)",
  "preconditions": "string (optional)",
  "description": "string (optional)",
  "expected_result": "string (optional)",
  "steps": [
    {"position": 1, "action": "string (required)", "expected": "string (optional)", "attachments": "string (optional)"},
    {"action": "string"}
  ],
  "tags": [
    "string",          
    {"id": 5},              
    {"name": "regression"}   
  ],
  "suite_links": [
    {"suite_id": 3, "position": 1},             
    {"suite_name": "API Suite", "position": 2}  
  ]
}
```

##### Примеры ответов
201 Created — успех

Headers:
```
Location: /test_cases/123
Content-Type: application/json
```


Body:
```json
{
  "id": 123,
  "name": "Созданный через curl тест-кейс",
  "preconditions": "Авторизация: пользователь залогинен",
  "description": "Проверка формы",
  "expected_result": "Запись создаётся",
  "created_at": "2025-09-10T09:21:56.123456+00:00",
  "updated_at": "2025-09-10T09:21:56.123456+00:00",
  "is_deleted": false,
  "steps": [
    {"id": 1, "position": 1, "action": "Открыть поле ввода", "expected": "Поле открылось", "attachments": null},
    {"id": 2, "position": 2, "action": "Ввести текст и отправить", "expected": "Текст отправлен", "attachments": null},
    {"id": 3, "position": 3, "action": "Проверить подтверждение", "expected": "Появилось подтверждение", "attachments": null}
  ],
  "tags": [{"id": 1, "name": "smoke"}, {"id": 2, "name": "regression"}],
  "suites": [{"id": 5, "name": "API Suite", "position": 2}]
}
```

### DELETE /delete_test_run/<int:run_id>

Маркирует тестран как удаленный по указанному `run_id`.

#### Параметры

- `run_id` (int)  
  Идентификатор тестового прогона (TestRun), который нужно пометить как удаленный.

#### Описание

Метод получает объект `TestResult` из базы данных по его `run_id`. Если объект существует, он обновляет поле `is_deleted` на `True`, что логически помечает данный тестран как удаленный, и сохраняет изменения в базе данных. Если объект с указанным `run_id` не найден, возвращается соответствующее сообщение об ошибке.

Этот метод использует ORM (SQLAlchemy), чтобы взаимодействовать с базой данных как с Python-объектами.

#### Возвращаемые значения

- **Успех** (200):  
  Возвращает JSON-ответ с сообщением:  
```json
  {
    "message": "TestRun помечен как удаленный"
  }
```
- **Ошибка** (404):  
  Возвращает JSON-ответ с сообщением:
```json
  {
    "message": "TestRun не найден"
  }
```






ПЛАН РАЗВИТИЯ И ОЦЕНКА НА 09.12.2025

📊 Анализ проекта TestOps

🎯 Общее описание
TestOps — это система управления тестированием, которая объединяет:
Управление тест-кейсами (создание, редактирование, удаление, теги, сьюты)
Хранение результатов автотестов (загрузка Allure-results)
Генерация Allure-отчетов
Управление вложениями к тест-кейсам
🛠 Технологический стек
Компонент	Технология	Оценка
Backend	Flask 3.1.0	✅ Хороший выбор для API
ORM	SQLAlchemy + Flask-SQLAlchemy	✅ Продвинутая работа с relationships
Database	PostgreSQL 17	✅ Надежный выбор
Миграции	Alembic (Flask-Migrate)	✅ Стандартное решение
Object Storage	MinIO	✅ S3-совместимый, self-hosted
Frontend	Jinja2 + Tailwind + Vanilla JS	⚠️ Можно улучшить
Logging	structlog	✅ Структурированный JSON
Контейнеризация	Docker Compose	✅ Правильный подход


💪 Сильные стороны

1. Продуманная архитектура данных
Модели с корректными связями:
models.pyLines 127-159
class TestCase(db.Model):
    __tablename__ = "test_cases"
    # ... steps, tags (M:N), suites (M:N через association object)
    # UniqueConstraint на (name, is_deleted) — уникальность среди активных
Association Object для TestCaseSuite — позволяет хранить position
Soft-delete с is_deleted/deleted_at
Cascade delete на уровне БД

2. Качественная бизнес-логика
Файл testcase_helpers.py демонстрирует продуманные подходы:
testcase_helpers.pyLines 315-419
def create_test_case_from_payload(payload: Dict[str, Any]) -> models.TestCase:
    """Создаёт TestCase и связанные сущности на основе payload."""
    # ... транзакция, обработка тегов, шагов, suite_links
Доменные исключения (ValidationError, NotFoundError, ConflictError)
Cursor-based пагинация
Транзакционный контекст

3. Хорошее логирование
Structlog с JSON-форматированием и request-контекстом:
logger.pyLines 39-46
ef add_request_data(_, __, event_dict: dict) -> dict:
    """Добавляет request-данные."""
    if has_request_context():
        event_dict["method"] = request.method
        event_dict["url"] = request.url

4. Документация
README содержит подробное описание API и структуры данных.


⚠️ Области для улучшения

1. Архитектура / Структура
Проблема	Описание
Монолитный routes.py	830 строк — сложно поддерживать
Отсутствие слоя сервисов	Бизнес-логика размазана между helpers и routes
Нет dependency injection	Глобальные minio_client, logger

2. Безопасность
config.pyLines 7-8
    SECRET_KEY = ""  # ⚠️ Пустой ключ!
docker-compose.ymlLines 8-9
      - ALLOW_EMPTY_PASSWORD=yes  # ⚠️ БД без пароля

3. Frontend
Server-side rendering без реактивности
Vanilla JS без структуры (один файл 403 строки)
Нет валидации на клиенте

4. Тестирование
Отсутствуют unit/integration тесты (критично!)

5. API
Нет версионирования (/api/v1/)
Смешение HTML и JSON ответов в одних эндпоинтах
Нет OpenAPI/Swagger документации


📈 Ключевые направления развития
🔴 Критические (высокий приоритет)
1. Покрытие тестами
/tests
  /unit
    test_testcase_helpers.py
    test_testrun_helpers.py
  /integration
    test_routes.py
  /e2e
    test_api_flow.py
conftest.py
pytest.ini

2. Безопасность
Генерация SECRET_KEY
Пароль для PostgreSQL
Rate limiting
CORS настройки
Валидация входных данных (Pydantic/Marshmallow)
🟡 Важные (средний приоритет)

3. Рефакторинг архитектуры
Разделение routes по доменам:
/app
  /api
    /v1
      /testcases
        routes.py
        schemas.py
      /reports
        routes.py
      /attachments
        routes.py
  /services
    testcase_service.py
    report_service.py
  /repositories
    testcase_repository.py

4. API улучшения
Версионирование /api/v1/
OpenAPI документация (Flask-RESTX или flasgger)
Отделение API от HTML-страниц

5. Современный Frontend
Варианты:
HTMX — минимальные изменения, реактивность
React/Vue SPA — полноценный UI
🟢 Желательные (низкий приоритет)

6. DevOps / Observability
Health checks с детальной диагностикой
Prometheus метрики
Distributed tracing (OpenTelemetry)
CI/CD pipeline (GitHub Actions)

7. Функциональные расширения
Фича	Описание
Шаблоны тест-кейсов	Создание кейсов на основе шаблонов
История изменений	Audit log для тест-кейсов
Интеграции	Jira, TestRail, CI/CD webhooks
Экспорт/Импорт	Excel, CSV, XML
Права доступа	RBAC (роли и разрешения)
Dashboard	Метрики, графики, тренды

📊 Итоговая оценка
Критерий	Оценка	Комментарий
Архитектура	7/10	Хорошие модели, но монолитная структура
Код	8/10	Чистый, документированный Python
Безопасность	4/10	Критические проблемы в конфигурации
Тестирование	2/10	Отсутствует полностью
DevOps	6/10	Docker есть, CI/CD нет
UX/Frontend	5/10	Функционально, но устаревший подход
Документация	8/10	README хороший
Общая оценка: 6/10 — Рабочий MVP, требующий улучшений для production

🚀 Рекомендуемая дорожная карта
Фаза 1 (1-2 недели): Стабилизация
├── Добавить тесты (минимум 60% coverage)
├── Исправить проблемы безопасности
└── Настроить CI pipeline

Фаза 2 (2-4 недели): Рефакторинг
├── Разделить routes.py на модули
├── Добавить слой сервисов
└── API версионирование + OpenAPI

Фаза 3 (4-8 недель): Расширение
├── Dashboard с метриками
├── История изменений (audit log)
├── Интеграции (webhooks)
└── Улучшенный UI (HTMX или SPA)
