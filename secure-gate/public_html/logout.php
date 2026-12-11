<?php
declare(strict_types=1);

require '/home/CPANEL_USER/private/auth/guard.php';

send_security_headers();
start_secure_session();
csrf_check();      // logout must be a POST form, so other sites cannot log the user out
logout_user();
header('Location: /login.php');
exit;
