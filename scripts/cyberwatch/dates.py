"""Publish dates of cards."""

import datetime as dt

def publish_date(x):
    """The news publish date (the card's 'date' field), or None when it is missing or unreadable."""
    try:
        return dt.datetime.strptime((x.get("date") or "").strip(), "%d %b %Y").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None
