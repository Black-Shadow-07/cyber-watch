# Cyber Watch

Automated report on new cyber attacks around the world, with a dashboard and a predictive-analysis page.

- `scripts/collect.py` reads free cyber-news RSS feeds and Google News searches (English), keeps headlines that name an attack, merges reports of the same story into one card, and writes `data.json` (last 90 days) and `archive/YYYY-MM.json` (older news, by publish month).
- `scripts/predict.py` reads `data.json` and `archive/` and writes `predictions.json` (trend and shares; no exact future counts).
- `.github/workflows/collect.yml` runs both about every hour (GitHub may start a run a few minutes late). Run it by hand with a longer window (for example `20d`) to fill in older news.
- `index.html` is the whole site; it reads `data.json`, `archive/` and `predictions.json`.

To add a news source, add its RSS URL to `FEEDS` in `scripts/collect.py`. `data.json` also keeps `feed_stats` (items read, kept and any error per feed) from the last run.

To run the site on your own PC, see `LOCAL-RUN.txt`.
