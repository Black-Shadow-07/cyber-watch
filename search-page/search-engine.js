/* Cyber Watch search engine for the browser.
   Same reading rules as search_core.py: dates, countries, topics, free words, AND matching,
   and the same drop-and-say rule when nothing matches. Works on the static search-index.json. */
(function (root) {
  'use strict';
  var DATA = {"countries": {"Bangladesh": ["bangladesh", "bangladeshi", "bangla", "bd", "বাংলাদেশ", "বাংলাদেশি", "বাংলাদেশের", "বাংলাদেশে", "বিডি"], "Canada": ["canada", "canadian", "কানাডা", "কানাডার", "কানাডায়", "কানাডিয়ান"], "US": ["us", "usa", "u.s.", "united states", "america", "american", "যুক্তরাষ্ট্র", "আমেরিকা", "মার্কিন", "আমেরিকান"], "UK": ["uk", "u.k.", "britain", "british", "england", "যুক্তরাজ্য", "ব্রিটেন", "বৃটেন", "ব্রিটিশ"], "Australia": ["australia", "australian", "অস্ট্রেলিয়া", "অস্ট্রেলিয়ার", "অস্ট্রেলিয়ান"], "Russia": ["russia", "russian", "রাশিয়া", "রাশিয়ার", "রুশ"], "Ukraine": ["ukraine", "ukrainian", "ইউক্রেন", "ইউক্রেনের", "ইউক্রেনীয়"], "China": ["china", "chinese", "চীন", "চীনের", "চায়না"], "India": ["india", "indian", "ভারত", "ভারতের", "ইন্ডিয়া"], "Iran": ["iran", "iranian", "ইরান", "ইরানের"], "Israel": ["israel", "israeli", "ইসরায়েল", "ইসরায়েলের", "ইসরাইল"], "Pakistan": ["pakistan", "pakistani", "পাকিস্তান", "পাকিস্তানের"], "Japan": ["japan", "japanese", "জাপান", "জাপানের"], "South Korea": ["south korea", "korea", "সাউথ কোরিয়া", "দক্ষিণ কোরিয়া"], "North Korea": ["north korea", "dprk", "উত্তর কোরিয়া"], "Germany": ["germany", "german", "জার্মানি", "জার্মানির"], "France": ["france", "french", "ফ্রান্স", "ফ্রান্সের"], "Italy": ["italy", "italian", "ইতালি", "ইতালির"], "Spain": ["spain", "spanish", "স্পেন"], "Turkey": ["turkey", "turkish", "তুরস্ক", "তুরস্কের"], "Netherlands": ["netherlands", "dutch", "নেদারল্যান্ডস"], "Singapore": ["singapore", "সিঙ্গাপুর"], "Malaysia": ["malaysia", "malaysian", "মালয়েশিয়া"], "Indonesia": ["indonesia", "indonesian", "ইন্দোনেশিয়া"], "Thailand": ["thailand", "thai", "থাইল্যান্ড"], "Myanmar": ["myanmar", "burma", "মিয়ানমার"], "Nepal": ["nepal", "নেপাল"], "Taiwan": ["taiwan", "তাইওয়ান"], "Egypt": ["egypt", "মিশর"], "Nigeria": ["nigeria", "নাইজেরিয়া"], "Kenya": ["kenya", "কেনিয়া"], "South Africa": ["south africa", "সাউথ আফ্রিকা", "দক্ষিণ আফ্রিকা"], "Mexico": ["mexico", "মেক্সিকো"], "Poland": ["poland", "polish", "পোল্যান্ড"], "Sweden": ["sweden", "swedish", "সুইডেন"], "Norway": ["norway", "নরওয়ে"], "Denmark": ["denmark", "danish", "ডেনমার্ক"], "Greece": ["greece", "গ্রিস", "গ্রীস"], "Belarus": ["belarus", "বেলারুশ"], "Yemen": ["yemen", "ইয়েমেন"], "Syria": ["syria", "সিরিয়া"], "Jordan": ["jordan", "জর্ডান"], "New Zealand": ["new zealand", "নিউজিল্যান্ড"], "Ireland": ["ireland", "আয়ারল্যান্ড"], "Portugal": ["portugal", "পর্তুগাল"], "Romania": ["romania", "রোমানিয়া"], "Belgium": ["belgium", "বেলজিয়াম"], "Switzerland": ["switzerland", "সুইজারল্যান্ড"], "Austria": ["austria", "অস্ট্রিয়া"], "Georgia": ["georgia", "জর্জিয়া"], "Ghana": ["ghana", "ঘানা"], "Moldova": ["moldova", "মলদোভা"], "Latvia": ["latvia", "লাটভিয়া"], "Lithuania": ["lithuania", "লিথুয়ানিয়া"], "Azerbaijan": ["azerbaijan", "আজারবাইজান"], "Bulgaria": ["bulgaria", "বুলগেরিয়া"]}, "concepts": {"attack": ["attack", "attacks", "attacked", "cyberattack", "cyber attack", "cyberattacks", "hack", "hacked", "hacking", "hackers", "breach", "breached", "intrusion", "compromise", "অ্যাটাক", "অ্যাটাকের", "অ্যাটাকগুলো", "অ্যাটাকটি", "আক্রমণ", "আক্রমণের", "হ্যাক", "হ্যাকার", "হ্যাকিং", "হামলা", "হামলার"], "ransomware": ["ransomware", "ransom", "ransomeware", "র‍্যানসমওয়্যার", "র্যানসমওয়্যার", "মুক্তিপণ"], "data": ["data", "leak", "leaked", "leaks", "exposed", "exposure", "stolen", "dump", "ডাটা", "ডেটা", "তথ্য", "ফাঁস"], "bank": ["bank", "banks", "banking", "bank's", "finance", "financial", "fintech", "crypto exchange", "ব্যাংক", "ব্যাঙ্ক", "ব্যাংকের", "ব্যাংকে", "ব্যাঙ্কের", "আর্থিক", "অর্থনৈতিক", "ব্যাংকিং"], "military": ["military", "army", "navy", "air force", "defence", "defense", "defence force", "defense force", "pentagon", "soldier", "soldiers", "সামরিক", "সেনা", "সেনাবাহিনী", "বাহিনী", "বিমানবাহিনী", "নৌবাহিনী", "মিলিটারি", "প্রতিরক্ষা", "প্রতিরক্ষার", "সামরিক বাহিনী"], "government": ["government", "govt", "gov", "ministry", "ministries", "agency", "agencies", "police", "parliament", "সরকার", "সরকারি", "সরকারের", "গভর্নমেন্ট", "মন্ত্রণালয়", "মন্ত্রণালয়ের", "পুলিশ", "সংসদ"], "hospital": ["hospital", "hospitals", "health", "healthcare", "clinic", "medical", "patient", "patients", "হাসপাতাল", "স্বাস্থ্য", "চিকিৎসা", "ক্লিনিক"], "university": ["university", "universities", "college", "school", "education", "students", "বিশ্ববিদ্যালয়", "বিশ্ববিদ্যালয়ের", "কলেজ", "শিক্ষা", "স্কুল"], "energy": ["energy", "power", "electricity", "oil", "gas", "pipeline", "grid", "জ্বালানি", "বিদ্যুৎ", "তেল", "গ্যাস"], "telecom": ["telecom", "telecommunications", "telco", "mobile operator", "টেলিকম", "টেলিযোগাযোগ"], "election": ["election", "elections", "voting", "vote", "নির্বাচন", "ভোট"], "airline": ["airline", "airlines", "airport", "aviation", "বিমানবন্দর", "এয়ারলাইন্স", "বিমান"], "crypto": ["crypto", "cryptocurrency", "bitcoin", "binance", "wallet", "ক্রিপ্টো", "বিটকয়েন"], "phishing": ["phishing", "phish", "scam", "scams", "fraud", "ফিশিং", "প্রতারণা", "জালিয়াতি"], "ddos": ["ddos", "denial of service", "denial-of-service", "ডিডস"], "malware": ["malware", "virus", "trojan", "spyware", "botnet", "ম্যালওয়্যার", "ভাইরাস"]}, "stopwords": ["a", "about", "all", "an", "and", "any", "are", "at", "been", "by", "did", "do", "does", "for", "from", "give", "happen", "happened", "has", "have", "how", "in", "is", "latest", "list", "many", "me", "news", "news?", "of", "on", "or", "recent", "show", "tell", "that", "the", "there", "this", "to", "was", "were", "what", "which", "with", "আজ", "আর", "এ", "এখন", "এবং", "এর", "ও", "কটি", "কত", "কয়", "কয়টি", "কি", "কী", "কী কী", "কোন", "কোনো", "খবর", "খুঁজে", "গতকাল", "চাই", "জানতে", "তারিখ", "তারিখে", "তালিকা", "তে", "থেকে", "দাও", "দাও।", "দেখাও", "দেখাবে", "নিউজ", "পর্যন্ত", "বিষয়", "বিষয়ে", "মধ্যে", "র", "রিসেন্ট", "লিস্ট", "সংবাদ", "সকল", "সব", "সমস্ত", "সম্পর্কে", "সাম্প্রতিক", "হয়", "হয়েছিল", "হয়েছিলো", "হয়েছে", "হয়েছে?", "হয়েছে।", "ের"], "months_en": {"jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12}, "months_bn": {"জানুয়ারি": 1, "জানুয়ারী": 1, "ফেব্রুয়ারি": 2, "ফেব্রুয়ারী": 2, "মার্চ": 3, "এপ্রিল": 4, "মে": 5, "জুন": 6, "জুলাই": 7, "আগস্ট": 8, "সেপ্টেম্বর": 9, "অক্টোবর": 10, "নভেম্বর": 11, "ডিসেম্বর": 12}};
  var COUNTRIES = DATA.countries, CONCEPTS = DATA.concepts;
  var STOP = {}; DATA.stopwords.forEach(function (w) { STOP[w] = true; });
  var MEN = DATA.months_en, MBN = DATA.months_bn;
  var W = 'a-z0-9_ঀ-৿';
  var B = '(?:(?<=[' + W + '])(?![' + W + '])|(?<![' + W + '])(?=[' + W + ']))';
  var SPLIT = /[\s,;:!?()\[\]"'“”‘’।?]+/;

  function norm(t) {
    t = String(t == null ? '' : t).replace(/[০-৯]/g, function (c) {
      return String.fromCharCode(c.charCodeAt(0) - 0x09E6 + 48);
    });
    t = t.replace(/[​-‏⁠﻿]/g, '');
    return t.toLowerCase().trim();
  }
  function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  function isBangla(s) { return /[ঀ-৿]/.test(s); }
  function has(obj, k) { return Object.prototype.hasOwnProperty.call(obj, k); }
  function aliasInText(alias, text) {
    if (isBangla(alias)) return text.indexOf(alias) !== -1;
    return new RegExp('(?<![a-z0-9])' + esc(alias) + '(?![a-z0-9])').test(text);
  }
  function tokenMatches(tok, alias) {
    if (tok === alias) return true;
    if (isBangla(alias) && Array.from(alias).length >= 3 && tok.indexOf(alias) === 0) return true;
    return false;
  }
  function findPhrases(text, phrases) {
    return phrases.filter(function (p) { return p.indexOf(' ') !== -1 && text.indexOf(p) !== -1; })
      .sort(function (a, b) { return b.length - a.length; });
  }

  // ---------- fuzzy / typo-tolerant matching (static, no AI) ----------
  // Mirrors search_core.py exactly, so the public site and the local admin search behave the
  // same way: "bd news", "bangldesh", typo'd topic words, and a misspelled free word all still
  // find the right records, instead of needing the exact spelling the alias list happens to have.

  function levenshtein(a, b) {
    // Insert/delete/substitute cost 1; swapping two adjacent letters also costs 1 (the most
    // common real typo, e.g. "indai" for "india") instead of 2.
    if (a === b) return 0;
    var la = a.length, lb = b.length;
    if (la === 0) return lb;
    if (lb === 0) return la;
    var prev2 = new Array(lb + 1).fill(0);
    var prev = []; for (var j = 0; j <= lb; j++) prev.push(j);
    for (var i = 1; i <= la; i++) {
      var cur = [i]; for (j = 1; j <= lb; j++) cur.push(0);
      var ai = a[i - 1];
      for (j = 1; j <= lb; j++) {
        var cost = ai === b[j - 1] ? 0 : 1;
        var best = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
        if (i > 1 && j > 1 && ai === b[j - 2] && a[i - 2] === b[j - 1]) {
          best = Math.min(best, prev2[j - 2] + 1);
        }
        cur[j] = best;
      }
      prev2 = prev; prev = cur;
    }
    return prev[lb];
  }

  function fuzzyThreshold(word) {
    var n = word.length;
    if (n <= 3) return 0;
    if (n <= 6) return 1;
    return 2;
  }

  function fuzzyPickAlias(tok, catalogue) {
    // catalogue: [[canonicalName, [aliases]], ...]. Returns [canonical, alias] only when exactly
    // one bucket is the closest match within the typo budget; ambiguous ties return null.
    var threshold = fuzzyThreshold(tok);
    if (threshold === 0) return null;
    var tokIsBn = isBangla(tok);
    var bestDist = threshold + 1, hits = [];
    for (var ci = 0; ci < catalogue.length; ci++) {
      var canon = catalogue[ci][0], aliases = catalogue[ci][1];
      for (var ai = 0; ai < aliases.length; ai++) {
        var alias = aliases[ai];
        if (alias.indexOf(' ') !== -1 || isBangla(alias) !== tokIsBn) continue;
        if (Math.abs(alias.length - tok.length) > threshold) continue;
        if (alias === tok) return null; // exact match exists elsewhere - not fuzzy's job
        var d = levenshtein(tok, alias);
        if (d < bestDist) { bestDist = d; hits = [[canon, alias]]; }
        else if (d === bestDist) { hits.push([canon, alias]); }
      }
    }
    if (bestDist > threshold || !hits.length) return null;
    var uniqueCanons = {}; hits.forEach(function (h) { uniqueCanons[h[0]] = true; });
    if (Object.keys(uniqueCanons).length !== 1) return null; // ambiguous - don't guess
    return hits[0];
  }

  var vocabCache = null, vocabCacheRows = null;
  function vocabulary(rows) {
    // Distinct words (>=3 letters) across title/country/attacker/group/target/impact, with how
    // many records each appears in - used to spell-correct a free word that matched nothing.
    if (vocabCacheRows === rows && vocabCache) return vocabCache;
    var counts = {};
    rows.forEach(function (r) {
      var text = norm([r.title, r.country, r.attacker, r.group_name, r.target, r.impact].join(' '));
      var seen = {};
      (text.match(/[a-z0-9]+|[ঀ-৿]+/g) || []).forEach(function (w) { seen[w] = true; });
      Object.keys(seen).forEach(function (w) {
        if (w.length >= 3) counts[w] = (counts[w] || 0) + 1;
      });
    });
    vocabCache = counts; vocabCacheRows = rows;
    return counts;
  }

  function fuzzyCorrect(term, vocab) {
    var threshold = fuzzyThreshold(term);
    if (threshold === 0 || has(vocab, term)) return null;
    var termIsBn = isBangla(term);
    var bestWord = null, bestDist = threshold + 1, bestCount = 0;
    Object.keys(vocab).forEach(function (word) {
      if (vocab[word] < 2 || isBangla(word) !== termIsBn) return;
      if (Math.abs(word.length - term.length) > threshold) return;
      var d = levenshtein(term, word);
      if (d < bestDist || (d === bestDist && vocab[word] > bestCount)) {
        bestWord = word; bestDist = d; bestCount = vocab[word];
      }
    });
    return bestDist <= threshold ? bestWord : null;
  }
  function monthNum(w) {
    if (has(MEN, w)) return MEN[w];
    if (has(MBN, w)) return MBN[w];
    return null;
  }
  function pad(n, w) { return String(n).padStart(w, '0'); }
  function lastDay(y, m) { return new Date(Date.UTC(y, m, 0)).getUTCDate(); }
  function firstMatch(src, text, pred) {
    var g = new RegExp(src, 'g'), m;
    while ((m = g.exec(text)) !== null) {
      if (!pred || pred(m)) return m;
      if (m[0].length === 0) g.lastIndex++;
    }
    return null;
  }
  function allTokens(text) { return text.split(SPLIT).filter(function (t) { return t; }); }

  function parseQuery(raw) {
    var text = norm(raw), explain = [];
    var f = { country: null, date_from: null, date_to: null, day: null, month: null, emails: [], phones: [] };
    var concepts = [], free = [];

    var EM = '[a-z0-9._%+-]+@[a-z0-9.-]+\\.[a-z]{2,}';
    f.emails = text.match(new RegExp(EM, 'g')) || [];
    text = text.replace(new RegExp(EM, 'g'), ' ');
    var phones = text.replace(/ /g, '').replace(/-/g, '').match(/(?:\+?880|0)1[3-9]\d{8}|\+\d{8,15}/g) || [];
    f.phones = phones.map(function (p) { return p.replace(/\D/g, ''); });
    if (phones.length) text = text.replace(/\+?\d[\d\s-]{8,}\d/g, ' ');
    if (f.emails.length) explain.push('Searching email: ' + f.emails.join(', '));
    if (f.phones.length) explain.push('Searching phone number: ' + f.phones.join(', '));

    var found = false;
    function setFull(y, m, d) {
      var iso = pad(y, 4) + '-' + pad(m, 2) + '-' + pad(d, 2);
      f.date_from = f.date_to = iso;
      explain.push('Date: ' + iso);
    }
    function setDayMonth(year, mon, day) {
      if (year === null) {
        f.day = day; f.month = mon;
        explain.push('Day ' + day + ' of month ' + mon + ', every year');
        return;
      }
      var iso = pad(year, 4) + '-' + pad(mon, 2) + '-' + pad(day, 2);
      f.date_from = f.date_to = iso;
      explain.push('Date: ' + iso);
    }

    var m = firstMatch(B + '(\\d{4})-(\\d{1,2})-(\\d{1,2})' + B, text);
    if (m) { setFull(+m[1], +m[2], +m[3]); text = text.replace(m[0], ' '); found = true; }
    if (!found) {
      m = firstMatch(B + '(\\d{1,2})[/.\\-](\\d{1,2})[/.\\-](\\d{4})' + B, text);
      if (m) { setFull(+m[3], +m[2], +m[1]); text = text.replace(m[0], ' '); found = true; }
    }
    if (!found) {
      m = firstMatch(B + '(\\d{1,2})(?:st|nd|rd|th)?\\s+([a-z]+|[ঀ-৿]+)\\.?,?\\s*(\\d{4})?' + B, text,
        function (x) { return monthNum(x[2]) !== null; });
      if (m) {
        setDayMonth(m[3] ? +m[3] : null, monthNum(m[2]), +m[1]);
        text = text.replace(m[0], ' '); found = true;
      }
    }
    if (!found) {
      m = firstMatch(B + '([a-z]+)\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?,?\\s+(\\d{4})' + B, text,
        function (x) { return monthNum(x[1]) !== null; });
      if (m) {
        setDayMonth(+m[3], monthNum(m[1]), +m[2]);
        text = text.replace(m[0], ' '); found = true;
      }
    }
    if (!found) {
      m = firstMatch('(\\d{1,2})\\s*(?:তারিখে|তারিখ|th)' + B, text);
      if (m) {
        f.day = +m[1];
        explain.push('Day ' + f.day + ' of every month');
        text = text.replace(m[0], ' ');
      }
    }
    if (!found) {
      m = firstMatch(B + '([a-z]+|[ঀ-৿]+)\\s+(19\\d{2}|20\\d{2})' + B, text,
        function (x) { return monthNum(x[1]) !== null; });
      if (m) {
        var yy = +m[2], mm = monthNum(m[1]);
        f.date_from = pad(yy, 4) + '-' + pad(mm, 2) + '-01';
        f.date_to = pad(yy, 4) + '-' + pad(mm, 2) + '-' + pad(lastDay(yy, mm), 2);
        explain.push('Month: ' + m[1] + ' ' + yy);
        text = text.replace(m[0], ' ');
        found = true;
      }
    }
    if (!found) {
      m = firstMatch(B + '(19\\d{2}|20\\d{2})' + B, text);
      if (m) {
        f.date_from = m[1] + '-01-01';
        f.date_to = m[1] + '-12-31';
        explain.push('Year: ' + m[1]);
        text = text.replace(m[0], ' ');
      }
    }
    if (!found && !f.date_from) {
      var words = text.match(/[a-z]+|[ঀ-৿]+/g) || [];
      for (var i = 0; i < words.length; i++) {
        var mon = monthNum(words[i]);
        if (mon) {
          f.month = mon;
          explain.push('Month: ' + words[i] + ' (all years)');
          text = text.replace(new RegExp(B + esc(words[i]) + B), ' ');
          break;
        }
      }
    }

    var countryHit = null, canon;
    for (canon of Object.keys(COUNTRIES)) {
      var multi = findPhrases(text, COUNTRIES[canon]);
      if (multi.length) {
        countryHit = canon;
        multi.forEach(function (p) { text = text.split(p).join(' '); });
        break;
      }
    }
    var countryToks = text.split(SPLIT).filter(function (t) { return t; });
    if (countryHit === null) {
      for (canon of Object.keys(COUNTRIES)) {
        var singles = COUNTRIES[canon].filter(function (a) { return a.indexOf(' ') === -1; });
        for (var t = 0; t < countryToks.length; t++) {
          var tok = countryToks[t];
          if (tok && singles.some(function (a) { return tokenMatches(tok, a); })) {
            countryHit = canon;
            text = text.replace(new RegExp('(?<!\\S)' + esc(tok) + '(?!\\S)'), ' ');
            break;
          }
        }
        if (countryHit) break;
      }
    }
    var countryFuzzyNote = '';
    if (countryHit === null) {
      var countryCatalogue = Object.keys(COUNTRIES).map(function (c) { return [c, COUNTRIES[c]]; });
      for (var ti = 0; ti < countryToks.length; ti++) {
        var ctok = countryToks[ti];
        if (!ctok || has(STOP, ctok)) continue;
        var fuzzy = fuzzyPickAlias(ctok, countryCatalogue);
        if (fuzzy) {
          countryHit = fuzzy[0];
          countryFuzzyNote = " (read '" + ctok + "' as '" + fuzzy[1] + "')";
          text = text.replace(new RegExp('(?<!\\S)' + esc(ctok) + '(?!\\S)'), ' ');
          break;
        }
      }
    }
    if (countryHit) { f.country = countryHit; explain.push('Country: ' + countryHit + countryFuzzyNote); }

    Object.keys(CONCEPTS).forEach(function (name) {
      var aliases = CONCEPTS[name];
      var mt = findPhrases(text, aliases);
      if (mt.length) {
        concepts.push([name, aliases]);
        mt.forEach(function (p) { text = text.split(p).join(' '); });
      }
    });
    var conceptCatalogue = Object.keys(CONCEPTS).map(function (c) { return [c, CONCEPTS[c]]; });
    var fuzzyTopicNotes = {};
    allTokens(text).forEach(function (tok) {
      if (has(STOP, tok) || Array.from(tok).length <= 1) return;
      var hit = null;
      for (var name of Object.keys(CONCEPTS)) {
        var al = CONCEPTS[name];
        if (al.some(function (a) { return a.indexOf(' ') === -1 && (tokenMatches(tok, a) || tok === a); })) {
          hit = name; break;
        }
      }
      if (!hit) {
        var fuzzy = fuzzyPickAlias(tok, conceptCatalogue);
        if (fuzzy) {
          hit = fuzzy[0];
          fuzzyTopicNotes[hit] = " (read '" + tok + "' as '" + fuzzy[1] + "')";
        }
      }
      if (hit) {
        if (!concepts.some(function (c) { return c[0] === hit; })) concepts.push([hit, CONCEPTS[hit]]);
      } else {
        free.push(tok);
      }
    });

    concepts.forEach(function (c) { explain.push('Topic: ' + c[0] + (fuzzyTopicNotes[c[0]] || '')); });
    if (free.length) explain.push('Searching for: ' + free.join(', '));
    return { filters: f, concepts: concepts, free: free, explain: explain };
  }

  function buildIndex(raw) {
    var cols = raw.columns;
    var rows = raw.incidents.map(function (arr) {
      var d = {};
      cols.forEach(function (c, i) { d[c] = arr[i]; });
      d.sources = d.sources || [];
      d.search_text = norm([d.title, d.country, d.attacker, d.group_name, d.target, d.impact, ''].join(' | '));
      return d;
    });
    rows.sort(function (a, b) {
      if (a.date_iso !== b.date_iso) return a.date_iso < b.date_iso ? 1 : -1;
      return a.id < b.id ? -1 : (a.id > b.id ? 1 : 0);
    });
    return rows;
  }

  function candidates(rows, f) {
    return rows.filter(function (r) {
      var d = r.date_iso || '';
      if (f.date_from && !(d >= f.date_from)) return false;
      if (f.date_to && !(d <= f.date_to)) return false;
      if (f.month && (d.length < 7 || +d.slice(5, 7) !== f.month)) return false;
      if (f.day && (d.length < 10 || +d.slice(8, 10) !== f.day)) return false;
      return true;
    });
  }

  function rowMatches(r, f, concepts, free) {
    var text = r.search_text;
    if (f.country) {
      var aliases = has(COUNTRIES, f.country) ? COUNTRIES[f.country] : [f.country.toLowerCase()];
      if (norm(r.country) !== f.country.toLowerCase() &&
          !aliases.some(function (a) { return aliasInText(a, text); })) return false;
    }
    for (var i = 0; i < f.emails.length; i++) if (text.indexOf(f.emails[i]) === -1) return false;
    var digits = text.replace(/\D/g, '');
    for (i = 0; i < f.phones.length; i++) if (digits.indexOf(f.phones[i]) === -1) return false;
    for (i = 0; i < concepts.length; i++) {
      if (!concepts[i][1].some(function (a) { return aliasInText(a, text); })) return false;
    }
    for (i = 0; i < free.length; i++) if (!aliasInText(free[i], text)) return false;
    return true;
  }

  function pack(question, parsed, rows, relaxed, missing, limit, offset) {
    var explain = parsed.explain.slice();
    if (relaxed) explain.push(relaxed);
    if (missing) explain.push(missing);
    var results = rows.slice(offset, offset + limit).map(function (r) {
      return { id: r.id, date: r.date_iso, date_text: r.date_text, title: r.title, country: r.country,
        attacker: r.attacker, target: r.target, impact: r.impact, status: r.status,
        source_url: r.source_url, sources: r.sources };
    });
    return { question: question, understood: explain, total: rows.length, offset: offset, limit: limit, results: results };
  }

  function search(rows, question, opts) {
    opts = opts || {};
    var limit = opts.limit || 50, offset = opts.offset || 0;
    var parsed = parseQuery(question);
    var f = parsed.filters, concepts = parsed.concepts.slice(), free = parsed.free.slice();
    var ex = opts.extra, relaxed = '', missing = '';
    if (ex) {
      if (ex.country) { f.country = ex.country; parsed.explain.push('Country (filter): ' + ex.country); }
      if (ex.date_from) { f.date_from = ex.date_from; parsed.explain.push('From: ' + ex.date_from); }
      if (ex.date_to) { f.date_to = ex.date_to; parsed.explain.push('To: ' + ex.date_to); }
      (ex.topics || []).forEach(function (topic) {
        if (has(CONCEPTS, topic) && !concepts.some(function (c) { return c[0] === topic; })) {
          concepts.push([topic, CONCEPTS[topic]]);
          parsed.explain.push('Topic (filter): ' + topic);
        }
      });
    }
    var has_any = !!(f.country || f.date_from || f.day || f.month || f.emails.length || f.phones.length ||
                     concepts.length || free.length);
    if (!has_any) return pack(question, parsed, candidates(rows, f), '', '', limit, offset);

    var matched = [];
    var vocab = null;
    var triedFuzzy = {};
    var attempts = 2 * free.length + concepts.length + 1;
    for (var i = 0; i < attempts; i++) {
      matched = candidates(rows, f).filter(function (r) { return rowMatches(r, f, concepts, free); });
      if (matched.length || (!concepts.length && !free.length)) break;
      // Before dropping the weakest free word, see if it's just a typo/variant of a real word
      // in the database, and search for that instead.
      var corrected = false;
      if (free.length) {
        var idx = free.length - 1;
        if (!triedFuzzy[idx]) {
          triedFuzzy[idx] = true;
          if (!vocab) vocab = vocabulary(rows);
          var fix = fuzzyCorrect(free[idx], vocab);
          if (fix) {
            relaxed = "No exact match for '" + free[idx] + "', so it was read as '" + fix + "'.";
            free[idx] = fix;
            corrected = true;
          }
        }
      }
      if (corrected) continue;
      if (free.length) {
        relaxed = "No exact match, so the word '" + free.pop() + "' was dropped.";
        var kept = {};
        Object.keys(triedFuzzy).forEach(function (k) { if (+k < free.length) kept[k] = true; });
        triedFuzzy = kept;
      } else if (concepts.length) {
        relaxed = "No exact match, so the topic '" + concepts.pop()[0] + "' was dropped.";
      } else {
        break;
      }
    }
    if (!matched.length && f.emails.length) {
      missing = 'This database has no such email address. Emails are not collected separately, so they can only be found when they appear in a title or source.';
    } else if (!matched.length && f.phones.length) {
      missing = 'This database has no such phone number. Phone numbers are not collected separately.';
    } else if (!matched.length && f.country) {
      missing = 'No matching records for ' + f.country + ' in the database.';
    }
    return pack(question, parsed, matched, relaxed, missing, limit, offset);
  }

  var api = { norm: norm, parseQuery: parseQuery, buildIndex: buildIndex, search: search, topics: Object.keys(CONCEPTS) };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.CWSearch = api;
})(typeof window !== 'undefined' ? window : globalThis);
