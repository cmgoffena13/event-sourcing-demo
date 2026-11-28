from decimal import Decimal
from typing import Annotated
from uuid import UUID

from eventsourcing.application import Application
from fastapi import Depends
from pydantic import EmailStr
from sqlalchemy import select

from src.database.models.account import Account
from src.database.models.read_model import AccountReadModel, upsert_account_read_model
from src.database.models.transfer import Transfer
from src.database.models.user import User
from src.database.session import SessionLocal


class Bank(Application[UUID]):
    # Snapshot every 2 events per aggregate so you can see snapshot logic (e.g. in SQL).
    snapshotting_intervals = {Account: 2, Transfer: 2, User: 2}

    def create_user(self, email: EmailStr) -> UUID:
        user = User(email=email)
        self.save(user)
        return user.id

    def get_user(self, user_id: UUID) -> User:
        return self.repository.get(user_id)

    def create_account(self, user_id: UUID) -> UUID:
        user = self.repository.get(user_id)
        if user.is_closed:
            raise ValueError("User account is closed")
        account = Account(user_id=user_id)
        self.save(account)
        return account.id

    def get_account(self, account_id: UUID) -> Account:
        return self.repository.get(account_id)

    def get_accounts_for_user(self, user_id: UUID) -> list[dict]:
        """List accounts for a user from the read model (one query, no N+1)."""
        with SessionLocal() as session:
            rows = session.scalars(
                select(AccountReadModel).where(AccountReadModel.user_id == user_id)
            ).all()
            return [
                {
                    "account_id": str(r.account_id),
                    "user_id": str(r.user_id),
                    "balance": str(r.balance),
                    "is_closed": r.is_closed,
                }
                for r in rows
            ]

    def deposit(self, account_id: UUID, amount: Decimal) -> None:
        account = self.repository.get(account_id)
        account.deposit(amount)
        self.save(account)

    def withdraw(self, account_id: UUID, amount: Decimal) -> None:
        account = self.repository.get(account_id)
        account.withdraw(amount)
        self.save(account)

    def transfer(
        self, from_account_id: UUID, to_account_id: UUID, amount: Decimal
    ) -> UUID:
        if from_account_id == to_account_id:
            raise ValueError("Source and destination accounts must differ")
        if amount <= 0:
            raise ValueError("Transfer amount must be positive")
        source = self.repository.get(from_account_id)
        dest = self.repository.get(to_account_id)
        if source.is_closed:
            raise ValueError("Source account is closed")
        if dest.is_closed:
            raise ValueError("Destination account is closed")
        if source.balance < amount:
            raise ValueError("Insufficient balance")
        transfer = Transfer(from_account_id, to_account_id, amount)
        source.transfer_out(amount, to_account_id, transfer.id)
        dest.transfer_in(amount, from_account_id, transfer.id)
        self.save(transfer, source, dest)
        return transfer.id

    def close_account(self, account_id: UUID) -> None:
        account = self.repository.get(account_id)
        account.close()
        self.save(account)

    def _notify(self, recordings) -> None:
        """Update read model after events are saved (post-commit)."""
        super()._notify(recordings)
        for recording in recordings:
            event = recording.domain_event
            try:
                aggregate = self.repository.get(
                    event.originator_id, version=event.originator_version
                )
            except Exception:
                continue
            if isinstance(aggregate, Account):
                upsert_account_read_model(
                    SessionLocal,
                    account_id=aggregate.id,
                    user_id=aggregate.user_id,
                    balance=aggregate.balance,
                    is_closed=aggregate.is_closed,
                )


async def get_bank() -> Bank:
    yield Bank()


ApplicationDep = Annotated[Bank, Depends(get_bank)]
