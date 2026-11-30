import json
import re
from dataclasses import dataclass
from typing import Optional
from urllib import error as url_error
from urllib import request as url_request

from .config import Settings
from .matcher import HONORIFICS, clean_customer_name
from .numbers import ALL_NUMBER_WORDS, normalize_spoken_number

CONFIRM_YES_PHRASES = {
    "yes", "yeah", "yep", "yup", "ok", "okay", "confirm", "confirmed", "correct", "right",
    "haan", "ha", "han", "haanji", "hanji", "theek hai", "thik hai", "sahi hai",
    "bilkul", "save kar do", "likh do", "kar do",
}

CONFIRM_NO_PHRASES = {
    "no", "nope", "nah", "cancel", "stop", "wrong", "dont", "don't",
    "nahi", "na", "naa", "mat karo", "rehne do", "galat", "galat hai", "cancel karo",
}

NON_PARTY_WORDS = (
    ALL_NUMBER_WORDS
    | HONORIFICS
    | {
        "credit", "udhaar", "udhar", "khata", "khate", "mein", "me", "entry", "likh",
        "likho", "likhna", "daal", "dal", "do", "dena", "lena", "diya", "diye", "liya",
        "liye", "gaya", "gaye", "payment", "pay", "paid", "receive", "received", "jama",
        "vasool", "wapas", "chukaya", "mila", "mile", "aaye", "aaya", "query", "how",
        "much", "does", "owe", "owes", "balance", "hisaab", "hisab", "kitna", "kitne",
        "baki", "baaki", "total", "today", "aaj", "undo", "last", "pichli", "pichla",
        "galat", "tha", "thi", "kar", "karo", "for", "to", "from", "of", "ka", "ke", "ki",
        "ko", "ne", "se", "pe", "par", "pehle", "rupay", "rupaye", "rupees", "rupee",
        "rs", "inr", "add", "give", "gave", "send", "sent", "please", "pls", "bhai",
        "check", "batao", "bata", "tell", "show", "account", "amount", "the", "a", "an",
        "is", "hai", "hain", "hua", "hui", "and", "aur", "in", "on", "my",
        "what", "who", "whose", "which", "which", "when", "where", "how",
    }
)

COMMON_ITEMS = {
    "atta", "aata", "chini", "cheeni", "sugar", "milk", "doodh", "dudh", "oil", "tel",
    "rice", "chawal", "dal", "daal", "chai", "tea", "coffee", "salt", "namak", "bread",
    "biscuit", "biscuits", "soap", "sabun", "shampoo", "surf", "detergent", "masala",
    "ghee", "butter", "makkhan", "paneer", "curd", "dahi", "eggs", "anda", "ande",
    "flour", "maida", "suji", "besan", "poha", "maggi", "noodles", "snacks", "cold",
    "drink", "soda", "water", "paani", "pani", "ration", "kirana", "saman", "saaman",
    "groceries", "grocery", "goods", "items", "item", "chips", "chocolate", "toffee",
    "matchbox", "candle", "battery", "toothpaste", "brush", "oil", "mustard",
}


@dataclass
class ExtractedIntent:
    """Structured NLU result from a shopkeeper utterance."""

    party: Optional[str]
    type: str  # credit_given | payment_received | query | undo | confirm_yes | confirm_no
    amount: int
    item: str
    is_daily_query: bool = False
    llm_note: Optional[str] = None


def _is_affirmation(lowered: str) -> bool:
    cleaned = re.sub(r"[^\w\s]", "", lowered).strip()
    if cleaned in CONFIRM_YES_PHRASES:
        return True
    words = cleaned.split()
    return len(words) <= 3 and any(phrase == cleaned for phrase in CONFIRM_YES_PHRASES)


def _is_negation(lowered: str) -> bool:
    cleaned = re.sub(r"[^\w\s]", "", lowered).strip()
    if cleaned in CONFIRM_NO_PHRASES:
        return True
    words = cleaned.split()
    return len(words) <= 3 and any(phrase == cleaned for phrase in CONFIRM_NO_PHRASES)


def _extract_party(text: str) -> Optional[str]:
    lowered = text.lower()

    # 1. Explicit Hinglish postposition patterns: "<Name> ko/ne/ka/ke/ki/se"
    hinglish_patterns = [
        r"\b([a-z]+(?:\s+[a-z]+)?)\s+(?:ko|ne|ka|ke|ki|se)\b",
        r"\b(?:for|to|from)\s+([a-z]+(?:\s+[a-z]+)?)\b",
        r"\bdoes\s+([a-z]+(?:\s+[a-z]+)?)\s+owe\b",
        r"\b([a-z]+(?:\s+[a-z]+)?)\s+(?:paid|owes|gave|took|bought)\b",
    ]
    for pattern in hinglish_patterns:
        for match in re.finditer(pattern, lowered):
            candidate_words = [
                w for w in match.group(1).split()
                if w not in NON_PARTY_WORDS and w not in COMMON_ITEMS
            ]
            if candidate_words:
                return clean_customer_name(" ".join(candidate_words[:2]))

    # 2. Fallback: look for non-keyword, non-number, non-item alpha tokens
    tokens = re.findall(r"[a-z]+", lowered)
    leftover = [
        t for t in tokens
        if t not in NON_PARTY_WORDS and t not in COMMON_ITEMS and len(t) >= 2
    ]
    if leftover:
        return clean_customer_name(" ".join(leftover[:2]))
    return None


def _extract_item(text: str, party: Optional[str]) -> str:
    lowered = text.lower()
    party_tokens = set(party.lower().split()) if party else set()

    # Look for "ka/for <item>"
    for match in re.finditer(r"\b(?:ka|ke|ki|for|of)\s+([a-z]+(?:\s+[a-z]+)?)\b", lowered):
        words = [
            w for w in match.group(1).split()
            if w not in party_tokens and w not in NON_PARTY_WORDS
        ]
        if words:
            return " ".join(words[:2])

    tokens = re.findall(r"[a-z]+", lowered)
    items = [t for t in tokens if t in COMMON_ITEMS and t not in party_tokens]
    return " ".join(items[:2])


def _maybe_llm_extract(text: str, language: str, settings: Settings) -> Optional[ExtractedIntent]:
    """Optional Pro-mode LLM extractor; gracefully returns None if key/endpoint is absent."""
    if settings.l2_mode != "pro":
        return None
    if not settings.llm_api_key:
        return None
    if not settings.llm_base_url:
        return None

    prompt = (
        "Extract JSON with keys party (string or null), type "
        "(credit_given|payment_received|query|undo), amount (int), item (string) "
        f"from this Indian shopkeeper utterance ({language}): {text}"
    )
    payload = json.dumps({
        "model": settings.llm_model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
    }).encode("utf-8")

    req = url_request.Request(
        settings.llm_base_url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.llm_api_key}",
        },
        method="POST",
    )
    try:
        with url_request.urlopen(req, timeout=3.0) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return ExtractedIntent(
            party=clean_customer_name(parsed["party"]) if parsed.get("party") else None,
            type=parsed.get("type", "credit_given"),
            amount=int(parsed.get("amount", 0)),
            item=str(parsed.get("item", "")),
        )
    except (url_error.URLError, KeyError, ValueError, TimeoutError):
        return None


def extract_intent_and_entities(
    text: str,
    language: str,
    settings: Optional[Settings] = None,
    has_pending: bool = False,
) -> ExtractedIntent:
    """Rule-based NLU for kirana voice ledger commands with optional Pro LLM hook."""
    lowered = text.lower().strip()
    amount = normalize_spoken_number(text, language)

    if has_pending and amount == 0:
        if _is_affirmation(lowered):
            return ExtractedIntent(party=None, type="confirm_yes", amount=0, item="")
        if _is_negation(lowered):
            return ExtractedIntent(party=None, type="confirm_no", amount=0, item="")

    # Check Undo / Correction first (e.g., "last entry galat tha, 150 kar do")
    undo_markers = [
        "undo", "last entry", "pichli entry", "pichla entry", "hatao", "wapas lo",
        "delete last", "galat tha", "galat entry", "galti se",
    ]
    if any(m in lowered for m in undo_markers) or (
        "galat" in lowered and ("kar do" in lowered or "change" in lowered or amount > 0)
    ):
        return ExtractedIntent(party=None, type="undo", amount=amount, item="")

    # Check Query / Balance / Daily Total
    daily_markers = ["aaj ka", "today", "daily total", "total aaj", "din bhar", "end of day"]
    query_markers = [
        "how much", "kitna", "kitne", "hisaab", "hisab", "balance", "baki", "baaki",
        "owe", "owes", "total", "batao", "check", "dena hai", "lena hai", "summary",
    ]
    if any(m in lowered for m in query_markers) or any(m in lowered for m in daily_markers):
        is_daily = any(m in lowered for m in daily_markers)
        party = None if is_daily else _extract_party(text)
        return ExtractedIntent(
            party=party,
            type="query",
            amount=0,
            item="",
            is_daily_query=is_daily,
        )

    # Check Payment Received vs Credit Given (word-boundary matched to avoid substring hits like "rupay" -> "pay")
    payment_patterns = [
        r"\bpayment\b", r"\bpaid\b", r"\bpay\b", r"\breceive\b", r"\breceived\b",
        r"\bjama\b", r"\bvasool\b", r"\bchukaya\b", r"\bwapas kiye\b", r"\bwapas diya\b",
        r"\bne diya\b", r"\bne diye\b", r"\bde diya\b", r"\bde diye\b",
        r"\bse mile\b", r"\bmila\b", r"\bmile\b", r"\baaye\b", r"\bclear\b",
    ]
    credit_patterns = [
        r"\bcredit\b", r"\budhaar\b", r"\budhar\b", r"\blikh\b", r"\blikho\b",
        r"\bkhata\b", r"\bkhate\b", r"\badd\b", r"\bgive\b", r"\bgave\b",
        r"\ble gaya\b", r"\ble gaye\b", r"\bliya\b", r"\bliye\b", r"\bdaal do\b",
    ]

    if any(re.search(p, lowered) for p in payment_patterns):
        intent_type = "payment_received"
    elif any(re.search(p, lowered) for p in credit_patterns):
        intent_type = "credit_given"
    else:
        intent_type = "credit_given"

    party = _extract_party(text)
    item = _extract_item(text, party)

    # Optional Pro LLM upgrade when configured
    if settings and settings.l2_mode == "pro":
        if not settings.llm_api_key:
            return ExtractedIntent(
                party=party,
                type=intent_type,
                amount=amount,
                item=item,
                llm_note="key not set",
            )
        llm_res = _maybe_llm_extract(text, language, settings)
        if llm_res is not None:
            return llm_res

    return ExtractedIntent(
        party=party,
        type=intent_type,
        amount=amount,
        item=item,
    )
