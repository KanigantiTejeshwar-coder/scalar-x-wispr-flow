import json
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional

from .matcher import clean_customer_name, phonetic_key


@contextmanager
def get_connection(db_path: str) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: str) -> None:
    with get_connection(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                phonetic_key TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                customer_id INTEGER,
                party TEXT NOT NULL,
                action_type TEXT NOT NULL,
                amount INTEGER NOT NULL,
                signed_delta INTEGER NOT NULL,
                item TEXT DEFAULT '',
                raw_text TEXT DEFAULT '',
                is_reverted INTEGER DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (customer_id) REFERENCES customers(id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pending_actions (
                session_id TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS session_state (
                session_id TEXT PRIMARY KEY,
                low_confidence_streak INTEGER DEFAULT 0,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)


def list_customer_names(db_path: str) -> List[str]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT name FROM customers ORDER BY id ASC").fetchall()
        return [row["name"] for row in rows]


def get_or_create_customer(db_path: str, name: str) -> int:
    canonical = clean_customer_name(name)
    pkey = phonetic_key(canonical)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id FROM customers WHERE LOWER(name) = LOWER(?)",
            (canonical,),
        ).fetchone()
        if row:
            return int(row["id"])
        cur = conn.execute(
            "INSERT INTO customers (name, phonetic_key) VALUES (?, ?)",
            (canonical, pkey),
        )
        return int(cur.lastrowid)


def seed_customer(db_path: str, name: str) -> int:
    """Register a known customer without adding a financial entry."""
    return get_or_create_customer(db_path, name)


def record_transaction(
    db_path: str,
    session_id: str,
    party: str,
    action_type: str,
    amount: int,
    item: str = "",
    raw_text: str = "",
) -> int:
    customer_id = get_or_create_customer(db_path, party)
    canonical_party = clean_customer_name(party)
    signed_delta = amount if action_type == "credit_given" else -amount

    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO ledger (
                session_id, customer_id, party, action_type,
                amount, signed_delta, item, raw_text, is_reverted
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (session_id, customer_id, canonical_party, action_type, amount, signed_delta, item, raw_text),
        )
        return int(cur.lastrowid)


def get_customer_balance(db_path: str, party: str) -> int:
    canonical = clean_customer_name(party)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT COALESCE(SUM(signed_delta), 0) AS balance
            FROM ledger
            WHERE LOWER(party) = LOWER(?) AND is_reverted = 0
            """,
            (canonical,),
        ).fetchone()
        return int(row["balance"]) if row else 0


def get_all_customer_balances(db_path: str) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT party, COALESCE(SUM(signed_delta), 0) AS balance, COUNT(*) AS entries
            FROM ledger
            WHERE is_reverted = 0
            GROUP BY LOWER(party)
            ORDER BY balance DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]


def get_session_entry_count(db_path: str, session_id: str) -> int:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM ledger WHERE session_id = ? AND is_reverted = 0",
            (session_id,),
        ).fetchone()
        return int(row["cnt"]) if row else 0


def get_daily_totals(db_path: str) -> Dict[str, int]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN action_type = 'credit_given' THEN amount ELSE 0 END), 0) AS credit_total,
                COALESCE(SUM(CASE WHEN action_type = 'payment_received' THEN amount ELSE 0 END), 0) AS payment_total,
                COALESCE(SUM(signed_delta), 0) AS net_total,
                COUNT(*) AS entry_count
            FROM ledger
            WHERE is_reverted = 0 AND DATE(created_at) = DATE('now')
            """
        ).fetchone()
        return dict(row) if row else {
            "credit_total": 0,
            "payment_total": 0,
            "net_total": 0,
            "entry_count": 0,
        }


def _find_latest_entry(conn: sqlite3.Connection, session_id: Optional[str]) -> Optional[sqlite3.Row]:
    if session_id:
        row = conn.execute(
            "SELECT * FROM ledger WHERE session_id = ? AND is_reverted = 0 ORDER BY id DESC LIMIT 1",
            (session_id,),
        ).fetchone()
        if row:
            return row
    return conn.execute(
        "SELECT * FROM ledger WHERE is_reverted = 0 ORDER BY id DESC LIMIT 1"
    ).fetchone()


def undo_last_entry(db_path: str, session_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        row = _find_latest_entry(conn, session_id)
        if not row:
            return None
        conn.execute("UPDATE ledger SET is_reverted = 1 WHERE id = ?", (row["id"],))
        return dict(row)


def correct_last_entry(
    db_path: str, new_amount: int, session_id: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        row = _find_latest_entry(conn, session_id)
        if not row:
            return None
        new_delta = new_amount if row["action_type"] == "credit_given" else -new_amount
        conn.execute(
            "UPDATE ledger SET amount = ?, signed_delta = ? WHERE id = ?",
            (new_amount, new_delta, row["id"]),
        )
        updated = dict(row)
        updated["old_amount"] = row["amount"]
        updated["amount"] = new_amount
        updated["signed_delta"] = new_delta
        return updated


def get_ledger_snapshot(
    db_path: str, session_id: Optional[str] = None, limit: int = 5
) -> List[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        if session_id:
            rows = conn.execute(
                """
                SELECT id, session_id, party, action_type AS type, amount,
                       signed_delta, item, created_at AS timestamp
                FROM ledger
                WHERE is_reverted = 0 AND session_id = ?
                ORDER BY id DESC LIMIT ?
                """,
                (session_id, limit),
            ).fetchall()
            if not rows:
                rows = conn.execute(
                    """
                    SELECT id, session_id, party, action_type AS type, amount,
                           signed_delta, item, created_at AS timestamp
                    FROM ledger
                    WHERE is_reverted = 0
                    ORDER BY id DESC LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, session_id, party, action_type AS type, amount,
                       signed_delta, item, created_at AS timestamp
                FROM ledger
                WHERE is_reverted = 0
                ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()

        result = [dict(row) for row in rows]

    for item_dict in result:
        item_dict["balance"] = get_customer_balance(db_path, item_dict["party"])
    return result


def save_pending_action(
    db_path: str, session_id: str, payload: Dict[str, Any], reason: str
) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO pending_actions (session_id, payload_json, reason)
            VALUES (?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                payload_json = excluded.payload_json,
                reason = excluded.reason,
                created_at = CURRENT_TIMESTAMP
            """,
            (session_id, json.dumps(payload), reason),
        )


def get_pending_action(db_path: str, session_id: str) -> Optional[Dict[str, Any]]:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT payload_json, reason FROM pending_actions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if not row:
            return None
        data = json.loads(row["payload_json"])
        data["reason"] = row["reason"]
        return data


def clear_pending_action(db_path: str, session_id: str) -> None:
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM pending_actions WHERE session_id = ?", (session_id,))


def get_low_conf_streak(db_path: str, session_id: str) -> int:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT low_confidence_streak FROM session_state WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        return int(row["low_confidence_streak"]) if row else 0


def increment_low_conf_streak(db_path: str, session_id: str) -> int:
    current = get_low_conf_streak(db_path, session_id) + 1
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO session_state (session_id, low_confidence_streak)
            VALUES (?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                low_confidence_streak = excluded.low_confidence_streak,
                updated_at = CURRENT_TIMESTAMP
            """,
            (session_id, current),
        )
    return current


def reset_low_conf_streak(db_path: str, session_id: str) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO session_state (session_id, low_confidence_streak)
            VALUES (?, 0)
            ON CONFLICT(session_id) DO UPDATE SET
                low_confidence_streak = 0,
                updated_at = CURRENT_TIMESTAMP
            """,
            (session_id,),
        )
