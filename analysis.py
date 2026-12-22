"""Turn raw alerts into the facts the brief needs. Rules only: nothing here is guessed."""
import json, re
from collections import Counter
from pathlib import Path

SUBSTANCES = json.loads((Path(__file__).parent / "substances.json").read_text("utf-8"))
OTHER = [("contamination", "Bacterial contamination", r"microbiolog|bacteria|contaminated with"),
         ("allergen", "Undeclared fragrance or allergen", r"not mentioned in the list|not indicated (?:in|on) the"),
         ("spf", "Sun protection lower than claimed", r"protection factor|\bspf\b"),
         ("ph", "Dangerously low pH", r"\bph value"),
         ("excess", "Too much of a restricted substance", r"excessive (?:concentration|amount)"),
         ("metal", "Heavy metals", r"\b(?:mercury|cadmium|barium)\b|contains lead\b|concentration of lead\b"),
         ("eye", "Prescription-type eye ingredient", r"cloprostenol"),
         ("food", "Looks like food", r"mistaken for a food")]
CHECKS = {"contamination": "Ask suppliers for a current microbiological test, especially for liquid soaps, shower gels and shampoos.",
          "allergen": "Compare the fragrance supplier’s allergen list with the printed label.",
          "spf": "Ask for the SPF test report behind the number on the pack.",
          "ph": "Ask for the pH of peels and hair-straightening products before listing them.",
          "excess": "Ask for a lab result showing the concentration, not only a declaration.",
          "metal": "Ask for a heavy-metal test on kohl eyeliners, henna and skin-lightening creams.",
          "eye": "Check lash serums for prostaglandin analogues.",
          "food": "Check that packaging can’t be mistaken for food or drink."}


def on_label(a):
    return "according to the list of ingredients" in a["danger"].lower()


def reasons(a):
    """Keys of every reason named in the alert; ['other'] if none is recognised."""
    t = a["danger"].lower()
    keys = [s["key"] for s in SUBSTANCES if re.search(s["alert"], t)]
    keys += [k for k, _, rx in OTHER if re.search(rx, t)]
    if len(keys) > 1 and "excess" in keys and "contamination" in keys and "excessive concentration" not in t:
        keys.remove("excess")
    return keys or ["other"]


def label(key, field="label"):
    for s in SUBSTANCES:
        if s["key"] == key:
            return s[field]
    return dict((k, l) for k, l, _ in OTHER).get(key, "Other reason")


def action(key):
    for s in SUBSTANCES:
        if s["key"] == key:
            return s["action"]
    return CHECKS.get(key)


def measures(a):
    """[(measure, date in force or None)]"""
    out = []
    for m, d in re.findall(r"Category of measure\(s\):\s*(.*?)\s*Date of entry into force:\s*(\d\d/\d\d/\d{4}|Unknown)", a["measures"]):
        out.append((m.rstrip("."), None if d == "Unknown" else d))
    return out


SHORT = [("Recall", "Recalled from customers"), ("Withdrawal", "Withdrawn from sale"), ("Destruction", "Destroyed"),
         ("Ban on", "Sale banned"), ("Stop of sales", "Sales stopped"), ("Import rejected", "Stopped at the border"),
         ("Removal of this product listing", "Listing removed"), ("Warning", "Warning issued")]


def measure_text(a):
    seen = []
    for m, _ in measures(a):
        t = next((s for p, s in SHORT if m.startswith(p)), m)
        if t not in seen:
            seen.append(t)
    return ", ".join(seen) or "Not stated"


def title(a):
    brand, name = a["brand"], a["name"]
    if brand.lower() in ("", "unknown"):
        brand = ""
    if name.lower() in ("", "unknown"):
        name = ""
    if brand and name.lower().startswith(brand.lower()):
        brand = ""
    return " ".join(x for x in (brand, name) if x) or "Unbranded " + a["product"].lower()


def summary(rows):
    c = Counter(k for a in rows for k in reasons(a))
    return {"n": len(rows), "on_label": sum(map(on_label, rows)), "reasons": c.most_common(),
            "products": Counter(a["product"].lower() for a in rows).most_common(),
            "countries": Counter(a["country"] for a in rows).most_common()}
