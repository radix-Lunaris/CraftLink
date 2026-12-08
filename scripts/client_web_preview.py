"""Start the real headless CraftLink client Web UI with offline visual fixtures.

The server, controller and API are the production ones. Only remote data and
periodic relay calls are disabled. A JSON file in logs/ contains the startup
URL for scripts/client_web_browser_audit.mjs.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--worst", action="store_true",
                        help="使用极端数据夹具（长名称、空字段、超大数字）")
    args = parser.parse_args()

    from mclink.core.control_client import RoomInfo
    from mclink.webui.app import create_service

    if args.worst:
        from ui_worst_case import (
            WORST_CONNECTIONS, WORST_MEMBERS, WORST_ROOMS, WORST_STATUS, worst_room_state,
        )
    else:
        from ui_worst_case import WORST_CONNECTIONS, WORST_MEMBERS, WORST_ROOMS, WORST_STATUS

    profile = tempfile.TemporaryDirectory(prefix="craftlink-web-preview-")
    os.environ["APPDATA"] = profile.name
    os.environ["LOCALAPPDATA"] = profile.name
    # Build the "room created" fixture BEFORE the service starts, so the very
    # first state response already contains a real room.
    from mclink.core.room import RoomState

    if args.worst:
        preview_state = worst_room_state()
    else:
        preview_state = RoomState(
            room="a8f3c2d1e5b74906",
            room_name="生存 · 周末小队",
            client_id="cli-9f2a7c",
            username="radix",
            is_owner=True,
            is_host=False,
            host_claimed=False,
            host_name="",
            owner_id="cli-9f2a7c",
            member_names={"cli-9f2a7c": "radix"},
            members=4,
            world_players=3,
            max_players=8,
            conn_mode="relay",
        )

    service = create_service(port=args.port, open_browser=False)
    app = service.app
    app._maybe_auto_refresh_room_list = lambda: None
    app.engine.room_state = lambda: preview_state
    print("preview room fixture active:", app.engine.room_state() is preview_state, flush=True)

    if args.worst:
        app.room_rows = [
            RoomInfo(
                room=item["room"], name=item["name"], owner=item["owner"], host=item["host"],
                host_live=item["host_live"], players=item["players"], members=item["members"],
                max_players=item["max_players"], idle_tunnels=item["idle_tunnels"],
                waiting_players=item["waiting_players"], state=item["state"],
            )
            for item in WORST_ROOMS
        ]
        app.web_member_rows = list(WORST_MEMBERS)
        app.web_connection_rows = list(WORST_CONNECTIONS)
        values = dict(WORST_STATUS)
    else:
        app.room_rows = [
            RoomInfo(room="a8f3c2d1e5b74906", name="生存 · 周末小队", owner="radix", host="radix",
                     host_live=True, players=3, members=4, max_players=8, idle_tunnels=2, state="busy"),
            RoomInfo(room="b7e1d9a4c6f20318", name="建筑工地", owner="lumen", host="lumen",
                     host_live=False, players=2, members=3, max_players=8, idle_tunnels=1, state="busy"),
            RoomInfo(room="c3aa91f7e2b845d0", name="红石实验", owner="orbit", host="",
                     host_live=False, players=0, members=2, max_players=4, idle_tunnels=2, state="empty"),
        ]
        values = {
            "state": "运行中", "role": "主机 Host", "path": "AUTO · 2 直连 / 1 中继",
            "nat": "NAT2 地址受限锥形", "inbound": "中等（地址受限）",
            "punch": "2 条直连已建立，1 条由中继承载", "room": "生存 · 周末小队",
            "room_members": "4 人（你是房间所有者）", "players": "3", "local_links": "2 / 8",
            "ping": "28 ms（优秀）", "peer_ping": "18 ms（优秀）",
            "speed": "↑ 128.4 KB/s  ↓ 842.7 KB/s", "traffic": "↑ 18.6 MB  ↓ 92.4 MB",
        }
    for key, value in values.items():
        app.status_vars[key].set(value)
    app.addr_var.set("127.0.0.1:25566")
    app.server_status_label.configure(text="● 已连接中转服务器")
    if not args.worst:
        app.web_connection_rows = [
            {"peer": "cli-lumen", "display_text": "lumen · P2P 直连 · 18 ms · 备用中继就绪",
             "active_path": "direct", "direct_rtt_ms": 18.4, "public_ip": "198.51.100.19",
             "direct_endpoint": "198.51.100.19:24567", "relay_ready": True},
            {"peer": "cli-orbit", "display_text": "orbit · 中继承载 · 43 ms · 正在验证直连",
             "active_path": "relay", "relay_rtt_ms": 42.7, "public_ip": "192.0.2.88",
             "relay_ready": True},
        ]
        app.web_member_rows = [
            {"key": "cli-radix", "name": "radix", "role": "owner", "roles": ["owner", "host"],
             "status": "已连接", "nat": "NAT2", "inbound": "中等", "addr": "203.0.113.42:24567",
             "ping_ms": 28.1, "peer_rtt_ms": 18.4, "peer_direct": True, "can_kick": False},
            {"key": "cli-lumen", "name": "lumen", "role": "player", "roles": ["player"],
             "status": "已连接", "nat": "NAT3", "inbound": "严格", "addr": "198.51.100.19:24567",
             "ping_ms": 42.7, "peer_rtt_ms": 18.4, "peer_direct": True, "can_kick": True},
            {"key": "cli-orbit", "name": "orbit", "role": "player", "roles": ["player"],
             "status": "配对中", "nat": "未知", "inbound": "未测", "addr": "192.0.2.88",
             "ping_ms": 61.2, "peer_rtt_ms": None, "peer_direct": False, "can_kick": True},
        ]
    app.web_members_open = True
    app.members_button.configure(state="normal")
    app._refresh_status = lambda: None
    app._refresh_room_ui = lambda: None
    app._refresh_member_list = lambda *args, **kwargs: None

    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    report = logs / "client-web-preview.json"
    report.write_text(json.dumps({
        "url": service.server.startup_url,
        "port": service.server.port,
        "token": service.server.token,
        "profile": profile.name,
    }, indent=2) + "\n", encoding="utf-8")
    print(service.server.startup_url, flush=True)
    try:
        service.wait_closed()
    except KeyboardInterrupt:
        service.root.destroy()
    finally:
        service.close()
        report.unlink(missing_ok=True)
        profile.cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
