# Testing

Each test is a message plus the constraints it should parse to. Expected SKUs are computed by
running the filter on those constraints, not hand-written.

Checked per message:

- **parse**: LLM output equals the expected constraints
- **SKUs**: returned SKUs equal the expected SKUs
- **violation**: a shown SKU breaks a constraint. Must be 0.

## Sets

**Dev (25):** `data/dev_queries.txt`, expected values in `eval/run_tests.py`. Used for tuning.

| Type | Count | Checked |
| --- | --- | --- |
| Product | 16 | parse + SKUs |
| Help | 7 | route + cited article (or must abstain: Nepal, where is my order) |
| Other (`hi`, complaint) | 2 | route only |

Multi-turn chains are skipped.

**Generated (60):** `eval/make_generated_set.py` turns random real variants into sentences
("charcoal pants in 34" → trousers, Charcoal, waist 34). Fixed seed. Never used for tuning.

## Results (`gemini-3.5-flash-lite`)

| | Dev | Generated |
| --- | --- | --- |
| Parse exact | 24/25 | 60/60 |
| Answer exact (SKUs / citation) | 25/25 | 60/60 |
| Help cite correct | 7/7 | – |
| Violations | 0 | 0 |
| Median latency | 5.6s | 5.1s |

**Not happy with:**

- The generated set is too easy (clean templates, no typos or synonyms).
- 5s latency.
- Help checks the cited article, not the wording of the answer.
- One dev failure: "the delivery person was rude" → model says `help`, expected `other`. Undecided which is right.
