"""seller classes, commission kept per article, quarterly gift in cash or articles

Revision ID: 0025
Revises: 0024
"""

from collections.abc import Sequence
from datetime import date, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
MONEY = sa.Numeric(12, 2)


def upgrade() -> None:
    # One rate for all is over. Each order keeps its own, and the audit log the past changes.
    op.drop_table("commission_rates")
    op.create_table(
        "seller_programs",
        sa.Column("id", ID, primary_key=True, autoincrement=True),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column(
            "set_by_user_id",
            ID,
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_seller_programs_set_by_user_id_users"
            ),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_seller_programs_set_by_user_id", "seller_programs", ["set_by_user_id"])
    op.create_table(
        "seller_class_changes",
        sa.Column("id", ID, primary_key=True, autoincrement=True),
        sa.Column(
            "seller_id",
            ID,
            sa.ForeignKey(
                "sellers.id", ondelete="CASCADE", name="fk_seller_class_changes_seller_id_sellers"
            ),
            nullable=False,
        ),
        sa.Column("class_key", sa.Integer(), nullable=False),
        sa.Column("class_name", sa.String(40), nullable=False),
        sa.Column("class_orders", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(10), nullable=False),
        sa.Column("note", sa.String(200), nullable=False),
        sa.Column("orders", sa.Integer(), nullable=False),
        sa.Column("revenue", MONEY, nullable=False),
        sa.Column("changed_on", sa.Date(), nullable=False),
    )
    op.create_index("ix_seller_class_changes_seller_id", "seller_class_changes", ["seller_id"])
    op.add_column("order_items", sa.Column("commission_amount", MONEY, nullable=True))

    old = [] if context.is_offline_mode() else _old_rewards()
    op.drop_table("seller_rewards")
    rewards = op.create_table(
        "seller_rewards",
        sa.Column("id", ID, primary_key=True, autoincrement=True),
        _seller(),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("class_name", sa.String(40), nullable=False),
        sa.Column("class_name_en", sa.String(40), nullable=False),
        sa.Column("orders", sa.Integer(), nullable=False),
        sa.Column("items", sa.Integer(), nullable=False),
        sa.Column("revenue", MONEY, nullable=False),
        sa.Column("cash", MONEY, nullable=False),
        sa.Column("articles", MONEY, nullable=False),
        sa.Column("article_share", sa.Numeric(5, 2), nullable=False),
        sa.Column("choose_by", sa.Date(), nullable=False),
        sa.Column("chosen_at", sa.DateTime(), nullable=True),
        sa.Column("cash_due", MONEY, nullable=True),
        sa.Column("picks", sa.JSON(), nullable=False),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("seller_id", "period_start", name="uq_seller_rewards_seller_id"),
    )
    if old:
        op.bulk_insert(rewards, old)


def _old_rewards() -> list[dict[str, object]]:
    """Gifts of the former ranking stay promised: one article, chosen, without an amount."""

    table = sa.table(
        "seller_rewards",
        sa.column("id", ID),
        sa.column("seller_id", ID),
        sa.column("period_start", sa.Date()),
        sa.column("orders", sa.Integer()),
        sa.column("revenue", MONEY),
        sa.column("gift", sa.String()),
        sa.column("gift_en", sa.String()),
        sa.column("delivered_at", sa.DateTime()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )
    rows = []
    for row in op.get_bind().execute(sa.select(table)).mappings():
        kept = dict(row)
        gift, gift_en = kept.pop("gift"), kept.pop("gift_en")
        chosen: datetime = kept["created_at"]
        day: date = chosen.date()
        pick = {"title": gift, "title_en": gift_en, "name": "", "name_en": "", "price": "0.00"}
        rows.append(
            kept
            | {
                "class_name": "Classement",
                "class_name_en": "Ranking",
                "items": 0,
                "cash": 0,
                "articles": 0,
                "article_share": 60,
                "choose_by": day,
                "chosen_at": chosen,
                "cash_due": 0,
                "picks": [pick],
            }
        )
    return rows


def _seller() -> sa.Column[int]:
    return sa.Column(
        "seller_id",
        ID,
        sa.ForeignKey("sellers.id", ondelete="CASCADE", name="fk_seller_rewards_seller_id_sellers"),
        nullable=False,
    )


def downgrade() -> None:
    """The gifts given since are lost: the former table cannot hold them."""

    op.drop_table("seller_rewards")
    op.create_table(
        "seller_rewards",
        sa.Column("id", ID, primary_key=True, autoincrement=True),
        _seller(),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("basis", sa.String(10), nullable=False),
        sa.Column("place", sa.Integer(), nullable=False),
        sa.Column("orders", sa.Integer(), nullable=False),
        sa.Column("revenue", MONEY, nullable=False),
        sa.Column(
            "product_id",
            ID,
            sa.ForeignKey(
                "products.id", ondelete="SET NULL", name="fk_seller_rewards_product_id_products"
            ),
            nullable=True,
        ),
        sa.Column("gift", sa.String(200), nullable=False),
        sa.Column("gift_en", sa.String(200), nullable=False),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("seller_id", "period_start", name="uq_seller_rewards_seller_id"),
    )
    op.create_index("ix_seller_rewards_product_id", "seller_rewards", ["product_id"])
    op.drop_column("order_items", "commission_amount")
    op.drop_table("seller_class_changes")
    op.drop_table("seller_programs")
    op.create_table(
        "commission_rates",
        sa.Column("id", ID, primary_key=True, autoincrement=True),
        sa.Column("percent", sa.Numeric(5, 2), nullable=False),
        sa.Column(
            "set_by_user_id",
            ID,
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_commission_rates_set_by_user_id_users"
            ),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "percent >= 0 AND percent <= 100", name="ck_commission_rates_percent_range"
        ),
    )
    op.create_index("ix_commission_rates_set_by_user_id", "commission_rates", ["set_by_user_id"])
