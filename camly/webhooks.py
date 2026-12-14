"""Check the Camly-Signature header of a webhook delivery.

The header is ``t=<unix time>,v1=<hex HMAC-SHA256>``, signed with the endpoint secret over
``t``, a dot and the raw body. Pass the body exactly as received, before any JSON parsing.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Union


def verify_webhook(body: Union[bytes, str], signature: str, secret: str, tolerance: int = 300) -> Any:
    """Return the parsed event, or raise ValueError when the signature is wrong or too old."""
    if isinstance(body, str):
        body = body.encode()
    try:
        parts = dict(item.split("=", 1) for item in (signature or "").split(","))
        timestamp = int(parts["t"])
        given = parts["v1"]
    except (KeyError, ValueError):
        raise ValueError("malformed Camly-Signature header") from None
    if abs(time.time() - timestamp) > tolerance:
        raise ValueError("signature too old")
    expected = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, given):
        raise ValueError("bad signature")
    return json.loads(body)
