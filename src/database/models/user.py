from eventsourcing.domain import Aggregate, event
from pydantic import EmailStr


class User(Aggregate):
    @event("Created")
    def __init__(self, email: EmailStr) -> None:
        self.email: EmailStr = email
        self.is_closed: bool = False

    @event("Closed")
    def close(self) -> None:
        self.is_closed = True
