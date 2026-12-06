<?php
/**
 * Audit log: logins, rooms, connections and panel actions.
 * Filtering is performed by the front controller; this view only renders it.
 */

declare(strict_types=1);

$page_title = '操作日志';

$event_categories = panel_event_categories();
$event_outcomes = panel_event_outcomes();
$filter_active = $filter_category !== '' || $filter_outcome !== '';
$event_count_label = sprintf(t('操作日志（最近 %s 条）'), count($events));
$retention_description = sprintf(
    t('记录登录 / 登出、房间、连接和面板操作。日志保留 %d 天，超期自动清理，也可以随时手动清空。'),
    PANEL_EVENT_RETENTION_DAYS
);

$confirm_js = static fn(string $message): string => h((string) json_encode(
    $message,
    JSON_UNESCAPED_UNICODE | JSON_HEX_APOS | JSON_HEX_QUOT
));

require __DIR__ . '/layout_header.php';
?>

<?= ui_page_head(t('操作日志'), $retention_description) ?>

<section class="content-section" aria-label="<?= h(t('操作日志')) ?>">
    <div class="toolbar-row">
        <p class="dim">
            <?= h(t('「连接」里的进入 / 离开世界来自中继的会话记录，清空日志不会删掉它们。')) ?>
        </p>

        <?php if (can_operate()): ?>
            <form method="post" action="index.php?action=events_clear" class="inline"
                  onsubmit="return confirm(<?= $confirm_js(
                      t('确定清空全部操作日志吗？') . "\n\n" . t('这会删掉所有历史记录，无法恢复。')
                  ) ?>);">
                <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                <button type="submit" class="danger small">
                    <?= ui_icon('trash') ?><span><?= h(t('清空日志')) ?></span>
                </button>
            </form>
        <?php endif; ?>
    </div>

    <?php
    $log_total = null;
    $log_bytes = null;

    if (is_array($log_info['data'] ?? null)) {
        $log_total = isset($log_info['data']['total'])
            ? (int) $log_info['data']['total']
            : null;
        $log_bytes = isset($log_info['data']['bytes'])
            ? (int) $log_info['data']['bytes']
            : null;
    }
    ?>

    <?php if (can_operate()): ?>
        <div class="panel-block form-card">
            <div class="panel-block-head">
                <div>
                    <h3><?= h(t('下载服务端日志')) ?></h3>
                    <p class="dim small"><?= h(t('中继把服务端日志保存在内存和磁盘上；下载得到的是原始服务端日志（不是这个页面上的操作日志），反馈问题时附上它最有用。')) ?></p>
                </div>
                <?= ui_icon('download') ?>
            </div>

            <div class="log-export">
                <form method="post" action="index.php?action=logs_download" class="inline">
                    <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                    <button type="submit" class="small">
                        <?= ui_icon('download') ?><span><?= h(t('下载服务端日志')) ?></span>
                    </button>
                </form>

                <form method="post" action="index.php?action=logs_clear" class="inline"
                      onsubmit="return confirm(<?= $confirm_js(
                          t('确定清空服务端日志吗？') . "\n\n" . t('这会把中继的日志文件和内存缓冲一起清空，无法恢复。')
                      ) ?>);">
                    <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                    <button type="submit" class="danger small">
                        <?= ui_icon('trash') ?><span><?= h(t('清空服务端日志')) ?></span>
                    </button>
                </form>

                <?php if ($log_total !== null && $log_bytes !== null): ?>
                    <span class="dim small"><?= h(sprintf(
                        t('中继日志当前：%d 行，%s'),
                        $log_total,
                        human_bytes($log_bytes)
                    )) ?></span>
                <?php endif; ?>
            </div>
        </div>
    <?php endif; ?>

    <form class="filter-bar panel-block form-card" method="get" action="index.php">
        <input type="hidden" name="action" value="events">

        <div class="panel-block-head">
            <div>
                <h3><?= h(t('筛选')) ?></h3>
            </div>
            <?= ui_icon('filter') ?>
        </div>

        <label>
            <?= h(t('分类')) ?>
            <select name="category">
                <option value=""<?= $filter_category === '' ? ' selected' : '' ?>><?= h(t('全部')) ?></option>
                <?php foreach ($event_categories as $slug => $label): ?>
                    <option value="<?= h($slug) ?>"<?= $filter_category === $slug ? ' selected' : '' ?>><?= h($label) ?></option>
                <?php endforeach; ?>
            </select>
        </label>

        <label>
            <?= h(t('结果')) ?>
            <select name="outcome">
                <option value=""<?= $filter_outcome === '' ? ' selected' : '' ?>><?= h(t('全部')) ?></option>
                <?php foreach ($event_outcomes as $slug => $label): ?>
                    <option value="<?= h($slug) ?>"<?= $filter_outcome === $slug ? ' selected' : '' ?>><?= h($label) ?></option>
                <?php endforeach; ?>
            </select>
        </label>

        <button type="submit" class="small">
            <?= ui_icon('filter') ?><span><?= h(t('筛选')) ?></span>
        </button>

        <?php if ($filter_active): ?>
            <a class="button small" href="index.php?action=events"><?= h(t('重置')) ?></a>
        <?php endif; ?>
    </form>
</section>

<section class="content-section" aria-label="<?= h($event_count_label) ?>">
    <?= ui_section_head($event_count_label) ?>

    <?php if ($events === []): ?>
        <?= ui_empty(t('还没有日志。'), '', 'events') ?>
    <?php else: ?>
        <div class="table-shell">
            <div class="table-scroll" tabindex="0" role="region" aria-label="<?= h($event_count_label) ?>">
                <table class="table events-table">
                    <caption class="sr-only"><?= h($event_count_label) ?></caption>
                    <thead>
                        <tr>
                            <th scope="col"><?= h(t('时间')) ?></th>
                            <th scope="col"><?= h(t('分类')) ?></th>
                            <th scope="col"><?= h(t('操作')) ?></th>
                            <th scope="col"><?= h(t('操作者')) ?></th>
                            <th scope="col"><?= h(t('房间')) ?></th>
                            <th scope="col"><?= h(t('会话')) ?></th>
                            <th scope="col"><?= h(t('来源 IP')) ?></th>
                            <th scope="col"><?= h(t('说明')) ?></th>
                        </tr>
                    </thead>
                    <tbody>
                    <?php foreach ($events as $event): ?>
                        <?php
                        // Unknown actions remain visible as their raw data code.
                        $action = (string) $event['action'];
                        $meta = panel_event_meta($action);
                        ?>
                        <tr>
                            <td class="mono"><?= h((string) $event['created_at']) ?></td>
                            <td><span class="cat <?= h($meta['category_class']) ?>"><?= h($meta['category_label']) ?></span></td>
                            <td><span class="pill <?= h($meta['tone']) ?>"><?= h($meta['label']) ?></span></td>
                            <td><?= h((string) ($event['actor'] ?: '-')) ?></td>
                            <td><?= h((string) ($event['room_id'] ?: '-')) ?></td>
                            <td class="mono"><?= h((string) ($event['session_id'] ?: '-')) ?></td>
                            <td class="mono"><?= h((string) ($event['source_ip'] ?: '-')) ?></td>
                            <td class="cell-detail"><?= h((string) ($event['detail'] ?: '-')) ?></td>
                        </tr>
                    <?php endforeach; ?>
                    </tbody>
                </table>
            </div>
        </div>
    <?php endif; ?>
</section>

<?php require __DIR__ . '/layout_footer.php';
