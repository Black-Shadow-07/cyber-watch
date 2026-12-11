<?php
declare(strict_types=1);

// Master-only page: create and disable accounts. Other users get 403.
require '/home/CPANEL_USER/private/auth/users.php';

send_security_headers();
$me = require_master();
$message = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    csrf_check();
    try {
        $action = $_POST['action'] ?? '';
        if ($action === 'create') {
            create_user(
                trim((string)($_POST['username'] ?? '')),
                trim((string)($_POST['email'] ?? '')),
                (string)($_POST['password'] ?? '')
            );
            $message = 'অ্যাকাউন্ট তৈরি হয়েছে।';
        } elseif ($action === 'deactivate') {
            deactivate_user((int)($_POST['user_id'] ?? 0), (int)$me['id']);
            $message = 'অ্যাকাউন্ট বন্ধ করা হয়েছে।';
        }
    } catch (Throwable $e) {
        // Duplicate username and validation errors come here. Show the message, never the stack trace.
        $message = $e instanceof InvalidArgumentException ? $e->getMessage() : 'কাজটি করা যায়নি।';
    }
}

$users = list_users();
?>
<!doctype html>
<html lang="bn">
<head>
  <meta charset="utf-8">
  <meta name="robots" content="noindex, nofollow">
  <title>অ্যাকাউন্ট ব্যবস্থাপনা</title>
  <style>
    body{font-family:"Noto Sans Bengali",system-ui,sans-serif;margin:24px;color:#1b2a41}
    table{border-collapse:collapse;width:100%;margin-top:12px}
    th,td{border:1px solid #d5dde8;padding:8px;text-align:left;font-size:14px}
    .box{background:#f3f6fb;padding:14px;border-radius:10px;margin-top:16px}
    input{padding:7px;margin:4px 6px 4px 0;border:1px solid #b9c6d8;border-radius:6px}
    button{padding:7px 12px;border:0;border-radius:6px;background:#1b2a41;color:#fff;cursor:pointer}
    .msg{margin-top:12px;font-weight:600}
  </style>
</head>
<body>
  <h2>অ্যাকাউন্ট ব্যবস্থাপনা</h2>
  <div><a href="/">ড্যাশবোর্ডে ফিরুন</a> · <form method="post" action="/logout.php" style="display:inline">
    <input type="hidden" name="csrf" value="<?= e(csrf_token()) ?>"><button>লগআউট</button></form></div>

  <?php if ($message !== ''): ?><div class="msg"><?= e($message) ?></div><?php endif; ?>

  <div class="box">
    <strong>নতুন অ্যাকাউন্ট</strong>
    <form method="post" action="/admin.php">
      <input type="hidden" name="csrf" value="<?= e(csrf_token()) ?>">
      <input type="hidden" name="action" value="create">
      <input name="username" placeholder="ইউজারনেম" required maxlength="64">
      <input name="email" type="email" placeholder="ইমেইল" required maxlength="190">
      <input name="password" type="password" placeholder="পাসওয়ার্ড (১২+ অক্ষর)" required minlength="12">
      <button>তৈরি করুন</button>
    </form>
  </div>

  <table>
    <tr><th>ID</th><th>ইউজারনেম</th><th>ইমেইল</th><th>ধরন</th><th>অবস্থা</th><th>শেষ লগইন</th><th></th></tr>
    <?php foreach ($users as $u): ?>
      <tr>
        <td><?= (int)$u['id'] ?></td>
        <td><?= e($u['username']) ?></td>
        <td><?= e($u['email']) ?></td>
        <td><?= (int)$u['is_master'] ? 'মাস্টার' : 'ইউজার' ?></td>
        <td><?= (int)$u['is_active'] ? 'সক্রিয়' : 'বন্ধ' ?></td>
        <td><?= e((string)$u['last_login_at']) ?></td>
        <td>
          <?php if (!(int)$u['is_master'] && (int)$u['is_active']): ?>
            <form method="post" action="/admin.php">
              <input type="hidden" name="csrf" value="<?= e(csrf_token()) ?>">
              <input type="hidden" name="action" value="deactivate">
              <input type="hidden" name="user_id" value="<?= (int)$u['id'] ?>">
              <button>বন্ধ করুন</button>
            </form>
          <?php endif; ?>
        </td>
      </tr>
    <?php endforeach; ?>
  </table>
</body>
</html>
