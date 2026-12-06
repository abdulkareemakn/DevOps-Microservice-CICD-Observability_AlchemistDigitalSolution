from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.book import Book
from app.models.loan import Loan
from app.schemas.book import BookCreate, BookUpdate


class BookRepository:
    """Data access for catalogue books. Each method commits before returning."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list(self, *, limit: int = 100, offset: int = 0) -> list[Book]:
        result = await self.session.execute(
            select(Book)
            .order_by(Book.created_at.desc(), Book.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get(self, book_id: int) -> Book | None:
        return await self.session.get(Book, book_id)

    async def create(self, payload: BookCreate) -> Book:
        book = Book(**payload.model_dump())
        self.session.add(book)
        await self.session.commit()
        await self.session.refresh(book)
        return book

    async def update(self, book: Book, payload: BookUpdate) -> Book:
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(book, field, value)
        await self.session.commit()
        await self.session.refresh(book)
        return book

    async def delete(self, book: Book) -> None:
        await self.session.delete(book)
        await self.session.commit()

    async def active_loan_count(self, book_id: int) -> int:
        result = await self.session.execute(
            select(func.count())
            .select_from(Loan)
            .where(Loan.book_id == book_id, Loan.returned_at.is_(None))
        )
        return int(result.scalar_one())
