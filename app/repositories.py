import sqlite3
from typing import Any
from uuid import uuid4

from app.database import decode_json, encode_json
from app.schemas import CaseUploadRequest, UserCreate


def ensure_user(connection: sqlite3.Connection, user_id: str) -> None:
    # The MVP accepts anonymous users so the frontend can start without signup.
    connection.execute(
        """
        INSERT OR IGNORE INTO users (user_id, name, role, preferences)
        VALUES (?, ?, ?, ?)
        """,
        (user_id, "Anonymous", "personal_user", "{}"),
    )
    connection.execute(
        """
        INSERT OR IGNORE INTO memory_store (user_id)
        VALUES (?)
        """,
        (user_id,),
    )


def create_user(connection: sqlite3.Connection, payload: UserCreate) -> None:
    connection.execute(
        """
        INSERT INTO users (user_id, name, role, preferences)
        VALUES (?, ?, ?, ?)
        """,
        (payload.user_id, payload.name, payload.role, encode_json(payload.preferences)),
    )
    connection.execute("INSERT INTO memory_store (user_id) VALUES (?)", (payload.user_id,))


def create_case(connection: sqlite3.Connection, payload: CaseUploadRequest) -> str:
    ensure_user(connection, payload.user_id)
    case_id = f"case_{uuid4().hex}"
    connection.execute(
        """
        INSERT INTO cases (case_id, title, url, source, skills, summary, media, metadata)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            case_id,
            payload.title,
            str(payload.url),
            payload.source,
            encode_json(payload.skills),
            payload.summary,
            encode_json(payload.media),
            encode_json(payload.metadata),
        ),
    )
    return case_id


def list_cases(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = connection.execute("SELECT * FROM cases ORDER BY created_at DESC").fetchall()
    return [_case_from_row(row) for row in rows]


def get_case(connection: sqlite3.Connection, case_id: str) -> dict[str, Any] | None:
    row = connection.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
    return _case_from_row(row) if row else None


def create_feedback(
    connection: sqlite3.Connection,
    user_id: str,
    case_id: str,
    score: int,
    remark: str | None,
) -> str:
    ensure_user(connection, user_id)
    feedback_id = f"feedback_{uuid4().hex}"
    connection.execute(
        """
        INSERT INTO feedback (feedback_id, user_id, case_id, score, remark)
        VALUES (?, ?, ?, ?, ?)
        """,
        (feedback_id, user_id, case_id, score, remark),
    )
    return feedback_id


def feedback_score_by_case(connection: sqlite3.Connection, user_id: str) -> dict[str, int]:
    rows = connection.execute(
        """
        SELECT case_id, AVG(score) AS avg_score
        FROM feedback
        WHERE user_id = ?
        GROUP BY case_id
        """,
        (user_id,),
    ).fetchall()
    return {row["case_id"]: int(row["avg_score"]) for row in rows}


def get_memory(connection: sqlite3.Connection, user_id: str) -> dict[str, Any]:
    ensure_user(connection, user_id)
    row = connection.execute(
        "SELECT * FROM memory_store WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    return {
        "user_id": user_id,
        "short_term_session": decode_json(row["short_term_session"], {}),
        "long_term_profile": decode_json(row["long_term_profile"], {}),
        "feedback_memory": decode_json(row["feedback_memory"], []),
        "preference_memory": decode_json(row["preference_memory"], {}),
    }


def update_memory(connection: sqlite3.Connection, user_id: str, memory: dict[str, Any]) -> None:
    ensure_user(connection, user_id)
    connection.execute(
        """
        UPDATE memory_store
        SET short_term_session = ?,
            long_term_profile = ?,
            feedback_memory = ?,
            preference_memory = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE user_id = ?
        """,
        (
            encode_json(memory.get("short_term_session", {})),
            encode_json(memory.get("long_term_profile", {})),
            encode_json(memory.get("feedback_memory", [])),
            encode_json(memory.get("preference_memory", {})),
            user_id,
        ),
    )


def create_event(
    connection: sqlite3.Connection,
    event_type: str,
    payload: dict[str, Any],
    user_id: str | None = None,
) -> str:
    event_id = f"event_{uuid4().hex}"
    connection.execute(
        """
        INSERT INTO events (event_id, user_id, event_type, payload)
        VALUES (?, ?, ?, ?)
        """,
        (event_id, user_id, event_type, encode_json(payload)),
    )
    return event_id


def _case_from_row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "case_id": row["case_id"],
        "title": row["title"],
        "url": row["url"],
        "source": row["source"],
        "skills": decode_json(row["skills"], []),
        "summary": row["summary"],
        "media": decode_json(row["media"], []),
        "metadata": decode_json(row["metadata"], {}),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
