from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select

from app.db.session import SessionLocal
from app.models.book import Book
from app.models.loan import Loan
from app.models.member import Member


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


async def seed_demo_data() -> None:
    """Populate a small demo library once, on an empty database."""
    async with SessionLocal() as session:
        result = await session.execute(select(func.count()).select_from(Book))
        if result.scalar_one():
            return

        books = [
            Book(
                title="The Hobbit",
                author="J.R.R. Tolkien",
                isbn="9780261103344",
                genre="Fantasy",
            ),
            Book(
                title="1984",
                author="George Orwell",
                isbn="9780452262932",
                genre="Dystopia",
            ),
            Book(
                title="The Pragmatic Programmer",
                author="Andrew Hunt, David Thomas",
                isbn="9780201616224",
                genre="Technology",
            ),
            Book(
                title="Clean Code",
                author="Robert C. Martin",
                isbn="9780132350884",
                genre="Technology",
            ),
            Book(
                title="The Little Prince",
                author="Antoine de Saint-Exupery",
                isbn="9780156012195",
                genre="Fiction",
            ),
        ]
        members = [
            Member(name="Ada Lovelace", email="ada@example.com"),
            Member(name="Grace Hopper", email="grace@example.com"),
            Member(name="Alan Turing", email="alan@example.com"),
        ]
        session.add_all([*books, *members])
        await session.flush()

        session.add_all(
            [
                Loan(
                    book_id=books[0].id,
                    member_id=members[0].id,
                    due_at=_now() + timedelta(days=10),
                ),
                Loan(
                    book_id=books[1].id,
                    member_id=members[1].id,
                    due_at=_now() - timedelta(days=2),
                ),
            ]
        )
        await session.commit()
