from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.loan import Loan


def _now() -> datetime:
    """Naive UTC, matching how SQLite stores datetimes in this project."""
    return datetime.now(UTC).replace(tzinfo=None)


class LoanRepository:
    """Data access for loans, including the business-rule queries."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _with_relations(self, statement):
        return statement.options(selectinload(Loan.book), selectinload(Loan.member))

    def _filtered(self, statement, status: str | None):
        if status == "active":
            return statement.where(Loan.returned_at.is_(None))
        if status == "returned":
            return statement.where(Loan.returned_at.is_not(None))
        if status == "overdue":
            return statement.where(
                Loan.returned_at.is_(None), Loan.due_at < _now()
            )
        return statement

    async def list(
        self,
        *,
        status: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Loan]:
        statement = self._with_relations(
            select(Loan)
        )
        statement = self._filtered(statement, status)
        statement = (
            statement.order_by(Loan.borrowed_at.desc(), Loan.id.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(statement)
        return list(result.scalars().all())

    async def get(self, loan_id: int) -> Loan | None:
        result = await self.session.execute(
            self._with_relations(select(Loan)).where(Loan.id == loan_id)
        )
        return result.scalar_one_or_none()

    async def active_for_book(self, book_id: int) -> Loan | None:
        result = await self.session.execute(
            select(Loan).where(
                Loan.book_id == book_id, Loan.returned_at.is_(None)
            )
        )
        return result.scalar_one_or_none()

    async def active_count_for_member(self, member_id: int) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(Loan)
            .where(Loan.member_id == member_id, Loan.returned_at.is_(None))
        )
        return int(result.scalar_one())

    async def create(self, *, book_id: int, member_id: int, days: int) -> Loan:
        loan = Loan(
            book_id=book_id,
            member_id=member_id,
            due_at=_now() + timedelta(days=days),
        )
        self.session.add(loan)
        await self.session.commit()
        await self.session.refresh(loan)
        return await self.get(loan.id)  # type: ignore[arg-type]

    async def return_loan(self, loan: Loan) -> Loan:
        loan.returned_at = _now()
        await self.session.commit()
        await self.session.refresh(loan)
        return await self.get(loan.id)  # type: ignore[arg-type]

    async def count(self, status: str | None = None) -> int:
        statement = self._filtered(select(func.count()).select_from(Loan), status)
        result = await self.session.execute(statement)
        return int(result.scalar_one())
