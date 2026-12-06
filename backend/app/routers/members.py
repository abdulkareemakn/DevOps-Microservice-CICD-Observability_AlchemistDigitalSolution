from fastapi import APIRouter, HTTPException, Query, status

from app.db.session import SessionDep
from app.repositories.member import MemberRepository
from app.schemas.member import MemberCreate, MemberRead, MemberUpdate

router = APIRouter(prefix="/api/members", tags=["members"])


def _as_read(member, active_loans: int) -> MemberRead:
    result = MemberRead.model_validate(member)
    result.active_loans = active_loans
    return result


@router.get("", response_model=list[MemberRead])
async def list_members(
    session: SessionDep,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[MemberRead]:
    repository = MemberRepository(session)
    members = await repository.list(limit=limit, offset=offset)
    return [
        _as_read(member, await repository.active_loan_count(member.id))
        for member in members
    ]


@router.post("", response_model=MemberRead, status_code=status.HTTP_201_CREATED)
async def create_member(payload: MemberCreate, session: SessionDep) -> MemberRead:
    member = await MemberRepository(session).create(payload)
    return _as_read(member, 0)


@router.get("/{member_id}", response_model=MemberRead)
async def get_member(member_id: int, session: SessionDep) -> MemberRead:
    repository = MemberRepository(session)
    member = await repository.get(member_id)
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Member not found")
    return _as_read(member, await repository.active_loan_count(member.id))


@router.patch("/{member_id}", response_model=MemberRead)
async def update_member(
    member_id: int, payload: MemberUpdate, session: SessionDep
) -> MemberRead:
    repository = MemberRepository(session)
    member = await repository.get(member_id)
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Member not found")
    updated = await repository.update(member, payload)
    return _as_read(updated, await repository.active_loan_count(member.id))


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_member(member_id: int, session: SessionDep) -> None:
    repository = MemberRepository(session)
    member = await repository.get(member_id)
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Member not found")
    await repository.delete(member)
