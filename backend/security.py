from functools import lru_cache
from hashlib import sha256
import hmac
from secrets import token_urlsafe

from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError

password_hasher = PasswordHash.recommended()


def new_token() -> str:
    return token_urlsafe(32)


def digest_token(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def csrf_token(session_token: str) -> str:
    return hmac.new(session_token.encode(), b"twenty-questions-csrf", sha256).hexdigest()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    return hash_password(new_token())


def verify_password(password: str, encoded: str | None) -> bool:
    try:
        return password_hasher.verify(password, encoded or dummy_hash()) and encoded is not None
    except (ValueError, UnknownHashError):
        password_hasher.verify(password, dummy_hash())
        return False
