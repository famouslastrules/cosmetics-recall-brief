"""Rebuild the public page from the template and the latest data."""
import json
from datetime import datetime
from html import escape as e
from pathlib import Path
import analysis as A, render as R

HERE = Path(__file__).parent
BANNED = json.loads((HERE / "banned.json").read_text("utf-8"))


def in_script(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def build(root, cfg, m, alerts, history):
    s, uses = A.summary(alerts), {}
    for a in alerts:
        for k in A.reasons(a):
            uses.setdefault(k, a["url"])
    n = dict(s["reasons"])
    subs = [{**{k: x[k] for k in ("key", "aliases", "exact", "rule", "says")}, "n": n.get(x["key"], 0), "url": uses.get(x["key"], "")} for x in A.SUBSTANCES]
    top = max(n.values(), default=1)
    bars = "".join(f'<div><span>{e(A.label(k, "plain"))}</span><i style="width:{max(1, round(100 * v / top))}%"></i><span>{v}</span></div>' for k, v in s["reasons"][:9])
    body = ""
    for k, rows in m["groups"]:
        body += f'<h3 class="grp">{e(A.label(k, "plain"))}: {R.plural(len(rows), "alert")}</h3><div class="al">'
        for a in rows:
            body += (f'<article><div><a href="{e(a["url"])}">{e(A.title(a))}</a><div class="s">{e(a["product"])}. {e(R.ids(a))}</div></div>'
                     f'<div class="s">{e(A.measure_text(a))}<br>Reported by {e(R.place(a["country"]))}, made in {e(R.place(a["origin"]))}</div></article>')
        body += "</div>"
    signup = (f'<a class="btn" href="{e(cfg["signup_url"])}">Sign up free</a>' if cfg.get("signup_url") else '<p class="soon">Sign-up opens soon.</p>')
    fill = {"FONT500": (HERE / "assets/font500.b64").read_text(), "FONT700": (HERE / "assets/font700.b64").read_text(),
            "WEEKS": str(len(history)), "NSUB": str(len(A.SUBSTANCES)), "TOTAL": str(s["n"]), "ONLABEL": str(s["on_label"]),
            "SHARE": str(round(100 * s["on_label"] / max(1, s["n"]))), "DATE": R.day(m["date"]), "BARS": bars, "SUBJECT": e(m["subject"]),
            "LEAD": e(R.lead(m)), "OLD": e(R.old_note(m)), "ACTIONS": "".join(f"<li>{e(t)}</li>" for t in m["actions"]), "ALERTS": body,
            "SIGNUP": signup, "CREDIT": e(R.CREDIT), "SUBS": in_script(subs),
            "BANNED": in_script(BANNED["banned"]), "CHECKER": (HERE / "checker.js").read_text("utf-8"), "NAMED": f'{len({b[0] for b in BANNED["banned"]}):,}',
            "ENTRIES": f'{BANNED["entries"]:,}', "LISTDATE": R.day(datetime.strptime(BANNED["updated"], "%d/%m/%Y").date())}
    page = (HERE / "site_template.html").read_text("utf-8")
    for k, v in fill.items():
        page = page.replace("{{" + k + "}}", v)
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs/index.html").write_text(page, "utf-8")
