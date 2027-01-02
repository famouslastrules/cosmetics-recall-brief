"""Turn CosIng's Annex II export into banned.json, the list the label checker reads.

python tools/build_banned.py FOLDER     FOLDER holds annex_II.csv to annex_VI.csv, exported from CosIng

Each entry is [reference, rule, official text, [names], our own note if any]. Rules:
  flag     one named substance, banned outright
  depends  banned with conditions, part of a group, or allowed for some uses elsewhere in the regulation
"""
import csv, json, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).parent.parent
# Named in Annex II only for a contaminant or a natural trace, so nearly every label would match.
SKIP = {"358": "furocoumarins: citrus oils and extracts are allowed at natural content",
        "360": "safrole: plant oils are allowed at natural content",
        "904": "petrolatum: allowed when the refining history is known, which a label can't show"}
# Still in CosIng's export, but no longer in the law
DELETED = {"1669": "a permitted preservative (Annex V, entry 51), added by mistake and deleted by Regulation (EU) 2022/1531"}
DEPENDS = {"213": "CosIng also lists iodine complexes here", "1388": "cyclomethicone is a mixture that may contain D4"}
OUTRIGHT = {"1374", "1375"}   # one paraben each; the wording only adds its salts
# Label names the export leaves out. 380, 762, 1372 and 1382 are named this way in the law itself.
ADD = {"380": ["CI 42555"], "762": ["Asbestos"], "1372": ["CI 76520"], "1382": ["Chloroatranol"], "1374": ["Sodium Isopropylparaben"], "1375": ["Sodium Isobutylparaben"], "1388": ["Cyclotetrasiloxane"],
       "1726": ["Colloidal Copper"], "1727": ["Silver"]}
# Bans with a later start, from the footnotes that the export drops. 1767: Regulation (EU) 2026/909, Annex, point 1(b),
# printed there as entry 1752 and renumbered by a correction of 8 May 2026
DATES = {"1767": "From 1 January 2027, products containing it can’t be newly placed on the EU market. From 1 July 2028, they can’t be sold at all."}
NOTES = {"1388": "D4 is a banned silicone, and cyclomethicone is a mixture that can contain it. Ask the supplier."}
NOT_IT = {"4 6 dimethyl pyran 2 one", "defined cell culture media", "fruit", "pitch"}
COLOUR = re.compile(r"\bC\.?I\.? ?(\d{5})\b")   # how labels name a colour: CI 45170
CONDITION = re.compile(r"\b(except|exception|unless|if|when used|other than|traces?|nano)\b", re.I)
CONTAMINANT = re.compile(r"\bif (?:it|they) contains?\b", re.I)   # such as butane with butadiene: a label can't show it
ITS_SALTS = re.compile(r"(?:,|\band\b)\s*(?:its|their)\b[^;)]*", re.I)
GROUP = re.compile(r"\b(compounds?|derivatives|salts|esters|ethers|substances|preparations|amines|hydrazides|alcohols|"
                   r"oestrogens|progestogens|glucocorticoids|anti-androgens|sulphonamides|material|origin|effect|lakes)\b", re.I)
NOT_A_NAME = re.compile(r"\b(compounds?|derivatives?|salts?|esters?|ethers?|substances?|preparations?|isomers?|any|all|reaction|products?|"
                        r"petroleum|naphtha|distillates?|coal|gas(?:es)?|residues?|crude|moved|deleted|including|containing|e\.g)\b", re.I)


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s.lower())).strip()


def rows(folder, annex):
    lines = list(csv.reader(open(Path(folder) / f"annex_{annex}.csv", encoding="utf-8-sig")))
    return lines[1][1], [r for r in lines[5:] if r and r[0].strip()]


def split(s):
    """Names in one CosIng cell. Commas inside a chemical name (2,4-, N,N-) don't separate names."""
    s = re.sub(r"\b([NO]['’]?),(?=[NO]\b)", r"\1 ", s, flags=re.I)
    return [x.strip() for x in re.split(r"(?<![\d'’]),|,(?!\d)|\s+/\s*|/\s+|;|\n", s) if x.strip(" -")]


def from_text(t):
    """Plain substance names in the official wording. Classes and mixtures are left out."""
    t = re.split(r",? (?:with the exception|except|when used|if |for traces|other than)", t)[0]
    out = re.findall(r"INCI(?: name)?:\s*([^()\[\];]+)", t)
    for p in re.split(r";|\n|\[\d+\]", t):
        p = re.sub(r"\s*(?:,|\band\b)\s*(?:its|their)\b.*$", "", p)
        p = re.sub(r"\(?\bINNM?\b\)?|\(?-?\s*\bISO\b\)?|\[?\bINCI(?: name)?\b:?\]?", "", p)
        m = re.search(r"\s\(([^()]{5,})\)\s*$", p)
        for x in ([p[:m.start()], m[1]] if m else [p]):
            x = x.strip(" ,.:[]")
            if 3 < len(norm(x)) and len(x) < 90 and not NOT_A_NAME.search(x):
                out.append(x)
    return out


def short(t):
    """Up to 170 characters, always keeping the condition, which often comes last."""
    if len(t) <= 170:
        return t
    m = re.search(r"\b(when used|with the exception|except|unless)\b.*$", t)
    end = m[0] if m and len(m[0]) <= 110 else ""
    return t[:165 - len(end)].rsplit(" ", 1)[0] + "… " + end if end else t[:167].rsplit(" ", 1)[0] + "…"


def build(folder):
    updated, banned = rows(folder, "II")
    allowed = {norm(n) for a in ("III", "IV", "V", "VI") for r in rows(folder, a)[1] for n in split(r[2]) + from_text(r[1])}
    colours = {n for r in rows(folder, "IV")[1] for n in re.findall(r"\b\d{5}\b", r[2])}   # permitted, so only banned in hair dye
    live = [(r[0].strip(), " ".join(r[1].split()), r) for r in banned if r[1].strip() != "Moved or deleted" and r[0].strip() not in DELETED]
    best = {}
    for i, (ref, text, r) in enumerate(live):   # by row, because one entry can span several rows
        if ref in SKIP or CONTAMINANT.search(text):
            continue
        for n in {norm(n) for n in split(r[8]) + from_text(r[1]) + ADD.get(ref, []) + ["CI " + n for n in COLOUR.findall(text) if n not in colours]} - NOT_IT:
            # A name can sit under several entries: keep the one whose official wording names it.
            rank = (n in norm(text), not GROUP.search(ITS_SALTS.sub("", text)), -int(re.match(r"\d+", ref)[0]))
            if len(n) > 3 and rank > best.get(n, ((),))[0]:
                best[n] = rank, i
    out = []
    for i, (ref, text, r) in enumerate(live):
        names = sorted(n for n, (_, x) in best.items() if x == i)
        if names:
            depends = ref not in OUTRIGHT and (ref in DEPENDS or CONDITION.search(text) or GROUP.search(ITS_SALTS.sub("", text)) or allowed & set(names))
            out.append([ref, "depends" if depends else "flag", short(text), names] + [x[ref] for x in (DATES, NOTES) if ref in x])
    return {"updated": updated.split(":")[1].strip(), "entries": len({x[0] for x in live}), "banned": out}


if __name__ == "__main__":
    d = build(sys.argv[1])
    (ROOT / "banned.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace('],["', '],\n["') + "\n", "utf-8")
    print(d["updated"], d["entries"], "live entries;", len({b[0] for b in d["banned"]}), "with a name a label could show;",
          sum(b[1] == "flag" for b in d["banned"]), "banned outright;", sum(len(b[3]) for b in d["banned"]), "names")
