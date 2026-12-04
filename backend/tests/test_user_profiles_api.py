"""Tests for nested User Profile CRUD endpoints under ``/api/v1/users/{user_id}/profile``."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

USERS_URL = "/api/v1/users"


def _create_user(
    client: TestClient,
    full_name: str = "Alice Mercer",
    email: str = "alice@example.com",
    password: str = "StrongPass123!",
) -> int:
    res = client.post(
        USERS_URL,
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert res.status_code == 201
    return res.json()["user_id"]


def _profile_url(user_id: int) -> str:
    return f"{USERS_URL}/{user_id}/profile"


def test_create_user_profile_success(client: TestClient) -> None:
    user_id = _create_user(client)
    res = client.post(
        _profile_url(user_id),
        json={"age": 29, "occupation": "  Financial Analyst  "},
    )
    assert res.status_code == 201

    body = res.json()
    assert body["profile_id"] == 1
    assert body["user_id"] == user_id
    assert body["age"] == 29
    assert body["occupation"] == "Financial Analyst"
    assert body["updated_at"] is not None


def test_create_user_profile_nullable_fields_and_blank_occupation_to_null(
    client: TestClient,
) -> None:
    user_id_1 = _create_user(client, email="u1@example.com")
    res_empty = client.post(_profile_url(user_id_1), json={})
    assert res_empty.status_code == 201
    assert res_empty.json()["age"] is None
    assert res_empty.json()["occupation"] is None

    user_id_2 = _create_user(client, email="u2@example.com")
    res_blank = client.post(
        _profile_url(user_id_2),
        json={"age": 35, "occupation": "   "},
    )
    assert res_blank.status_code == 201
    assert res_blank.json()["age"] == 35
    assert res_blank.json()["occupation"] is None


@pytest.mark.parametrize("valid_age", [13, 120])
def test_create_user_profile_age_boundaries_valid(
    client: TestClient, valid_age: int
) -> None:
    user_id = _create_user(client)
    res = client.post(_profile_url(user_id), json={"age": valid_age})
    assert res.status_code == 201
    assert res.json()["age"] == valid_age


@pytest.mark.parametrize("invalid_age", [12, 121, 0, -5, "twenty"])
def test_create_user_profile_invalid_age_returns_422(
    client: TestClient, invalid_age: object
) -> None:
    user_id = _create_user(client)
    res = client.post(_profile_url(user_id), json={"age": invalid_age})
    assert res.status_code == 422


def test_create_user_profile_occupation_too_long_returns_422(
    client: TestClient,
) -> None:
    user_id = _create_user(client)
    res = client.post(_profile_url(user_id), json={"occupation": "X" * 101})
    assert res.status_code == 422


def test_create_user_profile_missing_user_returns_404(client: TestClient) -> None:
    res = client.post(_profile_url(99999), json={"age": 30, "occupation": "Engineer"})
    assert res.status_code == 404


def test_create_duplicate_user_profile_returns_409(client: TestClient) -> None:
    user_id = _create_user(client)
    first = client.post(_profile_url(user_id), json={"age": 25})
    assert first.status_code == 201

    duplicate = client.post(_profile_url(user_id), json={"age": 26})
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["detail"].lower()


def test_unexpected_fields_rejected_with_422(client: TestClient) -> None:
    user_id = _create_user(client)
    res_create = client.post(
        _profile_url(user_id),
        json={"age": 28, "user_id": 999},
    )
    assert res_create.status_code == 422
    assert any(err["type"] == "extra_forbidden" for err in res_create.json()["detail"])

    assert client.post(_profile_url(user_id), json={"age": 28}).status_code == 201
    res_patch = client.patch(
        _profile_url(user_id),
        json={"age": 29, "profile_id": 999},
    )
    assert res_patch.status_code == 422
    assert any(err["type"] == "extra_forbidden" for err in res_patch.json()["detail"])


def test_get_user_profile_success_and_404s(client: TestClient) -> None:
    missing_user_res = client.get(_profile_url(99999))
    assert missing_user_res.status_code == 404

    user_id = _create_user(client)
    missing_profile_res = client.get(_profile_url(user_id))
    assert missing_profile_res.status_code == 404

    client.post(
        _profile_url(user_id),
        json={"age": 41, "occupation": "Product Manager"},
    )
    ok_res = client.get(_profile_url(user_id))
    assert ok_res.status_code == 200
    assert ok_res.json()["user_id"] == user_id
    assert ok_res.json()["age"] == 41
    assert ok_res.json()["occupation"] == "Product Manager"


def test_patch_user_profile_partial_updates_and_clearing(client: TestClient) -> None:
    user_id = _create_user(client)
    client.post(
        _profile_url(user_id),
        json={"age": 30, "occupation": "Analyst"},
    )

    res_age = client.patch(_profile_url(user_id), json={"age": 31})
    assert res_age.status_code == 200
    assert res_age.json()["age"] == 31
    assert res_age.json()["occupation"] == "Analyst"

    res_occ = client.patch(
        _profile_url(user_id), json={"occupation": "  Senior Analyst  "}
    )
    assert res_occ.status_code == 200
    assert res_occ.json()["age"] == 31
    assert res_occ.json()["occupation"] == "Senior Analyst"

    res_clear_occ = client.patch(_profile_url(user_id), json={"occupation": "   "})
    assert res_clear_occ.status_code == 200
    assert res_clear_occ.json()["occupation"] is None

    res_clear_age = client.patch(_profile_url(user_id), json={"age": None})
    assert res_clear_age.status_code == 200
    assert res_clear_age.json()["age"] is None


def test_patch_user_profile_empty_body_and_404s(client: TestClient) -> None:
    user_id = _create_user(client)
    assert client.patch(_profile_url(user_id), json={"age": 25}).status_code == 404
    assert client.patch(_profile_url(99999), json={"age": 25}).status_code == 404

    client.post(_profile_url(user_id), json={"age": 25})
    empty_patch = client.patch(_profile_url(user_id), json={})
    assert empty_patch.status_code == 422


def test_delete_user_profile_and_fk_interaction_with_user(client: TestClient) -> None:
    user_id = _create_user(client)
    assert client.delete(_profile_url(99999)).status_code == 404
    assert client.delete(_profile_url(user_id)).status_code == 404

    client.post(_profile_url(user_id), json={"age": 33, "occupation": "Architect"})

    # Deleting parent user while profile exists is blocked by FK constraint -> 409
    assert client.delete(f"{USERS_URL}/{user_id}").status_code == 409

    del_profile = client.delete(_profile_url(user_id))
    assert del_profile.status_code == 204
    assert del_profile.content == b""

    assert client.get(_profile_url(user_id)).status_code == 404
    assert client.delete(f"{USERS_URL}/{user_id}").status_code == 204


def test_race_condition_duplicate_profile_integrity_error_returns_409_and_rollbacks(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id = _create_user(client)

    class _FakeDuplicateProfileError(Exception):
        args = (1062, "Duplicate entry '1' for key 'user_profiles.user_id'")

        def __str__(self) -> str:
            return self.args[1]

    rollback_called = False
    original_rollback = db_session.rollback

    def _spy_rollback() -> None:
        nonlocal rollback_called
        rollback_called = True
        original_rollback()

    def _raise_dup_integrity_error() -> None:
        raise IntegrityError("INSERT", {}, _FakeDuplicateProfileError())

    monkeypatch.setattr(db_session, "rollback", _spy_rollback)
    monkeypatch.setattr(db_session, "commit", _raise_dup_integrity_error)

    res = client.post(_profile_url(user_id), json={"age": 27})
    assert res.status_code == 409
    assert rollback_called is True
    assert "duplicate entry" not in res.json()["detail"].lower()


def test_unrelated_profile_integrity_error_returns_500_and_hides_raw_error(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id = _create_user(client)

    class _FakeOtherError(Exception):
        args = (3819, "Check constraint 'secret_check' is violated.")

        def __str__(self) -> str:
            return self.args[1]

    rollback_called = False
    original_rollback = db_session.rollback

    def _spy_rollback() -> None:
        nonlocal rollback_called
        rollback_called = True
        original_rollback()

    def _raise_other_integrity_error() -> None:
        raise IntegrityError("INSERT", {}, _FakeOtherError())

    monkeypatch.setattr(db_session, "rollback", _spy_rollback)
    monkeypatch.setattr(db_session, "commit", _raise_other_integrity_error)

    res = client.post(_profile_url(user_id), json={"age": 27})
    assert res.status_code == 500
    assert rollback_called is True
    detail = res.json()["detail"].lower()
    assert "already exists" not in detail
    assert "3819" not in detail
    assert "secret_check" not in detail
