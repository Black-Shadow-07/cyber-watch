"""Bangladesh Coverage: the top news of the whole country, from the front pages of many Bangladeshi news media.

How "top" is decided, without AI:
- the same story is found in Bangla and English headlines (names are compared by their consonants, so
  "মতিঝিল" and "Motijheel" are the same word; common news words are in WORDS);
- the more media carry a story, the higher it stands; at a tie, the one nearer the top of the front pages;
- a story stays while it is important: it is scored again every hour, and one that has left the front pages
  loses its place slowly, not at once;
- nothing gets stuck: a link counts for 24 hours from the hour it was first seen, even if a site leaves it on
  its front page for days. A story with no new link for 24 hours is dropped. One that goes on brings new links.
Standard library only.
"""
import hashlib
import math
import re
from collections import Counter
from datetime import datetime, timedelta

TOP = 10
SAME = 0.34          # how alike two headlines must be to be one story (0 to 1)
SAME_STORY = 0.33    # the same for two groups of headlines
FADE_PER_HOUR = 0.92  # a story that left the front pages keeps this share of its score each hour
KEEP_HOURS = 24      # a link counts, and a story without a new link stays, for this long
REMEMBER_HOURS = 24 * 7   # how long a link that left the front pages is remembered, so it cannot come back as new

# News words that differ between the two languages, as one meaning each.
WORDS = {
    "quake": "earthquake quake tremor ভূমিকম্প ভূকম্পন", "jet": "jet jets fighter যুদ্ধবিমান বিমান", "china": "china chinese beijing চীন চীনা",
    "deal": "deal agreement inks pact চুক্তি", "buy": "buy buys procure purchase buying কিনছে কিনতে কেনার কেনা ক্রয়", "border": "border সীমান্ত",
    "return": "return returns returning ফেরা ফিরছে ফিরবেন ফেরার প্রত্যাবর্তন ফিরতে ফিরে", "book": "book books textbook textbooks বই পাঠ্যবই বইয়ের",
    "student": "student students শিক্ষার্থী ছাত্র", "pm": "pm premier প্রধানমন্ত্রী", "president": "president রাষ্ট্রপতি", "bank": "bank banks banking ব্যাংক ব্যাংকিং ব্যাংকের",
    "cyber": "cyber cyberattack hacking hack সাইবার হ্যাক", "digital": "digital ডিজিটাল", "fire": "fire blaze আগুন অগ্নিকাণ্ড", "camp": "camp ক্যাম্প শিবির",
    "bomb": "bomb bombs cocktail cocktails crude ককটেল বোমা পেট্রলবোমা পেট্রোলবোমা", "blast": "explosion explode explodes exploded blast blasts বিস্ফোরণ", "clash": "clash clashes সংঘর্ষ", "police": "police cops পুলিশ",
    "election": "election elections polls vote voting নির্বাচন ভোট ভোটগ্রহণ", "nomination": "nomination nominations মনোনয়ন মনোনয়নপত্র", "schedule": "schedule তফসিল",
    "phase": "phase ধাপ ধাপে ধাপের", "union": "union unions up ইউনিয়ন ইউপি", "rail": "rail railway train trains রেল রেললাইন ট্রেন রেলওয়ে", "road": "road highway সড়ক মহাসড়ক",
    "bus": "bus buses বাস", "launch": "launch লঞ্চ", "gold": "gold সোনা স্বর্ণ সোনার স্বর্ণের", "price": "price prices দাম মূল্য", "court": "court আদালত কোর্ট হাইকোর্ট", "murder": "murder killed kill kills dead dies death deaths খুন হত্যা নিহত মৃত্যু লাশ",
    "injured": "injured hurt আহত", "arrest": "arrest arrested held detained detain detains আটক গ্রেফতার গ্রেপ্তার", "al": "al awami আলীগ আওয়ামী", "bnp": "bnp বিএনপি", "jamaat": "jamaat জামায়াত", "ncp": "ncp এনসিপি",
    "home": "home house residence বাড়ি বাড়িতে বাসভবন", "minister": "minister মন্ত্রী", "homemin": "স্বরাষ্ট্রমন্ত্রী", "un": "un জাতিসংঘ", "india": "india indian delhi ভারত ভারতীয় ভারতকে", "rohingya": "rohingya রোহিঙ্গা",
    "christmas": "christmas বড়দিন", "dollar": "dollar dollars ডলার", "budget": "budget বাজেট", "strike": "strike ধর্মঘট", "blockade": "blockade অবরোধ", "flood": "flood floods বন্যা", "storm": "storm cyclone ঘূর্ণিঝড়", "cold": "cold শীত শৈত্যপ্রবাহ",
    "dengue": "dengue ডেঙ্গু", "school": "school schools স্কুল বিদ্যালয়", "university": "university বিশ্ববিদ্যালয়", "exam": "exam exams examination পরীক্ষা", "airport": "airport বিমানবন্দর", "terminal": "terminal টার্মিনাল", "flight": "flight flights ফ্লাইট",
    "farmer": "farmer farmers কৃষক", "army": "army সেনাবাহিনী", "bgb": "bgb বিজিবি", "acc": "acc দুদক", "corruption": "corruption graft দুর্নীতি", "protest": "protest protests demonstration procession বিক্ষোভ মিছিল", "family": "family families পরিবার ফ্যামিলি",
    "card": "card cards কার্ড", "chocolate": "chocolate chocolates চকলেট চকোলেট", "eid": "eid ঈদ", "ramadan": "ramadan রমজান", "stock": "stock stocks dse শেয়ারবাজার", "fuel": "fuel petrol জ্বালানি", "power": "electricity power বিদ্যুৎ",
    "nuclear": "nuclear rooppur পারমাণবিক রূপপুর", "remittance": "remittance রেমিট্যান্স", "export": "export exports রপ্তানি", "visa": "visa ভিসা", "team": "team squad দল", "cricket": "cricket t20 odi ক্রিকেট", "football": "football ফুটবল",
    "dhaka": "dhaka ঢাকা রাজধানী capital ঢাকাসহ রাজধানীসহ", "magnitude": "magnitude মাত্রা মাত্রার", "distribute": "distribution distribute বিতরণ", "rate": "rate হার", "rickshaw": "rickshaw erickshaw রিকশা ইরিকশা অটোরিকশা", "security": "security safety নিরাপত্তা", "attack": "attack attacks হামলা", "cancel": "cancel cancelled suspended suspend বাতিল স্থগিত বন্ধ",
}
MEANING = {w: k for k, words in WORDS.items() for w in words.split()}
STOP = set("""a an the of in on at to for and or as by with from is are was were be been has have had will would could should may can not no after before over
under up out into its his her their this that it he she they who what why how when where amid says say said new now one two three more than about against during bangladesh bangladeshi
ও এবং কি কী না যে এই সেই তার তাদের করে করা করতে করলো করল করেছে করবে হবে হয় হয়ে হতে হচ্ছে হয়েছে থেকে জন্য সঙ্গে সাথে নিয়ে দিয়ে দিলেন দিল কাছে পর পরে আগে মধ্যে
আজ এক একটি নতুন বলেন বললেন বলছে জানালেন আরও আর ছাড়া পর্যন্ত যা যত তবে কেন কত কোন বাংলাদেশ বাংলাদেশের বাংলাদেশি বাংলাদেশকে দেশের দেশ দেশে বিভিন্ন স্থানে সারা""".split())
# Endings of Bangla words, longest first.
ENDINGS = ("গুলোর", "গুলোকে", "গুলো", "গুলি", "দেরকে", "দের", "টির", "টিকে", "টি", "টার", "টা", "ের", "য়ের", "য়ে", "তে", "কে", "র", "ে", "য়")
CONS = dict(zip("কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহড়ঢ়য়ৎংঃ", "kkggncsjjnttddnttddnppbbmjrlssshrr"))
CONS.update({"য়": "", "ৎ": "t", "ং": "n", "ঃ": "", "ড়": "r", "ঢ়": "r", "হ": "h"})
DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# Parts of an address that say what kind of page it is.
NOT_NEWS = re.compile(r"/(opinions?|op-?ed|editorials?|columns?|views?|blogs?|letters?|life-?style|living|entertainment|glitz|showbiz|bin[ao]don|features?|fashion|food|recipes?|"
                      r"horoscope|video|videos|photo|photos|gallery|slow-reads|infograph|star-multimedia|multimedia|page|pages|terms|privacy|about|contact|literature|"
                      r"religion|islam|jobs?|career|health-tips|travell?ing|travel|archive|topic|tags?|author|epaper|special-?reads?|sponsored|press-?release|corporate)(/|-|$)", re.I)
FOREIGN = re.compile(r"/(world|worldbiz|international|neighbours|asia|south-asia|america|americas|europe|middle-?east|africa|global|foreign|"
                     r"sports?|cricket|football|tech|technology|science|sci-tech|play)(/|-|$)", re.I)
HOME = re.compile(r"bangladesh|dhaka|বাংলাদেশ|ঢাকা|hasina|হাসিনা", re.I)
AGE = re.compile(r"\s*(আপডেট\s*:?\s*)?[০-৯0-9]+\s*(সেকেন্ড|মিনিট|ঘণ্টা|ঘন্টা|দিন)\s*আগে.*$|\s*\d+\s*(minutes?|hours?|days?)\s+ago.*$", re.I)


def clean_title(text):
    """The headline alone: no "2 hours ago", no LIVE mark, no loose dots at the end."""
    text = AGE.sub("", re.sub(r"[\u200b-\u200f\ufeff]", "", text)).strip()
    text = re.sub(r"^(লাইভ|live)\s*[,:|]?\s*", "", text, flags=re.I)
    return re.sub(r"\s*,?\s*(\.{3,}|…)$", "…", text).strip()


def _bangla(word):
    return any("\u0980" <= c <= "\u09ff" for c in word)


def _bones(word):
    """The consonants of a word in one alphabet: হাসিনা and Hasina are both "hsn"."""
    if _bangla(word):
        out = "".join(CONS.get(c, "") for c in word)
    else:
        out = word.replace("ph", "p").replace("sh", "s").replace("ch", "c").replace("ck", "k").replace("q", "k").replace("x", "ks").replace("z", "j").replace("v", "b").replace("w", "").replace("f", "p")
        out = out[:1] + re.sub(r"(?<=[bcdgjkpt])h", "", out[1:]) if out else out
        out = re.sub(r"[aeiouy]", "", re.sub(r"(?<=[bcdgjkpt])h", "", out))
    return re.sub(r"(.)\1+", r"\1", out)


def tokens(title):
    text = title.lower().replace("ড়", "ড়").replace("ঢ়", "ঢ়").replace("য়", "য়").translate(DIGITS)
    text = re.sub(r"আ\.?\s*লীগ|আ[’']লীগ|আওয়ামী লীগ|awami league", " আলীগ ", text)
    out = set()
    for w in re.findall(r"[\u0980-\u09ff]+|[a-z]+|\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d)", "", text)):
        w = w.replace("।", "")
        if w in STOP or (len(w) < 2 and not w.isdigit()):
            continue
        if w[0].isdigit():
            if len(w) > 1:
                out.add("#" + w)
            continue
        if w in MEANING:
            out.add(MEANING[w])
            continue
        if _bangla(w):
            for e in ENDINGS:
                if w.endswith(e) and len(w) - len(e) >= 3:
                    w = w[:-len(e)]
                    break
        elif len(w) > 4:
            w = re.sub(r"(ing|ed|s)$", "", w) if len(w) > 5 else re.sub(r"s$", "", w)
        if w in STOP:
            continue
        if w in MEANING:
            out.add(MEANING[w])
            continue
        b = _bones(w)
        out.add("~" + b if len(b) >= 3 else w)
    return out


def usable(url, title):
    """False for opinion, lifestyle, video and other pages that are not news reports."""
    path = "/" + url.split("//", 1)[-1].partition("/")[2]
    slug = path.rstrip("/").rsplit("/", 1)[-1]
    menu = len(title.split()) <= 5 and not re.search(r"\d", slug) and len(re.split(r"[-_]", slug)) <= 3  # a menu link
    return not NOT_NEWS.search(path) and not menu and len(title) >= 18


def is_foreign(url, title):
    path = "/" + url.split("//", 1)[-1].partition("/")[2]
    return bool(FOREIGN.search(path)) and not HOME.search(title)


def group(items):
    """Put the headlines of one story together. items: dicts with title, portal. Returns lists of indexes."""
    toks = [tokens(i["title"]) for i in items]
    seen = Counter(t for ts in toks for t in ts)
    n = len(items) or 1
    weight = {t: math.log(1 + n / c) for t, c in seen.items()}
    size = [math.sqrt(sum(weight[t] ** 2 for t in ts)) or 1 for ts in toks]
    where = {}
    for i, ts in enumerate(toks):
        for t in ts:
            where.setdefault(t, []).append(i)
    alike = {}
    for i, ts in enumerate(toks):
        shared, count = Counter(), Counter()
        for t in ts:
            for j in where[t]:
                if j > i:
                    shared[j] += weight[t] ** 2
                    count[j] += 1
        for j, v in shared.items():
            if count[j] >= 2:      # one word in common is never enough
                alike[i, j] = v / (size[i] * size[j])
    owner, groups = list(range(n)), {i: [i] for i in range(len(items))}
    for (i, j), v in sorted(alike.items(), key=lambda kv: -kv[1]):
        a, b = owner[i], owner[j]
        if v < SAME * 0.8:
            break
        if a == b:
            continue
        pairs = [alike.get((min(x, y), max(x, y)), 0) for x in groups[a] for y in groups[b]]
        if sum(pairs) / len(pairs) < SAME * (1 if len(pairs) == 1 else 0.8):
            continue
        for x in groups[b]:
            owner[x] = a
        groups[a] += groups.pop(b)
    # A second look at whole stories: papers tell one event from several sides ("quake felt in Dhaka", "quake
    # damages clinics"). What most headlines of two groups say is compared, not each headline.
    ids = [g for g in groups if len(groups[g]) > 1]
    core = {}
    for g in ids:
        c = Counter(t for i in groups[g] for t in toks[i])
        v = {t: weight[t] * k / len(groups[g]) for t, k in c.items()}
        core[g] = (v, math.sqrt(sum(x * x for x in v.values())) or 1)
    pairs = sorted(((sum(x * core[b][0].get(t, 0) for t, x in core[a][0].items()) / (core[a][1] * core[b][1]), a, b)
                    for n_, a in enumerate(ids) for b in ids[n_ + 1:]), reverse=True)
    for v, a, b in pairs:
        if v < SAME_STORY:
            break
        a, b = owner[groups[a][0]] if a in groups else owner[a], owner[groups[b][0]] if b in groups else owner[b]
        if a != b:
            for x in groups[b]:
                owner[x] = a
            groups[a] += groups.pop(b)
    return list(groups.values())


def _hours(since, now):
    try:
        return max(0.0, (now - datetime.fromisoformat(since)).total_seconds() / 3600)
    except (TypeError, ValueError):
        return KEEP_HOURS + 1


def _short(url):
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]


def link_ages(portals, links, now):
    """When each link on the front pages was first seen: {short name: hour number}. links: last hour's answer."""
    hour = int(now.timestamp() // 3600)
    links = {k: v for k, v in links.items() if isinstance(v, int) and v <= hour} if isinstance(links, dict) else {}
    on_page = {_short(i["url"]) for p in portals for i in p.get("scanned", [])}
    out = {k: v for k, v in links.items() if k in on_page or hour - v <= REMEMBER_HOURS}
    for k in on_page:
        out.setdefault(k, hour)
    return out


def top_stories(portals, previous, now, links=None, limit=TOP):
    """portals: [{"name", "scanned": [{"title", "url"}]}] in the order they are shown; previous: the list
    made one hour ago; now: a datetime with its zone; links: from link_ages(). Returns the new list, best first."""
    items, links = [], links or {}
    hour = int(now.timestamp() // 3600)
    old = [o for o in previous if o.get("score") and _hours(o.get("newest"), now) < KEEP_HOURS]
    for order, p in enumerate(portals):
        for place, it in enumerate(p.get("scanned", [])):
            title = clean_title(it.get("headline") or it["title"])
            first = links.get(_short(it["url"]), hour)
            if usable(it["url"], title) and hour - first < KEEP_HOURS:
                items.append({"title": title, "url": it["url"], "portal": p["name"], "order": order, "place": place, "first": first})
    if not items:
        return old[:limit]     # nothing could be read: keep the list, but never longer than 24 hours
    fresh = len(items)
    items += [{"title": o["title"], "url": o["url"], "portal": "", "order": 99, "place": 99, "old": o} for o in old]
    stories = []
    for idx in group(items):
        now_on = [items[i] for i in idx if i < fresh]
        before = max((items[i]["old"] for i in idx if i >= fresh), key=lambda o: o["score"], default=None)
        score = 0.0
        if now_on:
            if sum(is_foreign(m["url"], m["title"]) for m in now_on) * 2 >= len(now_on) and not before:
                continue
            best = {}
            for m in now_on:
                if m["portal"] not in best or m["place"] < best[m["portal"]]["place"]:
                    best[m["portal"]] = m
            # one point per medium, and up to one more for standing high on the front pages
            high = sum(1 / (1 + m["place"] / 5) for m in best.values()) / len(best)
            score = len(best) + high
            lead = min(best.values(), key=lambda m: (m["title"].endswith("…"), m["place"] // 5, m["order"]))
            newest = datetime.fromtimestamp(max(m["first"] for m in now_on) * 3600, now.tzinfo).isoformat(timespec="seconds")
            media = [m["portal"] for m in sorted(best.values(), key=lambda m: m["order"])]
        if before:
            faded = before["score"] * FADE_PER_HOUR ** _hours(before.get("scored"), now)
            if not now_on or faded > score:
                score = faded
            if not now_on:
                lead, media, newest = before, before.get("media", []), before["newest"]
            elif any(m["url"] == before["url"] for m in now_on):
                lead = next(m for m in now_on if m["url"] == before["url"])   # the same link as an hour ago
        stories.append({"title": lead["title"], "url": lead["url"], "portal": lead["portal"], "media": media,
                        "day": newest[:10], "newest": newest, "scored": now.isoformat(timespec="seconds"), "score": round(score, 3)})
    stories.sort(key=lambda s: -s["score"])
    return stories[:limit]
