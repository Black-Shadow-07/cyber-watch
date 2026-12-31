// A red line at the top when the page can get no news: the login has ended, or the server does not answer.
// Without it the page would go on showing old news, and no alarm would ring. Used by the site and by the Live Monitor.
const CONN_TEXT = {
  login: 'Your login has ended. No new news and no alarms until you log in again. <a href="/login" style="color:#fff;text-decoration:underline">Log in</a>',
  offline: 'No answer from the server. These are the last news; no new alarms. Trying again by itself.'
};
// problem: 'login', 'offline' or '' (all is well)
function showConnection(problem){
  let bar = document.getElementById('connBar');
  if (!problem) { if (bar) bar.remove(); return; }
  if (!bar) {
    bar = document.createElement('div');
    bar.id = 'connBar';
    bar.setAttribute('role', 'alert');
    bar.style.cssText = 'position:sticky;top:0;z-index:950;background:#b3263e;color:#fff;font-weight:700;font-size:16px;line-height:1.5;padding:10px 16px;text-align:center';
    document.body.prepend(bar);
  }
  if (bar.dataset.problem !== problem) { bar.dataset.problem = problem; bar.innerHTML = CONN_TEXT[problem]; }
}
// The local server answers with its login page when the login has ended.
const loginEnded = response => response.redirected && new URL(response.url).pathname === '/login';
