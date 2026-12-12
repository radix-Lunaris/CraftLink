"""Integration checks for the headless client Web UI and its local HTTP boundary."""

from __future__ import annotations

import http.client
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

try:
    from tests.support import ROOT, client_import_path
except ModuleNotFoundError:  # unittest discovery uses tests/ as top_level_dir
    from support import ROOT, client_import_path

client_import_path()


class WebServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="craftlink-webui-test-")
        self.env = patch.dict(os.environ, {
            "APPDATA": self.temp.name,
            "LOCALAPPDATA": self.temp.name,
        })
        self.env.start()
        from mclink.webui.app import create_service

        self.service = create_service(open_browser=False)
        # The tests never contact a remote relay.
        self.service.app._maybe_auto_refresh_room_list = lambda: None
        self.server = self.service.server

    def tearDown(self):
        self.service.root.destroy()
        self.service.wait_closed()
        self.env.stop()
        self.temp.cleanup()

    def request(self, method, path, payload=None, token=None, host="127.0.0.1", origin=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=12)
        headers = {"Host": host, "Accept": "application/json"}
        if token is not False:
            headers["X-CraftLink-Token"] = self.server.token if token is None else token
        if origin:
            headers["Origin"] = origin
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        raw = response.read()
        content_type = response.getheader("Content-Type", "")
        data = json.loads(raw) if "json" in content_type and raw else raw
        headers = dict(response.getheaders())
        connection.close()
        return response.status, data, headers

    def action(self, name, payload=None, confirmed=False):
        body = {"action": name, "payload": payload or {}}
        if confirmed:
            body["confirmed"] = True
        return self.request("POST", "/api/action", body)

    def test_static_resources_and_state_schema(self):
        for path in ("/", "/assets/app.js", "/assets/style.css", "/favicon.ico"):
            status, body, headers = self.request("GET", path)
            self.assertEqual(status, 200, path)
            self.assertGreater(len(body), 100, path)
            self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))
            self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        status, state, _ = self.request("GET", "/api/state?logs=1")
        self.assertEqual(status, 200)
        self.assertTrue(state["ok"])
        self.assertEqual(set(state["pages"]), {"home", "rooms", "network", "logs", "settings"})
        self.assertEqual(set(state["buttons"]), {
            "start", "stop", "create_room", "join_room", "leave_room", "members",
            "delete_room", "claim_host", "release_host", "logout", "rename", "rooms_refresh",
        })
        self.assertIn("CraftLink started", state["logs"])
        self.assertNotIn("password", json.dumps(state).lower())
        self.assertNotIn(self.server.token, json.dumps(state))

    def test_authentication_origin_and_routing_guards(self):
        self.assertEqual(self.request("GET", "/api/state", token=False)[0], 401)
        self.assertEqual(self.request("GET", "/api/state", token="wrong")[0], 401)
        self.assertEqual(self.request("GET", "/api/state", host="evil.example")[0], 401)
        self.assertEqual(self.request("GET", "/api/state", origin="https://evil.example")[0], 401)
        self.assertEqual(self.request("GET", "/api/state", origin="http://evil.example")[0], 401)
        self.assertEqual(self.request("GET", "/../config.json")[0], 404)
        self.assertEqual(self.request("POST", "/api/action", {"action": "eval"})[0], 404)

    def test_safe_actions_settings_and_appearance_preserve_engine(self):
        engine = self.service.app.engine
        status, response, _ = self.action("mode", {"mode": "auto"})
        self.assertEqual(status, 200, response)
        self.assertEqual(response["state"]["config"]["mode"], "auto")
        for language in ("en", "ja", "zh"):
            status, response, _ = self.action("language", {"language": language})
            self.assertEqual(status, 200, response)
            self.assertEqual(response["state"]["config"]["ui_language"], language)
            self.assertIs(self.service.app.engine, engine)
        for theme in ("light", "system", "dark"):
            status, response, _ = self.action("theme", {"theme": theme})
            self.assertEqual(status, 200, response)
            self.assertEqual(response["state"]["config"]["ui_theme"], theme)
            self.assertIs(self.service.app.engine, engine)
        for key, value in (("mc_port", 25567), ("local_port", 25568)):
            status, response, _ = self.action("commit_port", {"key": key, "value": value})
            self.assertEqual(status, 200, response)
            self.assertEqual(int(response["state"]["config"][key]), value)
        status, response, _ = self.action("commit_max_players", {"value": 12})
        self.assertEqual(status, 200, response)
        self.assertEqual(int(response["state"]["config"]["max_players"]), 12)
        status, response, _ = self.action("set_server", {"server_host": "relay.example", "server_port": 19101})
        self.assertEqual(status, 200, response)
        self.assertEqual(response["state"]["config"]["server_host"], "relay.example")
        self.assertEqual(self.action("set_server", {"server_host": "x", "server_port": 0})[0], 400)

    def test_members_logs_and_download(self):
        status, response, _ = self.action("show_members")
        self.assertEqual(status, 200, response)
        self.assertTrue(response["state"]["members_open"])
        status, response, _ = self.action("close_members")
        self.assertFalse(response["state"]["members_open"])
        status, response, _ = self.action("copy_log")
        self.assertEqual(status, 200)
        self.assertIn("CraftLink started", response["result"]["clipboard"])
        status, response, _ = self.action("clear_log")
        self.assertEqual(status, 200)
        self.assertEqual(response["state"]["logs"], "")
        status, body, headers = self.request("GET", "/api/logs/download")
        self.assertEqual(status, 200)
        self.assertIn("attachment", headers.get("Content-Disposition", ""))

    def test_sensitive_and_invalid_actions(self):
        self.assertEqual(self.action("login", {"username": "x"})[0], 400)
        self.assertEqual(self.action("rename", {"new_name": "newname"})[0], 409)
        self.assertEqual(self.action("commit_port", {"key": "mc_port", "value": "abc"})[0], 400)
        self.assertEqual(self.action("commit_max_players", {"value": 1})[0], 400)
        status, response, _ = self.action("create_room", {"room": "bad\nroom"})
        self.assertEqual(status, 200)
        self.assertTrue(response["state"]["notifications"])

    def test_credential_prefill_is_explicit_and_never_in_state(self):
        from mclink.config import credentials

        from mclink.config.settings import APP_VERSION

        self.assertTrue(credentials.save("alice", "secret1", APP_VERSION))
        status, response, _ = self.action("credential_prefill")
        self.assertEqual(status, 200)
        self.assertEqual(response["result"]["username"], "alice")
        self.assertEqual(response["result"]["password"], "secret1")
        self.assertTrue(response["result"]["remember"])
        _, state, _ = self.request("GET", "/api/state?logs=1")
        self.assertNotIn("secret1", json.dumps(state))

    def test_embedded_window_owns_startup_and_close_lifecycle(self):
        from mclink.webui.app import run_embedded_window

        class ClosedHook:
            def __init__(self):
                self.callbacks = []

            def __iadd__(self, callback):
                self.callbacks.append(callback)
                return self

        window = Mock()
        window.events = SimpleNamespace(closed=ClosedHook())
        # Closing the native window while connected cannot ask an invisible
        # page to confirm. Both the native callback and start() return can fire.
        def native_close():
            self.service.app.running = True
            for callback in window.events.closed.callbacks:
                callback()
        webview = SimpleNamespace(create_window=Mock(return_value=window),
                                  start=Mock(side_effect=native_close))
        with patch.dict(sys.modules, {"webview": webview}), patch("webbrowser.open") as external:
            import threading
            engine = self.service.app.engine
            with patch.object(engine, "shutdown", wraps=engine.shutdown) as shutdown:
                worker = threading.Thread(target=run_embedded_window, args=(self.service,), daemon=True)
                worker.start()
                worker.join(6)
                self.assertFalse(worker.is_alive(), "Native close left the WebUI process waiting")
                shutdown.assert_called_once()
                self.assertFalse(self.server._thread.is_alive())

        args, kwargs = webview.create_window.call_args
        self.assertEqual(args[1], self.server.startup_url)
        self.assertEqual(kwargs["width"], 1440)
        self.assertEqual(kwargs["height"], 960)
        self.assertEqual(kwargs["min_size"], (960, 640))
        webview.start.assert_called_once_with()
        self.assertEqual(len(window.events.closed.callbacks), 1)
        window.destroy.assert_not_called()
        external.assert_not_called()
        self.assertNotEqual(self.service.root.state(), "normal")

    def test_room_column_model_and_status_classes_are_stable(self):
        source = (ROOT / "client/mclink/webui/assets/app.js").read_text(encoding="utf-8")
        self.assertIn("const keys = [...ROOM_KEYS];", source)
        self.assertIn("'display', 'owner', 'host_text', 'members', 'players_text', 'state_text'", source)
        self.assertIn("element('span', 'status-item-label'", source)
        self.assertIn("element('strong', 'status-item-value'", source)
        css = (ROOT / "client/mclink/webui/assets/style.css").read_text(encoding="utf-8")
        self.assertIn("grid-template-columns: minmax(0, 1fr)", css)
        self.assertIn(".rooms-table td:nth-child(-n+3)", css)

    def test_room_state_never_exposes_raw_engine_attributes(self):
        from mclink.core.room import RoomState

        state = RoomState(
            room="r1", room_name="房间", client_id="cli-1", username="radix",
            is_owner=True, is_host=False, host_claimed=False, host_name="",
            owner_id="cli-1", member_names={"cli-1": "radix"},
            members=4, world_players=3, max_players=8,
        )
        self.service.app.engine.room_state = lambda: state
        room = self.service.snapshot()["room"]
        self.assertIsNotNone(room)
        for leaked in ("owner_name", "host_name", "world_players", "is_owner",
                       "is_host", "own_name", "username",
                       "client_id", "max_players", "mode"):
            self.assertNotIn(leaked, room)
        self.assertEqual(room["role"], "owner")
        self.assertEqual(room["owner"], "radix")
        self.assertEqual(room["members"], 4)
        self.assertEqual(room["players_text"], "3 / 8")
        self.assertEqual(room["state_text"], "有玩家")
        self.assertEqual(room["host_text"], "（还没人认领）")

    def test_room_detail_panel_uses_a_fixed_field_list(self):
        source = (ROOT / "client/mclink/webui/assets/app.js").read_text(encoding="utf-8")
        self.assertIn("const ROOM_DETAIL_KEYS = ['display', 'owner', 'host_text', 'members', 'players_text', 'state_text'];", source)
        self.assertNotIn("orderedKeys([room]", source)
        self.assertIn("room-role-line", source)

    def test_connection_details_use_structured_cards(self):
        html = (ROOT / "client/mclink/webui/assets/index.html").read_text(encoding="utf-8")
        source = (ROOT / "client/mclink/webui/assets/app.js").read_text(encoding="utf-8")
        self.assertIn('id="connections-list"', html)
        self.assertNotIn('id="connections-table"', html)
        self.assertIn("STATUS_GROUPS", source)
        self.assertIn("connectionFieldHasValue", source)
        self.assertIn("CONNECTION_DETAIL_FIELDS.forEach", source)
        self.assertNotIn("orderedKeys(rows, CONNECTION_KEYS)", source)

    def test_fixed_chrome_has_intersection_and_dialog_guards(self):
        source = (ROOT / "client/mclink/webui/assets/app.js").read_text(encoding="utf-8")
        self.assertIn("dockOverlap", source)
        self.assertIn("navOverlap", source)
        self.assertIn("dialog[open]", source)
        self.assertIn("nav-hidden", source)
        css = (ROOT / "client/mclink/webui/assets/style.css").read_text(encoding="utf-8")
        self.assertIn("body.dock-hidden .action-dock", css)
        self.assertIn("body.nav-hidden .studio-nav", css)
        self.assertIn("transition: opacity var(--duration)", css)
        self.assertIn("prefers-reduced-motion", css)

    def test_shutdown_endpoint_closes_controller_and_server(self):
        self.service.app.running = True
        status, response, _ = self.request("POST", "/api/shutdown", {})
        self.assertEqual(status, 200)
        self.assertTrue(response["closing"])
        self.assertTrue(self.service.root._destroyed.wait(6))
        self.assertFalse(self.service.root.state() == "normal")


if __name__ == "__main__":
    unittest.main()
