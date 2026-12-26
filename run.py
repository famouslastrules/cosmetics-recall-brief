"""Weekly run: read the newest report, build the brief and the site, check it, send it.

python run.py            build only
python run.py --send     build, then send if every check passes
Exit codes: 0 done or nothing new, 2 held back by a check.
"""
import argparse, json, os, sys, time
from datetime import date
from pathlib import Path
import analysis as A, checks, pages, render, safetygate as S, send, site_build

ROOT = Path(__file__).parent


def load(p, default):
    return json.loads(p.read_text("utf-8")) if p.exists() else default


def save(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, ensure_ascii=False, indent=1), "utf-8")


def main(argv=None, root=ROOT, fetch=S.get, today=None, brevo="https://api.brevo.com/v3", pause=1.0):
    ap = argparse.ArgumentParser()
    ap.add_argument("--send", action="store_true")
    ap.add_argument("--force", action="store_true", help="rebuild even if the newest report was already handled")
    ap.add_argument("--files", help="folder with list.xml and report-YYYY-WW.xml to read instead of the website")
    o = ap.parse_args(argv)
    if o.files:
        refs = {r["path"]: r["ref"] for r in S.reports((Path(o.files) / "list.xml").read_bytes())}
        fetch = lambda p: (Path(o.files) / ("list.xml" if p == S.LIST else refs[p].lower() + ".xml")).read_bytes()
    cfg = load(root / "config.json", {})
    state = load(root / "data/state.json", {"reports": {}, "sent": []})
    alerts = load(root / "data/alerts.json", [])

    recent = S.reports(fetch(S.LIST))[:cfg["weeks_kept"]]
    new = [r for r in recent if r["ref"] not in state["reports"]]
    newest = recent[0]
    if not new and not o.force and (newest["ref"] in state["sent"] or not o.send):
        print("Nothing new since", newest["ref"])
        return 0
    if newest not in new:
        new.append(newest)
    for r in new:
        total, rows = S.alerts(fetch(r["path"]), r["ref"])
        state["reports"][r["ref"]] = {"date": r["date"].isoformat(), "total": total, "cosmetics": len(rows)}
        alerts = [a for a in alerts if a["report"] != r["ref"]] + rows
        time.sleep(pause if len(new) > 1 else 0)
    keep = [r["ref"] for r in recent]
    alerts.sort(key=lambda a: state["reports"][a["report"]]["date"], reverse=True)   # older weeks stay, for their own pages
    window = [a for a in alerts if a["report"] in keep]

    history = [{"ref": k, "date": state["reports"][k]["date"], "n": state["reports"][k]["cosmetics"]} for k in keep if k in state["reports"]]
    rows = [a for a in alerts if a["report"] == newest["ref"]]
    m = render.model(rows, newest, history)
    html, text = render.email_html(m, cfg), render.email_text(m, cfg)
    (root / "out").mkdir(exist_ok=True)
    (root / "out/brief.html").write_text(html, "utf-8")
    (root / "out/brief.txt").write_text(text, "utf-8")
    site_build.build(root, cfg, m, window, history)
    pages.build(root, cfg, alerts, state["reports"], [w["ref"] for w in history])
    save(root / "data/alerts.json", alerts)
    save(root / "data/state.json", state)
    print(m["subject"])

    if not rows:
        print("No cosmetics alerts in", newest["ref"], "- nothing to send")
        return 0
    bad = checks.problems(m, rows, state["reports"][newest["ref"]]["total"], html, today)
    if bad:
        print("HELD, not sent:\n- " + "\n- ".join(bad))
        return 2
    if o.send:
        if newest["ref"] in state["sent"]:
            print("Already sent", newest["ref"])
            return 0
        key = os.environ.get("BREVO_API_KEY", "")
        gaps = checks.setup_gaps(cfg, key)
        if gaps:
            print("HELD, setup is incomplete: " + ", ".join(gaps))
            return 2
        cid = send.send(cfg, key, m["subject"], html, f'{newest["ref"]} brief', brevo)
        state["sent"].append(newest["ref"])
        save(root / "data/state.json", state)
        print("Sent as campaign", cid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
