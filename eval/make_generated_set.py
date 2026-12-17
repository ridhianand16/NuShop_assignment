"""Build a held-out test set: random constraints from the catalog -> a shopper-style sentence.

The constraints are the ground truth; the sentence is what the pipeline sees.
Do NOT tune the prompt on these failures; use the dev set for that and this one to check for overfitting.
Run: python3 -m eval.make_generated_set   (writes eval/generated_queries.json, same output every time)
"""
import json
import random

from src.assistant import load_variants
from src.loader import ROOT

N = 60
rng = random.Random(42)

NOUN = {"shirt": ["shirt", "shirts"], "trousers": ["trousers", "pants"],
        "kurta": ["kurta", "kurtas"], "dress": ["dress", "dresses"]}
OCCASION = {"formal": "formal", "office": "for office", "wedding": "for a wedding", "party": "party wear",
            "casual": "casual", "festive": "festive", "daily": "for daily wear", "smart casual": "smart casual"}
SLEEVE = {"half": "half sleeve", "full": "full sleeve", "sleeveless": "sleeveless",
          "puff": "puff sleeve", "three-quarter": "three-quarter sleeve"}
PRICE = ["under {}", "below ₹{}", "less than {} rs", "max {}", "within {}"]
SIZE = ["in {}", "size {}", "{} size"]
WAIST = ["waist {}", "{} waist", "in {}"]
SKIP_MATERIAL_WORDS = {"blend", "stretch", "oxford", "twill"}


def make_case(rows):
    v = rng.choice([r for r in rows if r["stock"] > 0])
    c = {"route": "product", "category": v["category"]}
    front, back = [], []  # words before / after the noun

    if v["color"] and rng.random() < 0.6:
        c["color"] = v["color"]
        front.append(v["color"].lower())
    if v["material"] and rng.random() < 0.3:
        words = [w for w in v["material"].split() if w not in SKIP_MATERIAL_WORDS]
        if words:
            c["material"] = rng.choice(words)
            front.append(c["material"])
    if v["sleeve"] and rng.random() < 0.2:
        c["sleeve"] = v["sleeve"]
        front.append(SLEEVE[v["sleeve"]])
    if v["occasion"] and rng.random() < 0.2:
        c["occasion"] = v["occasion"]
        back.append(OCCASION[v["occasion"]])
    if v["size"] and rng.random() < 0.5:
        c["size"] = v["size"]
        back.append(rng.choice(SIZE).format(v["size"]))
    if v["waist"] and rng.random() < 0.5:
        c["waist"] = v["waist"]
        back.append(rng.choice(WAIST).format(v["waist"]))
    if rng.random() < 0.4:
        # Half the time a budget the variant fits, half the time one it may not (tests "nothing matches").
        cap = (v["price"] // 100 + 1) * 100 if rng.random() < 0.5 else (v["price"] // 100 - 3) * 100
        if cap > 0:
            c["max_price"] = cap
            back.append(rng.choice(PRICE).format(cap))
    if rng.random() < 0.15:
        c["sort"] = "price_asc"
        front.insert(0, rng.choice(["cheapest", "lowest price"]))
    if rng.random() < 0.15 and v["category"] in ("kurta", "dress"):
        field, val, words = (("work", "embroidered", "not embroidered") if v["category"] == "kurta"
                             else ("embellishment", "sequin", "no sequins"))
        if v.get(field) != val:
            c["exclude"] = {field: val}
            back.append(words)

    rng.shuffle(back)
    query = " ".join(front + [rng.choice(NOUN[v["category"]])] + back)
    return {"query": query, "expected": c}


if __name__ == "__main__":
    rows = load_variants()
    cases, seen = [], set()
    while len(cases) < N:
        case = make_case(rows)
        if case["query"] not in seen:
            seen.add(case["query"])
            cases.append(case)
    json.dump(cases, open(ROOT / "eval" / "generated_queries.json", "w"), indent=1, ensure_ascii=False)
    print(f"wrote {len(cases)} cases to eval/generated_queries.json")
