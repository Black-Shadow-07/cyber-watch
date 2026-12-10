// Word lists, rules and colours used by the site, in one place. Loaded before every other script.
// Change a list here and every view that uses it follows. (The collector's own rules are in scripts/cyberwatch/.)

// Short words coloured inside the impact text (all matches, whole words, case-insensitive).
const IMPACT_HINTS = ['FBI','warning','warns','hackers','hacker','artificial intelligence','AI','cyberattacks','cyberattack','attacks','attack','ransomware','breach','breached','offline','leak','leaked','exposed','DDoS','defaced','wiped','espionage'];

// Country names and their adjective forms (Canada / Canadian), coloured like the Country row.
const COUNTRY_PAIRS = [['Afghanistan','Afghan'],['Albania','Albanian'],['Algeria','Algerian'],['Argentina','Argentine'],['Armenia','Armenian'],['Australia','Australian'],['Austria','Austrian'],['Azerbaijan','Azerbaijani'],['Bangladesh','Bangladeshi'],['Myanmar','Burmese'],['Belarus','Belarusian'],['Belgium','Belgian'],['Brazil','Brazilian'],['Bulgaria','Bulgarian'],['Canada','Canadian'],['Chile','Chilean'],['China','Chinese'],['Colombia','Colombian'],['Croatia','Croatian'],['Cyprus','Cypriot'],['Czech Republic','Czech'],['Denmark','Danish'],['Egypt','Egyptian'],['Estonia','Estonian'],['Finland','Finnish'],['France','French'],['Germany','German'],['Ghana','Ghanaian'],['Greece','Greek'],['Hungary','Hungarian'],['India','Indian'],['Indonesia','Indonesian'],['Iran','Iranian'],['Iraq','Iraqi'],['Ireland','Irish'],['Israel','Israeli'],['Italy','Italian'],['Japan','Japanese'],['Jordan','Jordanian'],['Kazakhstan','Kazakh'],['Kenya','Kenyan'],['Latvia','Latvian'],['Lebanon','Lebanese'],['Lithuania','Lithuanian'],['Malaysia','Malaysian'],['Mexico','Mexican'],['Morocco','Moroccan'],['Nepal','Nepali'],['Netherlands','Dutch'],['New Zealand','New Zealander'],['Nigeria','Nigerian'],['North Korea','North Korean'],['Norway','Norwegian'],['Pakistan','Pakistani'],['Philippines','Filipino'],['Poland','Polish'],['Portugal','Portuguese'],['Qatar','Qatari'],['Romania','Romanian'],['Russia','Russian'],['Saudi Arabia','Saudi'],['Serbia','Serbian'],['Singapore','Singaporean'],['Slovakia','Slovak'],['Slovenia','Slovenian'],['South Africa','South African'],['South Korea','South Korean'],['Spain','Spanish'],['Sri Lanka','Sri Lankan'],['Sweden','Swedish'],['Switzerland','Swiss'],['Syria','Syrian'],['Taiwan','Taiwanese'],['Thailand','Thai'],['Tunisia','Tunisian'],['Turkey','Turkish'],['Ukraine','Ukrainian'],['United Arab Emirates','Emirati'],['United Kingdom','British'],['United States','American'],['Vietnam','Vietnamese'],['Yemen','Yemeni']];

const COUNTRY_WORDS = COUNTRY_PAIRS.flat();

const GOV_TARGET = /ministry|department|army|navy|air force|armed forces|defen[cs]e|government|agency|parliament|police|authority|military|senate|bank/i;

const DSH_COUNTRIES = ['Bangladesh', 'India', 'Myanmar'];

// Attacker values that are countries. Any other named attacker or group is shown as an organisation or group.
const DSH_ATTACKER_COUNTRIES = ['China', 'Russia', 'Iran', 'North Korea', 'South Korea', 'Ukraine', 'Belarus', 'Pakistan', 'India', 'Bangladesh', 'Myanmar', 'United States', 'US', 'UK', 'Israel', 'Vietnam', 'Turkey', 'Nigeria', 'Brazil', 'Romania', 'Indonesia', 'Saudi Arabia', 'Syria', 'Egypt', 'Germany', 'France', 'Japan', 'Australia', 'Canada', 'Netherlands', 'Poland', 'Singapore', 'Taiwan', 'Thailand', 'Malaysia', 'Philippines', 'Sri Lanka', 'Nepal', 'Kenya', 'Ghana', 'Iraq', 'Yemen', 'Cambodia', 'Hong Kong'];

const DSH_PIE_COLORS = ['#9ee6a0', '#7fd1ff', '#ffc857'];  // Bangladesh, India, Myanmar
const DSH_COLORS = ['#7fd1ff', '#ffc857', '#ff8fa3', '#9ee6a0', '#c9a7ff', '#ffb36b', '#7ee8c7', '#f5f08a'];

const DSH_SEGMENTS = [
  ['Government', 'Military bases & defence', /military|defen[cs]e|army|navy|air force|armed forces|missile|nato|\bbase\b/i],
  ['Government', 'Data centres & government IT', /data cent(er|re)|government (it|network|server|system|database)|federal (system|network)/i],
  ['Government', 'Ministries & departments', /ministry|ministries|department|\bdept\b|agency|agencies|cabinet|secretariat|government|\bgovt\b|federal|embassy|embassies|white house|state department|\bdwp\b|\bun agency\b|united nations|public services?|portal/i],
  ['Government', 'Police & intelligence', /police|intelligence|security service|\bcia\b|\bfbi\b|\bmi5\b|interpol/i],
  ['Government', 'Parliament & elections', /parliament|senate|election|electoral|congress/i],
  ['Government', 'Tax & customs', /\btax\b|revenue|customs|treasury/i],
  ['Public Sector', 'Hospitals & healthcare', /\bhospitals?\b|\bhealth(?:care)?\b|\bmedical\b|\bpharma\w*|\bpatients?\b|\bclinics?\b/i],
  ['Public Sector', 'Public offices & councils', /council|municipal|city hall|local government|public administration/i],
  ['Public Sector', 'Universities & schools', /university|school|college|education|student/i],
  ['Public Sector', 'Transport (airports, rail, ports)', /airport|airline|railway|\brail\b|port authority|transport|shipping|logistics/i],
  ['Public Sector', 'Energy & utilities', /energy|power grid|electric|\boil\b|\bgas\b|utility|utilities|water supply|pipeline|nuclear/i],
  ['Public Sector', 'Public broadcasters & media', /broadcaster|public broadcast|news agency|radio|television|\bnews\b|\bmedia\b|newspaper|\btv\b/i],
  ['Public Sector', 'Postal services', /\bpost\b|postal|courier/i],
  ['Banking', 'Core banking & databases', /core banking|database|customer records/i],
  ['Banking', 'Payment systems & cards', /payment|card network|\bvisa\b|mastercard|swift|shifts/i],
  ['Banking', 'ATMs', /\batms?\b/i],
  ['Banking', 'Fintech & mobile wallets', /fintech|wallet|mobile money|neobank|crypto/i],
  ['Banking', 'Stock exchanges & insurance', /stock exchange|\bsecurities\b|\binsur(?:ance|er)\b|\bcrypto exchange\b/i],
  ['Banking', 'Banks (general)', /\bbanks?\b|\bbanking\b|\bfinancial\b/i],
  ['Commercial', 'Shopping malls & retail', /retail|shopping mall|\bmall\b|supermarket|\bstore\b|\bshop\b/i],
  ['Commercial', 'E-commerce & delivery', /e-?commerce|shopify|online store|delivery app|food delivery/i],
  ['Tech & Telecom', 'Telecom & ISPs', /telecom|\bisp\b|mobile operator|carrier/i],
  ['Tech & Telecom', 'Cloud & software vendors', /software|cloud|saas|technology company|vendor/i],
  ['Tech & Telecom', 'Semiconductors', /semiconductor|\bchip/i],
  ['Private Sector', 'Manufacturing & industry', /manufactur|factory|factories|\bplants?\b|industrial|battery|automaker|production|engineering|construction/i],
  ['Private Sector', 'Law & professional services', /law firms?|lawyers|accounting|consult\w*|audit firm|\bey\b|ernst/i],
  ['Private Sector', 'Food & consumer brands', /\bfood|restaurant|nestl|beverage|coffee|consumer brand/i],
  ['Private Sector', 'Crypto & online services', /\bcrypto|bitcoin|exchange platform|online service|app users|platform users/i],
  ['Private Sector', 'Customers & personal data', /customers?|\busers\b|members|personal data|personal information|households|consumers|people's data|patients/i],
  ['Private Sector', 'Companies (other)', /company|companies|\bfirm\b|\bcorp\b|corporation|\binc\b|\bltd\b|technologies|holdings|\bgroup\b|\bmaker\b|retailer|insurer|business/i]
];

const DSH_MAIN_COLORS = { 'Government': '#ff8fa3', 'Public Sector': '#ffc857', 'Banking': '#7fd1ff', 'Commercial': '#9ee6a0', 'Tech & Telecom': '#c9a7ff', 'Private Sector': '#ffb36b' };

const DSH_SERIOUS_SECTORS = ['Government', 'Banking'];

const DSH_LEVELS = ['LOW', 'GUARDED', 'ELEVATED', 'RED ALERT'];

// Threat level rules: today's serious incidents (last 24 h) against the usual daily count (median of the last 30 days).
const DSH_THREAT = {
  baseDays: 30,     // days used for the usual count
  minDays: 14,      // days with any news needed in those 30 before a level is shown
  redMult: 3, redMin: 5,       // RED ALERT: at least 3x usual and at least 5
  elevMult: 2, elevMin: 2,     // ELEVATED: at least 2x usual and at least 2
  guardMin: 1                  // GUARDED: at least 1; otherwise LOW
};

const DSH_STATUS_COLORS = { Confirmed: '#9ee6a0', Claimed: '#ffc857', Reported: '#7fd1ff', Total: '#c9a7ff' };

const PR_COLOURS = ['#7fd1ff', '#ffc857', '#ff8fa3', '#9ee6a0', '#c9a7ff', '#ffa86b', '#6fd3c4', '#f2a6e0'];

const PR_BADGE = {rising: 'Rising', falling: 'Falling', steady: 'Steady'};

// ---- Country Watch: per-country Analysis and Prediction, built from the stored cards ----
const CW_COUNTRIES = {bd: 'Bangladesh', in: 'India', mm: 'Myanmar'};

const CW_MOTIVE = {Government: 'likely espionage, data theft or service disruption', Hospital: 'likely service disruption for ransom', Finance: 'likely money theft or payment disruption', Education: 'likely data theft', Business: 'likely ransom or data theft'};

const CW_CITIES = {
  Bangladesh: ['Dhaka', 'Chattogram', 'Chittagong', 'Sylhet', 'Khulna', 'Rajshahi', 'Barishal', 'Rangpur'],
  India: ['New Delhi', 'Delhi', 'Mumbai', 'Bengaluru', 'Bangalore', 'Kolkata', 'Chennai', 'Hyderabad', 'Pune', 'Ahmedabad'],
  Myanmar: ['Yangon', 'Naypyidaw', 'Mandalay']
};

// Bangladesh alert: last 7 days of Bangladesh incidents and Bangladesh warnings.
// RED: an attack on government, banks or mobile money, telecom, power, ports or citizens' ID data.
// AMBER: any other Bangladesh incident, or a Bangladesh warning. GREEN: nothing in 7 days.
const BD_CRITICAL = /government|ministry|\bgov\.bd\b|police|army|navy|air force|election|bank|bkash|nagad|rocket|sonali|telecom|teletalk|grameenphone|robi|banglalink|power|electric|grid|gas|port|airport|\bnid\b|national id|passport|birth registration|citizen/i;
