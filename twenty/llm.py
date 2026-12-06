
import json
import re
import ssl
import time
from contextvars import ContextVar
from functools import lru_cache
from typing import TypeVar

import certifi
import httpx
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import APIError, APIStatusError
from pydantic import BaseModel, ValidationError

from backend import local_settings
from meter import meter
from twenty.setting import openai_settings

Response = TypeVar("Response", bound=BaseModel)
benchmark = ContextVar("benchmark", default=None)
_rejected_client = None


class BadReply(RuntimeError):
    pass


class AIHostUnavailable(RuntimeError):
    pass


def _official_http_options():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs(ssl.Purpose.SERVER_AUTH)
    context.load_verify_locations(cafile=certifi.where())
    return {"verify": context, "trust_env": False, "follow_redirects": False}


def _build_llm(api_key, model, *, limit=None, official=False, transport=None):
    sampling = {"reasoning_effort": "low"} if model.startswith("gpt-6") else {}
    if not sampling and not model.startswith(("gpt-5", "o1", "o3", "o4")):
        sampling["temperature"] = 1
    if limit is not None:
        sampling["max_tokens"] = limit
    if official:
        options = _official_http_options()
        sampling.update(
            base_url="https://api.openai.com/v1", use_responses_api=False, stream_usage=False,
            openai_proxy="", http_client=transport if transport is not None else httpx.Client(**options),
            http_async_client=httpx.AsyncClient(**options),
        )
    return ChatOpenAI(model=model, api_key=api_key, timeout=10, max_retries=0, **sampling)


@lru_cache
def _get_llm():
    options = openai_settings()
    return _build_llm(**options, official=local_settings.installed_values is not None)


def installed_key_rejected() -> bool:
    return _rejected_client is not None


def installed_key_configured() -> bool:
    if local_settings.installed_values is None:
        return False
    values = local_settings.effective(local_settings.installed_values)
    return bool(values.get("OPENAI_API_KEY", "").strip() and values["OPENAI_MODEL"].strip())


def require_ai_host() -> None:
    if local_settings.installed_values is not None and (
        not installed_key_configured() or installed_key_rejected()
    ):
        raise AIHostUnavailable()


def reload_client() -> None:
    global _rejected_client
    _get_llm.cache_clear()
    _rejected_client = None


def _invoke(model, system: str, user: str, *, record: bool = True) -> str:
    global _rejected_client
    started = time.perf_counter()
    try:
        reply = model.invoke([SystemMessage(system), HumanMessage(user)])
    except APIError as error:
        if record:
            meter.record(time.perf_counter() - started, None, None, failed=True)
            if local_settings.installed_values is not None:
                if isinstance(error, APIStatusError) and (
                    error.status_code in (401, 403, 404)
                    or getattr(error, "code", None) in ("insufficient_quota", "billing_hard_limit_reached")
                ) and model is _get_llm():
                    _rejected_client = model
                raise AIHostUnavailable() from None
        raise BadReply("The model request failed.") from None
    if record:
        tokens = reply.usage_metadata or {}
        meter.record(time.perf_counter() - started, tokens.get("input_tokens"), tokens.get("output_tokens"))
    return str(reply.text).strip()


def ask(system: str, user: str):
    budget = benchmark.get()
    if budget is not None:
        budget.reserve(system, user)
        model = budget.client
    else:
        require_ai_host()
        try:
            model = _get_llm()
        except (RuntimeError, OSError, APIError, ValidationError):
            if local_settings.installed_values is not None:
                raise AIHostUnavailable() from None
            raise BadReply("The model is unavailable.") from None
        if model is _rejected_client:
            raise BadReply("Review the AI key and model in Settings.")
    return _invoke(model, system, user)


def ask_json(system: str, user: str, shape: type[Response], tries: int = 2, *, request=None) -> Response:
    rule = "\nReply with only a JSON object with the fields: " + ", ".join(shape.model_fields) + "."
    for _ in range(tries):
        found = re.search(r"\{.*\}", (request or ask)(system + rule, user), re.DOTALL)
        if found is not None:
            try:
                return shape.model_validate(json.loads(found.group(0)))
            except (json.JSONDecodeError, ValidationError):
                pass
        budget = benchmark.get()
        if request is None and budget is not None:
            budget.unreadable += 1
    raise BadReply(f"No valid {shape.__name__} in the model's answers")


def test_openai_key(api_key: str, model: str) -> bool:
    from twenty.models import Reply

    try:
        with httpx.Client(**_official_http_options()) as transport:
            client = _build_llm(api_key, model, limit=256, official=True, transport=transport)
            return ask_json(
                "Answer yes for correct arithmetic.",
                "Does 2 + 2 equal 4?", Reply, tries=1,
                request=lambda system, user: _invoke(client, system, user, record=False),
            ).answer == "yes"
    except (BadReply, RuntimeError, OSError, APIError, ValidationError, ValueError):
        return False
