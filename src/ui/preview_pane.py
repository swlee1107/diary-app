"""Markdown preview pane with HTML rendering support."""

import tkinter as tk
from tkinter import ttk

try:
    from tkinterweb import HtmlFrame
    HAS_TKINTERWEB = True
except ImportError:
    HAS_TKINTERWEB = False
    HtmlFrame = None


class PreviewPane(ttk.Frame):
    """Markdown preview pane with optional rich HTML rendering."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.current_entry = None
        self._build_ui()

    def _build_ui(self):
        # Header
        header = ttk.Frame(self)
        header.pack(fill=tk.X, pady=(0, 5))
        ttk.Label(header, text="📖 미리보기", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT)

        # Content area
        if HAS_TKINTERWEB:
            self.html_view = HtmlFrame(self, horizontal_scrollbar="auto")
            self.html_view.pack(fill=tk.BOTH, expand=True)
            self._use_html = True
        else:
            # Fallback to plain text
            text_frame = ttk.Frame(self)
            text_frame.pack(fill=tk.BOTH, expand=True)

            self.text_view = tk.Text(
                text_frame, wrap=tk.WORD, state=tk.DISABLED,
                font=("Segoe UI", 10), padx=10, pady=10,
                background="#fafafa", relief=tk.FLAT
            )
            scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.text_view.yview)
            self.text_view.configure(yscrollcommand=scrollbar.set)

            self.text_view.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            self._use_html = False

    def show_entry(self, entry):
        """Display an entry in the preview pane."""
        self.current_entry = entry

        if not entry:
            self.clear()
            return

        if self._use_html:
            self._render_html(entry)
        else:
            self._render_text(entry)

    def _render_html(self, entry):
        """Render entry as HTML using tkinterweb."""
        # Build HTML content
        html_parts = [
            """<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
               line-height: 1.7; padding: 20px; color: #333; max-width: 100%; }
        h1 { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 0.5rem; }
        h2, h3 { color: #34495e; margin-top: 1.5em; }
        .meta { color: #7f8c8d; font-size: 0.9rem; margin-bottom: 1rem; }
        .mood { font-size: 1.3rem; margin-right: 0.5rem; }
        .tag { background: #e8f4fd; color: #3498db; padding: 0.2rem 0.6rem;
               border-radius: 12px; font-size: 0.85rem; margin-right: 0.4rem; display: inline-block; }
        .content { white-space: pre-wrap; }
        code { background: #f4f4f4; padding: 0.2rem 0.4rem; border-radius: 3px; font-family: 'Consolas', monospace; }
        pre { background: #2d2d2d; color: #f8f8f2; padding: 1rem; border-radius: 4px; overflow-x: auto; }
        pre code { background: none; padding: 0; }
        blockquote { border-left: 3px solid #3498db; padding-left: 1rem; color: #666; margin: 1rem 0; }
        table { border-collapse: collapse; width: 100%; margin: 1rem 0; }
        th, td { border: 1px solid #ddd; padding: 0.5rem; text-align: left; }
        th { background: #f4f4f4; }
        img { max-width: 100%; height: auto; border-radius: 4px; }
        hr { border: none; border-top: 1px solid #ecf0f1; margin: 2rem 0; }
    </style>
</head>
<body>
"""
        ]

        # Title with date
        html_parts.append(f"<h1>{entry.entry_date}</h1>")

        # Meta info
        meta_parts = []
        if entry.mood:
            meta_parts.append(f'<span class="mood">{entry.mood}</span>')
        if entry.tags:
            tags_html = " ".join(f'<span class="tag">#{t.lstrip("#")}</span>' for t in entry.tags.split())
            meta_parts.append(f'<span class="tags">{tags_html}</span>')
        if meta_parts:
            html_parts.append(f'<div class="meta">{" ".join(meta_parts)}</div>')

        # Content - try markdown2 if available
        content = entry.content or "*(빈 내용)*"
        try:
            import markdown2
            content = markdown2.markdown(content, extras=[
                "fenced-code-blocks", "tables", "break-on-newline",
                "strike", "task_list", "cuddled-lists"
            ])
        except ImportError:
            # Basic markdown-like formatting
            content = self._basic_markdown_to_html(content)

        html_parts.append(f'<div class="content">{content}</div>')
        html_parts.append("</body></html>")

        html_content = "\n".join(html_parts)
        self.html_view.load_html(html_content)

    def _basic_markdown_to_html(self, text: str) -> str:
        """Convert basic markdown to HTML without external dependencies."""
        import re

        # Escape HTML first
        text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        # Headers
        text = re.sub(r'^### (.+)$', r'<h3>\1</h3>', text, flags=re.MULTILINE)
        text = re.sub(r'^## (.+)$', r'<h2>\1</h2>', text, flags=re.MULTILINE)
        text = re.sub(r'^# (.+)$', r'<h1>\1</h1>', text, flags=re.MULTILINE)

        # Bold and italic
        text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
        text = re.sub(r'\*(.+?)\*', r'<em>\1</em>', text)

        # Code
        text = re.sub(r'`(.+?)`', r'<code>\1</code>', text)

        # Code blocks
        text = re.sub(r'```(\w*)\n(.*?)\n```', r'<pre><code class="language-\1">\2</code></pre>', text, flags=re.DOTALL)

        # Links
        text = re.sub(r'\[(.+?)\]\((.+?)\)', r'<a href="\2">\1</a>', text)

        # Line breaks
        text = text.replace("\n", "<br>\n")

        # Horizontal rule
        text = re.sub(r'^---+$', '<hr>', text, flags=re.MULTILINE)

        return text

    def _render_text(self, entry):
        """Render entry as plain text (fallback)."""
        self.text_view.config(state=tk.NORMAL)
        self.text_view.delete("1.0", tk.END)

        lines = [f"{entry.entry_date}"]
        if entry.mood:
            lines[0] += f"  {entry.mood}"
        if entry.tags:
            lines[0] += f"  [{entry.tags}]"
        lines.append("")
        lines.append(entry.content or "(빈 내용)")

        self.text_view.insert(tk.END, "\n".join(lines))
        self.text_view.config(state=tk.DISABLED)

    def clear(self):
        """Clear the preview."""
        self.current_entry = None
        if self._use_html:
            self.html_view.load_html("<html><body><p style='color:#999;text-align:center;padding:2rem'>일기를 선택하세요</p></body></html>")
        else:
            self.text_view.config(state=tk.NORMAL)
            self.text_view.delete("1.0", tk.END)
            self.text_view.insert(tk.END, "일기를 선택하세요")
            self.text_view.config(state=tk.DISABLED)


def get_preview_capabilities() -> dict:
    """Return information about available preview features."""
    return {
        "html_rendering": HAS_TKINTERWEB,
        "markdown2_available": False,
    }

try:
    import importlib.util
    if importlib.util.find_spec("markdown2") is not None:
        get_preview_capabilities()["markdown2_available"] = True
except ImportError:
    pass
