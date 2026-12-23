// One rule for every search box on the public site: links, web addresses, markup, script
// links, SQL, template and shell syntax are not allowed. Used by the Daily / Weekly / Monthly
// filter (index.html) and by the Search page (search-page/app.js). Plain words, names,
// dates and numbers are fine. Nothing typed here is ever written into the page as HTML.
(function () {
  var PATTERNS = [
    /\b(https?|ftp):\/\/|\bwww\.|\b[a-z0-9-]+\.(com|net|org|info|xyz|top|tk|ru|link|click|online|site|ml|ga|cf)\b/i,
    /[<>]/,
    /javascript\s*:|data\s*:|vbscript\s*:/i,
    /\bon[a-z]+\s*=/i,
    /\b(or|and)\s+\S+\s*=\s*\S+/i,
    /\b\w+\s*=\s*\w+\b/,
    /\bunion\s+(all\s+)?select\b/i,
    /\b(drop|delete|insert|update|alter|exec|truncate)\s+(table|from|into|database|set)\b/i,
    /--|;|\/\*|\|\||&&/,
    /\{\{|\}\}|\$\{|\$\(|`/,
    /%3c|%3e|%27|\\x[0-9a-f]{2}|&#x?\d+;/i
  ];
  // The one message shown everywhere a link, code, script or attack syntax is typed.
  window.cwNotAllowedHtml = '<strong>&#9888; Not allowed.</strong> This looks like a link, web address, code, script or database command. ' +
    'It was not searched and nothing was run. Type plain words, names, dates or numbers only.';
  window.cwQueryBlocked = function (raw) {
    var s = String(raw == null ? '' : raw);
    return PATTERNS.some(function (re) { return re.test(s); });
  };
})();
