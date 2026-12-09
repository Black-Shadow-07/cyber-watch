# Cyber Watch

Automated daily report on new cyber incidents affecting government and military targets.

- `scripts/collect.py` reads free cyber-news RSS feeds, keeps items matching `scripts/keywords.json`, and adds new ones to `data.json`.
- `.github/workflows/collect.yml` runs the collector at 08:00, 13:00 and 22:00 Asia/Dhaka.
- `index.html` shows the report from `data.json`. Use the Update button to reload it.

To change keywords, edit `scripts/keywords.json`. To add a news source, add its RSS URL to `FEEDS` in `scripts/collect.py`.

To run the site on your own PC, see `LOCAL-RUN.txt`.
