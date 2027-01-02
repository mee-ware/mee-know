"""Embeddings: an OpenAI-compatible endpoint, optional, bounded, silent.

The endpoint is optional by design: when it does not answer within
``MEE_KNOW_EMBED_TIMEOUT_S`` seconds the search falls back to words. The timeout
used to be 60 s while the hooks gave up at 25-40 s, which meant a slow local
model cost the user the whole block; it is now seconds, not minutes.

Two Qwen3-Embedding details (model card / cookbook):

* queries carry ``Instruct: ...\\nQuery: ...``; documents are embedded bare;
* a note longer than the chunk size is embedded as several overlapping
  passages instead of being truncated at 6000 characters.
"""

from __future__ import annotations

import json
import urllib.request
from typing import List, Optional, Sequence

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


def query_text(question: str) -> str:
    """Qwen3 query side: instruction prefix, documents stay bare."""
    if config.EMBED_QUERY_INSTRUCTION:
        return "Instruct: {}\nQuery: {}".format(
            config.EMBED_QUERY_INSTRUCTION, question.strip()
        )
    return question


def embed_query(question: str) -> Optional[List[List[float]]]:
    """Vector for one query, with the model's instruction prefix."""
    return embed([query_text(question)])


def chunk_text(text: str, head: str = "", size: Optional[int] = None,
               overlap: Optional[int] = None,
               limit: Optional[int] = None) -> List[str]:
    """Split a note body into overlapping, bounded, line-aligned passages.

    ``head`` (title, description, tags) prefixes each passage so a chunk about
    "the deposit" still says which feature it belongs to. Pure stdlib, linear
    in the length of the body, and never returns an empty list for a note.
    """
    size = size or config.EMBED_CHUNK_CHARS
    overlap = overlap if overlap is not None else config.EMBED_CHUNK_OVERLAP
    limit = limit or config.EMBED_MAX_CHUNKS
    prefix = (head.strip() + "\n") if head.strip() else ""
    budget = max(200, size - len(prefix))
    body = (text or "").strip()
    if not body:
        return [prefix.strip() or " "]
    chunks: List[str] = []
    lines = body.split("\n")
    current: List[str] = []
    length = 0

    def flush() -> None:
        nonlocal current, length
        if current:
            chunks.append(prefix + "\n".join(current).strip())
            current, length = [], 0

    for line in lines:
        if len(current) and length + len(line) + 1 > budget:
            flush()
            if len(chunks) >= limit:
                break
        current.append(line)
        length += len(line) + 1
    flush()
    if len(chunks) <= 1:
        return chunks[:limit]
    # Overlap by characters on the chunk text, but keep the line boundary.
    return _overlapped(chunks, prefix, overlap, limit)


def _overlapped(chunks: Sequence[str], prefix: str,
                overlap: int, limit: int) -> List[str]:
    """Give neighbouring chunks a small shared tail (bounded, no recursion)."""
    if overlap <= 0 or len(chunks) < 2:
        return list(chunks[:limit])
    out: List[str] = []
    for index, chunk in enumerate(chunks[:limit]):
        body = chunk[len(prefix):] if prefix else chunk
        tail = ""
        if index:
            previous = chunks[index - 1]
            prev_body = previous[len(prefix):] if prefix else previous
            tail = prev_body[-overlap:].strip()
            if tail:
                # Drop any partial first line from the overlap tail.
                if "\n" in tail:
                    tail = tail.split("\n", 1)[1]
                else:
                    tail = ""
        out.append(prefix + (tail + "\n" if tail else "") + body.strip())
    return out


def _norm(vector: List[float]) -> float:
    return sum(value * value for value in vector) ** 0.5


def cosine(left: List[float], right: List[float]) -> float:
    denominator = _norm(left) * _norm(right)
    if not denominator:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / denominator
