"""Tests for User Management CRUD endpoints under ``/api/v1/users``."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.db.models.user import User

USERS_URL = "/api/v1/users"


def _create_sample_user(
    client: TestClient,
    full_name: str = "Alice Mercer",
    email: str = "Alice@Example.com",
    password: str = "StrongPass123!",
):
    return client.post(
        USERS_URL,
        json={"full_name": full_name, "email": email, "password": password},
    )


def test_create_user_hashes_password_and_hides_hash(
    client: TestClient, db_session: Session
) -> None:
    response = _create_sample_user(client)
    assert response.status_code == 201

    body = response.json()
    assert body["user_id"] == 1
    assert body["full_name"] == "Alice Mercer"
    assert body["email"] == "alice@example.com"
    assert body["created_at"] is not None
    assert "password" not in body
    assert "password_hash" not in body

    stored_user = db_session.get(User, body["user_id"])
    assert stored_user is not None
    assert stored_user.password_hash != "StrongPass123!"
    assert stored_user.password_hash.startswith("$argon2id$")
    assert verify_password("StrongPass123!", stored_user.password_hash)


def test_create_user_duplicate_email_returns_409(client: TestClient) -> None:
    first = _create_sample_user(client, email="user@example.com")
    assert first.status_code == 201

    duplicate = _create_sample_user(client, full_name="Other", email="USER@example.com")
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"].lower()


@pytest.mark.parametrize(
    "payload",
    [
        {"full_name": "   ", "email": "a@example.com", "password": "StrongPass123!"},
        {"full_name": "Alice", "email": "not-an-email", "password": "StrongPass123!"},
        {"full_name": "Alice", "email": "a@example.com", "password": "short"},
    ],
)
def test_create_user_validation_errors(client: TestClient, payload: dict) -> None:
    response = client.post(USERS_URL, json=payload)
    assert response.status_code == 422


def test_list_users_and_pagination(client: TestClient) -> None:
    _create_sample_user(client, full_name="User One", email="u1@example.com")
    _create_sample_user(client, full_name="User Two", email="u2@example.com")
    _create_sample_user(client, full_name="User Three", email="u3@example.com")

    all_res = client.get(USERS_URL)
    assert all_res.status_code == 200
    items = all_res.json()
    assert len(items) == 3
    assert [u["email"] for u in items] == [
        "u1@example.com",
        "u2@example.com",
        "u3@example.com",
    ]
    assert all("password_hash" not in u for u in items)

    page_res = client.get(USERS_URL, params={"skip": 1, "limit": 1})
    assert page_res.status_code == 200
    assert len(page_res.json()) == 1
    assert page_res.json()[0]["email"] == "u2@example.com"


def test_get_user_by_id_and_not_found(client: TestClient) -> None:
    created = _create_sample_user(client).json()
    user_id = created["user_id"]

    ok_res = client.get(f"{USERS_URL}/{user_id}")
    assert ok_res.status_code == 200
    assert ok_res.json()["email"] == "alice@example.com"
    assert "password_hash" not in ok_res.json()

    missing_res = client.get(f"{USERS_URL}/99999")
    assert missing_res.status_code == 404


def test_patch_user_partial_updates(client: TestClient, db_session: Session) -> None:
    created = _create_sample_user(client).json()
    user_id = created["user_id"]

    res_name = client.patch(
        f"{USERS_URL}/{user_id}", json={"full_name": "  Alice Updated  "}
    )
    assert res_name.status_code == 200
    assert res_name.json()["full_name"] == "Alice Updated"
    assert res_name.json()["email"] == "alice@example.com"

    res_email = client.patch(
        f"{USERS_URL}/{user_id}", json={"email": "Alice.New@Example.com"}
    )
    assert res_email.status_code == 200
    assert res_email.json()["email"] == "alice.new@example.com"

    res_pw = client.patch(
        f"{USERS_URL}/{user_id}", json={"password": "NewStrongPassword99!"}
    )
    assert res_pw.status_code == 200
    assert "password_hash" not in res_pw.json()

    db_session.expire_all()
    stored_user = db_session.get(User, user_id)
    assert stored_user is not None
    assert verify_password("NewStrongPassword99!", stored_user.password_hash)
    assert not verify_password("StrongPass123!", stored_user.password_hash)


def test_patch_user_duplicate_email_returns_409(client: TestClient) -> None:
    _create_sample_user(client, full_name="User 1", email="one@example.com")
    user_two = _create_sample_user(
        client, full_name="User 2", email="two@example.com"
    ).json()

    res = client.patch(
        f"{USERS_URL}/{user_two['user_id']}", json={"email": "ONE@example.com"}
    )
    assert res.status_code == 409


@pytest.mark.parametrize("payload", [{}, {"full_name": None}, {"email": None}])
def test_patch_user_invalid_empty_or_null_returns_422(
    client: TestClient, payload: dict
) -> None:
    created = _create_sample_user(client).json()
    res = client.patch(f"{USERS_URL}/{created['user_id']}", json=payload)
    assert res.status_code == 422


def test_patch_missing_user_returns_404(client: TestClient) -> None:
    res = client.patch(f"{USERS_URL}/99999", json={"full_name": "Ghost"})
    assert res.status_code == 404


def test_delete_user_success_and_404(client: TestClient) -> None:
    created = _create_sample_user(client).json()
    user_id = created["user_id"]

    del_res = client.delete(f"{USERS_URL}/{user_id}")
    assert del_res.status_code == 204
    assert del_res.content == b""

    get_res = client.get(f"{USERS_URL}/{user_id}")
    assert get_res.status_code == 404

    del_missing = client.delete(f"{USERS_URL}/{user_id}")
    assert del_missing.status_code == 404


def test_delete_user_fk_conflict_returns_409(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    created = _create_sample_user(client).json()
    user_id = created["user_id"]

    def _raise_fk_integrity_error() -> None:
        raise IntegrityError("DELETE", {}, Exception("FOREIGN KEY constraint failed"))

    monkeypatch.setattr(db_session, "commit", _raise_fk_integrity_error)
    res = client.delete(f"{USERS_URL}/{user_id}")
    assert res.status_code == 409


def test_422_redacts_rejected_password_on_create_and_patch(client: TestClient) -> None:
    bad_pw = "shortpw"
    res_create = _create_sample_user(client, password=bad_pw)
    assert res_create.status_code == 422
    assert bad_pw not in res_create.text
    errors = res_create.json()["detail"]
    assert len(errors) == 1
    assert errors[0]["loc"] == ["body", "password"]
    assert errors[0]["input"] == "[REDACTED]"
    assert "msg" in errors[0]

    created = _create_sample_user(client).json()
    blank_pw = "        "
    res_patch = client.patch(
        f"{USERS_URL}/{created['user_id']}", json={"password": blank_pw}
    )
    assert res_patch.status_code == 422
    assert blank_pw not in res_patch.text
    patch_errors = res_patch.json()["detail"]
    assert patch_errors[0]["loc"] == ["body", "password"]
    assert patch_errors[0]["input"] == "[REDACTED]"


def test_unexpected_fields_rejected_with_422(client: TestClient) -> None:
    res_create = client.post(
        USERS_URL,
        json={
            "full_name": "Alice Mercer",
            "email": "alice@example.com",
            "password": "StrongPass123!",
            "is_admin": True,
        },
    )
    assert res_create.status_code == 422
    assert any(err["type"] == "extra_forbidden" for err in res_create.json()["detail"])

    created = _create_sample_user(client).json()
    res_patch = client.patch(
        f"{USERS_URL}/{created['user_id']}",
        json={"full_name": "Alice Updated", "role": "superuser"},
    )
    assert res_patch.status_code == 422
    assert any(err["type"] == "extra_forbidden" for err in res_patch.json()["detail"])


def test_whitespace_normalization_and_unmodified_password(
    client: TestClient, db_session: Session
) -> None:
    raw_password = "  Pass Word 123!  "
    padded_hundred_name = f"  {'A' * 100}  "
    res = client.post(
        USERS_URL,
        json={
            "full_name": padded_hundred_name,
            "email": "  Alice.Normalized@Example.COM  ",
            "password": raw_password,
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["full_name"] == "A" * 100
    assert body["email"] == "alice.normalized@example.com"

    stored_user = db_session.get(User, body["user_id"])
    assert stored_user is not None
    assert verify_password(raw_password, stored_user.password_hash)
    assert not verify_password(raw_password.strip(), stored_user.password_hash)

    res_patch = client.patch(
        f"{USERS_URL}/{body['user_id']}",
        json={"full_name": "  Trimmed Name  ", "email": "  New.Email@Example.COM  "},
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["full_name"] == "Trimmed Name"
    assert res_patch.json()["email"] == "new.email@example.com"


def test_race_condition_duplicate_email_integrity_error_returns_409_and_rollbacks(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _FakeDuplicateEmailError(Exception):
        args = (1062, "Duplicate entry 'race@example.com' for key 'users.email'")

        def __str__(self) -> str:
            return self.args[1]

    rollback_called = False
    original_rollback = db_session.rollback

    def _spy_rollback() -> None:
        nonlocal rollback_called
        rollback_called = True
        original_rollback()

    def _raise_dup_integrity_error() -> None:
        raise IntegrityError("INSERT", {}, _FakeDuplicateEmailError())

    monkeypatch.setattr(db_session, "rollback", _spy_rollback)
    monkeypatch.setattr(db_session, "commit", _raise_dup_integrity_error)

    res = _create_sample_user(client, email="race@example.com")
    assert res.status_code == 409
    assert rollback_called is True
    assert "duplicate entry" not in res.json()["detail"].lower()


def test_unrelated_integrity_error_does_not_return_409_and_hides_raw_error(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _FakeNotNullError(Exception):
        args = (1048, "Column 'full_name' cannot be null in secret_table")

        def __str__(self) -> str:
            return self.args[1]

    rollback_called = False
    original_rollback = db_session.rollback

    def _spy_rollback() -> None:
        nonlocal rollback_called
        rollback_called = True
        original_rollback()

    def _raise_other_integrity_error() -> None:
        raise IntegrityError("INSERT", {}, _FakeNotNullError())

    monkeypatch.setattr(db_session, "rollback", _spy_rollback)
    monkeypatch.setattr(db_session, "commit", _raise_other_integrity_error)

    res = _create_sample_user(client, email="unrelated@example.com")
    assert res.status_code == 500
    assert rollback_called is True
    detail = res.json()["detail"].lower()
    assert "already exists" not in detail
    assert "1048" not in detail
    assert "secret_table" not in detail
