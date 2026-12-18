#!/bin/sh
#
# Разовый скрипт настройки MinIO ILM для бакетов с готовыми отчётами:
# allure-reports-bucket и html-reports-bucket.
# Запускается вручную один раз с хоста, где развернут
#
# Зачем:
#   HTML-отчёты весят десятки мегабайт. Без TTL бакеты с готовыми страницами
#   забивают диск. Правило ILM говорит MinIO самому физически удалять объект,
#   когда с момента загрузки прошло 30 дней.
#   allure-results-bucket и html-reports-archive-bucket не трогаем:
#   из первого отчёт можно сгенерировать снова, второй — вечное хранение
#   tar.gz-архивов html-отчётов (распакованная страница восстанавливается
#   из архива автоматически при открытии отчёта).
#
# Почему docker run, а не exec в flask_app:
#   В образе приложения нет бинаря mc. Одноразовый контейнер minio/mc
#   подключается к той же docker-сети, что и сервис minio, и говорит с ним
#   по имени хоста "minio". --rm удаляет этот контейнер сразу после выхода.
#
# Что делает по шагам:
#   1. Находит docker-сеть compose (*minio-network), либо берёт MINIO_NETWORK.
#   2. Стартует minio/mc в этой сети.
#   3. mc alias set - сохраняет URL и ключи как профиль "local".
#   4. mc mb --ignore-existing - создаёт бакет, если его ещё нет
#      (после инцидента reports-bucket мог исчезнуть).
#   5. mc ilm rule add --expire-days 30 - вешает правило удаления HTML старше
#      30 дней на allure-reports-bucket и html-reports-bucket.
#   6. mc ilm rule ls - печатает правила, чтобы проверить, что запись появилась.
#
# После успеха правила живут в MinIO. Повторять скрипт не нужно: повторный
# ilm rule add может добавить второе такое же правило. Если скрипт уже
# запускался до появления html-бакетов — повторный запуск задублирует
# правило allure-reports-bucket (для TTL безвредно, но мусорно);
# при желании просто можно закомментировать allure-строки перед запуском.
#
# Запуск:
#   sh scripts/setup_minio_ilm.sh
#   MINIO_NETWORK=testops_minio-network sh scripts/setup_minio_ilm.sh
#
set -eu

NETWORK="${MINIO_NETWORK:-}"
if [ -z "$NETWORK" ]; then
  NETWORK=$(docker network ls --format '{{.Name}}' | grep minio-network | head -n 1)
fi
if [ -z "$NETWORK" ]; then
  echo "Не найдена docker-сеть minio-network. Задайте MINIO_NETWORK=..."
  echo "Список сетей: docker network ls"
  exit 1
fi

MINIO_USER="${MINIO_ROOT_USER:-minioadmin}"
MINIO_PASS="${MINIO_ROOT_PASSWORD:-minioadmin}"
MINIO_HOST="${MINIO_HOST:-minio:9000}"

echo "Using docker network: $NETWORK"
echo "MinIO endpoint inside network: $MINIO_HOST"

docker run --rm --network "$NETWORK" \
  -e MINIO_ROOT_USER="$MINIO_USER" \
  -e MINIO_ROOT_PASSWORD="$MINIO_PASS" \
  minio/mc sh -c "
    mc alias set local http://${MINIO_HOST} \"\$MINIO_ROOT_USER\" \"\$MINIO_ROOT_PASSWORD\" &&
    mc mb local/allure-reports-bucket --ignore-existing &&
    mc ilm rule add local/allure-reports-bucket --expire-days 30 &&
    mc mb local/html-reports-archive-bucket --ignore-existing &&
    mc mb local/html-reports-bucket --ignore-existing &&
    mc ilm rule add local/html-reports-bucket --expire-days 30 &&
    mc ilm rule ls local/allure-reports-bucket &&
    mc ilm rule ls local/html-reports-bucket
  "
