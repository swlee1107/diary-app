#!/usr/bin/env python3
"""Minimal tkinter test to verify GUI framework works."""
import tkinter as tk
from pathlib import Path

def main():
    root = tk.Tk()
    root.title("Diary App Test")
    root.geometry("400x300")
    
    # Test window icon loading
    try:
        assets_dir = Path(__file__).parent / "assets"
        icon_path = assets_dir / "icon.png"
        if icon_path.exists():
            img = tk.PhotoImage(file=str(icon_path))
            root.iconphoto(True, img)
            print("✅ Icon loaded successfully")
        else:
            print("⚠️ Icon not found, using default")
    except Exception as e:
        print(f"❌ Icon loading failed: {e}")
    
    # Simple UI test
    ttk = tk.ttk
    ttk.Label(root, text="📔 My Diary", font=("Segoe UI", 16)).pack(pady=20)
    ttk.Button(root, text="Test Button", command=root.destroy).pack(pady=10)
    
    root.mainloop()

if __name__ == "__main__":
    main()