import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import List, Optional

HONORIFICS = {"ji", "bhai", "bhaiya", "sahab", "saab", "uncle", "aunty", "madam", "sir"}


@dataclass
class MatchResult:
    """Outcome of matching a spoken customer name against stored customers."""

    status: str  # "exact" | "fuzzy" | "ambiguous" | "new"
    matched_name: Optional[str]
    candidates: List[str]
    confidence: float


def clean_customer_name(name: str) -> str:
    """Normalize whitespace and casing while removing trailing honorifics for storage."""
    tokens = re.findall(r"[A-Za-z]+", name.strip())
    filtered = [t for t in tokens if t.lower() not in HONORIFICS]
    chosen = filtered if filtered else tokens
    return " ".join(t.capitalize() for t in chosen)


def phonetic_key(name: str) -> str:
    """Generate an Indian/Hinglish phonetic normalization key."""
    s = clean_customer_name(name).lower()
    if not s:
        return ""

    replacements = [
        ("ph", "f"),
        ("bh", "b"),
        ("gh", "g"),
        ("jh", "j"),
        ("kh", "k"),
        ("dh", "d"),
        ("th", "t"),
        ("chh", "ch"),
        ("sh", "s"),
        ("v", "w"),
        ("z", "j"),
        ("q", "k"),
        ("x", "ks"),
        ("aa", "a"),
        ("ee", "i"),
        ("ii", "i"),
        ("oo", "u"),
        ("uu", "u"),
        ("ei", "e"),
        ("ai", "e"),
    ]
    for src, dst in replacements:
        s = s.replace(src, dst)

    # Collapse repeated adjacent letters and strip spaces
    s = re.sub(r"(.)\1+", r"\1", s)
    return s.replace(" ", "")


def _similarity(query_clean: str, query_phon: str, cand_clean: str, cand_phon: str) -> float:
    text_ratio = SequenceMatcher(None, query_clean.lower(), cand_clean.lower()).ratio()
    phon_ratio = SequenceMatcher(None, query_phon, cand_phon).ratio()
    score = 0.65 * text_ratio + 0.35 * phon_ratio

    # Boost if query is an exact first-name / token match of a multi-word customer name
    q_tokens = query_clean.lower().split()
    c_tokens = cand_clean.lower().split()
    if q_tokens and c_tokens and q_tokens[0] == c_tokens[0] and len(q_tokens) < len(c_tokens):
        score = max(score, 0.84)
    return score


def match_customer(query_name: str, existing_names: List[str]) -> MatchResult:
    """Match a spoken customer name using exact, phonetic, and fuzzy scoring."""
    cleaned = clean_customer_name(query_name)
    if not cleaned:
        return MatchResult(status="new", matched_name=None, candidates=[], confidence=0.0)

    if not existing_names:
        return MatchResult(status="new", matched_name=cleaned, candidates=[], confidence=1.0)

    # 1. Exact case-insensitive match
    for existing in existing_names:
        if existing.lower() == cleaned.lower():
            return MatchResult(status="exact", matched_name=existing, candidates=[existing], confidence=1.0)

    q_phon = phonetic_key(cleaned)

    # 2. Check if a single-token query matches multiple customers sharing that first name
    q_tokens = cleaned.lower().split()
    if len(q_tokens) == 1:
        shared_first = [
            name for name in existing_names
            if name.lower().split()[0] == q_tokens[0]
            or phonetic_key(name.split()[0]) == q_phon
        ]
        if len(shared_first) > 1:
            return MatchResult(
                status="ambiguous",
                matched_name=None,
                candidates=shared_first[:3],
                confidence=0.82,
            )

    # 3. Score all candidates
    scored = []
    for existing in existing_names:
        score = _similarity(cleaned, q_phon, existing, phonetic_key(existing))
        scored.append((score, existing))
    scored.sort(key=lambda item: item[0], reverse=True)

    best_score, best_name = scored[0]
    if best_score < 0.72:
        return MatchResult(status="new", matched_name=cleaned, candidates=[], confidence=best_score)

    # Detect ambiguity if top two candidates are very close
    close_candidates = [name for score, name in scored if score >= 0.72 and (best_score - score) <= 0.06]
    if len(close_candidates) > 1:
        return MatchResult(
            status="ambiguous",
            matched_name=None,
            candidates=close_candidates[:3],
            confidence=best_score,
        )

    return MatchResult(
        status="fuzzy",
        matched_name=best_name,
        candidates=[best_name],
        confidence=best_score,
    )
