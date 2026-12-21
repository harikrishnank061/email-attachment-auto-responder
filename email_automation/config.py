from dataclasses import dataclass
from pathlib import Path
import os

@dataclass(frozen=True)
class Config:
    account: str
    password: str
    imap_host: str
    smtp_host: str
    smtp_port: int
    attachment_dir: Path
    state_db: Path
    max_attachment_bytes: int
    allowed_extensions: frozenset[str]
    mailbox: str = "INBOX"

def from_env() -> Config:
    account = os.getenv("EMAIL_ACCOUNT", "").strip()
    password = os.getenv("EMAIL_APP_PASSWORD", "").strip()
    if not account or not password:
        raise ValueError("Set EMAIL_ACCOUNT and EMAIL_APP_PASSWORD in the environment")
    extensions = frozenset(value.strip().lower() for value in os.getenv(
        "ALLOWED_EXTENSIONS", ".pdf,.png,.jpg,.jpeg,.txt,.docx"
    ).split(",") if value.strip())
    if not extensions or any(not value.startswith(".") for value in extensions):
        raise ValueError("ALLOWED_EXTENSIONS must contain dot-prefixed extensions")
    max_bytes = int(os.getenv("MAX_ATTACHMENT_BYTES", "10485760"))
    if max_bytes <= 0:
        raise ValueError("MAX_ATTACHMENT_BYTES must be positive")
    return Config(account, password, os.getenv("IMAP_HOST", "imap.gmail.com"),
                  os.getenv("SMTP_HOST", "smtp.gmail.com"), int(os.getenv("SMTP_PORT", "465")),
                  Path(os.getenv("ATTACHMENT_DIR", "attachments")),
                  Path(os.getenv("STATE_DB", "data/state.sqlite3")), max_bytes, extensions)
