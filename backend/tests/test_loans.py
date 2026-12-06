import pytest

pytestmark = pytest.mark.anyio


async def borrow(client, book, member):
    return await client.post(
        "/api/loans", json={"book_id": book["id"], "member_id": member["id"]}
    )


async def test_borrowed_book_cannot_be_lent_twice(client, make_book, make_member):
    book = await make_book()
    first, second = await make_member(), await make_member()

    assert (await borrow(client, book, first)).status_code == 201
    response = await borrow(client, book, second)

    assert response.status_code == 409
    assert (await client.get(f"/api/books/{book['id']}")).json()["available"] is False


async def test_member_limited_to_three_active_loans(client, make_book, make_member):
    member = await make_member()
    for _ in range(3):
        assert (await borrow(client, await make_book(), member)).status_code == 201

    response = await borrow(client, await make_book(), member)

    assert response.status_code == 409
    assert "3 books" in response.json()["detail"]


async def test_returning_frees_the_book(client, make_book, make_member):
    book, member = await make_book(), await make_member()
    loan = (await borrow(client, book, member)).json()

    returned = await client.post(f"/api/loans/{loan['id']}/return")
    assert returned.status_code == 200
    assert returned.json()["status"] == "returned"

    again = await client.post(f"/api/loans/{loan['id']}/return")
    assert again.status_code == 409

    assert (await borrow(client, book, await make_member())).status_code == 201


async def test_loan_for_unknown_book_or_member_is_404(client, make_book, make_member):
    book, member = await make_book(), await make_member()
    assert (await borrow(client, {"id": 999}, member)).status_code == 404
    assert (await borrow(client, book, {"id": 999})).status_code == 404


async def test_summary_counts(client, make_book, make_member):
    books = [await make_book() for _ in range(3)]
    member = await make_member()
    await borrow(client, books[0], member)

    summary = (await client.get("/api/summary")).json()

    assert summary == {"books": 3, "members": 1, "active_loans": 1, "overdue_loans": 0}
