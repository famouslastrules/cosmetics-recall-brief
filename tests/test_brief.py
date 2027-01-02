import csv, io, json, os, re, shutil, subprocess, sys, tempfile, threading, unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import analysis as A, checks, pages, render as R, run, safetygate as S

FX = ROOT / "tests/fixtures"
TODAY = date(2026, 12, 19)


def fetch(path):
    if "list/xml" in path:
        return (FX / "list.xml").read_bytes()
    assert "10000336" in path, "unexpected download " + path
    return (FX / "report-2026-50.xml").read_bytes()


class Brief(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / "data").mkdir()
        cfg = json.loads((ROOT / "config.json").read_text())
        cfg.update(sender_email="a@example.com", brevo_list_id=7, postal_address="1 Test Street")
        (self.root / "config.json").write_text(json.dumps(cfg))
        refs = [r for r in S.reports(fetch(S.LIST))[1:26]]
        st = {"reports": {r["ref"]: {"date": r["date"].isoformat(), "total": 90, "cosmetics": 5} for r in refs}, "sent": []}
        (self.root / "data/state.json").write_text(json.dumps(st))
        self.calls = calls = []

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                b = json.loads(self.rfile.read(int(self.headers["content-length"])) or b"{}")
                calls.append((self.path, self.headers["api-key"], b))
                self.send_response(201); self.end_headers()
                if self.path.endswith("emailCampaigns"):
                    self.wfile.write(b'{"id": 42}')

            def log_message(self, *a): pass
        self.srv = HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        os.environ["BREVO_API_KEY"] = "test-key"

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); shutil.rmtree(self.root)

    def go(self, *a, f=fetch, today=TODAY):
        return run.main(list(a), self.root, f, today, f"http://127.0.0.1:{self.srv.server_port}", 0)

    def test_reads_official_file(self):
        total, rows = S.alerts(fetch("10000336"), "Report-2026-50")
        self.assertEqual((total, len(rows)), (157, 12))
        n = dict(A.summary(rows)["reasons"])
        self.assertEqual((n["tpo"], n["bmhca"], n["allergen"], n["hydroquinone"]), (6, 4, 1, 1))
        self.assertEqual(sum(map(A.on_label, rows)), 10)

    def test_sends_once(self):
        self.assertEqual(self.go("--send"), 0)
        self.assertEqual([c[0] for c in self.calls], ["/emailCampaigns", "/emailCampaigns/42/sendNow"])
        self.assertEqual(self.calls[0][2]["recipients"], {"listIds": [7]})
        self.assertIn("{{ unsubscribe }}", self.calls[0][2]["htmlContent"])
        self.assertEqual(self.go("--send"), 0)
        self.assertEqual(len(self.calls), 2)

    def test_build_never_sends(self):
        self.assertEqual(self.go(), 0)
        self.assertEqual(self.calls, [])

    def test_held_when_stale(self):
        self.assertEqual(self.go("--send", today=date(2027, 1, 20)), 2)
        self.assertEqual(self.calls, [])

    def test_held_when_setup_missing(self):
        os.environ["BREVO_API_KEY"] = ""
        self.assertEqual(self.go("--send"), 2)
        self.assertEqual(self.calls, [])

    def test_held_when_download_cut_short(self):
        def cut(p):
            x = fetch(p)
            if "10000336" in p:
                i = x.find(b"</notifications>", x.find(b"Peggy Sage")) + 16
                j = x.rfind(b"<notifications", 0, i)
                return x[:x.find(b"<notifications")] + x[j:i] + b"</Safety-Gate>"
            return x
        self.assertEqual(self.go("--send", f=cut), 2)
        self.assertEqual(self.calls, [])

    def test_held_when_reasons_unreadable(self):
        f = lambda p: fetch(p).replace(b"TPO", b"XYZ").replace(b"BMHCA", b"XYZ")
        self.assertEqual(self.go("--send", f=f), 2)

    def test_markup_in_a_name_is_escaped(self):
        f = lambda p: fetch(p).replace(b"Technigel waterway - transparent base", b"<script>x</script>")
        self.go(f=f)
        self.assertNotIn("<script>x", (self.root / "out/brief.html").read_text())
        self.assertNotIn("<script>x", (self.root / "docs/index.html").read_text())

    def test_label_checker(self):
        self.go()
        page = (self.root / "docs/index.html").read_text()
        js = page.split("<script>")[-1].split("</script>")[0]
        stub = """const n=()=>({value:"",textContent:"",append(){},replaceChildren(){},addEventListener(){},focus(){}});const m={};
globalThis.self=globalThis;globalThis.document={getElementById:i=>m[i]??=n(),createElement:n};"""
        cases = {"Aqua, BUTYLPHENYL METHYLPROPIONAL, Linalool": ["bmhca"], "Aqua, Parfum (Butylphenyl  Methylpropional)": ["bmhca"],
                 "HEMA, Diphenyl(2,4,6-trimethylbenzoyl)phosphine oxide, Silica": ["tpo"],
                 "HEMA, Ethyl Trimethylbenzoyl Phenylphosphinate": [], "HEMA, Bis-Trimethylbenzoyl Phenylphosphine Oxide": [],
                 "Tosylamide/Formaldehyde Resin": [], "Formaldehyde": ["formaldehyde"], "Ethoxylated Trimethylolpropane Triacrylate": [],
                 "Phenoxyethanol, Phenol": ["phenol"], "Phenoxyethanol": [], "Toluene-2,5-Diamine Sulfate, Aqua": ["hairdye"],
                 "Ingredients: Hydroquinone (2%)": ["hydroquinone"], "Aqua, Glycerin": [], "": [],
                 "Aqua, Isobutylparaben": ["eu1375"], "Dibutyl Phthalate,Aqua": ["eu675"], "Aqua, Triphenyl Phosphate": ["eu1767"],
                 "Aqua,1,2-Hexanediol,Phenoxyethanol": [], "Butyl Acetate, N,N-Dimethyl-p-toluidine": ["eu1745"],
                 "Methylparaben, Retinol, Parfum, Petrolatum, Butane, CI 77891, CI 15850": [], "Silver": ["eu1727"], "CI 19140/CI 45380": ["eu1334"],
                 "Linalool, Butylphenyl\nMethylpropional, Limonene": ["bmhca"], "Aqua\nPhenol\nGlycerin": ["phenol"],
                 "Linalool, Butylphenyl, Methylpropional": ["bmhca"],
                 "Aqua, Benzophenone-3, Benzophenone-4": [], "Benzophenone 3": [], "Benzophenone-3 5%": [], "Benzophenone": ["eu1703"], "Benzophenone 0.1%": ["eu1703"],
                 "Phenol 0.5%": ["phenol"], "Formaldehyde 1": ["formaldehyde"], "Sodium Hydroxymethylglycinate": [],
                 "CI 45170": ["eu398"], "CI 77891, CI45170:1": ["eu398"], "C.I. 12075": ["eu397"], "CI 77891/CI 15585": ["eu401"]}
        t = stub + js + ";console.log(JSON.stringify(%s.map(t=>recallCheck(t).map(f=>f.s.key))))" % json.dumps(list(cases))
        out = json.loads(subprocess.run(["node", "-"], input=t, capture_output=True, text=True, check=True).stdout)
        self.assertEqual(dict(zip(cases, out)), cases)

    def test_search_pages(self):
        """Pages for substances and weeks: right counts, working links, and a week keeps its page after it leaves the window."""
        rows = [dict(a, report="Report-2026-20", case=a["case"] + "x") for a in S.alerts(fetch("10000336"), "x")[1]]
        st = json.loads((self.root / "data/state.json").read_text())
        st["reports"]["Report-2026-20"] = {"date": "2026-05-22", "total": 90, "cosmetics": len(rows)}
        (self.root / "data/state.json").write_text(json.dumps(st))
        (self.root / "data/alerts.json").write_text(json.dumps(rows))
        self.assertEqual(self.go(f=lambda p: fetch(p).replace(b"Technigel waterway - transparent base", b"<script>x</script>")), 0)
        docs = self.root / "docs"
        self.assertEqual({d.name for d in (docs / "weeks").iterdir() if d.is_dir()}, {"2026-05-22", "2026-12-18"})
        self.assertEqual(len(json.loads((self.root / "data/alerts.json").read_text())), 24)
        tpo = (docs / "tpo/index.html").read_text()
        self.assertIn("6 alerts in the last 26 weekly reports", tpo)
        self.assertIn("out of 12 cosmetics alerts up to 18 December 2026", tpo)
        self.assertEqual(tpo.count("<article>"), 6)
        self.assertIn("12 alerts", (docs / "index.html").read_text())
        self.assertIn("None of the 12 cosmetics alerts", (docs / "triphenyl-phosphate/index.html").read_text())
        tpp = next(p for p in pages.PAGES if p["key"] == "triphenyl-phosphate")
        rows[0]["danger"] = "According to the list of ingredients, the product contains Triphenyl Phosphate (TPHP)."
        self.assertIn("1 alert in the last 1 weekly reports", pages.substance({"name": "x", "site_url": "x"}, tpp, rows, {"Report-2026-20": date(2026, 5, 22)}))
        files = list(docs.rglob("index.html"))
        self.assertEqual((docs / "sitemap.xml").read_text().count("<loc>"), len(files))
        for f in files:
            text = f.read_text()
            self.assertNotIn("<script>x", text)
            self.assertNotIn("{{", text.split("<script>")[0])
            for u in re.findall(r'href="([^"]*)"', text):
                if not u.startswith("http"):
                    to = f.parent / u
                    self.assertTrue((to / "index.html" if u.endswith("/") or not u else to).exists(), f"{f}: {u}")

    def test_banned_list(self):
        d = json.loads((ROOT / "banned.json").read_text("utf-8"))
        self.assertGreater(len(d["banned"]), 1200)
        self.assertGreater(d["entries"], len(d["banned"]))
        names = [n for b in d["banned"] for n in b[3]]
        self.assertEqual(len(names), len(set(names)))
        self.assertLessEqual({b[1] for b in d["banned"]}, {"flag", "depends"})
        self.assertIn("1 January 2027", next(b[4] for b in d["banned"] if b[0] == "1767"))
        self.assertNotIn("1669", {b[0] for b in d["banned"]})   # deleted from the law in 2022, still in CosIng

    def test_bulk_check(self):
        f = self.root / "range.csv"
        f.write_text('Brand Name,Product Name,Main Ingredients,Ingredient List\nX,Gel A,Shine,"HEMA, Trimethylbenzoyl Diphenylphosphine Oxide"\nX,Cream B,TPO,"Aqua, Glycerin"\nX,=Oil C,,"Parfum, Butylphenyl Methylpropional"\nX,D,,\nX,E,,' + "Aqua Glycerin Parfum " * 9 + "\n", "utf-8")
        r = subprocess.run(["node", ROOT / "tools/bulk_check.mjs", f], capture_output=True, text=True, check=True)
        rows = list(csv.reader(io.StringIO(r.stdout.lstrip("\ufeff"))))
        self.assertEqual([x[1] for x in rows[1:]], ["Banned ingredient", "No match", "Banned ingredient", "No ingredient list given",
                                                   "Couldn’t read: no commas between ingredients"])
        self.assertEqual(rows[3][0], "'=Oil C")


if __name__ == "__main__":
    unittest.main()
