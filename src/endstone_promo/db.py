import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS codes (
    code          TEXT PRIMARY KEY,
    expires_at    INTEGER,
    max_hours     REAL,
    required_rank TEXT,
    forbidden_rank TEXT,
    created_by    TEXT,
    created_at    INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS code_items (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    code  TEXT NOT NULL,
    item  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS code_items_code ON code_items(code);
CREATE TABLE IF NOT EXISTS redemptions (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    code    TEXT NOT NULL,
    xuid    TEXT NOT NULL,
    name    TEXT NOT NULL,
    at      INTEGER NOT NULL,
    UNIQUE(code, xuid)
);
CREATE TABLE IF NOT EXISTS playtime (
    xuid        TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    seconds     INTEGER NOT NULL DEFAULT 0,
    first_join  INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS referral_codes (
    xuid  TEXT PRIMARY KEY,
    name  TEXT NOT NULL,
    code  TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS referral_uses (
    invitee_xuid TEXT PRIMARY KEY,
    inviter_xuid TEXT NOT NULL,
    at           INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS pending_rewards (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    xuid  TEXT NOT NULL,
    item  TEXT NOT NULL,
    note  TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS pending_xuid ON pending_rewards(xuid);
"""

REF_INVITER = "@ref_inviter"
REF_INVITEE = "@ref_invitee"


@dataclass
class Code:
    code: str
    expires_at: int | None
    max_hours: float | None
    required_rank: str | None
    forbidden_rank: str | None
    created_by: str | None
    created_at: int


class Storage:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.executescript(SCHEMA)
        self._db.commit()

    def close(self) -> None:
        self._db.commit()
        self._db.close()

    # ---- codes ----

    @staticmethod
    def _code(row) -> Code:
        return Code(
            row["code"], row["expires_at"], row["max_hours"], row["required_rank"],
            row["forbidden_rank"], row["created_by"], row["created_at"],
        )

    def get_code(self, code: str) -> Code | None:
        row = self._db.execute("SELECT * FROM codes WHERE code = ?", (code,)).fetchone()
        return self._code(row) if row else None

    def list_codes(self) -> list[Code]:
        return [self._code(r) for r in self._db.execute("SELECT * FROM codes ORDER BY created_at")]

    def create_code(self, code: Code) -> None:
        self._db.execute(
            "INSERT INTO codes(code, expires_at, max_hours, required_rank, forbidden_rank, created_by, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code.code, code.expires_at, code.max_hours, code.required_rank, code.forbidden_rank,
             code.created_by, code.created_at),
        )
        self._db.commit()

    def delete_code(self, code: str) -> None:
        self._db.execute("DELETE FROM codes WHERE code = ?", (code,))
        self._db.execute("DELETE FROM code_items WHERE code = ?", (code,))
        self._db.commit()

    def add_item(self, code: str, item_json: str) -> None:
        self._db.execute("INSERT INTO code_items(code, item) VALUES (?, ?)", (code, item_json))
        self._db.commit()

    def clear_items(self, code: str) -> None:
        self._db.execute("DELETE FROM code_items WHERE code = ?", (code,))
        self._db.commit()

    def items(self, code: str) -> list[str]:
        return [r["item"] for r in self._db.execute("SELECT item FROM code_items WHERE code = ? ORDER BY id", (code,))]

    # ---- redemptions ----

    def has_redeemed(self, code: str, xuid: str) -> bool:
        return self._db.execute(
            "SELECT 1 FROM redemptions WHERE code = ? AND xuid = ?", (code, xuid)
        ).fetchone() is not None

    def add_redemption(self, code: str, xuid: str, name: str) -> None:
        self._db.execute(
            "INSERT OR IGNORE INTO redemptions(code, xuid, name, at) VALUES (?, ?, ?, ?)",
            (code, xuid, name, int(time.time())),
        )
        self._db.commit()

    def redemption_count(self, code: str) -> int:
        return self._db.execute("SELECT COUNT(*) FROM redemptions WHERE code = ?", (code,)).fetchone()[0]

    def log(self, target: str | None, limit: int = 15) -> list[sqlite3.Row]:
        if target:
            cur = self._db.execute(
                "SELECT * FROM redemptions WHERE code = ? OR name = ? COLLATE NOCASE ORDER BY id DESC LIMIT ?",
                (target.upper(), target, limit),
            )
        else:
            cur = self._db.execute("SELECT * FROM redemptions ORDER BY id DESC LIMIT ?", (limit,))
        return cur.fetchall()

    # ---- playtime ----

    def touch_player(self, xuid: str, name: str) -> None:
        self._db.execute(
            "INSERT INTO playtime(xuid, name, seconds, first_join) VALUES (?, ?, 0, ?) "
            "ON CONFLICT(xuid) DO UPDATE SET name = excluded.name",
            (xuid, name, int(time.time())),
        )
        self._db.commit()

    def add_playtime(self, xuids: list[str], seconds: int) -> None:
        self._db.executemany("UPDATE playtime SET seconds = seconds + ? WHERE xuid = ?", [(seconds, x) for x in xuids])
        self._db.commit()

    def playtime(self, xuid: str) -> int:
        row = self._db.execute("SELECT seconds FROM playtime WHERE xuid = ?", (xuid,)).fetchone()
        return row["seconds"] if row else 0

    # ---- referral ----

    def referral_code_of(self, xuid: str) -> str | None:
        row = self._db.execute("SELECT code FROM referral_codes WHERE xuid = ?", (xuid,)).fetchone()
        return row["code"] if row else None

    def set_referral_code(self, xuid: str, name: str, code: str) -> None:
        self._db.execute("INSERT OR IGNORE INTO referral_codes(xuid, name, code) VALUES (?, ?, ?)", (xuid, name, code))
        self._db.commit()

    def referral_owner(self, code: str) -> tuple[str, str] | None:
        row = self._db.execute("SELECT xuid, name FROM referral_codes WHERE code = ?", (code,)).fetchone()
        return (row["xuid"], row["name"]) if row else None

    def has_used_referral(self, invitee_xuid: str) -> bool:
        return self._db.execute(
            "SELECT 1 FROM referral_uses WHERE invitee_xuid = ?", (invitee_xuid,)
        ).fetchone() is not None

    def add_referral_use(self, invitee_xuid: str, inviter_xuid: str) -> None:
        self._db.execute(
            "INSERT OR IGNORE INTO referral_uses(invitee_xuid, inviter_xuid, at) VALUES (?, ?, ?)",
            (invitee_xuid, inviter_xuid, int(time.time())),
        )
        self._db.commit()

    # ---- pending rewards ----

    def add_pending(self, xuid: str, item_json: str, note: str) -> None:
        self._db.execute("INSERT INTO pending_rewards(xuid, item, note) VALUES (?, ?, ?)", (xuid, item_json, note))
        self._db.commit()

    def pop_pending(self, xuid: str) -> list[tuple[str, str]]:
        rows = self._db.execute("SELECT id, item, note FROM pending_rewards WHERE xuid = ?", (xuid,)).fetchall()
        if rows:
            self._db.execute("DELETE FROM pending_rewards WHERE xuid = ?", (xuid,))
            self._db.commit()
        return [(r["item"], r["note"]) for r in rows]
