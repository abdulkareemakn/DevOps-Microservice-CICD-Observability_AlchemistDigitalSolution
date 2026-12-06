from fastapi import APIRouter
from sqlalchemy import func, select

from app import cache
from app.db.session import SessionDep
from app.models.book import Book
from app.models.member import Member
from app.repositories.loan import LoanRepository
from app.schemas.loan import LibrarySummary

router = APIRouter(prefix="/api/summary", tags=["summary"])


@router.get("", response_model=LibrarySummary)
async def get_summary(session: SessionDep) -> LibrarySummary:
    async def load() -> dict:
        books = await session.execute(select(func.count()).select_from(Book))
        members = await session.execute(select(func.count()).select_from(Member))
        loans = LoanRepository(session)
        return LibrarySummary(
            books=int(books.scalar_one()),
            members=int(members.scalar_one()),
            active_loans=await loans.count("active"),
            overdue_loans=await loans.count("overdue"),
        ).model_dump()

    return LibrarySummary.model_validate(await cache.cached("summary", load))
