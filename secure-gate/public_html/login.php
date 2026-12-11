<?php
declare(strict_types=1);

require '/home/CPANEL_USER/private/auth/login_handler.php';

send_security_headers();
start_secure_session();

$error = '';
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    csrf_check();
    $username = trim((string)($_POST['username'] ?? ''));
    $password = (string)($_POST['password'] ?? '');
    $recovery = trim((string)($_POST['recovery'] ?? ''));

    $userId = null;
    if ($password !== '') {
        $userId = attempt_password_login($username, $password);
    } elseif ($recovery !== '') {
        $userId = attempt_recovery_login($username, $recovery);
    }

    if ($userId !== null) {
        login_user($userId);
        header('Location: /');
        exit;
    }
    // One general message for every failure, so an attacker cannot tell which part was wrong.
    $error = 'লগইন তথ্য ঠিক নেই, অথবা অনেকবার চেষ্টা হয়েছে। একটু পরে আবার চেষ্টা করুন।';
}
?>
<!doctype html>
<html lang="bn">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>লগইন</title>
  <style>
    body{font-family:"Noto Sans Bengali",system-ui,sans-serif;background:#eef3fa;display:flex;min-height:100vh;align-items:center;justify-content:center;margin:0}
    form{background:#fff;padding:28px;border-radius:12px;box-shadow:0 6px 24px rgba(0,0,0,.12);width:min(360px,92vw)}
    label{display:block;margin-top:12px;font-size:14px}
    input{width:100%;padding:10px;margin-top:4px;box-sizing:border-box;border:1px solid #b9c6d8;border-radius:8px}
    button{margin-top:18px;width:100%;padding:11px;border:0;border-radius:8px;background:#1b2a41;color:#fff;font-size:15px;cursor:pointer}
    .err{color:#b00020;font-size:14px;margin-top:12px}
    .hint{color:#555;font-size:12px;margin-top:14px}
  </style>
</head>
<body>
  <form method="post" action="/login.php" autocomplete="off">
    <h2 style="margin:0 0 4px">সাইবার ওয়াচ</h2>
    <input type="hidden" name="csrf" value="<?= e(csrf_token()) ?>">
    <label>ইউজারনেম
      <input name="username" required maxlength="64">
    </label>
    <label>পাসওয়ার্ড
      <input name="password" type="password" maxlength="200">
    </label>
    <label>অথবা রিকভারি কোড
      <input name="recovery" maxlength="30" placeholder="XXXX-XXXX-XXXX">
    </label>
    <?php if ($error !== ''): ?>
      <div class="err"><?= e($error) ?></div>
    <?php endif; ?>
    <button type="submit">লগইন</button>
    <div class="hint">রিকভারি কোড শুধু একবার ব্যবহার করা যায়।</div>
  </form>
</body>
</html>
