# Open Points — Contract Intelligence Agent

Items found while adding persisted extraction records and per-field provenance (Dec 2026).
None of them block the current work. Each one is a candidate for a later iteration.

## 1. Contract elements mean "mentioned", not "present"
- **Where:** `contract_intelligence/elements.py`; shown as the 9 element buttons in the UI filter bar.
- **Issue:** an element turns active on the first regex match anywhere in the PDF (TOC pages excluded). The patterns can't tell
  this contract's own terms apart from underlying or inuring treaties, exclusions and definitions.
- **Evidence:** in the Meridian Marine Cat XL run, all 9 elements are active. Quota Share matched an exposure table (p.6),
  Facultative matched a definition or exclusion (p.12), and Per-Risk XoL and Stop Loss matched inuring treaties (p.28).
- **Risk:** a downstream agent could apply the wrong logic (for example quota share treatment) based on `elements[].active`.
- **Options:** (a) tighten detection to operative clauses only; (b) relabel as "Mentioned in contract" in the UI and record;
  (c) classify each mention as own term / inuring / exclusion. Until then, use `classification.document_type` and
  `contract.type` for contract-type decisions.

## 2. Field values are free text
- **Where:** all 25 fields in `contract_intelligence/schema.py`.
- **Issue:** values are strings such as `"USD 10M xs USD 5M, 1 reinstatement…"`. There are no typed amounts, currencies, dates or percentages.
- **Next step:** add a typed or normalised layer (for example `retention_amount`, `limit_amount`, `currency_iso`, `period_start/end`,
  `cession_pct`) alongside the free text, as a record schema minor-version bump.

## 3. Bridge to the reconciler (next agent)
- **Issue:** `src/reconciler.py` reads `data/processed/treaties.json`, which is hand-made synthetic data with a different numeric schema
  (`retention_usd`, `limit_usd`, `hours_clause`, `covered_perils`). Nothing links it to the extraction records.
- **Next step:** reshape the reconciler's input around `extraction.json` (depends on item 2).

## 4. LLM rate limiting silently downgrades the model
- **Evidence:** in a live Meridian run, `qwen/qwen3.8-27b` and `openai/gpt-oss-120b` both returned `HTTP 429 Too Many Requests`,
  and the result came from the smallest model, `openai/gpt-oss-20b`. This is now visible in `llm.attempts` and `warnings`,
  but nothing acts on it.
- **Options:** retry with backoff before falling back; show the model used in the UI; flag records produced by fallback models for review.

## 5. "Offline" tests call the real Groq API
- **Where:** `tests/test_contract_elements_and_participants.py` uses `GroqClient(api_key="")`, but `GroqClient` treats an
  empty key as "not provided" and loads the real key from `.env`. The tests therefore make live, rate-limited LLM calls,
  and their results depend on the LLM's output.
- **Symptom:** `test_synthetic_marine_participants` fails because the expected value is `"HARBOURLINE MARINE"` but the LLM returned
  `"Harbourline Marine and Energy Insurance Company Ltd."`. This failure pre-dates the persistence work.
- **Fix:** use the new `client_factory` hook with a stub client (as `tests/test_extraction_persistence.py` does), and/or make
  the assertion case-insensitive.

## 6. Endorsement override flag can misread string values
- **Where:** `contract_intelligence/extractor.py`, `ov_said = bool(raw_ov)`.
- **Issue:** if the LLM returns `"ov": "false"` (a string), `bool("false")` is `True`, so the field is wrongly flagged as an override
  (when the document has amendment markers). This pre-dates the persistence work.
- **Fix:** parse explicitly (`raw_ov is True or str(raw_ov).strip().lower() in ("true", "yes", "1")`).

## 7. Caching of repeat extractions
- `/api/contract/sample` and repeat uploads always re-run the LLM (agreed for now).
- **Later:** reuse the latest run when `document.sha256`, `run.engine.version` and `canonical_schema.hash` all match.

## 8. S3 storage backend
- `contract_intelligence/store.py` defines `ExtractionStore`. Implement `S3Store` (methods `uri`, `exists`, `write_json`,
  `read_json`, `put_file`, `list_prefixes`) and choose it with config. The key layout already matches S3.
- Also needed: concurrent-writer safety for `index.json` (the current lock only covers a single process).

## 9. Single global "active contract" on the server
- **Where:** `server.py` keeps `ACTIVE_PDF_PATH`, `ACTIVE_FITZ_DOC` and `CACHED_EXTRACTION` as module globals.
- **Issue:** only one contract can be active at a time for all users. A second analyst's upload replaces the first one's PDF view.
- **Next step:** key the UI's view by `document_id` / `run_id` (the store now provides these).

## 10. Context window is fixed-size, not semantic
- **Where:** `contract_intelligence/context_window.py` (300 chars before / 800 after, crosses pages); added Dec 2026 after management review.
- **Limits:** (a) it follows PyMuPDF's text order, so in some table layouts a note under a table can be extracted out of
  visual order and fall outside the window; (b) a related clause far away (e.g. a definition in another article, or an
  endorsement 20 pages later) is not captured; (c) the window may also include unrelated neighbouring text.
- **Long-term:** what management actually described is an LLM- or layout-based "related clause" finder that searches the
  whole document for text that qualifies each value, and records it as linked evidence.

## 11. PDF viewer search & magnifier limitations
- Search runs on the PDF text layer. Scanned PDFs without a text layer can't be searched (all current test contracts have text).
- Matching follows PyMuPDF's text order, so in unusual layouts (e.g. multi-column tables) a phrase can be missed.
- The magnifying lens shows the page image only; evidence and search highlights are not drawn inside the lens.
- Single global active PDF on the server (item 9) also applies to search: results are for whichever contract was loaded last.

## 12. Schema validation depends on `jsonschema`
- Records are validated against `contract_extraction.schema.json` only when `jsonschema` is installed (it's in `requirements.txt`).
  If it's missing, persisting still works but each record gets the warning `record_schema_validation_skipped:jsonschema_not_installed`,
  and `test_schema_validation_dependency_installed` fails. Recreate any virtualenv with `pip install -r requirements.txt`.

## 13. Claude on Azure Foundry not yet tested live
- **Where:** `src/agents/foundry_client.py`, `src/agents/llm_router.py`; added Dec 2026 as the primary LLM, with Groq as fallback.
- **Status:** offline tests cover the request shape, JSON parsing, refusals, truncation and the fallback. A request to the
  endpoint with a fake key returned a clean 401. No key exists on the dev machine yet, so no real Claude extraction has run.
- **When the key is added:** run one Meridian extraction and check the badge reads "Claude Opus 5.5 · Azure AI Foundry",
  the latency (Claude thinks before answering; `ANTHROPIC_FOUNDRY_EFFORT=low` is faster), and token usage in the record.
- **Not added:** prompt caching of the system prompt, structured-output (JSON schema) enforcement, and the SDK's refusal
  fallback middleware (a refusal currently falls through to Groq).

## 14. Housekeeping
- `.env.example` was restored and now lists the Azure Foundry settings next to `GROQ_API_KEY`.
- `PLAN_EXTRACTION_PERSISTENCE_TEMP.md` is a temporary working plan. Delete it once this branch is merged.
- UI-only data (`rects`, `quick_jumps`) is deliberately not persisted. Revisit if a downstream consumer needs highlight boxes.
