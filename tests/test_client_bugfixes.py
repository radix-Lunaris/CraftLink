"""Focused regressions for defects found during the Web client refactor."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

try:
    from tests.support import ROOT, client_import_path
except ModuleNotFoundError:  # unittest discovery uses tests/ as top_level_dir
    from support import ROOT, client_import_path

client_import_path()


class ClientBugfixTests(unittest.TestCase):
    def test_recovery_timeout_constants_exist(self):
        from mclink.gui import presentation

        self.assertGreaterEqual(presentation.MODE_SWITCH_SILENT_MAX_S, 45)
        self.assertGreaterEqual(presentation.HOST_GONE_DEFER_MAX_S, 45)

    def test_rename_confirmation_constants_match(self):
        from mclink.gui.auth_ui import RenameDialog

        self.assertEqual(RenameDialog.RENAME_WINDOW_DAYS, RenameDialog.SELF_WINDOW_DAYS)
        self.assertEqual(RenameDialog.RENAME_LIMIT, RenameDialog.SELF_LIMIT)

    def test_strict_server_port_parser(self):
        from mclink.gui.controller import ClientController
        from mclink.webui.runtime import WebVar

        self.assertRaises(ValueError, ClientController._port_or_default, SimpleNamespace(port_var=WebVar("abc")))
        self.assertRaises(ValueError, ClientController._port_or_default, SimpleNamespace(port_var=WebVar("70000")))
        empty = SimpleNamespace(port_var=WebVar(""))
        self.assertEqual(ClientController._port_or_default(empty), 19100)
        valid = SimpleNamespace(port_var=WebVar("19101"))
        self.assertEqual(ClientController._port_or_default(valid), 19101)

    def test_config_schema_rejects_only_bad_fields(self):
        from mclink.config import settings

        with tempfile.TemporaryDirectory(prefix="craftlink-config-test-") as directory:
            with patch.dict(os.environ, {"APPDATA": directory, "LOCALAPPDATA": directory}):
                path = Path(settings.config_path())
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({
                    "client_id": "preserve-me",
                    "server_host": "relay.example",
                    "server_port": "19101",
                    "mc_port": ["not-a-port"],
                    "ui_language": [],
                    "ui_theme": {"bad": True},
                    "mode": "invalid",
                }), encoding="utf-8")
                config = settings.load_config()
                self.assertEqual(config.client_id, "preserve-me")
                self.assertEqual(config.server_host, "relay.example")
                self.assertEqual(config.server_port, 19101)
                self.assertEqual(config.mc_port, 25565)
                self.assertEqual(config.ui_language, "zh")
                self.assertEqual(config.ui_theme, "dark")
                self.assertEqual(config.mode, "relay")

    def test_credential_metadata_tamper_is_detected(self):
        from mclink.config import credentials

        with tempfile.TemporaryDirectory(prefix="craftlink-credential-test-") as directory:
            with patch.dict(os.environ, {"APPDATA": directory, "LOCALAPPDATA": directory}):
                self.assertTrue(credentials.save("alice", "secret1", "5.1.8"))
                self.assertEqual(credentials.load("5.1.8"), ("alice", "secret1"))
                path = Path(credentials._storage_path())
                payload = json.loads(path.read_text(encoding="utf-8"))
                payload["username"] = "mallory"
                path.write_text(json.dumps(payload), encoding="utf-8")
                self.assertEqual(credentials.load("5.1.8"), (None, None))

                self.assertTrue(credentials.save("alice", "secret1", "5.1.8"))
                payload = json.loads(path.read_text(encoding="utf-8"))
                payload["app_version"] = "5.1.8"
                payload["username"] = "mallory"
                path.write_text(json.dumps(payload), encoding="utf-8")
                self.assertEqual(credentials.load("5.1.8"), (None, None))
                self.assertFalse(list(path.parent.glob(".craftlink-credential-*")))

    def test_async_task_cancel_ignores_late_result(self):
        from mclink.gui.auth_ui import AsyncTask
        from mclink.webui.runtime import WebRoot, WebWidget

        root = WebRoot()
        try:
            widget = WebWidget()
            started = threading.Event()
            release = threading.Event()
            callbacks = []

            def work():
                started.set()
                release.wait(2)
                return "late-result"

            task = AsyncTask(widget, work, on_success=callbacks.append)
            task.start()
            self.assertTrue(started.wait(1))
            task.cancel()
            release.set()
            time.sleep(0.15)
            self.assertEqual(callbacks, [])
        finally:
            root.destroy()

    def test_started_updates_are_serial_and_latest_wins(self):
        from mclink.gui.controller import ClientController

        room = object()
        entered = threading.Event()
        release = threading.Event()
        calls = []

        class Engine:
            def room_current(self):
                return room

            def room_set_started(self, value):
                if not calls:
                    entered.set()
                    release.wait(2)
                calls.append(value)

        engine = Engine()
        owner = SimpleNamespace(
            engine=engine,
            _started_reported=None,
            _started_report_lock=threading.Lock(),
            _started_report_pending=None,
            _started_report_worker=None,
            log=lambda *args, **kwargs: None,
        )
        self.assertTrue(ClientController._report_started(owner, True))
        self.assertTrue(entered.wait(1))
        self.assertTrue(ClientController._report_started(owner, False))
        release.set()
        owner._started_report_worker.join(timeout=2)
        self.assertEqual(calls, [True, False])

    def test_logger_initializes_one_handler(self):
        from mclink import log as logmod

        logmod.reset()
        with tempfile.TemporaryDirectory(prefix="craftlink-log-test-") as directory:
            with patch.dict(os.environ, {"APPDATA": directory, "LOCALAPPDATA": directory}):
                loggers = []
                threads = [threading.Thread(target=lambda: loggers.append(logmod.logger())) for _ in range(8)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
                self.assertTrue(all(item is loggers[0] for item in loggers))
                self.assertEqual(len(loggers[0].handlers), 1)
                logmod.close()
        logmod.close()


if __name__ == "__main__":
    unittest.main()
