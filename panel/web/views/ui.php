<?php
/**
 * Small, dependency-free UI primitives shared by every panel view.
 *
 * Icons are inline SVG so the panel remains usable on isolated networks. The
 * helper only accepts names from the static map below; no user-controlled SVG
 * or attributes are ever emitted.
 */

declare(strict_types=1);

if (!function_exists('ui_icon')) {
    function ui_icon(string $name, string $class = ''): string
    {
        $icons = [
            'dashboard' => '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="4" rx="2"/><rect x="14" y="11" width="7" height="10" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/>',
            'rooms' => '<path d="m12 3 8.5 4.7v8.6L12 21l-8.5-4.7V7.7L12 3Z"/><path d="m3.8 7.9 8.2 4.5 8.2-4.5M12 12.4V21"/>',
            'users' => '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
            'events' => '<path d="M3 12h4l3-9 4 18 3-9h4"/>',
            'account' => '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
            'logout' => '<path d="M10 17l5-5-5-5M15 12H3M15 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4"/>',
            'menu' => '<path d="M4 6h16M4 12h16M4 18h16"/>',
            'close' => '<path d="m6 6 12 12M18 6 6 18"/>',
            'sun' => '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.42-1.42M17.66 6.34l1.41-1.41"/>',
            'moon' => '<path d="M21 12.8A9 9 0 1 1 11.2 3 7 7 0 0 0 21 12.8Z"/>',
            'globe' => '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
            'arrow-up-right' => '<path d="M7 17 17 7M7 7h10v10"/>',
            'chevron-right' => '<path d="m9 18 6-6-6-6"/>',
            'database' => '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 1.66 3.58 3 8 3s8-1.34 8-3V5M4 12v7c0 1.66 3.58 3 8 3s8-1.34 8-3v-7"/>',
            'relay' => '<circle cx="12" cy="12" r="2"/><path d="M7.76 7.76a6 6 0 0 0 0 8.48M16.24 7.76a6 6 0 0 1 0 8.48M4.93 4.93a10 10 0 0 0 0 14.14M19.07 4.93a10 10 0 0 1 0 14.14"/>',
            'shield' => '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/>',
            'clock' => '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
            'link' => '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
            'tunnel' => '<path d="M4 19V9a8 8 0 0 1 16 0v10M8 19V9a4 4 0 0 1 8 0v10M2 19h20"/>',
            'settings' => '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06-2.83 2.83-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21h-4v-.17a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06-2.83-2.83.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-1.51-1H3v-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06 2.83-2.83.06.06A1.65 1.65 0 0 0 8.92 4a1.65 1.65 0 0 0 1-1.51V2h4v.49a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06 2.83 2.83-.06.06A1.65 1.65 0 0 0 19.4 9c.12.6.66 1 1.27 1H21v4h-.33c-.61 0-1.15.4-1.27 1Z"/>',
            'filter' => '<path d="M4 5h16M7 12h10M10 19h4"/>',
            'download' => '<path d="M12 3v12m0 0 4-4m-4 4-4-4M4 17v3h16v-3"/>',
            'trash' => '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6"/>',
            'plus' => '<path d="M12 5v14M5 12h14"/>',
            'key' => '<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M15 8l3 3M17 6l3 3"/>',
            'edit' => '<path d="M12 20h9M16.5 3.5a2.12 2.12 0 0 1 3 3L8 18l-4 1 1-4L16.5 3.5Z"/>',
            'check' => '<path d="m5 12 4 4L19 6"/>',
            'warning' => '<path d="M10.3 3.7 2.2 18a2 2 0 0 0 1.74 3h16.12a2 2 0 0 0 1.74-3L13.7 3.7a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/>',
            'info' => '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
            'copy' => '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
            'arrow-up' => '<path d="m18 15-6-6-6 6"/>',
            'arrow-down' => '<path d="m6 9 6 6 6-6"/>',
            'eye' => '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
            'eye-off' => '<path d="m3 3 18 18M10.6 10.6a2 2 0 0 0 2.8 2.8M9.9 4.2A10.6 10.6 0 0 1 12 4c6.5 0 10 8 10 8a17 17 0 0 1-2 3.1M6.6 6.6C3.7 8.5 2 12 2 12s3.5 8 10 8a10 10 0 0 0 5.4-1.6"/>',
        ];
        $content = $icons[$name] ?? $icons['info'];
        $classes = trim('icon' . ($class !== '' ? ' ' . $class : ''));
        return '<svg class="' . h($classes) . '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' . $content . '</svg>';
    }

    function ui_brand(string $class = ''): string
    {
        return '<svg class="brand-mark' . ($class !== '' ? ' ' . h($class) : '') . '" viewBox="0 0 44 44" fill="none" aria-hidden="true" focusable="false">'
            . '<rect x="1" y="1" width="42" height="42" rx="13" fill="currentColor" fill-opacity=".08" stroke="currentColor" stroke-opacity=".16"/>'
            . '<path d="M13.5 17.5 22 12l8.5 5.5v10L22 33l-8.5-5.5v-10Z" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>'
            . '<path d="m13.5 17.5 8.5 5.4 8.5-5.4M22 23v10" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>'
            . '<circle cx="22" cy="12" r="2.5" fill="currentColor"/><circle cx="13.5" cy="27.5" r="2.5" fill="currentColor"/><circle cx="30.5" cy="27.5" r="2.5" fill="currentColor"/>'
            . '</svg>';
    }

    function ui_page_head(string $title, string $description = '', string $eyebrow = 'CraftLink'): string
    {
        $html = '<header class="page-heading"><div class="page-heading-copy">'
            . '<div class="eyebrow"><span class="eyebrow-line"></span>' . h($eyebrow) . '</div>'
            . '<h1>' . h($title) . '</h1>';
        if ($description !== '') {
            $html .= '<p>' . h($description) . '</p>';
        }
        return $html . '</div></header>';
    }

    function ui_section_head(string $title, string $description = ''): string
    {
        $html = '<div class="section-heading"><div><h2>' . h($title) . '</h2>';
        if ($description !== '') {
            $html .= '<p>' . h($description) . '</p>';
        }
        return $html . '</div></div>';
    }

    function ui_empty(string $title, string $description = '', string $icon = 'rooms'): string
    {
        $html = '<div class="empty-state"><span class="empty-icon">' . ui_icon($icon) . '</span>'
            . '<h3>' . h($title) . '</h3>';
        if ($description !== '') {
            $html .= '<p>' . h($description) . '</p>';
        }
        return $html . '</div>';
    }
}
