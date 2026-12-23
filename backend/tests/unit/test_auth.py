"""Only the owner gets past the API, and the dev token is development-only."""

import re
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from portfolio_intel.api import auth
from portfolio_intel.api.main import app
from portfolio_intel.config import Settings

OWNER = str(uuid4())
STRANGER = str(uuid4())

# Read from the OpenAPI schema so routes added later are covered without editing this file.
ROUTES = sorted(
    (method.upper(), path)
    for path, operations in app.openapi()["paths"].items()
    if path != "/health"
    for method in operations
)


def test_route_list_covers_the_write_routes():
    writes = {path.rstrip("/") for method, path in ROUTES if method != "GET"}
    assert {"/chat", "/holdings", "/transactions"} <= writes


@pytest.fixture
def client(monkeypatch):
    def use(environment="production", app_user_id=OWNER, session_user=None):
        settings = SimpleNamespace(environment=environment, app_user_id=app_user_id)
        monkeypatch.setattr(auth, "get_settings", lambda: settings)

        def get_user(token):
            if session_user is None:
                raise ValueError("bad token")
            return SimpleNamespace(user=SimpleNamespace(id=session_user))

        supabase = SimpleNamespace(auth=SimpleNamespace(get_user=get_user))
        monkeypatch.setattr(auth, "get_supabase", lambda: supabase)
        return TestClient(app)

    return use


def _call(client, method, path, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    url = re.sub(r"\{[^}]+\}", str(uuid4()), path.replace("{ticker}", "AAPL"))
    return client.request(method, url, headers=headers, json={})


@pytest.mark.parametrize("method,path", ROUTES)
def test_every_route_refuses_no_token_and_strangers(client, method, path):
    assert _call(client(), method, path).status_code == 401
    assert _call(client(session_user=STRANGER), method, path, "a-real-session").status_code == 403


def test_dev_token_is_rejected_in_production(client):
    assert _call(client(), "GET", "/profile", "dev").status_code == 401


def test_production_is_the_default_environment(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    assert Settings(_env_file=None).environment == "production"


def test_dev_token_works_only_in_development(client):
    client(environment="development")
    assert str(auth.get_current_user_id("Bearer dev")) == OWNER


def test_owner_session_is_accepted(client):
    client(session_user=OWNER)
    assert str(auth.get_current_user_id("Bearer a-real-session")) == OWNER


def test_nobody_gets_in_when_owner_is_unset(client):
    api = client(app_user_id="", session_user=STRANGER)
    assert _call(api, "GET", "/profile", "a-real-session").status_code == 403
