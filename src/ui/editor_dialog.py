"""Editor dialog for creating/editing diary entries with auto-save."""

import tkinter as tk
from tkinter import messagebox, ttk

from src.config import load_config
from src.data.prompts import get_today_prompt
from src.db import get_entry, upsert_entry
from src.ui.widgets import LineNumberCanvas, MoodComboBox, TagEntry, Toolbar, Tooltip
from src.utils.date_utils import today_iso


class EditorDialog(tk.Toplevel):
    """Diary entry editor with markdown support and auto-save."""

    def __init__(self, parent, entry_date: str):
        super().__init__(parent)
        self.entry_date = entry_date
        self.title(f"✏️ 일기 작성 - {entry_date}")
        self.geometry("800x600")
        self.minsize(600, 400)

        self.transient(parent)
        self.grab_set()

        # Config
        self.config = load_config()

        # Auto-save state
        self._auto_save_enabled = self.config.auto_save_interval > 0
        self._auto_save_interval = self.config.auto_save_interval * 1000  # ms
        self._last_content = ""
        self._auto_save_timer = None
        self._dirty = False

        # Draft file path for crash recovery
        from src.utils.paths import get_user_cache_dir
        draft_dir = get_user_cache_dir("diary-app")
        draft_dir.mkdir(parents=True, exist_ok=True)
        self._draft_path = draft_dir / f"draft_{entry_date}.txt"

        self._build_ui()
        self._load_existing()
        self._setup_bindings()
        self._start_auto_save()

        # Center on parent
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() // 2) - (self.winfo_width() // 2)
        y = parent.winfo_rooty() + (parent.winfo_height() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{x}+{y}")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        # Toolbar
        toolbar = Toolbar(self)
        toolbar.pack(fill=tk.X)

        toolbar.add_button("save", "💾 저장 (Ctrl+S)", self._save, side="right")
        toolbar.add_button("cancel", "취소 (Esc)", self._on_close, side="right")

        # Mood selector
        ttk.Label(toolbar, text="기분:").pack(side=tk.LEFT, padx=(10, 5))
        self.mood_combo = MoodComboBox(toolbar)
        self.mood_combo.pack(side=tk.LEFT, padx=(0, 10))

        # Tags
        ttk.Label(toolbar, text="태그:").pack(side=tk.LEFT, padx=(10, 5))
        self.tags_entry = TagEntry(toolbar)
        self.tags_entry.pack(side=tk.LEFT, padx=(0, 10))

        # Word count label
        self.word_count_var = tk.StringVar(value="단어: 0 | 문자: 0")
        ttk.Label(toolbar, textvariable=self.word_count_var, foreground="gray").pack(side=tk.RIGHT, padx=10)

        # Today's question prompt (오늘의 질문) - only when writing today's entry
        if self.entry_date == today_iso():
            self._build_question_bar(self)

        # Editor area with line numbers
        editor_frame = ttk.Frame(self)
        editor_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # Text editor
        self.editor = tk.Text(
            editor_frame,
            wrap=tk.WORD if self.config.word_wrap else tk.NONE,
            font=(self.config.font_family, self.config.editor_font_size),
            undo=True,
            padx=10,
            pady=10,
        )

        # Scrollbar
        scrollbar = ttk.Scrollbar(editor_frame, orient=tk.VERTICAL, command=self.editor.yview)
        self.editor.configure(yscrollcommand=scrollbar.set)

        # Line numbers (optional)
        if self.config.show_line_numbers:
            from src.ui.widgets import LineNumberCanvas
            self.line_numbers = LineNumberCanvas(editor_frame, self.editor)
            self.line_numbers.pack(side=tk.LEFT, fill=tk.Y)

        self.editor.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Focus editor
        self.editor.focus_set()

    def _build_question_bar(self, parent):
        """오늘의 질문 바: 클릭하면 본문에 질문을 삽입합니다."""
        bar = ttk.Frame(parent)
        bar.pack(fill=tk.X, padx=10, pady=(8, 0))

        self.today_prompt = get_today_prompt()
        label = ttk.Label(
            bar,
            text=f"💡 오늘의 질문: {self.today_prompt}",
            foreground="#7f8c8d", font=("Segoe UI", 9),
            wraplength=600, justify=tk.LEFT, cursor="hand2",
        )
        label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        label.bind("<Button-1>", lambda e: self._insert_prompt())
        Tooltip(label, "클릭하면 질문이 본문에 삽입됩니다")

        ttk.Button(bar, text="➕ 삽입", width=8, command=self._insert_prompt).pack(
            side=tk.RIGHT, padx=(5, 0)
        )

    def _insert_prompt(self):
        current = self.editor.get("1.0", "end-1c")
        if self.today_prompt in current:
            return  # 이미 삽입됨
        self.editor.insert("1.0", f"{self.today_prompt}\n\n")
        self.editor.focus_set()

    def _setup_bindings(self):
        self.bind("<Control-s>", lambda e: self._save())
        self.bind("<Control-S>", lambda e: self._save())
        self.bind("<Escape>", lambda e: self._on_close())
        self.editor.bind("<<Modified>>", self._on_modified)
        self.editor.bind("<KeyRelease>", self._update_word_count)

    def _load_existing(self):
        entry = get_entry(self.entry_date)
        if entry:
            self.editor.insert("1.0", entry.content)
            if entry.mood:
                self.mood_combo.set(entry.mood)
            if entry.tags:
                self.tags_entry.var.set(entry.tags)
        else:
            # Load draft if exists
            self._load_draft()

        self._last_content = self.editor.get("1.0", "end-1c")
        self._update_word_count()
        self.editor.edit_modified(False)

    def _load_draft(self):
        """Load auto-saved draft if exists."""
        if self._draft_path.exists():
            try:
                content = self._draft_path.read_text(encoding="utf-8")
                if content.strip():
                    self.editor.insert("1.0", content)
            except OSError:
                pass

    def _save_draft(self):
        """Save current content as draft."""
        if not self._auto_save_enabled:
            return
        try:
            content = self.editor.get("1.0", "end-1c")
            if content.strip():
                self._draft_path.write_text(content, encoding="utf-8")
        except OSError:
            pass

    def _clear_draft(self):
        """Remove draft file after successful save."""
        try:
            if self._draft_path.exists():
                self._draft_path.unlink()
        except OSError:
            pass

    def _start_auto_save(self):
        """Start periodic auto-save timer."""
        if self._auto_save_enabled:
            self._auto_save_timer = self.after(self._auto_save_interval, self._auto_save_tick)

    def _auto_save_tick(self):
        """Auto-save callback."""
        if self._dirty:
            self._save_draft()
        if self.winfo_exists():
            self._auto_save_timer = self.after(self._auto_save_interval, self._auto_save_tick)

    def _on_modified(self, event=None):
        if self.editor.edit_modified():
            self._dirty = True
            self.editor.edit_modified(False)

    def _update_word_count(self, event=None):
        content = self.editor.get("1.0", "end-1c")
        words = len(content.split()) if content.strip() else 0
        chars = len(content)
        self.word_count_var.set(f"단어: {words} | 문자: {chars}")

    def _save(self):
        content = self.editor.get("1.0", "end-1c").strip()
        mood = self.mood_combo.get().strip()
        tags = self.tags_entry.get_tags()

        if not content:
            messagebox.showwarning("내용 없음", "일기 내용을 입력해주세요.", parent=self)
            return

        try:
            upsert_entry(self.entry_date, content, mood, tags)
            self._clear_draft()
            self._dirty = False
            self.destroy()
        except Exception as e:
            messagebox.showerror("저장 실패", f"일기 저장 중 오류가 발생했습니다:\n{e}", parent=self)

    def _on_close(self):
        if self._dirty:
            result = messagebox.askyesnocancel(
                "저장하지 않은 변경사항",
                "변경사항을 저장하시겠습니까?",
                parent=self
            )
            if result is True:  # Yes
                self._save()
                return
            elif result is None:  # Cancel
                return
            # No - continue to close

        # Save draft on close without explicit save
        if self._auto_save_enabled:
            self._save_draft()

        if self._auto_save_timer:
            self.after_cancel(self._auto_save_timer)
        self.destroy()
