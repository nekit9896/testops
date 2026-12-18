# IP
import os

PORT = 5000
HOST = "0.0.0.0"

# Folders
ALLURE_REPORT_FOLDER_NAME = "allure-reports"  # Отсюда читаются готовые отчеты
ALLURE_RESULT_FOLDER_NAME = (
    "allure-results"  # Здесь в отдельных директориях будут находиться данные о прогоне
)

# Files
ALLOWED_EXTENSIONS = {"html", "json", "txt", "properties"}
ALLURE_REPORT_NAME = "index.html"
ALLURE_RESULTS_ARCHIVE_NAME = "allure-results.tar.gz"
ALLURE_RESULTS_ARCHIVE_SUFFIX = ".tar.gz"
HTML_EXTENSION = ".html"
HTML_REPORT_ARCHIVE_SUFFIX = ".tar.gz"

# Gzip: сигнатура в начале файла (magic bytes) — первые байты, по которым
# распознаётся формат. Для gzip это 0x1F 0x8B (стандарт RFC 1952).
GZIP_MAGIC_BYTE_1 = 0x1F
GZIP_MAGIC_BYTE_2 = 0x8B
GZIP_HEADER_SIZE = 2
GZIP_MAGIC = bytes([GZIP_MAGIC_BYTE_1, GZIP_MAGIC_BYTE_2])

# Logging
LOG_FILE_NAME: str = "app.log"
LOG_DIR: str = os.getenv("LOG_DIR", "")  # пустая строка = только stdout, без файла
LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
LOG_MAX_BYTES: int = int(os.getenv("LOG_MAX_BYTES", "10485760"))  # 10 MB
LOG_BACKUP_COUNT: int = int(os.getenv("LOG_BACKUP_COUNT", "5"))

# MinIO
ALLURE_RESULTS_BUCKET_NAME = "allure-results-bucket"
ALLURE_REPORTS_BUCKET_NAME = "allure-reports-bucket"
# html-отчёты (не-Allure): tar.gz-архивы - вечное хранение
HTML_REPORTS_ARCHIVE_BUCKET_NAME = "html-reports-archive-bucket"
# html-отчёты (не-Allure): распакованные страницы - временный бакет (ILM TTL)
HTML_REPORTS_BUCKET_NAME = "html-reports-bucket"
ATTACHMENTS_BUCKET = "testcase-files-bucket"

# Front
TEMPLATE_INDEX = "index.html"
TEMPLATE_REPORTS = "reports.html"
HTML_403 = "errors/403.html"
HTML_404 = "errors/404.html"
HTML_500 = "errors/500.html"
ALLOWED_OVERRIDE_METHODS = {"PUT", "DELETE", "PATCH"}

# PostgreSQL
TEMP_TEST_STATUS = "success"
DEFAULT_RUN_NAME = "TempName"

# Типы запросов
JSON_CONTENT_TYPE = "application/json"
HTML_CONTENT_TYPE = "text/html"

# Upload files
STATUS_KEY = "status"
PENDING_STATUS = "pending"

# Статусы тест-кейсов в Allure result.json и итоговый статус прогона в TestOps
STATUS_PASSED = "passed"
STATUS_FAILED = "failed"
STATUS_BROKEN = "broken"
STATUS_SKIPPED = "skipped"
STATUS_DESELECTED = "deselected"

# Статусы Cucumber (допустимы как итоговый статус html-прогона)
STATUS_UNDEFINED = "undefined"
STATUS_PENDING = "pending"
STATUS_AMBIGUOUS = "ambiguous"

# Служебные статусы TestOps
STATUS_NO_DATA = "no_data"
LEGACY_STATUS_FAIL = "fail"  # устаревшее значение итогового статуса в БД

# Допустимые значения итогового статуса прогона (для валидации API)
ALLOWED_RUN_STATUSES = {
    STATUS_PASSED,
    STATUS_FAILED,
    STATUS_BROKEN,
    STATUS_SKIPPED,
    STATUS_UNDEFINED,
    STATUS_PENDING,
    STATUS_AMBIGUOUS,
    STATUS_NO_DATA,
}

# Поля счётчиков статусов в API и модели TestResult
COUNT_PARAM_FIELDS = (
    "passed_count",
    "failed_count",
    "broken_count",
    "skipped_count",
    "undefined_count",
    "pending_count",
    "ambiguous_count",
)

# Типы отчётов (TestResult.report_type)
REPORT_TYPE_ALLURE = "allure"
REPORT_TYPE_HTML = "html"

# Ключи объекта status_stats в API и при подсчёте
STATUS_STATS_KEY = "status_stats"
STATUS_STATS_TOTAL = "total"
ENCODING = "utf-8"
RESULT_NAMING = "result.json"
CONTAINER_NAMING = "container.json"
START_RUN_KEY = "start"
STOP_RUN_KEY = "stop"
TIMESTAMP_DIVISOR = 1000
REPORTS_PAGE_LIMIT = 15

# Тест кейсы:
ASCII_CODING = "ascii"
TESTCASE_PER_PAGE_LIMIT = 15

# Other
DB_DATE_FORMAT = "%Y%m%d_%H%M%S"
VIEW_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_FILE_SIZE = 52428800  # 50 Mb в байтах
TEXT_FIELD_NAME = "name"
TEXT_FIELD_PRECONDITION = "preconditions"
TEXT_FIELD_DESCRIPTION = "description"
TEXT_FIELD_EXPECTED_RESULT = "expected_result"
