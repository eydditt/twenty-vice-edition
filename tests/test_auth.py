from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import os
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth_config import AuthSettings, MailSettings
from backend.config import load_database_settings
from backend.database import database_engine, verify_database_target
from backend.main import create_app
from backend.models import AuthRateLimit, LoginSession, PasswordReset, User
from backend.security import digest_token, verify_password
from backend.services.sessions import SESSION_COOKIE

PASSWORD = "a long test password"
NEW_PASSWORD = "an even longer test password"
ORIGIN = "http://127.0.0.1:8401"


@unittest.skipUnless(os.environ.get("RUN_POSTGRES_TESTS") == "1", "Enable the dedicated PostgreSQL test database.")
class AuthenticationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_database_settings("test")
        cls.engine = database_engine(cls.settings)
        cls.addClassCleanup(cls.engine.dispose)
        with cls.engine.connect() as connection:
            verify_database_target(connection, cls.settings)

    def setUp(self):
        self.emails = set()
        self.rate_keys = set()
        self.addCleanup(self.clean_fixtures)
        configured = AuthSettings(ORIGIN, False, MailSettings("127.0.0.1", 1025, "none", "game@example.com"))
        self.settings_mock = self.enterContext(patch("backend.main.load_auth_settings", return_value=configured))
        self.sent = self.enterContext(patch("backend.services.email.send_reset_email"))
        self.client = self.new_client()

    def new_client(self, origin=ORIGIN, ip=None):
        address = ip or f"test-{uuid4().hex}"
        self.rate_keys.add(digest_token(address))
        return self.enterContext(TestClient(
            create_app(self.settings, enable_auth=True), base_url=origin, client=(address, 50000),
        ))

    def clean_fixtures(self):
        with Session(self.engine) as db, db.begin():
            ids = list(db.scalars(select(User.id).where(User.email.in_(self.emails))))
            db.execute(delete(LoginSession).where(LoginSession.user_id.in_(ids)))
            db.execute(delete(PasswordReset).where(PasswordReset.user_id.in_(ids)))
            db.execute(delete(User).where(User.id.in_(ids)))
            digests = self.rate_keys | {digest_token(str(player_id)) for player_id in ids}
            db.execute(delete(AuthRateLimit).where(AuthRateLimit.key_digest.in_(digests)))

    def registration(self):
        suffix = uuid4().hex[:18]
        body = {"email": f"game-{suffix}@example.com", "username": f"player_{suffix}", "password": PASSWORD}
        self.emails.add(body["email"])
        self.rate_keys.add(digest_token(body["email"]))
        return body

    def register(self, body=None):
        body = body or self.registration()
        response = self.client.post("/auth/register", json=body)
        self.assertEqual(response.status_code, 201, response.text)
        return body, response.json()

    def login(self, email, client=None, password=PASSWORD):
        return (client or self.client).post("/auth/login", json={"email": email, "password": password})

    def authenticated(self):
        body, player = self.register()
        response = self.login(body["email"])
        self.assertEqual(response.status_code, 200)
        return body, player, {"X-CSRF-Token": response.headers["X-CSRF-Token"]}

    def request_reset(self, address):
        response = self.client.post("/auth/forgot-password", json={"email": address})
        self.assertEqual(response.status_code, 202)
        return response

    def last_reset_token(self):
        url = self.sent.call_args.args[2]
        self.assertEqual(urlsplit(url).path, "/reset-password")
        self.assertTrue(url.startswith(ORIGIN + "/"))
        self.assertEqual(urlsplit(url).query, "")
        return parse_qs(urlsplit(url).fragment)["token"][0]

    def reset(self, token, client=None):
        return (client or self.client).post("/auth/reset-password", json={"token": token, "new_password": NEW_PASSWORD})

    def test_registration_returns_safe_public_player_and_argon2_is_stored(self):
        body, player = self.register()
        self.assertEqual(set(player), {"id", "email", "username"})
        self.assertEqual(player["email"], body["email"])
        with Session(self.engine) as db:
            saved = db.get(User, UUID(player["id"]))
            self.assertTrue(saved.password_hash.startswith("$argon2id$"))
            self.assertNotEqual(saved.password_hash, PASSWORD)
            self.assertTrue(verify_password(PASSWORD, saved.password_hash))

    def test_player_ids_are_unique_and_immutable(self):
        _, first = self.register()
        _, second = self.register()
        self.assertNotEqual(first["id"], second["id"])
        with Session(self.engine) as db, self.assertRaises(IntegrityError) as raised:
            db.execute(update(User).where(User.id == UUID(first["id"])).values(id=uuid4()))
        self.assertEqual(raised.exception.orig.sqlstate, "23514")

    def test_duplicate_email_and_case_variant(self):
        body, _ = self.register()
        for email in (body["email"], body["email"].upper()):
            with self.subTest(email=email):
                duplicate = {**self.registration(), "email": email}
                response = self.client.post("/auth/register", json=duplicate)
                self.assertEqual((response.status_code, response.json()), (409, {"detail": "Email or username is unavailable."}))

    def test_duplicate_username_and_case_variant(self):
        body, _ = self.register()
        for username in (body["username"], body["username"].upper()):
            with self.subTest(username=username):
                response = self.client.post("/auth/register", json={**self.registration(), "username": username})
                self.assertEqual(response.status_code, 409)

    def test_concurrent_duplicate_registration(self):
        body = self.registration()
        clients = (self.client, self.new_client())
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(lambda client: client.post("/auth/register", json=body).status_code, clients))
        self.assertEqual(sorted(statuses), [201, 409])

    def test_invalid_email_username_and_password_are_rejected_without_echo(self):
        for field, value in (("email", "invalid"), ("username", "x!"), ("password", "hidden-tiny")):
            with self.subTest(field=field):
                response = self.client.post("/auth/register", json={**self.registration(), field: value})
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["fields"], [["body", field]])
                self.assertEqual(set(response.json()), {"detail", "fields"})
                self.assertNotIn("hidden-tiny", response.text)

    def test_login_sets_http_only_cookie_and_stores_only_digest(self):
        body, player = self.register()
        response = self.login(body["email"].upper())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), player)
        cookie = response.headers["set-cookie"].lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=lax", cookie)
        self.assertNotIn("; secure", cookie)
        self.assertEqual(response.headers["cache-control"], "no-store")
        token = self.client.cookies[SESSION_COOKIE]
        self.assertNotIn(token, response.text)
        self.assertNotEqual(response.headers["X-CSRF-Token"], token)
        with Session(self.engine) as db:
            saved = db.scalar(select(LoginSession).where(LoginSession.user_id == UUID(player["id"])))
            self.assertEqual(saved.token_digest, digest_token(token))
            self.assertGreater(saved.expires_at, datetime.now(UTC))

    def test_https_login_marks_session_cookie_secure(self):
        body, _ = self.register()
        secure = self.new_client(origin="https://127.0.0.1:8401")
        response = self.login(body["email"], client=secure)
        self.assertEqual(response.status_code, 200)
        self.assertIn("; secure", response.headers["set-cookie"].lower())
        self.assertEqual(secure.get("/auth/me").status_code, 200)

    def test_wrong_password_and_unknown_account_have_identical_responses(self):
        body, _ = self.register()
        wrong = self.login(body["email"], password="wrong")
        unknown = self.login(self.registration()["email"], password="wrong")
        self.assertEqual((wrong.status_code, wrong.json()), (401, unknown.json()))
        self.assertEqual(unknown.status_code, 401)
        self.assertNotIn("set-cookie", wrong.headers)

    def test_unauthenticated_requests_are_rejected(self):
        self.assertEqual(self.client.get("/auth/me").status_code, 401)
        self.assertEqual(self.client.post("/auth/logout").status_code, 401)
        self.assertEqual(self.client.patch("/profile/username", json={"username": "second_name"}).status_code, 401)
        change = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
        self.assertEqual(self.client.post("/profile/change-password", json=change).status_code, 401)

    def test_authenticated_profile_and_csrf_token(self):
        _, player, headers = self.authenticated()
        response = self.client.get("/auth/me")
        self.assertEqual(response.json(), player)
        self.assertEqual(response.headers["X-CSRF-Token"], headers["X-CSRF-Token"])

    def test_expired_session_is_rejected(self):
        _, player, _ = self.authenticated()
        now = datetime.now(UTC)
        with Session(self.engine) as db, db.begin():
            db.execute(update(LoginSession).where(LoginSession.user_id == UUID(player["id"])).values(
                created_at=now - timedelta(hours=2), expires_at=now - timedelta(hours=1),
            ))
        self.assertEqual(self.client.get("/auth/me").status_code, 401)

    def test_logout_revokes_session(self):
        _, _, csrf = self.authenticated()
        token = self.client.cookies[SESSION_COOKIE]
        self.assertEqual(self.client.post("/auth/logout", headers=csrf).status_code, 204)
        self.client.cookies.set(SESSION_COOKIE, token)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)

    def test_forgot_password_is_generic_and_stores_expiring_digest(self):
        body, player = self.register()
        unknown = self.request_reset(self.registration()["email"])
        self.sent.assert_not_called()
        known = self.request_reset(body["email"].upper())
        self.assertEqual(known.json(), unknown.json())
        self.sent.assert_called_once()
        self.assertEqual(self.sent.call_args.args[1], body["email"])
        token = self.last_reset_token()
        self.assertNotIn(token, known.text)
        with Session(self.engine) as db:
            saved = db.scalar(select(PasswordReset).where(PasswordReset.user_id == UUID(player["id"])))
            self.assertEqual(saved.token_digest, digest_token(token))
            self.assertAlmostEqual((saved.expires_at - saved.created_at).total_seconds(), 1800, delta=5)

    def test_successful_reset_revokes_all_sessions_and_changes_password(self):
        body, _, _ = self.authenticated()
        other = self.new_client()
        self.assertEqual(self.login(body["email"], client=other).status_code, 200)
        self.request_reset(body["email"])
        self.assertEqual(self.reset(self.last_reset_token()).status_code, 204)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)
        self.assertEqual(other.get("/auth/me").status_code, 401)
        self.assertEqual(self.login(body["email"]).status_code, 401)
        self.assertEqual(self.login(body["email"], password=NEW_PASSWORD).status_code, 200)

    def test_expired_reset_token_is_rejected(self):
        body, player = self.register()
        self.request_reset(body["email"])
        token = self.last_reset_token()
        now = datetime.now(UTC)
        with Session(self.engine) as db, db.begin():
            db.execute(update(PasswordReset).where(PasswordReset.user_id == UUID(player["id"])).values(
                created_at=now - timedelta(hours=2), expires_at=now - timedelta(hours=1),
            ))
        self.assertEqual(self.reset(token).status_code, 400)
        self.assertEqual(self.login(body["email"]).status_code, 200)

    def test_new_reset_invalidates_old_one_and_reuse_is_atomic(self):
        body, _ = self.register()
        self.request_reset(body["email"])
        first = self.last_reset_token()
        self.request_reset(body["email"])
        second = self.last_reset_token()
        self.assertNotEqual(first, second)
        self.assertEqual(self.reset(first).status_code, 400)
        clients = (self.client, self.new_client())
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(lambda client: self.reset(second, client).status_code, clients))
        self.assertEqual(sorted(statuses), [204, 400])
        self.assertEqual(self.reset(second).status_code, 400)

    def test_username_change_preserves_player_id(self):
        _, player, csrf = self.authenticated()
        name = f"updated_{uuid4().hex[:12]}"
        response = self.client.patch("/profile/username", json={"username": name}, headers=csrf)
        self.assertEqual((response.status_code, response.json()), (200, {**player, "username": name}))
        self.assertEqual(self.client.get("/auth/me").json(), response.json())

    def test_duplicate_username_change_preserves_old_name(self):
        other, _ = self.register()
        _, player, csrf = self.authenticated()
        response = self.client.patch("/profile/username", json={"username": other["username"].upper()}, headers=csrf)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.get("/auth/me").json(), player)

    def test_wrong_current_password_preserves_session(self):
        _, _, csrf = self.authenticated()
        change = {"current_password": "wrong", "new_password": NEW_PASSWORD}
        self.assertEqual(self.client.post("/profile/change-password", json=change, headers=csrf).status_code, 400)
        self.assertEqual(self.client.get("/auth/me").status_code, 200)

    def test_password_change_revokes_all_sessions_and_outstanding_resets(self):
        body, _, csrf = self.authenticated()
        other = self.new_client()
        self.assertEqual(self.login(body["email"], client=other).status_code, 200)
        self.request_reset(body["email"])
        change = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
        self.assertEqual(self.client.post("/profile/change-password", json=change, headers=csrf).status_code, 204)
        self.assertEqual(other.get("/auth/me").status_code, 401)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)
        self.assertEqual(self.reset(self.last_reset_token()).status_code, 400)
        self.assertEqual(self.login(body["email"], password=NEW_PASSWORD).status_code, 200)

    def test_csrf_rejects_missing_wrong_cross_site_and_other_session_tokens(self):
        body, _, csrf = self.authenticated()
        other = self.new_client()
        other_token = self.login(body["email"], client=other).headers["X-CSRF-Token"]
        for headers in (
            {}, {"X-CSRF-Token": "wrong"}, {"X-CSRF-Token": other_token},
            {**csrf, "Origin": "https://example.org"}, {**csrf, "Sec-Fetch-Site": "cross-site"},
        ):
            self.assertEqual(self.client.post("/auth/logout", headers=headers).status_code, 403)
        self.assertEqual(self.client.post("/auth/logout", headers={**csrf, "Origin": ORIGIN}).status_code, 204)

    def test_cross_origin_login_and_simple_content_type_are_rejected(self):
        credentials = {"email": self.registration()["email"], "password": PASSWORD}
        self.assertEqual(self.client.post("/auth/login", json=credentials, headers={"Origin": "https://example.org"}).status_code, 403)
        self.assertEqual(self.client.post("/auth/login", content="body", headers={"Content-Type": "text/plain"}).status_code, 415)

    def test_account_rate_limit_spans_clients_and_case_variants(self):
        address = self.registration()["email"]
        for _ in range(8):
            self.assertEqual(self.login(address, password="wrong").status_code, 401)
        blocked = self.login(address.upper(), client=self.new_client(), password="wrong")
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked.headers["retry-after"], "900")

    def test_forgot_password_rate_limit_keeps_generic_response(self):
        body, _ = self.register()
        responses = [self.request_reset(body["email"]).json() for _ in range(4)]
        self.assertEqual(self.sent.call_count, 3)
        self.assertTrue(all(response == responses[0] for response in responses))

    def test_smtp_failure_and_validation_errors_do_not_leak_secrets(self):
        body, _ = self.register()
        marker = "synthetic-smtp-secret"
        self.sent.side_effect = OSError(marker)
        with self.assertLogs("backend.services.email", level="WARNING") as logs:
            response = self.request_reset(body["email"])
        self.assertNotIn(marker, response.text + "\n".join(logs.output))
        bad_token = self.last_reset_token() + "-extra"
        reset = self.reset(bad_token)
        self.assertEqual(reset.status_code, 422)
        self.assertNotIn(bad_token, reset.text)
