import re
from typing import Dict, Optional

HINDI_UNITS: Dict[str, int] = {
    "shunya": 0, "zero": 0,
    "ek": 1, "ik": 1,
    "do": 2, "doon": 2,
    "teen": 3, "tin": 3,
    "chaar": 4, "char": 4,
    "paanch": 5, "panch": 5, "paach": 5,
    "chhe": 6, "che": 6, "cheh": 6, "chhah": 6,
    "saat": 7, "sat": 7,
    "aath": 8, "ath": 8,
    "nau": 9, "no": 9,
    "das": 10,
    "gyarah": 11, "gyara": 11,
    "barah": 12, "bara": 12,
    "terah": 13, "tera": 13,
    "chaudah": 14, "chauda": 14,
    "pandrah": 15, "pandra": 15,
    "solah": 16, "sola": 16,
    "satrah": 17, "satra": 17,
    "atharah": 18, "athara": 18,
    "unnees": 19, "unnis": 19,
    "bees": 20, "bis": 20,
    "ikkees": 21, "ikkis": 21,
    "baees": 22, "bais": 22,
    "tees": 30, "tis": 30,
    "pachchees": 25, "pachees": 25, "pachis": 25, "pachhis": 25,
    "chhabbees": 26, "chhabis": 26,
    "sattaees": 27, "satais": 27,
    "atthaees": 28, "athais": 28,
    "untees": 29, "untis": 29,
    "iktees": 31, "iktis": 31,
    "battees": 32, "battis": 32,
    "taintees": 33, "tentis": 33,
    "chautees": 34, "chautis": 34,
    "paintees": 35, "pentis": 35,
    "chhattees": 36, "chhatis": 36,
    "saintees": 37, "sentis": 37,
    "adtees": 38, "adtis": 38,
    "untaalees": 39, "untalis": 39,
    "chaalees": 40, "chalees": 40, "chalis": 40,
    "iktalees": 41, "iktalis": 41,
    "bayalees": 42, "bayalis": 42,
    "taintalees": 43, "tentalis": 43,
    "chavalees": 44, "chawalis": 44,
    "paintaalees": 45, "paitalis": 45, "pentalis": 45,
    "chhiyalees": 46, "chhiyalis": 46,
    "saintaalees": 47, "sentalis": 47,
    "adtalees": 48, "adtalis": 48,
    "unchaas": 49, "unchas": 49,
    "pachaas": 50, "pachas": 50,
    "ikyavan": 51, "ikyawan": 51,
    "baavan": 52, "bawan": 52,
    "tirpan": 53,
    "chauvan": 54, "chauwan": 54,
    "pachpan": 55,
    "chhappan": 56,
    "sattavan": 57, "satawan": 57,
    "atthavan": 58, "athawan": 58,
    "unsath": 59,
    "saath": 60, "sath": 60,
    "iksath": 61,
    "baasath": 62, "basath": 62,
    "tirsath": 63,
    "chausath": 64,
    "painsath": 65, "pensath": 65,
    "chhiyasath": 66,
    "sadsath": 67, "sarsath": 67,
    "adsath": 68,
    "unhattar": 69,
    "sattar": 70,
    "ikhattar": 71,
    "bahattar": 72,
    "tihattar": 73,
    "chauhattar": 74,
    "pachhattar": 75, "pichattar": 75,
    "chhihattar": 76,
    "sathattar": 77, "satattar": 77,
    "athhattar": 78, "athattar": 78,
    "unasi": 79, "unyaasi": 79,
    "assi": 80, "asee": 80,
    "ikyasi": 81,
    "bayasi": 82,
    "tirasi": 83,
    "chaurasi": 84,
    "pachasi": 85, "pachaasi": 85,
    "chhiyasi": 86,
    "sattasi": 87, "satasi": 87,
    "athasi": 88, "athaasi": 88,
    "navasi": 89, "nawasi": 89,
    "nabbe": 90, "nabbey": 90,
    "ikyanbe": 91, "ikyanve": 91,
    "baanbe": 92, "banve": 92,
    "tiranbe": 93, "tiranve": 93,
    "chauranbe": 94, "chauranve": 94,
    "pachanbe": 95, "pachaanbe": 95, "pachanve": 95,
    "chhiyanbe": 96, "chhiyanve": 96,
    "sattanbe": 97, "sattanve": 97,
    "atthanbe": 98, "atthanve": 98,
    "ninyanbe": 99, "ninyanve": 99,
}

ENGLISH_UNITS: Dict[str, int] = {
    "zero": 0,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

SCALES: Dict[str, int] = {
    "sau": 100, "so": 100, "hundred": 100,
    "hazaar": 1000, "hazar": 1000, "hajaar": 1000, "thousand": 1000,
    "lakh": 100000, "lac": 100000,
}

# Colloquial Indian fractional words (e.g., "dedh sau" = 150, "dhai sau" = 250)
FRACTION_PREFIXES: Dict[str, float] = {
    "sava": 1.25, "sawa": 1.25,
    "dedh": 1.5, "derh": 1.5,
    "dhai": 2.5, "adhaai": 2.5,
}

HALF_PLUS_PREFIXES = {"saadhe", "sadhe", "saade"}

ALL_NUMBER_WORDS = (
    set(HINDI_UNITS)
    | set(ENGLISH_UNITS)
    | set(SCALES)
    | set(FRACTION_PREFIXES)
    | HALF_PLUS_PREFIXES
)


def _lookup_unit(word: str, lang: str) -> Optional[int]:
    if lang == "en":
        if word in ENGLISH_UNITS:
            return ENGLISH_UNITS[word]
        if word in HINDI_UNITS:
            return HINDI_UNITS[word]
    else:
        if word in HINDI_UNITS:
            return HINDI_UNITS[word]
        if word in ENGLISH_UNITS:
            return ENGLISH_UNITS[word]
    return None


def normalize_spoken_number(text: str, lang: str = "hi") -> int:
    """Parse numeric digits or composite Hindi/Hinglish/English spoken numbers into an integer."""
    cleaned = text.lower().strip()
    if not cleaned:
        return 0

    # Handle explicit numeric tokens (e.g. "Rs 1,500", "250/-", "₹500")
    digit_match = re.search(r"(?<![a-z])\d[\d,]*(?:\.\d+)?", cleaned)
    if digit_match:
        raw_num = digit_match.group().replace(",", "")
        val = int(float(raw_num))
        # Handle hybrid forms like "2 sau", "5 hazaar"
        after = cleaned[digit_match.end():].strip().split()
        if after and after[0] in SCALES:
            return val * SCALES[after[0]]
        return val

    tokens = re.findall(r"[a-z]+", cleaned)
    total = 0
    current = 0
    found_number = False
    i = 0

    while i < len(tokens):
        w = tokens[i]

        # Skip "no" when it is English negation rather than Hindi "nau"
        if w == "no" and lang == "en":
            if found_number:
                break
            i += 1
            continue

        # Handle "sava sau" = 125, "dedh sau" = 150, "dhai hazaar" = 2500
        if w in FRACTION_PREFIXES and i + 1 < len(tokens) and tokens[i + 1] in SCALES:
            total += int(FRACTION_PREFIXES[w] * SCALES[tokens[i + 1]])
            found_number = True
            i += 2
            continue

        # Handle "sadhe teen sau" = 350, "sadhe do hazaar" = 2500
        if w in HALF_PLUS_PREFIXES and i + 2 < len(tokens):
            base = _lookup_unit(tokens[i + 1], lang)
            scale = SCALES.get(tokens[i + 2])
            if base is not None and scale is not None:
                total += int((base + 0.5) * scale)
                found_number = True
                i += 3
                continue

        unit_val = _lookup_unit(w, lang)
        if unit_val is not None:
            current += unit_val
            found_number = True
            i += 1
            continue

        if w in SCALES:
            scale_val = SCALES[w]
            if current == 0:
                current = 1
            if scale_val >= 1000:
                total += current * scale_val
                current = 0
            else:
                current *= scale_val
            found_number = True
            i += 1
            continue

        # Stop once we finish a contiguous number phrase (ignoring connector "and"/"aur")
        if found_number and w not in {"and", "aur"}:
            break
        i += 1

    return total + current if found_number else 0
