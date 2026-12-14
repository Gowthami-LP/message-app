"""Integration tests for the FastAPI authentication endpoints."""

from fastapi.testclient import TestClient


def signup_payload():
    """Return valid signup information."""
    return {
        "username": "gowthami",
        "password": "StrongPassword123!",
        "name": "Gowthami",
        "city": "Bengaluru",
        "country": "India",
    }


def test_username_available(test_client: TestClient):
    """Check whether a new username is available and cached in Redis."""
    first_response = test_client.get(
        "/api/available",
        params={"username": "gowthami"},
    )

    assert first_response.status_code == 200
    assert first_response.json() == {"available": True, "cache": "miss"}

    second_response = test_client.get(
        "/api/available",
        params={"username": "gowthami"},
    )

    assert second_response.status_code == 200
    assert second_response.json() == {"available": True, "cache": "hit"}


def test_signup_invalidates_username_cache(test_client: TestClient):
    """Invalidate cached username availability after signup."""
    before_signup = test_client.get(
        "/api/available",
        params={"username": "gowthami"},
    )
    assert before_signup.status_code == 200
    assert before_signup.json() == {"available": True, "cache": "miss"}

    signup_response = test_client.post(
        "/api/signup",
        json=signup_payload(),
        headers={"X-App": "chat"},
    )
    assert signup_response.status_code == 201

    after_signup = test_client.get(
        "/api/available",
        params={"username": "gowthami"},
    )
    assert after_signup.status_code == 200
    assert after_signup.json() == {"available": False, "cache": "miss"}


def test_signup_success(test_client: TestClient):
    """Register a new user successfully."""
    response = test_client.post(
        "/api/signup",
        json=signup_payload(),
        headers={"X-App": "chat"},
    )

    assert response.status_code == 201
    assert response.json() == {"username": "gowthami"}


def test_duplicate_signup(test_client: TestClient):
    """Prevent registering the same username twice."""
    payload = signup_payload()

    first_response = test_client.post(
        "/api/signup",
        json=payload,
        headers={"X-App": "chat"},
    )

    second_response = test_client.post(
        "/api/signup",
        json=payload,
        headers={"X-App": "chat"},
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_signup_requires_app_header(test_client: TestClient):
    """Reject signup requests without the required application header."""
    response = test_client.post(
        "/api/signup",
        json=signup_payload(),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Missing X-App header."


def test_signup_rejects_short_password(test_client: TestClient):
    """Reject passwords that do not meet the minimum length."""
    payload = signup_payload()
    payload["password"] = "short"

    response = test_client.post(
        "/api/signup",
        json=payload,
        headers={"X-App": "chat"},
    )

    assert response.status_code == 422


def test_signin_success_and_session_cookie(test_client: TestClient):
    """Authenticate a user and verify the session cookie."""
    test_client.post(
        "/api/signup",
        json=signup_payload(),
        headers={"X-App": "chat"},
    )

    response = test_client.post(
        "/api/signin",
        json={
            "username": "gowthami",
            "password": "StrongPassword123!",
        },
        headers={"X-App": "chat"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "name": "Gowthami",
        "username": "gowthami",
    }

    assert "chat_session" in response.cookies
    assert "httponly" in response.headers["set-cookie"].lower()


def test_signin_rejects_wrong_password(test_client: TestClient):
    """Reject signin attempts with an incorrect password."""
    test_client.post(
        "/api/signup",
        json=signup_payload(),
        headers={"X-App": "chat"},
    )

    response = test_client.post(
        "/api/signin",
        json={
            "username": "gowthami",
            "password": "WrongPassword123!",
        },
        headers={"X-App": "chat"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password."


def test_current_user_requires_signin(test_client: TestClient):
    """Prevent unauthenticated users from accessing their profile."""
    response = test_client.get("/api/me")

    assert response.status_code == 401


def test_current_user_after_signin(test_client: TestClient):
    """Return the current user's information after signin."""
    test_client.post(
        "/api/signup",
        json=signup_payload(),
        headers={"X-App": "chat"},
    )

    test_client.post(
        "/api/signin",
        json={
            "username": "gowthami",
            "password": "StrongPassword123!",
        },
        headers={"X-App": "chat"},
    )

    response = test_client.get("/api/me")

    assert response.status_code == 200
    assert response.json() == {
        "username": "gowthami",
        "name": "Gowthami",
    }


def test_logout_and_reject_old_session(test_client: TestClient):
    """Invalidate the session after logout."""
    test_client.post(
        "/api/signup",
        json=signup_payload(),
        headers={"X-App": "chat"},
    )

    test_client.post(
        "/api/signin",
        json={
            "username": "gowthami",
            "password": "StrongPassword123!",
        },
        headers={"X-App": "chat"},
    )

    logout_response = test_client.post(
        "/api/logout",
        headers={"X-App": "chat"},
    )

    assert logout_response.status_code == 200
    assert logout_response.json() == {"signed_out": True}

    me_response = test_client.get("/api/me")

    assert me_response.status_code == 401
