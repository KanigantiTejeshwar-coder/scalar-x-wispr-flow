from typing import Any, Dict, List, Optional

from .config import Settings
from .ledger import (
    clear_pending_action,
    correct_last_entry,
    get_customer_balance,
    get_daily_totals,
    get_ledger_snapshot,
    get_pending_action,
    get_session_entry_count,
    increment_low_conf_streak,
    list_customer_names,
    record_transaction,
    reset_low_conf_streak,
    save_pending_action,
    undo_last_entry,
)
from .matcher import clean_customer_name, match_customer
from .nlu import ExtractedIntent, extract_intent_and_entities
from .numbers import normalize_spoken_number


def _is_hi(lang: str) -> bool:
    return lang.lower().startswith("hi")


def _reply(lang: str, hi_text: str, en_text: str) -> str:
    return hi_text if _is_hi(lang) else en_text


def _should_confirm_transaction(
    db_path: str,
    session_id: str,
    amount: int,
    is_new_customer: bool,
    settings: Settings,
) -> bool:
    """Confirm on first session entry, new customer, or large amount."""
    if get_session_entry_count(db_path, session_id) == 0:
        return True
    if is_new_customer:
        return True
    if amount > settings.large_amount_threshold:
        return True
    return False


def _commit_and_reply(
    db_path: str,
    session_id: str,
    lang: str,
    party: str,
    action_type: str,
    amount: int,
    item: str,
    raw_text: str,
) -> Dict[str, Any]:
    record_transaction(db_path, session_id, party, action_type, amount, item, raw_text)
    balance = get_customer_balance(db_path, party)
    if action_type == "credit_given":
        reply_text = _reply(
            lang,
            f"{party} ke {amount} udhaar likh diye, kul {balance} baki.",
            f"Added {amount} credit for {party}; balance is {balance}.",
        )
    else:
        reply_text = _reply(
            lang,
            f"{party} ke {amount} jama ho gaye, baki {balance} hain.",
            f"Recorded {amount} payment from {party}; balance is {balance}.",
        )
    return {
        "reply_text": reply_text,
        "language": lang,
        "action": action_type,
        "needs_confirmation": False,
        "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
    }


def _ask_confirmation(
    db_path: str,
    session_id: str,
    lang: str,
    party: str,
    action_type: str,
    amount: int,
    item: str,
    raw_text: str,
    reason: str = "confirm_entry",
) -> Dict[str, Any]:
    save_pending_action(
        db_path,
        session_id,
        {
            "party": party,
            "action_type": action_type,
            "amount": amount,
            "item": item,
            "raw_text": raw_text,
        },
        reason=reason,
    )
    if action_type == "credit_given":
        reply_text = _reply(
            lang,
            f"{party} ke {amount} rupay udhaar likhun? Haan ya nahi boliye.",
            f"Save {amount} credit for {party}? Say yes or no.",
        )
    else:
        reply_text = _reply(
            lang,
            f"{party} ke {amount} rupay jama likhun? Haan ya nahi boliye.",
            f"Save {amount} payment from {party}? Say yes or no.",
        )
    return {
        "reply_text": reply_text,
        "language": lang,
        "action": action_type,
        "needs_confirmation": True,
        "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
    }


def _resolve_ambiguous_reply(
    text: str, candidates: List[str]
) -> Optional[str]:
    lowered = text.lower().strip()
    for cand in candidates:
        if cand.lower() in lowered:
            return cand
    # Match surname or unique token inside candidates
    tokens = lowered.split()
    matched = [
        cand for cand in candidates
        if any(tok in cand.lower().split() for tok in tokens)
    ]
    if len(matched) == 1:
        return matched[0]
    match = match_customer(text, candidates)
    if match.status in {"exact", "fuzzy"} and match.matched_name:
        return match.matched_name
    return None


def _handle_query(
    db_path: str,
    session_id: str,
    lang: str,
    intent: ExtractedIntent,
) -> Dict[str, Any]:
    if intent.is_daily_query:
        totals = get_daily_totals(db_path)
        reply_text = _reply(
            lang,
            f"Aaj {totals['credit_total']} udhaar aur {totals['payment_total']} jama hue.",
            f"Today: {totals['credit_total']} credit and {totals['payment_total']} payments.",
        )
        return {
            "reply_text": reply_text,
            "language": lang,
            "action": "query",
            "needs_confirmation": False,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    if not intent.party:
        reply_text = _reply(
            lang,
            "Kis grahak ka hisaab dekhna hai, naam boliye.",
            "Please say the customer name to check balance.",
        )
        return {
            "reply_text": reply_text,
            "language": lang,
            "action": "query",
            "needs_confirmation": True,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    existing = list_customer_names(db_path)
    match = match_customer(intent.party, existing)
    if match.status == "ambiguous":
        save_pending_action(
            db_path,
            session_id,
            {"action_type": "query", "candidates": match.candidates},
            reason="ambiguous_query",
        )
        opts = " ya ".join(match.candidates[:2]) if _is_hi(lang) else " or ".join(match.candidates[:2])
        reply_text = _reply(
            lang,
            f"Kaunse grahak: {opts}?",
            f"Which customer: {opts}?",
        )
        return {
            "reply_text": reply_text,
            "language": lang,
            "action": "query",
            "needs_confirmation": True,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    target_party = match.matched_name or clean_customer_name(intent.party)
    if match.status == "new":
        reply_text = _reply(
            lang,
            f"{target_party} ka koi udhaar khata nahi mila.",
            f"No ledger entries found for {target_party}.",
        )
    else:
        balance = get_customer_balance(db_path, target_party)
        reply_text = _reply(
            lang,
            f"{target_party} par kul {balance} rupay baki hain.",
            f"{target_party} owes {balance} rupees.",
        )

    return {
        "reply_text": reply_text,
        "language": lang,
        "action": "query",
        "needs_confirmation": False,
        "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
    }


def _handle_undo(
    db_path: str,
    session_id: str,
    lang: str,
    intent: ExtractedIntent,
) -> Dict[str, Any]:
    if intent.amount > 0:
        updated = correct_last_entry(db_path, intent.amount, session_id=session_id)
        if not updated:
            reply_text = _reply(
                lang,
                "Badalne ke liye koi pichli entry nahi mili.",
                "No recent entry found to update.",
            )
            return {
                "reply_text": reply_text,
                "language": lang,
                "action": "undo",
                "needs_confirmation": False,
                "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
            }
        balance = get_customer_balance(db_path, updated["party"])
        reply_text = _reply(
            lang,
            f"{updated['party']} ki entry {intent.amount} kar di, baki {balance}.",
            f"Updated {updated['party']} entry to {intent.amount}; balance {balance}.",
        )
        return {
            "reply_text": reply_text,
            "language": lang,
            "action": "undo",
            "needs_confirmation": False,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    reverted = undo_last_entry(db_path, session_id=session_id)
    if not reverted:
        reply_text = _reply(
            lang,
            "Hatane ke liye koi pichli entry nahi mili.",
            "No recent entry found to undo.",
        )
    else:
        reply_text = _reply(
            lang,
            f"{reverted['party']} ki {reverted['amount']} rupay entry hata di.",
            f"Undid {reverted['party']} entry of {reverted['amount']}.",
        )
    return {
        "reply_text": reply_text,
        "language": lang,
        "action": "undo",
        "needs_confirmation": False,
        "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
    }


def process_converse(
    session_id: str,
    text: str,
    language: str,
    confidence: float,
    settings: Settings,
) -> Dict[str, Any]:
    """Run the full dialogue turn: mock, low-confidence guard, pending resolution, NLU, ledger."""
    lang = language or "hi"
    db_path = settings.db_path

    if settings.mock_mode:
        return {
            "reply_text": _reply(
                lang,
                "Mock mode: Ramesh ke 250 udhaar likh diye.",
                "Mock mode: Added 250 credit for Ramesh.",
            ),
            "language": lang,
            "action": "credit_given",
            "needs_confirmation": False,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    # 1. Low-confidence guard: ask to repeat once, then offer typed fallback
    if confidence < settings.low_confidence_threshold:
        streak = increment_low_conf_streak(db_path, session_id)
        if streak == 1:
            reply_text = _reply(
                lang,
                "Awaaz saaf nahi thi, ek baar phir boliye.",
                "Voice was unclear, please repeat once.",
            )
        else:
            reply_text = _reply(
                lang,
                "Awaaz clear nahi hai, neeche type karke bhejein.",
                "Still unclear, please use the typed fallback.",
            )
        return {
            "reply_text": reply_text,
            "language": lang,
            "action": "query",
            "needs_confirmation": True,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    reset_low_conf_streak(db_path, session_id)
    pending = get_pending_action(db_path, session_id)
    intent = extract_intent_and_entities(
        text, lang, settings=settings, has_pending=pending is not None
    )

    # 2. Handle pending confirmation / clarification if active
    if pending:
        reason = pending.get("reason", "")

        if intent.type == "confirm_yes" and reason == "confirm_entry":
            clear_pending_action(db_path, session_id)
            return _commit_and_reply(
                db_path,
                session_id,
                lang,
                pending["party"],
                pending["action_type"],
                pending["amount"],
                pending.get("item", ""),
                pending.get("raw_text", text),
            )

        if intent.type == "confirm_no":
            clear_pending_action(db_path, session_id)
            return {
                "reply_text": _reply(
                    lang,
                    "Theek hai, entry cancel kar di gayi.",
                    "Okay, cancelled that entry.",
                ),
                "language": lang,
                "action": pending.get("action_type", "query"),
                "needs_confirmation": False,
                "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
            }

        if reason in {"ambiguous_customer", "ambiguous_query"}:
            resolved = _resolve_ambiguous_reply(text, pending.get("candidates", []))
            if resolved:
                clear_pending_action(db_path, session_id)
                if reason == "ambiguous_query":
                    balance = get_customer_balance(db_path, resolved)
                    return {
                        "reply_text": _reply(
                            lang,
                            f"{resolved} par kul {balance} rupay baki hain.",
                            f"{resolved} owes {balance} rupees.",
                        ),
                        "language": lang,
                        "action": "query",
                        "needs_confirmation": False,
                        "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
                    }
                if pending["amount"] > settings.large_amount_threshold or get_session_entry_count(db_path, session_id) == 0:
                    return _ask_confirmation(
                        db_path,
                        session_id,
                        lang,
                        resolved,
                        pending["action_type"],
                        pending["amount"],
                        pending.get("item", ""),
                        pending.get("raw_text", text),
                    )
                return _commit_and_reply(
                    db_path,
                    session_id,
                    lang,
                    resolved,
                    pending["action_type"],
                    pending["amount"],
                    pending.get("item", ""),
                    pending.get("raw_text", text),
                )

        if reason == "missing_amount":
            amt = normalize_spoken_number(text, lang)
            if amt > 0:
                clear_pending_action(db_path, session_id)
                intent = ExtractedIntent(
                    party=pending["party"],
                    type=pending["action_type"],
                    amount=amt,
                    item=pending.get("item", ""),
                )
        elif reason == "missing_party" and intent.party:
            clear_pending_action(db_path, session_id)
            intent = ExtractedIntent(
                party=intent.party,
                type=pending["action_type"],
                amount=pending["amount"],
                item=pending.get("item", ""),
            )
        else:
            # New unrelated command supersedes stale pending confirmation
            clear_pending_action(db_path, session_id)

    # 3. Route Undo / Query
    if intent.type == "undo":
        return _handle_undo(db_path, session_id, lang, intent)

    if intent.type == "query":
        return _handle_query(db_path, session_id, lang, intent)

    if intent.type in {"confirm_yes", "confirm_no"}:
        return {
            "reply_text": _reply(
                lang,
                "Abhi koi entry confirm karne ke liye nahi hai.",
                "Nothing is waiting for confirmation right now.",
            ),
            "language": lang,
            "action": "query",
            "needs_confirmation": False,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    # 4. Validate party and amount for credit_given / payment_received
    if intent.amount <= 0:
        if intent.party:
            save_pending_action(
                db_path,
                session_id,
                {
                    "party": intent.party,
                    "action_type": intent.type,
                    "item": intent.item,
                },
                reason="missing_amount",
            )
        return {
            "reply_text": _reply(
                lang,
                "Kitne rupay likhne hain, rakam boliye.",
                "How much is the amount? Please say the number.",
            ),
            "language": lang,
            "action": intent.type,
            "needs_confirmation": True,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    if not intent.party:
        save_pending_action(
            db_path,
            session_id,
            {
                "action_type": intent.type,
                "amount": intent.amount,
                "item": intent.item,
            },
            reason="missing_party",
        )
        return {
            "reply_text": _reply(
                lang,
                "Kis grahak ke naam likhna hai, naam boliye.",
                "Which customer is this entry for?",
            ),
            "language": lang,
            "action": intent.type,
            "needs_confirmation": True,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    # 5. Match customer fuzzily & phonetically
    existing_customers = list_customer_names(db_path)
    match = match_customer(intent.party, existing_customers)

    if match.status == "ambiguous":
        save_pending_action(
            db_path,
            session_id,
            {
                "candidates": match.candidates,
                "action_type": intent.type,
                "amount": intent.amount,
                "item": intent.item,
                "raw_text": text,
            },
            reason="ambiguous_customer",
        )
        opts = " ya ".join(match.candidates[:2]) if _is_hi(lang) else " or ".join(match.candidates[:2])
        return {
            "reply_text": _reply(
                lang,
                f"Do naam mile: {opts}, kaun hain?",
                f"Did you mean {opts}?",
            ),
            "language": lang,
            "action": intent.type,
            "needs_confirmation": True,
            "ledger_snapshot": get_ledger_snapshot(db_path, session_id),
        }

    resolved_party = match.matched_name or clean_customer_name(intent.party)
    is_new_customer = match.status == "new"

    if _should_confirm_transaction(db_path, session_id, intent.amount, is_new_customer, settings):
        return _ask_confirmation(
            db_path,
            session_id,
            lang,
            resolved_party,
            intent.type,
            intent.amount,
            intent.item,
            text,
        )

    return _commit_and_reply(
        db_path,
        session_id,
        lang,
        resolved_party,
        intent.type,
        intent.amount,
        intent.item,
        text,
    )
