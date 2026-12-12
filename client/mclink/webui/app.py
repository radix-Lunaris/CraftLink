"""Headless CraftLink controller adapter and local Web service bridge."""

from __future__ import annotations

import contextlib
import dataclasses
import threading
import time
from pathlib import Path

from ..config import credentials
from ..config import settings as cfgmod
from ..gui import controller as controller_mod
from ..gui import i18n, presentation
from ..gui import theme as theme_mod
from ..gui.controller import ClientController
from ..gui.i18n import tr
from .runtime import LogWidget, RoomTree, WebRoot, WebVar, WebWidget
from .server import ApiError, WebUIServer


PAGE_TITLES = {
    "home": "联机工作台",
    "rooms": "房间大厅",
    "network": "连接状态",
    "logs": "运行日志",
    "settings": "设置与账号",
}

#: Extra interface strings that are translated by the panel's own table.
#: The values are looked up in panel/lib/i18n.php; anything missing there
#: falls back to the Chinese source text.
EXTRA_TEXT_TRANSLATIONS = {
    "你是房主，当前由 %s 持有主机身份。": "You own the room; %s currently holds the host seat.",
    "你是房主，还没有主机身份；认领后朋友才能进入你的世界。": "You own the room but the host seat is free; claim it so friends can enter your world.",
    "你持有主机身份，玩家连接后即可进入你的世界。": "You hold the host seat; players can enter your world once they connect.",
    "你是房间成员，主机身份由 %s 持有。": "You are a room member; %s holds the host seat.",
    "你是房间成员，当前还没有人认领主机身份。": "You are a room member and nobody has claimed the host seat yet.",
    "（还没人认领）": "(nobody claimed it yet)",
    "（未开服）": "(not serving)",
    "有玩家": "players inside",
    "空闲": "idle",
}

TEXT_KEYS = sorted(set(PAGE_TITLES.values()) | set(EXTRA_TEXT_TRANSLATIONS) | {
    "当前连接", "连接模式", "房间与身份", "中转服务器", "代理与房间配置",
    "账号", "外观", "语言", "主题", "暗色", "亮色", "跟随系统",
    "开始连接", "停止", "复制", "创建房间", "加入房间", "退出房间",
    "房间成员", "删除我的房间", "认领主机身份 (host)", "释放主机身份",
    "刷新房间", "加入选中房间", "复制日志", "保存日志", "清空日志",
    "打开配置目录", "测试服务器", "恢复默认", "确定", "登录", "退出登录",
    "修改用户名", "未登录", "状态", "身份", "通路", "网络类型",
    "入站可达", "打洞进度", "房间", "房间内在线", "已加入世界",
    "本地连接", "中转延迟", "对端延迟", "实时速度", "累计流量",
    "房间名", "房主", "主机", "玩家", "操作", "用户名", "密码",
    "新的用户名", "当前用户名", "确认改名", "取消", "关闭", "确认",
    "踢出", "成员", "连接状态", "公网 IP（服务端观察）", "实际路径／备用／最近原因",
    "客户端 ID", "空闲", "中继", "P2P 直连", "未知", "在线", "离线",
    "保存", "运行概览", "网络通道独立于游戏", "Host 目标端口",
    "Player 本地代理端口", "人数上限", "服务器", "端口", "密码",
    "记住密码（加密保存在本机；每次更新版本后需重新输入一次）",
    "修改我的用户名和密码", "暂无记录。", "正在获取 ...", "刷新",
    "下载", "设置", "运行状态", "当前房间（真正在线的）", "最近的玩家会话",
    "你是房主，当前由 %s 持有主机身份。",
    "你是房主，还没有主机身份；认领后朋友才能进入你的世界。",
    "你持有主机身份，玩家连接后即可进入你的世界。",
    "你是房间成员，主机身份由 %s 持有。",
    "你是房间成员，当前还没有人认领主机身份。",
    "（还没人认领）",
    "有玩家",
    "空闲",
    "（未开服）",
})

#: The panel's own English table owns these strings; the shared i18n table
#: predates the Web client and is kept for the management panel.
PANEL_TEXT_OVERRIDES = dict(EXTRA_TEXT_TRANSLATIONS)


def panel_text(key: str) -> str:
    """Translate a client-only string in the current interface language."""
    if i18n.current_language() == "en":
        return PANEL_TEXT_OVERRIDES.get(key) or tr(key)
    return key


class ConfirmationRequired(Exception):
    pass


class WebMessageProxy:
    """Route controller dialogs to the browser instead of native message boxes."""

    def __init__(self, app):
        self.app = app

    def _notify(self, kind, title, message, **_kwargs):
        self.app.notify(kind, title, message)
        return None

    def showinfo(self, title, message, **kwargs):
        return self._notify("info", title, message, **kwargs)

    def showwarning(self, title, message, **kwargs):
        return self._notify("warn", title, message, **kwargs)

    def showerror(self, title, message, **kwargs):
        return self._notify("error", title, message, **kwargs)

    def _confirm(self, title, message, **_kwargs):
        if self.app._web_in_action:
            if self.app._web_confirmed:
                self.app._web_confirmed = False
                return True
            raise ConfirmationRequired(f"{title}\n\n{message}")
        # Engine-originated questions cannot block the independent event pump.
        # Leave the safe choice in place and tell the browser what happened.
        self._notify("warn", title, message)
        return False

    def askokcancel(self, title, message, **kwargs):
        return self._confirm(title, message, **kwargs)

    def askyesno(self, title, message, **kwargs):
        return self._confirm(title, message, **kwargs)


class WebClientApp(ClientController):
    """ClientController with a state-only, display-independent presentation."""

    PAGE_TITLES = PAGE_TITLES

    def __init__(self, root: WebRoot):
        self._web_notifications = []
        self._web_notification_id = 0
        self._web_in_action = False
        self._web_confirmed = False
        self.web_login_required = False
        self.web_rename_required = False
        self.web_members_open = False
        self.web_member_rows = []
        self.web_connection_rows = []
        self._web_proxy = WebMessageProxy(self)
        controller_mod.messagebox = self._web_proxy
        presentation.messagebox = self._web_proxy
        super().__init__(root)
        self._on_mode_change()
        self._on_role_change()
        self._refresh_room_ui()
        self._refresh_status()

    def notify(self, kind, title, message):
        self._web_notification_id += 1
        self._web_notifications.append({
            "id": self._web_notification_id,
            "kind": str(kind),
            "title": str(title),
            "message": str(message),
        })
        # A stuck browser must not grow this queue forever.
        self._web_notifications = self._web_notifications[-80:]

    def _build_window(self):
        return None

    def _build_styles(self):
        return None

    def _init_identity_vars(self):
        self.username_var = WebVar(self.config.username or "")
        self.client_id_var = WebVar(self.config.client_id)

    def _build_layout(self):
        self._tile_groups = []
        self._mode_buttons = {key: WebWidget() for key in ("relay", "stun", "auto")}
        self.mode_var = WebVar(self.config.mode)
        self.room_var = WebVar(self.config.room)
        self.host_var = WebVar(self.config.server_host)
        self.port_var = WebVar(str(self.config.server_port))
        self.role_var = WebVar(self.config.role)
        self.mc_port_var = WebVar("")
        self.local_port_var = WebVar("")
        self.max_players_var = WebVar("")
        self.addr_var = WebVar("—")

        names = (
            "start_button", "stop_button", "create_room_button", "join_room_button",
            "leave_room_button", "members_button", "delete_room_button",
            "claim_host_button", "release_host_button", "room_state_label",
            "mode_owner_label", "mode_hint", "connect_hint", "server_status_label",
            "header_room_label", "role_badge", "account_label", "account_hint",
            "login_button", "logout_button", "rename_button", "rooms_button",
            "test_button", "room_list_hint", "member_hint", "ping_label",
            "peer_ping_label", "speed_label", "page_title", "copy_button",
            "mc_port_entry", "local_port_entry", "max_players_entry",
        )
        for name in names:
            setattr(self, name, WebWidget())

        self._config_rows = []
        for key, title, hint, var in (
            ("mc_port", "Host 目标端口", "Host 本机服务监听端口", self.mc_port_var),
            ("local_port", "Player 本地代理端口", "应用连接本机代理端口", self.local_port_var),
            ("max_players", "人数上限", "2–64 人（含 Host），默认 8；建房后锁定", self.max_players_var),
        ):
            entry = getattr(self, key + "_entry")
            self._config_rows.append((var, entry, WebWidget(), WebWidget(), tr(hint)))

        self.status_vars = {}
        self.status_labels = {}
        for key in (
            "state", "role", "path", "nat", "inbound", "punch", "room",
            "room_members", "players", "local_links", "ping", "peer_ping",
            "speed", "traffic",
        ):
            self.status_vars[key] = WebVar("—")
            self.status_labels[key] = WebWidget()
        self._hole_rows = {}
        self._punch_status_row = WebWidget()
        self.hole_rows_frame = WebWidget()
        self.rooms_tree = RoomTree()
        self.room_rows = []
        self._room_list_busy = False
        self._room_list_filling = False
        self._room_list_failed_once = False
        self._room_list_fetched_at = 0.0
        self.log_text = LogWidget()

        labels = dict(theme_mod.THEME_LABELS)
        self.language_var = WebVar(i18n.language_label(self.config.ui_language))
        self.theme_var = WebVar(tr(labels.get(self.config.ui_theme, "暗色")))
        self._load_config_fields()

    def _init_web_vars_only(self):
        # Kept as a named helper for smoke tests and future service extraction.
        return self.status_vars

    def _apply_appearance(self):
        """Apply language/theme without ever rebuilding a native window."""
        i18n.set_language(getattr(self.config, "ui_language", "zh"))
        presentation.apply_theme(getattr(self.config, "ui_theme", "dark"))
        with contextlib.suppress(Exception):
            cfgmod.save_config(self.config)
        self.rebuild_ui()

    def _refresh_tiles(self):
        state = self.engine.room_state()
        locked = state is not None and not state.is_owner
        for value, button in self._mode_buttons.items():
            button.configure(
                state="disabled" if locked else "normal",
                selected=value == self.mode_var.get(),
            )

    def _select_mode(self, value):
        if value not in ("relay", "stun", "auto"):
            raise ValueError("unknown connection mode")
        self.mode_var.set(value)
        self._on_mode_change()

    def _render_hole_rows(self, links, punching=False):
        snapshot = self.engine.snapshot() or {}
        rows = snapshot.get("connection_rows", links) or []
        self.web_connection_rows = [dict(item) for item in rows if isinstance(item, dict)]

    def _render_member_rows(self, rows):
        self.web_member_rows = []
        self.member_names_by_key = {}
        for row in rows:
            item = dict(row)
            key = str(item.get("key") or "")
            name = str(item.get("name") or key or tr("未知"))
            self.member_names_by_key[key] = name
            item["status"] = presentation._member_status_text(item)
            self.web_member_rows.append(item)

    def _open_member_window(self):
        self.web_members_open = True
        self.member_window = WebWidget()
        self.member_table = WebWidget()
        self._refresh_member_list(force=True)

    def _close_member_window(self):
        self.web_members_open = False
        self.web_member_rows = []
        super()._close_member_window()

    def _on_start_clicked(self):
        was_running = self.running
        self.on_start()

    def on_login(self):
        self.web_login_required = True

    def on_rename(self):
        if self.auth is None:
            self.notify("info", tr("提示"), tr("请先登录账号再改名。"))
            return
        self.web_rename_required = True

    def on_save_log(self):
        # The Web UI downloads through /api/logs/download instead of a native
        # file picker. Kept for action compatibility.
        return None


class WebService:
    def __init__(self, app: WebClientApp, root: WebRoot):
        self.app = app
        self.root = root
        self.server = None
        self._closed = False
        self._close_lock = threading.Lock()
        self._close_finished = threading.Event()
        self._auth_lock = threading.Lock()
        root._on_destroy = self._root_destroyed

    def start(self, port=0, open_browser=True):
        self.server = WebUIServer(self, port=port)
        self.server.start(open_browser=open_browser)
        return self.server

    def _root_destroyed(self):
        threading.Thread(target=self.close, name="craftlink-web-stop", daemon=True).start()

    def close(self):
        with self._close_lock:
            if self._closed:
                owner = False
            else:
                self._closed = True
                owner = True

        if not owner:
            # Another thread owns the bounded cleanup.
            self._close_finished.wait(timeout=20)
            return

        try:
            if self.server is not None:
                self.server.close()
            # The controller owns LEAVE, logout, engine and log shutdown.
            # Direct root destruction (startup error or self-test) has no worker.
            worker = getattr(self.app, "_exit_thread", None)
            if worker is not None:
                # LEAVE and presence shutdown run first. A stalled logout or
                # Windows socket completion must not keep the EXE alive.
                worker.join(timeout=2)
            else:
                with contextlib.suppress(Exception):
                    self.app.engine.shutdown()
            # Idempotent even when the worker has already closed the log.
            with contextlib.suppress(Exception):
                from .. import log as logmod
                logmod.close()
        finally:
            self._close_finished.set()

    def wait_closed(self):
        self.root.wait_closed()
        self.close()

    def report_error(self, context, exc):
        self.app.log(f"{context}: {exc}", kind="error")

    def invoke(self, callback, timeout=45):
        finished = threading.Event()
        box = {}

        def run():
            try:
                box["value"] = callback()
            except BaseException as exc:  # propagate the controller exception
                box["error"] = exc
            finally:
                finished.set()

        self.root.after(0, run)
        if not finished.wait(timeout):
            raise ApiError(504, "action_timeout", "The local controller did not answer in time")
        if "error" in box:
            raise box["error"]
        return box.get("value")

    @staticmethod
    def _json_safe(value, depth=0):
        if depth > 8:
            return str(value)
        if value is None or isinstance(value, (bool, int, float, str)):
            return value
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="replace")
        if dataclasses.is_dataclass(value):
            return WebService._json_safe(dataclasses.asdict(value), depth + 1)
        if isinstance(value, dict):
            return {
                str(key): WebService._json_safe(item, depth + 1)
                for key, item in value.items()
            }
        if isinstance(value, (list, tuple, set)):
            return [WebService._json_safe(item, depth + 1) for item in value]
        raw = getattr(value, "value", None)
        if raw is not None and raw is not value:
            return WebService._json_safe(raw, depth + 1)
        return str(value)

    def _button_state(self, name):
        widget = getattr(self.app, name, None)
        if widget is None:
            return "disabled"
        try:
            return str(widget.cget("state") or "normal")
        except Exception:
            return "normal"

    def _snapshot(self, include_logs=False):
        app = self.app
        status = {key: var.get() for key, var in app.status_vars.items()}
        auth = app.auth
        account = {
            "logged_in": auth is not None,
            "username": getattr(auth, "username", "") if auth else "",
            "role": getattr(auth, "effective_role", "") if auth else "",
            "server": getattr(auth, "server", "") if auth else "",
            "protocol": getattr(auth, "protocol", "") if auth else "",
            "self_ops": auth.self_ops_text() if auth else "",
            "label": app.account_label.cget("text"),
            "hint": app.account_hint.cget("text"),
        }
        state = app.engine.room_state()
        room = None
        if state is not None:
            # Present the SAME display-shaped fields as the room directory.
            # Raw engine attributes (owner_name, world_players, is_owner, ...)
            # are data, not interface text, and must never reach the browser.
            owner_name = ""
            owner_id = str(getattr(state, "owner_id", "") or "")
            member_names = getattr(state, "member_names", {}) or {}
            if owner_id:
                owner_name = str(member_names.get(owner_id) or owner_id)
            elif getattr(state, "is_owner", False):
                owner_name = str(
                    getattr(state, "own_name", "")
                    or getattr(state, "username", "")
                    or ""
                )
            host_name = str(getattr(state, "host_name", "") or "")
            members = int(getattr(state, "members", 0) or 0)
            world_players = int(getattr(state, "world_players", 0) or 0)
            max_players = int(getattr(state, "max_players", 0) or 0)
            is_owner = bool(getattr(state, "is_owner", False))
            is_host = bool(getattr(state, "is_host", False))
            host_claimed = bool(getattr(state, "host_claimed", False))
            room = {
                "room": str(getattr(state, "room", "") or ""),
                "display": str(getattr(state, "display", "") or getattr(state, "room", "") or ""),
                "owner": owner_name,
                "host_text": (
                    host_name if host_name else panel_text("（还没人认领）")
                ) + (panel_text("（未开服）") if host_name and not is_host else ""),
                "members": members,
                "players": world_players,
                "players_text": f"{world_players} / {max_players}" if max_players else str(world_players),
                "state_text": (
                    panel_text("有玩家") if world_players > 0 else panel_text("空闲")
                ),
                # A single normalized role keeps internal flags out of the
                # payload while the interface still knows what to show.
                "role": (
                    "owner" if is_owner else ("host" if is_host else "member")
                ),
                "host_claimed": bool(host_claimed),
            }
        rooms = []
        for item in getattr(app, "room_rows", []) or []:
            rooms.append({
                "room": getattr(item, "room", ""),
                "display": getattr(item, "display", ""),
                "owner": getattr(item, "owner", ""),
                "host_text": getattr(item, "host_text", ""),
                "members": getattr(item, "members", 0),
                "players": getattr(item, "players", 0),
                "players_text": item.players_text() if hasattr(item, "players_text") else str(getattr(item, "players", 0)),
                "state_text": getattr(item, "state_text", ""),
            })

        notifications = list(app._web_notifications)
        app._web_notifications.clear()
        login_required = bool(app.web_login_required)
        rename_required = bool(app.web_rename_required)
        app.web_login_required = False
        app.web_rename_required = False

        buttons = {
            key: self._button_state(attr)
            for key, attr in {
                "start": "start_button", "stop": "stop_button",
                "create_room": "create_room_button", "join_room": "join_room_button",
                "leave_room": "leave_room_button", "members": "members_button",
                "delete_room": "delete_room_button", "claim_host": "claim_host_button",
                "release_host": "release_host_button", "logout": "logout_button",
                "rename": "rename_button", "rooms_refresh": "rooms_button",
            }.items()
        }
        result = {
            "ok": True,
            "version": cfgmod.APP_VERSION,
            "revision": cfgmod.APP_REVISION,
            "labels": {key: panel_text(key) for key in TEXT_KEYS},
            "pages": {key: tr(value) for key, value in PAGE_TITLES.items()},
            "config": {
                "mode": app.mode_var.get(),
                "role": app.role_var.get(),
                "room": app.room_var.get(),
                "server_host": app.host_var.get(),
                "server_port": app.port_var.get(),
                "mc_port": app.mc_port_var.get(),
                "local_port": app.local_port_var.get(),
                "max_players": app.max_players_var.get(),
                "ui_language": app.config.ui_language,
                "ui_theme": app.config.ui_theme,
            },
            "status": status,
            "address": app.addr_var.get(),
            "connection_rows": app.web_connection_rows,
            "server_status": app.server_status_label.cget("text"),
            "room_list_hint": app.room_list_hint.cget("text"),
            "room": room,
            "rooms": rooms,
            "members": app.web_member_rows if app.web_members_open else [],
            "members_open": app.web_members_open,
            "account": account,
            "buttons": buttons,
            "notifications": notifications,
            "login_required": login_required,
            "rename_required": rename_required,
            "running": bool(app.running),
        }
        if include_logs:
            # Drain the bounded queue before reading so an action issued during
            # the first UI tick cannot copy/download an apparently empty log.
            app._append_logs()
            result["logs"] = app.log_text.get("1.0", "end")
        return self._json_safe(result)

    def snapshot(self, include_logs=False):
        return self.invoke(lambda: self._snapshot(include_logs), timeout=8)

    @staticmethod
    def _text(payload, key, maximum=128, required=False):
        value = payload.get(key, "")
        if not isinstance(value, str):
            raise ApiError(400, "invalid_field", f"{key} must be a string")
        value = value.strip()
        if required and not value:
            raise ApiError(400, "invalid_field", f"{key} is required")
        if len(value) > maximum:
            raise ApiError(400, "invalid_field", f"{key} is too long")
        return value

    @staticmethod
    def _port(payload, key="server_port", default=None):
        raw = payload.get(key, default)
        if raw in (None, "") and default is not None:
            raw = default
        try:
            port = int(raw)
        except (TypeError, ValueError):
            raise ApiError(400, "invalid_port", f"{key} must be a number")
        if not 1 <= port <= 65535:
            raise ApiError(400, "invalid_port", f"{key} must be between 1 and 65535")
        return port

    def _login(self, payload):
        if self.app.running:
            raise ApiError(409, "session_running", "Stop the connection before switching accounts")
        if self.app.auth is not None and not payload.get("confirmed"):
            raise ApiError(409, "confirmation_required", "Switching accounts replaces the current login")
        host = self._text(payload, "server_host", 255, required=True)
        port = self._port(payload, default=self.app.port_var.get())
        username = self._text(payload, "username", 32, required=True)
        password = payload.get("password", "")
        if not isinstance(password, str) or not password or len(password) > 128:
            raise ApiError(400, "invalid_password", "A valid password is required")
        remember = bool(payload.get("remember"))
        client_id = str(self.app.client_id_var.get())

        # Engine login is already thread-safe (the native dialogs use the same
        # worker pattern). Only the resulting session is adopted on the pump.
        session = self.app.engine.login(host, port, username, password, client_id)
        if remember:
            credentials.save(username, password, cfgmod.APP_VERSION)
        else:
            credentials.clear()

        def adopt():
            app = self.app
            app._forget_guest_identity("an account signed in")
            app.auth = session
            app.username_var.set(session.username)
            app.config.username = session.username
            app.host_var.set(host)
            app.port_var.set(str(port))
            app._refresh_account_ui()
            with contextlib.suppress(Exception):
                cfgmod.save_config(app._collect_config())
            app._sync_identity()
            app.log(f"logged in: {session.summary()}", kind="ok")
            app.engine.start_presence(
                host, port, session, client_id,
                on_line=lambda text: app.log(text, kind="dim"),
            )

        self.invoke(adopt)
        return {"username": session.username}

    def _rename(self, payload):
        app = self.app
        if app.auth is None:
            raise ApiError(409, "login_required", "Sign in before renaming")
        if not payload.get("confirmed"):
            raise ApiError(409, "confirmation_required", "Rename takes effect immediately without disconnecting")
        new_name = self._text(payload, "new_name", 32, required=True)
        if len(new_name) < 2 or any(char.isspace() for char in new_name):
            raise ApiError(400, "invalid_username", "Username must be 2-32 characters without spaces")
        if new_name == app.auth.username:
            raise ApiError(400, "invalid_username", "The new username is unchanged")
        host = app.host_var.get().strip()
        port = int(app.port_var.get())
        session = app.auth
        client_id = str(app.client_id_var.get())
        confirmed, message = app.engine.rename_account(host, port, new_name, session, client_id)

        def adopt():
            app.username_var.set(confirmed)
            app.config.username = confirmed
            app._refresh_account_ui()
            with contextlib.suppress(Exception):
                cfgmod.save_config(app._collect_config())
            app._sync_identity()
            app.log(f"renamed to: {confirmed} (takes effect immediately)", kind="ok")
            app.notify("ok", tr("改名成功"), message)

        self.invoke(adopt)
        return {"username": confirmed, "message": message}

    def action(self, request):
        name = request.get("action")
        if not isinstance(name, str) or name not in ACTIONS:
            raise ApiError(404, "unknown_action", "Unknown CraftLink action")
        payload = request.get("payload", {})
        if not isinstance(payload, dict):
            raise ApiError(400, "invalid_payload", "payload must be an object")

        try:
            if name == "credential_prefill":
                # Deliberate user gesture only. Stored passwords never appear in
                # periodic state, logs, or any other API response.
                username, password = credentials.load(cfgmod.APP_VERSION)
                result = {
                    "username": username or "",
                    "password": password or "",
                    "remember": credentials.remember_choice(),
                }
            elif name in ("login", "rename"):
                # Prevent concurrent local requests from adopting two sessions
                # or racing credential writes, even outside the official page.
                with self._auth_lock:
                    result = self._login(payload) if name == "login" else self._rename(payload)
            else:
                result = self._controller_action(name, payload, bool(request.get("confirmed")))
            return {
                "ok": True,
                "result": result or {},
                "state": self.snapshot(include_logs=True),
            }
        except ConfirmationRequired as exc:
            raise ApiError(409, "confirmation_required", str(exc))
        except ApiError:
            raise
        except ValueError as exc:
            raise ApiError(400, "invalid_action", str(exc))

    def _controller_action(self, name, payload, confirmed):
        app = self.app
        result = {}

        def execute():
            nonlocal result
            app._web_in_action = True
            app._web_confirmed = confirmed
            try:
                if name in SIMPLE_ACTIONS:
                    getattr(app, SIMPLE_ACTIONS[name])()
                elif name in ("create_room", "join_room"):
                    room = self._text(payload, "room", 64, required=True)
                    app.room_var.set(room)
                    if name == "create_room":
                        app.on_create_room()
                    else:
                        app.on_join_room(room)
                elif name == "join_selected":
                    room = self._text(payload, "room", 128, required=True)
                    app._on_room_chosen(room)
                elif name == "kick_member":
                    app.on_kick_member(self._text(payload, "target", 128, required=True))
                elif name == "mode":
                    app._select_mode(self._text(payload, "mode", 16, required=True))
                elif name == "set_server":
                    app.host_var.set(self._text(payload, "server_host", 255, required=True))
                    app.port_var.set(str(self._port(payload)))
                elif name == "commit_port":
                    key = self._text(payload, "key", 24, required=True)
                    if key not in ("mc_port", "local_port"):
                        raise ValueError("unsupported port setting")
                    var = getattr(app, key + "_var")
                    var.set(str(self._port(payload, "value")))
                    app._commit_port(key, var)
                elif name == "commit_max_players":
                    capacity = int(payload.get("value"))
                    if not 2 <= capacity <= 64:
                        raise ValueError("max_players must be between 2 and 64")
                    app.max_players_var.set(str(capacity))
                    app._commit_max_players()
                elif name == "language":
                    language = self._text(payload, "language", 8, required=True)
                    if language not in cfgmod.UI_LANGUAGES:
                        raise ValueError("unsupported language")
                    app.language_var.set(i18n.language_label(language))
                    app.on_language_change()
                elif name == "theme":
                    theme = self._text(payload, "theme", 16, required=True)
                    if theme not in cfgmod.UI_THEMES:
                        raise ValueError("unsupported theme")
                    labels = dict(theme_mod.THEME_LABELS)
                    app.theme_var.set(tr(labels[theme]))
                    app.on_theme_change()
                elif name == "copy_address":
                    result["clipboard"] = str(app.addr_var.get())
                    app.on_copy_address()
                elif name == "copy_log":
                    app._append_logs()
                    result["clipboard"] = app.log_text.get("1.0", "end")
                    app.on_copy_log()
                else:
                    raise ApiError(404, "unknown_action", "Unknown CraftLink action")
            finally:
                app._web_confirmed = False
                app._web_in_action = False

        self.invoke(execute)
        return result

    def log_download(self):
        def current_log():
            self.app._append_logs()
            return self.app.log_text.get("1.0", "end")

        text = self.invoke(current_log, timeout=8)
        filename = time.strftime("mclink-log-%Y%m%d-%H%M%S.txt")
        return text.encode("utf-8"), filename

    def shutdown(self):
        # Both the authenticated shutdown request and an already closed
        # native window are final. There is no live dialog to confirm exit.
        def exit_controller():
            self.app._web_in_action = True
            self.app._web_confirmed = True
            try:
                self.app.on_close()
            finally:
                self.app._web_confirmed = False
                self.app._web_in_action = False

        self.root.after(0, exit_controller)


SIMPLE_ACTIONS = {
    "start": "_on_start_clicked",
    "stop": "on_stop",
    "leave_room": "on_leave_room",
    "delete_room": "on_delete_my_room",
    "claim_host": "on_claim_host",
    "release_host": "on_release_host",
    "show_members": "on_show_members",
    "close_members": "_close_member_window",
    "rooms_refresh": "on_rooms_refresh",
    "test_server": "on_test_server",
    "reset_server": "on_reset_server",
    "logout": "on_logout",
    "clear_log": "on_clear_log",
    "open_config": "on_open_config_dir",
    "random_room": "on_random_room",
}
ACTIONS = frozenset(SIMPLE_ACTIONS) | {
    "create_room", "join_room", "join_selected", "kick_member", "mode",
    "set_server", "commit_port", "commit_max_players", "language", "theme",
    "copy_address", "copy_log", "login", "rename", "credential_prefill",
}


def create_service(port=0, open_browser=False):
    root = WebRoot()
    try:
        app = WebClientApp(root)
        service = WebService(app, root)
        service.start(port=port, open_browser=open_browser)
        return service
    except Exception:
        root.destroy()
        raise


def run_embedded_window(service):
    """Open the Web UI inside the EXE's own WebView window, never a browser."""
    try:
        import webview
    except ImportError as exc:
        raise RuntimeError(
            "缺少 pywebview，无法打开 CraftLink 内嵌窗口；"
            "请安装依赖或使用 --native-ui。"
        ) from exc

    window = webview.create_window(
        "CraftLink · Connection Studio",
        service.server.startup_url,
        width=1440,
        height=960,
        min_size=(960, 640),
        resizable=True,
        background_color="#071019",
        text_select=True,
    )
    previous_destroy = service.root._on_destroy
    native_closed = threading.Event()

    def close_window():
        previous_destroy()
        if not native_closed.is_set():
            with contextlib.suppress(Exception):
                window.destroy()

    service.root._on_destroy = close_window

    def on_window_closed():
        # Native close must enter the same bounded controller cleanup as the
        # Web shutdown action. Do not rely solely on webview.start() returning.
        native_closed.set()
        if service.root.state() == "normal":
            service.shutdown()

    with contextlib.suppress(Exception):
        window.events.closed += on_window_closed

    try:
        webview.start()
    except Exception as exc:
        raise RuntimeError(
            "CraftLink 内嵌 WebView 启动失败。请确认 Microsoft Edge "
            "WebView2 Runtime 可用，或使用 --native-ui。"
        ) from exc

    # Closing the native window closes the controller too. Closing from the Web
    # action takes the other path: root destruction destroys this window above.
    on_window_closed()
    service.wait_closed()


def run_web(open_browser=True, port=0, external_browser=False):
    service = create_service(port=port, open_browser=False)
    try:
        if not open_browser:
            service.wait_closed()
        elif external_browser:
            # Explicit development fallback only; the EXE default is embedded.
            import webbrowser
            threading.Timer(
                0.25,
                lambda: webbrowser.open(service.server.startup_url),
            ).start()
            service.wait_closed()
        else:
            run_embedded_window(service)
    finally:
        service.close()
    return 0
