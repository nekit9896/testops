"""
Загрузка и отдача html-отчётов (не-Allure) в TestOps.

Поток данных зеркален allure-flow, но без генерации отчёта:
- на входе: ровно один *.html либо ровно один tar.gz с одним *.html внутри;
- в MinIO: tar.gz-архив — в бакет вечного хранения (html-reports-archive-bucket),
  распакованная страница — во временный бакет (html-reports-bucket, ILM TTL);
- при открытии /reports/<id>: страница отдаётся из временного бакета,
  а если её почистил ILM — восстанавливается из архива.
"""

import datetime
import io
import os
import tarfile
import time
from typing import List, Optional, Sequence, Tuple

import flask
from minio import S3Error
from sqlalchemy.exc import DatabaseError
from werkzeug.datastructures import FileStorage

import constants as const
from app import db
from app.clients import MinioClient
from app.models import TestResult
from helpers.archive_utils import UploadValidationError, open_validated_tar_gz
from helpers.testrun_helpers import create_temp_test_result
from logger import init_logger

minio_client = MinioClient()
logger = init_logger()


def validate_and_prepare_upload(
    files: Sequence[FileStorage],
) -> Tuple[bytes, bytes]:
    """
    Валидирует загрузку html-отчёта и готовит байты для хранения.

    Строгий контракт: ровно один файл — либо tar.gz с одним *.html внутри,
    либо сама html-страница (тогда мы упаковываем её в tar.gz сами).

    Возвращает (archive_bytes, html_bytes):
      - archive_bytes — tar.gz для бакета вечного хранения;
      - html_bytes — распакованная страница для временного бакета.
    """
    if len(files) != 1:
        raise UploadValidationError(
            "Ожидается ровно один файл: tar.gz-архив с html-страницей "
            "отчёта или сама html-страница.",
            code="single_file_required",
        )

    file = files[0]

    if _is_html_results_archive(file.filename):
        archive_bytes = _read_file_bytes(file)
        html_bytes = extract_single_html_from_archive(archive_bytes)
        return archive_bytes, html_bytes

    if not _is_html_filename(file.filename):
        raise UploadValidationError(
            f"Недопустимый файл: {file.filename}. "
            f"Ожидается html-страница (*{const.HTML_EXTENSION}) "
            f"или архив (*{const.HTML_REPORT_ARCHIVE_SUFFIX}).",
            code="invalid_file_type",
        )

    html_bytes = _read_file_bytes(file)
    if not html_bytes.strip():
        raise UploadValidationError(
            f"Файл {file.filename} пустой.",
            code="empty_html",
        )

    archive_bytes = _pack_html_to_tar_gz(file.filename, html_bytes)
    return archive_bytes, html_bytes


def extract_single_html_from_archive(
    archive_bytes: bytes, warn_extra: bool = True
) -> bytes:
    """
    Извлекает единственную html-страницу из tar.gz-архива отчёта.

    Посторонние файлы в архиве игнорируются (warning в лог при warn_extra=True).
    Ровно один *.html обязателен: ноль или несколько — ошибка валидации.
    """
    tar = open_validated_tar_gz(archive_bytes)
    try:
        html_members: List[tarfile.TarInfo] = []
        for member in tar.getmembers():
            if not member.isfile():
                continue
            basename = os.path.basename(member.name.replace("\\", "/"))
            if basename.lower().endswith(const.HTML_EXTENSION):
                html_members.append(member)
            elif warn_extra:
                logger.warning(
                    "Посторонний файл в архиве html-отчёта игнорируется",
                    member=member.name,
                )

        if len(html_members) != 1:
            raise UploadValidationError(
                "В архиве должна быть ровно одна html-страница отчёта "
                f"(*{const.HTML_EXTENSION}); найдено: {len(html_members)}.",
                code="invalid_html_archive",
            )

        fileobj = tar.extractfile(html_members[0])
        if fileobj is None:
            raise UploadValidationError(
                "Не удалось прочитать html-страницу из архива.",
                code="invalid_html_archive",
            )
        html_bytes = fileobj.read()
    finally:
        tar.close()

    if not html_bytes.strip():
        raise UploadValidationError(
            "Html-страница отчёта в архиве пустая.",
            code="empty_html",
        )
    return html_bytes


def create_html_test_result(
    received_at: datetime.datetime, stand: str, description: Optional[str]
) -> TestResult:
    """
    Создаёт запись TestResult для html-прогона.

    run_name генерируется 1-в-1 как в allure-flow: run_{id}_{дата}.
    received_at — момент приёма отчёта в UTC (naive): на экране он
    отображается по Москве.
    """
    new_result = create_temp_test_result()
    new_result.run_name = (
        f"run_{new_result.id}_{received_at.strftime(const.DB_DATE_FORMAT)}"
    )
    new_result.status = const.STATUS_NO_DATA
    new_result.start_date = received_at
    new_result.end_date = received_at
    new_result.stand = stand
    new_result.description = description
    new_result.report_type = const.REPORT_TYPE_HTML

    try:
        db.session.commit()
    except DatabaseError as error_msg:
        db.session.rollback()
        logger.exception("Ошибка при сохранении html-прогона в базу данных")
        flask.abort(500, description=str(error_msg))

    logger.info(
        "Создана запись html-прогона",
        run_id=new_result.id,
        run_name=new_result.run_name,
    )
    return new_result


def store_html_report(
    result: TestResult, archive_bytes: bytes, html_bytes: bytes
) -> None:
    """
    Сохраняет архив в бакет вечного хранения и распакованную
    html-страницу — во временный бакет.
    """
    minio_client.put_object(
        bucket_name=const.HTML_REPORTS_ARCHIVE_BUCKET_NAME,
        object_name=_archive_object_name(result.run_name),
        file_stream=io.BytesIO(archive_bytes),
        content_length=len(archive_bytes),
        content_type="application/gzip",
    )

    minio_client.put_object(
        bucket_name=const.HTML_REPORTS_BUCKET_NAME,
        object_name=_html_object_name(result.run_name),
        file_stream=io.BytesIO(html_bytes),
        content_length=len(html_bytes),
        content_type=const.HTML_CONTENT_TYPE,
    )
    logger.info("Html-отчёт сохранён в MinIO", run_name=result.run_name)


def get_or_restore_html_report(result: TestResult) -> str:
    """
    Возвращает html-страницу отчёта.

    Если распакованной версии нет (её почистил механизм очистки ILM),
    восстанавливает её из архива вечного хранения и кладёт обратно
    во временный бакет.
    """
    run_name = result.run_name
    html_name = _html_object_name(run_name)

    minio_client.ensure_bucket_exists(const.HTML_REPORTS_BUCKET_NAME)
    if _object_exists(const.HTML_REPORTS_BUCKET_NAME, html_name):
        return _read_object_text(const.HTML_REPORTS_BUCKET_NAME, html_name)

    minio_client.ensure_bucket_exists(const.HTML_REPORTS_ARCHIVE_BUCKET_NAME)
    archive_name = _archive_object_name(run_name)
    if not _object_exists(const.HTML_REPORTS_ARCHIVE_BUCKET_NAME, archive_name):
        logger.error(
            "Html-отчёт не найден ни во временном бакете, ни в архиве",
            run_name=run_name,
        )
        flask.abort(404, description="Отчёт не найден в хранилище")

    logger.info(
        "Распакованная html-страница очищена, восстанавливаем из архива",
        run_name=run_name,
    )
    archive_bytes = _read_object_bytes(
        const.HTML_REPORTS_ARCHIVE_BUCKET_NAME, archive_name
    )
    html_bytes = extract_single_html_from_archive(archive_bytes, warn_extra=False)

    minio_client.put_object(
        bucket_name=const.HTML_REPORTS_BUCKET_NAME,
        object_name=html_name,
        file_stream=io.BytesIO(html_bytes),
        content_length=len(html_bytes),
        content_type=const.HTML_CONTENT_TYPE,
    )
    logger.info("Html-страница восстановлена из архива", run_name=run_name)
    return html_bytes.decode(const.ENCODING)


def _is_html_results_archive(filename: str) -> bool:
    """Проверяет, что загружен tar.gz-архив с html-отчётом."""
    return (filename or "").lower().endswith(const.HTML_REPORT_ARCHIVE_SUFFIX)


def _is_html_filename(filename: str) -> bool:
    """Проверяет, что файл — html-страница."""
    return (filename or "").lower().endswith(const.HTML_EXTENSION)


def _html_object_name(run_name: str) -> str:
    return f"{run_name}{const.HTML_EXTENSION}"


def _archive_object_name(run_name: str) -> str:
    return f"{run_name}{const.HTML_REPORT_ARCHIVE_SUFFIX}"


def _read_file_bytes(file: FileStorage) -> bytes:
    file.seek(0)
    content = file.read()
    file.seek(0)
    return content


def _pack_html_to_tar_gz(filename: str, html_bytes: bytes) -> bytes:
    """Упаковывает html-страницу в tar.gz для бакета вечного хранения."""
    basename = os.path.basename((filename or "").replace("\\", "/")) or "report.html"
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        info = tarfile.TarInfo(name=basename)
        info.size = len(html_bytes)
        info.mtime = int(time.time())
        tar.addfile(info, io.BytesIO(html_bytes))
    return buffer.getvalue()


def _object_exists(bucket_name: str, object_name: str) -> bool:
    try:
        minio_client.minio_client.stat_object(bucket_name, object_name)
        return True
    except S3Error:
        return False


def _read_object_bytes(bucket_name: str, object_name: str) -> bytes:
    response = minio_client.get_object_stream(bucket_name, object_name)
    try:
        return response.read()
    finally:
        try:
            response.close()
            response.release_conn()
        except Exception:
            pass


def _read_object_text(bucket_name: str, object_name: str) -> str:
    return _read_object_bytes(bucket_name, object_name).decode(const.ENCODING)
