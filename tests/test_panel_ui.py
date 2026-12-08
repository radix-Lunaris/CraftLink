"""Regression contracts for the CraftLink PHP Web panel.

Static checks run everywhere. PHP lint/helper tests run when PHP is available
(or when CRAFTLINK_PHP points at an isolated PHP executable).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "panel"
VIEWS = PANEL / "web" / "views"
PHP = os.environ.get("CRAFTLINK_PHP") or shutil.which("php")


def read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def baseline(relative: str) -> str:
    return subprocess.run(
        ["git", "show", f"HEAD:{relative}"], cwd=ROOT,
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout


class PanelSourceContracts(unittest.TestCase):
    def test_form_actions_and_fields_are_preserved(self) -> None:
        for name in ("dashboard.php", "rooms.php", "users.php", "events.php", "account.php"):
            relative = f"panel/web/views/{name}"
            current = read(relative)
            original = baseline(relative)
            pattern = r'action="index\.php\?action=([a-z_]+)"'
            self.assertEqual(
                set(re.findall(pattern, original)),
                set(re.findall(pattern, current)),
                f"form actions changed in {name}",
            )
            for field in ("csrf", "username", "password", "new_username", "role",
                          "room", "session", "client_id", "name", "value"):
                self.assertEqual(
                    len(re.findall(rf'name="{field}"', original)),
                    len(re.findall(rf'name="{field}"', current)),
                    f"{field} field count changed in {name}",
                )

    def test_dynamic_confirmations_use_complete_json_literals(self) -> None:
        users = read("panel/web/views/users.php")
        self.assertIn("json_encode(", users)
        self.assertNotRegex(users, r"confirm\('\s*<\?=\s*h\(sprintf")
        self.assertNotRegex(users, r"confirm\('\s*<\?=\s*h\(\$name")
        for name in ("dashboard.php", "rooms.php", "events.php"):
            source = read(f"panel/web/views/{name}")
            self.assertNotRegex(source, r"confirm\('\s*<\?=\s*h\(sprintf")

    def test_shared_ui_helpers_cannot_be_missing(self) -> None:
        self.assertIn("require_once __DIR__ . '/views/ui.php'", read("panel/web/login.php"))
        self.assertIn("require_once __DIR__ . '/ui.php'", read("panel/web/views/prefs.php"))
        self.assertIn("require_once __DIR__ . '/ui.php'", read("panel/web/views/layout_header.php"))

    def test_session_and_authorization_guards(self) -> None:
        common = read("panel/lib/common.php")
        index = read("panel/web/index.php")
        self.assertIn("fetch_login_user((string) $sessionUser['username'])", common)
        self.assertIn("is_disabled", common)
        self.assertIn("destroy_session();", common)
        self.assertIn("不能禁用当前登录的账号。", index)
        self.assertIn("去「我的账号」修改", index)
        self.assertIn("(string) $e->getCode() !== '42S22'", common)

    def test_room_close_only_falls_back_on_404(self) -> None:
        index = read("panel/web/index.php")
        for action in ("room_revoke", "room_delete"):
            start = index.index(f"case '{action}':")
            end = index.find("case '", start + 10)
            block = index[start:end if end >= 0 else None]
            self.assertIn("=== 404", block)
            self.assertNotRegex(block, r"!\$result\['ok'\]\s*\)\s*\{\s*\$result = relay_api\('DELETE'")

    def test_live_failures_are_not_fake_zeroes(self) -> None:
        live = read("panel/web/live.php")
        self.assertIn("session_write_close();", live)
        self.assertIn("http_response_code(502);", live)
        failure = live[live.index("if (!$stats['ok'] || !$rooms['ok'])"):]
        failure = failure[:failure.index("echo json_encode([", 20)]
        self.assertNotIn("'rooms' => $liveRooms", failure)
        self.assertNotIn("'members' => $liveMembers", failure)
        self.assertIn("panel_room_metrics($roomList)", live)
        dashboard = read("panel/web/views/dashboard.php")
        self.assertIn("$room_metrics['connected_members']", dashboard)

    def test_live_poller_is_scoped_recursive_and_failure_aware(self) -> None:
        footer = read("panel/web/views/layout_footer.php")
        self.assertIn("if (!liveNodes.length) { return; }", footer)
        self.assertIn("if (inFlight || stopped || document.hidden) { return; }", footer)
        self.assertIn("schedule(INTERVAL * Math.pow(2, backoff));", footer)
        self.assertIn("if (!data || data.ok !== true)", footer)
        self.assertIn("value === null || value === undefined", footer)

    def test_accessibility_and_translation_contracts(self) -> None:
        for path in (PANEL / "web").rglob("*.php"):
            source = path.read_text(encoding="utf-8")
            self.assertNotIn('class="password-toggle" aria-hidden="true"', source, str(path))
        self.assertIn('class="skip-link"', read("panel/web/views/layout_header.php"))
        self.assertIn('aria-current="page"', read("panel/web/views/layout_header.php"))
        self.assertIn("prefers-reduced-motion", read("panel/web/assets/style.css"))
        result = subprocess.run(
            [os.environ.get("PYTHON", "python"), "-B", "scripts/audit_i18n_keys.py"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_account_table_is_seven_columns_with_mobile_cards(self) -> None:
        users = read("panel/web/views/users.php")
        self.assertEqual(users.count('scope="col"'), 7)
        self.assertIn("account-presence", users)
        self.assertIn("class=\"activity\"", users)
        self.assertIn("data-label", users)
        css = read("panel/web/assets/style.css")
        self.assertIn("@keyframes panel-section-in", css)
        self.assertIn("@keyframes panel-row-in", css)
        self.assertIn(".table-shell:has(.users-table)", css)

    def test_css_is_self_contained_and_responsive(self) -> None:
        css = read("panel/web/assets/style.css")
        self.assertNotIn("@import", css)
        self.assertNotIn("url(", css)
        self.assertIn('html[data-theme="light"]', css)
        for width in ("960px", "720px", "560px", "380px"):
            self.assertIn(width, css)
        self.assertEqual(css.count("{"), css.count("}"))


@unittest.skipUnless(PHP, "PHP runtime not available; set CRAFTLINK_PHP to run these checks")
class PanelPhpRuntime(unittest.TestCase):
    def test_lint_every_php_file(self) -> None:
        for path in sorted(PANEL.rglob("*.php")):
            result = subprocess.run(
                [PHP, "-n", "-l", str(path)], capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, f"{path}:\n{result.stdout}{result.stderr}")

    def test_shared_php_helpers(self) -> None:
        result = subprocess.run(
            [PHP, "-n", str(ROOT / "tests" / "panel_unit.php")],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK: panel PHP helper unit checks", result.stdout)


if __name__ == "__main__":
    unittest.main()
