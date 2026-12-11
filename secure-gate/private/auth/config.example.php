<?php
// Copy this file to config.php on the server (same folder) and fill in the real values.
// config.php must NEVER be committed to git (see .gitignore).
return [
    'db_host' => 'localhost',
    'db_name' => 'CHANGE_ME',
    'db_user' => 'CHANGE_ME',
    'db_pass' => 'CHANGE_ME',
    'idle_timeout_seconds' => 1800, // 30 minutes of inactivity logs the user out
    'max_failed_logins'    => 5,    // per IP or per username, in the window below
    'lockout_minutes'      => 15,
];
