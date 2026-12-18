"""add report_type column to testrun_results

Revision ID: 0003_add_report_type_to_testrun_results
Revises: 0002_add_description_to_testrun_results
Create Date: 2026-12-17 00:00:00.000000

Добавляет колонку report_type для прогонов (testrun_results).
Значения: 'allure' (по умолчанию - все существующие записи) и 'html'.
Миграция не падает, если колонка уже существует.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_add_report_type_to_testrun_results"
down_revision = "0002_add_description_to_testrun_results"
branch_labels = None
depends_on = None


def _existing_columns():
    inspector = sa.inspect(op.get_bind())
    return {col["name"] for col in inspector.get_columns("testrun_results")}


def upgrade() -> None:
    if "report_type" in _existing_columns():
        return
    op.add_column(
        "testrun_results",
        sa.Column(
            "report_type",
            sa.String(50),
            nullable=False,
            server_default="allure",
        ),
    )


def downgrade() -> None:
    if "report_type" not in _existing_columns():
        return
    op.drop_column("testrun_results", "report_type")
