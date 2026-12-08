// Google Apps Script for the "Last update" time shared by every visitor.
// Deploy: script.google.com -> New project -> paste this -> Deploy -> New deployment
// -> Web app -> Execute as: Me, Who has access: Anyone -> Deploy. Copy the web app URL
// into LIVE_API in index.html.

const KEY = 'lastLive';

function doGet(e) {
  const props = PropertiesService.getScriptProperties();
  const now = Date.now();
  const stored = Number(props.getProperty(KEY)) || 0;
  const set = Number(e.parameter.set) || 0;
  // Only accept a newer time, and never one far in the future.
  if (set > stored && set <= now + 60000) {
    props.setProperty(KEY, String(set));
    return json({ last_live: set });
  }
  return json({ last_live: stored });
}

function json(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}
