from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.book import BookRead
from app.schemas.member import MemberRead


class LoanCreate(BaseModel):
    book_id: int = Field(gt=0)
    member_id: int = Field(gt=0)
    days: int = Field(default=14, ge=1, le=90)


def _as_utc(value: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC for comparisons."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


class LoanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    book_id: int
    member_id: int
    borrowed_at: datetime
    due_at: datetime
    returned_at: datetime | None
    book: BookRead
    member: MemberRead
    status: Literal["active", "overdue", "returned"] = "active"

    @model_validator(mode="after")
    def set_status(self) -> "LoanRead":
        if self.returned_at is not None:
            self.status = "returned"
        elif _as_utc(self.due_at) < datetime.now(UTC):
            self.status = "overdue"
        else:
            self.status = "active"
        if self.status != "returned":
            self.book.available = False
        return self


class LibrarySummary(BaseModel):
    books: int
    members: int
    active_loans: int
    overdue_loans: int
