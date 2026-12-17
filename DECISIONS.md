# Decisions

1. **One LLM call, used only to parse.** The model turns the message into JSON constraints
   (route, category, color, size, price, ...). It never sees the catalog, so it cannot invent
   a product, price or stock count. Everything it returns is validated in code (`clean()`):
   unknown keys are dropped, numbers are forced to integers, values must come from the catalog's vocabulary.

2. **No RAG for products.** Most shopper constraints are arithmetic or exact matches
   ("under 1500", "size L", "in stock"). Embedding similarity can't enforce those and can't
   prove that nothing matches. A plain Python filter over the 537 variants is exact and runs instantly.

3. **No LangChain / LangGraph.** The flow is a straight line with one branch:
   parse → route → filter or help → print. With a single LLM call, a framework adds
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
