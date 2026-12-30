
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager


class Database:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._init()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path, timeout=20)
        conn.row_factory = sqlite3.Row

        try:
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init(self):
        with self.connect() as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL DEFAULT '',
                    user_id TEXT NOT NULL DEFAULT '',
                    profile_status TEXT NOT NULL DEFAULT 'Not checked',
                    game_status TEXT NOT NULL DEFAULT 'Not checked',
                    checked_at TEXT NOT NULL DEFAULT '',
                    display_name TEXT NOT NULL DEFAULT '',
                    created_at_roblox TEXT NOT NULL DEFAULT '',
                    tags TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    last_detail TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            con.execute("""
                CREATE TABLE IF NOT EXISTS check_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_id INTEGER NOT NULL,
                    checked_at TEXT NOT NULL,
                    status TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY(account_id) REFERENCES accounts(id) ON DELETE CASCADE
                )
            """)
            con.execute(
                "CREATE INDEX IF NOT EXISTS idx_accounts_user_id ON accounts(user_id)"
            )
            con.execute(
                "CREATE INDEX IF NOT EXISTS idx_accounts_username ON accounts(username)"
            )

    @staticmethod
    def now():
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    def add_account(self, username="", user_id="", notes="", tags="", ignore_duplicate=False):
        username, user_id = username.strip(), str(user_id).strip()

        if not username and not user_id:
            raise ValueError("Username hoặc User ID là bắt buộc.")

        with self.connect() as con:
            if user_id:
                existing = con.execute(
                    "SELECT id FROM accounts WHERE user_id=?", (user_id,)
                ).fetchone()
            else:
                existing = con.execute(
                    "SELECT id FROM accounts WHERE lower(username)=lower(?)",
                    (username,)
                ).fetchone()

            if existing:
                if ignore_duplicate:
                    return existing["id"]
                raise ValueError("Tài khoản đã tồn tại.")

            now = self.now()
            cur = con.execute("""
                INSERT INTO accounts(username,user_id,notes,tags,created_at,updated_at)
                VALUES(?,?,?,?,?,?)
            """, (username, user_id, notes, tags, now, now))

            return cur.lastrowid

    def update_account(self, account_id, username, user_id, tags, notes):
        with self.connect() as con:
            con.execute("""
                UPDATE accounts
                SET username=?, user_id=?, tags=?, notes=?, updated_at=?
                WHERE id=?
            """, (username, user_id, tags, notes, self.now(), account_id))

    def delete_accounts(self, ids):
        with self.connect() as con:
            con.executemany(
                "DELETE FROM accounts WHERE id=?",
                [(i,) for i in ids]
            )

    def get_account(self, account_id):
        with self.connect() as con:
            row = con.execute(
                "SELECT * FROM accounts WHERE id=?", (account_id,)
            ).fetchone()
            return dict(row) if row else None

    def list_accounts(self):
        with self.connect() as con:
            rows = con.execute(
                "SELECT * FROM accounts ORDER BY id DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def apply_check_result(self, account_id, result):
        now = self.now()

        with self.connect() as con:
            old = con.execute(
                "SELECT username,user_id FROM accounts WHERE id=?",
                (account_id,)
            ).fetchone()

            if not old:
                return

            username = result.get("username") or old["username"]
            user_id = str(result.get("user_id") or old["user_id"])
            status = result.get("status", "Unknown")
            detail = result.get("detail", "")

            con.execute("""
                UPDATE accounts
                SET username=?, user_id=?, profile_status=?, checked_at=?,
                    display_name=?, created_at_roblox=?, last_detail=?, updated_at=?
                WHERE id=?
            """, (
                username,
                user_id,
                status,
                now,
                result.get("display_name", ""),
                result.get("created", ""),
                detail,
                now,
                account_id
            ))

            con.execute("""
                INSERT INTO check_history(account_id,checked_at,status,detail)
                VALUES(?,?,?,?)
            """, (account_id, now, status, detail))

    def set_game_status(self, account_id, status):
        with self.connect() as con:
            con.execute(
                "UPDATE accounts SET game_status=?, updated_at=? WHERE id=?",
                (status, self.now(), account_id)
            )

    def history(self, account_id):
        with self.connect() as con:
            rows = con.execute(
                "SELECT * FROM check_history WHERE account_id=? ORDER BY id DESC",
                (account_id,)
            ).fetchall()
            return [dict(r) for r in rows]
