"""Local Obsidian vault storage and lightweight retrieval for JARVIS."""

import json
import os
import re
import threading
import unicodedata
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path, PurePosixPath

from core.config import APP_DIR


_LOCK = threading.RLock()
_VAULT_CONFIG_FILE = "jarvis_memory.json"
_MEMORY_FOLDER = "Notas_JARVIS"
_SESSIONS_FOLDER = "Sesiones"
_MAX_NOTE_BYTES = 200_000
_MAX_CONTEXT_CHARS = 10_000
_MAX_CONTEXT_NOTES = 5
_MAX_LIST_NOTES = 500
_ALLOWED_NOTE_FOLDERS = {_MEMORY_FOLDER, _SESSIONS_FOLDER, "JARVISBuild"}


def _config_file():
    local_app_data = os.environ.get("LOCALAPPDATA")
    root = Path(local_app_data) if local_app_data else Path.home() / ".local" / "share"
    return root / "SMR WinUtil" / _VAULT_CONFIG_FILE


def _dotenv_vault_path():
    env_path = os.environ.get("OBSIDIAN_VAULT_PATH")
    if env_path:
        return env_path

    dotenv_path = Path(APP_DIR) / ".env"
    try:
        lines = dotenv_path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return ""
    except OSError as exc:
        raise RuntimeError(f"No se pudo leer .env: {exc}") from exc

    for line in lines:
        key, separator, value = line.partition("=")
        if separator and key.strip() == "OBSIDIAN_VAULT_PATH":
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            return os.path.expandvars(value)
    return ""


def _configured_path():
    config_file = _config_file()
    try:
        with config_file.open("r", encoding="utf-8") as source:
            config = json.load(source)
    except FileNotFoundError:
        config = {}
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"No se pudo leer la configuración de Obsidian: {exc}") from exc

    stored_path = config.get("vault_path")
    raw_path = stored_path if isinstance(stored_path, str) and stored_path.strip() else (
        _dotenv_vault_path() or "obsidian_memory"
    )
    path = Path(os.path.expandvars(raw_path)).expanduser()
    if not path.is_absolute():
        path = Path(APP_DIR) / path
    return path


def _is_within(root, path):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _ensure_child_directory(vault, name):
    directory = vault / name
    if directory.is_symlink():
        raise RuntimeError(f"La carpeta {name} no puede ser un enlace simbólico.")
    directory.mkdir(exist_ok=True)
    resolved = directory.resolve(strict=True)
    if not _is_within(vault, resolved):
        raise RuntimeError(f"La carpeta {name} está fuera de la bóveda.")
    return directory


def _ensure_vault(path=None):
    vault = (path or _configured_path()).expanduser()
    vault.mkdir(parents=True, exist_ok=True)
    vault = vault.resolve(strict=True)
    if not vault.is_dir():
        raise RuntimeError("La ruta configurada para Obsidian no es una carpeta.")

    _ensure_child_directory(vault, ".obsidian")
    _ensure_child_directory(vault, _MEMORY_FOLDER)
    _ensure_child_directory(vault, _SESSIONS_FOLDER)
    return vault


def connect_obsidian_vault(vault_path):
    if not isinstance(vault_path, str) or not vault_path.strip():
        raise ValueError("Indica una ruta para la bóveda de Obsidian.")
    try:
        requested_path = Path(os.path.expandvars(vault_path.strip())).expanduser()
        if not requested_path.is_absolute():
            requested_path = Path(APP_DIR) / requested_path
        vault = _ensure_vault(requested_path)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"No se pudo preparar la bóveda indicada: {exc}") from exc

    config_file = _config_file()
    with _LOCK:
        config_file.parent.mkdir(parents=True, exist_ok=True)
        temporary_file = config_file.with_name(config_file.name + ".tmp")
        temporary_file.write_text(
            json.dumps({"vault_path": str(vault)}, ensure_ascii=False),
            encoding="utf-8",
        )
        os.replace(temporary_file, config_file)
    return {
        "configured": True,
        "vault_name": vault.name,
        "vault_path": str(vault),
        "folders": [_MEMORY_FOLDER, _SESSIONS_FOLDER],
    }


def disconnect_obsidian_vault():
    config_file = _config_file()
    with _LOCK:
        try:
            config_file.unlink()
        except FileNotFoundError:
            pass
    return obsidian_memory_status()


def obsidian_memory_status():
    with _LOCK:
        vault = _ensure_vault()
    return {
        "configured": True,
        "vault_name": vault.name,
        "vault_path": str(vault),
        "folders": [_MEMORY_FOLDER, _SESSIONS_FOLDER],
    }


def _safe_note_path(vault, relative_path):
    if not isinstance(relative_path, str) or not relative_path.strip() or "\x00" in relative_path:
        raise ValueError("La ruta de la nota no es válida.")
    normalized = relative_path.replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    if (
        len(parts) < 2
        or parts[0] not in _ALLOWED_NOTE_FOLDERS
        or any(part in ("", ".", "..") for part in parts)
        or not parts[-1].lower().endswith(".md")
    ):
        raise ValueError("La ruta debe apuntar a una nota Markdown de JARVIS.")

    note = vault.joinpath(*parts)
    if note.is_symlink():
        raise ValueError("No se pueden abrir notas que sean enlaces simbólicos.")
    resolved = note.resolve(strict=True)
    if not _is_within(vault, resolved) or not resolved.is_file():
        raise ValueError("La nota indicada no está disponible dentro de la bóveda.")
    return resolved


def _note_paths(vault):
    paths = []
    for folder_name in (_MEMORY_FOLDER, _SESSIONS_FOLDER, "JARVISBuild"):
        folder = vault / folder_name
        if folder.is_symlink() or not folder.is_dir():
            continue
        for path in folder.rglob("*.md"):
            if path.is_symlink() or not path.is_file():
                continue
            try:
                resolved = path.resolve(strict=True)
                if _is_within(vault, resolved) and resolved.stat().st_size <= _MAX_NOTE_BYTES:
                    paths.append(resolved)
            except OSError:
                continue
            if len(paths) >= _MAX_LIST_NOTES:
                return paths
    return paths


def _parse_frontmatter(text):
    match = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.DOTALL)
    if not match:
        return {}, text

    metadata = {}
    for line in match.group(1).splitlines():
        key, separator, value = line.partition(":")
        if not separator:
            continue
        value = value.strip()
        try:
            metadata[key.strip()] = json.loads(value)
        except json.JSONDecodeError:
            metadata[key.strip()] = value.strip('"\'')
    return metadata, text[match.end():]


def _relative_note_path(vault, note):
    return note.relative_to(vault).as_posix()


def list_obsidian_notes(limit=20):
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("El límite debe ser un entero positivo.")
    with _LOCK:
        vault = _ensure_vault()
        paths = _note_paths(vault)

    entries = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            metadata, body = _parse_frontmatter(text)
            title = metadata.get("titulo") or next(
                (line.lstrip("# ").strip() for line in body.splitlines() if line.startswith("# ")),
                path.stem.replace("_", " "),
            )
            preview = re.sub(r"(?m)^#+\s*", "", body).strip()
            entries.append({
                "path": _relative_note_path(vault, path),
                "title": str(title)[:120],
                "fecha": str(metadata.get("fecha", "")),
                "modelo": str(metadata.get("modelo", "")),
                "tags": metadata.get("tags", []),
                "preview": preview[:360],
                "modified": path.stat().st_mtime,
            })
        except OSError as exc:
            raise RuntimeError(f"No se pudo leer una nota de Obsidian: {exc}") from exc

    entries.sort(key=lambda entry: entry["modified"], reverse=True)
    return entries[:min(limit, _MAX_LIST_NOTES)]


def read_obsidian_note(relative_path):
    with _LOCK:
        vault = _ensure_vault()
        note = _safe_note_path(vault, relative_path)
    try:
        if note.stat().st_size > _MAX_NOTE_BYTES:
            raise ValueError("La nota supera el tamaño máximo de previsualización.")
        text = note.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise RuntimeError(f"No se pudo leer la nota: {exc}") from exc
    metadata, body = _parse_frontmatter(text)
    return {
        "path": _relative_note_path(vault, note),
        "title": str(metadata.get("titulo") or note.stem.replace("_", " "))[:120],
        "content": body[:_MAX_NOTE_BYTES],
        "tags": metadata.get("tags", []),
    }


def open_obsidian_note(relative_path):
    with _LOCK:
        vault = _ensure_vault()
        note = _safe_note_path(vault, relative_path)
    try:
        opener = getattr(os, "startfile", None)
        if opener is not None:
            opener(str(note))
        elif not webbrowser.open(note.as_uri()):
            raise RuntimeError("No hay una aplicación asociada para abrir la nota.")
    except (OSError, RuntimeError) as exc:
        raise RuntimeError(f"No se pudo abrir la nota: {exc}") from exc
    return {"opened": True, "path": _relative_note_path(vault, note)}


def _terms(text):
    return set(re.findall(r"\w{3,}", text.casefold()))


def find_relevant_obsidian_notes(query, limit=_MAX_CONTEXT_NOTES):
    if not isinstance(query, str):
        raise ValueError("La consulta de memoria debe ser texto.")
    query_terms = _terms(query)
    if not query_terms:
        return {"content": "", "files": []}

    with _LOCK:
        vault = _ensure_vault()
        paths = _note_paths(vault)

    matches = []
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise RuntimeError(f"No se pudo consultar la nota de Obsidian: {exc}") from exc
        metadata, body = _parse_frontmatter(text)
        searchable = f"{metadata.get('titulo', '')}\n{body}"
        note_terms = _terms(searchable)
        score = len(query_terms.intersection(note_terms))
        if score:
            matches.append((score, path.stat().st_mtime, path, body.strip()))

    matches.sort(key=lambda item: (item[0], item[1]), reverse=True)
    selected = matches[:min(limit, _MAX_CONTEXT_NOTES)]
    snippets = []
    files = []
    remaining = _MAX_CONTEXT_CHARS
    for _score, _modified, path, body in selected:
        relative = _relative_note_path(vault, path)
        snippet = body[-min(remaining, 3500):]
        if not snippet:
            continue
        snippets.append(f"Nota: {relative}\n{snippet}")
        files.append({"path": relative, "title": path.stem.replace("_", " ")})
        remaining -= len(snippet)
        if remaining <= 0:
            break
    return {"content": "\n\n---\n\n".join(snippets), "files": files}


def _slug(value, fallback):
    normalized = unicodedata.normalize("NFKD", str(value))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return slug[:72] or fallback


def _validated_metadata(metadata):
    if not isinstance(metadata, dict):
        raise ValueError("El modelo no devolvió los metadatos de la nota.")
    title = re.sub(r"\s+", " ", str(metadata.get("title", "")).strip())[:120]
    summary = str(metadata.get("summary", "")).strip()
    raw_tags = metadata.get("tags")
    if not title or not summary or not isinstance(raw_tags, list):
        raise ValueError("El modelo no devolvió un título, resumen y etiquetas válidos.")

    tags = ["jarvis", "memoria"]
    for raw_tag in raw_tags:
        tag = _slug(raw_tag, "")
        if tag and tag not in tags:
            tags.append(tag)
        if len(tags) == 3:
            break
    if len(tags) < 3:
        raise ValueError("El modelo debe generar tres etiquetas distintas.")
    return {"title": title, "summary": summary, "tags": tags}


def _frontmatter(metadata, model, now):
    return (
        "---\n"
        f"fecha: {json.dumps(now.strftime('%Y-%m-%d %H:%M'), ensure_ascii=False)}\n"
        f"modelo: {json.dumps(model, ensure_ascii=False)}\n"
        f"titulo: {json.dumps(metadata['title'], ensure_ascii=False)}\n"
        f"tags: {json.dumps(metadata['tags'], ensure_ascii=False)}\n"
        "---\n\n"
    )


def _atomic_write(path, content):
    temporary_path = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        temporary_path.write_text(content, encoding="utf-8", newline="\n")
        os.replace(temporary_path, path)
    finally:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass


def save_obsidian_memory(content, model, metadata_generator):
    if not isinstance(content, str) or not content.strip():
        raise ValueError("No hay contenido para guardar en Obsidian.")
    if len(content) > 30_000:
        raise ValueError("El contenido supera el límite de 30 000 caracteres.")
    if not isinstance(model, str) or not model.strip() or len(model) > 120:
        raise ValueError("Selecciona un modelo local válido.")

    metadata = _validated_metadata(metadata_generator(content.strip(), model, "memory"))
    now = datetime.now().astimezone()
    vault = _ensure_vault()
    note_dir = _ensure_child_directory(vault, _MEMORY_FOLDER)
    filename = f"{now.strftime('%Y%m%d-%H%M%S')}-{_slug(metadata['title'], 'memoria')}.md"
    note_path = note_dir / filename
    with _LOCK:
        if note_path.exists() or note_path.is_symlink():
            note_path = note_dir / f"{now.strftime('%Y%m%d-%H%M%S-%f')}-{_slug(metadata['title'], 'memoria')}.md"
        body = (
            _frontmatter(metadata, model.strip(), now)
            + f"# {metadata['title']}\n\n{metadata['summary']}\n\n"
            + "## Fragmento guardado\n\n"
            + content.strip()
            + "\n"
        )
        _atomic_write(note_path, body)
    return {
        "saved": True,
        "note": _relative_note_path(vault, note_path),
        "vault_name": vault.name,
        "title": metadata["title"],
        "tags": metadata["tags"],
    }


def archive_obsidian_session(conversation_id, content, model, metadata_generator):
    if not isinstance(conversation_id, str) or not conversation_id.strip():
        raise ValueError("La sesión no tiene un identificador válido.")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("La sesión no contiene mensajes para archivar.")
    if len(content) > 60_000:
        raise ValueError("La conversación supera el límite para resumirla.")
    if not isinstance(model, str) or not model.strip() or len(model) > 120:
        raise ValueError("Selecciona un modelo local válido.")

    metadata = _validated_metadata(metadata_generator(content.strip(), model, "archive"))
    now = datetime.now().astimezone()
    vault = _ensure_vault()
    sessions_dir = _ensure_child_directory(vault, _SESSIONS_FOLDER)
    note_path = sessions_dir / f"{now.strftime('%Y-%m-%d')}.md"
    marker = f"<!-- jarvis-session:{conversation_id} -->"
    with _LOCK:
        if note_path.is_symlink():
            raise RuntimeError("La nota diaria no puede ser un enlace simbólico.")
        existing = note_path.read_text(encoding="utf-8") if note_path.exists() else ""
        if marker in existing:
            return {
                "saved": True,
                "already_archived": True,
                "note": _relative_note_path(vault, note_path),
                "vault_name": vault.name,
                "title": metadata["title"],
                "tags": metadata["tags"],
            }
        section = (
            f"\n\n## {now.strftime('%H:%M')} · {metadata['title']}\n\n"
            f"{marker}\n\n{metadata['summary']}\n\n"
            + " ".join(f"#{tag}" for tag in metadata["tags"])
            + "\n"
        )
        if existing:
            content_to_write = existing.rstrip() + section
        else:
            content_to_write = (
                _frontmatter(metadata, model.strip(), now)
                + f"# Sesiones de {now.strftime('%Y-%m-%d')}"
                + section
                + "\n"
            )
        _atomic_write(note_path, content_to_write)
    return {
        "saved": True,
        "already_archived": False,
        "note": _relative_note_path(vault, note_path),
        "vault_name": vault.name,
        "title": metadata["title"],
        "tags": metadata["tags"],
    }
