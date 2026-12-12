#!/usr/bin/env python3
"""Quick Tkinter smoke test: open diary-app MainWindow briefly, then close."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.ui.main_window import MainWindow
app = MainWindow()
print("MainWindow created OK")
print_oked = app.tk
