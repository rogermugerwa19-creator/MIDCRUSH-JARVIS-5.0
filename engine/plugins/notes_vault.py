"""Local Notes Vault plugin.

Stores plain-text Markdown notes under the current Windows user's LocalAppData.
No network account is required. Notes are never deleted by this plugin.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path

PLUGIN = {
    "name": "notes_vault",
    "description": (
        "Create, list, search and read the user's private local Markdown notes. "
        "Use when asked to save an idea, remember project details, find a note, "
        "or read a saved note. Notes stay on this Windows device; this plugin "
        "does not sync them to cloud services or delete notes."
    ),
    "tier": "core",
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "operation": {
                "type": "STRING",
                "enum": ["create", "list", "search", "read"],
                "description": "Notes Vault action.",
            },
            "title": {"type": "STRING", "description": "Title for a new note or exact title to read."},
            "content": {"type": "STRING", "description": "Markdown text for a new note."},
            "query": {"type": "STRING", "description": "Text to search in note titles and contents."},
        },
        "required": ["operation"],
    },
}

_MAX_NOTES = 500
_MAX_NOTE_BYTES = 128_000
_SAFE = re.compile(r"[^a-z0-9]+")


def _root() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise RuntimeError("Notes Vault requires Windows LOCALAPPDATA.")
    path = Path(local) / "MIDCRUSH-JARVIS" / "notes"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _slug(title: str) -> str:
    slug = _SAFE.sub("-", title.casefold()).strip("-")[:70].strip("-")
    if not slug:
        raise ValueError("The note title must contain letters or numbers.")
    return slug


def _notes():
    root = _root()
    return sorted(root.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)


def _create(parameters: dict) -> str:
    title = str(parameters.get("title") or "").strip()
    content = str(parameters.get("content") or "").strip()
    if not title or len(title) > 120:
        return "A note title must contain 1–120 characters."
    if not content or len(content.encode("utf-8")) > _MAX_NOTE_BYTES:
        return "Note content must be non-empty and no larger than 128 KB."
    files = _notes()
    if len(files) >= _MAX_NOTES:
        return "The Notes Vault has reached its 500-note limit."
    root = _root()
    base = _slug(title)
    target = root / f"{base}.md"
    suffix = 2
    while target.exists():
        target = root / f"{base}-{suffix}.md"
        suffix += 1
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    text = f"# {title}\n\n_Saved {stamp}_\n\n{content}\n"
    temp = target.with_suffix(".md.tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, target)
    return f"Saved note '{title}' locally. It is stored on this device at {target}."


def _list() -> str:
    files = _notes()
    if not files:
        return "The Notes Vault is empty."
    titles = []
    for path in files[:100]:
        try:
            first_line = path.read_text(encoding="utf-8").splitlines()[0]
            title = first_line[2:].strip() if first_line.startswith("# ") else path.stem
        except (OSError, IndexError):
            title = path.stem
        titles.append(f"- {title}")
    return "Saved notes:\n" + "\n".join(titles)


def _search(query: str) -> str:
    needle = query.strip().casefold()
    if not needle:
        return "Provide a search phrase for the Notes Vault."
    matches = []
    for path in _notes():
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if needle in path.stem.replace("-", " ").casefold() or needle in text.casefold():
            excerpt = " ".join(text.split())[:260]
            matches.append(f"- {path.stem.replace('-', ' ')}: {excerpt}")
        if len(matches) >= 20:
            break
    return "Matching notes:\n" + "\n".join(matches) if matches else "No notes matched that search."


def _read(title: str) -> str:
    title = title.strip()
    if not title:
        return "Provide the title of the note to read."
    files = _notes()
    exact = [p for p in files if p.stem.casefold() == _slug(title)]
    if not exact:
        matches = [p for p in files if _slug(title) in p.stem.casefold()]
        if len(matches) != 1:
            return "No unique note matched that title. Search the Notes Vault first."
        exact = matches
    content = exact[0].read_text(encoding="utf-8")
    if len(content.encode("utf-8")) > _MAX_NOTE_BYTES:
        return "That note exceeds the safe read limit."
    return content


def run(parameters: dict, player=None, session_memory=None) -> str:
    operation = str(parameters.get("operation") or "").strip().lower()
    try:
        if operation == "create":
            return _create(parameters)
        if operation == "list":
            return _list()
        if operation == "search":
            return _search(str(parameters.get("query") or ""))
        if operation == "read":
            return _read(str(parameters.get("title") or ""))
        return "Unknown Notes Vault operation."
    except Exception as exc:
        return f"Notes Vault could not complete {operation}: {exc}"
