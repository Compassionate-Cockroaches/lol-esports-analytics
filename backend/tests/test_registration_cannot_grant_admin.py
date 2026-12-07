"""Registration must never hand out privileges.

Registration is open, so whatever role it assigns is a role an anonymous
caller can obtain. It therefore always creates a public account: admin
accounts are seeded directly in the database.
"""

from sqlmodel import select

from app.models.user import User

REGISTRATION = "/api/auth/register"


def _role_of(session, username):
    return session.exec(select(User).where(User.username == username)).first().role


def test_registration_creates_a_public_account(client, session):
    response = client.post(
        REGISTRATION,
        json={"username": "newcomer", "email": "newcomer@example.com", "password": "correct-horse"},
    )

    assert response.status_code == 201
    assert response.json()["role"] == "public"
    assert _role_of(session, "newcomer") == "public"


def test_registration_ignores_a_requested_admin_role(client, session):
    response = client.post(
        REGISTRATION,
        json={
            "username": "climber",
            "email": "climber@example.com",
            "password": "correct-horse",
            "role": "admin",
        },
    )

    assert response.status_code == 201
    assert response.json()["role"] == "public"
    assert _role_of(session, "climber") == "public"


def test_a_self_registered_account_cannot_write(client):
    client.post(
        REGISTRATION,
        json={
            "username": "climber",
            "email": "climber@example.com",
            "password": "correct-horse",
            "role": "admin",
        },
    )
    token = client.post(
        "/api/auth/login",
        data={"username": "climber", "password": "correct-horse"},
    ).json()["access_token"]

    response = client.post(
        "/api/teams/",
        json={"team_name": "Escalated FC"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


def test_login_rejects_a_wrong_password(client, make_user):
    make_user(username="admin", role="admin", password="correct-horse")

    response = client.post(
        "/api/auth/login", data={"username": "admin", "password": "wrong-horse"}
    )

    assert response.status_code == 401


def test_login_rejects_a_disabled_account(client, make_user):
    make_user(username="ex-admin", role="admin", disabled=True, password="correct-horse")

    response = client.post(
        "/api/auth/login", data={"username": "ex-admin", "password": "correct-horse"}
    )

    assert response.status_code == 400


def test_login_returns_a_token_that_works_on_admin_routes(client, make_user):
    make_user(username="admin", role="admin", password="correct-horse")

    token = client.post(
        "/api/auth/login", data={"username": "admin", "password": "correct-horse"}
    ).json()["access_token"]

    response = client.post(
        "/api/teams/",
        json={"team_name": "Real Admin FC"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 201
