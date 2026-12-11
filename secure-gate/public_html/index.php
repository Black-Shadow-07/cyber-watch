<?php
declare(strict_types=1);

// Front controller: EVERY page of the site comes through here, after the login check.
// The site files live OUTSIDE public_html (in private/site), so no file can be opened by its direct URL.
//
// Replace CPANEL_USER with the real hosting account folder name before uploading.

require '/home/CPANEL_USER/private/auth/guard.php';

send_security_headers();
require_login();

$root = realpath('/home/CPANEL_USER/private/site');
if ($root === false) {
    http_response_code(500);
    exit('Site folder missing');
}

$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$rel  = rawurldecode(ltrim($path, '/'));
if ($rel === '' || str_ends_with($rel, '/')) {
    $rel .= 'index.html';
}

$full = realpath($root . DIRECTORY_SEPARATOR . $rel);
// The resolved file must stay inside the site folder (blocks ../ tricks).
if ($full === false || !str_starts_with($full, $root . DIRECTORY_SEPARATOR) || !is_file($full)) {
    http_response_code(404);
    exit('Not found');
}

// Only plain static types are served. PHP and other server files are never sent.
$types = [
    'html' => 'text/html; charset=utf-8',
    'css'  => 'text/css; charset=utf-8',
    'js'   => 'application/javascript; charset=utf-8',
    'json' => 'application/json; charset=utf-8',
    'png'  => 'image/png',
    'jpg'  => 'image/jpeg',
    'jpeg' => 'image/jpeg',
    'svg'  => 'image/svg+xml',
    'ico'  => 'image/x-icon',
    'txt'  => 'text/plain; charset=utf-8',
];
$ext = strtolower(pathinfo($full, PATHINFO_EXTENSION));
if (!isset($types[$ext])) {
    http_response_code(403);
    exit('Forbidden');
}

header('Content-Type: ' . $types[$ext]);
readfile($full);
