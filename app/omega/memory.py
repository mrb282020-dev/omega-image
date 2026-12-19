"""Conversation memory (per user) and long-term notes. Plain SQLite, no embeddings."""
from .config import get_settings
from .db import execute, run


def add_message(user_id: str, role: str, content: str) -> None:
    run("INSERT INTO messages(user_id,role,content) VALUES(?,?,?)", (user_id, role, content[:20000]))


def recent_messages(user_id: str, limit: int = 0) -> list:
    limit = limit or get_settings().history_messages
    rows = execute(
        "SELECT role,content FROM messages WHERE user_id=? ORDER BY id DESC LIMIT ?",
        (user_id, limit),
    )
    return list(reversed(rows))


def clear_history(user_id: str) -> None:
    run("DELETE FROM messages WHERE user_id=?", (user_id,))


def add_note(user_id: str, content: str) -> int:
    run("INSERT INTO notes(user_id,content) VALUES(?,?)", (user_id, content[:2000]))
    return execute("SELECT max(id) AS i FROM notes")[0]["i"]


def search_notes(user_id: str, query: str, limit: int = 10) -> list:
    like = "%" + query.replace("%", "").replace("_", "") + "%"
    return execute(
        "SELECT id,content,created_at FROM notes WHERE user_id=? AND content LIKE ? "
        "ORDER BY id DESC LIMIT ?",
        (user_id, like, limit),
    )


def all_notes(user_id: str, limit: int = 20) -> list:
    return execute(
        "SELECT id,content FROM notes WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)
    )
