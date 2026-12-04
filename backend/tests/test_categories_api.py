"""Tests for Category CRUD endpoints under ``/api/v1/categories``."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import Column, ForeignKey, Integer, MetaData, Table
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

CATEGORIES_URL = "/api/v1/categories"


def _create_category(
    client: TestClient,
    category_name: str = "Food",
    category_type: str = "EXPENSE",
) -> dict:
    response = client.post(
        CATEGORIES_URL,
        json={"category_name": category_name, "category_type": category_type},
    )
    assert response.status_code == 201
    return response.json()


def test_create_category_success(client: TestClient) -> None:
    response = client.post(
        CATEGORIES_URL,
        json={"category_name": "Salary", "category_type": "INCOME"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["category_id"] == 1
    assert body["category_name"] == "Salary"
    assert body["category_type"] == "INCOME"


def test_blank_category_name_is_not_rejected_by_extra_validation(
    client: TestClient,
) -> None:
    response = client.post(
        CATEGORIES_URL,
        json={"category_name": "", "category_type": "EXPENSE"},
    )
    assert response.status_code == 201
    assert response.json()["category_name"] == ""


def test_list_categories_and_pagination(client: TestClient) -> None:
    _create_category(client, "Food", "EXPENSE")
    _create_category(client, "Salary", "INCOME")
    _create_category(client, "Rent", "EXPENSE")

    response = client.get(CATEGORIES_URL)
    assert response.status_code == 200
    assert [item["category_name"] for item in response.json()] == [
        "Food",
        "Salary",
        "Rent",
    ]

    page = client.get(CATEGORIES_URL, params={"skip": 1, "limit": 1})
    assert page.status_code == 200
    assert len(page.json()) == 1
    assert page.json()[0]["category_name"] == "Salary"


def test_list_categories_filters_by_type(client: TestClient) -> None:
    _create_category(client, "Food", "EXPENSE")
    _create_category(client, "Salary", "INCOME")
    _create_category(client, "Rent", "EXPENSE")

    response = client.get(CATEGORIES_URL, params={"category_type": "EXPENSE"})

    assert response.status_code == 200
    assert [item["category_name"] for item in response.json()] == ["Food", "Rent"]
    assert all(item["category_type"] == "EXPENSE" for item in response.json())


def test_list_categories_rejects_invalid_pagination_and_type(
    client: TestClient,
) -> None:
    assert client.get(CATEGORIES_URL, params={"skip": -1}).status_code == 422
    assert client.get(CATEGORIES_URL, params={"limit": 0}).status_code == 422
    assert client.get(
        CATEGORIES_URL, params={"category_type": "OTHER"}
    ).status_code == 422


def test_get_category_by_id_and_missing_category(client: TestClient) -> None:
    assert client.get(f"{CATEGORIES_URL}/99999").status_code == 404

    created = _create_category(client)
    response = client.get(f"{CATEGORIES_URL}/{created['category_id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_update_category_and_preserve_omitted_fields(client: TestClient) -> None:
    created = _create_category(client, "Food", "EXPENSE")

    response = client.patch(
        f"{CATEGORIES_URL}/{created['category_id']}",
        json={"category_name": "Groceries"},
    )

    assert response.status_code == 200
    assert response.json()["category_name"] == "Groceries"
    assert response.json()["category_type"] == "EXPENSE"


def test_update_category_type(client: TestClient) -> None:
    created = _create_category(client, "Bonus", "INCOME")

    response = client.patch(
        f"{CATEGORIES_URL}/{created['category_id']}",
        json={"category_type": "EXPENSE"},
    )

    assert response.status_code == 200
    assert response.json()["category_name"] == "Bonus"
    assert response.json()["category_type"] == "EXPENSE"


def test_update_category_missing_id_returns_404(client: TestClient) -> None:
    response = client.patch(f"{CATEGORIES_URL}/99999", json={"category_name": "Other"})
    assert response.status_code == 404


def test_delete_unused_category_and_missing_id(client: TestClient) -> None:
    assert client.delete(f"{CATEGORIES_URL}/99999").status_code == 404

    created = _create_category(client)
    response = client.delete(f"{CATEGORIES_URL}/{created['category_id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"{CATEGORIES_URL}/{created['category_id']}").status_code == 404


def test_duplicate_name_and_type_returns_409(client: TestClient) -> None:
    _create_category(client, "Food", "EXPENSE")

    duplicate = client.post(
        CATEGORIES_URL,
        json={"category_name": "Food", "category_type": "EXPENSE"},
    )

    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"].lower()


def test_same_name_with_different_types_is_allowed(client: TestClient) -> None:
    expense = _create_category(client, "Food", "EXPENSE")
    income = _create_category(client, "Food", "INCOME")

    assert expense["category_id"] != income["category_id"]
    assert expense["category_name"] == income["category_name"]
    assert expense["category_type"] != income["category_type"]


def test_duplicate_pair_on_update_returns_409(client: TestClient) -> None:
    first = _create_category(client, "Food", "EXPENSE")
    second = _create_category(client, "Dining", "EXPENSE")

    response = client.patch(
        f"{CATEGORIES_URL}/{second['category_id']}",
        json={"category_name": first["category_name"]},
    )

    assert response.status_code == 409


def test_invalid_category_type_returns_422(client: TestClient) -> None:
    response = client.post(
        CATEGORIES_URL,
        json={"category_name": "Other", "category_type": "OTHER"},
    )
    assert response.status_code == 422


def test_category_name_over_100_characters_returns_422(
    client: TestClient,
) -> None:
    response = client.post(
        CATEGORIES_URL,
        json={"category_name": "X" * 101, "category_type": "EXPENSE"},
    )
    assert response.status_code == 422


def test_empty_patch_and_client_supplied_category_id_return_422(
    client: TestClient,
) -> None:
    created = _create_category(client)
    url = f"{CATEGORIES_URL}/{created['category_id']}"

    assert client.patch(url, json={}).status_code == 422
    assert client.post(
        CATEGORIES_URL,
        json={
            "category_id": 999,
            "category_name": "Other",
            "category_type": "EXPENSE",
        },
    ).status_code == 422
    assert client.patch(url, json={"category_id": 999}).status_code == 422


def test_delete_category_referenced_by_test_only_transaction_returns_409(
    client: TestClient,
    db_session: Session,
) -> None:
    created = _create_category(client, "Transit", "EXPENSE")
    test_metadata = MetaData()
    Table(
        "categories",
        test_metadata,
        Column("category_id", Integer, primary_key=True),
    )
    test_transactions = Table(
        "test_transactions",
        test_metadata,
        Column("transaction_id", Integer, primary_key=True),
        Column(
            "category_id",
            Integer,
            ForeignKey("categories.category_id"),
            nullable=True,
        ),
    )
    connection = db_session.connection()
    test_transactions.create(bind=connection)
    try:
        db_session.execute(
            test_transactions.insert().values(category_id=created["category_id"])
        )
        db_session.commit()

        response = client.delete(f"{CATEGORIES_URL}/{created['category_id']}")
        assert response.status_code == 409
        assert "transactions reference" in response.json()["detail"].lower()
    finally:
        db_session.rollback()
        test_transactions.drop(bind=db_session.get_bind(), checkfirst=True)


def test_concurrent_duplicate_integrity_error_returns_409_and_rolls_back(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _FakeDuplicateError(Exception):
        args = (1062, "Duplicate entry 'Food-EXPENSE' for key 'category_name'")

        def __str__(self) -> str:
            return self.args[1]

    rollback_called = False
    original_rollback = db_session.rollback

    def _spy_rollback() -> None:
        nonlocal rollback_called
        rollback_called = True
        original_rollback()

    def _raise_duplicate_error() -> None:
        raise IntegrityError("INSERT", {}, _FakeDuplicateError())

    monkeypatch.setattr(db_session, "rollback", _spy_rollback)
    monkeypatch.setattr(db_session, "commit", _raise_duplicate_error)
    response = client.post(
        CATEGORIES_URL,
        json={"category_name": "Food", "category_type": "EXPENSE"},
    )

    assert response.status_code == 409
    assert rollback_called is True
    assert "duplicate entry" not in response.json()["detail"].lower()


def test_unexpected_integrity_error_hides_database_details(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise_unexpected_error() -> None:
        raise IntegrityError(
            "INSERT",
            {},
            Exception("Check constraint 'private_category_constraint' failed"),
        )

    monkeypatch.setattr(db_session, "commit", _raise_unexpected_error)
    response = client.post(
        CATEGORIES_URL,
        json={"category_name": "Other", "category_type": "EXPENSE"},
    )

    assert response.status_code == 500
    assert "private_category_constraint" not in response.text
    assert "IntegrityError" not in response.text
