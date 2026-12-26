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