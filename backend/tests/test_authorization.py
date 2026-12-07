"""Authorization rules for the write endpoints.

Reads are public by design. Writes are admin-only, and these tests pin that:
a missing admin guard on team create and delete once shipped unnoticed, and a
role supplied at registration could once make any caller an admin.
"""

import pytest
from sqlmodel import select

from app.models.team import Team

WRITE_ROUTES_REJECTING_NON_ADMINS = [
    ("post", "/api/teams/", {"team_name": "Should Not Exist"}),
    ("post", "/api/players/", {"player_name": "Should Not Exist"}),
    ("post", "/api/tournaments/", {"tournament_name": "Should Not Exist"}),
]


def _team_names(session):
    return [t.team_name for t in session.exec(select(Team)).all()]


class TestTeamWritesRequireAdmin:
    def test_create_rejects_anonymous_callers(self, client, session):
        response = client.post("/api/teams/", json={"team_name": "Anonymous FC"})

        assert response.status_code == 401
        assert "Anonymous FC" not in _team_names(session)

    def test_create_rejects_a_malformed_token(self, client):
        response = client.post(
            "/api/teams/",
            json={"team_name": "Forged FC"},
            headers={"Authorization": "Bearer not-a-real-token"},
        )

        assert response.status_code == 401

    def test_create_rejects_a_token_for_a_deleted_user(self, client, auth_headers):
        response = client.post(
            "/api/teams/",
            json={"team_name": "Ghost FC"},
            headers=auth_headers("user-that-never-existed"),
        )

        assert response.status_code == 401

    def test_create_rejects_the_analyst_role(self, client, make_user, auth_headers, session):
        make_user(username="analyst", role="analyst")

        response = client.post(
            "/api/teams/",
            json={"team_name": "Analyst FC"},
            headers=auth_headers("analyst"),
        )

        assert response.status_code == 403
        assert "Analyst FC" not in _team_names(session)

    def test_create_rejects_the_public_role(self, client, make_user, auth_headers):
        make_user(username="reader", role="public")

        response = client.post(
            "/api/teams/",
            json={"team_name": "Reader FC"},
            headers=auth_headers("reader"),
        )

        assert response.status_code == 403

    def test_create_rejects_a_disabled_admin(self, client, make_user, auth_headers):
        make_user(username="ex-admin", role="admin", disabled=True)

        response = client.post(
            "/api/teams/",
            json={"team_name": "Disabled FC"},
            headers=auth_headers("ex-admin"),
        )

        assert response.status_code == 400

    def test_create_allows_an_admin(self, client, make_user, auth_headers, session):
        make_user(username="admin", role="admin")

        response = client.post(
            "/api/teams/",
            json={"team_name": "Admin FC"},
            headers=auth_headers("admin"),
        )

        assert response.status_code == 201
        assert response.json()["team_name"] == "Admin FC"
        assert "Admin FC" in _team_names(session)

    def test_update_rejects_the_analyst_role(self, client, make_user, auth_headers, session):
        make_user(username="admin", role="admin")
        make_user(username="analyst", role="analyst")
        team_id = client.post(
            "/api/teams/", json={"team_name": "Original"}, headers=auth_headers("admin")
        ).json()["id"]

        response = client.put(
            f"/api/teams/{team_id}",
            json={"team_name": "Renamed By Analyst"},
            headers=auth_headers("analyst"),
        )

        assert response.status_code == 403
        assert "Original" in _team_names(session)

    def test_delete_rejects_anonymous_callers(self, client, make_user, auth_headers, session):
        make_user(username="admin", role="admin")
        team_id = client.post(
            "/api/teams/", json={"team_name": "Keep Me"}, headers=auth_headers("admin")
        ).json()["id"]

        response = client.delete(f"/api/teams/{team_id}")

        assert response.status_code == 401
        assert "Keep Me" in _team_names(session)

    def test_delete_rejects_the_analyst_role(self, client, make_user, auth_headers, session):
        make_user(username="admin", role="admin")
        make_user(username="analyst", role="analyst")
        team_id = client.post(
            "/api/teams/", json={"team_name": "Keep Me Too"}, headers=auth_headers("admin")
        ).json()["id"]

        response = client.delete(
            f"/api/teams/{team_id}", headers=auth_headers("analyst")
        )

        assert response.status_code == 403
        assert "Keep Me Too" in _team_names(session)

    def test_delete_allows_an_admin(self, client, make_user, auth_headers, session):
        make_user(username="admin", role="admin")
        team_id = client.post(
            "/api/teams/", json={"team_name": "Temporary"}, headers=auth_headers("admin")
        ).json()["id"]

        response = client.delete(
            f"/api/teams/{team_id}", headers=auth_headers("admin")
        )

        assert response.status_code == 204
        assert "Temporary" not in _team_names(session)


class TestReadsStayPublic:
    def test_team_list_needs_no_token(self, client):
        assert client.get("/api/teams/").status_code == 200

    def test_analytics_needs_no_token(self, client):
        assert client.get("/api/analytics/players/leaderboard").status_code in (200, 404)


class TestEveryResourceGuardsItsWrites:
    @pytest.mark.parametrize("method,path,payload", WRITE_ROUTES_REJECTING_NON_ADMINS)
    def test_analysts_cannot_write(self, client, make_user, auth_headers, method, path, payload):
        make_user(username="analyst", role="analyst")

        response = getattr(client, method)(path, json=payload, headers=auth_headers("analyst"))

        assert response.status_code == 403, f"{method.upper()} {path} let an analyst through"

    @pytest.mark.parametrize("method,path,payload", WRITE_ROUTES_REJECTING_NON_ADMINS)
    def test_anonymous_callers_cannot_write(self, client, method, path, payload):
        response = getattr(client, method)(path, json=payload)

        assert response.status_code == 401, f"{method.upper()} {path} let an anonymous caller through"
