from __future__ import annotations

import json
from hashlib import sha256
from typing import Any, Mapping

PARSER_VERSION = "0.1.0"


def parser_fingerprint(*, version: str = PARSER_VERSION, config: Mapping[str, Any] | None = None) -> str:
    payload = {
        "config": config or {},
        "parser_version": version,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return sha256(canonical.encode("utf-8")).hexdigest()
