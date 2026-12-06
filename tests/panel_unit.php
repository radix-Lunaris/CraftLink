<?php
/** Dependency-free unit checks for the panel's shared PHP helpers. */

declare(strict_types=1);

require __DIR__ . '/../panel/lib/common.php';
require __DIR__ . '/../panel/web/views/ui.php';

$failures = [];
$check = static function (bool $condition, string $message) use (&$failures): void {
    if (!$condition) {
        $failures[] = $message;
    }
};

$rooms = [
    [
        'live' => true, 'players' => 3, 'members' => 4,
        'member_list' => [
            ['conn' => 'connected'],
            ['conn' => 'idle', 'connecting' => true],
            ['conn' => 'waiting'],
        ],
    ],
    ['live' => true, 'players' => 1, 'members' => 2, 'member_list' => []],
    ['live' => false, 'players' => 99, 'members' => 99],
];
$metrics = panel_room_metrics($rooms);
$check($metrics === [
    'rooms' => 2,
    'members' => 6,
    'players' => 4,
    'connected_members' => 1,
    'starting_members' => 1,
    'stale_rooms' => 1,
], 'room metrics must share one exact aggregation contract');

$check(normalize_role(null, 1) === ROLE_ADMIN, 'legacy admin flag fallback');
$check(normalize_role('ROOT', 0) === ROLE_ROOT, 'role normalization');

$_GET = ['action' => 'events', 'category' => 'room', 'outcome' => 'bad', 'lang' => 'en'];
$url = panel_pref_url('theme', 'light');
$check(str_contains($url, 'category=room'), 'preference links retain category filter');
$check(str_contains($url, 'outcome=bad'), 'preference links retain outcome filter');
$check(str_contains($url, 'theme=light'), 'preference links set requested preference');
$check(!str_contains($url, 'lang='), 'preference links do not stack old preferences');

$_GET['category'] = ['room'];
$url = panel_pref_url('lang', 'en');
$check(!str_contains($url, 'category='), 'array query values are rejected');

$svg = ui_icon('dashboard');
$check(str_contains($svg, 'aria-hidden="true"'), 'decorative icons are hidden from screen readers');
$check(str_contains($svg, 'viewBox="0 0 24 24"'), 'icon SVG is complete');
$check(!str_contains(ui_icon('not-a-real-icon'), 'not-a-real-icon'), 'unknown icons use a safe fallback');

$hash = 'pbkdf2_sha256$1000$73616c74$' . hash_pbkdf2('sha256', 'secret123', 'salt', 1000, 64, false);
$check(verify_password('secret123', $hash), 'valid PBKDF2 password');
$check(!verify_password('wrong', $hash), 'invalid PBKDF2 password');
$check(!verify_password('secret123', 'not-a-hash'), 'malformed password hash');

if ($failures !== []) {
    foreach ($failures as $failure) {
        fwrite(STDERR, "FAIL: {$failure}\n");
    }
    exit(1);
}

echo "OK: panel PHP helper unit checks\n";
