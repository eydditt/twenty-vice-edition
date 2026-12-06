import os
from dataclasses import dataclass
from urllib.parse import urlsplit

from dotenv import dotenv_values
from pydantic import SecretStr

from backend.config import ROOT

LOOPBACK = {"127.0.0.1", "localhost", "::1"}


@dataclass(frozen=True)
class MailSettings:
    host: str
    port: int
    security: str
    sender: str
    username: str = ""
    password: SecretStr = SecretStr("")


@dataclass(frozen=True)
class AuthSettings:
    frontend_url: str | None
    secure_cookies: bool
    mail: MailSettings | None


def load_auth_settings() -> AuthSettings:
    values = {**dotenv_values(ROOT / ".env.backend", interpolate=False), **os.environ}
    return auth_from_values(values)


def auth_from_values(values: dict) -> AuthSettings:
    frontend_url = values.get("FRONTEND_BASE_URL") or None
    if frontend_url:
        try:
            url = urlsplit(frontend_url)
            port = url.port
        except ValueError:
            raise RuntimeError("FRONTEND_BASE_URL must be a valid HTTP(S) URL.") from None
        if (
            not url.hostname or url.username is not None or url.password is not None
            or url.query or url.fragment or url.path not in ("", "/")
            or any(character.isspace() for character in frontend_url)
            or port == 0
            or (url.scheme != "https" and (url.scheme != "http" or url.hostname not in LOOPBACK))
        ):
            raise RuntimeError("FRONTEND_BASE_URL must be an HTTPS origin or a local HTTP origin.")
        frontend_url = frontend_url.rstrip("/")

    secure_value = (values.get("AUTH_COOKIE_SECURE") or "auto").lower()
    if secure_value not in ("auto", "true", "false"):
        raise RuntimeError("AUTH_COOKIE_SECURE must be auto, true, or false.")
    https_frontend = bool(frontend_url and frontend_url.startswith("https://"))
    if https_frontend and secure_value == "false":
        raise RuntimeError("An HTTPS frontend requires Secure session cookies.")
    secure_cookies = secure_value == "true" or https_frontend

    host = values.get("SMTP_HOST")
    if not host:
        return AuthSettings(frontend_url, secure_cookies, None)
    security = (values.get("SMTP_SECURITY") or "starttls").lower()
    username = values.get("SMTP_USERNAME") or ""
    password = values.get("SMTP_PASSWORD") or ""
    sender = values.get("SMTP_FROM") or ""
    try:
        port = int(values.get("SMTP_PORT") or ("465" if security == "ssl" else "587"))
    except ValueError:
        raise RuntimeError("SMTP_PORT must be a valid TCP port.") from None
    if (
        security not in ("none", "starttls", "ssl") or not frontend_url or not sender
        or not 1 <= port <= 65535 or bool(username) != bool(password)
        or (security == "none" and (host not in LOOPBACK or username))
    ):
        raise RuntimeError("Check SMTP and frontend settings. Plain SMTP is limited to unauthenticated loopback.")
    return AuthSettings(frontend_url, secure_cookies, MailSettings(host, port, security, sender, username, SecretStr(password)))
