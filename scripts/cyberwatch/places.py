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
}


# One label per country, so "US" and "United States" are not counted as two countries.
CANON = {"USA": "US", "United States": "US", "United Kingdom": "UK", "Britain": "UK", "England": "UK"}
