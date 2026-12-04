"""Tests for Transaction CRUD endpoints under ``/api/v1/transactions``."""

from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

USERS_URL = "/api/v1/users"
CATEGORIES_URL = "/api/v1/categories"
TRANSACTIONS_URL = "/api/v1/transactions"


def _create_user(client: TestClient, email: str = "alice@example.com") -> int:
    response = client.post(
        USERS_URL,
        json={
            "full_name": "Alice Mercer",
            "email": email,
            "password": "StrongPass123!",
        },
    )
    assert response.status_code == 201
    return response.json()["user_id"]


def _create_category(
    client: TestClient, name: str, transaction_type: str
) -> int:
    response = client.post(
        CATEGORIES_URL,
        json={"category_name": name, "category_type": transaction_type},
    )
    assert response.status_code == 201
    return response.json()["category_id"]


def _create_transaction(
    client: TestClient,
    user_id: int,
    transaction_type: str = "EXPENSE",
    category_id: int | None = None,
    amount: str = "25.50",
    description: str | None = "Test transaction",
    transaction_date: str = "2026-01-15",
) -> dict:
    response = client.post(
        TRANSACTIONS_URL,
        json={
            "user_id": user_id,
            "category_id": category_id,
            "amount": amount,
            "transaction_type": transaction_type,
            "description": description,
            "transaction_date": transaction_date,
        },
    )
    assert response.status_code == 201
    return response.json()


def _amount(body: dict) -> Decimal:
    return Decimal(str(body["amount"]))


def test_create_transaction_success(client: TestClient) -> None:
    user_id = _create_user(client)
    category_id = _create_category(client, "Food", "EXPENSE")

    response = client.post(
        TRANSACTIONS_URL,
        json={
            "user_id": user_id,
            "category_id": category_id,
            "amount": "125.75",
            "transaction_type": "EXPENSE",
            "description": "Groceries",
            "transaction_date": "2026-02-12",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["transaction_id"] == 1
    assert body["user_id"] == user_id
    assert body["category_id"] == category_id
    assert _amount(body) == Decimal("125.75")
    assert body["transaction_type"] == "EXPENSE"
    assert body["description"] == "Groceries"
    assert body["transaction_date"] == "2026-02-12"


def test_create_transaction_without_category(client: TestClient) -> None:
    user_id = _create_user(client)
    transaction = _create_transaction(
        client,
        user_id,
        transaction_type="INCOME",
        category_id=None,
        description=None,
    )

    assert transaction["category_id"] is None
    assert transaction["description"] is None


def test_create_transaction_requires_existing_user(client: TestClient) -> None:
    response = client.post(
        TRANSACTIONS_URL,
        json={
            "user_id": 99999,
            "amount": "10.00",
            "transaction_type": "INCOME",
            "transaction_date": "2026-01-01",
        },
    )
    assert response.status_code == 404


def test_create_transaction_requires_existing_category(client: TestClient) -> None:
    user_id = _create_user(client)
    response = client.post(
        TRANSACTIONS_URL,
        json={
            "user_id": user_id,
            "category_id": 99999,
            "amount": "10.00",
            "transaction_type": "EXPENSE",
            "transaction_date": "2026-01-01",
        },
    )
    assert response.status_code == 404


def test_create_transaction_rejects_category_type_mismatch(
    client: TestClient,
) -> None:
    user_id = _create_user(client)
    category_id = _create_category(client, "Salary", "INCOME")
    response = client.post(
        TRANSACTIONS_URL,
        json={
            "user_id": user_id,
            "category_id": category_id,
            "amount": "10.00",
            "transaction_type": "EXPENSE",
            "transaction_date": "2026-01-01",
        },
    )
    assert response.status_code == 422


def test_get_transaction_and_missing_transaction(client: TestClient) -> None:
    assert client.get(f"{TRANSACTIONS_URL}/99999").status_code == 404

    user_id = _create_user(client)
    created = _create_transaction(client, user_id)
    response = client.get(
        f"{TRANSACTIONS_URL}/{created['transaction_id']}"
    )

    assert response.status_code == 200
    assert response.json() == created


def test_list_transaction_filters_and_pagination(client: TestClient) -> None:
    first_user = _create_user(client, "first@example.com")
    second_user = _create_user(client, "second@example.com")
    expense_category = _create_category(client, "Food", "EXPENSE")
    income_category = _create_category(client, "Salary", "INCOME")
    _create_transaction(
        client,
        first_user,
        "EXPENSE",
        expense_category,
        "10.00",
        transaction_date="2026-01-15",
    )
    _create_transaction(
        client,
        first_user,
        "INCOME",
        income_category,
        "20.00",
        transaction_date="2026-02-01",
    )
    _create_transaction(
        client,
        second_user,
        "EXPENSE",
        expense_category,
        "30.00",
        transaction_date="2026-02-15",
    )

    all_items = client.get(TRANSACTIONS_URL)
    assert all_items.status_code == 200
    assert len(all_items.json()) == 3

    by_user = client.get(TRANSACTIONS_URL, params={"user_id": first_user})
    assert len(by_user.json()) == 2
    assert all(item["user_id"] == first_user for item in by_user.json())

    by_category = client.get(
        TRANSACTIONS_URL,
        params={"category_id": expense_category},
    )
    assert len(by_category.json()) == 2
    assert all(
        item["category_id"] == expense_category for item in by_category.json()
    )

    by_type = client.get(
        TRANSACTIONS_URL,
        params={"transaction_type": "INCOME"},
    )
    assert len(by_type.json()) == 1
    assert by_type.json()[0]["transaction_type"] == "INCOME"

    by_date_range = client.get(
        TRANSACTIONS_URL,
        params={"date_from": "2026-02-01", "date_to": "2026-02-15"},
    )
    assert len(by_date_range.json()) == 2

    page = client.get(TRANSACTIONS_URL, params={"skip": 1, "limit": 1})
    assert len(page.json()) == 1
    assert page.json()[0]["transaction_id"] == 2

    combined = client.get(
        TRANSACTIONS_URL,
        params={
            "user_id": first_user,
            "category_id": income_category,
            "transaction_type": "INCOME",
            "date_from": "2026-02-01",
            "date_to": "2026-02-01",
        },
    )
    assert len(combined.json()) == 1
    assert combined.json()[0]["transaction_type"] == "INCOME"


def test_list_rejects_invalid_date_range_and_filters(client: TestClient) -> None:
    assert client.get(
        TRANSACTIONS_URL,
        params={"date_from": "2026-02-01", "date_to": "2026-01-01"},
    ).status_code == 422
    assert client.get(
        TRANSACTIONS_URL,
        params={"transaction_type": "TRANSFER"},
    ).status_code == 422
    assert client.get(TRANSACTIONS_URL, params={"user_id": 0}).status_code == 422
    assert client.get(TRANSACTIONS_URL, params={"category_id": 0}).status_code == 422


def test_patch_preserves_omitted_fields_and_validates_final_state(
    client: TestClient,
) -> None:
    user_id = _create_user(client)
    expense_category = _create_category(client, "Food", "EXPENSE")
    income_category = _create_category(client, "Salary", "INCOME")
    created = _create_transaction(
        client,
        user_id,
        "EXPENSE",
        expense_category,
        "50.00",
        transaction_date="2026-03-04",
    )
    url = f"{TRANSACTIONS_URL}/{created['transaction_id']}"

    updated = client.patch(url, json={"amount": "75.25"})
    assert updated.status_code == 200
    body = updated.json()
    assert _amount(body) == Decimal("75.25")
    assert body["user_id"] == user_id
    assert body["category_id"] == expense_category
    assert body["transaction_type"] == "EXPENSE"
    assert body["transaction_date"] == "2026-03-04"

    invalid_type_change = client.patch(url, json={"transaction_type": "INCOME"})
    assert invalid_type_change.status_code == 422

    combined_change = client.patch(
        url,
        json={"transaction_type": "INCOME", "category_id": income_category},
    )
    assert combined_change.status_code == 200
    assert combined_change.json()["transaction_type"] == "INCOME"
    assert combined_change.json()["category_id"] == income_category
    assert _amount(combined_change.json()) == Decimal("75.25")

    cleared_category = client.patch(url, json={"category_id": None})
    assert cleared_category.status_code == 200
    assert cleared_category.json()["category_id"] is None
    assert cleared_category.json()["transaction_type"] == "INCOME"


def test_patch_checks_category_for_final_type_and_user_reference(
    client: TestClient,
) -> None:
    user_id = _create_user(client, "patch-first@example.com")
    second_user = _create_user(client, "patch-second@example.com")
    expense_category = _create_category(client, "Food", "EXPENSE")
    income_category = _create_category(client, "Salary", "INCOME")
    created = _create_transaction(
        client, user_id, "EXPENSE", expense_category
    )
    url = f"{TRANSACTIONS_URL}/{created['transaction_id']}"

    assert client.patch(url, json={"category_id": income_category}).status_code == 422
    assert client.patch(url, json={"user_id": 99999}).status_code == 404

    moved = client.patch(url, json={"user_id": second_user})
    assert moved.status_code == 200
    assert moved.json()["user_id"] == second_user


def test_patch_missing_transaction_returns_404(client: TestClient) -> None:
    response = client.patch(
        f"{TRANSACTIONS_URL}/99999",
        json={"description": "Updated"},
    )
    assert response.status_code == 404


@pytest.mark.parametrize("amount", ["-0.01", "0", "1.234", "10000000000.00"])
def test_invalid_amounts_return_422(client: TestClient, amount: str) -> None:
    user_id = _create_user(client)
    response = client.post(
        TRANSACTIONS_URL,
        json={
            "user_id": user_id,
            "amount": amount,
            "transaction_type": "EXPENSE",
            "transaction_date": "2026-01-01",
        },
    )
    assert response.status_code == 422


def test_maximum_amount_fitting_decimal_is_accepted(client: TestClient) -> None:
    user_id = _create_user(client)
    response = client.post(
        TRANSACTIONS_URL,
        json={
            "user_id": user_id,
            "amount": "9999999999.99",
            "transaction_type": "INCOME",
            "transaction_date": "2026-01-01",
        },
    )
    assert response.status_code == 201
    assert _amount(response.json()) == Decimal("9999999999.99")


def test_invalid_transaction_type_returns_422(client: TestClient) -> None:
    user_id = _create_user(client)
    response = client.post(
        TRANSACTIONS_URL,
        json={
            "user_id": user_id,
            "amount": "10.00",
            "transaction_type": "TRANSFER",
            "transaction_date": "2026-01-01",
        },
    )
    assert response.status_code == 422


def test_long_description_and_invalid_date_return_422(client: TestClient) -> None:
    user_id = _create_user(client)
    payload = {
        "user_id": user_id,
        "amount": "10.00",
        "transaction_type": "EXPENSE",
        "transaction_date": "2026-01-01",
        "description": "D" * 256,
    }
    assert client.post(TRANSACTIONS_URL, json=payload).status_code == 422

    payload["description"] = "Valid description"
    payload["transaction_date"] = "2026-02-30"
    assert client.post(TRANSACTIONS_URL, json=payload).status_code == 422


def test_empty_patch_and_client_supplied_transaction_id_return_422(
    client: TestClient,
) -> None:
    user_id = _create_user(client)
    created = _create_transaction(client, user_id)
    url = f"{TRANSACTIONS_URL}/{created['transaction_id']}"

    assert client.patch(url, json={}).status_code == 422
    assert client.post(
        TRANSACTIONS_URL,
        json={
            "transaction_id": 999,
            "user_id": user_id,
            "amount": "1.00",
            "transaction_type": "EXPENSE",
            "transaction_date": "2026-01-01",
        },
    ).status_code == 422
    assert client.patch(url, json={"transaction_id": 999}).status_code == 422


def test_delete_transaction_success_and_missing_transaction(
    client: TestClient,
) -> None:
    assert client.delete(f"{TRANSACTIONS_URL}/99999").status_code == 404

    user_id = _create_user(client)
    created = _create_transaction(client, user_id)
    response = client.delete(f"{TRANSACTIONS_URL}/{created['transaction_id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert (
        client.get(f"{TRANSACTIONS_URL}/{created['transaction_id']}").status_code
        == 404
    )


def test_user_and_category_deletes_are_restricted_by_transaction(
    client: TestClient,
) -> None:
    user_id = _create_user(client)
    category_id = _create_category(client, "Food", "EXPENSE")
    _create_transaction(client, user_id, "EXPENSE", category_id)

    assert client.delete(f"{USERS_URL}/{user_id}").status_code == 409
    assert client.delete(f"{CATEGORIES_URL}/{category_id}").status_code == 409


def test_unexpected_integrity_error_hides_database_details(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = _create_user(client)

    def _raise_unexpected_error() -> None:
        raise IntegrityError(
            "INSERT",
            {},
            Exception("Check constraint 'private_transaction_constraint' failed"),
        )

    monkeypatch.setattr(db_session, "commit", _raise_unexpected_error)
    response = client.post(
        TRANSACTIONS_URL,
        json={
            "user_id": user_id,
            "amount": "10.00",
            "transaction_type": "INCOME",
            "transaction_date": "2026-01-01",
        },
    )

    assert response.status_code == 500
    assert "private_transaction_constraint" not in response.text
    assert "IntegrityError" not in response.text
