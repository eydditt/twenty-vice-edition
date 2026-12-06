
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import httpx
import uvicorn
from langchain_core.messages import AIMessage
from langchain_openai import ChatOpenAI
from openai import AuthenticationError

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from backend import local_settings
from backend.config import SQLiteSettings
from backend.installed import LocalSetup, create_installed_app


def reply(model, messages):
    if model.openai_api_key.get_secret_value() != "fixture-good-key":
        return AIMessage(content="Invalid mock key")
    if messages[-1].content == "Is this key revoked?":
        request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
        raise AuthenticationError("Simulated revoked key", response=httpx.Response(401, request=request), body=None)
    return AIMessage(content='{"answer":"yes"}')


def external_block(*args, **kwargs):
    raise AssertionError("The installed browser test cannot contact external services.")


for name in local_settings.SETTING_NAMES:
    os.environ.pop(name, None)

(ROOT / "build").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix="installed-browser-", dir=ROOT / "build") as folder:
    sandbox = Path(folder)
    port = 18449
    setup = LocalSetup(sandbox / "settings", f"http://127.0.0.1:{port}")
    setup.token = os.environ["VICE_SETUP_FIXTURE"]
    assets = Path(os.environ.get("VICE_STATIC_DIR", ROOT / "frontend/.output/public"))
    app = create_installed_app(setup, assets, SQLiteSettings(sandbox / "players.sqlite3"))
    with (
        patch.object(ChatOpenAI, "invoke", reply),
        patch("httpx.HTTPTransport.handle_request", external_block),
        patch("httpx.AsyncHTTPTransport.handle_async_request", external_block),
        patch("smtplib.SMTP.connect", external_block),
        patch("smtplib.SMTP_SSL.connect", external_block),
        patch("psycopg.connect", external_block),
        patch("twenty.rules.pick_secret", return_value="elephant"),
    ):
        uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False, access_log=False)
