<?php
declare(strict_types=1);

// Run ONCE on the server, from the hosting terminal (SSH) or cPanel Terminal:
//   php /home/CPANEL_USER/private/cli/create_master.php
// It creates the master account and prints 10 recovery codes. The codes are shown only once.
// It refuses to run if a master account already exists.

if (PHP_SAPI !== 'cli') {
    http_response_code(404);
    exit;
}

require __DIR__ . '/../auth/login_handler.php';

$existing = (int)db()->query('SELECT COUNT(*) FROM users WHERE is_master = 1')->fetchColumn();
if ($existing > 0) {
    fwrite(STDERR, "মাস্টার অ্যাকাউন্ট আগে থেকেই আছে। এই স্ক্রিপ্ট আবার চালানো হবে না।\n");
    exit(1);
}

function ask(string $label, bool $hidden = false): string
{
    echo $label;
    if ($hidden && stripos(PHP_OS, 'WIN') !== 0) {
        shell_exec('stty -echo');
    }
    $value = trim((string)fgets(STDIN));
    if ($hidden) {
        if (stripos(PHP_OS, 'WIN') !== 0) {
            shell_exec('stty echo');
        }
        echo "\n";
    }
    return $value;
}

$username = ask('মাস্টার ইউজারনেম: ');
$email    = ask('মাস্টার ইমেইল: ');
$password = ask('মাস্টার পাসওয়ার্ড (কমপক্ষে ১২ অক্ষর): ', true);
$confirm  = ask('পাসওয়ার্ড আবার লিখুন: ', true);

if ($password !== $confirm) {
    fwrite(STDERR, "পাসওয়ার্ড মেলেনি।\n");
    exit(1);
}

try {
    $userId = create_user($username, $email, $password, true);
} catch (InvalidArgumentException $e) {
    fwrite(STDERR, $e->getMessage() . "\n");
    exit(1);
}

$codes = generate_recovery_codes($userId);

echo "\nমাস্টার অ্যাকাউন্ট তৈরি হয়েছে।\n";
echo "নিচের রিকভারি কোডগুলো এখনই লিখে নিন বা পাসওয়ার্ড ম্যানেজারে রাখুন। এগুলো আর দেখানো হবে না।\n\n";
foreach ($codes as $i => $code) {
    printf("%2d. %s\n", $i + 1, $code);
}
echo "\n";
