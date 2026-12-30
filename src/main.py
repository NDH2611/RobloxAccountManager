from __future__ import annotations
import csv
import json
import logging
import os
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from pathlib import Path
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from .database.db import Database

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "logs"
DATA_DIR.mkdir(exist_ok=True)
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    filename=LOG_DIR / "app.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    encoding="utf-8"
)
logger = logging.getLogger("roblox-account-manager")

DEFAULT_SETTINGS = {
    "game_url": "https://www.roblox.com/games/",
    "auto_check_enabled": False,
    "auto_check_interval_hours": 24
}


class RobloxPublicAPI:
    """Chỉ truy vấn thông tin hồ sơ công khai; không xác thực đăng nhập."""
    USER_LOOKUP = "https://users.roblox.com/v1/usernames/users"
    USER_PROFILE = "https://users.roblox.com/v1/users/{}"

    @staticmethod
    def _request(url: str, method: str = "GET", payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {
            "User-Agent": "RobloxAccountManager/1.0 (local account organizer)",
            "Accept": "application/json",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = Request(url, data=data, headers=headers, method=method)
        with urlopen(req, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))

    def resolve_username(self, username: str):
        result = self._request(
            self.USER_LOOKUP,
            "POST",
            {"usernames": [username], "excludeBannedUsers": False}
        )
        rows = result.get("data", [])
        if not rows:
            return None
        return rows[0]

    def get_profile(self, user_id: str):
        return self._request(self.USER_PROFILE.format(user_id))

    def check(self, username: str = "", user_id: str = ""):
        try:
            resolved = None
            if user_id and str(user_id).isdigit():
                profile = self.get_profile(str(user_id))
                resolved = {"id": int(user_id), "name": profile.get("name", username)}
            elif username:
                resolved = self.resolve_username(username.strip())
                if not resolved:
                    return {
                        "status": "Not found",
                        "username": username,
                        "user_id": user_id,
                        "detail": "Roblox public username lookup không tìm thấy tài khoản."
                    }
                user_id = str(resolved["id"])
                profile = self.get_profile(user_id)
            else:
                return {"status": "Unknown", "detail": "Thiếu username và User ID."}

            banned = profile.get("isBanned")
            if banned is True:
                status = "Banned (API)"
            elif banned is False:
                status = "Profile OK"
            else:
                status = "Profile found"
            return {
                "status": status,
                "username": profile.get("name") or (resolved or {}).get("name", username),
                "user_id": str(profile.get("id", user_id)),
                "display_name": profile.get("displayName", ""),
                "created": profile.get("created", ""),
                "is_banned": banned,
                "detail": "Kết quả hồ sơ công khai; không xác nhận đăng nhập hoặc vào game."
            }
        except HTTPError as exc:
            if exc.code == 429:
                status = "Rate limited"
            elif exc.code in (401, 403):
                status = "API restricted"
            elif exc.code == 404:
                status = "Not found"
            else:
                status = f"HTTP {exc.code}"
            return {"status": status, "username": username, "user_id": user_id, "detail": str(exc)}
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            return {"status": "Unknown", "username": username, "user_id": user_id, "detail": str(exc)}
        except Exception as exc:
            logger.exception("Unexpected API check error")
            return {"status": "Unknown", "username": username, "user_id": user_id, "detail": str(exc)}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Roblox Account Manager")
        self.geometry("1200x720")
        self.minsize(950, 580)
        self.db = Database(DATA_DIR / "accounts.sqlite3")
        self.api = RobloxPublicAPI()
        self.settings_path = DATA_DIR / "settings.json"
        self.settings = self.load_settings()
        self._checking = False
        self._auto_thread = None
        self._build_ui()
        self.refresh()
        self.after(1500, self.start_scheduler)

    def load_settings(self):
        if self.settings_path.exists():
            try:
                data = json.loads(self.settings_path.read_text(encoding="utf-8"))
                return {**DEFAULT_SETTINGS, **data}
            except Exception:
                logger.exception("Cannot read settings")
        return DEFAULT_SETTINGS.copy()

    def save_settings(self):
        self.settings_path.write_text(json.dumps(self.settings, indent=2, ensure_ascii=False), encoding="utf-8")

    def _build_ui(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=27)
        style.configure("Title.TLabel", font=("Segoe UI", 17, "bold"))
        style.configure("Muted.TLabel", foreground="#555555")

        header = ttk.Frame(self, padding=(14, 12))
        header.pack(fill="x")
        ttk.Label(header, text="Roblox Account Manager", style="Title.TLabel").pack(side="left")
        self.summary = ttk.Label(header, text="", style="Muted.TLabel")
        self.summary.pack(side="right")

        toolbar = ttk.Frame(self, padding=(12, 4))
        toolbar.pack(fill="x")
        buttons = [
            ("Add account", self.add_account),
            ("Edit", self.edit_account),
            ("Delete", self.delete_account),
            ("Check selected", self.check_selected),
            ("Check all", self.check_all),
            ("Import CSV", self.import_csv),
            ("Export CSV", self.export_csv),
            ("Settings", self.open_settings),
        ]
        for label, command in buttons:
            ttk.Button(toolbar, text=label, command=command).pack(side="left", padx=3, pady=4)

        searchbar = ttk.Frame(self, padding=(12, 5))
        searchbar.pack(fill="x")
        ttk.Label(searchbar, text="Search:").pack(side="left")
        self.search_var = tk.StringVar()
        search = ttk.Entry(searchbar, textvariable=self.search_var, width=34)
        search.pack(side="left", padx=6)
        search.bind("<KeyRelease>", lambda _e: self.refresh())
        ttk.Label(searchbar, text="Filter:").pack(side="left", padx=(14, 3))
        self.filter_var = tk.StringVar(value="All")
        filter_box = ttk.Combobox(
            searchbar, textvariable=self.filter_var, state="readonly", width=20,
            values=["All", "Profile OK", "Banned (API)", "Not found", "Unknown", "Not checked"]
        )
        filter_box.pack(side="left")
        filter_box.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        columns = ("username", "user_id", "profile_status", "game_status", "checked_at", "tags", "notes")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", selectmode="extended")
        widths = {
            "username": 150, "user_id": 115, "profile_status": 140,
            "game_status": 145, "checked_at": 155, "tags": 130, "notes": 300
        }
        headings = {
            "username": "Username", "user_id": "User ID", "profile_status": "Profile status",
            "game_status": "Game status (manual)", "checked_at": "Last checked",
            "tags": "Tags", "notes": "Notes"
        }
        for col in columns:
            self.tree.heading(col, text=headings[col])
            self.tree.column(col, width=widths[col], minwidth=70, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=12, pady=(4, 8))
        self.tree.bind("<Double-1>", lambda _e: self.open_profile())

        bottom = ttk.Frame(self, padding=(12, 5, 12, 12))
        bottom.pack(fill="x")
        ttk.Button(bottom, text="Open Roblox profile", command=self.open_profile).pack(side="left", padx=3)
        ttk.Button(bottom, text="Open configured game", command=self.open_game).pack(side="left", padx=3)
        ttk.Button(bottom, text="Record game accessible", command=lambda: self.record_game("Accessible")).pack(side="left", padx=3)
        ttk.Button(bottom, text="Record game inaccessible", command=lambda: self.record_game("Inaccessible")).pack(side="left", padx=3)
        ttk.Button(bottom, text="Reset game status", command=lambda: self.record_game("Not checked")).pack(side="left", padx=3)
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(bottom, textvariable=self.status_var, style="Muted.TLabel").pack(side="right")

    def refresh(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        rows = self.db.list_accounts()
        query = self.search_var.get().strip().lower() if hasattr(self, "search_var") else ""
        filt = self.filter_var.get() if hasattr(self, "filter_var") else "All"
        for row in rows:
            values = [row[k] or "" for k in ("username", "user_id", "profile_status", "game_status", "checked_at", "tags", "notes")]
            if query and query not in " ".join(map(str, values)).lower():
                continue
            if filt != "All" and (row["profile_status"] or "Not checked") != filt:
                continue
            self.tree.insert("", "end", iid=str(row["id"]), values=values)
        total = len(rows)
        checked = sum(1 for r in rows if r["profile_status"] not in ("Not checked", "", None))
        banned = sum(1 for r in rows if r["profile_status"] == "Banned (API)")
        self.summary.config(text=f"Accounts: {total}   |   Checked: {checked}   |   Banned reported by API: {banned}")

    def selected_ids(self):
        return [int(x) for x in self.tree.selection()]

    def add_account(self):
        username = simpledialog.askstring("Add account", "Roblox username (optional):", parent=self)
        if username is None:
            return
        user_id = simpledialog.askstring("Add account", "Roblox User ID (optional):", parent=self)
        if user_id is None:
            return
        username, user_id = username.strip(), user_id.strip()
        if not username and not user_id:
            messagebox.showwarning("Missing data", "Nhập username hoặc User ID.")
            return
        notes = simpledialog.askstring("Notes", "Ghi chú (optional):", parent=self) or ""
        tags = simpledialog.askstring("Tags", "Tags, phân cách bằng dấu phẩy:", parent=self) or ""
        try:
            self.db.add_account(username, user_id, notes, tags)
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Cannot add account", str(exc))

    def edit_account(self):
        ids = self.selected_ids()
        if len(ids) != 1:
            messagebox.showinfo("Edit", "Chọn đúng một tài khoản.")
            return
        row = self.db.get_account(ids[0])
        if not row:
            return
        username = simpledialog.askstring("Edit", "Username:", initialvalue=row["username"] or "", parent=self)
        if username is None: return
        user_id = simpledialog.askstring("Edit", "User ID:", initialvalue=row["user_id"] or "", parent=self)
        if user_id is None: return
        tags = simpledialog.askstring("Edit", "Tags:", initialvalue=row["tags"] or "", parent=self)
        if tags is None: return
        notes = simpledialog.askstring("Edit", "Notes:", initialvalue=row["notes"] or "", parent=self)
        if notes is None: return
        self.db.update_account(ids[0], username.strip(), user_id.strip(), tags, notes)
        self.refresh()

    def delete_account(self):
        ids = self.selected_ids()
        if not ids:
            messagebox.showinfo("Delete", "Chọn ít nhất một tài khoản.")
            return
        if messagebox.askyesno("Confirm", f"Xóa {len(ids)} tài khoản đã chọn?"):
            self.db.delete_accounts(ids)
            self.refresh()

    def _check_ids(self, ids):
        if self._checking:
            messagebox.showinfo("Busy", "Một lượt kiểm tra đang chạy.")
            return
        if not ids:
            messagebox.showinfo("Check", "Không có tài khoản được chọn.")
            return
        self._checking = True
        self.status_var.set(f"Checking {len(ids)} account(s)...")
        threading.Thread(target=self._check_worker, args=(ids,), daemon=True).start()

    def _check_worker(self, ids):
        try:
            for idx, account_id in enumerate(ids, start=1):
                row = self.db.get_account(account_id)
                if not row:
                    continue
                result = self.api.check(row["username"] or "", row["user_id"] or "")
                self.db.apply_check_result(account_id, result)
                self.after(0, lambda i=idx, n=len(ids): self.status_var.set(f"Checked {i}/{n}"))
                self.after(0, self.refresh)
                # Be conservative with public API request frequency.
                time.sleep(1.2)
            self.after(0, lambda: self.status_var.set("Check completed"))
        finally:
            self._checking = False
            self.after(0, self.refresh)

    def check_selected(self):
        self._check_ids(self.selected_ids())

    def check_all(self):
        self._check_ids([r["id"] for r in self.db.list_accounts()])

    def import_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv"), ("All files", "*.*")])
        if not path: return
        count = 0
        try:
            with open(path, "r", newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    username = (row.get("username") or "").strip()
                    user_id = (row.get("user_id") or row.get("id") or "").strip()
                    if username or user_id:
                        self.db.add_account(username, user_id, row.get("notes", ""), row.get("tags", ""), ignore_duplicate=True)
                        count += 1
            self.refresh()
            messagebox.showinfo("Import complete", f"Đã nhập {count} dòng hợp lệ (tài khoản trùng được bỏ qua).")
        except Exception as exc:
            messagebox.showerror("Import failed", str(exc))

    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not path: return
        rows = self.db.list_accounts()
        fields = ["username", "user_id", "profile_status", "game_status", "checked_at", "tags", "notes"]
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: row[k] for k in fields})
        messagebox.showinfo("Export complete", f"Đã xuất {len(rows)} tài khoản.")

    def open_profile(self):
        import webbrowser
        ids = self.selected_ids()
        if len(ids) != 1:
            messagebox.showinfo("Open profile", "Chọn đúng một tài khoản.")
            return
        row = self.db.get_account(ids[0])
        if not row or not row["user_id"]:
            messagebox.showwarning("Missing User ID", "Cần User ID. Hãy kiểm tra tài khoản trước hoặc nhập User ID.")
            return
        webbrowser.open(f"https://www.roblox.com/users/{row['user_id']}/profile")

    def open_game(self):
        import webbrowser
        url = self.settings.get("game_url", "").strip()
        if not url.startswith("https://www.roblox.com/"):
            messagebox.showwarning("Game URL", "Hãy cấu hình URL game Roblox hợp lệ trong Settings.")
            return
        webbrowser.open(url)

    def record_game(self, status):
        ids = self.selected_ids()
        if not ids:
            messagebox.showinfo("Game status", "Chọn ít nhất một tài khoản.")
            return
        for account_id in ids:
            self.db.set_game_status(account_id, status)
        self.refresh()
        self.status_var.set(f"Recorded game status: {status}")

    def open_settings(self):
        win = tk.Toplevel(self)
        win.title("Settings")
        win.transient(self)
        win.grab_set()
        frame = ttk.Frame(win, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Roblox game URL:").grid(row=0, column=0, sticky="w", pady=5)
        game_var = tk.StringVar(value=self.settings.get("game_url", ""))
        ttk.Entry(frame, textvariable=game_var, width=65).grid(row=0, column=1, sticky="ew", pady=5)
        auto_var = tk.BooleanVar(value=self.settings.get("auto_check_enabled", False))
        ttk.Checkbutton(frame, text="Enable scheduled public-profile checks", variable=auto_var).grid(row=1, column=0, columnspan=2, sticky="w", pady=7)
        ttk.Label(frame, text="Interval (hours):").grid(row=2, column=0, sticky="w", pady=5)
        interval_var = tk.StringVar(value=str(self.settings.get("auto_check_interval_hours", 24)))
        ttk.Entry(frame, textvariable=interval_var, width=10).grid(row=2, column=1, sticky="w", pady=5)
        ttk.Label(frame, text="Lịch chỉ kiểm tra hồ sơ công khai; không tự đăng nhập hoặc vào game.", wraplength=460).grid(row=3, column=0, columnspan=2, sticky="w", pady=8)
        def save():
            url = game_var.get().strip()
            if url and not url.startswith("https://www.roblox.com/"):
                messagebox.showerror("Invalid URL", "URL phải bắt đầu bằng https://www.roblox.com/", parent=win)
                return
            try:
                interval = max(1, int(interval_var.get()))
            except ValueError:
                messagebox.showerror("Invalid interval", "Interval phải là số nguyên >= 1.", parent=win)
                return
            self.settings.update({
                "game_url": url or DEFAULT_SETTINGS["game_url"],
                "auto_check_enabled": auto_var.get(),
                "auto_check_interval_hours": interval
            })
            self.save_settings()
            win.destroy()
            self.status_var.set("Settings saved")
        ttk.Button(frame, text="Save", command=save).grid(row=4, column=1, sticky="e", pady=10)
        frame.columnconfigure(1, weight=1)

    def start_scheduler(self):
        if self._auto_thread and self._auto_thread.is_alive():
            return
        self._auto_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._auto_thread.start()

    def _scheduler_loop(self):
        last_run = 0
        while True:
            try:
                if self.settings.get("auto_check_enabled"):
                    interval = max(1, int(self.settings.get("auto_check_interval_hours", 24))) * 3600
                    if time.time() - last_run >= interval and not self._checking:
                        ids = [r["id"] for r in self.db.list_accounts()]
                        if ids:
                            self._checking = True
                            self._check_worker(ids)
                        last_run = time.time()
            except Exception:
                logger.exception("Scheduler error")
            time.sleep(30)


if __name__ == "__main__":
    app = App()
    app.mainloop()
