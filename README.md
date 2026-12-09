# Cyber Watch

Cyber attacks around the world, collected from news feeds about every 1 to 3 hours.
Site: https://black-shadow-07.github.io/cyber-watch/

## Run it on your own computer
Python 3.10 or newer, nothing to install:

    python run.py              collect news, update predictions, open the site
    python run.py --serve      only open the site
    python run.py --collect    only collect and update predictions
    python run.py --test       run the rule tests

On Windows you can double-click `run-cyber-watch.bat`. Step-by-step guide (Bangla): `LOCAL-RUN.txt`.

## Folders

    index.html                 page markup only
    assets/css/site.css        styles (palette as CSS variables)
    assets/js/                 site scripts, loaded in this order:
        rules.js               word lists, sectors and colours used by the site
        core.js                helpers, pager, dates, card layout
        views.js               Daily, Weekly, Monthly, Show all
        report.js              Weekly/Monthly summaries, Warnings
        dashboard.js           Dashboard, Bangladesh alert
        country-watch.js       Country Watch
        app.js                 page render and navigation
        predict.js             Predictive Analysis cards
        data.js                loading the data files
        bell.js                notification bell
        copy.js                select and copy menu
        main.js                start
    data/                      all data (written by the collector, read by the site)
        incidents.json         cards on the site (last 90 days)
        advisories.json        warnings from authorities (one year)
        status.json            last run, run times, feed counts
        state.json             collector memory (seen links, filter log); not loaded by the site
        predictions.json       written by scripts/predict.py
        archive/YYYY-MM.json   older cards by publish month; archive/index.json lists the months
    scripts/
        collect.py             entry point for one collection run
        predict.py             predictions
        cyberwatch/            collector modules: sources, classify, extract, merge, store, places, dates, collect
    tests/                     filter (402 labelled headlines), extraction and merge tests: python tests/run_all.py
    .github/workflows/collect.yml   scheduled run: tests, collect, predict, commit data/

## How a headline is handled
1. `classify.py` sorts it into incident, advisory (a warning from an authority) or not wanted.
2. `extract.py` reads victim country, attacker country, target, group and impact from the headline.
3. `merge.py` joins reports of the same story into one card and counts each link once.
4. `store.py` saves the data files and moves cards older than 90 days into the archive.

Change a rule, add the headline that showed the problem to `tests/filter_cases.json`, and run the tests.
