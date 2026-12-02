"""
Core filesystem tools for reading, listing, writing, and searching resume files.

Supported read/search formats: PDF, DOCX, TXT.
All tool functions return JSON-serializable Python values.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
import re

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def _extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return path.read_text(encoding="utf-8", errors="replace")
    if suffix == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        from docx import Document
        doc = Document(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                paragraphs.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(paragraphs)
    raise ValueError(f"Unsupported file type: {suffix or '(no extension)'}")


def read_file(filepath: str) -> dict[str, Any]:
    """Extract text and metadata from a PDF, TXT, or DOCX file."""
    path = Path(filepath).expanduser()
    try:
        if not path.exists():
            return {"success": False, "error": "File not found", "filepath": str(path)}
        if not path.is_file():
            return {"success": False, "error": "Path is not a file", "filepath": str(path)}
        content = _extract_text(path)
        stat = path.stat()
        return {
            "success": True,
            "filepath": str(path.resolve()),
            "content": content,
            "metadata": {
                "name": path.name,
                "extension": path.suffix.lower(),
                "size_bytes": stat.st_size,
                "modified_date": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                "character_count": len(content),
            },
        }
    except Exception as exc:
        return {"success": False, "error": f"{type(exc).__name__}: {exc}", "filepath": str(path)}


def list_files(directory: str, extension: str | None = None) -> list[dict[str, Any]]:
    """List files (non-recursively) with optional extension filtering."""
    path = Path(directory).expanduser()
    if not path.exists():
        return [{"success": False, "error": "Directory not found", "directory": str(path)}]
    if not path.is_dir():
        return [{"success": False, "error": "Path is not a directory", "directory": str(path)}]
    ext = extension.lower() if extension else None
    if ext and not ext.startswith("."):
        ext = "." + ext
    results = []
    for item in sorted(path.iterdir(), key=lambda p: p.name.lower()):
        if item.is_file() and (ext is None or item.suffix.lower() == ext):
            stat = item.stat()
            results.append({
                "name": item.name,
                "filepath": str(item.resolve()),
                "extension": item.suffix.lower(),
                "size_bytes": stat.st_size,
                "modified_date": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
            })
    return results


def write_file(filepath: str, content: str) -> dict[str, Any]:
    """Write UTF-8 text, creating parent directories as required."""
    path = Path(filepath).expanduser()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return {
            "success": True,
            "filepath": str(path.resolve()),
            "bytes_written": path.stat().st_size,
        }
    except Exception as exc:
        return {"success": False, "error": f"{type(exc).__name__}: {exc}", "filepath": str(path)}


def search_in_file(filepath: str, keyword: str) -> dict[str, Any]:
    """Case-insensitive search with a short context window around each match."""
    if not keyword:
        return {"success": False, "error": "Keyword cannot be empty", "filepath": filepath}
    result = read_file(filepath)
    if not result.get("success"):
        return result
    content = result["content"]
    matches = []
    for match in re.finditer(re.escape(keyword), content, flags=re.IGNORECASE):
        start, end = match.span()
        left, right = max(0, start - 90), min(len(content), end + 90)
        matches.append({
            "match": content[start:end],
            "context": content[left:right].replace("\n", " ").strip(),
            "character_position": start,
        })
    return {
        "success": True,
        "filepath": result["filepath"],
        "keyword": keyword,
        "match_count": len(matches),
        "matches": matches,
    }
