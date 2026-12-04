"""Persistencia local de conversaciones y recuerdos de los asistentes."""

import json
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


_DATABASE_LOCK = threading.RLock()
_ASSISTANTS = {"jarvis", "claude", "openclaw", "hermes", "codex"}
_MAX_MESSAGE_LENGTH = 12000
_MAX_MEMORY_LENGTH = 5000
_SETTING_DEFAULTS = {
    "model": "",
    "language": "es-ES",
    "voice": "",
    "auto_speak": True,
    "address_as_amo": True,
    "memory_enabled": False,
}
_SETTING_STRING_LIMITS = {"model": 120, "language": 16, "voice": 256}


class ConversationNotFoundError(ValueError):
    """La conversación no existe o pertenece a otro asistente."""


def _database_path():
    local_app_data = os.environ.get("LOCALAPPDATA")
    root = Path(local_app_data) if local_app_data else Path.home() / ".local" / "share"
    return root / "SMR WinUtil" / "assistant_data.sqlite3"


def _validate_assistant(assistant):
    if assistant not in _ASSISTANTS:
        raise ValueError("Asistente no válido.")


@contextmanager
def _connection():
    with _DATABASE_LOCK:
        path = _database_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY,
                assistant TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS conversations_by_assistant
                ON conversations (assistant, updated_at DESC);
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS messages_by_conversation
                ON messages (conversation_id, id);
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                assistant TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS memories_by_assistant
                ON memories (assistant, id DESC);
            CREATE TABLE IF NOT EXISTS assistant_settings (
                assistant TEXT NOT NULL,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                PRIMARY KEY (assistant, key)
            );
            """
        )
        try:
            with connection:
                yield connection
        finally:
            connection.close()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_conversation(assistant, title="Nueva conversación"):
    _validate_assistant(assistant)
    if not isinstance(title, str):
        raise ValueError("El título debe ser texto.")
    title = title.strip()[:80] or "Nueva conversación"
    conversation_id = uuid.uuid4().hex
    timestamp = _now()
    with _connection() as connection:
        connection.execute(
            "INSERT INTO conversations (id, assistant, title, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (conversation_id, assistant, title, timestamp, timestamp),
        )
    return {
        "id": conversation_id,
        "title": title,
        "created_at": timestamp,
        "updated_at": timestamp,
    }


def list_conversations(assistant, limit=100):
    _validate_assistant(assistant)
    if not isinstance(limit, int) or limit < 1:
        raise ValueError("El límite debe ser un entero positivo.")
    with _connection() as connection:
        rows = connection.execute(
            "SELECT id, title, created_at, updated_at FROM conversations "
            "WHERE assistant = ? ORDER BY updated_at DESC, id DESC LIMIT ?",
            (assistant, min(limit, 500)),
        ).fetchall()
    return [dict(row) for row in rows]


def get_conversation(assistant, conversation_id):
    _validate_assistant(assistant)
    if not isinstance(conversation_id, str) or not conversation_id:
        return None
    with _connection() as connection:
        row = connection.execute(
            "SELECT id, title, created_at, updated_at FROM conversations "
            "WHERE id = ? AND assistant = ?",
            (conversation_id, assistant),
        ).fetchone()
        if row is None:
            return None
        messages = connection.execute(
            "SELECT role, content, created_at FROM messages "
            "WHERE conversation_id = ? ORDER BY id",
            (conversation_id,),
        ).fetchall()
    result = dict(row)
    result["messages"] = [dict(message) for message in messages]
    return result


def append_message(assistant, conversation_id, role, content):
    _validate_assistant(assistant)
    if role not in ("user", "assistant"):
        raise ValueError("El rol del mensaje no es válido.")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("El mensaje no puede estar vacío.")
    content = content.strip()
    if len(content) > _MAX_MESSAGE_LENGTH:
        raise ValueError("El mensaje supera el límite de caracteres.")
    timestamp = _now()
    with _connection() as connection:
        row = connection.execute(
            "SELECT title FROM conversations WHERE id = ? AND assistant = ?",
            (conversation_id, assistant),
        ).fetchone()
        if row is None:
            raise ConversationNotFoundError("La conversación no existe.")
        connection.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) "
            "VALUES (?, ?, ?, ?)",
            (conversation_id, role, content, timestamp),
        )
        title = row["title"]
        if role == "user" and title == "Nueva conversación":
            title = content.splitlines()[0][:80]
        connection.execute(
            "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
            (title, timestamp, conversation_id),
        )
    return {"id": conversation_id, "title": title, "updated_at": timestamp}


def delete_conversation(assistant, conversation_id):
    _validate_assistant(assistant)
    with _connection() as connection:
        cursor = connection.execute(
            "DELETE FROM conversations WHERE id = ? AND assistant = ?",
            (conversation_id, assistant),
        )
    return cursor.rowcount > 0


def list_memories(assistant, limit=100):
    _validate_assistant(assistant)
    if not isinstance(limit, int) or limit < 1:
        raise ValueError("El límite debe ser un entero positivo.")
    with _connection() as connection:
        rows = connection.execute(
            "SELECT id, content, created_at FROM memories "
            "WHERE assistant = ? ORDER BY id DESC LIMIT ?",
            (assistant, min(limit, 500)),
        ).fetchall()
    return [dict(row) for row in rows]


def save_memory(assistant, content):
    _validate_assistant(assistant)
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Escribe un recuerdo antes de guardarlo.")
    content = content.strip()
    if len(content) > _MAX_MEMORY_LENGTH:
        raise ValueError(f"Un recuerdo no puede superar {_MAX_MEMORY_LENGTH} caracteres.")
    timestamp = _now()
    with _connection() as connection:
        cursor = connection.execute(
            "INSERT INTO memories (assistant, content, created_at) VALUES (?, ?, ?)",
            (assistant, content, timestamp),
        )
        memory_id = cursor.lastrowid
    return {"id": memory_id, "content": content, "created_at": timestamp}


def delete_memory(assistant, memory_id):
    _validate_assistant(assistant)
    if not isinstance(memory_id, int):
        raise ValueError("Identificador de recuerdo no válido.")
    with _connection() as connection:
        cursor = connection.execute(
            "DELETE FROM memories WHERE id = ? AND assistant = ?",
            (memory_id, assistant),
        )
    return cursor.rowcount > 0


def memory_context(assistant, max_chars=12000):
    memories = list_memories(assistant, limit=100)
    entries = []
    length = 0
    for memory in memories:
        entry = memory["content"]
        if length + len(entry) > max_chars:
            break
        entries.append(entry)
        length += len(entry)
    return "\n".join(entries)


def get_assistant_settings(assistant):
    _validate_assistant(assistant)
    with _connection() as connection:
        rows = connection.execute(
            "SELECT key, value FROM assistant_settings WHERE assistant = ?",
            (assistant,),
        ).fetchall()
    settings = dict(_SETTING_DEFAULTS)
    for row in rows:
        if row["key"] not in _SETTING_DEFAULTS:
            continue
        try:
            settings[row["key"]] = json.loads(row["value"])
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"La configuración guardada para {row['key']} no es válida."
            ) from exc
    return settings


def save_assistant_settings(assistant, settings):
    _validate_assistant(assistant)
    if not isinstance(settings, dict) or not settings:
        raise ValueError("Indica al menos una preferencia para guardar.")

    normalized = {}
    for key, value in settings.items():
        if key not in _SETTING_DEFAULTS:
            raise ValueError(f"La preferencia {key!r} no está permitida.")
        if key in _SETTING_STRING_LIMITS:
            if not isinstance(value, str) or len(value) > _SETTING_STRING_LIMITS[key]:
                raise ValueError(f"El valor de {key} no es válido.")
            if key == "language" and value not in {
                "es-ES", "en-US", "fr-FR", "de-DE", "pt-BR",
            }:
                raise ValueError("El idioma seleccionado no está disponible.")
        elif not isinstance(value, bool):
            raise ValueError(f"El valor de {key} debe ser verdadero o falso.")
        normalized[key] = value

    with _connection() as connection:
        connection.executemany(
            "INSERT INTO assistant_settings (assistant, key, value) VALUES (?, ?, ?) "
            "ON CONFLICT (assistant, key) DO UPDATE SET value = excluded.value",
            [
                (assistant, key, json.dumps(value, ensure_ascii=False))
                for key, value in normalized.items()
            ],
        )
    return get_assistant_settings(assistant)
