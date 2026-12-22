"""Build the email (HTML + text). Every number and name comes straight from the alerts."""
from datetime import date, datetime
from html import escape as e
import analysis as A

RED, INK, SOFT, PINK, LINE = "#b80f3f", "#250a14", "#6b4a56", "#fdeaf0", "#ecd3db"
COUNTRY = {"People's Republic of China": "China", "The Netherlands": "Netherlands",
           "United Kingdom in respect of Northern Ireland": "Northern Ireland (UK)"}


def place(s):
    return COUNTRY.get(s, s) or "Unknown"


def plural(n, one, many=None):
    return f"{n} {one if n == 1 else many or one + 's'}"


def day(d):
    return f"{d.day} {d:%B %Y}"


def subject(s):
    top = [(A.label(k), n) for k, n in s["reasons"][:2]]
    head = plural(s["n"], "cosmetics alert")
    if s["n"] > 2 and sum(n for _, n in top) * 2 >= s["n"]:
        return f"{head} this week: " + ", ".join(f"{l} ({n})" for l, n in top)
    return f"{head} this week"


def old_measures(rows, report_date):
    n = 0
    for a in rows:
        ds = [datetime.strptime(d, "%d/%m/%Y").date() for _, d in A.measures(a) if d]
        n += bool(ds) and (report_date - max(ds)).days > 182
    return n


def groups(rows):
    """Alerts under their first reason, biggest group first."""
    g = {}
    for a in rows:
        g.setdefault(A.reasons(a)[0], []).append(a)
    return sorted(g.items(), key=lambda kv: -len(kv[1]))


def model(rows, report, history):
    """All facts shown in the brief."""
    s = A.summary(rows)
    prev = [w["n"] for w in history if w["ref"] != report["ref"]][:4]
    actions = []
    for k, _ in s["reasons"]:
        t = A.action(k)
        if t and t not in actions:
            actions.append(t)
    return {"s": s, "subject": subject(s), "date": report["date"], "ref": report["ref"], "groups": groups(rows),
            "old": old_measures(rows, report["date"]), "prev_avg": round(sum(prev) / len(prev)) if len(prev) == 4 else None,
            "actions": actions[:4]}


def ids(a):
    out = [f"{l} {a[k]}" for l, k in (("Barcode", "barcode"), ("Model", "model"), ("Batch", "batch")) if a[k] and a[k].lower() != "unknown"]
    return " · ".join(out) or "No barcode or batch given"


def lead(m):
    s = m["s"]
    t = f"EU authorities published {plural(s['n'], 'cosmetics alert')} in the report of {day(m['date'])}."
    if s["on_label"]:
        t += f" {'All' if s['on_label'] == s['n'] else s['on_label']} of them could be spotted by reading the ingredient list."
    if m["prev_avg"] is not None:
        t += f" The four reports before averaged {m['prev_avg']}."
    return t


def old_note(m):
    if m["old"] * 3 < m["s"]["n"] or not m["old"]:
        return ""
    return (f"{m['old']} of the {m['s']['n']} alerts describe action taken more than six months ago. "
            "A new alert isn’t always a new problem, but the product may still be in stock somewhere.")


CREDIT = ("Contains information from the European Commission’s Safety Gate, © European Union, reused under CC BY 4.0. "
          "We selected, shortened and grouped the alerts. This is an independent service, not affiliated with or endorsed by the EU. "
          "It is not legal advice: check the linked alert before you act.")


def email_html(m, cfg):
    p = f'margin:0 0 14px;font:16px/1.55 Arial,Helvetica,sans-serif;color:{INK}'
    h2 = f'margin:30px 0 12px;font:bold 21px/1.2 Arial,Helvetica,sans-serif;color:{INK}'
    acts = "".join(f'<li style="margin:0 0 10px">{e(t)}</li>' for t in m["actions"])
    body = ""
    for k, rows in m["groups"]:
        body += f'<h3 style="margin:24px 0 4px;font:bold 17px/1.3 Arial,Helvetica,sans-serif;color:{RED}">{e(A.label(k, "plain"))}: {plural(len(rows), "alert")}</h3>'
        for a in rows:
            body += (f'<div style="padding:12px 0;border-bottom:1px solid {LINE};font:15px/1.5 Arial,Helvetica,sans-serif;color:{INK}">'
                     f'<a href="{e(a["url"])}" style="color:{INK};font-weight:bold">{e(A.title(a))}</a><br>'
                     f'{e(a["product"])}. {e(A.measure_text(a))}.<br>'
                     f'<span style="color:{SOFT};font-size:14px">Reported by {e(place(a["country"]))}, made in {e(place(a["origin"]))}<br>{e(ids(a))}</span></div>')
    note = old_note(m)
    foot = [e(CREDIT)]
    if cfg.get("postal_address"):
        foot.append(e(f'{cfg["sender_name"]}, {cfg["postal_address"]}'))
    foot.append('<a href="{{ unsubscribe }}" style="color:%s">Unsubscribe</a>' % SOFT)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(m["subject"])}</title></head>
<body style="margin:0;background:{PINK}"><div style="max-width:640px;margin:0 auto;background:#ffffff">
<div style="background:{RED};padding:26px 24px;color:#ffffff"><div style="font:bold 15px/1.3 Arial,Helvetica,sans-serif">{e(cfg["name"])}</div>
<h1 style="margin:10px 0 0;font:bold 28px/1.15 Arial,Helvetica,sans-serif;color:#ffffff">{e(m["subject"])}</h1></div>
<div style="padding:24px">
<p style="{p}">{e(lead(m))}</p>
<h2 style="{h2}">Check these first</h2><ul style="margin:0;padding-left:20px;font:16px/1.5 Arial,Helvetica,sans-serif;color:{INK}">{acts}</ul>
<h2 style="{h2}">The alerts</h2>{f'<p style="{p}">{e(note)}</p>' if note else ''}{body}
<p style="margin:28px 0 0;font:13px/1.5 Arial,Helvetica,sans-serif;color:{SOFT}">{"<br><br>".join(foot)}</p>
</div></div></body></html>'''


def email_text(m, cfg):
    L = [cfg["name"], m["subject"], "", lead(m), "", "CHECK THESE FIRST"] + [f"- {t}" for t in m["actions"]] + ["", "THE ALERTS"]
    if old_note(m):
        L += [old_note(m)]
    for k, rows in m["groups"]:
        L += ["", f"{A.label(k, 'plain')}: {plural(len(rows), 'alert')}"]
        for a in rows:
            L += [f"* {A.title(a)} ({a['product']}). {A.measure_text(a)}.",
                  f"  Reported by {place(a['country'])}, made in {place(a['origin'])}. {ids(a)}", f"  {a['url']}"]
    return "\n".join(L + ["", CREDIT, cfg.get("postal_address", ""), "Unsubscribe: {{ unsubscribe }}"])
