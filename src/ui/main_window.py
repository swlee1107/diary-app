"""Main application window with calendar, entry list, and preview."""

import sys
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

from src.config import AppConfig, load_config, save_config
from src.db import (
    delete_entry,
    get_date_range,
    get_due_capsules,
    get_entry,
    get_entry_count,
    get_month_heat,
    get_mood_stats,
    get_on_this_day,
    get_streak,
    init_db,
    list_entries,
    mark_capsule_opened,
    search_entries,
)
from src.ui.capsule_dialog import CapsuleDialog, _days_until
from src.ui.editor_dialog import EditorDialog
from src.ui.preview_pane import PreviewPane
from src.ui.widgets import SearchableTreeview, StatusBar, Toolbar, Tooltip
from src.utils.date_utils import (
    format_date_korean,
    get_month_days,
    today_iso,
)
from src.utils.exporter import export_to_html, export_to_json, export_to_markdown

# 잔디 캘린더 강도 단계: 글자 수 → 0(없음)~4(진함)
_HEAT_COLORS_LIGHT = ["#ffffff", "#d8f3d3", "#a5d9a8", "#5cb85c", "#2e7d32"]
_HEAT_COLORS_DARK = ["#3a3a3a", "#1c4520", "#2d6a33", "#3f9143", "#6fce74"]
_HEAT_FG_LIGHT = ["#333333", "#1b5e20", "#143d17", "#ffffff", "#ffffff"]
_HEAT_FG_DARK = ["#e0e0e0", "#c8e6c9", "#ffffff", "#ffffff", "#0f2b11"]


def _heat_level(content_length: int) -> int:
    """Map content length to a 0-4 intensity level for the calendar heat map."""
    if content_length <= 0:
        return 0
    if content_length <= 100:
        return 1
    if content_length <= 500:
        return 2
    if content_length <= 1500:
        return 3
    return 4


def _setup_window_icon(window: tk.Tk | tk.Toplevel):
    """Set application window icon safely across platforms."""
    try:
        assets_dir = Path(__file__).parent.parent.parent / "assets"
        ico_file = assets_dir / "icon.ico"
        png_file = assets_dir / "icon.png"

        if sys.platform == "win32" and ico_file.exists():
            window.iconbitmap(default=str(ico_file))
        elif png_file.exists():
            img = tk.PhotoImage(file=str(png_file))
            window.iconphoto(True, img)
            window._icon_img = img
    except Exception:
        pass


def _is_system_dark_mode() -> bool:
    """Detect system dark mode on Windows or Linux."""
    if sys.platform == "win32":
        try:
            import winreg

            registry = winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER)
            key = winreg.OpenKey(
                registry,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return value == 0
        except Exception:
            return False
    elif sys.platform.startswith("linux"):
        import subprocess

        try:
            out = subprocess.check_output(
                ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip().lower()
            if "dark" in out:
                return True
        except Exception:
            pass
        try:
            out = subprocess.check_output(
                ["gsettings", "get", "org.gnome.desktop.interface", "gtk-theme"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip().lower()
            if "dark" in out:
                return True
        except Exception:
            pass
    return False


class MainWindow(tk.Tk):
    """Main application window."""

    def __init__(self):
        super().__init__()

        # Load config
        self.config = load_config()

        # Window setup
        self.title("📔 My Diary")
        self.geometry(f"{self.config.window_width}x{self.config.window_height}")
        self.minsize(800, 500)

        _setup_window_icon(self)

        if self.config.start_maximized:
            self.state("zoomed")

        # Apply theme
        self._apply_theme(self.config.theme)

        # Initialize DB
        init_db()

        # State
        self.current_year = date.today().year
        self.current_month = date.today().month
        self.selected_date = today_iso()
        self._entries_cache = []

        # Build UI
        self._build_ui()
        self._setup_bindings()
        self._load_entries()
        self._update_calendar()

        # Window close handler
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Track window size
        if self.config.remember_window_size:
            self.bind("<Configure>", self._on_window_configure)

        # Check for arrived time capsules shortly after startup
        self.after(500, self._check_due_capsules)

    def _build_ui(self):
        # Root grid: toolbar(top), body(middle), statusbar(bottom)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # 1. Toolbar (Top) - row 0
        self._build_toolbar()
        self.toolbar.grid(row=0, column=0, sticky="ew")

        # 2. Main Body (Paned Window) - row 1
        self.main_paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        self.main_paned.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)

        # Left Panel (Calendar + List) - fixed width ~350px
        self.left_panel = ttk.Frame(self.main_paned, width=350)
        self.main_paned.add(self.left_panel, weight=0)
        self._build_left_panel(self.left_panel)

        # Right Panel (Preview) - takes all remaining space
        self.right_panel = ttk.Frame(self.main_paned)
        self.main_paned.add(self.right_panel, weight=1)
        self._build_right_panel(self.right_panel)

        # 3. Status bar (Bottom) - row 2
        self.status_bar = StatusBar(self)
        self.status_bar.grid(row=2, column=0, sticky="ew")

    def _build_toolbar(self):
        self.toolbar = Toolbar(self)

        # Left buttons
        self.toolbar.add_button("new", "➕ 새로 쓰기 (Ctrl+N)", self._new_entry, side="left")
        self.toolbar.add_button("edit", "✏️ 수정 (Enter)", self._edit_selected, side="left")
        self.toolbar.add_button("delete", "🗑️ 삭제 (Del)", self._delete_entry, side="left")
        self.toolbar.add_button("capsule", "⏳ 타임캡슐", self._open_capsules, side="left")

        ttk.Separator(self.toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        self.toolbar.add_button("theme", "🌙 다크모드 (Ctrl+D)", self._toggle_theme, side="left")
        self.toolbar.add_button("settings", "⚙️ 설정", self._show_settings, side="left")

        # Search (right side)
        ttk.Label(self.toolbar, text="검색:").pack(side=tk.RIGHT, padx=(10, 5))
        self.toolbar.search_entry.pack(side=tk.RIGHT, padx=(0, 5))
        self.toolbar.search_entry.bind("<Return>", lambda e: self._search())
        self.toolbar.search_entry.bind("<Escape>", lambda e: self._clear_search())

        # Add tooltips
        Tooltip(self.toolbar.get_button("new"), "새 일기 작성 (Ctrl+N)")
        Tooltip(self.toolbar.get_button("edit"), "선택한 일기 수정 (Enter)")
        Tooltip(self.toolbar.get_button("delete"), "선택한 일기 삭제 (Delete)")
        Tooltip(self.toolbar.get_button("capsule"), "미래의 나에게 편지 쓰기")
        Tooltip(self.toolbar.get_button("theme"), "다크/라이트 모드 토글 (Ctrl+D)")

    def _build_left_panel(self, parent):
        # --- Calendar section (plain frame, no LabelFrame) ---
        cal_frame = ttk.Frame(parent, padding=10)
        cal_frame.pack(fill=tk.X, pady=(0, 10))

        # Month navigation
        nav_frame = ttk.Frame(cal_frame)
        nav_frame.pack(fill=tk.X, pady=(0, 8))

        ttk.Button(nav_frame, text="◀", width=3, command=self._prev_month).pack(side=tk.LEFT)
        self.month_label = ttk.Label(nav_frame, text="", font=("Segoe UI", 10, "bold"))
        self.month_label.pack(side=tk.LEFT, expand=True)
        ttk.Button(nav_frame, text="▶", width=3, command=self._next_month).pack(side=tk.RIGHT)
        ttk.Button(nav_frame, text="오늘", command=self._go_today).pack(side=tk.RIGHT, padx=5)

        # Calendar grid - uses grid with uniform column weights
        self.cal_grid = ttk.Frame(cal_frame)
        self.cal_grid.pack(fill=tk.X)

        # Configure 7 equal columns for the calendar grid
        for i in range(7):
            self.cal_grid.columnconfigure(i, weight=1, uniform="cal")

        # --- Mood stats section (calendar 하단 한 줄) ---
        stats_frame = ttk.Frame(parent, padding=(10, 5, 10, 10))
        stats_frame.pack(fill=tk.X)
        self.mood_stats_label = ttk.Label(
            stats_frame, text="", font=("Segoe UI", 9), foreground="#7f8c8d"
        )
        self.mood_stats_label.pack(anchor=tk.W)

        # --- Entry list section (plain frame, no LabelFrame) ---
        list_frame = ttk.Frame(parent, padding=(10, 0, 10, 10))
        list_frame.pack(fill=tk.BOTH, expand=True)

        # Treeview with columns
        columns = ("date", "mood", "tags", "preview")
        self.tree = SearchableTreeview(list_frame, columns=columns, selectmode="browse")
        self.tree.set_search_columns([1, 2, 3])  # mood, tags, preview

        self.tree.heading("date", text="날짜", command=lambda: self._sort_tree("date", False))
        self.tree.heading("mood", text="기분", command=lambda: self._sort_tree("mood", False))
        self.tree.heading("tags", text="태그", command=lambda: self._sort_tree("tags", False))
        self.tree.heading("preview", text="미리보기")

        self.tree.column("date", width=100, anchor=tk.CENTER, minwidth=80)
        self.tree.column("mood", width=50, anchor=tk.CENTER, minwidth=40)
        self.tree.column("tags", width=150, minwidth=100)
        self.tree.column("preview", width=300, minwidth=200)

        # Scrollbars
        vsb = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        hsb = ttk.Scrollbar(list_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        list_frame.grid_rowconfigure(0, weight=1)
        list_frame.grid_columnconfigure(0, weight=1)

        # Bindings
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda e: self._edit_selected())
        self.tree.bind("<Delete>", lambda e: self._delete_entry())
        self.tree.bind("<Return>", lambda e: self._edit_selected())

    def _build_right_panel(self, parent):
        # 회상 카드 (작년 오늘) - preview 위에 표시
        self.memory_frame = ttk.Frame(parent)
        self.memory_label = ttk.Label(
            self.memory_frame, text="", font=("Segoe UI", 9), foreground="#8e7cc3",
            cursor="hand2",
        )
        self.memory_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.memory_open_btn = ttk.Button(self.memory_frame, text="열기 →", width=8,
                                          command=self._open_memory_entry)
        self.memory_open_btn.pack(side=tk.RIGHT, padx=(5, 0))
        self.memory_label.bind("<Button-1>", lambda e: self._open_memory_entry())
        self._memory_entry_date: str | None = None
        self.memory_frame.pack(fill=tk.X, pady=(0, 5))
        self.memory_frame.pack_forget()  # 회상할 일기가 있을 때만 표시

        self.preview_pane = PreviewPane(parent)
        self.preview_pane.pack(fill=tk.BOTH, expand=True)

    def _setup_bindings(self):
        # Global shortcuts
        self.bind("<Control-n>", lambda e: self._new_entry())
        self.bind("<Control-N>", lambda e: self._new_entry())
        self.bind("<Control-f>", lambda e: self._focus_search())
        self.bind("<Control-F>", lambda e: self._focus_search())
        self.bind("<Control-e>", lambda e: self._export_markdown())
        self.bind("<Control-E>", lambda e: self._export_markdown())
        self.bind("<Control-d>", lambda e: self._toggle_theme())
        self.bind("<Control-D>", lambda e: self._toggle_theme())
        self.bind("<Escape>", lambda e: self._clear_search())
        self.bind("<F5>", lambda e: self._refresh())

    def _apply_theme(self, theme: str):
        """Apply light/dark/system theme."""
        style = ttk.Style()

        if theme == "dark":
            self._set_dark_theme(style)
        elif theme == "light":
            self._set_light_theme(style)
        else:  # system
            # Try to detect system theme
            try:
                import sys
                if sys.platform == "win32":
                    import winreg
                    registry = winreg.ConnectRegistry(None, winreg.HKEY_CURRENT_USER)
                    key = winreg.OpenKey(registry, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
                    value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                    winreg.CloseKey(key)
                    if value == 0:
                        self._set_dark_theme(style)
                    else:
                        self._set_light_theme(style)
                else:
                    # Linux - try GTK theme detection
                    self._set_light_theme(style)  # Default to light
            except Exception:
                self._set_light_theme(style)

        # Configure common styles
        style.configure("Treeview", rowheight=28)
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        self._configure_heat_styles()

    def _configure_heat_styles(self):
        """Register calendar heat map button styles (light/dark aware)."""
        style = ttk.Style()
        dark = getattr(self, "_dark_mode", False)
        colors = _HEAT_COLORS_DARK if dark else _HEAT_COLORS_LIGHT
        fgs = _HEAT_FG_DARK if dark else _HEAT_FG_LIGHT
        for i in range(5):
            style.configure(f"Heat{i}.TButton", background=colors[i], foreground=fgs[i])
            style.map(f"Heat{i}.TButton", background=[("active", colors[i])])

    def _set_light_theme(self, style):
        self._dark_mode = False
        style.theme_use("clam")
        style.configure(".", background="#ffffff", foreground="#333333")
        style.configure("TFrame", background="#ffffff")
        style.configure("TLabel", background="#ffffff", foreground="#333333")
        style.configure("TLabelFrame", background="#ffffff", foreground="#333333")
        style.configure("TLabelFrame.Label", background="#ffffff", foreground="#333333", font=("Segoe UI", 9, "bold"))
        style.configure("TButton", background="#f0f0f0", foreground="#333333")
        style.map("TButton", background=[("active", "#e0e0e0"), ("pressed", "#d0d0d0")])
        style.configure("TEntry", fieldbackground="#ffffff", foreground="#333333")
        style.configure("TCombobox", fieldbackground="#ffffff", foreground="#333333")
        style.configure("Treeview", background="#ffffff", foreground="#333333", fieldbackground="#ffffff")
        style.map("Treeview", background=[("selected", "#0078d7")], foreground=[("selected", "#ffffff")])
        style.configure("TSeparator", background="#dddddd")
        style.configure("TPanedwindow", background="#ffffff")
        style.configure("Vertical.TScrollbar", background="#f0f0f0")
        style.configure("Horizontal.TScrollbar", background="#f0f0f0")

    def _set_dark_theme(self, style):
        self._dark_mode = True
        style.theme_use("clam")
        bg = "#2d2d2d"
        fg = "#e0e0e0"
        bg_alt = "#3d3d3d"
        accent = "#0078d7"

        style.configure(".", background=bg, foreground=fg)
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=fg)
        style.configure("TLabelFrame", background=bg, foreground=fg)
        style.configure("TLabelFrame.Label", background=bg, foreground=fg, font=("Segoe UI", 9, "bold"))
        style.configure("TButton", background=bg_alt, foreground=fg)
        style.map("TButton", background=[("active", "#4d4d4d"), ("pressed", "#5d5d5d")])
        style.configure("TEntry", fieldbackground=bg_alt, foreground=fg, insertcolor=fg)
        style.configure("TCombobox", fieldbackground=bg_alt, foreground=fg)
        style.configure("Treeview", background=bg, foreground=fg, fieldbackground=bg)
        style.map("Treeview", background=[("selected", accent)], foreground=[("selected", "#ffffff")])
        style.configure("TSeparator", background="#555555")
        style.configure("TPanedwindow", background=bg)
        style.configure("Vertical.TScrollbar", background=bg_alt, troughcolor=bg)
        style.configure("Horizontal.TScrollbar", background=bg_alt, troughcolor=bg)

        # Update text widgets
        self.option_add("*Text.background", bg_alt)
        self.option_add("*Text.foreground", fg)
        self.option_add("*Text.insertBackground", fg)
        self.option_add("*Text.selectBackground", accent)
        self.option_add("*Text.selectForeground", "#ffffff")

    def _toggle_theme(self):
        """Cycle through themes: light -> dark -> system -> light"""
        themes = ["light", "dark", "system"]
        current_idx = themes.index(self.config.theme) if self.config.theme in themes else 2
        new_theme = themes[(current_idx + 1) % len(themes)]

        self.config.theme = new_theme
        save_config(self.config)
        self._apply_theme(new_theme)

        theme_names = {"light": "라이트", "dark": "다크", "system": "시스템"}
        self.status_bar.set_message(f"테마 변경: {theme_names.get(new_theme, new_theme)}")
        self._update_calendar()  # 잔디 색상도 테마에 맞게 재적용

    # Calendar methods
    def _update_calendar(self):
        for widget in self.cal_grid.winfo_children():
            widget.destroy()

        self.month_label.config(text=f"{self.current_year}년 {self.current_month}월")

        # Day headers
        days = ["일", "월", "화", "수", "목", "금", "토"]
        for i, d in enumerate(days):
            lbl = ttk.Label(self.cal_grid, text=d, width=6, anchor=tk.CENTER, font=("Segoe UI", 9, "bold"))
            lbl.grid(row=0, column=i, padx=2, pady=2, sticky="ew")
            if i == 0:  # Sunday
                lbl.config(foreground="#e74c3c")
            elif i == 6:  # Saturday
                lbl.config(foreground="#3498db")

        # Days
        weeks = get_month_days(self.current_year, self.current_month)
        today = date.today()
        heat = get_month_heat(self.current_year, self.current_month)

        for r, week in enumerate(weeks, 1):
            for c, day in enumerate(week):
                if day == 0:
                    # Empty cell - still need a placeholder to maintain grid structure
                    placeholder = ttk.Frame(self.cal_grid, width=1)
                    placeholder.grid(row=r, column=c, padx=2, pady=2, sticky="ew")
                    continue

                entry_date = f"{self.current_year}-{self.current_month:02d}-{day:02d}"
                level = _heat_level(heat.get(entry_date, 0))

                btn = ttk.Button(
                    self.cal_grid, text=str(day), width=6,
                    command=lambda d=day: self._on_calendar_click(d)
                )
                if level > 0:
                    btn.config(style=f"Heat{level}.TButton")
                btn.grid(row=r, column=c, padx=2, pady=2, sticky="ew")

                # Highlight today
                if (day == today.day and self.current_month == today.month
                    and self.current_year == today.year):
                    btn.state(["pressed"])

                # Highlight selected date
                selected = self.selected_date
                if selected:
                    sd = datetime.strptime(selected, "%Y-%m-%d").date()
                    if (day == sd.day and self.current_month == sd.month
                        and self.current_year == sd.year):
                        btn.config(style="Accent.TButton")

    def _on_calendar_click(self, day: int):
        entry_date = f"{self.current_year}-{self.current_month:02d}-{day:02d}"
        self._open_editor(entry_date)

    def _prev_month(self):
        self.current_month -= 1
        if self.current_month == 0:
            self.current_month = 12
            self.current_year -= 1
        self._update_calendar()

    def _next_month(self):
        self.current_month += 1
        if self.current_month == 13:
            self.current_month = 1
            self.current_year += 1
        self._update_calendar()

    def _go_today(self):
        today = date.today()
        self.current_year = today.year
        self.current_month = today.month
        self._update_calendar()
        self._select_date(today_iso())

    # Entry list methods
    def _load_entries(self, entries=None):
        self.tree.clear()
        data = entries if entries is not None else list_entries()
        self._entries_cache = data

        for e in data:
            preview = e.content[:60].replace("\n", " ") + ("..." if len(e.content) > 60 else "")
            self.tree.add_item(e.entry_date, (
                e.entry_date, e.mood or "", e.tags or "", preview
            ))

        self.status_bar.set_message(f"총 {len(data)}개 항목")
        self._refresh_mood_stats()
        self._refresh_streak()
        self._refresh_memory_card()

    # --- Feature: mood stats (기분 통계) ---
    def _refresh_mood_stats(self):
        try:
            stats = get_mood_stats(self.current_year, self.current_month)
        except Exception:
            stats = []
        if not stats:
            self.mood_stats_label.config(text=f"{self.current_year}년 {self.current_month}월 기분 기록 없음")
            return
        top = stats[:5]
        summary = "  ".join(f"{mood} {count}" for mood, count in top)
        total = sum(count for _, count in stats)
        self.mood_stats_label.config(text=f"{self.current_year}년 {self.current_month}월 기분: {summary} (총 {total}편)")

    # --- Feature: writing streak (작성 스트릭) ---
    def _refresh_streak(self):
        try:
            streak = get_streak()
        except Exception:
            streak = 0
        if streak >= 1:
            self.status_bar.set_streak(f"🔥 {streak}일 연속")
        else:
            self.status_bar.set_streak("")

    def _check_milestones(self):
        """Celebrate streak/total-count milestones once each (after saving an entry)."""
        try:
            streak = get_streak()
            count = get_entry_count()
        except Exception:
            return

        changed = False
        for milestone in (7, 30, 100, 365):
            if streak >= milestone > self.config.last_streak_milestone:
                self.config.last_streak_milestone = milestone
                changed = True
                messagebox.showinfo(
                    "🔥 연속 작성 달성!",
                    f"축하합니다! {milestone}일 연속으로 일기를 쓰셨습니다.\n이 흐름, 그대로 가세요! 🎉",
                    parent=self,
                )
                break

        for milestone in (10, 50, 100, 200, 365, 500, 1000):
            if count >= milestone > self.config.last_count_milestone:
                self.config.last_count_milestone = milestone
                changed = True
                messagebox.showinfo(
                    "🎉 일기 마일스톤!",
                    f"{milestone}번째 일기를 작성하셨습니다!\n기록하는 습관이 만든 결과예요. 계속 이어가요! 📚",
                    parent=self,
                )
                break

        if changed:
            save_config(self.config)

    # --- Feature: on this day (작년 오늘 회상) ---
    def _refresh_memory_card(self):
        """Show the most recent entry written on today's month/day in a past year."""
        today = date.today()
        self._memory_entry_date = None
        try:
            memories = get_on_this_day(today.month, today.day)
        except Exception:
            memories = []
        memory = next((m for m in memories if m.entry_date != today.isoformat()), None)

        if not memory:
            self.memory_frame.pack_forget()
            return

        years = today.year - int(memory.entry_date[:4])
        label = "작년" if years == 1 else f"{years}년 전"
        preview = memory.content[:80].replace("\n", " ") + ("..." if len(memory.content) > 80 else "")
        self._memory_entry_date = memory.entry_date
        self.memory_label.config(text=f"🕰 {label} 오늘({memory.entry_date}): {preview}")
        self.memory_frame.pack(fill=tk.X, before=self.preview_pane, pady=(0, 5))

    def _open_memory_entry(self):
        if self._memory_entry_date:
            self.current_year = int(self._memory_entry_date[:4])
            self.current_month = int(self._memory_entry_date[5:7])
            self._update_calendar()
            self._select_date(self._memory_entry_date)

    # --- Feature: time capsule (타임캡슐) ---
    def _open_capsules(self):
        CapsuleDialog(self)

    def _check_due_capsules(self):
        """Notify about time capsules that arrived (date reached). Never blocks startup."""
        try:
            due = get_due_capsules(today_iso())
        except Exception:
            return
        if not due:
            return

        capsule = due[0]
        answer = messagebox.askyesno(
            "💌 타임캡슐 도착!",
            f"과거의 당신으로부터 편지가 도착했습니다!\n\n"
            f"작성일: {capsule.created_at[:10]}\n"
            f"봉인 해제: {capsule.open_date}\n\n"
            f"지금 열어보시겠습니까?",
            parent=self,
        )
        if answer:
            mark_capsule_opened(capsule.id)
            self._show_arrived_capsule(capsule)

    def _show_arrived_capsule(self, capsule):
        win = tk.Toplevel(self)
        win.title(f"💌 타임캡슐 - {capsule.open_date}")
        win.geometry("480x420")
        win.transient(self)
        win.grab_set()

        meta = ttk.Label(
            win,
            text=f"💌 {capsule.created_at[:10]}에 작성한 편지가 도착했습니다!",
            font=("Segoe UI", 10, "bold"),
        )
        meta.pack(pady=(12, 6))

        text = tk.Text(win, wrap=tk.WORD, font=("Segoe UI", 11), padx=16, pady=16,
                       state=tk.DISABLED, relief=tk.FLAT, background="#fffdf5")
        text.pack(fill=tk.BOTH, expand=True, padx=12)
        text.config(state=tk.NORMAL)
        text.insert("1.0", capsule.content)
        text.config(state=tk.DISABLED)

        ttk.Button(win, text="감사합니다, 미래의 나! 🙌", command=win.destroy).pack(pady=10)

    def _on_select(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        entry_date = sel[0]
        self.selected_date = entry_date
        entry = get_entry(entry_date)
        if entry:
            self.preview_pane.show_entry(entry)
        self._update_calendar()

    def _search(self):
        query = self.toolbar.search_var.get().strip()
        if not query:
            self._load_entries()
            return

        results = search_entries(query)
        self._load_entries(results)
        self.status_bar.set_message(f"검색 결과: {len(results)}개 ('{query}')")

    def _clear_search(self):
        self.toolbar.search_var.set("")
        self._load_entries()
        self.toolbar.search_entry.focus_set()

    def _focus_search(self):
        self.toolbar.search_entry.focus_set()
        self.toolbar.search_entry.select_range(0, tk.END)

    def _sort_tree(self, col, descending):
        # Simple sort - reload with sorted data
        data = self._entries_cache.copy()
        {"date": 0, "mood": 1, "tags": 2, "preview": 3}[col]
        data.sort(key=lambda e: getattr(e, col) or "", reverse=descending)
        self._load_entries(data)
        # Toggle sort direction for next click
        self.tree.heading(col, command=lambda: self._sort_tree(col, not descending))

    # Editor actions
    def _new_entry(self):
        self._open_editor(today_iso())

    def _edit_selected(self):
        sel = self.tree.selection()
        if sel:
            self._open_editor(sel[0])

    def _open_editor(self, entry_date):
        dlg = EditorDialog(self, entry_date)
        self.wait_window(dlg)
        self._load_entries()
        # Re-select the date if it still exists
        entry = get_entry(entry_date)
        if entry:
            self._select_date(entry_date)
        # Streak/count milestones are checked right after a save attempt
        self._check_milestones()

    def _select_date(self, entry_date):
        """Select a date in the tree and update preview."""
        if self.tree.exists(entry_date):
            self.tree.selection_set(entry_date)
            self.tree.see(entry_date)
            self.selected_date = entry_date
            entry = get_entry(entry_date)
            if entry:
                self.preview_pane.show_entry(entry)
            self._update_calendar()

    def _delete_entry(self):
        sel = self.tree.selection()
        if not sel:
            return

        entry_date = sel[0]
        entry = get_entry(entry_date)

        if not entry:
            return

        if self.config.confirm_delete:
            msg = f"{format_date_korean(entry_date)} 일기를 삭제하시겠습니까?\n\n"
            msg += f"기분: {entry.mood or '없음'}\n"
            msg += f"태그: {entry.tags or '없음'}\n\n"
            msg += "이 작업은 되돌릴 수 없습니다."

            if not messagebox.askyesno("삭제 확인", msg, parent=self):
                return

        if delete_entry(entry_date):
            self._load_entries()
            self.preview_pane.clear()
            self._update_calendar()
            self.status_bar.set_message(f"삭제됨: {entry_date}")
        else:
            messagebox.showerror("오류", "일기 삭제에 실패했습니다.", parent=self)

    # Export methods
    def _export_markdown(self):
        self._export_dialog("markdown")

    def _export_html(self):
        self._export_dialog("html")

    def _export_json(self):
        self._export_dialog("json")

    def _export_dialog(self, format_type: str):
        extensions = {
            "markdown": [("Markdown 파일", "*.md")],
            "html": [("HTML 파일", "*.html")],
            "json": [("JSON 파일", "*.json")],
        }

        filepath = filedialog.asksaveasfilename(
            defaultextension=f".{format_type}",
            filetypes=extensions[format_type],
            title=f"{format_type.upper()}으로 내보내기",
            initialfile=f"diary_export_{datetime.now().strftime('%Y%m%d')}.{format_type}"
        )

        if not filepath:
            return

        try:
            self.status_bar.show_progress(True)
            self.update()

            if format_type == "markdown":
                count = export_to_markdown(filepath)
            elif format_type == "html":
                count = export_to_html(filepath)
            else:
                count = export_to_json(filepath)

            self.status_bar.show_progress(False)
            messagebox.showinfo(
                "내보내기 완료",
                f"{count}개 일기가 저장되었습니다:\n{filepath}",
                parent=self
            )
            self.status_bar.set_message(f"내보내기 완료: {count}개 항목")
        except Exception as e:
            self.status_bar.show_progress(False)
            messagebox.showerror("내보내기 실패", f"오류가 발생했습니다:\n{e}", parent=self)

    # Settings dialog
    def _show_settings(self):
        SettingsDialog(self, self.config, self._on_settings_changed)

    def _on_settings_changed(self, new_config: AppConfig):
        self.config = new_config
        save_config(new_config)
        self._apply_theme(new_config.theme)
        self._update_calendar()  # 테마 변경 시 잔디 색상 재적용
        # Update editor font size for future dialogs
        self.status_bar.set_message("설정이 저장되었습니다")

    # Utility methods
    def _refresh(self):
        self._load_entries()
        self._update_calendar()
        self.status_bar.set_message("새로고침 완료")

    def _on_window_configure(self, event):
        if event.widget == self and self.config.remember_window_size:
            self.config.window_width = self.winfo_width()
            self.config.window_height = self.winfo_height()

    def _on_close(self):
        if self.config.remember_window_size:
            self.config.window_width = self.winfo_width()
            self.config.window_height = self.winfo_height()
            save_config(self.config)
        self.destroy()


class SettingsDialog(tk.Toplevel):
    """Settings dialog."""

    def __init__(self, parent, config: AppConfig, callback):
        super().__init__(parent)
        self.config = config
        self.callback = callback
        self.result = None

        self.title("⚙️ 설정")
        self.geometry("500x550")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._build_ui()
        self._load_current()

        # Center on parent
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() // 2) - (self.winfo_width() // 2)
        y = parent.winfo_rooty() + (parent.winfo_height() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{x}+{y}")

    def _build_ui(self):
        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # General tab
        general = ttk.Frame(notebook, padding=10)
        notebook.add(general, text="일반")
        self._build_general_tab(general)

        # Editor tab
        editor = ttk.Frame(notebook, padding=10)
        notebook.add(editor, text="에디터")
        self._build_editor_tab(editor)

        # Appearance tab
        appearance = ttk.Frame(notebook, padding=10)
        notebook.add(appearance, text="테마")
        self._build_appearance_tab(appearance)

        # Advanced tab
        advanced = ttk.Frame(notebook, padding=10)
        notebook.add(advanced, text="고급")
        self._build_advanced_tab(advanced)

        # Buttons
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)
        ttk.Button(btn_frame, text="저장", command=self._save).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="취소", command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(btn_frame, text="기본값", command=self._reset_defaults).pack(side=tk.LEFT)

    def _build_general_tab(self, parent):
        # Auto-save
        ttk.Label(parent, text="자동 저장 간격 (초, 0=비활성화):").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.auto_save_var = tk.IntVar()
        ttk.Spinbox(parent, from_=0, to=300, increment=5, textvariable=self.auto_save_var, width=10).grid(row=0, column=1, sticky=tk.W, pady=5)

        # Confirm delete
        self.confirm_delete_var = tk.BooleanVar()
        ttk.Checkbutton(parent, text="삭제 시 확인 대화상자 표시", variable=self.confirm_delete_var).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=5)

        # Start maximized
        self.start_max_var = tk.BooleanVar()
        ttk.Checkbutton(parent, text="시작 시 최대화", variable=self.start_max_var).grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=5)

        # Remember window size
        self.remember_size_var = tk.BooleanVar()
        ttk.Checkbutton(parent, text="창 크기/위치 기억", variable=self.remember_size_var).grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=5)

    def _build_editor_tab(self, parent):
        # Font family
        ttk.Label(parent, text="글꼴:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.font_family_var = tk.StringVar()
        fonts = list(tkfont.families())
        fonts.sort()
        ttk.Combobox(parent, textvariable=self.font_family_var, values=fonts, width=25).grid(row=0, column=1, sticky=tk.W, pady=5)

        # Font size
        ttk.Label(parent, text="기본 글꼴 크기:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.font_size_var = tk.IntVar()
        ttk.Spinbox(parent, from_=8, to=24, textvariable=self.font_size_var, width=10).grid(row=1, column=1, sticky=tk.W, pady=5)

        # Editor font size
        ttk.Label(parent, text="에디터 글꼴 크기:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.editor_font_size_var = tk.IntVar()
        ttk.Spinbox(parent, from_=8, to=24, textvariable=self.editor_font_size_var, width=10).grid(row=2, column=1, sticky=tk.W, pady=5)

        # Word wrap
        self.word_wrap_var = tk.BooleanVar()
        ttk.Checkbutton(parent, text="자동 줄바꿈", variable=self.word_wrap_var).grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=5)

        # Line numbers
        self.line_numbers_var = tk.BooleanVar()
        ttk.Checkbutton(parent, text="줄 번호 표시", variable=self.line_numbers_var).grid(row=4, column=0, columnspan=2, sticky=tk.W, pady=5)

        # Tab spaces
        ttk.Label(parent, text="탭 크기 (스페이스):").grid(row=5, column=0, sticky=tk.W, pady=5)
        self.tab_spaces_var = tk.IntVar()
        ttk.Spinbox(parent, from_=2, to=8, textvariable=self.tab_spaces_var, width=10).grid(row=5, column=1, sticky=tk.W, pady=5)

    def _build_appearance_tab(self, parent):
        # Theme
        ttk.Label(parent, text="테마:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.theme_var = tk.StringVar()
        ttk.Combobox(parent, textvariable=self.theme_var, values=["light", "dark", "system"], width=15, state="readonly").grid(row=0, column=1, sticky=tk.W, pady=5)

        # Preview theme
        ttk.Label(parent, text="미리보기 테마:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.preview_theme_var = tk.StringVar()
        ttk.Combobox(parent, textvariable=self.preview_theme_var, values=["github", "gitlab", "light", "dark"], width=15, state="readonly").grid(row=1, column=1, sticky=tk.W, pady=5)

    def _build_advanced_tab(self, parent):
        # WAL mode
        self.wal_var = tk.BooleanVar()
        ttk.Checkbutton(parent, text="WAL 모드 활성화 (동시 접속 안전성)", variable=self.wal_var).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=5)

        # Backup on startup
        self.backup_var = tk.BooleanVar()
        ttk.Checkbutton(parent, text="시작 시 백업 생성", variable=self.backup_var).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=5)

        # DB info
        from src.db import DB_PATH
        count = get_entry_count()
        first, last = get_date_range()

        info_text = f"데이터베이스: {DB_PATH}\n"
        info_text += f"총 일기 수: {count}개\n"
        if first and last:
            info_text += f"기간: {first} ~ {last}"

        ttk.Label(parent, text=info_text, justify=tk.LEFT, foreground="gray").grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=10)

        ttk.Button(parent, text="데이터베이스 최적화 (VACUUM)", command=self._vacuum_db).grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=5)

    def _vacuum_db(self):
        from src.db import vacuum_db
        vacuum_db()
        messagebox.showinfo("완료", "데이터베이스가 최적화되었습니다.", parent=self)

    def _load_current(self):
        self.auto_save_var.set(self.config.auto_save_interval)
        self.confirm_delete_var.set(self.config.confirm_delete)
        self.start_max_var.set(self.config.start_maximized)
        self.remember_size_var.set(self.config.remember_window_size)
        self.font_family_var.set(self.config.font_family)
        self.font_size_var.set(self.config.font_size)
        self.editor_font_size_var.set(self.config.editor_font_size)
        self.word_wrap_var.set(self.config.word_wrap)
        self.line_numbers_var.set(self.config.show_line_numbers)
        self.tab_spaces_var.set(self.config.tab_spaces)
        self.theme_var.set(self.config.theme)
        self.preview_theme_var.set(self.config.preview_theme)
        self.wal_var.set(self.config.enable_wal)
        self.backup_var.set(self.config.backup_on_startup)

    def _reset_defaults(self):
        from src.config import DEFAULT_CONFIG
        self.config = DEFAULT_CONFIG
        self._load_current()

    def _save(self):
        new_config = AppConfig(
            auto_save_interval=self.auto_save_var.get(),
            confirm_delete=self.confirm_delete_var.get(),
            start_maximized=self.start_max_var.get(),
            remember_window_size=self.remember_size_var.get(),
            font_family=self.font_family_var.get(),
            font_size=self.font_size_var.get(),
            editor_font_size=self.editor_font_size_var.get(),
            word_wrap=self.word_wrap_var.get(),
            show_line_numbers=self.line_numbers_var.get(),
            tab_spaces=self.tab_spaces_var.get(),
            theme=self.theme_var.get(),
            preview_theme=self.preview_theme_var.get(),
            enable_wal=self.wal_var.get(),
            backup_on_startup=self.backup_var.get(),
            # Preserve milestone progress (not editable in settings)
            last_streak_milestone=self.config.last_streak_milestone,
            last_count_milestone=self.config.last_count_milestone,
        )
        self.callback(new_config)
        self.destroy()
