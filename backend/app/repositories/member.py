from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.loan import Loan
from app.models.member import Member
from app.schemas.member import MemberCreate, MemberUpdate


class MemberRepository:
    """Data access for library members. Each method commits before returning."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list(self, *, limit: int = 100, offset: int = 0) -> list[Member]:
        result = await self.session.execute(
            select(Member)
            .order_by(Member.joined_at.desc(), Member.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get(self, member_id: int) -> Member | None:
        return await self.session.get(Member, member_id)

    async def create(self, payload: MemberCreate) -> Member:
        member = Member(**payload.model_dump())
        self.session.add(member)
        await self.session.commit()
        await self.session.refresh(member)
        return member

    async def update(self, member: Member, payload: MemberUpdate) -> Member:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(member, field, value)
        await self.session.commit()
        await self.session.refresh(member)
        return member

    async def delete(self, member: Member) -> None:
        await self.session.delete(member)
        await self.session.commit()

    async def active_loan_count(self, member_id: int) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(Loan)
            .where(Loan.member_id == member_id, Loan.returned_at.is_(None))
        )
        return int(result.scalar_one())
