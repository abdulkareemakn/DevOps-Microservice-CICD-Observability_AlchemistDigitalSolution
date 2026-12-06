from fastapi import APIRouter, HTTPException, Query, status

from app import cache
from app.db.session import SessionDep
from app.repositories.book import BookRepository
from app.schemas.book import BookCreate, BookRead, BookUpdate

router = APIRouter(prefix="/api/books", tags=["books"])


def _as_read(book, available: bool) -> BookRead:
    result = BookRead.model_validate(book)
    result.available = available
    return result


@router.get("", response_model=list[BookRead])
async def list_books(
    session: SessionDep,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[BookRead]:
    async def load() -> list[dict]:
        repository = BookRepository(session)
        books = await repository.list(limit=limit, offset=offset)
        return [
            _as_read(book, await repository.active_loan_count(book.id) == 0).model_dump(
                mode="json"
            )
            for book in books
        ]

    rows = await cache.cached(f"books:{limit}:{offset}", load)
    return [BookRead.model_validate(row) for row in rows]


@router.post("", response_model=BookRead, status_code=status.HTTP_201_CREATED)
async def create_book(payload: BookCreate, session: SessionDep) -> BookRead:
    book = await BookRepository(session).create(payload)
    return _as_read(book, True)


@router.get("/{book_id}", response_model=BookRead)
async def get_book(book_id: int, session: SessionDep) -> BookRead:
    repository = BookRepository(session)
    book = await repository.get(book_id)
    if book is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Book not found")
    return _as_read(book, await repository.active_loan_count(book.id) == 0)


@router.patch("/{book_id}", response_model=BookRead)
async def update_book(book_id: int, payload: BookUpdate, session: SessionDep) -> BookRead:
    repository = BookRepository(session)
    book = await repository.get(book_id)
    if book is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Book not found")
    updated = await repository.update(book, payload)
    return _as_read(updated, await repository.active_loan_count(book.id) == 0)


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_book(book_id: int, session: SessionDep) -> None:
    repository = BookRepository(session)
    book = await repository.get(book_id)
    if book is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Book not found")
    await repository.delete(book)
