<?php
/**
 * 实时数据接口 —— 给页面的自动刷新用。
 *
 * ============================================================================
 *  WHY THIS EXISTS
 * ============================================================================
 *
 * Auto-refresh used to reload the WHOLE page every 10 seconds. Two problems:
 *
 *   * 10 seconds is sluggish for a dashboard that only has to say "3 rooms".
 *   * A full reload throws the user back to the top of the page and discards
 *     whatever they were doing. Somebody halfway through typing a new account
 *     name would lose it, which is the kind of thing that makes a panel feel
 *     hostile.
 *
 * So the page now polls this endpoint with fetch() and patches the few numbers
 * that actually change. Everything else -- scroll position, open forms, text
 * being typed -- is untouched, because the document is never replaced.
 *
 * It returns a small fixed set of scalars, which is also why it is cheap: no
 * HTML rendering, no list queries, just the relay's in-memory counters.
 */

declare(strict_types=1);

require __DIR__ . '/../lib/common.php';

start_session();

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');

// Same rule as the pages: you must be logged in to read them.
if (current_user() === null) {
    http_response_code(401);
    echo json_encode(['ok' => false, 'error' => 'not_logged_in']);
    exit;
}

// This endpoint only reads the session during authentication. Release its lock
// before relay I/O so polls cannot block other requests using the same session.
session_write_close();

$stats = relay_api('GET', '/stats');
$rooms = relay_api('GET', '/rooms');

$service = is_array($stats['data'] ?? null) ? $stats['data'] : [];
$roomList = is_array($rooms['data'] ?? null) ? $rooms['data'] : [];

// Shared with the dashboard's first render: unavailable data never becomes a
// placeholder zero, and the connected/starting counts mean the same thing in
// both responses.
$live = panel_room_metrics($roomList);
$liveRooms = $live['rooms'];
$livePlayers = $live['players'];
$liveMembers = $live['members'];
$staleRooms = $live['stale_rooms'];
$liveConnected = $live['connected_members'];
$liveStarting = $live['starting_members'];

// Panel-side database check, same as the dashboard, so the two never disagree.
$panelDbOk = true;

try {
    db()->query('SELECT 1');
} catch (Throwable $e) {
    $panelDbOk = false;
}

if (!$stats['ok'] || !$rooms['ok']) {
    // HTTP failure lets the poller keep the last good values. Do not emit any
    // numeric counters here: unavailable data is not zero rooms or zero users.
    http_response_code(502);

    echo json_encode([
        'ok'    => false,
        'error' => 'relay_unavailable',
        'time'  => date('H:i:s'),
        'stats' => [
            'relay_ok'    => false,
            'panel_db_ok' => $panelDbOk,
        ],
        'errors' => [
            'stats' => $stats['ok'] ? null : [
                'status'  => (int) ($stats['status'] ?? 0),
                'message' => (string) ($stats['error'] ?? ''),
            ],
            'rooms' => $rooms['ok'] ? null : [
                'status'  => (int) ($rooms['status'] ?? 0),
                'message' => (string) ($rooms['error'] ?? ''),
            ],
        ],
    ], JSON_UNESCAPED_UNICODE);
    exit;
}

echo json_encode([
    'ok' => true,
    'time' => date('H:i:s'),
    'stats' => [
        'rooms' => $liveRooms,
        'members' => $liveMembers,
        'players' => $livePlayers,
        // v3.9.16：按成员连接状态现算的两个数（老中继没有 member_list 时都是 0）。
        'connected_members' => $liveConnected,
        'starting_members' => $liveStarting,
        'idle_tunnels' => (int) ($service['idle_tunnels'] ?? 0),
        'online_accounts' => (int) ($service['online_account_count'] ?? 0),
        'max_players' => (int) ($service['max_players']
            ?? $service['max_players_per_room']
            ?? 0),
        'uptime_text' => seconds_to_human((int) round($service['uptime'] ?? 0)),
        'stale_rooms' => $staleRooms,
        'relay_ok' => (bool) $stats['ok'],
        'panel_db_ok' => $panelDbOk,
        'auth_required' => $service['auth_required'] ?? null,
        'admin_requests' => (int) (($service['admin_api']['requests'] ?? 0)),
    ],
], JSON_UNESCAPED_UNICODE);
