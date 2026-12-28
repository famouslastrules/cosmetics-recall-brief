"""Build the pages people may search for: one per listed substance, one per weekly report, and the sitemap."""
import json, re
from datetime import date
from html import escape as e
from pathlib import Path
import analysis as A, render as R

HERE = Path(__file__).parent
PAGES = json.loads((HERE / "pages.json").read_text("utf-8"))


def article(a):
    return (f'<article><div><a href="{e(a["url"])}">{e(A.title(a))}</a><div class="s">{e(a["product"])}. {e(R.ids(a))}</div></div>'
            f'<div class="s">{e(A.measure_text(a))}<br>Reported by {e(R.place(a["country"]))}, made in {e(R.place(a["origin"]))}</div></article>')


def page(cfg, path, title, description, h1, lead, body, up):
    """up: the relative path to the site's home."""
    nav = "".join(f'<a href="{up}{u}">{e(t)}</a>' for u, t in LINKS if u != path)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(cfg["site_url"] + path)}">
<link rel="stylesheet" href="{up}pages.css">
</head>
<body>
<header class="hero band"><div class="in"><a class="brand" href="{up or "./"}">{e(cfg["name"])}</a>
<h1>{e(h1)}</h1><p>{e(lead)}</p><a class="btn" href="{up or "./"}">Check an ingredient list</a></div></header>
<main>{body}</main>
<section class="band pink"><nav class="in nav" aria-label="More pages">{nav}</nav></section>
<footer class="band"><div class="in"><p>{e(R.CREDIT)}</p><p>Alerts can be corrected or withdrawn after they appear here. The linked page is always the current version.</p></div></footer>
</body></html>'''


LINKS = [(p["key"] + "/", p["h1"]) for p in PAGES] + [("weeks/", "Past weekly reports")]


def substance(cfg, p, window, dates):
    # "alert": the wording to look for when the substance isn't in substances.json, because no alert has named it yet
    rows = [a for a in window if (re.search(p["alert"], a["danger"].lower()) if "alert" in p else p["key"] in A.reasons(a))]
    kinds = " and ".join(f"{k} ({n})" for k, n in A.summary(rows)["products"][:2])
    trs = "".join(f'<tr><th scope="row">{e(w)}</th><td data-l="New products banned from">{e(n)}</td><td data-l="All sales banned from">{e(s)}</td>'
                  f'<td data-l="Source"><a href="{e(u)}">{e(t)}</a></td></tr>' for w, n, s, t, u in p["rules"])
    sources = "".join(f'<a href="{e(u)}">{e(t)}</a>' for t, u in p.get("sources", []))
    sources = f'<p class="nav">{sources}</p>' if sources else ""
    body = (f'<section class="band"><div class="in"><h2>When the ban starts</h2><table class="rules"><thead><tr><th scope="col">Where</th><th scope="col">New products banned from</th>'
            f'<th scope="col">All sales banned from</th><th scope="col">Source</th></tr></thead><tbody>{trs}</tbody></table>'
            + "".join(f"<p>{e(t)}</p>" for t in p["notes"]) + "</div></section>"
            f'<section class="band pink"><div class="in"><h2>What to look for on the label</h2><p class="name">{e(p["name"])}</p><p>{e(p["names"])}</p>'
            + (f'<p>{e(p["not"])}</p>' if p["not"] else "") + f'<p>{e(p["why"])}</p>{sources}</div></section>'
            f'<section class="band"><div class="in"><h2>{R.plural(len(rows), "alert") if rows else "No alerts"} in the last {len(dates)} weekly reports</h2>')
    if rows:
        body += f"<p>That’s out of {R.plural(len(window), 'cosmetics alert')} up to {R.day(max(dates.values()))}. The most common product types were {e(kinds)}.</p>"
    else:
        body += f"<p>None of the {R.plural(len(window), 'cosmetics alert')} up to {R.day(max(dates.values()))} named this ingredient. This page is updated every Saturday.</p>"
    for ref, d in sorted(dates.items(), key=lambda x: x[1], reverse=True):
        week = [a for a in rows if a["report"] == ref]
        if week:
            body += f'<h3 class="grp"><a href="../weeks/{d}/">{R.day(d)}</a>: {R.plural(len(week), "alert")}</h3><div class="al">{"".join(map(article, week))}</div>'
    return page(cfg, p["key"] + "/", p["title"], p["description"], p["h1"], p["lead"], body + "</div></section>", "../")


def top_reasons(rows):
    return ", ".join(f"{A.label(k)} ({n})" for k, n in A.summary(rows)["reasons"][:3])


def week(cfg, d, rows, newer, older):
    s, own = A.summary(rows), {p["key"] for p in PAGES}
    lead = f"EU authorities published {R.plural(s['n'], 'cosmetics alert')} in the report of {R.day(d)}. Main reasons: {top_reasons(rows)}." if s["n"] > 1 else \
        f"EU authorities published 1 cosmetics alert in the report of {R.day(d)}. Reason: {A.label(s['reasons'][0][0])}."
    body = '<section class="band"><div class="in">'
    for k, group in R.groups(rows):
        name = e(A.label(k, "plain"))
        body += f'<h2 class="grp">{f"""<a href="../../{k}/">{name}</a>""" if k in own else name}: {R.plural(len(group), "alert")}</h2><div class="al">{"".join(map(article, group))}</div>'
    links = "".join(f'<a href="../{x}/">{t}: {R.day(x)}</a>' for t, x in (("Next report", newer), ("Report before", older)) if x)
    body += f'</div></section><section class="band"><nav class="in nav" aria-label="Other weeks">{links}</nav></section>'
    return page(cfg, f"weeks/{d}/", f"EU cosmetics recalls and alerts, {R.day(d)}", f"The {R.plural(s['n'], 'cosmetics alert')} in the EU Safety Gate report of {R.day(d)}, with brands, barcodes and reasons: {top_reasons(rows)}.",
                f"EU cosmetics alerts, {R.day(d)}", lead, body, "../../")


def weeks_index(cfg, weeks):
    items = "".join(f'<li><a href="{d}/">{R.day(d)}</a><div class="s">{R.plural(len(r), "cosmetics alert")}: {e(top_reasons(r))}</div></li>' for d, r in weeks)
    return page(cfg, "weeks/", "Past EU cosmetics recalls and alerts, week by week", "Every weekly EU Safety Gate report with cosmetics alerts, with the number of alerts and the main reasons for each.",
                "EU cosmetics alerts, week by week", "Each page lists the brands, barcodes and reasons from one weekly EU report. Weeks without cosmetics alerts are left out.",
                f'<section class="band"><div class="in"><ul class="weeks">{items}</ul></div></section>', "../")


def build(root, cfg, alerts, reports, kept):
    """alerts and reports: everything saved so far. kept: the reports in the current window."""
    dates = {k: date.fromisoformat(v["date"]) for k, v in reports.items()}
    window = [a for a in alerts if a["report"] in kept]
    by_week = {}
    for a in alerts:
        by_week.setdefault(dates[a["report"]], []).append(a)
    weeks = sorted(by_week.items(), reverse=True)
    out = {p["key"] + "/": substance(cfg, p, window, {k: dates[k] for k in kept}) for p in PAGES}
    out["weeks/"] = weeks_index(cfg, weeks)
    for i, (d, rows) in enumerate(weeks):
        out[f"weeks/{d}/"] = week(cfg, d, rows, weeks[i - 1][0] if i else None, weeks[i + 1][0] if i + 1 < len(weeks) else None)
    for path, text in out.items():
        f = root / "docs" / path / "index.html"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, "utf-8")
    css = (HERE / "pages.css").read_text("utf-8")
    for w in ("500", "700"):
        css = css.replace("{{FONT%s}}" % w, (HERE / f"assets/font{w}.b64").read_text())
    (root / "docs/pages.css").write_text(css, "utf-8")
    newest = max(dates.values())
    urls = "".join(f"<url><loc>{e(cfg['site_url'] + p)}</loc><lastmod>{re.sub('[^0-9-]', '', p[6:]) or newest}</lastmod></url>\n" for p in [""] + list(out))
    (root / "docs/sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n', "utf-8")
