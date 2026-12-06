from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class MemberBase(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(
        max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    phone: str | None = Field(default=None, max_length=40)


class MemberCreate(MemberBase):
    pass


class MemberUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = Field(
        default=None, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    phone: str | None = Field(default=None, max_length=40)


class MemberRead(MemberBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    joined_at: datetime
    active_loans: int = 0
