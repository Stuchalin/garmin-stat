"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-05-24
"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "activities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("activity_type", sa.String(length=64)),
        sa.Column("start_time", sa.DateTime(), nullable=False),
        sa.Column("duration_s", sa.Float()),
        sa.Column("distance_m", sa.Float()),
        sa.Column("avg_hr", sa.Float()),
        sa.Column("calories", sa.Float()),
        sa.Column("training_effect", sa.Float()),
    )
    op.create_index("ix_activities_start_time", "activities", ["start_time"])

    op.create_table(
        "sleep_records",
        sa.Column("calendar_date", sa.Date(), primary_key=True),
        sa.Column("start_time", sa.DateTime()),
        sa.Column("end_time", sa.DateTime()),
        sa.Column("total_sleep_s", sa.Integer()),
        sa.Column("deep_s", sa.Integer()),
        sa.Column("light_s", sa.Integer()),
        sa.Column("rem_s", sa.Integer()),
        sa.Column("awake_s", sa.Integer()),
        sa.Column("avg_spo2", sa.Float()),
        sa.Column("avg_respiration", sa.Float()),
        sa.Column("avg_hrv", sa.Float()),
        sa.Column("resting_hr", sa.Float()),
        sa.Column("steps", sa.Integer()),
    )

    op.create_table(
        "recommendations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("metrics", sa.JSON()),
    )
    op.create_index("ix_recommendations_key", "recommendations", ["key"])
    op.create_index("ix_recommendations_created_at", "recommendations", ["created_at"])

    op.create_table(
        "anomalies",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("metric", sa.String(length=64), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("mean", sa.Float(), nullable=False),
        sa.Column("std", sa.Float(), nullable=False),
        sa.Column("z_score", sa.Float(), nullable=False),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_anomalies_metric", "anomalies", ["metric"])
    op.create_index("ix_anomalies_detected_at", "anomalies", ["detected_at"])


def downgrade() -> None:
    op.drop_table("anomalies")
    op.drop_table("recommendations")
    op.drop_table("sleep_records")
    op.drop_index("ix_activities_start_time", table_name="activities")
    op.drop_table("activities")
