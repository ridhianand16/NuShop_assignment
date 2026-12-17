"""Run every dev query through the pipeline and check it against hand-written expected constraints.

Expected SKUs are not hand-labelled: they are computed by running the exact filter on the
expected constraints. So per query we check:
  parse     - did the LLM produce the expected constraints?
  skus      - are the returned SKUs exactly the expected SKUs?
  violation - did we show any SKU the expected constraints reject? (the costly mistake)
Results are written to eval/results/<set>_<model>.json so runs can be compared over time.
"""
import json
import time

import os
import sys

from src.assistant import load_variants, parse, search
from src.help import answer_help, load_sections
from src.loader import ROOT

P = "product"
EXPECTED = {
    "navy shirt in L under 1500": {"route": P, "category": "shirt", "color": "Navy", "size": "L", "max_price": 1500},
    "cheapest formal trousers in 32": {"route": P, "category": "trousers", "occasion": "formal", "waist": 32, "sort": "price_asc"},
    "something for a wedding, not too flashy": {"route": P, "occasion": "wedding", "exclude": {"embellishment": "sequin"}},
    "cotton kurta size L": {"route": P, "category": "kurta", "material": "cotton", "size": "L"},
    "white shirt but not the expensive ones": {"route": P, "category": "shirt", "color": "White", "sort": "price_asc"},
    "is this available in XL": {"route": P, "size": "XL"},
    "cheapest trousers": {"route": P, "category": "trousers", "sort": "price_asc"},
    "show me linen shirts": {"route": P, "category": "shirt", "material": "linen"},
    "maroon kurta under 1400": {"route": P, "category": "kurta", "color": "Maroon", "max_price": 1400},
    "black dress size M in stock": {"route": P, "category": "dress", "color": "Black", "size": "M"},
    "trousers waist 34 inseam 32": {"route": P, "category": "trousers", "waist": 34, "inseam": 32},
    "formal shirt under 1000 in stock": {"route": P, "category": "shirt", "occasion": "formal", "max_price": 1000},
    "500ml doodh chahiye": {"route": "other"},
    "sequin dress under 3000": {"route": P, "category": "dress", "embellishment": "sequin", "max_price": 3000},
    "half sleeve cotton shirt L": {"route": P, "category": "shirt", "sleeve": "half", "material": "cotton", "size": "L"},
    "kurta but not embroidered": {"route": P, "category": "kurta", "exclude": {"work": "embroidered"}},
    "how long do I have to return something": {"route": "help", "cite": ["HC-014"]},
    "do you exchange sizes": {"route": "help", "cite": ["HC-014"]},
    "is delivery free": {"route": "help", "cite": ["HC-001"]},
    "when will my order arrive": {"route": "help", "cite": ["HC-002"]},
    "can I pay cash on delivery": {"route": "help", "cite": ["HC-006", "HC-008"]},
    "do you ship to Nepal": {"route": "help", "cite": []},
    "where is my order": {"route": "help", "cite": []},
    "the delivery person was rude": {"route": "other"},
    "hi": {"route": "other"},
}
# "cite": articles the help answer must cite (any one of them counts); [] = must abstain.
# Multi-turn "chain:" lines are skipped for now: single-message only.


def comparable(c):
    """Drop fields that don't affect results (help_topic, empty exclude)."""
    return {k: v for k, v in c.items() if k not in ("help_topic", "cite") and v not in ({}, None)}


def skus(rows, c):
    if c["route"] != P:
        return [], []
    m, u = search(rows, c)
    return [r["sku"] for r in m], [r["sku"] for r in u]


def main():
    # No argument: the 25 dev queries. With a file: [{"query": ..., "expected": {...}}, ...]
    if len(sys.argv) > 1:
        cases = {c["query"]: c["expected"] for c in json.load(open(sys.argv[1]))}
        set_name = os.path.splitext(os.path.basename(sys.argv[1]))[0]
    else:
        cases, set_name = EXPECTED, "dev"
    rows = load_variants()
    sections = load_sections()
    results = []
    for q, exp in cases.items():
        t0 = time.perf_counter()
        try:
            got = parse(q, rows)
        except SystemExit as e:  # provider error: record it, keep going
            results.append({"query": q, "error": str(e)})
            print(f"ERROR  {q}: {e}")
            continue
        exp_m, exp_u = skus(rows, exp)
        got_m, got_u = skus(rows, got)
        violations = sorted(set(got_m) - set(exp_m))
        missed = sorted(set(exp_m) - set(got_m))
        r = {"query": q, "expected": exp, "got": comparable(got),
             "parse_ok": comparable(got) == comparable(exp),
             "skus_ok": set(got_m) == set(exp_m) and set(got_u) == set(exp_u),
             "n_expected": len(exp_m), "n_got": len(got_m),
             "violations": violations, "missed": missed,
             "latency_s": round(time.perf_counter() - t0, 2)}
        if "cite" in exp:  # help question: check which article it cites, or that it abstains
            h = answer_help(q, sections)
            cited = sorted({c["id"].split("#")[0] for c in h["citations"]})
            r["cited"] = cited
            r["help_answer"] = h["answer"]
            r["cited_sections"] = [c["id"] for c in h["citations"]]
            r["help_ok"] = (cited == []) if exp["cite"] == [] else bool(cited) and set(cited) <= set(exp["cite"])
            r["skus_ok"] = r["skus_ok"] and r["help_ok"]
            r["latency_s"] = round(time.perf_counter() - t0, 2)
        results.append(r)
        mark = "PASS " if r["parse_ok"] and r["skus_ok"] else ("VIOL " if violations else "FAIL ")
        print(f"{mark} {q}")
        if mark != "PASS ":
            print(f"       expected {comparable(exp)}\n       got      {comparable(got)}")
            if "cite" in exp:
                print(f"       expected cite {exp['cite']}, got {r['cited']}")
            print(f"       {len(exp_m)} expected SKUs, {len(got_m)} returned, "
                  f"{len(violations)} wrong shown, {len(missed)} missed")
        time.sleep(1)  # stay under free-tier rate limits

    ok = [r for r in results if "error" not in r]
    print(f"\n--- summary: {set_name} set, {os.environ.get('GEMINI_MODEL')} ---")
    print(f"queries run           {len(ok)}/{len(results)}  (errors: {len(results) - len(ok)})")
    print(f"parse exact           {sum(r['parse_ok'] for r in ok)}/{len(ok)}")
    print(f"answer exact          {sum(r['skus_ok'] for r in ok)}/{len(ok)}  (SKUs, or help citation)")
    helps = [r for r in ok if "help_ok" in r]
    if helps:
        print(f"help cite correct     {sum(r['help_ok'] for r in helps)}/{len(helps)}")
    print(f"queries w/ violation  {sum(bool(r['violations']) for r in ok)}  <- must be 0")
    print(f"wrong SKUs shown      {sum(len(r['violations']) for r in ok)}")
    print(f"right SKUs missed     {sum(len(r['missed']) for r in ok)}")
    lat = sorted(r["latency_s"] for r in ok)
    if lat:
        print(f"latency median / max  {lat[len(lat) // 2]}s / {lat[-1]}s")
    out = ROOT / "eval" / "results" / f"{set_name}_{os.environ.get('GEMINI_MODEL')}.json"
    json.dump(results, open(out, "w"), indent=1)
    print(f"details: {out}")


if __name__ == "__main__":
    main()
