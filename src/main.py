"""Main entry point for the diary application."""

from src.ui.main_window import MainWindow


def main():
    """Launch the diary application."""
    app = MainWindow()
    app.mainloop()


if __name__ == "__main__":
    main()
