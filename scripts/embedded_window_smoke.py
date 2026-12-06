"""Open the real embedded CraftLink window and verify its DOM and shutdown.

This does not open an external browser or contact a relay. The report is
written only when the native WebView window rendered the actual Studio UI.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))


def main():
    import webview
    from mclink.webui.app import create_service, run_embedded_window

    profile = tempfile.TemporaryDirectory(prefix="craftlink-embedded-smoke-")
    os.environ["APPDATA"] = profile.name
    os.environ["LOCALAPPDATA"] = profile.name
    service = create_service(port=8767, open_browser=False)
    service.app._maybe_auto_refresh_room_list = lambda: None
    report = ROOT / "logs" / "embedded-window-smoke.json"
    report.parent.mkdir(exist_ok=True)

    def probe():
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if webview.windows:
                    try:
                        value = webview.windows[0].evaluate_js("""JSON.stringify({
                            title: document.title,
                            activePage: document.querySelector('.page:not([hidden])')?.dataset.page,
                            header: !!document.querySelector('.studio-header'),
                            dock: !!document.querySelector('.action-dock'),
                            rules: document.styleSheets.length,
                            externalBrowser: false
                        })""")
                        payload = json.loads(value)
                        if payload.get("activePage") == "home" and payload.get("header") and payload.get("dock"):
                            payload["ok"] = True
                            report.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
                            request = urllib.request.Request(
                                "http://127.0.0.1:8767/api/shutdown",
                                data=b"{}",
                                headers={
                                    "Content-Type": "application/json",
                                    "X-CraftLink-Token": service.server.token,
                                },
                                method="POST",
                            )
                            with urllib.request.urlopen(request, timeout=5) as response:
                                response.read()
                            return
                    except Exception:
                        pass
                time.sleep(0.25)
            report.write_text(json.dumps({"ok": False, "error": "native window DOM was not ready"}) + "\n", encoding="utf-8")
            service.root.destroy()
        except Exception as exc:
            report.write_text(json.dumps({"ok": False, "error": str(exc)}) + "\n", encoding="utf-8")
            service.root.destroy()

    threading.Thread(target=probe, name="embedded-window-probe", daemon=True).start()
    try:
        run_embedded_window(service)
    finally:
        service.close()
        profile.cleanup()
    if not report.exists():
        raise SystemExit("No embedded-window report produced")
    print(report.read_text(encoding="utf-8"), end="")


if __name__ == "__main__":
    main()
