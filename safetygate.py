"""Read the EU Safety Gate weekly reports (official XML export)."""
import html, re, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

BASE = "https://ec.europa.eu"
LIST = "/safety-gate-alerts/api/download/weeklyReport/list/xml/en"
FIELDS = {"case": "caseNumber", "published": "publicationDate", "url": "reference",
          "product": "product", "brand": "brand", "name": "name", "model": "type_numberOfModel",
          "batch": "batchNumber", "barcode": "barcode", "risk": "riskType", "danger": "danger",
          "measures": "measures", "country": "notifyingCountry", "origin": "countryOfOrigin",
          "level": "level", "trader": "onlineTrader"}


def get(path, base=BASE, tries=4):
    for n in range(tries):
        try:
            req = urllib.request.Request(base + path, headers={"User-Agent": "cosmetics-recall-brief/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except OSError:
            if n == tries - 1:
                raise
            time.sleep(5 * 2 ** n)


def reports(xml):
    """Newest first: [{ref, date, path}]"""
    out = []
    for w in ET.fromstring(xml).iter("weeklyReport"):
        url = (w.findtext("URL") or "").strip()
        out.append({"ref": w.findtext("reference").strip(),
                    "date": datetime.strptime(w.findtext("publicationDate").strip(), "%d/%m/%Y").date(),
                    "path": re.sub(r"^https?://[^/]+", "", url)})
    return sorted(out, key=lambda r: r["date"], reverse=True)


def clean(s):
    s = re.sub(r"\s+", " ", html.unescape(s or "")).strip()
    return re.sub(r"\s+([.,;])", r"\1", s)


def alerts(xml, ref):
    """(all alerts in the report, the cosmetics ones as dicts)"""
    rows = list(ET.fromstring(xml).iter("notifications"))
    out = []
    for n in rows:
        if "cosmetic" not in (n.findtext("category") or "").lower():
            continue
        a = {k: clean(n.findtext(t)) for k, t in FIELDS.items()}
        digits = a["barcode"].replace(" ", "")
        if digits.isdigit() and len(digits) <= 14:
            a["barcode"] = digits
        a["report"] = ref
        out.append(a)
    return len(rows), out
