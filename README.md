# NuShop shopping assistant

Python 3.10+, no packages to install.

```bash
cp .env.example .env    # add GEMINI_API_KEY
```

## One message

```bash
python3 -m src.assistant "navy shirt in L under 1500"
```

## Tests

```bash
python3 -m eval.run_tests                              # 25 dev queries
python3 -m eval.run_tests eval/generated_queries.json   # 60 generated queries
python3 -m eval.make_generated_set                      # rebuild the generated set
```

## Eval

```bash
make eval    # both test sets, then the metrics below
```

Metrics are ordered by what the mistake costs the business. Correct answers are computed by an exact
filter on the expected constraints, so nothing is hand-labelled.

| Cost | Metric | Meaning | Dev (25) | Generated (60) |
| --- | --- | --- | --- | --- |
| Critical | Constraint violation rate | Shown item breaks a stated constraint (wrong price/size/colour) | 0/344 SKUs | 0/879 SKUs |
| High | Answered when it should abstain | Help reply where the articles don't cover it (made-up policy) | 0/2 | – |
| High | Faithfulness (LLM judge) | Help answer states only facts in its cited section | not yet run | – |
| Medium | SKU precision / recall | Shown items that are correct / correct items that were shown | 100% / 100% | 100% / 100% |
| Medium | False "nothing matches" | Said nothing matches when something did | 0/13 | 0/54 |
| Medium | Abstained when it should answer | Help question the articles cover, but no answer | 1/5 | – |
| Low | Answer relevancy (LLM judge) | Help answer addresses the question | not yet run | – |

### Data points (`gemini-3.5-flash-lite`, last run)

| | Dev | Generated |
| --- | --- | --- |
| Messages run / provider errors | 24 / 1 | 59 / 1 |
| Parse exact | 23/24 | 59/59 |
| Product queries | 14 | 59 |
| SKUs shown (total) | 344 | 879 |
| SKUs per query: median / max | 11 / 115 | 6 / 127 |
| Queries where nothing matches (correctly) | 1 | 5 |
| "Can't verify" SKUs held back | 188 | 20 |
| Latency p50 / p95 / max | 5.9 / 14.6 / 15.6 s | 7.7 / 11.8 / 14.0 s |
| Product latency p50 (1 LLM call) | 3.5 s | 7.7 s |
| Help latency p50 (2 LLM calls) | 11.0 s | – |

Catalog: 155 products, 537 SKUs (436 in stock, 101 sold out). 53 products have no structured fields;
their colour, size and material are read from the title.

**Not happy with:**

- **Help abstains on covered questions.** "Can I pay cash on delivery" passed one run and abstained the next.
- **Latency.** 3.5–15 s per message, mostly waiting on the free-tier API. Help needs two calls.
- **No result cap.** "is this available in XL" returns 115 SKUs.
- **188 "can't verify" SKUs on dev.** Products with no sleeve or occasion data are held back, so some valid items go unseen.
- **The generated set is too easy** (clean templates, no typos).
- **1 provider error per run.** These were the 503s; retries were added after this run.

Use `GEMINI_MODEL=<model>` before any command to switch model. Results are saved to `eval/results/`.
Run everything from the project root.
See `TESTING.md` for what the numbers mean, and `DECISIONS.md` for why it's built this way.
