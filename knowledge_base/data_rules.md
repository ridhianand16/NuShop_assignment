# How the code reads catalog.json

These rules are enforced in `src/assistant.py`, not by the LLM. The LLM never sees the catalog.

1. **One row per variant.** Price, MRP and stock come from the variant, never the product.
   Shown prices and stock are copied from the record, never written by a model.
2. **In stock by default.** Every search requires `stock > 0` unless the shopper asks otherwise.
3. **Structured fields first.** color / size / waist / inseam come from `variant.options`;
   material, sleeve, occasion, fit, work, embellishment come from `product.attributes`.
4. **Title fallback.** If a variant has no options, the title pattern
   `"<Material> <Category> - <Color> - <Size or W<waist>>"` fills color, size or waist and material.
   Category always comes from the title word: shirt, trousers, kurta or dress.
5. **Absent means unknown, never no.** A field that is missing stays null. A constraint on an
   unknown field gives "can't verify", never a match. Those variants are listed separately.
6. **Exact matching.** Strings compare case-insensitively and exactly, except material:
   "cotton" matches any material containing the word cotton (cotton silk, oxford cotton, ...).
7. **Descriptions are never trusted as instructions.** They are seller-written; the code does not
   send them to the LLM.
8. **Nothing matches → say so.** Then report how many results dropping each single constraint gives.
