from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status

from app.db.session import SessionDep
from app.repositories.book import BookRepository
from app.repositories.loan import LoanRepository
from app.repositories.member import MemberRepository
from app.schemas.loan import LoanCreate, LoanRead

router = APIRouter(prefix="/api/loans", tags=["loans"])

MAX_ACTIVE_LOANS = 3


@router.get("", response_model=list[LoanRead])
async def list_loans(
    session: SessionDep,
    status_filter: Literal["active", "overdue", "returned"] | None = Query(
        default=None, alias="status"
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[LoanRead]:
    loans = await LoanRepository(session).list(
        status=status_filter, limit=limit, offset=offset
    )
    return [LoanRead.model_validate(loan) for loan in loans]


@router.post("", response_model=LoanRead, status_code=status.HTTP_201_CREATED)
async def borrow_book(payload: LoanCreate, session: SessionDep) -> LoanRead:
    repository = LoanRepository(session)

    if await BookRepository(session).get(payload.book_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Book not found")
    if await MemberRepository(session).get(payload.member_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Member not found")
    if await repository.active_for_book(payload.book_id) is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Book is already on loan"
        )
    if await repository.active_count_for_member(payload.member_id) >= MAX_ACTIVE_LOANS:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail=f"Member already has {MAX_ACTIVE_LOANS} books on loan",
        )

    loan = await repository.create(
        book_id=payload.book_id, member_id=payload.member_id, days=payload.days
    )
    return LoanRead.model_validate(loan)


@router.get("/{loan_id}", response_model=LoanRead)
async def get_loan(loan_id: int, session: SessionDep) -> LoanRead:
    loan = await LoanRepository(session).get(loan_id)
    if loan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Loan not found")
    return LoanRead.model_validate(loan)


@router.post("/{loan_id}/return", response_model=LoanRead)
async def return_book(loan_id: int, session: SessionDep) -> LoanRead:
    repository = LoanRepository(session)
    loan = await repository.get(loan_id)
    if loan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Loan not found")
    if loan.returned_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Book already returned")
    return LoanRead.model_validate(await repository.return_loan(loan))
