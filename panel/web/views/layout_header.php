<?php
/** Shared application shell: sidebar, top bar, notices and main landmark. */

declare(strict_types=1);

require_once __DIR__ . '/ui.php';

$user  = current_user();
$flash = flash();
$title = $page_title ?? '仪表盘';
$panel_title = (string) (config('panel.title') ?? 'CraftLink 管理面板');
$avatar = avatar_url();

// Both indicators are measured by the panel itself, matching the dashboard.
$header_health = relay_api('GET', '/health');
$relay_ok = $header_health['ok'];
$relay_database = $header_health['raw']['database'] ?? 'down';
$relay_db_ok = ($relay_database === 'up' || $relay_database === true);
$panel_db_ok = true;
$panel_db_error = '';
try {
    db()->query('SELECT 1');
} catch (Throwable $e) {
    $panel_db_ok = false;
    $panel_db_error = $e->getMessage();
}

$navigation = [
    ['title' => '仪表盘', 'action' => 'dashboard', 'icon' => 'dashboard', 'show' => true],
    ['title' => '房间', 'action' => 'rooms', 'icon' => 'rooms', 'show' => true],
    ['title' => '账号', 'action' => 'users', 'icon' => 'users', 'show' => true],
    ['title' => '操作日志', 'action' => 'events', 'icon' => 'events', 'show' => true],
    ['title' => '我的账号', 'action' => 'account', 'icon' => 'account', 'show' => true],
];
?>
<!DOCTYPE html>
<html lang="<?= h(panel_html_lang()) ?>" data-theme="<?= h(panel_theme()) ?>" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<meta name="color-scheme" content="dark light">
<meta name="theme-color" content="#0b0f14">
<title><?= h(t($title)) ?> · <?= h(t($panel_title)) ?></title>
<base href="<?= h(panel_base_href()) ?>">
<link rel="stylesheet" href="<?= asset_url('assets/style.css') ?>">
<script>document.documentElement.classList.replace('no-js', 'js');</script>
</head>
<body class="app-body">
<a class="skip-link" href="#main-content"><?= h(t('跳到主要内容')) ?></a>
<div class="app-shell">
    <aside class="sidebar" id="app-sidebar" aria-label="<?= h(t('主导航')) ?>">
        <div class="sidebar-brand">
            <a class="brand" href="index.php?action=dashboard" aria-label="CraftLink">
                <?= ui_brand() ?>
                <span class="brand-copy">
                    <strong>CraftLink</strong>
                    <span>NETWORK CONSOLE</span>
                </span>
            </a>
            <button type="button" class="icon-button sidebar-close" data-sidebar-close
                    aria-label="<?= h(t('关闭导航')) ?>"><?= ui_icon('close') ?></button>
        </div>

        <div class="nav-caption">CRAFT / CONNECT / PLAY</div>
        <nav class="nav" aria-label="<?= h(t('主导航')) ?>">
            <?php foreach ($navigation as $item): ?>
                <?php if (!$item['show']) { continue; } ?>
                <a href="index.php?action=<?= h($item['action']) ?>"
                   class="nav-link<?= $title === $item['title'] ? ' active' : '' ?>"
                   <?= $title === $item['title'] ? 'aria-current="page"' : '' ?>>
                    <span class="nav-icon"><?= ui_icon($item['icon']) ?></span>
                    <span><?= h(t($item['title'])) ?></span>
                    <span class="nav-active-mark"><?= ui_icon('chevron-right') ?></span>
                </a>
            <?php endforeach; ?>
        </nav>

        <div class="sidebar-bottom">
            <section class="sidebar-status" aria-label="<?= h(t('运行概览')) ?>">
                <div class="sidebar-status-head">
                    <span><?= h(t('运行概览')) ?></span>
                    <span class="live-indicator"><i></i>LIVE</span>
                </div>
                <div class="service-row">
                    <span class="service-name"><?= ui_icon('relay') ?><?= h(t('中继')) ?></span>
                    <span class="service-state <?= $relay_ok ? 'ok' : 'bad' ?>"><i></i><?= h($relay_ok ? t('正常') : t('不可用')) ?></span>
                </div>
                <div class="service-row">
                    <span class="service-name"><?= ui_icon('database') ?><?= h(t('数据库')) ?></span>
                    <span class="service-state <?= $panel_db_ok ? 'ok' : 'bad' ?>"><i></i><?= h($panel_db_ok ? t('正常') : t('不可用')) ?></span>
                </div>
            </section>
            <div class="sidebar-signature"><span>CRAFTLINK</span><span>v2.0.0</span></div>
        </div>
    </aside>
    <button type="button" class="sidebar-scrim" data-sidebar-close aria-label="<?= h(t('关闭导航')) ?>"></button>

    <div class="app-main">
        <header class="topbar">
            <div class="topbar-context">
                <button type="button" class="icon-button menu-toggle" data-sidebar-open
                        aria-controls="app-sidebar" aria-expanded="false"
                        aria-label="<?= h(t('打开导航')) ?>"><?= ui_icon('menu') ?></button>
                <span class="topbar-kicker">CraftLink</span>
                <span class="topbar-separator">/</span>
                <strong><?= h(t($title)) ?></strong>
            </div>

            <div class="status topbar-actions">
                <div class="topbar-health" aria-label="<?= h(t('运行概览')) ?>">
                    <span class="health-chip" title="<?= h($relay_ok ? t('中继正常') : t('中继不可用')) ?>">
                        <span class="dot <?= $relay_ok ? 'ok' : 'bad' ?>"></span><?= h(t('中继')) ?>
                    </span>
                    <span class="health-chip" title="<?= h($panel_db_ok ? t('数据库正常') : t('数据库不可用')) ?>">
                        <span class="dot <?= $panel_db_ok ? 'ok' : 'bad' ?>"></span><?= h(t('数据库')) ?>
                    </span>
                </div>

                <?php require __DIR__ . '/prefs.php'; ?>

                <?php if ($user !== null): ?>
                    <?php
                    $badge_role = normalize_role($user['role'] ?? null, $user['is_admin'] ?? 0);
                    $badge_label = role_labels()[$badge_role] ?? t('玩家');
                    ?>
                    <div class="account-actions">
                        <a class="who" href="index.php?action=account"
                           title="<?= h(t('修改我的用户名和密码')) ?>" style="<?= role_style($badge_role) ?>">
                            <span class="avatar<?= $avatar !== '' ? ' has-image' : '' ?>">
                                <?php if ($avatar !== ''): ?>
                                    <img src="<?= $avatar ?>" alt="" width="32" height="32">
                                <?php else: ?>
                                    <?= h(substr((string) $user['username'], 0, 1) ?: '?') ?>
                                <?php endif; ?>
                            </span>
                            <span class="who-copy">
                                <span class="who-name"><?= h((string) $user['username']) ?></span>
                                <span class="who-role"><?= h($badge_label) ?></span>
                            </span>
                        </a>
                        <form method="post" action="index.php?action=logout" class="inline logout-form">
                            <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                            <button type="submit" class="icon-button logout-button" title="<?= h(t('退出')) ?>"
                                    aria-label="<?= h(t('退出')) ?>"><?= ui_icon('logout') ?></button>
                        </form>
                    </div>
                <?php endif; ?>
            </div>
        </header>

        <main class="wrap" id="main-content" tabindex="-1">
            <div class="ambient-orb ambient-orb-one"></div>
            <div class="ambient-orb ambient-orb-two"></div>

            <?php if ($flash !== null): ?>
                <?php $flash_type = (string) $flash['type']; ?>
                <div class="flash <?= h($flash_type) ?>" role="<?= $flash_type === 'error' ? 'alert' : 'status' ?>">
                    <span class="flash-icon"><?= ui_icon($flash_type === 'success' ? 'check' : ($flash_type === 'error' || $flash_type === 'warn' ? 'warning' : 'info')) ?></span>
                    <div class="flash-content"><?= h((string) $flash['message']) ?></div>
                </div>
            <?php endif; ?>

            <?php if ($user !== null && !can_operate()): ?>
                <div class="flash info readonly-banner" role="status">
                    <span class="flash-icon"><?= ui_icon('eye') ?></span>
                    <div class="flash-content"><b><?= h(t('只读模式')) ?></b><?= h(t(' —— ')) ?><?= h(t('你的账号可以查看所有数据，但')) ?><b><?= h(t('不能修改任何东西')) ?></b><?= h(t('（房间、账号、开关都是只读的）。')) ?><?= h(t('需要操作权限请联系管理员。')) ?></div>
                </div>
            <?php endif; ?>

            <?php $feature_check = relay_feature_check(); ?>
            <?php if ($user !== null && !$feature_check['ok'] && !empty($feature_check['reachable'])): ?>
                <div class="flash error" role="alert">
                    <span class="flash-icon"><?= ui_icon('warning') ?></span>
                    <div class="flash-content">
                        <b><?= h(t('中继容器是旧版')) ?></b><?= h(t(' —— ')) ?><?= h(t('面板上这几个功能现在不会生效：')) ?>
                        <ul class="tight">
                            <?php foreach ($feature_check['missing'] as $label): ?><li><?= h((string) $label) ?></li><?php endforeach; ?>
                        </ul>
                        <?= h(t('在服务器上执行这一条命令重建中继就好了（会断开正在玩的玩家，挑没人的时候跑）：')) ?>
                        <br><code><?= h(deployment_hint('bash /opt/mc-link/rebuild.sh relay')) ?></code>
                        <?php if ($feature_check['build'] !== ''): ?>
                            <br><span class="dim small"><?= h(sprintf(t('当前中继代码时间：%s'), (string) $feature_check['build'])) ?></span>
                        <?php endif; ?>
                    </div>
                </div>
            <?php elseif ($user !== null && !empty($feature_check['reachable']) && $feature_check['build'] !== ''): ?>
                <div class="version-note"><span class="dot ok"></span><?= h(sprintf(t('中继版本正常（代码时间 %s）'), (string) $feature_check['build'])) ?></div>
            <?php endif; ?>

            <?php if (!$relay_ok): ?>
                <div class="flash error" role="alert">
                    <span class="flash-icon"><?= ui_icon('warning') ?></span>
                    <div class="flash-content">
                        <?= h(sprintf(t('无法连接中继服务的后台接口：%s'), (string) ($header_health['error'] ?: t('未知错误')))) ?>
                        <br><small><?= h(t('请检查 mc-relay 容器是否在运行，以及面板 config.php 里的 relay.base_url / relay.token 是否与中继的 MCLINK_ADMIN_API_TOKEN 一致。')) ?></small>
                    </div>
                </div>
            <?php endif; ?>
