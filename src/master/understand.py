"""Step 1 of the master agent: understand the shopper.

A message in English, Arabic or Franco-Arabic goes to Gemini and comes back
as a clean, structured request in English. We never trust the answer blindly:
clean_request() checks every value again, so nothing invented reaches the
catalog search.
"""

import math
import re

WANTS = ["tops", "bottoms", "shoes", "dress"]
GENDERS = ["Men", "Women", "Boys", "Girls"]
OCCASIONS = ["wedding", "gym", "college", "work", "eid", "party", "travel", "casual"]
LANGUAGES = ["en", "ar", "franco"]

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# A number, optionally followed by k or the Arabic word for thousand (2k, 1.5k, 2 الف).
# (?!\w) stops words like الفستان or kurta from being read as a thousand.
THOUSAND = re.compile(
    r"(\d+(?:\.\d+)?)\s*(k(?!\w)|(?:ألف|الف|آلاف|الاف)(?!\w))?", re.IGNORECASE
)

SYSTEM = (
    "You are the request parser of an AI fashion stylist for a clothing marketplace. "
    "The shopper writes in English, Arabic or Franco-Arabic (Arabic written with Latin "
    "letters and numbers). Examples of Franco-Arabic: 3ayez means I want, gazma means "
    "shoes, azra2 means blue, ta7t means under, lel means for. "
    "Return JSON only, in the given shape.\n"
    "language: the language the shopper wrote in: en, ar or franco.\n"
    "query_en: a short English search phrase for what the shopper wants, without the price.\n"
    f"wants: the pieces the shopper wants, only from: {', '.join(WANTS)}. "
    "tops are shirts, t-shirts, blouses, kurtas, hoodies and jackets. "
    "bottoms are trousers, jeans, skirts and shorts. "
    "If the shopper asks for a whole outfit, use tops, bottoms and shoes. "
    "A suit (بدلة) means tops and bottoms. "
    "A dress (فستان) means dress only, never add tops or bottoms with it. "
    "If the shopper names no piece and does not ask for an outfit, return an empty list.\n"
    f"occasion: only one of: {', '.join(OCCASIONS)}. Pick the closest one "
    "(university and school mean college, sports and workout mean gym, office means work). "
    "If none fits, return null.\n"
    f"gender: {', '.join(GENDERS)} or null. Decide in this order, the first rule that applies wins: "
    "1) the shopper says it clearly (رجالي, حريمي, men's, women's, للبنات, للأولاد). "
    "2) the piece itself decides it: a dress, blouse, skirt, abaya or heels means Women. "
    "3) the grammar of the shopper's verb: 3ayez, ayez, عايز, محتاج are masculine so Men; "
    "3ayza, ayza, عايزة, محتاجة are feminine so Women. "
    "4) otherwise null. English has no verb gender, so in English use null unless rule 1 or 2 applies.\n"
    "Prices are numbers in EGP. Convert written amounts to digits: "
    "2k means 2000, 1.5k means 1500, ألفين means 2000, ميتين means 200, خمسمية means 500, "
    "ألف means 1000. "
    "min_price: the least the shopper wants to pay for one piece "
    "(above, over, from, فوق, أكتر من; for a range like من 500 لـ 1000 it is 500), or null. "
    "max_price: the most the shopper will pay for one piece "
    "(under, up to, at most, ta7t, أقل من, بحد أقصى, or a plain budget for a single piece like بـ 800; "
    "for a range like between 500 and 1000 it is 1000), or null. "
    "total_budget: the most the shopper will pay for the whole outfit. Use it when the shopper wants "
    "several pieces or an outfit (طقم, outfit, لبس كامل) and gives one amount without saying "
    "each or per piece (كل قطعة, each, per piece). If the amount is per piece, use max_price instead. "
    "Otherwise null. A price with no clear amount is null.\n"
    "colors: English color names, or an empty list."
)

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "language": {"type": "STRING", "enum": LANGUAGES},
        "query_en": {"type": "STRING"},
        "wants": {"type": "ARRAY", "items": {"type": "STRING", "enum": WANTS}},
        "occasion": {"type": "STRING", "enum": OCCASIONS, "nullable": True},
        "gender": {"type": "STRING", "enum": GENDERS, "nullable": True},
        "min_price": {"type": "NUMBER", "nullable": True},
        "max_price": {"type": "NUMBER", "nullable": True},
        "total_budget": {"type": "NUMBER", "nullable": True},
        "colors": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["language", "query_en", "wants"],
}


def _as_list(value):
    return value if isinstance(value, list) else []


def _pick(value, allowed):
    """Return the allowed option that matches `value` (ignoring case), else None."""
    if isinstance(value, str):
        for option in allowed:
            if value.strip().lower() == option.lower():
                return option
    return None


def parse_price(value):
    """Turn 2000, '2000 EGP', '2,000', '٢٠٠٠', '2k' or '2 الف' into a number.

    Anything else gives None. Words like ميتين are converted by Gemini, not here.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        text = value.translate(ARABIC_DIGITS).replace(",", "")
        match = THOUSAND.search(text)
        if not match:
            return None
        number = float(match.group(1))
        if match.group(2):
            number *= 1000
    else:
        return None
    if not math.isfinite(number) or number <= 0:
        return None
    return int(number) if number == int(number) else number


def clean_request(raw):
    """Check every value of Gemini's answer again and keep only what is valid."""
    if not isinstance(raw, dict):
        raw = {}

    query = raw.get("query_en")
    query = query.strip() if isinstance(query, str) else ""

    wants = []
    for item in _as_list(raw.get("wants")):
        if isinstance(item, str):
            item = item.strip().lower()
            if item in WANTS and item not in wants:
                wants.append(item)

    colors = []
    for color in _as_list(raw.get("colors")):
        if isinstance(color, str):
            color = color.strip().lower()
            if color and color not in colors:
                colors.append(color)

    min_price = parse_price(raw.get("min_price"))
    max_price = parse_price(raw.get("max_price"))
    if min_price is not None and max_price is not None and min_price > max_price:
        min_price, max_price = max_price, min_price

    return {
        "language": _pick(raw.get("language"), LANGUAGES) or "en",
        "query_en": query,
        "wants": wants,
        "occasion": _pick(raw.get("occasion"), OCCASIONS),
        "gender": _pick(raw.get("gender"), GENDERS),
        "min_price": min_price,
        "max_price": max_price,
        "total_budget": parse_price(raw.get("total_budget")),
        "colors": colors,
    }


def understand(llm, message):
    """Understand one shopper message. `llm` is any object with a json() method."""
    message = (message or "").strip()
    if not message:
        raise ValueError("The shopper's message is empty.")
    raw = llm.json(SYSTEM, message, SCHEMA)
    request = clean_request(raw)
    if not request["query_en"]:
        request["query_en"] = message
    return request