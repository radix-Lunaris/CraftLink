"""Shared test paths."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def client_import_path():
    path = str(ROOT / "client")
    if path not in sys.path:
        sys.path.insert(0, path)
