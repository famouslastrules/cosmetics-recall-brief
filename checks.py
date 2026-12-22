"""Stop a bad issue before it goes out. Any problem returned here blocks the send."""
import re
from datetime import date


def problems(m, rows, total, html, today=None):
    today, out = today or date.today(), []
    age = (today - m["date"]).days
    if not 0 <= age <= 10:
        out.append(f"The newest report is {age} days old")
    if total < 10:
        out.append(f"The whole report has {total} alert{'' if total == 1 else 's'}: the download may be incomplete")
    if sum(len(r) for _, r in m["groups"]) != len(rows):
        out.append("Some alerts are missing from the brief")
    if len({a["case"] for a in rows}) != len(rows):
        out.append("The same case appears twice")
    for a in rows:
        if not re.fullmatch(r"https://ec\.europa\.eu/safety-gate-alerts/screen/webReport/alertDetail/\d+", a["url"]):
            out.append(f"{a['case'] or 'An alert'} has no valid link")
        elif f'href="{a["url"]}"' not in html:
            out.append(f"{a['case']} is not linked in the brief")
        if not a["danger"]:
            out.append(f"{a['case']} has no reason given")
    other = dict(m["s"]["reasons"]).get("other", 0)
    if other > max(2, len(rows) * 0.25):
        out.append(f"{other} alerts have a reason the rules don't recognise")
    if len(html) > 100_000:
        out.append("The email is over 100 KB and Gmail would cut it off")
    if re.search(r"\bNone\b|\bnan\b", re.sub(r"<[^>]+>", " ", html)):
        out.append("A blank value reached the text")
    return out


def setup_gaps(cfg, key):
    need = {"BREVO_API_KEY": key, "sender_email": cfg["sender_email"], "brevo_list_id": cfg["brevo_list_id"],
            "postal_address": cfg["postal_address"]}
    return [k for k, v in need.items() if not v]
