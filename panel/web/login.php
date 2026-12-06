<?php
/** Login page, also used by the container health check. */

declare(strict_types=1);

require_once __DIR__ . '/../lib/common.php';
require_once __DIR__ . '/views/ui.php';

start_session();
enforce_trailing_slash();
no_cache_headers();
panel_apply_preferences();

if (current_user() !== null) {
    redirect('index.php?action=dashboard');
}

$flash = flash();
$panel_title = (string) (config('panel.title') ?? 'CraftLink 管理面板');
$avatar = avatar_url();
$prefs_action = 'login';
?>
<!DOCTYPE html>
<html lang="<?= h(panel_html_lang()) ?>" data-theme="<?= h(panel_theme()) ?>" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<meta name="color-scheme" content="dark light">
<meta name="theme-color" content="#0b0f14">
<title><?= h(t('登录')) ?> · <?= h(t($panel_title)) ?></title>
<base href="<?= h(panel_base_href()) ?>">
<link rel="stylesheet" href="<?= asset_url('assets/style.css') ?>">
<script>document.documentElement.classList.replace('no-js', 'js');</script>
</head>
<body class="login-body">
<a class="skip-link" href="#login-form"><?= h(t('跳到主要内容')) ?></a>
<div class="login-shell">
    <section class="login-visual" aria-label="CraftLink">
        <div class="login-visual-brand">
            <a class="brand" href="login.php" aria-label="CraftLink">
                <?= ui_brand() ?>
                <span class="brand-copy"><strong>CraftLink</strong><span>NETWORK CONSOLE</span></span>
            </a>
            <span class="login-edition">WEB / 02</span>
        </div>

        <div class="login-story">
            <div class="eyebrow"><span class="eyebrow-line"></span>CRAFT / CONNECT / PLAY</div>
            <h1><?= h(t($panel_title)) ?></h1>
            <p><?= h(t('请使用你的 CraftLink 账号登录')) ?></p>
        </div>

        <div class="network-scene" aria-hidden="true">
            <svg class="network-lines" viewBox="0 0 640 260" preserveAspectRatio="none">
                <path d="M76 166 222 76 388 142 566 58"/>
                <path d="M76 166 242 218 388 142 566 208"/>
                <path class="network-pulse" d="M76 166 222 76 388 142 566 58"/>
            </svg>
            <span class="scene-node scene-node-a"><?= ui_icon('account') ?></span>
            <span class="scene-node scene-node-b"><?= ui_icon('link') ?></span>
            <span class="scene-node scene-node-c"><?= ui_brand() ?></span>
            <span class="scene-node scene-node-d"><?= ui_icon('relay') ?></span>
            <span class="scene-node scene-node-e"><?= ui_icon('rooms') ?></span>
            <span class="scene-node scene-node-f"><?= ui_icon('dashboard') ?></span>
        </div>

        <div class="login-visual-foot">
            <span><i class="dot ok"></i>TCP / UDP</span>
            <span>P2P / RELAY</span>
            <span>CRAFTLINK © <?= date('Y') ?></span>
        </div>
    </section>

    <main class="login-panel" id="login-form">
        <div class="login-panel-top">
            <span class="login-mobile-brand"><?= ui_brand() ?><strong>CraftLink</strong></span>
            <?php require __DIR__ . '/views/prefs.php'; ?>
        </div>

        <div class="login-stack">
            <div class="login-card">
                <div class="login-head">
                    <?php if ($avatar !== ''): ?>
                        <img class="login-avatar" src="<?= $avatar ?>" alt="" width="52" height="52">
                    <?php else: ?>
                        <span class="login-lock"><?= ui_icon('shield') ?></span>
                    <?php endif; ?>
                    <div class="eyebrow">SECURE ACCESS</div>
                    <h2><?= h(t('登录')) ?></h2>
                    <p class="dim"><?= h(t('请使用你的 CraftLink 账号登录')) ?></p>
                </div>

                <?php if ($flash !== null): ?>
                    <?php $flash_type = (string) $flash['type']; ?>
                    <div class="flash <?= h($flash_type) ?>" role="<?= $flash_type === 'error' ? 'alert' : 'status' ?>">
                        <span class="flash-icon"><?= ui_icon($flash_type === 'success' ? 'check' : 'warning') ?></span>
                        <div class="flash-content"><?= h((string) $flash['message']) ?></div>
                    </div>
                <?php endif; ?>

                <form method="post" action="index.php?action=login" class="login-form">
                    <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                    <label for="login-username"><?= h(t('用户名')) ?></label>
                    <div class="input-with-icon">
                        <?= ui_icon('account') ?>
                        <input id="login-username" type="text" name="username" autocomplete="username"
                               autofocus required maxlength="32" autocapitalize="none" spellcheck="false">
                    </div>

                    <label for="login-password"><?= h(t('密码')) ?></label>
                    <span class="password-field input-with-icon">
                        <?= ui_icon('key') ?>
                        <input id="login-password" type="password" name="password"
                               autocomplete="current-password" required maxlength="128">
                        <button type="button" class="password-toggle" aria-label="<?= h(t('显示密码')) ?>"
                                aria-pressed="false" title="<?= h(t('显示密码')) ?>">
                            <?= ui_icon('eye', 'eye') ?><?= ui_icon('eye-off', 'eye-off') ?>
                        </button>
                    </span>

                    <button type="submit" class="primary login-submit">
                        <span><?= h(t('登录')) ?></span><?= ui_icon('arrow-up-right') ?>
                    </button>
                </form>

                <p class="login-help dim small">
                    <?= h(t('账号由管理员在「账号」页面创建。忘记密码请联系服务器管理员重置。')) ?>
                </p>
            </div>
            <div class="login-security-note"><?= ui_icon('shield') ?><span>CRAFTLINK / PRIVATE NETWORK</span></div>
        </div>
    </main>
</div>
</body>
</html>
