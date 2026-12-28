"""Question text -> search terms, and the small string helpers around it."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable, List, Sequence

STOPWORDS = frozenset("""
the and for with that this how what when why does did should would could are was
were have has had not but from into about all any can you your our their there
here then than them they will just also more most some such only very over out
che all con per una uno gli del della dei delle come cosa quando perche sono
essere fare deve devo anche piu molto sul sui nel nella alle allo dal dalla hai
ho sia tra fra dopo prima dove quale quali quanto chi cui qual
""".split())


def fold(text: str) -> str:
    """Lowercase and strip accents, so 'disponibilita' meets 'disponibilità'."""
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in normalized if not unicodedata.combining(c))


def terms(question: str, limit: int = 12) -> List[str]:
    """Search words of a question, folded, deduplicated, in order."""
    words = re.findall(r"[\w'\u2019-]{3,}", fold(question))
    out: List[str] = []
    for word in words:
        word = word.strip("'-_\u2019")
        if len(word) < 3 or word.isdigit() or word in STOPWORDS or word in out:
            continue
        out.append(word)
    return out[:limit]


def short(line: str, limit: int) -> str:
    return re.sub(r"\s+", " ", line).strip()[:limit]


def jaccard(left: Iterable[str], right: Iterable[str]) -> float:
    a, b = set(left), set(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def similar_to(terms_now: Sequence[str], cached_terms: object, threshold: float = 0.2) -> bool:
    """True when the new question is close enough to the cached one."""
    if not isinstance(cached_terms, list) or not terms_now or not cached_terms:
        return False
    return jaccard(terms_now, [str(t) for t in cached_terms]) >= threshold


def truncate_at_word(text: str, limit: int) -> str:
    """Cut at a sentence end when there is one in the second half."""
    text = text.strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    dot = cut.rfind(". ")
    cut = cut[: dot + 1] if dot > limit // 2 else cut
    return cut.rstrip() + " [...]"


def slug(text: str, limit: int = 60) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")[:limit]
