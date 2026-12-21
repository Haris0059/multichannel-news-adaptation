import re
from decimal import Decimal

from name_tables import ALIASES, TRANSLATIONS

FOLD = str.maketrans("čćšžđ", "ccszd")

MONTH_FORMS = {
    1: "january jan januar januara januaru januarom "
    "sijecanj sijecnja sijecnju sijecnjem",
    2: "february feb februar februara februaru februarom "
    "veljaca veljace veljaci veljacu veljacom",
    3: "march mar mart marta martu martom ozujak ozujka ozujku ozujkom",
    4: "april apr aprila aprilu aprilom travanj travnja travnju travnjem",
    5: "may maj maja maju majem svibanj svibnja svibnju svibnjem",
    6: "june jun juni juna junu junom lipanj lipnja lipnju lipnjem",
    7: "july jul juli jula julu julom srpanj srpnja srpnju srpnjem",
    8: "august aug augusta augustu augustom avgust avg avgusta avgustu avgustom "
    "kolovoz kolovoza kolovozu kolovozom",
    9: "september sep sept septembar septembra septembru septembrom "
    "rujan rujna rujnu rujnom",
    10: "october oct oktobar okt oktobra oktobru oktobrom "
    "listopad listopada listopadu listopadom",
    11: "november nov novembar novembra novembru novembrom "
    "studeni studenog studenoga studenom",
    12: "december dec decembar decembra decembru decembrom "
    "prosinac prosinca prosincu prosincem",
}
MONTHS = {form: month for month, forms in MONTH_FORMS.items() for form in forms.split()}
DATE_FILLERS = {"st", "nd", "rd", "th", "of", "from", "od"}

# "bilion" is left out: in Bosnian it means 10^12, not the English billion.
NUMBER_FORMS = {
    0: "zero nula",
    1: "one jedan jedna jedno jednu jednog jednoj jednom",
    2: "two dva dvije dvoje dvojica",
    3: "three tri troje trojica",
    4: "four cetiri cetvoro cetvero cetvorica",
    5: "five pet petoro petero petorica",
    6: "six sest sestoro sestero sestorica",
    7: "seven sedam sedmoro sedmero sedmorica",
    8: "eight osam osmoro osmero osmorica",
    9: "nine devet devetoro devetero devetorica",
    10: "ten deset desetoro desetero desetorica",
    11: "eleven jedanaest",
    12: "twelve dvanaest",
    13: "thirteen trinaest",
    14: "fourteen cetrnaest",
    15: "fifteen petnaest",
    16: "sixteen sesnaest",
    17: "seventeen sedamnaest",
    18: "eighteen osamnaest",
    19: "nineteen devetnaest",
    20: "twenty dvadeset",
    30: "thirty trideset",
    40: "forty cetrdeset",
    50: "fifty pedeset",
    60: "sixty sezdeset",
    70: "seventy sedamdeset",
    80: "eighty osamdeset",
    90: "ninety devedeset",
    100: "hundred hundreds sto stotina stotinu stotine stotini",
    200: "dvjesto dvjesta dvesta",
    300: "tristo trista",
    400: "cetiristo",
    500: "petsto",
    600: "seststo",
    700: "sedamsto",
    800: "osamsto",
    900: "devetsto",
    1_000: "thousand thousands hiljada hiljadu hiljade hiljadi "
    "tisuca tisucu tisuce tisuci",
    1_000_000: "million millions milion miliona milione milioni "
    "milijun milijuna milijune milijuni",
    1_000_000_000: "billion billions milijarda milijarde milijardu milijardi",
}
NUMBER_WORDS = {
    form: value for value, forms in NUMBER_FORMS.items() for form in forms.split()
}
NUMBER_CONNECTORS = {"i", "and", "a"}

CASE_ENDINGS = ("om", "em", "og", "oj", "a", "e", "i", "u", "o")

# Left out of names, so "Faculty of Law" and "Fakultet za pravo" differ only in language.
NAME_FILLERS = {
    *("of", "the", "for", "and", "in", "at"),
    *("i", "u", "za", "na", "o", "s", "sa"),
}

TIME_PART = re.compile(
    r"(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?"
    r"\s*(?:h|hrs|sat[ai]?|casova|casa|o'?clock)?\.?"
)


def fold(text):
    return text.lower().translate(FOLD)


def parse_date_part(text, month_known=False):
    numbers = []
    month = None
    for token in re.findall(r"\d+|[^\W\d_]+", fold(text)):
        if token.isdigit():
            numbers.append(token)
        elif token in MONTHS:
            month = MONTHS[token]
        elif token not in DATE_FILLERS:
            return None

    small = [int(n) for n in numbers if len(n) <= 2]
    years = [int(n) for n in numbers if len(n) == 4]
    if len(small) + len(years) != len(numbers) or len(years) > 1:
        return None

    year = years[0] if years else None
    day = None
    if month is None and not (month_known and len(small) == 1):
        if len(small) == 3 and year is None:
            day, month, year = small[0], small[1], 2000 + small[2]
        elif len(small) == 2:
            day, month = small
        elif len(small) == 1 and year is not None:
            month = small[0]
        elif len(small) == 1:
            day = small[0]
        elif small:
            return None
    elif len(small) == 1:
        day = small[0]
    elif small:
        return None

    if year is None and month is None and day is None:
        return None
    if (month and not 1 <= month <= 12) or (day and not 1 <= day <= 31):
        return None
    return year, month, day


def normalize_date(text):
    text = text.strip()

    academic = re.fullmatch(r"(\d{4})\s*[/–—-]\s*(\d{4}|\d{2})\.?", text)
    if academic:
        start = int(academic[1])
        end = int(academic[2])
        if end < 100:
            end += start - start % 100
        if end > start:
            return {"start": (start, None, None), "end": (end, None, None)}

    iso = re.fullmatch(r"(\d{4})-(\d{2})(?:-(\d{2}))?", text)
    if iso:
        day = int(iso[3]) if iso[3] else None
        parsed = (int(iso[1]), int(iso[2]), day)
        return {"start": parsed, "end": parsed}

    parts = re.split(r"\s*[-–—]\s*|\s+(?:to|do)\s+", text)
    if len(parts) == 1:
        parsed = parse_date_part(text)
        return {"start": parsed, "end": parsed} if parsed else None
    if len(parts) != 2:
        return None

    left = parse_date_part(parts[0])
    if left is None:
        return None
    right = parse_date_part(parts[1], month_known=left[1] is not None)
    if right is None:
        return None

    start = (left[0] or right[0], left[1] or right[1], left[2])
    end = (right[0] or left[0], right[1] or left[1], right[2])
    return {"start": start, "end": end}


def parse_digits(text, lang):
    text = re.sub(r"\s", "", text)
    if "," in text and "." in text:
        decimal = text[max(text.rfind(","), text.rfind("."))]
    else:
        decimal = "," if lang == "bs" else "."

    whole, fraction = text, "0"
    if text.count(decimal) == 1:
        whole, fraction = text.split(decimal)
    return Decimal(f"{re.sub(r'[.,]', '', whole)}.{fraction or '0'}")


def parse_number_words(text):
    tokens = [t for t in re.split(r"[\s-]+", text) if t not in NUMBER_CONNECTORS]
    if not tokens or not all(t in NUMBER_WORDS for t in tokens):
        return None

    total = current = 0
    for token in tokens:
        value = NUMBER_WORDS[token]
        if value >= 1_000:
            total += (current or 1) * value
            current = 0
        elif value == 100:
            current = (current or 1) * value
        else:
            current += value
    return Decimal(total + current)


def normalize_number(text, lang):
    text = fold(text).strip().rstrip(".").strip()

    match = re.fullmatch(r"(\d[\d.,\s]*?)\s*([^\d]*)", text)
    if match:
        value = parse_digits(match[1], lang)
        for word in match[2].split():
            if NUMBER_WORDS.get(word, 0) < 100:
                return None
            value *= NUMBER_WORDS[word]
    else:
        value = parse_number_words(text)
        if value is None:
            return None

    return int(value) if value == value.to_integral_value() else float(value)


# Strips suffixes only, so a real spelling change still differs: Skeledzija is not
# Skeledžija. Repeated because stems like Adem end in a suffix themselves.
def stem_word(word):
    while True:
        for ending in CASE_ENDINGS:
            if word.endswith(ending) and len(word) - len(ending) >= 2:
                word = word[: -len(ending)]
                break
        else:
            return word


# "IBU’s" and "IBU's" are both IBU, but D'Annunzio keeps its apostrophe.
def clean_name(text):
    return re.sub(r"'s\b", "", text.replace("’", "'"))


def name_forms(text):
    exact = " ".join(clean_name(text).lower().split())
    return {"exact": exact, "stem": " ".join(stem_word(w) for w in exact.split())}


ENGLISH_STEMS = {
    stem_word(form): [stem_word(word) for word in english.split()]
    for english, forms in TRANSLATIONS.items()
    for form in forms.split()
}


# Names only need the case endings, but translated words also come in the plural
# (medicinskih) and with k turned into c (biblioteci).
def english_stems(word):
    stem = stem_word(word)
    plural = stem_word(re.sub(r"(?:ih|im|ima|ama)$", "", word))
    for form in (stem, plural, re.sub(r"c$", "k", stem)):
        if form in ENGLISH_STEMS:
            return ENGLISH_STEMS[form]
    return [stem]


def name_stems(text):
    """Pair each word of an organisation or place name with its English stems."""
    # a case ending after an abbreviation is hyphenated (IBU-a, BiH-u)
    text = re.sub(
        r"\b([A-ZČĆŠŽĐ][A-Za-zČĆŠŽĐčćšžđ]*[A-ZČĆŠŽĐ])-[a-zčćšžđ]+\b",
        r"\1",
        clean_name(text),
    )
    words = re.findall(r"\w+(?:['.]\w+)*", text.lower())
    kept = [w for w in words if w not in NAME_FILLERS] or words
    return [(word, english_stems(word)) for word in kept]


def all_stems(words):
    return {stem for _, stems in words for stem in stems}


ALIAS_STEMS = [
    (all_stems(name_stems(alias)), alias_id)
    for alias_id, aliases in ALIASES.items()
    for alias in aliases
]


# An alias counts inside a longer name (IBU Library), but only as adjacent words:
# the University of East Sarajevo is not the University of Sarajevo.
def replace_aliases(words):
    for alias, alias_id in ALIAS_STEMS:
        for i in range(len(words) - len(alias) + 1):
            end = i + len(alias)
            if all_stems(words[i:end]) == alias:
                words = [*words[:i], (alias_id, [alias_id]), *words[end:]]
                break
    return words


# Word order is dropped because it changes in translation: Sarajevo Canton is
# Kanton Sarajevo.
def normalize_name(text):
    words = replace_aliases(name_stems(text))
    if not words:  # only symbols, nothing to compare
        return None
    return {
        "exact": " ".join(sorted({word for word, _ in words})),
        "stem": " ".join(sorted(all_stems(words))),
    }


def parse_time_part(text):
    match = TIME_PART.fullmatch(text.strip())
    if not match:
        return None
    hour, minute = int(match[1]), int(match[2] or 0)
    meridiem = match[3][0] if match[3] else None
    return (hour, minute, meridiem) if minute < 60 else None


# "open" marks a time with no AM/PM and an hour of 1 to 12, which can mean either
# half of the day: "5 sati" is usually 17:00. Compare lets these shift by 12 hours.
def normalize_time(text):
    text = re.sub(r"^(?:od|from)\s+", "", fold(text).strip())
    parts = re.split(r"\s*[-–—]\s*|\s+(?:do|to|until)\s+", text)
    if len(parts) > 2:
        return None
    parsed = [parse_time_part(part) for part in parts]
    if None in parsed:
        return None

    # A marker on the end time covers the start too: "9-11 AM".
    last_meridiem = parsed[-1][2]
    minutes, open_hours = [], []
    for hour, minute, meridiem in parsed:
        meridiem = meridiem or last_meridiem
        if meridiem:
            if not 1 <= hour <= 12:
                return None
            hour = hour % 12 + (12 if meridiem == "p" else 0)
        elif hour > 23:
            return None
        minutes.append(hour * 60 + minute)
        open_hours.append(meridiem is None and 1 <= hour <= 12)
    return {"start": minutes[0], "end": minutes[-1], "open": all(open_hours)}


def normalize(text, fact_type, lang):
    if fact_type == "DATE":
        return normalize_date(text)
    if fact_type == "NUMBER":
        return normalize_number(text, lang)
    if fact_type == "PERSON":
        return name_forms(text)
    if fact_type in ("ORG", "LOC"):
        return normalize_name(text)
    if fact_type == "TIME":
        return normalize_time(text)
    raise ValueError(f"unknown fact type: {fact_type}")
