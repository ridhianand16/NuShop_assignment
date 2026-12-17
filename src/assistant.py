"""NuShop assistant: LLM parses text -> JSON constraints; plain code filters the catalog."""
import json
import re
import sys
from string import Template

from src.help import answer_help, render_help
from src.loader import ROOT, call_llm

CATALOG = ROOT / "data" / "catalog.json"
CATEGORIES = ("shirt", "trousers", "kurta", "dress")
FIELDS = ("category", "color", "size", "waist", "inseam", "max_price", "min_price",
          "material", "sleeve", "occasion", "fit", "work", "embellishment")

PROMPT_FILE = ROOT / "knowledge_base" / "parse_prompt.md"
EXCLUDABLE = ("color", "material", "sleeve", "occasion", "fit", "work", "embellishment")


def load_variants(path=CATALOG):
    """One row per purchasable variant. Missing facts are None (= unknown), never guessed."""
    rows = []
    for p in json.load(open(path)):
        a = p["attributes"]
        title = p["title"]
        cat = next((c for c in CATEGORIES if c in title.lower()), None)
        base = {
            "product_id": p["product_id"], "title": title, "brand": p["brand"],
            "category": cat, "material": a.get("material"), "sleeve": a.get("sleeve"),
            "occasion": a.get("occasion"), "fit": a.get("fit"),
            "embellishment": a.get("embellishment"), "work": a.get("work"),
        }
        # Unstructured products: facts live only in the title, e.g. "Khadi Kurta - Black - XL"
        m = re.match(r"(.+?) (Kurta|Dress|Trousers|Shirt) - (.+) - (W?)(\w+)$", title)
        for v in p["variants"]:
            o = v["options"]
            row = dict(base, sku=v["sku"], price=v["price"], mrp=v["mrp"], stock=v["stock"],
                       color=o.get("color"), size=o.get("size"),
                       waist=o.get("waist"), inseam=o.get("inseam"))
            if not o and m:
                row["material"] = m.group(1).lower()
                row["color"] = m.group(3)
                if m.group(4):
                    row["waist"] = int(m.group(5))
                else:
                    row["size"] = m.group(5)
            rows.append(row)
    return rows


def vocab(rows, key):
    return sorted({str(r[key]) for r in rows if r.get(key) is not None})


def parse(message, rows):
    """One LLM call: message -> constraints dict. The LLM never sees prices or products."""
    fields = ("color", "size", "sleeve", "occasion", "fit", "work", "embellishment")
    prompt = Template(open(PROMPT_FILE).read()).substitute(
        message=message, categories=list(CATEGORIES), **{k: vocab(rows, k) for k in fields},
        material=sorted({w for m in vocab(rows, "material") for w in m.split()}))
    text = call_llm(prompt)
    raw = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    return clean(raw)


def clean(raw):
    """Keep only known keys with sane types, so a bad LLM reply can't inject odd filters."""
    out = {"route": raw.get("route") if raw.get("route") in ("product", "help", "other") else "other"}
    for k in FIELDS:
        v = raw.get(k)
        if v in (None, ""):
            continue
        out[k] = int(v) if k in ("waist", "inseam", "max_price", "min_price") else str(v)
    if out.get("category") not in CATEGORIES:
        out.pop("category", None)
    if isinstance(raw.get("exclude"), dict):
        out["exclude"] = {k: str(v) for k, v in raw["exclude"].items() if v and k in EXCLUDABLE}
    if raw.get("sort") == "price_asc":
        out["sort"] = "price_asc"
    if raw.get("help_topic"):
        out["help_topic"] = str(raw["help_topic"])
    return out


def check(row, key, want):
    """True / False / None (field unknown for this variant)."""
    if key == "max_price":
        return row["price"] <= want
    if key == "min_price":
        return row["price"] >= want
    if key == "in_stock":
        return (row["stock"] > 0) == want
    have = row.get(key)
    if have is None:
        return None
    if key == "material":  # "cotton" matches "oxford cotton", "cotton silk", ...
        return want.lower() in str(have).lower().split()
    return str(have).lower() == str(want).lower()


def search(rows, constraints):
    """Returns (matches, unverified). Unverified = nothing failed but some field is unknown."""
    c = {"in_stock": True, **{k: v for k, v in constraints.items()
                              if v is not None and k not in ("route", "help_topic")}}
    sort = c.pop("sort", None)
    exclude = c.pop("exclude", {})
    matches, unverified = [], []
    for r in rows:
        results = [check(r, k, v) for k, v in c.items()]
        for k, v in exclude.items():  # "not embroidered": True if it is NOT, None if unknown
            hit = check(r, k, v)
            results.append(None if hit is None else not hit)
        if all(x is True for x in results):
            matches.append(r)
        elif False not in results:
            unverified.append(r)
    if sort == "price_asc":
        matches.sort(key=lambda r: r["price"])
    return matches, unverified


def relaxations(rows, constraints):
    """When nothing matches: how many results if each constraint alone is dropped."""
    out = {}
    for k in constraints:
        if k in ("sort", "category", "route", "help_topic"):
            continue
        rest = {kk: vv for kk, vv in constraints.items() if kk != k}
        n = len(search(rows, rest)[0])
        if n:
            out[k] = n
    return out


if __name__ == "__main__":
    rows = load_variants()
    message = " ".join(sys.argv[1:])
    cons = parse(message, rows)
    print("Understood:", cons)
    if cons["route"] == "help":
        print(render_help(answer_help(message)))
        sys.exit()
    if cons["route"] == "other":
        print("I can help you find clothes or answer store policy questions.")
        sys.exit()
    matches, unverified = search(rows, cons)
    for r in matches:
        print(f"  {r['title']} | {r['color']} {r['size'] or r['waist']} | Rs {r['price']} | {r['stock']} in stock | {r['sku']}")
    if unverified:
        print(f"  ({len(unverified)} more could not be verified: some fields missing)")
    if not matches:
        print("No variant matches all of these.", "Dropping one gives:", relaxations(rows, cons))
