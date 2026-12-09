"""Export diary entries to various formats."""

from datetime import datetime
from pathlib import Path

from src.db import Entry, list_entries


def export_to_markdown(filepath: str, entries: list[Entry] = None) -> int:
    """Export entries to a Markdown file. Returns number of entries exported."""
    if entries is None:
        entries = list_entries(limit=10000)  # Get all

    lines = [
        "# 📔 My Diary Export\n",
        f"*Exported on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n",
        f"*Total entries: {len(entries)}*\n",
        "---\n"
    ]

    # Sort chronologically (oldest first)
    for e in sorted(entries, key=lambda x: x.entry_date):
        lines.append(f"## {e.entry_date}")
        meta = []
        if e.mood:
            meta.append(f"**기분:** {e.mood}")
        if e.tags:
            meta.append(f"**태그:** {e.tags}")
        if meta:
            lines.append("  ".join(meta))
        lines.append("")
        lines.append(e.content or "*(빈 내용)*")
        lines.append("\n---\n")

    Path(filepath).write_text("\n".join(lines), encoding="utf-8")
    return len(entries)


def export_to_json(filepath: str, entries: list[Entry] = None) -> int:
    """Export entries to JSON file."""
    import json
    if entries is None:
        entries = list_entries(limit=10000)

    data = {
        "exported_at": datetime.now().isoformat(),
        "total_entries": len(entries),
        "entries": [
            {
                "date": e.entry_date,
                "content": e.content,
                "mood": e.mood,
                "tags": e.tags.split() if e.tags else [],
                "created_at": e.created_at,
                "updated_at": e.updated_at
            }
            for e in sorted(entries, key=lambda x: x.entry_date)
        ]
    }

    Path(filepath).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(entries)


def export_to_html(filepath: str, entries: list[Entry] = None) -> int:
    """Export entries to a single HTML file with embedded CSS."""
    if entries is None:
        entries = list_entries(limit=10000)

    try:
        import markdown2
        has_markdown = True
    except ImportError:
        has_markdown = False

    html_parts = [
        """<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>My Diary Export</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; max-width: 800px; margin: 0 auto; padding: 2rem; color: #333; }
        h1 { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 0.5rem; }
        h2 { color: #34495e; margin-top: 3rem; padding-top: 1rem; border-top: 1px solid #ecf0f1; }
        .meta { color: #7f8c8d; font-size: 0.9rem; margin-bottom: 1rem; }
        .meta span { margin-right: 1rem; }
        .entry { margin-bottom: 2rem; }
        .date { font-weight: bold; color: #2c3e50; }
        .mood { font-size: 1.2rem; }
        .tags { color: #3498db; }
        .content { white-space: pre-wrap; background: #fafafa; padding: 1rem; border-radius: 4px; border: 1px solid #eee; }
        hr { border: none; border-top: 1px solid #ecf0f1; margin: 2rem 0; }
        .footer { text-align: center; color: #95a5a6; font-size: 0.8rem; margin-top: 3rem; }
        code { background: #f4f4f4; padding: 0.2rem 0.4rem; border-radius: 3px; }
        pre { background: #2d2d2d; color: #f8f8f2; padding: 1rem; border-radius: 4px; overflow-x: auto; }
        pre code { background: none; padding: 0; }
    </style>
</head>
<body>
    <h1>📔 My Diary Export</h1>
    <p>Exported on """ + datetime.now().strftime('%Y-%m-%d %H:%M:%S') + """</p>
    <p>Total entries: """ + str(len(entries)) + """</p>
    <hr>
"""
    ]

    for e in sorted(entries, key=lambda x: x.entry_date):
        html_parts.append('<div class="entry">')
        html_parts.append(f'<h2><span class="date">{e.entry_date}</span></h2>')

        meta_parts = []
        if e.mood:
            meta_parts.append(f'<span class="mood">{e.mood}</span>')
        if e.tags:
            tag_links = " ".join(f'<span class="tag">#{t.lstrip("#")}</span>' for t in e.tags.split())
            meta_parts.append(f'<span class="tags">{tag_links}</span>')
        if meta_parts:
            html_parts.append(f'<div class="meta">{" ".join(meta_parts)}</div>')

        content = e.content or "*(빈 내용)*"
        if has_markdown:
            content = markdown2.markdown(content, extras=["fenced-code-blocks", "tables", "break-on-newline"])
            html_parts.append(f'<div class="content">{content}</div>')
        else:
            # Escape HTML
            content = content.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            html_parts.append(f'<div class="content"><pre>{content}</pre></div>')

        html_parts.append('<hr>')
        html_parts.append('</div>')

    html_parts.append(f"""
    <div class="footer">
        Generated by My Diary App • {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    </div>
</body>
</html>""")

    Path(filepath).write_text("\n".join(html_parts), encoding="utf-8")
    return len(entries)
