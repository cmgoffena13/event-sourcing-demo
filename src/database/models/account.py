from decimal import Decimal
from uuid import UUID

from eventsourcing.domain import Aggregate, event


class Account(Aggregate):
    @event("Created")
    def __init__(self, user_id: UUID) -> None:
        self.user_id: UUID = user_id
        self.balance: Decimal = Decimal(0.00)
        self.is_closed: bool = False

    @event("Deposited")
    def deposit(self, amount: Decimal) -> None:
        self.balance += amount

    @event("Withdrawed")
    def withdraw(self, amount: Decimal) -> None:
        self.balance -= amount

    @event("TransferOut")
    def transfer_out(
        self, amount: Decimal, to_account_id: UUID, transfer_id: UUID
    ) -> None:
        self.balance -= amount

    @event("TransferIn")
    def transfer_in(
        self, amount: Decimal, from_account_id: UUID, transfer_id: UUID
    ) -> None:
        self.balance += amount

    @event("Closed")
    def close(self) -> None:
        self.is_closed = True
