"""Durable record of completed messages."""
import sqlite3
from pathlib import Path

class State:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.execute("""CREATE TABLE IF NOT EXISTS completed (
            account TEXT NOT NULL, mailbox TEXT NOT NULL, validity TEXT NOT NULL,
            uid TEXT NOT NULL, PRIMARY KEY (account, mailbox, validity, uid))""")
        self.connection.commit()

    def contains(self, account: str, mailbox: str, validity: str, uid: str) -> bool:
        return self.connection.execute(
            "SELECT 1 FROM completed WHERE account=? AND mailbox=? AND validity=? AND uid=?",
            (account, mailbox, validity, uid)).fetchone() is not None

    def add(self, account: str, mailbox: str, validity: str, uid: str) -> None:
        with self.connection:
            self.connection.execute("INSERT OR IGNORE INTO completed VALUES (?, ?, ?, ?)",
                                    (account, mailbox, validity, uid))

    def close(self) -> None:
        self.connection.close()
