import pytest

pytestmark = pytest.mark.anyio


async def test_book_lifecycle(client, make_book):
    book = await make_book(title="Dune", author="Frank Herbert")
    assert book["available"] is True

    updated = await client.patch(f"/api/books/{book['id']}", json={"genre": "Sci-Fi"})
    assert updated.status_code == 200
    assert updated.json()["genre"] == "Sci-Fi"
    assert updated.json()["title"] == "Dune"

    listed = await client.get("/api/books")
    assert [b["id"] for b in listed.json()] == [book["id"]]

    deleted = await client.delete(f"/api/books/{book['id']}")
    assert deleted.status_code == 204
    assert (await client.get(f"/api/books/{book['id']}")).status_code == 404


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
async def test_missing_book_returns_404(client, method):
    kwargs = {"json": {"title": "x"}} if method == "patch" else {}
    response = await getattr(client, method)("/api/books/999", **kwargs)
    assert response.status_code == 404


async def test_book_requires_title_and_author(client):
    response = await client.post("/api/books", json={"title": ""})
    assert response.status_code == 422
