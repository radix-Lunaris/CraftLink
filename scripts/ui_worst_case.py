"""Worst-case fixture for the CraftLink client Web UI.

Every value here is either a realistic user-generated string or the actual
limit enforced by the protocol/database, so a break found with this data is a
real break rather than a synthetic one.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "client"))

from mclink.core.room import RoomState  # noqa: E402

#: Protocol limits that the client itself enforces.
ROOM_NAME_LIMIT = 64
USERNAME_LIMIT = 32

#: A believable long room name (Chinese + emoji + latin), within the limit.
LONG_ROOM_NAME = "生存·极限建筑挑战赛第 12 季 🏰 with friends and more"
#: A room name at the protocol limit.
MAX_ROOM_NAME = "R" * ROOM_NAME_LIMIT
#: A one-character name that leaves an orphaned dash in the UI.
TINY_ROOM_NAME = "x"

#: A display name that is long but plausible for a logged-in account.
LONG_USERNAME = "BA_Unknown_Player_2026"

WORST_ROOMS = [
    {
        "room": "a" * 64,
        "name": LONG_ROOM_NAME,
        "owner": LONG_USERNAME,
        "host": "玩家" * 16,
        "host_live": True,
        "players": 64,
        "members": 64,
        "max_players": 64,
        "idle_tunnels": 63,
        "waiting_players": 63,
        "state": "busy",
    },
    {
        "room": "b" * 64,
        "name": MAX_ROOM_NAME,
        "owner": "",
        "host": "",
        "host_live": False,
        "players": 0,
        "members": 1,
        "max_players": 2,
        "idle_tunnels": 1,
        "waiting_players": 0,
        "state": "empty",
    },
    {
        "room": "c" * 64,
        "name": TINY_ROOM_NAME,
        "owner": "A",
        "host": "A",
        "host_live": False,
        "players": 1,
        "members": 1,
        "max_players": 2,
        "idle_tunnels": 0,
        "waiting_players": 0,
        "state": "busy",
    },
    {
        "room": "d" * 64,
        "name": "",
        "owner": "—" * 40,
        "host": "—" * 40,
        "host_live": False,
        "players": 0,
        "members": 0,
        "max_players": 0,
        "idle_tunnels": 0,
        "waiting_players": 0,
        "state": "",
    },
]

WORST_MEMBERS = [
    {
        "key": "cli-" + "z" * 60,
        "name": LONG_USERNAME,
        "role": "owner",
        "roles": ["owner", "host"],
        "status": "已连接",
        "nat": "NAT4 对称型（随机·难）",
        "inbound": "严格（端口受限）",
        "addr": "203.0.113.42:49152",
        "ping_ms": 999.9,
        "peer_rtt_ms": 999.9,
        "peer_direct": True,
        "can_kick": False,
    },
    {
        "key": "cli-" + "y" * 60,
        "name": "🎮",
        "role": "player",
        "roles": [],
        "status": "配对中",
        "nat": "未知",
        "inbound": "未测",
        "addr": "",
        "ping_ms": None,
        "peer_rtt_ms": None,
        "peer_direct": False,
        "can_kick": True,
    },
    {
        "key": "cli-short",
        "name": "",
        "role": "player",
        "roles": [],
        "status": "",
        "nat": "",
        "inbound": "",
        "addr": "0.0.0.0:0",
        "ping_ms": 0,
        "peer_rtt_ms": 0,
        "peer_direct": False,
        "can_kick": True,
    },
]

WORST_CONNECTIONS = [
    {
        "peer": "cli-" + "p" * 60,
        "name": LONG_USERNAME,
        "display_name": LONG_USERNAME,
        "display_text": LONG_ROOM_NAME + "｜" + "公网 IP（服务端观察）：203.0.113.42｜" * 4,
        "display_hint": "ok",
        "active_path": "mixed",
        "path": "切换中／部分直连",
        "public_ip": "203.0.113.42",
        "direct_endpoint": "198.51.100.7:24567",
        "addr": "198.51.100.7:24567",
        "rtt_ms": 999.9,
        "direct_rtt_ms": 999.9,
        "relay_rtt_ms": 999.9,
        "relay_ready": True,
        "direct_ready": True,
        "switch_phase": "preparing",
        "channel": "data",
        "room_mode": "auto",
        "last_reason": "relay_first",
        "network_active_path": "direct",
        "speed": "999.9 MB/s",
        "traffic": "1.5 GB",
    },
    {
        "peer": "cli-empty",
        "name": "",
        "display_name": "",
        "display_text": "",
        "display_hint": "muted",
        "active_path": "none",
        "path": "未开始",
        "public_ip": "",
        "direct_endpoint": "",
        "addr": "",
        "rtt_ms": None,
        "direct_rtt_ms": None,
        "relay_rtt_ms": None,
        "relay_ready": False,
        "direct_ready": False,
        "switch_phase": "ended",
        "channel": None,
        "room_mode": "relay",
        "last_reason": "",
    },
]

WORST_STATUS = {
    "state": "路径恢复中（等待对端确认）",
    "role": "主机 Host（房间所有者）",
    "path": "AUTO · 直连 63 人／中继 1 人／切换中 2 人／恢复中 3 人",
    "nat": "NAT4 对称型（随机·难）",
    "inbound": "严格（端口受限，仅允许已建立连接的对端）",
    "punch": "2 条直连已建立，1 条由中继承载，其余正在重新打洞",
    "room": LONG_ROOM_NAME,
    "room_members": "64 人（你是房间所有者，当前主机）",
    "players": "63",
    "local_links": "63 / 64",
    "ping": "999 ms（极差）",
    "peer_ping": "999 ms（极差）",
    "speed": "↑ 999.9 MB/s  ↓ 999.9 MB/s",
    "traffic": "↑ 1.5 GB  ↓ 1.5 GB",
}


def worst_room_state():
    """A room with the largest plausible values."""
    return RoomState(
        room="a" * 64,
        room_name=LONG_ROOM_NAME,
        client_id="cli-" + "z" * 60,
        username=LONG_USERNAME,
        is_owner=True,
        is_host=True,
        host_claimed=True,
        host_name=LONG_USERNAME,
        owner_id="cli-" + "z" * 60,
        member_names={"cli-" + "z" * 60: LONG_USERNAME},
        members=64,
        world_players=63,
        max_players=64,
        conn_mode="auto",
    )
