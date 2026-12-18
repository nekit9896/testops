"""add report_type and cucumber counts to testrun_results

Revision ID: 0003_add_report_type_to_testrun_results
Revises: 0002_add_description_to_testrun_results
Create Date: 2026-12-17 00:00:00.000000

Добавляет колонки для прогонов (testrun_results):
- report_type: тип отчёта ('allure' по умолчанию - все существующие записи, 'html');
- undefined_count, pending_count, ambiguous_count: опциональные счётчики статусов
  Cucumber для html-прогонов (nullable, для allure-прогонов остаются пустыми).
Миграция не падает, если колонки уже существуют.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_add_report_type_to_testrun_results"
down_revision = "0002_add_description_to_testrun_results"
branch_labels = None
depends_on = None

COUNT_COLUMNS = ("undefined_count", "pending_count", "ambiguous_count")


def _existing_columns():
    inspector = sa.inspect(op.get_bind())
    return {col["name"] for col in inspector.get_columns("testrun_results")}


def upgrade() -> None:
    existing = _existing_columns()
    if "report_type" not in existing:
        op.add_column(
            "testrun_results",
            sa.Column(
                "report_type",
                sa.String(50),
                nullable=False,
                server_default="allure",
            ),
        )
    for column_name in COUNT_COLUMNS:
        if column_name in existing:
            continue
        op.add_column(
            "testrun_results",
            sa.Column(column_name, sa.Integer(), nullable=True),
        )


def downgrade() -> None:
    existing = _existing_columns()
    for column_name in COUNT_COLUMNS:
        if column_name not in existing:
            continue
        op.drop_column("testrun_results", column_name)
    if "report_type" in existing:
        op.drop_column("testrun_results", "report_type")
