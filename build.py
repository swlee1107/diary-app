#!/usr/bin/env python3
"""Build script for creating standalone executables."""

import sys
import subprocess
import shutil
from pathlib import Path


def run_command(cmd, cwd=None):
    """Run command and return success status."""
    print(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd)
    return result.returncode == 0


def build_nuitka():
    """Build with Nuitka (recommended for Tkinter apps)."""
    print("=" * 60)
    print("Building with Nuitka...")
    print("=" * 60)
    
    # Check if nuitka is installed
    try:
        import nuitka
    except ImportError:
        print("Nuitka not installed. Installing...")
        if not run_command([sys.executable, "-m", "pip", "install", "nuitka"]):
            return False
    
    # Build command
    cmd = [
        sys.executable, "-m", "nuitka",
        "--standalone",
        "--onefile",
        "--enable-plugin=tk-inter",
        "--follow-imports",
        "--include-package=src",
        "--output-dir=dist",
        "--output-filename=diary-app",
        "run.py"
    ]
    
    # Add icon if exists
    icon_path = Path("assets/icon.ico")
    if icon_path.exists():
        cmd.insert(-2, f"--windows-icon-from-ico={icon_path}")
    
    # Linux: add desktop file
    if sys.platform != "win32":
        cmd.append("--linux-desktop-file=diary-app.desktop")
    
    return run_command(cmd)


def build_pyinstaller():
    """Build with PyInstaller (alternative)."""
    print("=" * 60)
    print("Building with PyInstaller...")
    print("=" * 60)
    
    try:
        import PyInstaller
    except ImportError:
        print("PyInstaller not installed. Installing...")
        if not run_command([sys.executable, "-m", "pip", "install", "pyinstaller"]):
            return False
    
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        "--name=diary-app",
        "--add-data=src:src",
        "--add-data=assets:assets",
        "--hidden-import=tkinter",
        "--hidden-import=tkinter.ttk",
        "--hidden-import=sqlite3",
        "--hidden-import=markdown2",
        "--hidden-import=platformdirs",
        "run.py"
    ]
    
    icon_path = Path("assets/icon.ico")
    if icon_path.exists():
        cmd.insert(-1, f"--icon={icon_path}")
    
    return run_command(cmd)


def clean_build():
    """Clean build artifacts."""
    dirs_to_clean = ["build", "dist", "__pycache__", "*.spec"]
    for pattern in dirs_to_clean:
        for path in Path(".").glob(pattern):
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
                print(f"Removed directory: {path}")
            else:
                path.unlink(missing_ok=True)
                print(f"Removed file: {path}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Build diary-app executable")
    parser.add_argument("--tool", choices=["nuitka", "pyinstaller", "both"], default="nuitka",
                        help="Build tool to use")
    parser.add_argument("--clean", action="store_true", help="Clean before building")
    args = parser.parse_args()
    
    if args.clean:
        clean_build()
    
    success = False
    if args.tool in ["nuitka", "both"]:
        success = build_nuitka()
        if not success and args.tool == "both":
            print("Nuitka failed, trying PyInstaller...")
    
    if args.tool in ["pyinstaller", "both"] and not success:
        success = build_pyinstaller()
    
    if success:
        print("\n✅ Build successful!")
        dist_dir = Path("dist")
        if dist_dir.exists():
            for exe in dist_dir.glob("*"):
                print(f"   Output: {exe}")
    else:
        print("\n❌ Build failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()