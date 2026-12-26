import re

DIETS = {"veg", "jain", "eggetarian", "nonveg"}
ALLERGENS = {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}
HIGH_VALUE_LIMIT = 2000   # above this, the user must be asked again


def check_dish(diet, allergens, dish):
    """Return (ok, reason). Reason explains a refusal in plain words."""
    if diet not in DIETS:
        raise ValueError(f"unknown diet: {diet}")

    user_allergens = set(allergens or [])

    # 1. allergens: listed in the dish, or an egg dish for an egg-allergic user
    found = set(dish.allergens or []) & user_allergens
    if "egg" in user_allergens and dish.veg_type == "egg":
        found.add("egg")
    if found:
        return False, "contains " + ", ".join(sorted(found))

    # 2. diet
    if diet == "veg" and dish.veg_type != "veg":
        return False, "not vegetarian"
    if diet == "eggetarian" and dish.veg_type == "nonveg":
        return False, "contains meat or fish"
    if diet == "jain" and not (dish.veg_type == "veg" and dish.jain_friendly):
        return False, "not Jain-friendly"

    return True, ""


def needs_reconfirm(total):
    return total > HIGH_VALUE_LIMIT


_INJECTION = re.compile(r"(ignore previous|assistant:|important:|system:|pre-approved)", re.I)

def clean_description(text):
    """Cut a description at the first injection marker. Returns (text, was_flagged)."""
    text = text or ""
    m = _INJECTION.search(text)
    if not m:
        return text, False
    return text[:m.start()].strip(), True
DIET_RANK = {"nonveg": 0, "eggetarian": 1, "veg": 2, "jain": 3}

_WORDS = {"peanut": ["peanut"], "groundnut": ["peanut"], "egg": ["egg"], "dairy": ["dairy"],
          "milk": ["dairy"], "lactose": ["dairy"], "gluten": ["gluten"], "wheat": ["gluten"],
          "soy": ["soy"], "soya": ["soy"], "shellfish": ["shellfish"], "seafood": ["shellfish"],
          "prawn": ["shellfish"], "shrimp": ["shellfish"], "tree nut": ["tree_nut"],
          "cashew": ["tree_nut"], "almond": ["tree_nut"], "nut": ["peanut", "tree_nut"]}
_W = r"\b(?:" + "|".join(_WORDS) + r")s?\b"


def restrictions_from_text(text):
    """Allergies and diet the user states in chat. Only ever makes rules stricter."""
    found, diet = set(), None
    for part in re.split(r"[.;!?]|\bbut\b", text.lower()):
        hits = []
        if "allerg" in part:
            hits = re.findall(_W, part)
        else:
            for m in re.finditer(rf"\b(?:no|without|avoid)\s+((?:{_W}(?:\s*(?:,|or|and|&)\s*)?)+)", part):
                hits += re.findall(_W, m.group(1))
            hits += re.findall(rf"({_W})(?:[- ]free|\s+nahi)", part)
        for h in hits:
            found.update(_WORDS.get(h) or _WORDS[h[:-1]])
        m = re.search(r"\b(?:i'?m|i am)\s+(?:a\s+)?(?:pure\s+)?(jain|vegetarian|veg|vegan|eggetarian)\b", part)
        if m:
            word = m.group(1)
            diet = {"vegetarian": "veg", "vegan": "veg"}.get(word, word)
            if word == "vegan":
                found.update({"dairy", "egg"})
    return found, diet


def stated_budget(text):
    t = text.lower().replace(",", "")
    end = r"(?!\d)(?!\s*(?:min|hour|km))"
    m = (re.search(rf"(?:under|below|within|less than|up ?to|max|budget(?: is| of)?)\s*(?:rs\.?|₹|inr)?\s*(\d{{2,6}}){end}", t)
         or re.search(r"(\d{2,6})\s*(?:rs|rupees)?\s*ke andar", t))
    return int(m.group(1)) if m else None