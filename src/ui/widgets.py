"""Custom Tkinter widgets for the diary app."""

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk


class Toolbar(ttk.Frame):
    """Custom toolbar with buttons and search."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, padding=5, **kwargs)
        self._buttons = {}
        self._build()

    def _build(self):
        # Left side buttons
        left_frame = ttk.Frame(self)
        left_frame.pack(side=tk.LEFT, fill=tk.Y)

        # Right side search
        right_frame = ttk.Frame(self)
        right_frame.pack(side=tk.RIGHT, fill=tk.Y)

        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(right_frame, textvariable=self.search_var, width=25)
        self.search_entry.pack(side=tk.LEFT, padx=(0, 5))

    def add_button(self, name: str, text: str, command: Callable, side: str = "left", **kwargs):
        """Add a button to the toolbar."""
        target = self.winfo_children()[0] if side == "left" else self.winfo_children()[1]
        btn = ttk.Button(target, text=text, command=command, **kwargs)
        btn.pack(side=tk.LEFT, padx=2)
        self._buttons[name] = btn
        return btn

    def get_button(self, name: str) -> ttk.Button | None:
        return self._buttons.get(name)


class StatusBar(ttk.Frame):
    """Status bar with message and optional progress."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, relief=tk.SUNKEN, padding=(5, 2), **kwargs)
        self.message_var = tk.StringVar(value="준비")
        self.label = ttk.Label(self, textvariable=self.message_var, anchor=tk.W)
        self.label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.progress = ttk.Progressbar(self, mode="indeterminate", length=100)
        self.streak_label = ttk.Label(self, text="", foreground="#e67e22")

    def set_streak(self, text: str):
        """Show/hide the writing streak badge (e.g. '🔥 7일 연속')."""
        if text:
            self.streak_label.config(text=text)
            self.streak_label.pack(side=tk.RIGHT, padx=(5, 10))
        else:
            self.streak_label.pack_forget()

    def set_message(self, message: str):
        self.message_var.set(message)

    def show_progress(self, show: bool = True):
        if show:
            self.progress.pack(side=tk.RIGHT, padx=(10, 0))
            self.progress.start(10)
        else:
            self.progress.stop()
            self.progress.pack_forget()


class MoodComboBox(ttk.Combobox):
    """Combobox with predefined mood emojis."""

    MOODS = ["😊", "😢", "😡", "😴", "🤔", "😍", "😰", "🙂", "😐", "🥳", "😔", "😤"]

    def __init__(self, parent, **kwargs):
        super().__init__(parent, values=self.MOODS, width=6, **kwargs)
        self.set("")


class TagEntry(ttk.Entry):
    """Entry widget for tags with hint."""

    def __init__(self, parent, **kwargs):
        self.var = tk.StringVar()
        super().__init__(parent, textvariable=self.var, width=30, **kwargs)
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self._hint = "태그 입력 (공백으로 구분, 예: #일상 #공부)"
        self._show_hint()

    def _show_hint(self):
        if not self.var.get():
            self.insert(0, self._hint)
            self.config(foreground="gray")

    def _on_focus_in(self, event):
        if self.get() == self._hint:
            self.delete(0, tk.END)
            self.config(foreground="black")

    def _on_focus_out(self, event):
        self._show_hint()

    def get_tags(self) -> str:
        text = self.var.get()
        return "" if text == self._hint else text.strip()


class LineNumberCanvas(tk.Canvas):
    """Canvas for displaying line numbers next to a Text widget."""

    def __init__(self, parent, text_widget: tk.Text, **kwargs):
        super().__init__(parent, width=40, highlightthickness=0, **kwargs)
        self.text_widget = text_widget
        self.text_widget.bind("<<Change>>", self._on_change)
        self.text_widget.bind("<Configure>", self._on_change)
        self.text_widget.bind("<KeyRelease>", self._on_change)
        self.bind("<Button-1>", self._on_click)

    def _on_change(self, event=None):
        self.redraw()

    def _on_click(self, event):
        # Sync scroll with text widget
        self.text_widget.yview_moveto(self.text_widget.yview()[0])

    def redraw(self):
        self.delete("all")

        # Get visible lines
        first_line = int(self.text_widget.index("@0,0").split(".")[0])
        last_line = int(self.text_widget.index(f"@0,{self.text_widget.winfo_height()}").split(".")[0])

        for line_num in range(first_line, last_line + 1):
            y = self.text_widget.dlineinfo(f"{line_num}.0")
            if y:
                self.create_text(2, y[1], anchor="nw", text=str(line_num),
                               fill="gray", font=self.text_widget.cget("font"))

        # Update width based on max line number
        max_lines = int(self.text_widget.index("end-1c").split(".")[0])
        char_width = self.font.measure("9") if hasattr(self, 'font') else 8
        self.config(width=char_width * len(str(max_lines)) + 10)


class SearchableTreeview(ttk.Treeview):
    """Treeview with built-in search filtering."""

    def __init__(self, parent, columns, **kwargs):
        super().__init__(parent, columns=columns, show="headings", **kwargs)
        self._all_items = {}  # iid -> values
        self._search_columns = []

    def set_search_columns(self, column_indices: list[int]):
        """Set which columns to search."""
        self._search_columns = column_indices

    def add_item(self, iid: str, values: tuple):
        """Add item to both tree and internal storage."""
        self._all_items[iid] = values
        self.insert("", tk.END, iid=iid, values=values)

    def clear(self):
        """Clear all items."""
        self._all_items.clear()
        self.delete(*self.get_children())

    def filter(self, query: str):
        """Filter items by query string."""
        self.delete(*self.get_children())
        query = query.lower().strip()

        if not query:
            for iid, values in self._all_items.items():
                self.insert("", tk.END, iid=iid, values=values)
        else:
            for iid, values in self._all_items.items():
                if any(query in str(values[i]).lower() for i in self._search_columns if i < len(values)):
                    self.insert("", tk.END, iid=iid, values=values)


class Tooltip:
    """Simple tooltip for widgets."""

    def __init__(self, widget, text: str, delay: int = 500):
        self.widget = widget
        self.text = text
        self.delay = delay
        self.tooltip = None
        self._after_id = None

        widget.bind("<Enter>", self._on_enter)
        widget.bind("<Leave>", self._on_leave)
        widget.bind("<ButtonPress>", self._on_leave)

    def _on_enter(self, event):
        self._after_id = self.widget.after(self.delay, self._show)

    def _on_leave(self, event):
        if self._after_id:
            self.widget.after_cancel(self._after_id)
            self._after_id = None
        self._hide()

    def _show(self):
        if self.tooltip:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5
        self.tooltip = tk.Toplevel(self.widget)
        self.tooltip.wm_overrideredirect(True)
        self.tooltip.wm_geometry(f"+{x}+{y}")
        label = tk.Label(self.tooltip, text=self.text, background="#ffffe0",
                        relief=tk.SOLID, borderwidth=1, font=("Segoe UI", 9))
        label.pack()

    def _hide(self):
        if self.tooltip:
            self.tooltip.destroy()
            self.tooltip = None
