"""Time capsule dialog: write letters to your future self (date-locked)."""

import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import messagebox, ttk

from src.db import (
    Capsule,
    create_capsule,
    delete_capsule,
    list_capsules,
    mark_capsule_opened,
)


def _days_until(date_str: str) -> int:
    try:
        d = datetime.strptime(date_str, "%Y-%m-%d").date()
        return (d - date.today()).days
    except ValueError:
        return 0


class CapsuleDialog(tk.Toplevel):
    """Write and manage time capsules."""

    def __init__(self, parent):
        super().__init__(parent)
        self.title("⏳ 타임캡슐")
        self.geometry("560x620")
        self.minsize(520, 560)
        self.transient(parent)
        self.grab_set()

        self._build_ui()
        self._load_capsules()

        # Center on parent
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() // 2) - (self.winfo_width() // 2)
        y = parent.winfo_rooty() + (parent.winfo_height() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{x}+{y}")

    def _build_ui(self):
        # --- Write section ---
        write_frame = ttk.LabelFrame(self, text=" ✉️ 미래의 나에게 ", padding=10)
        write_frame.pack(fill=tk.X, padx=10, pady=(10, 5))

        self.letter = tk.Text(write_frame, height=6, wrap=tk.WORD, font=("Segoe UI", 10),
                              undo=True, padx=8, pady=8)
        self.letter.pack(fill=tk.X)
        self.letter.insert("1.0", "미래의 나에게...\n")
        self.letter.bind("<FocusIn>", self._clear_placeholder, add="+")

        date_row = ttk.Frame(write_frame)
        date_row.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(date_row, text="열람 가능 날짜:").pack(side=tk.LEFT)
        default_open = date.today() + timedelta(days=365)
        self.open_date_var = tk.StringVar(value=default_open.isoformat())
        self.open_date_entry = ttk.Entry(date_row, textvariable=self.open_date_var, width=12)
        self.open_date_entry.pack(side=tk.LEFT, padx=5)
        ttk.Label(date_row, text="(YYYY-MM-DD)", foreground="gray").pack(side=tk.LEFT)

        quick = ttk.Frame(date_row)
        quick.pack(side=tk.RIGHT)
        for label, days in (("6개월", 182), ("1년", 365), ("3년", 1095)):
            ttk.Button(quick, text=label, width=6,
                       command=lambda d=days: self._set_quick_date(d)).pack(side=tk.LEFT, padx=2)

        ttk.Button(write_frame, text="🔒 봉인하기", command=self._save_capsule).pack(pady=(8, 0))

        # --- List section ---
        list_frame = ttk.LabelFrame(self, text=" 📦 보관 중인 캡슐 ", padding=10)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        columns = ("status", "open_date", "created", "preview")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("status", text="상태")
        self.tree.heading("open_date", text="열림 날짜")
        self.tree.heading("created", text="작성 날짜")
        self.tree.heading("preview", text="내용")
        self.tree.column("status", width=90, anchor=tk.CENTER)
        self.tree.column("open_date", width=100, anchor=tk.CENTER)
        self.tree.column("created", width=100, anchor=tk.CENTER)
        self.tree.column("preview", width=220)

        vsb = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)

        self.tree.bind("<Double-1>", lambda e: self._open_selected())

        btn_row = ttk.Frame(self)
        btn_row.pack(fill=tk.X, padx=10, pady=(0, 10))
        ttk.Button(btn_row, text="📖 열어보기", command=self._open_selected).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_row, text="🗑️ 삭제", command=self._delete_selected).pack(side=tk.LEFT)
        ttk.Button(btn_row, text="닫기", command=self.destroy).pack(side=tk.RIGHT)

    def _clear_placeholder(self, event=None):
        if self.letter.get("1.0", "end-1c") == "미래의 나에게...\n":
            self.letter.delete("1.0", tk.END)

    def _set_quick_date(self, days: int):
        self.open_date_var.set((date.today() + timedelta(days=days)).isoformat())

    def _save_capsule(self):
        content = self.letter.get("1.0", "end-1c").strip()
        open_date = self.open_date_var.get().strip()

        if not content or content == "미래의 나에게...":
            messagebox.showwarning("내용 없음", "미래의 나에게 전할 내용을 입력해주세요.", parent=self)
            return

        try:
            open_d = datetime.strptime(open_date, "%Y-%m-%d").date()
        except ValueError:
            messagebox.showwarning("날짜 오류", "날짜 형식은 YYYY-MM-DD 이어야 합니다.", parent=self)
            return

        if open_d <= date.today():
            messagebox.showwarning("날짜 오류", "미래의 날짜를 지정해주세요.\n타임캡슐은 지정한 날까지 봉인됩니다.", parent=self)
            return

        create_capsule(open_d.isoformat(), content)
        self.letter.delete("1.0", tk.END)
        self._load_capsules()
        messagebox.showinfo(
            "봉인 완료",
            f"타임캡슐이 봉인되었습니다!\n\n📩 {open_d.isoformat()}에 열 수 있습니다.\n그날까지 내용을 볼 수 없어요. 🔒",
            parent=self,
        )

    def _load_capsules(self):
        self.tree.delete(*self.tree.get_children())
        today = date.today().isoformat()
        for c in list_capsules():
            preview = c.content[:40].replace("\n", " ") + ("..." if len(c.content) > 40 else "")
            if c.opened:
                status = "📩 열람함"
            elif c.open_date <= today:
                status = "💌 도착!"
            else:
                status = f"🔒 D-{_days_until(c.open_date)}"
            self.tree.insert("", tk.END, iid=str(c.id), values=(
                status, c.open_date, c.created_at[:10], preview
            ))

    def _get_selected_capsule(self) -> Capsule | None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("선택 없음", "캡슐을 선택해주세요.", parent=self)
            return None
        capsule_id = int(sel[0])
        for c in list_capsules():
            if c.id == capsule_id:
                return c
        return None

    def _open_selected(self):
        capsule = self._get_selected_capsule()
        if not capsule:
            return

        today = date.today().isoformat()
        if not capsule.opened and capsule.open_date > today:
            remaining = _days_until(capsule.open_date)
            messagebox.showinfo(
                "아직 봉인된 캡슐 🔒",
                f"이 캡슐은 아직 열 수 없습니다.\n\n📩 열림 날짜: {capsule.open_date} (D-{remaining})\n조금만 더 기다려주세요!",
                parent=self,
            )
            return

        if not capsule.opened:
            mark_capsule_opened(capsule.id)

        self._show_letter(capsule)
        self._load_capsules()

    def _show_letter(self, capsule: Capsule):
        win = tk.Toplevel(self)
        win.title(f"💌 타임캡슐 - {capsule.open_date}")
        win.geometry("480x420")
        win.transient(self)

        meta = ttk.Label(
            win,
            text=f"💌 {capsule.created_at[:10]}에 작성한 편지가 {capsule.open_date}에 도착했습니다!",
            font=("Segoe UI", 9),
        )
        meta.pack(pady=(12, 6))

        text = tk.Text(win, wrap=tk.WORD, font=("Segoe UI", 11), padx=16, pady=16,
                       state=tk.DISABLED, relief=tk.FLAT, background="#fffdf5")
        text.pack(fill=tk.BOTH, expand=True, padx=12)
        text.config(state=tk.NORMAL)
        text.insert("1.0", capsule.content)
        text.config(state=tk.DISABLED)

        ttk.Button(win, text="확인", command=win.destroy).pack(pady=10)

        # Center on dialog
        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() // 2) - (win.winfo_width() // 2)
        y = self.winfo_rooty() + (self.winfo_height() // 2) - (win.winfo_height() // 2)
        win.geometry(f"+{x}+{y}")

    def _delete_selected(self):
        capsule = self._get_selected_capsule()
        if not capsule:
            return
        if not messagebox.askyesno(
            "삭제 확인",
            f"이 타임캡슐을 삭제하시겠습니까?\n(작성: {capsule.created_at[:10]}, 열림: {capsule.open_date})\n\n내용은 복구할 수 없습니다.",
            parent=self,
        ):
            return
        delete_capsule(capsule.id)
        self._load_capsules()
