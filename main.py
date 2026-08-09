#!/usr/bin/env python3
"""Entry point for Game Project Backup Manager."""

from __future__ import annotations

import sys


def main() -> None:
    try:
        import tkinter  # noqa: F401
    except ModuleNotFoundError:
        print(
            "tkinter is required to run the UI.\n"
            "On Windows, install Python from python.org (includes tkinter).\n"
            "On Debian/Ubuntu: sudo apt install python3-tk",
            file=sys.stderr,
        )
        raise SystemExit(1) from None

    from backup_app.gui import run_app

    run_app()


if __name__ == "__main__":
    main()
