"""Read model table for account summary by user (avoids N+1 when listing accounts)."""

from decimal import Decimal
from uuid import UUID

from sqlalchemy import Numeric
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class AccountReadModel(Base):
    """One row per account: current state for querying by user_id."""

    __tablename__ = "account_read_model"

    account_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False, index=True
    )
    balance: Mapped[Decimal] = mapped_column(Numeric(precision=20, scale=2), default=0)
    is_closed: Mapped[bool] = mapped_column(default=False)


def upsert_account_read_model(
    session_factory, account_id: UUID, user_id: UUID, balance: Decimal, is_closed: bool
) -> None:
    """Insert or update one account row in the read model (idempotent)."""
    with session_factory() as session:
        row = session.get(AccountReadModel, account_id)
        if row is None:
            row = AccountReadModel(
                account_id=account_id,
                user_id=user_id,
                balance=balance,
                is_closed=is_closed,
            )
            session.add(row)
        else:
            row.user_id = user_id
            row.balance = balance
            row.is_closed = is_closed
        session.commit()
