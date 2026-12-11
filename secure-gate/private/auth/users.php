<?php
declare(strict_types=1);

// User management. Only the master account can call these, from admin.php.
// There is no public sign-up anywhere in this system.
require_once __DIR__ . '/guard.php';

function create_user(string $username, string $email, string $password, bool $isMaster = false): int
{
    if (!preg_match('/^[a-zA-Z0-9_.]{3,64}$/', $username)) {
        throw new InvalidArgumentException('ইউজারনেম ৩-৬৪ অক্ষরের হতে হবে (অক্ষর, সংখ্যা, _ বা .)।');
    }
    if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
        throw new InvalidArgumentException('ইমেইল ঠিক নেই।');
    }
    if (strlen($password) < 12) {
        throw new InvalidArgumentException('পাসওয়ার্ড কমপক্ষে ১২ অক্ষরের হতে হবে।');
    }
    $st = db()->prepare(
        'INSERT INTO users (username, email, password_hash, is_master, is_active, created_at)
         VALUES (?, ?, ?, ?, 1, NOW())'
    );
    $st->execute([$username, $email, password_hash($password, PASSWORD_DEFAULT), $isMaster ? 1 : 0]);
    return (int)db()->lastInsertId();
}

function deactivate_user(int $userId, int $actingUserId): void
{
    if ($userId === $actingUserId) {
        throw new InvalidArgumentException('নিজের অ্যাকাউন্ট বন্ধ করা যাবে না।');
    }
    db()->prepare('UPDATE users SET is_active = 0 WHERE id = ? AND is_master = 0')->execute([$userId]);
}

function list_users(): array
{
    return db()->query(
        'SELECT id, username, email, is_master, is_active, last_login_at FROM users ORDER BY id'
    )->fetchAll();
}
