"""Predictive analysis for Cyber Watch.

Reads data.json, groups duplicate reports of the same event, measures recent
trends, and writes predictions.json. The site only reads that file.

Rules (see the project plan):
- No exact counts for future days. Only direction and a range.
- Every result states its data basis (window, number of events).
- If there is not enough history, the result says so instead of guessing.
- Country results use only the country the data gives; no blame.
"""
import json, re, sys, datetime as dt
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data.json'
OUT = ROOT / 'predictions.json'

MIN_MONTHS_FOR_TREND = 3       # below this, no trend is shown
MIN_EVENTS_FOR_TREND = 20     # fewer separate events than this: too few to show a trend
MIN_EVENTS_PER_MONTH = 15     # each of the last 6 months needs at least this many events
MIN_COVERAGE_RATIO = 0.3      # lowest month / highest month, last 6 months
COUNTRIES = {'overall': None, 'bangladesh': 'Bangladesh', 'india': 'India', 'myanmar': 'Myanmar'}

ATTACK_TYPES = [
    ('Ransomware', r'ransomware|ransom'),
    ('Data leak / breach', r'leak|breach|stolen|exposed|data theft|personal (?:data|information)'),
    ('DDoS', r'ddos|denial[- ]of[- ]service'),
    ('Defacement', r'defac'),
    ('Phishing / fake sites', r'phish|fake (?:site|website|login)'),
    ('Malware', r'malware|trojan|infostealer|spyware'),
    ('Espionage', r'espionage|spying|spy'),
]
SECTORS = [
    ('Government / military', r'government|ministry|military|army|navy|air force|defen[cs]e|police'),
    ('Banking / finance', r'bank|payment|fintech|card|financ'),
    ('Healthcare', r'hospital|health|medical|clinic|patient'),
    ('Retail / e-commerce', r'shop|retail|e-?commerce|store|customer'),
    ('Telecom', r'telecom|mobile operator|isp|sim'),
    ('Education', r'universit|school|student'),
]
DATA_TYPES = [
    ('Personal information', r'personal (?:data|information|details)|identity|addresses'),
    ('Payment / card data', r'card|payment|bank account'),
    ('Phone numbers', r'phone number|mobile number'),
    ('Medical records', r'medical|health record|patient'),
    ('Login credentials', r'password|credential|login'),
]

PRECAUTIONS = {
    'Ransomware': 'Keep offline backups and apply system updates on time.',
    'Data leak / breach': 'Use a unique password for each account and turn on two-step login.',
    'DDoS': 'Keep backup internet access and a plan for service outages.',
    'Defacement': 'Check website changes and restrict admin access.',
    'Phishing / fake sites': 'Do not share OTPs. Open official sites by typing the address yourself.',
    'Malware': 'Install updates and avoid unknown attachments and links.',
    'Espionage': 'Limit access to sensitive files and log every access.',
}

def pub_dt(i):
    """Publish date of the news (the site's 'date' field). Falls back to the found time."""
    d = (i.get('date') or '').strip()
    for fmt in ('%d %b %Y', '%Y-%m-%d'):
        try:
            return dt.datetime.strptime(d, fmt).replace(tzinfo=dt.timezone.utc)
        except ValueError:
            pass
    s = i.get('found_iso') or ''
    try:
        return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except ValueError:
        return None

def ym(i):
    d = pub_dt(i)
    return d.strftime('%Y-%m') if d else None

def classify(text, rules):
    t = text.lower()
    hits = [name for name, pat in rules if re.search(pat, t)]
    return hits or ['Other']

GENERIC = {
    'cyberattack', 'cyber', 'attack', 'attacks', 'hackers', 'hacked', 'hacker', 'breach', 'breaches',
    'government', 'after', 'amid', 'warns', 'warning', 'says', 'could', 'more', 'their', 'with',
    'from', 'that', 'over', 'into', 'about', 'data', 'systems', 'system', 'security', 'news',
    'suspected', 'investigates', 'confirms', 'report', 'reports', 'this', 'week', 'today',
}

def _tokens(i):
    return {w for w in re.findall(r'[a-z]{4,}', (i.get('title') or '').lower()) if w not in GENERIC}

def cluster(items):
    """Group reports of the same event.

    Two reports join the same event when they are within 7 days and their
    distinctive title words overlap strongly (Jaccard >= 0.5). Each event is
    compared with its first report only, so long chains cannot form.
    """
    groups = []
    for i in sorted(items, key=lambda x: x.get('found_iso') or ''):
        w = _tokens(i)
        placed = False
        if w:
            for g in groups:
                gw = g['tokens']
                if not gw or abs(_day(i) - _day(g['first'])) > 7:
                    continue
                if len(w & gw) / len(w | gw) >= 0.5:
                    g['items'].append(i); placed = True; break
        if not placed:
            groups.append({'first': i, 'tokens': w, 'items': [i]})
    return groups

def _day(i):
    d = pub_dt(i)
    return d.timestamp() / 86400 if d else 0

def months_range(items):
    months = sorted({ym(i) for i in items if ym(i)})
    return months

def section(items, label):
    """Events (not reports) per month, plus type and sector shares."""
    events = cluster(items)
    # one event = one row, dated by its first report
    per_month = Counter(ym(g['first']) for g in events if ym(g['first']))
    months = sorted(per_month)
    out = {'label': label, 'reports': len(items), 'events': len(events), 'months': months,
           'monthly_events': [per_month[m] for m in months], 'status': 'ok', 'trends': [], 'note': ''}
    if len(months) < MIN_MONTHS_FOR_TREND:
        out['status'] = 'not_enough_data'
        out['note'] = f'Only {len(months)} month(s) of data. A trend needs at least {MIN_MONTHS_FOR_TREND} months.'
        return out
    if len(events) < MIN_EVENTS_FOR_TREND:
        out['status'] = 'not_enough_data'
        out['note'] = f'Only {len(events)} separate events. A trend needs at least {MIN_EVENTS_FOR_TREND}.'
        return out
    # Coverage check: the news we collected must be spread evenly over the months used.
    # If one month has far more or far fewer events, a 'rise' would only reflect how much was collected.
    last6 = [per_month[m] for m in months[-6:]]
    if len(last6) < 6 or min(last6) < MIN_EVENTS_PER_MONTH or min(last6) / max(last6) < MIN_COVERAGE_RATIO:
        out['status'] = 'coverage_low'
        out['note'] = 'Collection is not even across the last 6 months yet, so no trend is shown.'
        return out
    recent = months[-3:]; before = months[-6:-3] if len(months) >= 6 else months[:-3]
    rc = sum(per_month[m] for m in recent)
    bc = sum(per_month[m] for m in before) or 1
    change = round((rc - bc) / bc * 100)
    out['trend_events'] = {'last_3_months': rc, 'previous_3_months': bc, 'change_pct': change}
    # attack type and sector shares for the last 3 months, compared with before
    def shares(evs, key):
        c = Counter()
        for g in evs:
            for t in classify(' '.join([g['first'].get('title') or '', g['first'].get('impact') or '']), key):
                c[t] += 1
        return c
    rec_ev = [g for g in events if ym(g['first']) in recent]
    bef_ev = [g for g in events if ym(g['first']) in before]
    for label2, rules in (('Attack type', ATTACK_TYPES), ('Sector', SECTORS), ('Data type', DATA_TYPES)):
        r = shares(rec_ev, rules); b = shares(bef_ev, rules)
        rows = []
        for name in set(r) | set(b):
            if name == 'Other':
                continue
            rn = r.get(name, 0); bn = b.get(name, 0)
            ch = round((rn - bn) / bn * 100) if bn else None
            direction = 'rising' if (ch is None and rn) or (ch is not None and ch >= 25) else ('falling' if ch is not None and ch <= -25 else 'steady')
            rows.append({'name': name, 'last_3_months': rn, 'previous_3_months': bn,
                         'change_pct': ch, 'direction': direction,
                         'precaution': PRECAUTIONS.get(name, '') if label2 == 'Attack type' else ''})
        rows.sort(key=lambda x: (-x['last_3_months'], x['name']))
        out['trends'].append({'group': label2, 'rows': rows[:8]})
    out['note'] = 'Based on past reported news only. This is a trend, not a certain forecast.'
    return out

def main():
    data = json.loads(DATA.read_text(encoding='utf-8'))
    items = list(data.get('incidents', []))
    for f in sorted((ROOT / 'archive').glob('*.json')):
        items += json.loads(f.read_text(encoding='utf-8')).get('incidents', [])
    result = {
        'generated_at': dt.datetime.now(dt.timezone(dt.timedelta(hours=6))).isoformat(timespec='seconds'),
        'data_window': None,
        'horizon': '3 months',
        'sections': {},
    }
    months = months_range(items)
    if months:
        result['data_window'] = {'from': months[0], 'to': months[-1], 'reports': len(items)}
    for key, country in COUNTRIES.items():
        sub = items if country is None else [i for i in items if (i.get('country') or '') == country]
        result['sections'][key] = section(sub, country or 'Overall')
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('wrote', OUT.name, {k: (v['status'], v['events']) for k, v in result['sections'].items()})

if __name__ == '__main__':
    sys.exit(main())
