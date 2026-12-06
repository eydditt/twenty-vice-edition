
import json
import os
import ssl
import stat
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import report
from backend import local_settings
from backend.installed import LocalSetup, create_installed_app
from backend.models import PasswordReset
from meter import Meter
from twenty import llm
from twenty.games import Store


ORIGIN = "http://127.0.0.1:18451"
KEY = {"key": "offline-placeholder", "model": "gpt-6-luna"}


@pytest.fixture
def standalone(tmp_path, sqlite_settings, monkeypatch):
    for name in local_settings.SETTING_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(local_settings, "installed_values", None)
    monkeypatch.setattr("twenty.setting.load_dotenv", lambda *a, **k: pytest.fail("Developer dotenv discovered"))
    monkeypatch.setattr("backend.auth_config.dotenv_values", lambda *a, **k: pytest.fail("Developer backend dotenv discovered"))
    assets = tmp_path / "ui"
    assets.mkdir()
    (assets / "index.html").write_text("<main>Bundled game</main>", encoding="utf-8")
    (assets / "static.js").write_text("void 0", encoding="utf-8")
    setup = LocalSetup(tmp_path / "settings", ORIGIN)
    app = create_installed_app(setup, assets, sqlite_settings)
    with TestClient(app, base_url=ORIGIN, client=("127.0.0.1", 12345)) as client:
        yield client, setup, app, assets
    llm.reload_client()


def call(client, setup, action, body, **headers):
    return client.post(f"/api/setup/{action}", json=body, headers={
        "Origin": ORIGIN, "X-Setup-Token": setup.token, **headers,
    })


def mock_provider(monkeypatch):
    requests = []

    def send(transport, request):
        body = json.loads(request.content)
        requests.append((str(request.url), body))
        if request.headers["authorization"] == "Bearer offline-wrong":
            return httpx.Response(401, json={"error": {"message": "Simulated secret provider detail"}})
        if request.headers["authorization"] == "Bearer offline-quota":
            return httpx.Response(429, json={"error": {"code": "insufficient_quota", "message": "Simulated secret provider detail"}})
        hint = "Give a hint." == body["messages"][-1]["content"]
        content = '{"hint":"It can use tools."}' if hint else '{"answer":"yes"}'
        return httpx.Response(200, json={
            "id": "chatcmpl-unit", "object": "chat.completion", "created": 1, "model": "gpt-6-luna",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 80, "completion_tokens": 10, "total_tokens": 90},
        })

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", send)
    return requests


def test_static_paths_and_setup_authorization(standalone):
    client, setup, app, _ = standalone
    assert "Bundled game" in client.get("/campaign/progress").text
    assert "Bundled game" in client.get("/reset-password").text
    assert client.get("/static.js").status_code == 200
    for name in ("/docs", "/api", "/api/missing", "/api/meta", "/_nuxt/not.js"):
        assert client.get(name).status_code == 404
    assert client.get("/api/health/db").status_code == 200
    assert client.get("/api/auth/me").status_code == 428
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 403
    assert call(client, setup, "details", {}, Origin="http://evil.example").status_code == 403
    assert call(client, setup, "details", {}, **{"X-Setup-Token": "invalid"}).status_code == 403
    assert client.post("/api/setup/details", json={}, headers={"X-Setup-Token": setup.token}).status_code == 403
    with TestClient(app, base_url=ORIGIN, client=("192.0.2.7", 12345)) as remote:
        assert remote.get("/api/setup/status").status_code == 403


def test_key_validation_exact_pair_and_settings_protection(standalone, monkeypatch, tmp_path):
    client, setup, _, _ = standalone
    requests = mock_provider(monkeypatch)
    monkeypatch.setenv("SSLKEYLOGFILE", str(tmp_path / "uncreated" / "tls.log"))
    trust_calls = []
    load_default_certs = ssl.SSLContext.load_default_certs

    def track_system_trust(context, purpose):
        trust_calls.append(purpose)
        load_default_certs(context, purpose)

    monkeypatch.setattr(ssl.SSLContext, "load_default_certs", track_system_trust)
    assert not client.get("/api/setup/status").json()["ready"]
    assert call(client, setup, "save", KEY).status_code == 409
    rejected = call(client, setup, "test-key", {**KEY, "key": "offline-wrong"})
    assert rejected.status_code == 422
    assert "Simulated secret provider detail" not in rejected.text
    assert len(requests) == 1
    assert call(client, setup, "test-key", KEY).status_code == 200
    assert trust_calls and all(purpose == ssl.Purpose.SERVER_AUTH for purpose in trust_calls)
    assert len(requests) == 2
    url, outgoing = requests[-1]
    assert url == "https://api.openai.com/v1/chat/completions"
    assert outgoing["model"] == "gpt-6-luna"
    assert outgoing["reasoning_effort"] == "low"
    assert outgoing["max_completion_tokens"] == 256
    assert "temperature" not in outgoing
    assert call(client, setup, "save", {**KEY, "model": "other-model"}).status_code == 409
    assert call(client, setup, "save", {**KEY, "key": "different-key"}).status_code == 409
    assert call(client, setup, "save", {**KEY, "skip_email": True}).status_code == 204
    assert client.get("/api/setup/status").json()["ready"]
    assert KEY["key"] not in call(client, setup, "details", {}).text
    assert setup.auth().mail is None
    assert llm.openai_settings() == {"model": KEY["model"], "api_key": KEY["key"]}
    assert call(client, setup, "save", KEY).status_code == 409
    path = setup.directory / "settings.json"
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    saved = LocalSetup(setup.directory, "http://127.0.0.1:18452")
    assert saved.ready()
    assert saved.token != setup.token
    assert saved.auth().frontend_url.endswith(":18452")


def test_environment_precedence_and_atomic_failed_save(standalone, monkeypatch):
    client, setup, _, _ = standalone
    monkeypatch.setenv("OPENAI_API_KEY", "from-environment")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-6-luna")
    mock_provider(monkeypatch)
    assert call(client, setup, "test-key", KEY).status_code == 200
    original = local_settings.write_local

    def unavailable(*args, **kwargs):
        raise OSError("secret-failure-detail")

    monkeypatch.setattr(local_settings, "write_local", unavailable)
    response = call(client, setup, "save", KEY)
    assert response.status_code == 422
    assert "secret-failure-detail" not in response.text
    assert not (setup.directory / "settings.json").exists()
    monkeypatch.setattr(local_settings, "write_local", original)
    assert call(client, setup, "save", KEY).status_code == 204
    assert json.loads((setup.directory / "settings.json").read_text()) == {}
    assert llm.openai_settings()["api_key"] == "from-environment"


def test_fresh_offline_setup_practice_and_restart(standalone, monkeypatch, sqlite_settings):
    client, setup, _, assets = standalone
    monkeypatch.setattr("twenty.rules.pick_secret", lambda: "elephant")
    monkeypatch.setattr("twenty.llm._build_llm", lambda *args, **kwargs: pytest.fail("Offline gameplay loaded a model"))
    assert not (setup.directory / "settings.json").exists()
    assert call(client, setup, "save", {"configure_ai": False, "skip_email": True}).status_code == 204
    assert "OPENAI_API_KEY" not in json.loads((setup.directory / "settings.json").read_text())
    status = client.get("/api/setup/status").json()
    assert status["ready"] and not status["ai_configured"]

    headers = {"Origin": ORIGIN}
    creds = {"email": "offline@example.com", "password": "Fixture offline password"}
    assert client.post("/api/auth/register", json={**creds, "username": "Offline_Player"}, headers=headers).status_code == 201
    login = client.post("/api/auth/login", json=creds, headers=headers)
    assert login.status_code == 200
    headers["X-CSRF-Token"] = login.headers["X-CSRF-Token"]
    assert client.post("/api/games", json={"mode": "ai"}, headers=headers).status_code == 424
    campaign = client.get("/api/campaign").json()
    request = {"campaign_id": campaign["id"], "expected_revision": campaign["revision"]}
    assert client.post("/api/campaign/mission", json={**request, "mode": "ai"}, headers=headers).status_code == 424
    mission = client.post("/api/campaign/mission", json={**request, "mode": "practice"}, headers=headers)
    assert mission.status_code == 200
    game_id = mission.json()["game"]["id"]

    def play(browser, game_id, action, text=None):
        body = {"submission_id": str(uuid4())}
        if text is not None:
            body["text"] = text
        response = browser.post(f"/api/games/{game_id}/{action}", json=body, headers=headers)
        assert response.status_code == 200
        return response.json()

    for _ in range(10):
        game = play(client, game_id, "ask", "Is it an animal?")
        assert game["history"][-1]["text"] == "yes"
    assert game["hint_available"]
    assert play(client, game_id, "hint")["hint_used"]

    restarted = LocalSetup(setup.directory, ORIGIN)
    app = create_installed_app(restarted, assets, sqlite_settings)
    with TestClient(app, base_url=ORIGIN, client=("127.0.0.1", 23456)) as browser:
        assert browser.get("/api/setup/status").json()["ready"]
        login = browser.post("/api/auth/login", json=creds, headers={"Origin": ORIGIN})
        assert login.status_code == 200
        headers["X-CSRF-Token"] = login.headers["X-CSRF-Token"]
        restored = browser.get(f"/api/games/{game_id}").json()
        assert restored["mode"] == "practice" and restored["moves_used"] == 11 and restored["hint_used"]
        assert browser.get("/api/campaign").json()["active_mission_id"] == game_id
        winner = play(browser, game_id, "guess", "elephant")
        assert winner["status"] == "won"
        assert browser.get("/api/campaign").json()["current_level"] == 2
        game = browser.post("/api/games", json={"mode": "practice"}, headers=headers).json()
        for _ in range(20):
            game = play(browser, game["id"], "guess", "Definitely not an elephant")
        assert game["status"] == "lost" and game["remaining_moves"] == 0
        assert browser.get("/api/leaderboard").status_code == 200


def test_skipped_email_and_configured_reset_link(standalone, monkeypatch):
    client, setup, app, _ = standalone
    mock_provider(monkeypatch)
    assert call(client, setup, "test-key", KEY).status_code == 200
    assert call(client, setup, "save", {**KEY, "skip_email": True}).status_code == 204
    email = "offline-player@example.com"
    values = {"email": email, "username": "Offline_Player", "password": "Fixture account password"}
    headers = {"Origin": ORIGIN}
    assert client.post("/api/auth/register", json=values, headers=headers).status_code == 201
    request = {"email": email}
    assert client.post("/api/auth/forgot-password", json=request, headers=headers).status_code == 202
    with Session(app.state.session_factory.kw["bind"]) as db:
        assert db.scalar(select(func.count()).select_from(PasswordReset)) == 0
    email_settings = {"email": "fixture@gmail.com", "password": "offline-app-password", "provider": "gmail"}
    deliveries = []
    monkeypatch.setattr("backend.installed.send_mail", lambda mail, message: deliveries.append((mail.host, message["To"])))
    assert call(client, setup, "test-email", email_settings).status_code == 200
    assert deliveries == [("smtp.gmail.com", "fixture@gmail.com")]
    assert call(client, setup, "save", {"configure_ai": False, "email": email_settings}).status_code == 204
    assert llm.openai_settings()["api_key"] == KEY["key"]
    assert client.get("/api/setup/status").json()["mail"]
    links = []
    monkeypatch.setattr("backend.services.email.send_reset_email", lambda mail, user, link: links.append(link))
    assert client.post("/api/auth/forgot-password", json=request, headers=headers).status_code == 202
    link, = links
    assert link.startswith(ORIGIN + "/reset-password#token=")
    token = link.split("#token=", 1)[1]
    payload = {"token": token, "new_password": "My replacement password"}
    assert client.post("/api/auth/reset-password", json=payload, headers=headers).status_code == 204
    assert client.post("/api/auth/reset-password", json=payload, headers=headers).status_code == 400


def test_preference_survives_port_change(standalone):
    client, setup, _, _ = standalone
    body = dict(quality="Low", particles=False, animate=False, camera=False, depth=False, reduced=True,
                mute=True, music=False, musicVolume=.3, effectsVolume=.5, station="silent")
    assert client.post("/api/preferences", json={**body, "key": "invalid"}, headers={"Origin": ORIGIN}).status_code == 422
    assert client.post("/api/preferences", json=body, headers={"Origin": ORIGIN}).status_code == 204
    assert LocalSetup(setup.directory, "http://127.0.0.1:18452").preferences == body


@pytest.mark.parametrize("unavailable_key", ["offline-wrong", "offline-quota"])
def test_rejected_live_key_keeps_practice_available(standalone, monkeypatch, unavailable_key):
    client, setup, _, _ = standalone
    monkeypatch.setenv("OPENAI_API_KEY", unavailable_key)
    monkeypatch.setenv("OPENAI_MODEL", "gpt-6-luna")
    requests = mock_provider(monkeypatch)
    assert call(client, setup, "save", {"configure_ai": False, "skip_email": True}).status_code == 204
    headers = {"Origin": ORIGIN}
    values = {"email": "practice@example.com", "username": "Practice_Player", "password": "Fixture account password"}
    assert client.post("/api/auth/register", json=values, headers=headers).status_code == 201
    login = client.post("/api/auth/login", json={key: values[key] for key in ("email", "password")}, headers=headers)
    assert login.status_code == 200
    headers["X-CSRF-Token"] = login.headers["X-CSRF-Token"]

    def ask(game_id):
        return client.post(f"/api/games/{game_id}/ask", json={
            "text": "Is it an animal?", "submission_id": str(uuid4()),
        }, headers=headers)

    game = client.post("/api/games", json={"mode": "ai"}, headers=headers).json()
    response = ask(game["id"])
    assert response.status_code == 424
    assert "available OpenAI credits" in response.json()["detail"]
    assert "Simulated secret provider detail" not in response.text
    assert response.headers["X-Twenty-Reconfigure"] == "1"
    assert client.get(f"/api/games/{game['id']}").json()["moves_used"] == 0
    assert ask(game["id"]).status_code == 424
    practice = client.post("/api/games", json={"mode": "practice"}, headers=headers).json()
    assert ask(practice["id"]).status_code == 200
    assert len(requests) == 1


def test_benchmark_full_game_and_hard_stop(standalone, monkeypatch):
    requests = mock_provider(monkeypatch)
    measured = Meter()
    monkeypatch.setattr(report, "meter", measured)
    monkeypatch.setattr(llm, "meter", measured)
    model = llm._build_llm("offline-placeholder", report.MODEL, limit=report.MAX_OUTPUT, official=True)
    budget = report.Budget(model, 19, Decimal(".02"))
    token = llm.benchmark.set(budget)
    try:
        result = report.play_game(Store(), "elephant")
        assert result.complete
        assert len(result.calls) == len(requests) == budget.sent == 19
        assert requests[0][1]["max_completion_tokens"] == 512
        with pytest.raises(report.BudgetExceeded):
            report.play_game(Store(), "elephant")
        assert len(requests) == 19
    finally:
        llm.benchmark.reset(token)
