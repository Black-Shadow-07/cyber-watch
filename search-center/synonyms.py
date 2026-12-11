"""Word lists for the search: countries, topics (concepts), stop words, and month names.

Bangla and English are both here, so a search works in either language or in a mix.
A Bangla alias also matches when it is followed by a Bangla case ending
(e.g. "বাংলাদেশের", "কানাডায়", "কানাডার"). English aliases match whole words only.
To add a word, add it to the list. No code change is needed.
"""

# Canonical country name (as stored in the data) -> aliases.
COUNTRIES = {
    "Bangladesh": ["bangladesh", "bangladeshi", "bangla", "বাংলাদেশ", "বাংলাদেশি", "বাংলাদেশের", "বাংলাদেশে"],
    "Canada": ["canada", "canadian", "কানাডা", "কানাডার", "কানাডায়", "কানাডিয়ান"],
    "US": ["us", "usa", "u.s.", "united states", "america", "american", "যুক্তরাষ্ট্র", "আমেরিকা", "মার্কিন", "আমেরিকান"],
    "UK": ["uk", "u.k.", "britain", "british", "england", "যুক্তরাজ্য", "ব্রিটেন", "বৃটেন", "ব্রিটিশ"],
    "Australia": ["australia", "australian", "অস্ট্রেলিয়া", "অস্ট্রেলিয়ার", "অস্ট্রেলিয়ান"],
    "Russia": ["russia", "russian", "রাশিয়া", "রাশিয়ার", "রুশ"],
    "Ukraine": ["ukraine", "ukrainian", "ইউক্রেন", "ইউক্রেনের", "ইউক্রেনীয়"],
    "China": ["china", "chinese", "চীন", "চীনের", "চায়না"],
    "India": ["india", "indian", "ভারত", "ভারতের", "ইন্ডিয়া"],
    "Iran": ["iran", "iranian", "ইরান", "ইরানের"],
    "Israel": ["israel", "israeli", "ইসরায়েল", "ইসরায়েলের", "ইসরাইল"],
    "Pakistan": ["pakistan", "pakistani", "পাকিস্তান", "পাকিস্তানের"],
    "Japan": ["japan", "japanese", "জাপান", "জাপানের"],
    "South Korea": ["south korea", "korea", "সাউথ কোরিয়া", "দক্ষিণ কোরিয়া"],
    "North Korea": ["north korea", "dprk", "উত্তর কোরিয়া"],
    "Germany": ["germany", "german", "জার্মানি", "জার্মানির"],
    "France": ["france", "french", "ফ্রান্স", "ফ্রান্সের"],
    "Italy": ["italy", "italian", "ইতালি", "ইতালির"],
    "Spain": ["spain", "spanish", "স্পেন"],
    "Turkey": ["turkey", "turkish", "তুরস্ক", "তুরস্কের"],
    "Netherlands": ["netherlands", "dutch", "নেদারল্যান্ডস"],
    "Singapore": ["singapore", "সিঙ্গাপুর"],
    "Malaysia": ["malaysia", "malaysian", "মালয়েশিয়া"],
    "Indonesia": ["indonesia", "indonesian", "ইন্দোনেশিয়া"],
    "Thailand": ["thailand", "thai", "থাইল্যান্ড"],
    "Myanmar": ["myanmar", "burma", "মিয়ানমার"],
    "Nepal": ["nepal", "নেপাল"],
    "Taiwan": ["taiwan", "তাইওয়ান"],
    "Egypt": ["egypt", "মিশর"],
    "Nigeria": ["nigeria", "নাইজেরিয়া"],
    "Kenya": ["kenya", "কেনিয়া"],
    "South Africa": ["south africa", "সাউথ আফ্রিকা", "দক্ষিণ আফ্রিকা"],
    "Mexico": ["mexico", "মেক্সিকো"],
    "Poland": ["poland", "polish", "পোল্যান্ড"],
    "Sweden": ["sweden", "swedish", "সুইডেন"],
    "Norway": ["norway", "নরওয়ে"],
    "Denmark": ["denmark", "danish", "ডেনমার্ক"],
    "Greece": ["greece", "গ্রিস", "গ্রীস"],
    "Belarus": ["belarus", "বেলারুশ"],
    "Yemen": ["yemen", "ইয়েমেন"],
    "Syria": ["syria", "সিরিয়া"],
    "Jordan": ["jordan", "জর্ডান"],
    "New Zealand": ["new zealand", "নিউজিল্যান্ড"],
    "Ireland": ["ireland", "আয়ারল্যান্ড"],
    "Portugal": ["portugal", "পর্তুগাল"],
    "Romania": ["romania", "রোমানিয়া"],
    "Belgium": ["belgium", "বেলজিয়াম"],
    "Switzerland": ["switzerland", "সুইজারল্যান্ড"],
    "Austria": ["austria", "অস্ট্রিয়া"],
    "Georgia": ["georgia", "জর্জিয়া"],
    "Ghana": ["ghana", "ঘানা"],
    "Moldova": ["moldova", "মলদোভা"],
    "Latvia": ["latvia", "লাটভিয়া"],
    "Lithuania": ["lithuania", "লিথুয়ানিয়া"],
    "Azerbaijan": ["azerbaijan", "আজারবাইজান"],
    "Bulgaria": ["bulgaria", "বুলগেরিয়া"],
}

# Topic groups. A search term that matches a group must appear in the record.
# Each group is a list of alternatives; any one of them is enough inside that group.
CONCEPTS = {
    "attack": ["attack", "attacks", "attacked", "cyberattack", "cyber attack", "cyberattacks", "hack", "hacked",
               "hacking", "hackers", "breach", "breached", "intrusion", "compromise", "অ্যাটাক", "অ্যাটাকের",
               "অ্যাটাকগুলো", "অ্যাটাকটি", "আক্রমণ", "আক্রমণের", "হ্যাক", "হ্যাকার", "হ্যাকিং", "হামলা", "হামলার"],
    "ransomware": ["ransomware", "ransom", "ransomeware", "র‍্যানসমওয়্যার", "র্যানসমওয়্যার", "মুক্তিপণ"],
    "data": ["data", "leak", "leaked", "leaks", "exposed", "exposure", "stolen", "dump", "ডাটা", "ডেটা", "তথ্য", "ফাঁস"],
    "bank": ["bank", "banks", "banking", "bank's", "finance", "financial", "fintech", "crypto exchange", "ব্যাংক",
             "ব্যাঙ্ক", "ব্যাংকের", "ব্যাংকে", "ব্যাঙ্কের", "আর্থিক", "অর্থনৈতিক", "ব্যাংকিং"],
    "military": ["military", "army", "navy", "air force", "defence", "defense", "defence force", "defense force",
                 "pentagon", "soldier", "soldiers", "সামরিক", "সেনা", "সেনাবাহিনী", "বাহিনী", "বিমানবাহিনী",
                 "নৌবাহিনী", "মিলিটারি", "প্রতিরক্ষা", "প্রতিরক্ষার", "সামরিক বাহিনী"],
    "government": ["government", "govt", "gov", "ministry", "ministries", "agency", "agencies", "police", "parliament",
                   "সরকার", "সরকারি", "সরকারের", "গভর্নমেন্ট", "মন্ত্রণালয়", "মন্ত্রণালয়ের", "পুলিশ", "সংসদ"],
    "hospital": ["hospital", "hospitals", "health", "healthcare", "clinic", "medical", "patient", "patients",
                 "হাসপাতাল", "স্বাস্থ্য", "চিকিৎসা", "ক্লিনিক"],
    "university": ["university", "universities", "college", "school", "education", "students", "বিশ্ববিদ্যালয়",
                   "বিশ্ববিদ্যালয়ের", "কলেজ", "শিক্ষা", "স্কুল"],
    "energy": ["energy", "power", "electricity", "oil", "gas", "pipeline", "grid", "জ্বালানি", "বিদ্যুৎ", "তেল", "গ্যাস"],
    "telecom": ["telecom", "telecommunications", "telco", "mobile operator", "টেলিকম", "টেলিযোগাযোগ"],
    "election": ["election", "elections", "voting", "vote", "নির্বাচন", "ভোট"],
    "airline": ["airline", "airlines", "airport", "aviation", "বিমানবন্দর", "এয়ারলাইন্স", "বিমান"],
    "crypto": ["crypto", "cryptocurrency", "bitcoin", "binance", "wallet", "ক্রিপ্টো", "বিটকয়েন"],
    "phishing": ["phishing", "phish", "scam", "scams", "fraud", "ফিশিং", "প্রতারণা", "জালিয়াতি"],
    "ddos": ["ddos", "denial of service", "denial-of-service", "ডিডস"],
    "malware": ["malware", "virus", "trojan", "spyware", "botnet", "ম্যালওয়্যার", "ভাইরাস"],
}

# Words that carry no search meaning. They are dropped from the topic terms.
STOPWORDS = {
    "news", "নিউজ", "খবর", "সংবাদ", "সব", "সকল", "সমস্ত", "কী", "কি", "কোন", "কোনো", "কয়টি", "কটি", "কত",
    "কয়", "হয়েছে", "হয়েছিল", "হয়েছে?", "হয়", "হয়েছিলো", "হয়েছে।", "কী কী", "ও", "এবং", "আর", "এর", "র", "ের",
    "তে", "এ", "বিষয়ে", "বিষয়", "সম্পর্কে", "জানতে", "চাই", "দেখাও", "দেখাবে", "দাও", "মধ্যে", "থেকে", "পর্যন্ত",
    "আজ", "গতকাল", "এখন", "রিসেন্ট", "সাম্প্রতিক", "লিস্ট", "তালিকা", "list", "the", "a", "an", "of", "in", "on",
    "at", "to", "for", "and", "or", "is", "are", "was", "were", "what", "which", "how", "many", "show", "me", "all",
    "any", "latest", "recent", "about", "with", "from", "by", "news?", "tell", "give", "happened", "happen",
    "there", "this", "that", "did", "do", "does", "has", "have", "been", "খুঁজে", "দাও।", "তারিখে", "তারিখ",
}

MONTHS_EN = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

MONTHS_BN = {
    "জানুয়ারি": 1, "জানুয়ারী": 1, "ফেব্রুয়ারি": 2, "ফেব্রুয়ারী": 2, "মার্চ": 3, "এপ্রিল": 4,
    "মে": 5, "জুন": 6, "জুলাই": 7, "আগস্ট": 8, "সেপ্টেম্বর": 9, "অক্টোবর": 10, "নভেম্বর": 11,
    "ডিসেম্বর": 12,
}
