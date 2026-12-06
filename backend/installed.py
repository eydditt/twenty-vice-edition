
import hmac
import os
import re
import smtplib
import time
from email.message import EmailMessage
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from threading import Lock
from typing import Literal

from fastapi import Depends, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr

from backend import local_settings
from backend.auth_config import auth_from_values
from backend.auth_dependencies import require_json
from backend.config import SQLiteSettings, load_database_settings
from backend.main import create_app
from backend.services.email import send_mail
from twenty import llm

SMTP_PRESETS = {
    "gmail": ("smtp.gmail.com", 465, "ssl"),
    "outlook": ("smtp.office365.com", 587, "starttls"),
    "yahoo": ("smtp.mail.yahoo.com", 465, "ssl"),
}


class KeyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: SecretStr = Field(default=SecretStr(""), max_length=512)
    model: str = Field(default=local_settings.DEFAULT_MODEL, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class EmailSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=512)
    provider: str = Field(pattern=r"^(gmail|outlook|yahoo|custom)$")
    host: str = Field(default="", max_length=253)
    port: int = Field(default=587, ge=1, le=65535)
    security: str = Field(default="starttls", pattern=r"^(starttls|ssl)$")

    def values(self) -> dict[str, str]:
        host, port, security = SMTP_PRESETS.get(self.provider, (self.host, self.port, self.security))
        if not re.fullmatch(r"[A-Za-z0-9.-]+", host):
            raise HTTPException(422, "Enter an SMTP server hostname.")
        return {
            "SMTP_HOST": host, "SMTP_PORT": str(port), "SMTP_SECURITY": security,
            "SMTP_FROM": self.email, "SMTP_USERNAME": self.email,
            "SMTP_PASSWORD": self.password.get_secret_value(),
        }


class SaveRequest(KeyRequest):
    configure_ai: bool = True
    email: EmailSettings | None = None
    skip_email: bool = False


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    quality: Literal["Low", "Medium", "High", "Ultra"]
    particles: bool
    animate: bool
    camera: bool
    depth: bool
    reduced: bool
    mute: bool
    music: bool
    musicVolume: float = Field(ge=0, le=1)
    effectsVolume: float = Field(ge=0, le=1)
    station: Literal["sunset", "midnight", "neon", "silent"]


class LocalSetup:
    def __init__(self, directory: Path, origin: str):
        self.directory = directory
        self.origin = origin
        self.host = origin.removeprefix("http://")
        self.values = local_settings.load_local(directory)
        self.setup_complete = (directory / "settings.json").is_file()
        self.token = token_urlsafe(32)
        self.fingerprint: bytes | None = None
        self.expires = 0.
        self.lock = Lock()
        self.auth()
        try:
            path = directory / "preferences.json"
            self.preferences = Preferences.model_validate_json(path.read_bytes()).model_dump() if (
                path.is_file() and not path.is_symlink() and path.stat().st_size < 4096
            ) else None
        except (OSError, ValueError):
            self.preferences = None

    def auth(self, values: dict[str, str] | None = None):
        effective = local_settings.effective(self.values if values is None else values)
        return auth_from_values({**effective, "FRONTEND_BASE_URL": self.origin, "AUTH_COOKIE_SECURE": "auto"})

    def key_pair(self, body: KeyRequest) -> tuple[str, str]:
        key = body.key.get_secret_value().strip() or self.values.get("OPENAI_API_KEY", "")
        return os.environ.get("OPENAI_API_KEY", key).strip(), os.environ.get("OPENAI_MODEL", body.model).strip()

    def digest(self, key: str, model: str) -> bytes:
        return hmac.digest(self.token.encode(), f"{model}\0{key}".encode(), sha256)

    def authorize(self, request: Request) -> None:
        token = request.headers.get("x-setup-token", "")
        if not token.isascii() or not hmac.compare_digest(token, self.token):
            raise HTTPException(403, "Open Settings from the TWENTY launcher to configure this device.")

    def ready(self) -> bool:
        return self.setup_complete


def create_installed_app(
    setup: LocalSetup, static_root: Path, database: SQLiteSettings | None = None,
):
    static_root = static_root.resolve()
    if not (static_root / "index.html").is_file():
        raise OSError("The bundled game page is missing.")
    def require_setup():
        if not setup.ready():
            raise HTTPException(428, "Complete local setup before signing in.")

    app = create_app(
        database or load_database_settings(installed=True), enable_auth=True,
        api_prefix="/api", auth_loader=setup.auth, require_setup=require_setup,
    )
    local_settings.installed_values = setup.values
    llm.reload_client()

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        hosts = request.headers.getlist("host")
        if request.client is None or request.client.host != "127.0.0.1" or hosts != [setup.host]:
            return JSONResponse({"detail": "This application is available only from its launch address."}, 403)
        path = request.url.path
        is_api = path == "/api" or path.startswith("/api/")
        if is_api and request.method not in ("GET", "HEAD"):
            if request.headers.getlist("origin") != [setup.origin] or request.headers.get("sec-fetch-site") in (
                "cross-site", "same-site",
            ):
                return JSONResponse({"detail": "Request origin is not allowed."}, 403)
            if request.headers.get("transfer-encoding") or not re.fullmatch(
                r"\d{1,5}", request.headers.get("content-length", "0"),
            ) or int(request.headers.get("content-length", "0")) > 16384:
                return JSONResponse({"detail": "Request body is too large."}, 413)
        response = await call_next(request)
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self' data:; media-src 'self' blob: data:; "
            "connect-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'; object-src 'none'"
        )
        if is_api:
            response.headers["Cache-Control"] = "no-store"
            if llm.installed_key_rejected():
                response.headers["X-Twenty-Reconfigure"] = "1"
        return response

    @app.get("/api/setup/status")
    def status():
        return {
            "ready": setup.ready(), "mail": app.state.auth_settings.mail is not None,
            "ai_configured": llm.installed_key_configured(),
            "rejected": llm.installed_key_rejected(), "preferences": setup.preferences,
        }

    @app.post("/api/preferences", status_code=204, dependencies=[Depends(require_json)])
    def preferences(body: Preferences):
        values = body.model_dump()
        with setup.lock:
            try:
                local_settings.write_local(setup.directory, values, "preferences.json")
            except OSError:
                raise HTTPException(503, "Local preferences could not be saved.") from None
            setup.preferences = values

    @app.post("/api/setup/details", dependencies=[Depends(setup.authorize), Depends(require_json)])
    def details():
        values = local_settings.effective(setup.values)
        key = values.get("OPENAI_API_KEY", "").strip()
        return {
            "model": values.get("OPENAI_MODEL") or local_settings.DEFAULT_MODEL,
            "saved_key": "••••" if key else "",
            "model_override": "OPENAI_MODEL" in os.environ,
            "key_override": "OPENAI_API_KEY" in os.environ,
        }

    @app.post("/api/setup/test-key", dependencies=[Depends(setup.authorize), Depends(require_json)])
    def test_key(body: KeyRequest):
        key, model = setup.key_pair(body)
        if not setup.lock.acquire(blocking=False):
            raise HTTPException(409, "A settings action is already running.")
        try:
            setup.fingerprint = None
            if not key or not model or not llm.test_openai_key(key, model):
                raise HTTPException(422, "OpenAI could not validate this key and model. Check access, billing and the model name.")
            setup.fingerprint = setup.digest(key, model)
            setup.expires = time.monotonic() + 600
        finally:
            setup.lock.release()
        return {"valid": True}

    @app.post("/api/setup/test-email", dependencies=[Depends(setup.authorize), Depends(require_json)])
    def test_email(body: EmailSettings):
        mail = auth_from_values({**body.values(), "FRONTEND_BASE_URL": setup.origin}).mail
        message = EmailMessage()
        message["From"] = body.email
        message["To"] = body.email
        message["Subject"] = "TWENTY: Vice Edition email test"
        message.set_content("Your local game can send password recovery email.")
        try:
            send_mail(mail, message)
        except (OSError, smtplib.SMTPException, ValueError):
            raise HTTPException(422, "The email test failed. Check the app password and SMTP settings.") from None
        return {"sent": True}

    @app.post("/api/setup/save", status_code=204, dependencies=[Depends(setup.authorize), Depends(require_json)])
    def save(body: SaveRequest):
        with setup.lock:
            values = {**setup.values}
            if body.configure_ai:
                key, model = setup.key_pair(body)
                if (
                    setup.fingerprint is None or time.monotonic() > setup.expires
                    or not hmac.compare_digest(setup.fingerprint, setup.digest(key, model))
                ):
                    raise HTTPException(409, "Test this exact key and model before saving.")
                for name, value in (("OPENAI_API_KEY", key), ("OPENAI_MODEL", model)):
                    if name not in os.environ:
                        values[name] = value
            if body.skip_email or body.email is not None:
                values = {name: value for name, value in values.items() if not name.startswith("SMTP_")}
                if body.email is not None and not body.skip_email:
                    values.update(body.email.values())
            try:
                auth = setup.auth(values)
                local_settings.write_local(setup.directory, values)
            except (OSError, RuntimeError):
                raise HTTPException(422, "Local settings could not be saved. Check file permissions and email settings.") from None
            setup.values = values
            setup.setup_complete = True
            local_settings.installed_values = values
            app.state.auth_settings = auth
            setup.fingerprint = None
            if body.configure_ai:
                llm.reload_client()

    @app.api_route("/{asset_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def frontend(asset_path: str):
        if asset_path.split("/", 1)[0] in {"api", "docs", "redoc", "openapi.json"}:
            raise HTTPException(404, "Route not found.")
        candidate = (static_root / asset_path).resolve()
        if not candidate.is_relative_to(static_root):
            raise HTTPException(404, "Page not found.")
        if candidate.is_file():
            name = candidate
        elif candidate.is_dir() and (candidate / "index.html").is_file():
            name = candidate / "index.html"
        elif Path(asset_path).suffix or asset_path.startswith("_nuxt/"):
            raise HTTPException(404, "Asset not found.")
        else:
            name = static_root / "index.html"
        cache = "public, max-age=31536000, immutable" if asset_path.startswith("_nuxt/") else "no-cache"
        return FileResponse(name, headers={"Cache-Control": cache})

    return app
