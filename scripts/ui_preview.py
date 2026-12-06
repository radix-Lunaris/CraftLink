"""Render the CraftLink panel views without a live MySQL/relay stack.

The preview tree reuses the REAL shipped view templates, CSS and i18n table;
only the runtime dependencies (database, relay admin API, session) are
stubbed.  That keeps the visual review honest: what you see in the browser is
what ships, with fixture data instead of a live server.

Usage:
    python scripts/ui_preview.py --port 8765
    open http://127.0.0.1:8765/index.php?page=dashboard

Pages: dashboard | rooms | users | events | account | login
Query: &lang=en  &theme=light
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "panel"
WEB = PANEL / "web"

STUB_COMMON = r"""<?php
/**
 * Preview stub of panel/lib/common.php.
 *
 * It implements exactly the surface the view templates use, with fixture
 * data, so the shipped templates can be rendered without MySQL or the relay.
 */

declare(strict_types=1);

error_reporting(E_ALL);
ini_set('display_errors', '1');

define('AUTO_REFRESH_SECONDS', 3);
define('PANEL_EVENT_RETENTION_DAYS', 10);

const ROLE_ROOT = 'root';
const ROLE_ADMIN = 'admin';
const ROLE_PLAYER = 'player';

require_once __DIR__ . '/i18n.php';

$__preview_page = (string) ($_GET['page'] ?? 'dashboard');
$__preview_lang = (string) ($_GET['lang'] ?? 'zh');
$__preview_theme = (string) ($_GET['theme'] ?? 'dark');

panel_lang($__preview_lang === 'en' ? PANEL_LANG_EN : PANEL_LANG_ZH);
panel_theme($__preview_theme === 'light' ? PANEL_THEME_LIGHT : PANEL_THEME_DARK);

// The login preview must not look like an already signed-in user.
$GLOBALS['__preview_logged_in'] = $__preview_page !== 'login';

function h(?string $value): string
{
    return htmlspecialchars((string) $value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

function config(?string $key = null)
{
    $config = [
        'panel' => ['title' => 'CraftLink 管理面板', 'icp' => '', 'copyright' => ''],
    ];

    if ($key === null) { return $config; }

    $value = $config;

    foreach (explode('.', $key) as $part) {
        if (!is_array($value) || !array_key_exists($part, $value)) { return null; }
        $value = $value[$part];
    }

    return $value;
}

function deployment_hint(string $text): string { return $text; }
function panel_base_url(): string { return './'; }
function panel_base_href(): string { return './'; }
function asset_url(string $relative): string { return (string) $relative; }
function avatar_url(): string { return ''; }

function csrf_token(): string { return 'preview-csrf'; }
function flash(?string $message = null, string $type = 'info') { return null; }

function start_session(): void
{
    if (session_status() !== PHP_SESSION_ACTIVE) {
        @session_start();
    }
}

function no_cache_headers(): void { /* preview: nothing to cache */ }
function enforce_trailing_slash(): void { /* preview: no rewrites */ }
function redirect(string $target): void { /* preview: never redirects */ }

function current_user(): ?array
{
    if (empty($GLOBALS['__preview_logged_in'])) { return null; }

    return ['username' => 'radix', 'is_admin' => 1, 'role' => ROLE_ROOT];
}

function normalize_role(?string $role, $isAdmin = 0): string
{
    $role = strtolower(trim((string) $role));

    if (in_array($role, [ROLE_ROOT, ROLE_ADMIN, ROLE_PLAYER], true)) { return $role; }

    return ((int) $isAdmin) === 1 ? ROLE_ADMIN : ROLE_PLAYER;
}

function role_labels(): array
{
    return [ROLE_ROOT => t('根管理员'), ROLE_ADMIN => t('管理员'), ROLE_PLAYER => t('玩家')];
}

function role_colors(): array
{
    return [ROLE_ROOT => '#ff9f43', ROLE_ADMIN => '#3ddc84', ROLE_PLAYER => '#4c8dff'];
}

function role_style(string $role, string $extra = ''): string
{
    $colors = role_colors();
    $color = $colors[$role] ?? '#4c8dff';

    return '--role:' . $color . ';--role-bg:' . $color . '22;--role-border:' . $color . '66;';
}

function role_badge(?string $role, $isAdmin = 0): string
{
    $role = normalize_role($role, $isAdmin);

    return '<span class="role-badge" style="' . role_style($role) . '">'
        . h(role_labels()[$role] ?? $role) . '</span>';
}

function current_role(): string { return ROLE_ROOT; }
function is_root(): bool { return true; }
function is_admin(): bool { return true; }
function can_operate(): bool { return true; }
function can_act_on(string $targetRole): bool { return $targetRole !== ROLE_ROOT; }

function relay_api(string $method, string $path, ?array $body = null, ?int $timeout = null): array
{
    return [
        'ok' => true, 'status' => 200, 'data' => [], 'error' => '',
        'raw' => ['database' => 'up'],
    ];
}

function relay_feature_check(): array
{
    return ['ok' => true, 'missing' => [], 'build' => '2026-12-06 12:00:00', 'reachable' => true];
}

function panel_event_categories(): array
{
    return [
        'login' => t('登录 / 登出'), 'room' => t('房间'), 'connection' => t('连接'),
        'panel' => t('面板操作'), 'system' => t('系统'),
    ];
}

function panel_event_outcomes(): array
{
    return ['ok' => t('成功'), 'warn' => t('警告'), 'bad' => t('失败')];
}

function panel_event_meta(?string $action): array
{
    $map = [
        'panel_login' => ['label' => t('面板登录成功'), 'category_label' => t('登录 / 登出'), 'category_class' => 'cat-login', 'tone' => 'ok'],
        'room_create' => ['label' => t('创建房间'), 'category_label' => t('房间'), 'category_class' => 'cat-room', 'tone' => 'ok'],
        'player_enter' => ['label' => t('玩家进入世界'), 'category_label' => t('连接'), 'category_class' => 'cat-connection', 'tone' => 'ok'],
        'panel_user' => ['label' => t('面板操作'), 'category_label' => t('面板操作'), 'category_class' => 'cat-panel', 'tone' => ''],
    ];

    return $map[(string) $action] ?? [
        'label' => (string) $action, 'category_label' => t('系统'),
        'category_class' => 'cat-system', 'tone' => '',
    ];
}

function human_bytes(int $bytes): string
{
    $units = ['B', 'KB', 'MB', 'GB', 'TB'];
    $index = 0;
    $value = (float) $bytes;

    while ($value >= 1024 && $index < count($units) - 1) {
        $value /= 1024;
        $index++;
    }

    return round($value, $index === 0 ? 0 : 1) . ' ' . $units[$index];
}

function seconds_to_human(?int $seconds): string
{
    if ($seconds === null) { return '—'; }

    $days = intdiv($seconds, 86400);
    $hours = intdiv($seconds % 86400, 3600);
    $mins = intdiv($seconds % 3600, 60);
    $secs = $seconds % 60;

    if ($days > 0) { return sprintf('%dd %dh', $days, $hours); }
    if ($hours > 0) { return sprintf('%dh %dm', $hours, $mins); }
    if ($mins > 0) { return sprintf('%dm %ds', $mins, $secs); }

    return sprintf('%ds', $secs);
}

function panel_room_metrics(array $roomList): array
{
    $metrics = ['rooms' => 0, 'members' => 0, 'players' => 0,
                'connected_members' => 0, 'starting_members' => 0, 'stale_rooms' => 0];

    foreach ($roomList as $room) {
        if (!is_array($room)) { continue; }
        if (($room['live'] ?? true) === false) {
            $metrics['stale_rooms']++;
            continue;
        }
        $metrics['rooms']++;
        $metrics['players'] += (int) ($room['players'] ?? 0);
        $metrics['members'] += (int) ($room['members'] ?? 0);
        foreach (($room['member_list'] ?? []) as $member) {
            if (!is_array($member)) { continue; }
            if (($member['conn'] ?? '') === 'connected') {
                $metrics['connected_members']++;
            } elseif (($member['conn'] ?? '') === 'idle' && !empty($member['connecting'])) {
                $metrics['starting_members']++;
            }
        }
    }

    return $metrics;
}

function db(): PDO
{
    throw new RuntimeException('preview: database unavailable');
}
"""

STUB_INDEX = r"""<?php
/** Preview entry point: fixture data + the real view templates. */

declare(strict_types=1);

require_once __DIR__ . '/lib/common.php';

$page = (string) ($_GET['page'] ?? 'dashboard');
$page_title = '仪表盘';
$panel_db_ok = true;
$panel_db_error = '';
$relay_db_ok = true;

$service = [
    'rooms' => 4,
    'members' => 11,
    'players' => 7,
    'idle_tunnels' => 6,
    'online_account_count' => 9,
    'uptime' => 93842,
    'max_players' => 16,
    'auth_required' => true,
    'database' => ['backend' => 'mysql8'],
    'admin_api' => ['requests' => 1842],
];

$room_list = [
    [
        'room' => 'a8f3c2d1e5b74906', 'name' => '生存 · 周末小队', 'live' => true,
        'owner_username' => 'radix', 'host_username' => 'radix', 'host_now' => 'radix',
        'host_client_id' => 'cli-9f2a7c', 'host_ip' => '203.0.113.42',
        'players' => 3, 'members' => 4, 'max_players' => 8, 'idle_tunnels' => 2,
        'waiting_players' => 1, 'room_mode' => 'auto',
        'bytes_player_to_host' => 1843200, 'bytes_host_to_player' => 9123456,
        'member_list' => [
            ['label' => 'radix', 'client_id' => 'cli-9f2a7c', 'is_owner' => true, 'is_host' => true,
             'conn' => 'connected', 'public_ip' => '203.0.113.42', 'active_path' => 'direct',
             'direct_endpoint' => '198.51.100.7:24567', 'direct_rtt_ms' => 18.4, 'relay_ready' => true,
             'last_reason' => 'direct_verified', 'idle' => 0],
            ['label' => 'lumen', 'client_id' => 'cli-31bd0e', 'is_owner' => false, 'is_host' => false,
             'conn' => 'connected', 'public_ip' => '198.51.100.19', 'active_path' => 'relay',
             'relay_rtt_ms' => 42.7, 'relay_ready' => true, 'last_reason' => 'relay_first', 'idle' => 0],
            ['label' => 'orbit', 'client_id' => 'cli-7c2e11', 'is_owner' => false, 'is_host' => false,
             'conn' => 'pairing', 'public_ip' => '192.0.2.88', 'active_path' => 'transitioning',
             'relay_ready' => false, 'last_reason' => 'relay_unavailable', 'idle' => 2.5],
            ['label' => 'nimbus', 'client_id' => 'cli-55aa90', 'is_owner' => false, 'is_host' => false,
             'conn' => 'waiting', 'public_ip' => '192.0.2.14', 'active_path' => 'none', 'idle' => 8.2],
        ],
        'sessions' => [
            ['session_id' => 'sess-71a9c4', 'player_username' => 'radix', 'player_ip' => '203.0.113.42',
             'active_path' => 'direct', 'direct_rtt_ms' => 18.4, 'relay_ready' => true,
             'last_reason' => 'direct_verified', 'duration' => 3120,
             'bytes_player_to_host' => 924000, 'bytes_host_to_player' => 8123400],
            ['session_id' => 'sess-3f22b8', 'player_username' => 'lumen', 'player_ip' => '198.51.100.19',
             'active_path' => 'relay', 'relay_rtt_ms' => 42.7, 'relay_ready' => true,
             'last_reason' => 'relay_first', 'duration' => 1880,
             'bytes_player_to_host' => 512000, 'bytes_host_to_player' => 498000],
        ],
    ],
    [
        'room' => 'b7e1d9a4c6f20318', 'name' => '建筑工地', 'live' => true,
        'owner_username' => 'lumen', 'host_username' => 'lumen', 'host_now' => 'lumen',
        'host_client_id' => 'cli-31bd0e', 'host_ip' => '198.51.100.19',
        'players' => 2, 'members' => 3, 'max_players' => 8, 'idle_tunnels' => 1,
        'waiting_players' => 0, 'room_mode' => 'manual',
        'bytes_player_to_host' => 409600, 'bytes_host_to_player' => 204800,
        'member_list' => [
            ['label' => 'lumen', 'client_id' => 'cli-31bd0e', 'is_owner' => true, 'is_host' => true,
             'conn' => 'connected', 'public_ip' => '198.51.100.19', 'active_path' => 'relay',
             'relay_rtt_ms' => 41.1, 'relay_ready' => true, 'last_reason' => 'relay_first', 'idle' => 0],
            ['label' => 'orbit', 'client_id' => 'cli-7c2e11', 'is_owner' => false, 'is_host' => false,
             'conn' => 'connected', 'public_ip' => '192.0.2.88', 'active_path' => 'mixed',
             'relay_rtt_ms' => 55.4, 'relay_ready' => true, 'last_reason' => 'peer_fallback', 'idle' => 0],
        ],
        'sessions' => [],
    ],
    [
        'room' => 'c3aa91f7e2b845d0', 'name' => '红石实验', 'live' => true,
        'owner_username' => 'orbit', 'host_username' => 'orbit', 'host_now' => '',
        'host_client_id' => 'cli-7c2e11', 'host_ip' => '192.0.2.88',
        'players' => 1, 'members' => 2, 'max_players' => 4, 'idle_tunnels' => 2,
        'waiting_players' => 0, 'room_mode' => 'auto',
        'bytes_player_to_host' => 102400, 'bytes_host_to_player' => 51200,
        'member_list' => [
            ['label' => 'orbit', 'client_id' => 'cli-7c2e11', 'is_owner' => true, 'is_host' => true,
             'conn' => 'connected', 'public_ip' => '192.0.2.88', 'active_path' => 'direct',
             'direct_rtt_ms' => 31.9, 'relay_ready' => true, 'last_reason' => 'direct_verified', 'idle' => 0],
        ],
        'sessions' => [],
    ],
    [
        'room' => 'd90f3b6c1e7a4825', 'name' => '测试大厅', 'live' => true,
        'owner_username' => 'nimbus', 'host_username' => 'nimbus', 'host_now' => 'nimbus',
        'host_client_id' => 'cli-55aa90', 'host_ip' => '192.0.2.14',
        'players' => 1, 'members' => 2, 'max_players' => 2, 'idle_tunnels' => 1,
        'waiting_players' => 0, 'room_mode' => 'auto',
        'bytes_player_to_host' => 20480, 'bytes_host_to_player' => 10240,
        'member_list' => [],
        'sessions' => [],
    ],
    [
        'room' => 'e5517a9c2b8d340f', 'name' => '', 'live' => false,
        'owner_username' => 'ghost', 'host_username' => 'ghost',
        'updated_at' => '2026-12-05 22:14:07',
    ],
];

$stats = ['ok' => true, 'status' => 200, 'data' => $service, 'error' => ''];
$rooms = ['ok' => true, 'status' => 200, 'data' => $room_list, 'error' => ''];

$settings = ['ok' => true, 'status' => 200, 'error' => '', 'data' => [
    'require_account' => [
        'value' => true,
        'label' => '必须登录',
        'help' => '房主和玩家都必须用账号登录才能建房 / 进房。',
        'live_effect' => '切换后不会断开任何在线玩家，只影响之后的连接。',
    ],
    'max_players' => [
        'value' => 16, 'minimum' => 2, 'maximum' => 64,
        'label' => '单个房间的人数上限',
        'help' => '一个房间里最多能有多少人（含房主）。默认 8，可设置为 2-64 人。',
        'live_effect' => '新房间会按这个上限创建，已经在运行的房间不受影响。',
    ],
    'allow_version_mismatch' => [
        'value' => false,
        'label' => '允许不同版本的客户端连接',
        'help' => '开发调试开关：开启后版本不一致的客户端也能连上。',
        'live_effect' => '只影响之后的新连接，不会断开在线玩家。',
    ],
]];

$totals = ['users' => 26, 'disabled' => 3, 'sessions' => 1842, 'bytes' => 927135744];

$recent = [
    ['started_at' => '2026-12-06 12:04:18', 'room_id' => 'a8f3c2d1e5b74906', 'player_username' => 'radix',
     'player_ip' => '203.0.113.42', 'duration_sec' => 3120, 'bytes_to_host' => 924000,
     'bytes_to_player' => 8123400, 'end_reason' => ''],
    ['started_at' => '2026-12-06 11:51:02', 'room_id' => 'a8f3c2d1e5b74906', 'player_username' => 'lumen',
     'player_ip' => '198.51.100.19', 'duration_sec' => 1880, 'bytes_to_host' => 512000,
     'bytes_to_player' => 498000, 'end_reason' => 'closed'],
];
$history = $recent;

$users = [
    ['id' => 1, 'username' => 'radix', 'is_admin' => 1, 'role' => 'root', 'is_disabled' => 0,
     'created_at' => '2025-11-02 09:12:00', 'last_login_at' => '2026-12-06 12:00:11',
     'last_login_ip' => '203.0.113.42', 'login_count' => 412],
    ['id' => 2, 'username' => 'lumen', 'is_admin' => 1, 'role' => 'admin', 'is_disabled' => 0,
     'created_at' => '2025-11-04 18:33:21', 'last_login_at' => '2026-12-06 11:40:55',
     'last_login_ip' => '198.51.100.19', 'login_count' => 188],
    ['id' => 3, 'username' => 'orbit', 'is_admin' => 0, 'role' => 'player', 'is_disabled' => 0,
     'created_at' => '2025-12-11 20:04:41', 'last_login_at' => '2026-12-06 10:22:10',
     'last_login_ip' => '192.0.2.88', 'login_count' => 57],
    ['id' => 4, 'username' => 'nimbus', 'is_admin' => 0, 'role' => 'player', 'is_disabled' => 1,
     'created_at' => '2026-01-08 07:44:02', 'last_login_at' => '2026-11-22 16:02:39',
     'last_login_ip' => '192.0.2.14', 'login_count' => 23],
];

$events = [
    ['created_at' => '2026-12-06 12:00:11', 'action' => 'panel_login', 'actor' => 'radix', 'room_id' => '',
     'session_id' => '', 'source_ip' => '203.0.113.42', 'detail' => '面板登录成功（根管理员）'],
    ['created_at' => '2026-12-06 11:40:55', 'action' => 'room_create', 'actor' => 'lumen',
     'room_id' => 'b7e1d9a4c6f20318', 'session_id' => '', 'source_ip' => '198.51.100.19',
     'detail' => '创建房间「建筑工地」，模式 AUTO'],
    ['created_at' => '2026-12-06 11:12:03', 'action' => 'player_enter', 'actor' => 'radix',
     'room_id' => 'a8f3c2d1e5b74906', 'session_id' => 'sess-71a9c4', 'source_ip' => '203.0.113.42',
     'detail' => '进入世界：游戏会话开始'],
    ['created_at' => '2026-12-06 09:24:48', 'action' => 'panel_user', 'actor' => 'radix', 'room_id' => '',
     'session_id' => '', 'source_ip' => '203.0.113.42', 'detail' => '修改了账号 nimbus 的状态'],
];

$filter_category = (string) ($_GET['category'] ?? '');
$filter_outcome = (string) ($_GET['outcome'] ?? '');
$log_info = ['ok' => true, 'status' => 200, 'data' => ['total' => 8421, 'bytes' => 3145728]];

if ($page === 'login') {
    require __DIR__ . '/login.php';
    return;
}

switch ($page) {
    case 'rooms':
        $page_title = '房间';
        require __DIR__ . '/views/rooms.php';
        break;
    case 'users':
        $page_title = '账号';
        require __DIR__ . '/views/users.php';
        break;
    case 'events':
        $page_title = '操作日志';
        require __DIR__ . '/views/events.php';
        break;
    case 'account':
        $page_title = '我的账号';
        require __DIR__ . '/views/account.php';
        break;
    default:
        $page_title = '仪表盘';
        require __DIR__ . '/views/dashboard.php';
        break;
}
"""


def build_preview_tree() -> Path:
    """Create a self-contained preview tree that reuses the shipped views."""
    preview = ROOT / ".ui-preview"

    if preview.exists():
        for item in sorted(preview.rglob("*"), reverse=True):
            if item.is_file():
                item.unlink()
            elif item.is_dir():
                item.rmdir()
    preview.mkdir(exist_ok=True)

    views = preview / "views"
    views.mkdir()
    for name in ("layout_header.php", "layout_footer.php", "prefs.php", "ui.php",
                 "dashboard.php", "rooms.php", "users.php", "events.php", "account.php"):
        (views / name).write_text(
            (WEB / "views" / name).read_text(encoding="utf-8"), encoding="utf-8"
        )

    assets = preview / "assets"
    assets.mkdir()
    (assets / "style.css").write_text(
        (WEB / "assets" / "style.css").read_text(encoding="utf-8"), encoding="utf-8"
    )

    lib = preview / "lib"
    lib.mkdir()
    (lib / "i18n.php").write_text(
        (PANEL / "lib" / "i18n.php").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (lib / "common.php").write_text(STUB_COMMON, encoding="utf-8")

    # login.php is a complete document; only its bootstrap differs.
    login = (WEB / "login.php").read_text(encoding="utf-8")
    login = login.replace(
        "require_once __DIR__ . '/../lib/common.php';",
        "require_once __DIR__ . '/lib/common.php';",
    )
    (preview / "login.php").write_text(login, encoding="utf-8")

    (preview / "index.php").write_text(STUB_INDEX, encoding="utf-8")
    (preview / "live.php").write_text(
        "<?php header('Content-Type: application/json'); "
        "echo json_encode(['ok' => true, 'time' => date('H:i:s'), 'stats' => ["
        "'rooms' => 4, 'members' => 11, 'players' => 7, "
        "'connected_members' => 5, 'idle_tunnels' => 6, 'online_accounts' => 9, "
        "'max_players' => 16, 'uptime_text' => '1d 3h', 'panel_db_ok' => true"
        "]], JSON_UNESCAPED_UNICODE);",
        encoding="utf-8",
    )

    return preview


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument(
        "--php",
        default=os.environ.get("CRAFTLINK_PHP") or shutil.which("php"),
        help="PHP 8.2+ executable (or set CRAFTLINK_PHP)",
    )
    args = parser.parse_args()

    if not args.php:
        parser.error("PHP was not found; pass --php /path/to/php or set CRAFTLINK_PHP")

    preview = build_preview_tree()
    print(f"CraftLink UI preview: http://{args.host}:{args.port}/index.php?page=dashboard")
    print("pages: dashboard | rooms | users | events | account | login")
    sys.stdout.flush()

    try:
        return subprocess.run([
            args.php, "-S", f"{args.host}:{args.port}", "-t", str(preview),
        ]).returncode
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
