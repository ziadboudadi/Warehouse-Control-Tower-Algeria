"""API key check (pure function: the FastAPI dependency lives in routes.py)."""
import hmac


def verify_key(provided: str | None, allowed: tuple[str, ...]) -> bool:
    """True when `provided` equals one allowed key. Constant-time, no early exit, fails closed."""
    if not provided or not allowed:
        return False
    ok = False
    for key in allowed:
        ok |= hmac.compare_digest(provided.encode("utf-8"), key.encode("utf-8"))
    return ok
