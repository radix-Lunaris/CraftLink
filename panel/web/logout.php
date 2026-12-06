<?php
/**
 * Logout shortcut.
 *
 * The header posts to index.php?action=logout (which is CSRF protected).
 * This file exists so a plain link/GET keeps working too -- it only destroys
 * the local session, it does not change any server state.
 */

declare(strict_types=1);

require_once __DIR__ . '/../lib/common.php';

// Keep the legacy GET shortcut, but clear both sides of the session with the
// same cookie attributes (Path/SameSite/Secure/HttpOnly) as the POST logout.
destroy_session();

redirect('index.php?action=login');
