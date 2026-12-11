<?php
declare(strict_types=1);

// Session, login check, CSRF and output helpers. Included by every protected page.
require_once __DIR__ . '/db.php';

function start_secure_session(): void
{
    if (session_status() === PHP_SESSION_ACTIVE) {
        return;
    }
    ini_set('session.use_strict_mode', '1');
    session_set_cookie_params([
        'lifetime' => 0,
        'path'     => '/',
        'secure'   => true,      // HTTPS only
        'httponly' => true,      // not readable from JavaScript
        'samesite' => 'Strict',
    ]);
    session_start();
}

function send_security_headers(): void
{
    header('X-Frame-Options: DENY');
    header('X-Content-Type-Options: nosniff');
    header('Referrer-Policy: same-origin');
    header('Cache-Control: no-store');
    header('X-Robots-Tag: noindex, nofollow');
    header("Content-Security-Policy: default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'");
}

function current_user(): ?array
{
    start_secure_session();
    $uid = $_SESSION['uid'] ?? null;
    if (!$uid) {
        return null;
    }
    $idle = app_config()['idle_timeout_seconds'];
    if (time() - (int)($_SESSION['last'] ?? 0) > $idle) {
        logout_user();
        return null;
    }
    // Re-check the database on every request, so a disabled user is kicked out at once.
    $st = db()->prepare('SELECT id, username, is_master, is_active FROM users WHERE id = ?');
    $st->execute([$uid]);
    $user = $st->fetch();
    if (!$user || !$user['is_active']) {
        logout_user();
        return null;
    }
    $_SESSION['last'] = time();
    return $user;
}

function require_login(): array
{
    $user = current_user();
    if ($user === null) {
        header('Location: /login.php');
        exit;
    }
    return $user;
}

function require_master(): array
{
    $user = require_login();
    if (!(int)$user['is_master']) {
        http_response_code(403);
        exit('Forbidden');
    }
    return $user;
}

function login_user(int $userId): void
{
    start_secure_session();
    session_regenerate_id(true); // new session id after login (prevents session fixation)
    $_SESSION['uid'] = $userId;
    $_SESSION['last'] = time();
    db()->prepare('UPDATE users SET last_login_at = NOW() WHERE id = ?')->execute([$userId]);
}

function logout_user(): void
{
    start_secure_session();
    $_SESSION = [];
    $p = session_get_cookie_params();
    setcookie(session_name(), '', time() - 42000, $p['path'], $p['domain'], $p['secure'], $p['httponly']);
    session_destroy();
}

function csrf_token(): string
{
    start_secure_session();
    if (empty($_SESSION['csrf'])) {
        $_SESSION['csrf'] = bin2hex(random_bytes(32));
    }
    return $_SESSION['csrf'];
}

function csrf_check(): void
{
    start_secure_session();
    $sent = $_POST['csrf'] ?? '';
    if ($sent === '' || !hash_equals($_SESSION['csrf'] ?? '', $sent)) {
        http_response_code(400);
        exit('Bad request');
    }
}

function e(string $text): string
{
    return htmlspecialchars($text, ENT_QUOTES, 'UTF-8');
}
