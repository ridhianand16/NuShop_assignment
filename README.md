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

Use `GEMINI_MODEL=<model>` before any command to switch model. Results are saved to `eval/results/`.
Run everything from the project root.
See `TESTING.md` for what the numbers mean, and `DECISIONS.md` for why it's built this way.
