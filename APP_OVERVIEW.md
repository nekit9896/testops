# TestOps — краткая сводка по приложению

## Что это

**TestOps** — веб-приложение на Flask для управления тестированием:

- приём и хранение результатов автотест-прогонов в формате Allure;
- генерация и просмотр Allure-отчётов;
- ведение базы тест-кейсов (шаги, теги, сьюты, вложения).

Приложение работает как единый сервис: отдаёт HTML-страницы (server-side rendering) и JSON API одновременно.

## Технологический стек

| Слой | Технологии |
|------|-------------|
| Язык / фреймворк | Python 3.10+, Flask 3.1, Blueprints |
| ORM / миграции | SQLAlchemy, Flask-SQLAlchemy, Flask-Migrate (Alembic) |
| БД | PostgreSQL 17 |
| Файловое хранилище | MinIO (S3-совместимое) |
| Frontend | Jinja2-шаблоны + Tailwind CSS + vanilla JS |
| Логирование | structlog, ротация файлов (RotatingFileHandler) |
| Сборка / деплой | Poetry, Docker, docker-compose |
| Качество кода | flake8, isort, black |

## Основной функционал

1. **Загрузка прогонов автотестов** (`/upload`)
   - принимает массив файлов `allure-results` (json/txt/…);
   - валидирует файлы (размер, расширения);
   - сохраняет файлы в MinIO в уникальную директорию `allure-results/<run_name>_<date>`;
   - создаёт запись о прогоне в PostgreSQL и при необходимости генерирует Allure-отчёт.

2. **Отчёты** (`/reports`, `/reports/data`, `/reports/<id>`)
   - список прогонов с курсорной пагинацией и фильтрами (stand, даты);
   - просмотр Allure-отчёта по выбранному прогону;
   - мягкое удаление прогона (`DELETE /delete_test_run/<id>`).

3. **Тест-кейсы** (`/test_cases`, `/testcases/...`)
   - CRUD тест-кейсов: создание, чтение, обновление, soft delete;
   - шаги, теги (M:N), привязка к сьютам (M:N с позицией);
   - курсорная пагинация, поиск, фильтры по тегам/сьютам;
   - AJAX-частичная загрузка детальной панели.

4. **Вложения тест-кейсов** (`/test_cases/<id>/attachments`)
   - загрузка/скачивание/удаление файлов через MinIO с потоковой выдачей.

## Модель данных

- `TestResult` (`testrun_results`) — метаданные прогонов;
- `TestCase` (`test_cases`) — тест-кейс;
- `TestCaseStep` (`test_case_steps`) — шаги кейса;
- `TestSuite` (`test_suites`) — иерархические сьюты/папки;
- `TestCaseSuite` (`test_case_suites`) — связь кейс↔сьют с позицией;
- `Tag` + `test_case_tags` — теги (M:N);
- `Attachment` (`attachments`) — вложения в MinIO.

на vanilla JS без реактивности и клиентской валидации.