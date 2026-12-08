<?php
/** Users: create accounts, reset passwords, enable/disable, kick. */

declare(strict_types=1);

$page_title = '账号';

$online = $stats['data']['online_accounts'] ?? [];
$account_count_label = sprintf(t('所有账号（%s）'), count($users));

// Encode the COMPLETE message as a JavaScript string, then escape it for the
// HTML attribute. Escaping only a username is not sufficient: quotes in a
// username would otherwise break out of the inline confirm() string.
$confirm_js = static fn(string $message): string => h((string) json_encode(
    $message,
    JSON_UNESCAPED_UNICODE | JSON_HEX_APOS | JSON_HEX_QUOT
));

require __DIR__ . '/layout_header.php';
?>

<?= ui_page_head(t('账号管理'), t('所有账号都能登录这个面板')) ?>

<section class="content-section" aria-label="<?= h(t('账号管理')) ?>">
    <p class="dim">
        <?= h(t('房主和玩家都必须有账号才能建房 / 进房。客户端')) ?><b><?= h(t('不提供注册功能')) ?></b><?= h(t('，所有账号都在这里创建和管理。密码使用 PBKDF2-SHA256（与中继完全相同的格式），这里创建的账号可以直接登录客户端。')) ?>
    </p>

    <div class="flash info">
        <b><?= h(t('几种操作的区别：')) ?></b>
        <br>· <b><?= h(t('禁用')) ?></b><?= h(t(' —— 对方无法再登录，并立即断开所有在线连接（账号保留，随时可恢复）')) ?>
        <br>· <b><?= h(t('删除')) ?></b><?= h(t(' —— 永久删除账号，立即断开连接，不可恢复（历史会话记录保留）')) ?>
        <br>· <b><?= h(t('踢下线')) ?></b><?= h(t(' —— 只是让 TA 重新登录，不影响账号状态')) ?>
        <br>· <b><?= h(t('重置密码')) ?></b><?= h(t(' —— 改密码并强制对方重新登录')) ?>
        <br>· <b><?= h(t('改名')) ?></b><?= h(t(' —— 用户名同时是')) ?><b><?= h(t('游戏内显示名和房间列表里的名字')) ?></b><?= h(t('。')) ?><b><?= h(t('立即生效，不会断开玩家连接')) ?></b><?= h(t('，管理员改名不限次数（玩家在客户端也能自助改名，但那边 30 天最多 3 次）')) ?>
        <br>· <b><?= h(t('设为管理员')) ?></b><?= h(t(' —— 可以登录这个面板（谨慎授予）')) ?>
    </div>

    <div class="flash info">
        <b><?= h(t('所有账号都能登录这个面板')) ?></b><?= h(t('，但只有')) ?><b><?= h(t('管理员')) ?></b><?= h(t('能改动任何东西。普通账号登录后是')) ?><b><?= h(t('只读')) ?></b><?= h(t('的：能看在线房间、在线玩家、账号列表和操作记录，但看不到任何按钮，直接构造请求也会被后端拒绝。')) ?>
    </div>
</section>

<section class="content-section" aria-labelledby="create-account-title">
    <div class="panel-block form-card">
        <div class="panel-block-head">
            <div>
                <h3 id="create-account-title"><?= h(t('新建账号')) ?></h3>
                <p class="dim small"><?= h(t('提示：密码框用明文显示，方便你把密码复制给朋友；创建后请让对方自行修改。')) ?></p>
            </div>
            <?= ui_icon('plus') ?>
        </div>

        <?php if (!can_operate()): ?>
            <div class="flash info">
                <?= h(t('只读模式：你可以查看账号列表，但只有管理员能新建账号。')) ?>
            </div>
        <?php else: ?>
            <form method="post" action="index.php?action=user_create" class="form-row">
                <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">

                <label>
                    <?= h(t('用户名')) ?>
                    <input type="text" name="username" required maxlength="32"
                           pattern="[^\s]+" title="<?= h(t('不能包含空格')) ?>">
                </label>

                <label>
                    <?= h(t('密码（至少 6 位）')) ?>
                    <input type="text" name="password" required minlength="6" maxlength="20"
                           pattern="[A-Za-z0-9]{6,20}"
                           title="<?= h(t('6-20 位，只能字母和数字')) ?>">
                </label>

                <div class="segmented" role="radiogroup" aria-label="<?= h(t('账号角色')) ?>">
                    <label class="segmented-option">
                        <input type="radio" name="role" value="player" checked>
                        <span class="segmented-label"><?= h(t('玩家（只读看板）')) ?></span>
                    </label>

                    <?php if (is_root()): ?>
                        <label class="segmented-option">
                            <input type="radio" name="role" value="admin">
                            <span class="segmented-label"><?= h(t('管理员（可踢人 / 改账号 / 看房间密码）')) ?></span>
                        </label>
                    <?php else: ?>
                        <label class="segmented-option locked" title="<?= h(t('只有根管理员能创建管理员账号')) ?>">
                            <input type="radio" name="role" value="admin" disabled>
                            <span class="segmented-label"><?= h(t('管理员 🔒 只有根管理员能创建')) ?></span>
                        </label>
                    <?php endif; ?>
                </div>

                <button type="submit" class="primary">
                    <?= ui_icon('plus') ?><span><?= h(t('创建账号')) ?></span>
                </button>
            </form>

            <p class="dim small">
                <b><?= h(t('根管理员')) ?></b><?= h(t('不在这里创建 —— 一个服务器只有一个，它是中继首次启动时用')) ?> <code>MCLINK_BOOTSTRAP_ADMIN</code> <?= h(t('建立的那个账号，不能另设、不能转让。')) ?>
                <?php if (is_root()): ?>
                    <br><?= h(t('你自己这个根管理员账号要改名字 / 改密码，去')) ?>
                    <a href="index.php?action=account"><?= h(t('「我的账号」')) ?></a><?= h(t('改（改名和改密码对管理员不限制次数）。')) ?>
                <?php else: ?>
                    <br><?= h(t('你（管理员）只能创建')) ?><b><?= h(t('玩家')) ?></b><?= h(t('账号；要开管理员账号请找根管理员。')) ?>
                <?php endif; ?>
            </p>
        <?php endif; ?>
    </div>
</section>

<section class="content-section" aria-label="<?= h($account_count_label) ?>">
    <?= ui_section_head($account_count_label) ?>

    <?php if ($users === []): ?>
        <?= ui_empty(t('暂无记录。'), '', 'users') ?>
    <?php else: ?>
        <div class="table-shell">
            <div class="table-scroll" tabindex="0" role="region" aria-label="<?= h($account_count_label) ?>">
                <table class="table users-table">
                    <caption class="sr-only"><?= h($account_count_label) ?></caption>
                    <thead>
                        <tr>
                            <th scope="col"><?= h(t('用户名')) ?></th>
                            <th scope="col"><?= h(t('角色')) ?></th>
                            <th scope="col"><?= h(t('账号状态')) ?></th>
                            <th scope="col"><?= h(t('登录次数')) ?></th>
                            <th scope="col"><?= h(t('最近登录')) ?></th>
                            <th scope="col"><?= h(t('创建时间')) ?></th>
                            <th scope="col"><?= h(t('操作')) ?></th>
                        </tr>
                    </thead>
                    <tbody>
                    <?php foreach ($users as $user): ?>
                        <?php
                        $name = (string) $user['username'];
                        $isOnline = in_array($name, $online, true);
                        $isDisabled = (int) $user['is_disabled'] === 1;
                        $rowRole = normalize_role($user['role'] ?? null, $user['is_admin'] ?? 0);
                        $mayEdit = can_act_on($rowRole);
                        $isMe = $name === (current_user()['username'] ?? '');

                        $kick_confirm = sprintf(t('断开 %s 的所有连接？'), $name);
                        $toggle_confirm = sprintf(
                            t('%s %s ？'),
                            $isDisabled ? t('启用') : t('禁用'),
                            $name
                        ) . ($isDisabled ? '' : "\n\n" . t('会立即断开该账号的所有在线连接。'));
                        $delete_confirm = t('[!] 永久删除账号 ') . $name . t(' ？')
                            . "\n\n" . t('会立即断开该账号的所有连接，且无法恢复。')
                            . "\n" . t('（历史会话记录会保留）');
                        $role_confirm = sprintf(
                            t('把 %s %s？'),
                            $name,
                            $rowRole === ROLE_ADMIN ? t('降级为玩家') : t('提升为管理员')
                        ) . ($rowRole === ROLE_ADMIN
                            ? "\n\n" . t('降级后该账号的所有登录会立即失效，需要重新登录。')
                            : '');
                        $password_confirm = sprintf(
                            t('重置 %s 的密码？该账号当前登录状态会立即失效。'),
                            $name
                        );
                        $rename_confirm = sprintf(t('把 %s 改名？'), $name)
                            . "\n\n" . t('立即生效，不会断开该玩家的连接。');
                        ?>
                        <tr class="<?= $isDisabled ? 'row-disabled' : '' ?>">
                            <td data-label="<?= h(t('用户名')) ?>">
                                <strong><?= h($name) ?></strong>
                                <?php if ($isMe): ?>
                                    <span class="dim small"><?= h(t('（我）')) ?></span>
                                <?php endif; ?>
                            </td>
                            <td data-label="<?= h(t('角色')) ?>"><?= role_badge($rowRole) ?></td>
                            <td class="account-status" data-label="<?= h(t('账号状态')) ?>">
                                <?= $isDisabled
                                    ? '<span class="pill bad">' . h(t('已禁用')) . '</span>'
                                    : '<span class="pill ok">' . h(t('正常')) . '</span>' ?>
                                <span class="account-presence <?= $isOnline ? 'online' : 'offline' ?>">
                                    <span class="dot <?= $isOnline ? 'ok' : '' ?>"></span><?= h($isOnline ? t('在线') : t('离线')) ?>
                                </span>
                            </td>
                            <td class="numeric" data-label="<?= h(t('登录次数')) ?>"><?= (int) $user['login_count'] ?></td>
                            <td class="activity" data-label="<?= h(t('最近登录')) ?>">
                                <time class="datetime"><?= h((string) ($user['last_login_at'] ?: '-')) ?></time>
                                <span class="ip mono"><?= h((string) ($user['last_login_ip'] ?: '-')) ?></span>
                            </td>
                            <td data-label="<?= h(t('创建时间')) ?>"><time class="datetime"><?= h((string) $user['created_at']) ?></time></td>
                            <td class="actions" data-label="<?= h(t('操作')) ?>">
                                <?php if (!can_operate()): ?>
                                    <span class="dim small"><?= h(t('只读模式，无可执行操作')) ?></span>
                                <?php elseif (!$mayEdit): ?>
                                    <?php if ($isMe): ?>
                                        <a class="button small" href="index.php?action=account">
                                            <?= ui_icon('account') ?><span><?= h(t('去「我的账号」修改')) ?></span>
                                        </a>
                                    <?php else: ?>
                                        <span class="dim small">
                                            <?= h(t('根管理员账号不能由别人修改')) ?><br>
                                            <?= h(t('（本人可以在「我的账号」里改；忘记密码时用服务器上的 SSH 命令重置）')) ?>
                                        </span>
                                    <?php endif; ?>
                                <?php else: ?>
                                    <div class="action-row">
                                        <?php if ($isOnline): ?>
                                            <form method="post" action="index.php?action=user_kick" class="inline"
                                                  onsubmit="return confirm(<?= $confirm_js($kick_confirm) ?>);">
                                                <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                                                <input type="hidden" name="username" value="<?= h($name) ?>">
                                                <button type="submit" class="small"><?= h(t('踢下线')) ?></button>
                                            </form>
                                        <?php endif; ?>

                                        <form method="post" action="index.php?action=user_toggle" class="inline"
                                              onsubmit="return confirm(<?= $confirm_js($toggle_confirm) ?>);">
                                            <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                                            <input type="hidden" name="username" value="<?= h($name) ?>">
                                            <input type="hidden" name="disabled" value="<?= $isDisabled ? '0' : '1' ?>">
                                            <button type="submit" class="small <?= $isDisabled ? '' : 'danger' ?>">
                                                <?= h($isDisabled ? t('启用') : t('禁用')) ?>
                                            </button>
                                        </form>

                                        <?php if (!$isMe): ?>
                                            <form method="post" action="index.php?action=user_delete" class="inline"
                                                  onsubmit="return confirm(<?= $confirm_js($delete_confirm) ?>);">
                                                <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                                                <input type="hidden" name="username" value="<?= h($name) ?>">
                                                <button type="submit" class="small danger"><?= h(t('删除')) ?></button>
                                            </form>
                                        <?php endif; ?>

                                        <?php if (is_root() && !$isMe): ?>
                                            <form method="post" action="index.php?action=user_role" class="inline"
                                                  onsubmit="return confirm(<?= $confirm_js($role_confirm) ?>);">
                                                <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                                                <input type="hidden" name="username" value="<?= h($name) ?>">
                                                <input type="hidden" name="role"
                                                       value="<?= $rowRole === ROLE_ADMIN ? ROLE_PLAYER : ROLE_ADMIN ?>">
                                                <button type="submit" class="small">
                                                    <?= h($rowRole === ROLE_ADMIN ? t('降为玩家') : t('提升为管理员')) ?>
                                                </button>
                                            </form>
                                        <?php endif; ?>
                                    </div>

                                    <div class="action-row">
                                        <form method="post" action="index.php?action=user_password" class="inline">
                                            <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                                            <input type="hidden" name="username" value="<?= h($name) ?>">
                                            <input type="text" name="password" placeholder="<?= h(t('新密码（6-20 位字母数字）')) ?>" required
                                                   minlength="6" maxlength="20" class="field"
                                                   pattern="[A-Za-z0-9]{6,20}"
                                                   title="<?= h(t('6-20 位，只能字母和数字')) ?>">
                                            <button type="submit" class="small"
                                                    onclick="return confirm(<?= $confirm_js($password_confirm) ?>);">
                                                <?= h(t('重置密码')) ?>
                                            </button>
                                        </form>

                                        <form method="post" action="index.php?action=user_rename" class="inline">
                                            <input type="hidden" name="csrf" value="<?= h(csrf_token()) ?>">
                                            <input type="hidden" name="username" value="<?= h($name) ?>">
                                            <input type="text" name="new_username" placeholder="<?= h(t('新用户名')) ?>"
                                                   required minlength="2" maxlength="32" class="field"
                                                   pattern="[^\s]+" title="<?= h(t('不能包含空格')) ?>">
                                            <button type="submit" class="small"
                                                    onclick="return confirm(<?= $confirm_js($rename_confirm) ?>);">
                                                <?= h(t('改名')) ?>
                                            </button>
                                        </form>
                                    </div>
                                <?php endif; ?>
                            </td>
                        </tr>
                    <?php endforeach; ?>
                    </tbody>
                </table>
            </div>
        </div>
    <?php endif; ?>
</section>

<?php require __DIR__ . '/layout_footer.php';
