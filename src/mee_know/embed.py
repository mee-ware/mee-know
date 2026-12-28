"""Embeddings: an OpenAI-compatible endpoint, optional, bounded, silent.

The endpoint is optional by design: when it does not answer within
``MEE_KNOW_EMBED_TIMEOUT_S`` seconds the search falls back to words. The timeout
used to be 60 s while the hooks gave up at 25-40 s, which meant a slow local
model cost the user the whole block; it is now seconds, not minutes.
"""

from __future__ import annotations

import json
import urllib.request
from typing import List, Optional

from . import config


def endpoint() -> str:
    return config.EMBED_URL


def embed(texts: List[str]) -> Optional[List[List[float]]]:
    """Vectors for a batch of texts, or None when the endpoint is not there."""
    if not texts:
        return []
    body = json.dumps({"model": config.EMBED_MODEL, "input": texts}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if config.EMBED_KEY:
        headers["Authorization"] = "Bearer " + config.EMBED_KEY
    request = urllib.request.Request(endpoint(), body, headers)
    try:
        with urllib.request.urlopen(request, timeout=config.EMBED_TIMEOUT) as response:
            payload = json.load(response)
        rows = payload.get("data") or []
        vectors = [row["embedding"] for row in rows]
        if len(vectors) != len(texts):
            return None
        return vectors
    except Exception:
        return None


def _norm(vector: List[float]) -> float:
    return sum(value * value for value in vector) ** 0.5


def cosine(left: List[float], right: List[float]) -> float:
    denominator = _norm(left) * _norm(right)
    if not denominator:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / denominator
