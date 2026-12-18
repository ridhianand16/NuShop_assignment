# Decisions

1. **The LLM parses; code decides.** One call turns the message into JSON constraints
   (route, category, color, size, price, ...). It never sees the catalog, so it cannot invent
   a product, price or stock count. Everything it returns is validated in code (`clean()`):
   unknown keys are dropped, numbers are forced to integers, values must come from the catalog's vocabulary.
   Help questions add a second call (decision 7); product questions never do.

2. **No RAG for products.** Most shopper constraints are arithmetic or exact matches
   ("under 1500", "size L", "in stock"). Embedding similarity can't enforce those and can't
   prove that nothing matches. A plain Python filter over the 537 variants is exact and runs instantly.

3. **No LangChain / LangGraph.** The flow is a straight line with one branch:
   parse → route → filter or help → print. With at most two LLM calls, a framework adds
   dependencies and indirection without adding capability. The steps are plain functions,
   so they could be wrapped as graph nodes later if multi-turn needs it.

4. **Unknown is not "no".** 53 products have empty fields; their facts are read from the title
   (`"Khadi Kurta - Black - XL"`). Anything still missing stays null, and a constraint on a null field
   gives "can't verify". Those variants are listed separately and never shown as matches.

5. **In stock by default; nothing matches means say so.** Every search requires stock > 0. If no
   variant satisfies all constraints, we say so and report what dropping each single constraint would give.

6. **Rules live in files, not code.** `knowledge_base/parse_prompt.md` holds the LLM's strict
   parsing rules; `knowledge_base/data_rules.md` documents how the code reads the catalog.
   `src/loader.py` is the only place that reads env vars or talks to the provider (Google AI Studio,
   `gemini-3.5-flash-lite`: free tier, and fast with no thinking step, which suits a parsing task).

7. **Help desk without retrieval.** The help centre is about 5 KB, so every current section goes into one
   prompt; the model returns the section ids it used plus the answer. Citations (article, section, URL,
   version) are built by code from the file's frontmatter, so links can't be invented. Superseded
   articles (HC-009) are dropped before the model sees anything. No id, or an unknown id → abstain and
   link to Contact.

8. **Layout and failure handling.** `src/` (assistant, help, loader), `eval/` (tests, metrics, results),
   `knowledge_base/` (prompts and rules). Provider calls retry 429/503/timeouts with backoff (2, 4, 8 s),
   then fail with the provider's message instead of hanging.

9. **Eval is computed, and weighted by cost.** Expected SKUs come from the exact filter, so no labels are hand-written.
   Metrics are reported separately, ranked by cost to the business (violations > made-up policy > lost sale > unhelpful).
   Help answers get an LLM judge for faithfulness and relevancy, using a different model (`JUDGE_MODEL`)
   from the one that answered.

## As it grows

- **Help centre → Azure AI Search.** Putting the whole help centre in the prompt stops working past a few
  hundred sections. Then: store articles, including PDFs, in Blob Storage and index them with Azure AI
  Search. It extracts PDF text, chunks it, embeds it, and does hybrid (keyword + vector) ranking. Keep
  article id, section, URL, version and status as index fields: retrieval returns the top sections,
  and citations stay code-built from those fields. Filter on `status = current` in the index so
  superseded articles never come back.
- **Catalog → Elasticsearch / OpenSearch.** The Python filter is fine for 537 SKUs, not for 500k.
  The parsed JSON maps directly to an ES `bool` query: `filter` clauses for exact constraints (term on
  size/colour, range on price, `stock > 0`), with BM25 text only for ranking within those results. The
  matching stays exact; only the engine changes. Facets (aggregations) give the "drop one constraint"
  counts in one query.
- **Stock and price must stay live.** Index product facts, but read price and stock at display time from
  the source of truth (or a short-TTL cache), so the index can't show a stale price, the founder's first rule.
