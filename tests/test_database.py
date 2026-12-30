import tempfile
import unittest
from pathlib import Path
from src.database.db import Database

class DatabaseTests(unittest.TestCase):
    def test_add_and_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "test.sqlite3")
            account_id = db.add_account("sample_user", "12345", "note", "test")
            row = db.get_account(account_id)
            self.assertEqual(row["username"], "sample_user")
            self.assertEqual(row["user_id"], "12345")

    def test_check_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "test.sqlite3")
            account_id = db.add_account("sample_user")
            db.apply_check_result(account_id, {"status": "Profile OK", "user_id": "99", "username": "sample_user"})
            self.assertEqual(db.get_account(account_id)["profile_status"], "Profile OK")
            self.assertEqual(len(db.history(account_id)), 1)

if __name__ == "__main__":
    unittest.main()
