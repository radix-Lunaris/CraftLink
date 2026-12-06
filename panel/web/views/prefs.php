<?php
/** Language and theme controls. Both work without JavaScript. */

declare(strict_types=1);

require_once __DIR__ . '/ui.php';

$prefs_action = $prefs_action ?? 'dashboard';
$prefs_lang   = panel_lang();
$prefs_theme  = panel_theme();
?>
<div class="prefs">
    <div class="pref-group language-prefs" role="group" aria-label="<?= h(t('语言')) ?>">
        <a class="pref<?= $prefs_lang === PANEL_LANG_ZH ? ' active' : '' ?>"
           href="<?= panel_pref_url('lang', PANEL_LANG_ZH, $prefs_action) ?>"
           aria-pressed="<?= $prefs_lang === PANEL_LANG_ZH ? 'true' : 'false' ?>"
           title="<?= h(t('中文界面')) ?>"><span class="lang-long">中文</span><span class="lang-short">中</span></a>
        <a class="pref<?= $prefs_lang === PANEL_LANG_EN ? ' active' : '' ?>"
           href="<?= panel_pref_url('lang', PANEL_LANG_EN, $prefs_action) ?>"
           aria-pressed="<?= $prefs_lang === PANEL_LANG_EN ? 'true' : 'false' ?>"
           title="<?= h(t('英文界面')) ?>">EN</a>
    </div>
    <span class="pref-sep"></span>
    <div class="pref-group theme-prefs" role="group" aria-label="<?= h(t('主题')) ?>">
        <a class="pref pref-icon<?= $prefs_theme === PANEL_THEME_LIGHT ? ' active' : '' ?>"
           href="<?= panel_pref_url('theme', PANEL_THEME_LIGHT, $prefs_action) ?>"
           aria-pressed="<?= $prefs_theme === PANEL_THEME_LIGHT ? 'true' : 'false' ?>"
           title="<?= h(t('亮色主题')) ?>"><?= ui_icon('sun') ?><span class="sr-only"><?= h(t('亮色')) ?></span></a>
        <a class="pref pref-icon<?= $prefs_theme === PANEL_THEME_DARK ? ' active' : '' ?>"
           href="<?= panel_pref_url('theme', PANEL_THEME_DARK, $prefs_action) ?>"
           aria-pressed="<?= $prefs_theme === PANEL_THEME_DARK ? 'true' : 'false' ?>"
           title="<?= h(t('暗色主题')) ?>"><?= ui_icon('moon') ?><span class="sr-only"><?= h(t('暗色')) ?></span></a>
    </div>
</div>

<script>
(function () {
    'use strict';
    if (window.__craftlinkPasswordToggle) { return; }
    window.__craftlinkPasswordToggle = true;

    var labels = <?= json_encode([
        'show' => t('显示密码'),
        'hide' => t('隐藏密码'),
    ], JSON_UNESCAPED_UNICODE | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?>;

    function upTo(node, name) {
        while (node && node.nodeType === 1) {
            if (node.classList && node.classList.contains(name)) { return node; }
            node = node.parentNode;
        }
        return null;
    }

    function prepare() {
        document.querySelectorAll('.password-toggle').forEach(function (toggle) {
            toggle.removeAttribute('aria-hidden');
            toggle.removeAttribute('tabindex');
            toggle.setAttribute('aria-label', labels.show);
            toggle.setAttribute('title', labels.show);
            toggle.setAttribute('aria-pressed', 'false');
        });
    }

    document.addEventListener('click', function (event) {
        var toggle = upTo(event.target, 'password-toggle');
        if (!toggle) { return; }
        var field = upTo(toggle, 'password-field');
        var input = field ? field.querySelector('input') : null;
        if (!input) { return; }

        var reveal = input.type === 'password';
        input.type = reveal ? 'text' : 'password';
        toggle.classList.toggle('revealed', reveal);
        toggle.setAttribute('aria-pressed', reveal ? 'true' : 'false');
        toggle.setAttribute('aria-label', reveal ? labels.hide : labels.show);
        toggle.setAttribute('title', reveal ? labels.hide : labels.show);
        input.focus();
    });

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', prepare);
    } else {
        prepare();
    }
})();
</script>
