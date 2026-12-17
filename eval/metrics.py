"""Metrics from test results, ordered by what each mistake costs the business.

Run: python3 -m eval.metrics [results.json ...]   (default: every file in eval/results/)
Faithfulness and relevancy use an LLM judge (JUDGE_MODEL env, default gemini-3.5-flash).
"""
import json
import os
import re
import sys
from string import Template

from src.help import load_sections
from src.loader import ROOT, call_llm

JUDGE_PROMPT = ROOT / "knowledge_base" / "judge_prompt.md"


def pct(n, d):
    return f"{100 * n / d:5.1f}%  ({n}/{d})" if d else "   n/a"


def judge(rows, sections, model):
    faithful = relevant = 0
    for r in rows:
        sources = "\n\n".join(sections[i]["text"] for i in r["cited_sections"])
        prompt = Template(JUDGE_PROMPT.read_text()).substitute(
            question=r["query"], answer=r["help_answer"], sources=sources)
        v = json.loads(re.search(r"\{.*\}", call_llm(prompt, timeout=90, model=model), re.S).group(0))
        faithful += v.get("faithful") is True
        relevant += v.get("relevant") is True
        if not v.get("faithful"):
            print(f"   unfaithful: {r['query']!r}: {v.get('reason')}")
    return faithful, relevant


def report(path, sections, model):
    rows = [r for r in json.load(open(path)) if "error" not in r]
    prod = [r for r in rows if r["expected"]["route"] == "product"]
    helps = [r for r in rows if "help_ok" in r]

    shown = sum(r["n_got"] for r in prod)
    wrong = sum(len(r["violations"]) for r in prod)
    expected = sum(r["n_expected"] for r in prod)
    missed = sum(len(r["missed"]) for r in prod)
    false_empty = sum(1 for r in prod if r["n_expected"] and not r["n_got"])
    should_abstain = [r for r in helps if r["expected"]["cite"] == []]
    should_answer = [r for r in helps if r["expected"]["cite"] != []]
    answered = [r for r in helps if r.get("help_answer")]

    print(f"\n=== {os.path.basename(path)} ===")
    print("CRITICAL  1. Constraint violation rate (queries)  " + pct(sum(bool(r["violations"]) for r in prod), len(prod)))
    print("                     wrong SKUs among shown       " + pct(wrong, shown))
    print("MEDIUM    2. SKU precision                       " + pct(shown - wrong, shown))
    print("             SKU recall                          " + pct(expected - missed, expected))
    print("             false 'nothing matches'             " + pct(false_empty, sum(1 for r in prod if r["n_expected"])))
    if helps:
        print("HIGH      3. Abstention: answered, should not    " + pct(sum(bool(r["cited"]) for r in should_abstain), len(should_abstain)))
        print("             abstained, should have answered     " + pct(sum(not r["cited"] for r in should_answer), len(should_answer)))
        print("             right article cited                 " + pct(sum(r["help_ok"] for r in should_answer), len(should_answer)))
    if answered:
        f, rel = judge(answered, sections, model)
        print(f"HIGH      4. Faithfulness (judge: {model})  " + pct(f, len(answered)))
        print("LOW       5. Answer relevancy (judge)          " + pct(rel, len(answered)))


if __name__ == "__main__":
    files = sys.argv[1:] or sorted(str(p) for p in (ROOT / "eval" / "results").glob("*.json"))
    model = os.environ.get("JUDGE_MODEL", "gemini-3.5-flash")
    sections = load_sections()
    for f in files:
        report(f, sections, model)
