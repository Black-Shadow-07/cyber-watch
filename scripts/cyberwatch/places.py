"""Country names, nationalities and place-name checks used by the filter and field extraction."""

import re


BD_NAME_RE = re.compile(r"\b(Bangladesh\w*|Bangla|Dhaka|Chattogram|Chittagong|Khulna|Rajshahi|Sylhet|Barishal|Barisal|Rangpur|"
                        r"Mymensingh|Cumilla|Comilla|Narayanganj|Gazipur|Bogura|Bogra|bKash|Nagad|Sonali Bank|Teletalk|"
                        r"Grameenphone|Banglalink|BTRC|BGD e-?GOV|gov\.bd)\b", re.I)


MM_NAME_RE = re.compile(r"\b(Myanmar|Burma|Burmese|Yangon|Naypyidaw|Nay Pyi Taw|Mandalay)\b", re.I)


COUNTRIES = [
    "Afghanistan", "Albania", "Algeria", "Argentina", "Armenia", "Australia", "Austria",
    "Azerbaijan", "Bangladesh", "Myanmar", "Belarus", "Belgium", "Brazil", "Bulgaria", "Canada", "Chile",
    "China", "Colombia", "Croatia", "Cyprus", "Czech Republic", "Denmark", "Egypt", "Estonia",
    "Finland", "France", "Georgia", "Germany", "Ghana", "Greece", "Hungary", "India",
    "Indonesia", "Iran", "Iraq", "Ireland", "Israel", "Italy", "Japan", "Jordan", "Kenya",
    "Latvia", "Lebanon", "Lithuania", "Malaysia", "Mexico", "Moldova", "Morocco", "Nepal",
    "Netherlands", "New Zealand", "Nigeria", "North Korea", "Norway", "Pakistan", "Philippines",
    "Poland", "Portugal", "Qatar", "Romania", "Russia", "Saudi Arabia", "Serbia", "Singapore",
    "Slovakia", "Slovenia", "South Africa", "South Korea", "Spain", "Sri Lanka", "Sweden",
    "Switzerland", "Syria", "Taiwan", "Thailand", "Tunisia", "Turkey", "Ukraine",
    "United Arab Emirates", "United Kingdom", "UK", "Britain", "England", "United States", "US", "USA", "Vietnam",
    "Yemen",
    # added 27 Dec 2026: "Libya" was missing, so its news counted for the paper's own country
    "Angola", "Bahrain", "Benin", "Bhutan", "Bolivia", "Bosnia", "Botswana", "Brunei", "Burkina Faso", "Cambodia", "Cameroon",
    "Costa Rica", "Cuba", "Dominican Republic", "Ecuador", "El Salvador", "Ethiopia", "Fiji", "Guatemala", "Haiti", "Honduras",
    "Hong Kong", "Iceland", "Ivory Coast", "Jamaica", "Kazakhstan", "Kosovo", "Kuwait", "Kyrgyzstan", "Laos", "Libya",
    "Luxembourg", "Madagascar", "Malawi", "Maldives", "Mali", "Malta", "Mauritius", "Mongolia", "Montenegro", "Mozambique",
    "Namibia", "Nicaragua", "Niger", "North Macedonia", "Oman", "Palestine", "Panama", "Papua New Guinea", "Paraguay", "Peru",
    "Rwanda", "Senegal", "Sierra Leone", "Somalia", "Sudan", "Tajikistan", "Tanzania", "Togo", "Trinidad and Tobago",
    "Turkmenistan", "Uganda", "Uruguay", "Uzbekistan", "Venezuela", "Zambia", "Zimbabwe",
]


# Adjective forms ("Canadian" -> Canada), used when the country name itself is not in the text.
DEMONYMS = {
    "Burmese": "Myanmar", "Afghan": "Afghanistan", "Albanian": "Albania", "Algerian": "Algeria", "Argentine": "Argentina",
    "Armenian": "Armenia", "Australian": "Australia", "Austrian": "Austria", "Azerbaijani": "Azerbaijan",
    "Bangladeshi": "Bangladesh", "Belarusian": "Belarus", "Belgian": "Belgium", "Brazilian": "Brazil",
    "Bulgarian": "Bulgaria", "Canadian": "Canada", "Chilean": "Chile", "Chinese": "China",
    "Colombian": "Colombia", "Croatian": "Croatia", "Cypriot": "Cyprus", "Czech": "Czech Republic",
    "Danish": "Denmark", "Egyptian": "Egypt", "Estonian": "Estonia", "Finnish": "Finland",
    "French": "France", "German": "Germany", "Ghanaian": "Ghana", "Greek": "Greece",
    "Hungarian": "Hungary", "Indian": "India", "Indonesian": "Indonesia", "Iranian": "Iran",
    "Iraqi": "Iraq", "Irish": "Ireland", "Israeli": "Israel", "Italian": "Italy", "Japanese": "Japan",
    "Jordanian": "Jordan", "Kazakh": "Kazakhstan", "Kenyan": "Kenya", "Latvian": "Latvia",
    "Lebanese": "Lebanon", "Lithuanian": "Lithuania", "Malaysian": "Malaysia", "Mexican": "Mexico",
    "Moroccan": "Morocco", "Nepali": "Nepal", "Dutch": "Netherlands", "New Zealander": "New Zealand",
    "Nigerian": "Nigeria", "North Korean": "North Korea", "Norwegian": "Norway", "Pakistani": "Pakistan",
    "Filipino": "Philippines", "Polish": "Poland", "Portuguese": "Portugal", "Qatari": "Qatar",
    "Romanian": "Romania", "Russian": "Russia", "Saudi": "Saudi Arabia", "Serbian": "Serbia",
    "Singaporean": "Singapore", "Slovak": "Slovakia", "Slovenian": "Slovenia", "South African": "South Africa",
    "South Korean": "South Korea", "Spanish": "Spain", "Sri Lankan": "Sri Lanka", "Swedish": "Sweden",
    "Swiss": "Switzerland", "Syrian": "Syria", "Taiwanese": "Taiwan", "Thai": "Thailand",
    "Tunisian": "Tunisia", "Turkish": "Turkey", "Ukrainian": "Ukraine", "Emirati": "United Arab Emirates",
    "British": "United Kingdom", "American": "United States", "Vietnamese": "Vietnam", "Yemeni": "Yemen",
    "Libyan": "Libya", "Cambodian": "Cambodia", "Kuwaiti": "Kuwait", "Omani": "Oman", "Bahraini": "Bahrain", "Palestinian": "Palestine",
    "Peruvian": "Peru", "Venezuelan": "Venezuela", "Ecuadorian": "Ecuador", "Ethiopian": "Ethiopia", "Sudanese": "Sudan",
    "Ugandan": "Uganda", "Zambian": "Zambia", "Zimbabwean": "Zimbabwe", "Maldivian": "Maldives", "Bhutanese": "Bhutan",
    "Icelandic": "Iceland", "Uzbek": "Uzbekistan", "Mongolian": "Mongolia", "Cuban": "Cuba",
}


# One label per country, so "US" and "United States" are not counted as two countries.
CANON = {"USA": "US", "United States": "US", "United Kingdom": "UK", "Britain": "UK", "England": "UK"}


# States, provinces and a few capital cities, for headlines that name the place but not the country
# ("Alberta confirms breach" is Canada, "Queensland justice department" is Australia).
REGIONS = {
    "Canada": "Alberta|Ontario|Quebec|Manitoba|Saskatchewan|Nova Scotia|New Brunswick|Newfoundland|Prince Edward Island|"
              "British Columbia|Yukon|Nunavut|Northwest Territories|Ottawa|Toronto|Vancouver|Montreal|Calgary|Edmonton|Winnipeg",
    "Australia": "Queensland|Qld|NSW|New South Wales|Victoria state|Tasmania|South Australia|Western Australia|Northern Territory|"
                 "Canberra|Sydney|Melbourne|Brisbane|Perth|Adelaide",
    "US": "Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Hawaii|Idaho|Illinois|"
          "Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|"
          "Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|"
          "Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Wisconsin|Wyoming|"
          "Washington DC|Washington, D\\.C\\.|Pentagon|Capitol Hill",
    "UK": "Scotland|Scottish Government|Wales|Welsh Government|Northern Ireland|London",
    "India": "Maharashtra|Karnataka|Tamil Nadu|Kerala|Telangana|Andhra Pradesh|Uttar Pradesh|West Bengal|Gujarat|"
             "Rajasthan|Punjab government|Delhi|Mumbai|Bengaluru|Bangalore|Kolkata|Chennai|Hyderabad",
    "Germany": "Bavaria|Berlin|Munich|Frankfurt|Hamburg",
    "Japan": "Tokyo|Osaka|Kyoto|Yokohama",
    "South Korea": "Seoul|Busan|Incheon",
    "Pakistan": "Khyber|Peshawar|Karachi|Lahore|Islamabad|Rawalpindi|Punjab province|Sindh|Balochistan",
    "Nepal": "Kathmandu", "Sri Lanka": "Colombo", "Indonesia": "Jakarta", "Philippines": "Manila",
    "Thailand": "Bangkok", "Vietnam": "Hanoi|Ho Chi Minh City", "Malaysia": "Kuala Lumpur", "Saudi Arabia": "Riyadh|Jeddah",
    "United Arab Emirates": "Dubai|Abu Dhabi", "Iran": "Tehran", "Israel": "Tel Aviv|Jerusalem", "Russia": "Moscow|St Petersburg",
    "Ukraine": "Kyiv|Kiev|Kharkiv|Odesa", "China": "Beijing|Shanghai|Shenzhen|Guangzhou", "Taiwan": "Taipei",
    "Turkey": "Ankara|Istanbul", "Egypt": "Cairo", "Nigeria": "Lagos|Abuja", "Kenya": "Nairobi",
    "South Africa": "Johannesburg|Cape Town|Pretoria", "Mexico": "Mexico City", "Brazil": "São Paulo|Sao Paulo|Rio de Janeiro|Brasília|Brasilia",
    "France": "Paris|Marseille|Lyon", "Italy": "Rome|Milan", "Spain": "Madrid|Barcelona", "Netherlands": "Amsterdam|The Hague|Rotterdam",
    "Belgium": "Brussels", "Sweden": "Stockholm", "Norway": "Oslo", "Denmark": "Copenhagen", "Poland": "Warsaw", "Czech Republic": "Prague",
    "Austria": "Vienna", "Switzerland": "Zurich|Geneva|Bern", "Ireland": "Dublin", "Portugal": "Lisbon", "Greece": "Athens",
    "Romania": "Bucharest", "Hungary": "Budapest", "Finland": "Helsinki", "Estonia": "Tallinn", "Latvia": "Riga", "Lithuania": "Vilnius",
    "New Zealand": "Wellington|Auckland", "Singapore": "Changi",
}
_REGION_RE = [(country, re.compile(r"\b(?:" + names + r")\b")) for country, names in REGIONS.items()]


def region_country(text):
    """The country of the first state, province or capital named in the text, or ""."""
    best = None
    for country, rx in _REGION_RE:
        m = rx.search(text or "")
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), country)
    return best[1] if best else ""
