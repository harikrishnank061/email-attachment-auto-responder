"""Bounded, local-only attachment storage."""
from email.message import Message
from pathlib import Path
import os
import re
import tempfile

def save_attachment(part: Message, folder: Path, key: str, index: int,
                    max_bytes: int, allowed_extensions: frozenset[str]) -> Path:
    original = part.get_filename()
    if not original:
        raise ValueError("Attachment has no filename")
    # Treat both Windows and POSIX separators as untrusted path components.
    name = original.replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")
    if not name or name in {".", ".."}:
        raise ValueError("Unsafe attachment filename")
    if Path(name).suffix.lower() not in allowed_extensions:
        raise ValueError(f"Attachment type is not allowed: {name}")
    payload = part.get_payload(decode=True)
    if payload is None or len(payload) > max_bytes:
        raise ValueError(f"Attachment is empty or exceeds size limit: {name}")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{key}_{index}_{name}"
    if target.exists():
        return target
    fd, temporary = tempfile.mkstemp(prefix=".download-", dir=folder)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(payload)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return target
