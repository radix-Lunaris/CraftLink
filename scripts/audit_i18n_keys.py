"""Report t() keys used by the panel that have no English translation.

The English table lives in panel/lib/i18n.php.  Every visible Chinese string
passed through t() should have an entry there; a missing entry silently falls
back to Chinese in the English UI, which is a real (if minor) regression.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "panel"
I18N = PANEL / "lib" / "i18n.php"

CALL = re.compile(r"""\bt\(\s*(['"])(.*?)(?<!\\)\1""", re.DOTALL)
ENTRY = re.compile(r"""^\s*(['"])(.*?)(?<!\\)\1\s*=>""", re.MULTILINE)


def strip_php_comments(text: str) -> str:
    """Remove // and /* */ comments so prose examples are not audited."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r"(?m)^\s*//.*$", "", text)
    text = re.sub(r"(?m)\s//[^\n]*$", "", text)
    return text


def main() -> int:
    table_text = I18N.read_text(encoding="utf-8")
    start = table_text.index("function panel_english_table")
    body = table_text[start:]

    keys: set[str] = set()
    for match in ENTRY.finditer(body):
        keys.add(match.group(2))

    used: dict[str, list[str]] = {}
    for path in sorted((PANEL / "web").rglob("*.php")):
        text = strip_php_comments(path.read_text(encoding="utf-8"))
        for match in CALL.finditer(text):
            key = match.group(2)
            used.setdefault(key, []).append(str(path.relative_to(ROOT)))

    missing = sorted(k for k in used if k not in keys)
    if not missing:
        print(f"OK: all {len(used)} t() keys have English translations")
        return 0

    print(f"Missing English translations: {len(missing)}")
    for key in missing:
        places = sorted(set(used[key]))
        print(f"- {key!r}  <- {', '.join(places)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
