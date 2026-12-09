"""Predictive analysis for Cyber Watch.

Reads data/incidents.json and data/archive/, counts one card as one event (the collector already
merges reports of the same story), measures recent trends, and writes data/predictions.json.
The site only reads that file.

Rules (see the project plan):
- No exact counts for future days. Only direction and a range.
- Every result states its data basis (window, number of events).
- If there is not enough history, the result says so instead of guessing.
- Country results use only the country the data gives; no blame.
"""
import json, re, sys, datetime as dt
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cyberwatch.store import INCIDENTS, PREDICTIONS as OUT, load_archive, load_json, load_store, write_json  # noqa: E402

MIN_MONTHS_FOR_TREND = 3       # below this, no trend is shown
MIN_EVENTS_FOR_TREND = 20     # fewer separate events than this: too few to show a trend
MIN_EVENTS_PER_MONTH = 15     # each of the last 6 months needs at least this many events
MIN_COVERAGE_RATIO = 0.3      # lowest month / highest month, last 6 months
COUNTRIES = {'overall': None, 'bangladesh': 'Bangladesh', 'india': 'India', 'myanmar': 'Myanmar'}

ATTACK_TYPES = [
    ('Ransomware', r'ransomware|ransom|extortion'),
    ('Data leak / breach', r'leak|breach|stolen|exposed|data theft|personal (?:data|information)|records'),
    ('DDoS', r'ddos|denial[- ]of[- ]service|flood'),
    ('Defacement', r'defac|website (?:hacked|altered)|hacked (?:website|site)'),
    ('Phishing / fake sites', r'phish|fake (?:site|website|login|government)|spoof|impersonat|smishing'),
    ('Malware', r'malware|trojan|infostealer|spyware|backdoor'),
    ('Espionage', r'espionage|spying|spy\b|surveillance'),
    ('State-linked (claimed)', r'state[- ]linked|state[- ]sponsored|linked to (?:a )?(?:state|government)|attributed to|claimed (?:by|to be) (?:a )?state'),
    ('AI-assisted attack', r'\bai\b|artificial intelligence|\bai-powered|\bai-assisted|autonomous ai|\bai tool|\bai hacking'),
    ('Service disruption', r'offline|disrupt|\bhalt|outage|shut down|shutdown|down for|suspend|paused|taken down'),
    ('Broadcast / hacktivist', r'broadcast|tv channel|news channel|hacktivist|hijack|defiant message|propaganda'),
    ('Intrusion / account takeover', r'intrusion|unauthori[sz]ed access|account takeover|compromised account'),
]
SECTORS = [
    ('Government / military', r'\b(?:government|ministry|military|army|navy|air force|defen[cs]e|police|federal|embassy|state department|agency|council|municipal)'),
    ('Energy & utilities', r'\b(?:energy|power grid|electric|utilit|water supply|pipeline|gas company|oil\b)'),
    ('Media & broadcasting', r'\b(?:broadcast|television|tv channel|news channel|media|newspaper|radio)'),
    ('Healthcare', r'\b(?:hospital|health|medical|clinic|patient|pharma)'),
    ('Banking / finance', r'\b(?:bank|payment|fintech|cards?\b|financ|lender|insurer|insurance|crypto|exchange\b)'),
    ('Retail / e-commerce', r'\b(?:shop|retail|e-?commerce|stores?\b|supermarket|doordash|delivery|booking|hotel|airline)'),
    ('Transport & logistics', r'\b(?:ports?\b|shipping|logistic|rail\b|railway|airport|container|transport)'),
    ('Industry / manufacturing', r'\b(?:manufactur|factory|automaker|batter(?:y|ies)|chemical|industrial|production|plants?\b)'),
    ('Telecom', r'\b(?:telecom|telco|mobile operator|isp\b|carrier)'),
    ('Education', r'\b(?:universit|school|college|student|edtech)'),
]
DATA_TYPES = [
    ('Personal information', r'personal (?:data|information|details)|identity|addresses|family|customer (?:data|information|details|records)|user (?:data|information|details)|citizen|national id|\bnid\b|aadhaar|social security|\bpii\b|names? and|personal records|records'),
    ('Email addresses', r'email address|e-mail|emails|email accounts|mailbox'),
    ('Payment / card / financial data', r'\bcards?\b|payment|bank (?:account|details|data|records)|financial|crypto|transaction|account numbers|wallet|billing'),
    ('Phone numbers', r'phone number|mobile number|contact numbers?|\bsms\b|whatsapp numbers?'),
    ('Medical records', r'medical|health (?:record|data|information)|patient|test results|hospital records|prescription'),
    ('Login credentials', r'password|credential|login|account access|usernames?|session tokens?|api keys?|two-factor|\botp\b'),
    ('Documents & internal files', r'documents?|internal (?:files|data|records|emails)|classified|confidential|\bfiles\b|\bsecrets?\b'),
    ('Source code & system data', r'source code|database|server data|system data|backup files|configuration'),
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
    return hits or ['Type unclear']

def cluster(items):
    """One event per card.

    The collector already merges reports of the same story into one card (word overlap, or the same named
    organisation within 7 days), so predictions count cards. Before 10 Dec 2026 this file had its own,
    different rule, and the site showed two different event counts.
    """
    return [{'first': i, 'items': [i]} for i in items]

def _day(i):
    d = pub_dt(i)
    return d.timestamp() / 86400 if d else 0

def months_range(items):
    months = sorted({ym(i) for i in items if ym(i)})
    return calendar_months(months)

def calendar_months(months):
    """Every month from the first to the last, so a month with no news shows up as zero."""
    if not months:
        return []
    y, m = map(int, months[0].split('-'))
    last = months[-1]
    out = []
    while f'{y:04d}-{m:02d}' <= last:
        out.append(f'{y:04d}-{m:02d}')
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out

def section(items, label):
    """Events (not reports) per month, plus type and sector shares."""
    events = cluster(items)
    # one event = one row, dated by its first report
    per_month = Counter(ym(g['first']) for g in events if ym(g['first']))
    months = calendar_months(sorted(per_month))
    out = {'label': label, 'reports': len(items), 'events': len(events), 'months': months,
           'monthly_events': [per_month.get(m, 0) for m in months], 'status': 'ok', 'trends': [], 'note': ''}
    if not events:
        out['status'] = 'no_data'
        out['confidence'] = 'None'
        out['note'] = 'No reported incidents yet.'
        return out
    # Trends are always shown; how far to trust them is stated as a confidence level.
    last6 = [per_month.get(m, 0) for m in months[-6:]]
    even = len(last6) == 6 and min(last6) >= MIN_EVENTS_PER_MONTH and min(last6) / max(last6) >= MIN_COVERAGE_RATIO
    if even:
        out['confidence'] = 'High'
        reason = 'news was collected evenly over the last 6 months'
    elif len(months) >= MIN_MONTHS_FOR_TREND and len(events) >= MIN_EVENTS_FOR_TREND:
        out['confidence'] = 'Medium'
        reason = (f'{len(events)} events over {len(months)} months, but collection is uneven '
                  f'(fewest {min(last6)}, most {max(last6)} in a month), so part of a rise or fall may only reflect collection')
    else:
        out['confidence'] = 'Low'
        reason = f'only {len(events)} event(s) over {len(months)} month(s); treat this as an early sign, not a trend'
    out['confidence_reason'] = reason
    recent = months[-3:]; before = months[-6:-3]
    rc = sum(per_month.get(m, 0) for m in recent)
    bc = sum(per_month.get(m, 0) for m in before) or 1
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
            if name == 'Type unclear':
                continue
            rn = r.get(name, 0); bn = b.get(name, 0)
            ch = round((rn - bn) / bn * 100) if bn else None
            direction = 'rising' if (ch is None and rn) or (ch is not None and ch >= 25) else ('falling' if ch is not None and ch <= -25 else 'steady')
            rows.append({'name': name, 'last_3_months': rn, 'previous_3_months': bn,
                         'change_pct': ch, 'direction': direction,
                         'precaution': PRECAUTIONS.get(name, '') if label2 == 'Attack type' else ''})
        rows.sort(key=lambda x: (-x['last_3_months'], x['name']))
        out['trends'].append({'group': label2, 'rows': rows[:8]})
    out['note'] = f"Confidence: {out['confidence']} ({reason}). Based on past reported news only; not a certain forecast."
    return out

def main():
    if not INCIDENTS.exists():
        load_store()  # converts an old single data.json into data/ first
    items = list(load_json(INCIDENTS, {'incidents': []}).get('incidents', [])) + load_archive()
    # The same card can sit in two files (live and archive); count it once.
    seen_cards, unique = set(), []
    for i in items:
        key = (i.get('source') or '', (i.get('title') or '').lower())
        if key in seen_cards:
            continue
        seen_cards.add(key)
        unique.append(i)
    items = unique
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
    write_json(OUT, result)
    print('wrote', OUT.name, {k: (v['status'], v['events']) for k, v in result['sections'].items()})

if __name__ == '__main__':
    sys.exit(main())
