// Start: load the data, then draw the page.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

load()
  .then(() => render())
  .catch(() => { document.getElementById('status').textContent = 'Could not load the news data'; });
