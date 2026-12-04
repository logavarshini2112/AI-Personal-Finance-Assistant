"""Tests for nested Financial Profile CRUD endpoints."""

from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

USERS_URL = "/api/v1/users"


def _create_user(
    client: TestClient,
    email: str = "alice@example.com",
) -> int:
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


def _financial_profile_url(user_id: int) -> str:
    return f"{USERS_URL}/{user_id}/financial-profile"


def _amount(body: dict, key: str) -> Decimal:
    return Decimal(str(body[key]))


def test_create_financial_profile_success(client: TestClient) -> None:
    user_id = _create_user(client)
    response = client.post(
        _financial_profile_url(user_id),
        json={
            "monthly_income": "12500.75",
            "monthly_expenses": "3200.20",
            "currency": "USD",
            "financial_goal": "  Build an emergency fund  ",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["financial_id"] == 1
    assert body["user_id"] == user_id
    assert _amount(body, "monthly_income") == Decimal("12500.75")
    assert _amount(body, "monthly_expenses") == Decimal("3200.20")
    assert body["currency"] == "USD"
    assert body["financial_goal"] == "Build an emergency fund"


def test_create_financial_profile_uses_schema_defaults(client: TestClient) -> None:
    user_id = _create_user(client)
    response = client.post(_financial_profile_url(user_id), json={})

    assert response.status_code == 201
    body = response.json()
    assert _amount(body, "monthly_income") == Decimal("0.00")
    assert _amount(body, "monthly_expenses") == Decimal("0.00")
    assert body["currency"] == "INR"
    assert body["financial_goal"] is None


def test_get_financial_profile_and_missing_resources(client: TestClient) -> None:
    assert client.get(_financial_profile_url(99999)).status_code == 404

    user_id = _create_user(client)
    assert client.get(_financial_profile_url(user_id)).status_code == 404
    client.post(
        _financial_profile_url(user_id),
        json={"monthly_income": "700.25", "financial_goal": "Save"},
    )

    response = client.get(_financial_profile_url(user_id))
    assert response.status_code == 200
    assert response.json()["user_id"] == user_id
    assert _amount(response.json(), "monthly_income") == Decimal("700.25")
    assert response.json()["financial_goal"] == "Save"


def test_create_financial_profile_missing_user_returns_404(
    client: TestClient,
) -> None:
    response = client.post(_financial_profile_url(99999), json={})
    assert response.status_code == 404


def test_duplicate_financial_profile_returns_409(client: TestClient) -> None:
    user_id = _create_user(client)
    url = _financial_profile_url(user_id)
    assert client.post(url, json={}).status_code == 201

    duplicate = client.post(url, json={})
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"].lower()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("monthly_income", "-0.01"),
        ("monthly_expenses", "-1.00"),
    ],
)
def test_negative_amounts_are_rejected(
    client: TestClient, field: str, value: str
) -> None:
    user_id = _create_user(client)
    response = client.post(_financial_profile_url(user_id), json={field: value})
    assert response.status_code == 422


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("monthly_income", "1.234"),
        ("monthly_expenses", "1.234"),
        ("monthly_income", "10000000000.00"),
        ("monthly_expenses", "10000000000.00"),
    ],
)
def test_amount_precision_and_scale_are_enforced(
    client: TestClient, field: str, value: str
) -> None:
    user_id = _create_user(client)
    response = client.post(_financial_profile_url(user_id), json={field: value})
    assert response.status_code == 422


def test_decimal_maximum_value_is_accepted(client: TestClient) -> None:
    user_id = _create_user(client)
    response = client.post(
        _financial_profile_url(user_id),
        json={"monthly_income": "9999999999.99"},
    )
    assert response.status_code == 201
    assert _amount(response.json(), "monthly_income") == Decimal("9999999999.99")


def test_currency_longer_than_ten_characters_is_rejected(client: TestClient) -> None:
    user_id = _create_user(client)
    response = client.post(
        _financial_profile_url(user_id),
        json={"currency": "ABCDEFGHIJK"},
    )
    assert response.status_code == 422


def test_financial_goal_longer_than_255_characters_is_rejected(
    client: TestClient,
) -> None:
    user_id = _create_user(client)
    response = client.post(
        _financial_profile_url(user_id),
        json={"financial_goal": "G" * 256},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("goal", [None, "   \t  "])
def test_null_and_whitespace_financial_goal_are_stored_as_null(
    client: TestClient, goal: str | None
) -> None:
    user_id = _create_user(client)
    response = client.post(
        _financial_profile_url(user_id),
        json={"financial_goal": goal},
    )
    assert response.status_code == 201
    assert response.json()["financial_goal"] is None


def test_patch_updates_only_supplied_fields_and_clears_goal(
    client: TestClient,
) -> None:
    user_id = _create_user(client)
    url = _financial_profile_url(user_id)
    created = client.post(
        url,
        json={
            "monthly_income": "5000.00",
            "monthly_expenses": "1800.00",
            "currency": "INR",
            "financial_goal": "Save for travel",
        },
    )
    assert created.status_code == 201

    updated = client.patch(url, json={"monthly_income": "5200.50"})
    assert updated.status_code == 200
    body = updated.json()
    assert _amount(body, "monthly_income") == Decimal("5200.50")
    assert _amount(body, "monthly_expenses") == Decimal("1800.00")
    assert body["currency"] == "INR"
    assert body["financial_goal"] == "Save for travel"

    cleared = client.patch(url, json={"financial_goal": None})
    assert cleared.status_code == 200
    assert cleared.json()["financial_goal"] is None
    assert _amount(cleared.json(), "monthly_income") == Decimal("5200.50")


def test_patch_rejects_empty_body_and_null_non_nullable_fields(
    client: TestClient,
) -> None:
    user_id = _create_user(client)
    url = _financial_profile_url(user_id)
    assert client.post(url, json={}).status_code == 201

    assert client.patch(url, json={}).status_code == 422
    assert client.patch(url, json={"monthly_income": None}).status_code == 422
    assert client.patch(url, json={"monthly_expenses": None}).status_code == 422
    assert client.patch(url, json={"currency": None}).status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"financial_id": 123},
        {"user_id": 999},
    ],
)
def test_create_rejects_client_managed_ids(
    client: TestClient, payload: dict[str, int]
) -> None:
    user_id = _create_user(client)
    response = client.post(_financial_profile_url(user_id), json=payload)
    assert response.status_code == 422


@pytest.mark.parametrize("field", ["financial_id", "user_id"])
def test_patch_rejects_client_managed_ids(client: TestClient, field: str) -> None:
    user_id = _create_user(client)
    url = _financial_profile_url(user_id)
    assert client.post(url, json={}).status_code == 201

    response = client.patch(url, json={field: 999})
    assert response.status_code == 422


def test_delete_financial_profile_and_missing_resources(
    client: TestClient,
) -> None:
    assert client.delete(_financial_profile_url(99999)).status_code == 404

    user_id = _create_user(client)
    url = _financial_profile_url(user_id)
    assert client.delete(url).status_code == 404
    assert client.post(url, json={}).status_code == 201

    deleted = client.delete(url)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get(url).status_code == 404


def test_duplicate_integrity_error_returns_409_and_rolls_back(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = _create_user(client)

    class _FakeDuplicateError(Exception):
        args = (1062, "Duplicate entry '1' for key 'financial_profiles.user_id'")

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
    response = client.post(_financial_profile_url(user_id), json={})

    assert response.status_code == 409
    assert rollback_called is True
    assert "duplicate entry" not in response.json()["detail"].lower()


def test_foreign_key_integrity_error_returns_user_not_found(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = _create_user(client)

    def _raise_foreign_key_error() -> None:
        raise IntegrityError("INSERT", {}, Exception("FOREIGN KEY constraint failed"))

    monkeypatch.setattr(db_session, "commit", _raise_foreign_key_error)
    response = client.post(_financial_profile_url(user_id), json={})

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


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
            Exception("Check constraint 'private_constraint' failed"),
        )

    monkeypatch.setattr(db_session, "commit", _raise_unexpected_error)
    response = client.post(_financial_profile_url(user_id), json={})

    assert response.status_code == 500
    assert "private_constraint" not in response.text
    assert "IntegrityError" not in response.text
