<?php
declare(strict_types=1);

// Password login, recovery-code login and the failed-attempt lockout.
require_once __DIR__ . '/guard.php';

function client_ip(): string
{
    // REMOTE_ADDR only. X-Forwarded-For can be faked by the visitor, so it is not trusted.
    return $_SERVER['REMOTE_ADDR'] ?? '0.0.0.0';
}

function is_locked_out(string $ip, string $username): bool
{
    $cfg = app_config();
    $sql = 'SELECT COUNT(*) FROM login_attempts
            WHERE success = 0
              AND attempted_at > (NOW() - INTERVAL ? MINUTE)
              AND (ip = ? OR username = ?)';
    $st = db()->prepare($sql);
    $st->execute([$cfg['lockout_minutes'], $ip, $username]);
    return (int)$st->fetchColumn() >= $cfg['max_failed_logins'];
}

function record_attempt(string $ip, string $username, bool $ok): void
{
    db()->prepare('INSERT INTO login_attempts (ip, username, attempted_at, success) VALUES (?, ?, NOW(), ?)')
        ->execute([$ip, $username, $ok ? 1 : 0]);
}

function attempt_password_login(string $username, string $password): ?int
{
    $ip = client_ip();
    if (is_locked_out($ip, $username)) {
        return null;
    }
    $st = db()->prepare('SELECT id, password_hash, is_active FROM users WHERE username = ?');
    $st->execute([$username]);
    $user = $st->fetch();
    $ok = $user && (int)$user['is_active'] === 1 && password_verify($password, $user['password_hash']);
    record_attempt($ip, $username, $ok);
    return $ok ? (int)$user['id'] : null;
}

function normalise_code(string $code): string
{
    return strtoupper(preg_replace('/[^A-Za-z0-9]/', '', $code));
}

function attempt_recovery_login(string $username, string $code): ?int
{
    $ip = client_ip();
    if (is_locked_out($ip, $username)) {
        return null;
    }
    $st = db()->prepare('SELECT id, is_active FROM users WHERE username = ?');
    $st->execute([$username]);
    $user = $st->fetch();
    $matchId = null;
    if ($user && (int)$user['is_active'] === 1) {
        $codes = db()->prepare('SELECT id, code_hash FROM recovery_codes WHERE user_id = ? AND used_at IS NULL');
        $codes->execute([$user['id']]);
        $plain = normalise_code($code);
        foreach ($codes->fetchAll() as $row) {
            if (password_verify($plain, $row['code_hash'])) {
                // Each recovery code works once.
                db()->prepare('UPDATE recovery_codes SET used_at = NOW() WHERE id = ?')->execute([$row['id']]);
                $matchId = (int)$user['id'];
                break;
            }
        }
    }
    record_attempt($ip, $username, $matchId !== null);
    return $matchId;
}

// Makes 10 one-time codes for a user. Old unused codes are cancelled.
// Returns the plain codes ONCE, so the caller must show them and never store them.
function generate_recovery_codes(int $userId): array
{
    $alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; // no 0, O, 1, I to avoid confusion
    db()->prepare('UPDATE recovery_codes SET used_at = NOW() WHERE user_id = ? AND used_at IS NULL')
        ->execute([$userId]);
    $codes = [];
    $ins = db()->prepare('INSERT INTO recovery_codes (user_id, code_hash, created_at) VALUES (?, ?, NOW())');
    for ($i = 0; $i < 10; $i++) {
        $raw = '';
        for ($j = 0; $j < 12; $j++) {
            $raw .= $alphabet[random_int(0, strlen($alphabet) - 1)];
        }
        $display = implode('-', str_split($raw, 4)); // XXXX-XXXX-XXXX
        $ins->execute([$userId, password_hash(normalise_code($display), PASSWORD_DEFAULT)]);
        $codes[] = $display;
    }
    return $codes;
}
