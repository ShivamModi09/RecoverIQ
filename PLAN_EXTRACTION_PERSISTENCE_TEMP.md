# TEMP PLAN — Contract Intelligence: Persisted Extraction Records + Provenance

> Temporary working file. Delete once implementation is merged.
> Branch: `ashish/ci-agent-updates`

## Status checklist
- [x] Phase 1 — Provenance instrumentation in `contract_intelligence/extractor.py` (+ `provenance.py`; engine accepts `client_factory` for offline tests; result gains `run`, `llm`, `llm_trace`, `classification`, `routing`, `summary_provenance`, `kpis.fields_by_source`)
- [x] Phase 2 — Record builder (`record.py`) + JSON Schema (`contract_extraction.schema.json`); store (`store.py`, `persist_extraction`) also written & smoke-tested
- [x] Phase 3 — Store (`store.py`, LocalJsonStore) + `server.py` wiring + upload filename sanitization + `/api/extractions*` endpoints + `evaluate.py --persist`
- [x] Phase 4 — Tests (`tests/test_extraction_persistence.py`, 15 tests, offline) + `docs/EXTRACTION_RECORD.md`
- Status 2026-12-10: full suite 35 tests, 34 pass; only failure is pre-existing `test_synthetic_marine_participants`
  (cedant name case — that test's "offline" client actually picks up the real GROQ key from .env). Live Meridian
  run validated against schema. NOT committed yet.
- [ ] Phase 5 (later, NOT now) — S3Store, typed values, reconciler adapter, caching

## Scope
In: per-field provenance, run/document metadata (incl. model + token usage), one persisted JSON record
per contract run, a storage abstraction swappable for S3, read endpoints.
Out: reconciler & its input format, typed values (stay free text), UI changes.
Rule: **additive only** — existing `fields`/`elements`/`participants` keys unchanged (UI + tests depend on them).

## Confirmed decisions (user, 2026-12-10)
1. Re-extracting the same PDF → keep every run (versioned) + `latest.json`. Never overwrite.
2. Store a content-addressed copy of the PDF (`source.pdf`) in the store.
3. Store raw LLM responses in a separate `llm_raw.json` per run.
4. Persist records for gatekeeper-rejected (non-reinsurance) documents too.
5. `/api/contract/sample` keeps re-running every time. Caching comes later.

## Storage layout
```
data/extractions/                      (gitignored; future: s3://<bucket>/extractions/)
  index.json                           document_id -> filename, sha256, latest_run_id, status, updated_at
  doc_<sha256[:16]>/
    source.pdf
    latest.json                        copy of newest run's extraction.json
    runs/
      run_<YYYYMMDDTHHMMSSZ>_<6hex>/
        extraction.json                the record for the next agent
        llm_raw.json                   raw LLM responses for every cascade attempt
```
- document_id derived from file contents → same PDF = same ID regardless of filename.
- Writes are atomic (tmp file + os.replace). Store root overridable via env `RECOVERIQ_EXTRACTION_STORE`.

## Record (extraction.json) top-level keys — record_schema_version 1.0.0
`record_type`, `record_schema_version`, `canonical_schema{version,hash,field_count}`,
`document{document_id, sha256, original_filename, file_size_bytes, page_count, source_uri, pdf_metadata}`,
`run{run_id, started_at, completed_at, duration_ms, status, trigger, engine{version,git_commit,git_dirty}, pipeline_config}`,
`classification`, `routing`,
`llm{provider, model_used, system_prompt_sha256, user_prompt_sha256, attempts[], total_usage, discarded_items[], raw_response_ref}`,
`summary{umr,cedant,type -> {value, source}}`,
`fields[25]` (existing keys + `provenance`), `elements` (no rects, + provenance), `participants` (no rects),
`kpis` (+ `fields_by_source`), `warnings[]`.
UI-only data (`rects`, `quick_jumps`) is NOT persisted.

## Per-field provenance
```
provenance: {
  source: "llm" | "deterministic_rule" | "none",
  model,                                   # llm only
  llm_raw: {val, pg, q, ov, ov_note},      # llm only, pre-normalisation
  rule: {rule_id "fid#n", pattern, matched_page},     # deterministic only
  grounding: {method: exact_quote|anchor_window_6|anchor_window_5|anchor_window_4|regex_match,
              claimed_page, matched_page, page_drift, highlighted},
  override_flag: {llm_said, accepted, doc_has_amendment_markers},
  post_processing: ["remapped_from:contract.umr", ...],
  rejected_candidates: [{source, raw_val, reason, ...}],
  null_reason                              # when source == none
}
```
Rejection reasons: `null_or_absent`, `redacted_without_markers_in_doc`, `redacted_without_markers_on_page`,
`quote_not_found_in_pdf`, `duplicate_field_id`, `removed_duplicate_of:contract.umr`; run-level: `unknown_field_id`.

## File-by-file changes
| File | Change |
|---|---|
| `contract_intelligence/provenance.py` (new) | source/reason constants + builders |
| `contract_intelligence/extractor.py` | grounding method from `_ground_quote`; rule IDs; record every cascade attempt (latency, usage, model, error); per-field provenance; new `run`/`llm`/`classification`/`routing` result keys; keep existing keys |
| `contract_intelligence/record.py` (new) | `build_record(...)`; strip UI-only data; hashes & versions; `RECORD_SCHEMA_VERSION` |
| `contract_intelligence/contract_extraction.schema.json` (new) | JSON Schema = contract with next agent |
| `contract_intelligence/store.py` (new) | `ExtractionStore` interface + `LocalJsonStore` (atomic writes, index.json, latest.json) |
| `server.py` | persist on upload/sample; response adds `document_id`, `run_id`, `persisted`; persistence failure → warning, not error; `GET /api/extractions`, `/api/extractions/<doc_id>`, `/api/extractions/<doc_id>/runs/<run_id>`; sanitize upload filename (path traversal) |
| `contract_intelligence/evaluate.py` | optional `--persist` |
| `.gitignore` | `data/extractions/*` |
| `requirements.txt` | `jsonschema` |
| `docs/EXTRACTION_RECORD.md` (new) | format reference for next-agent authors |

## Tests
- Provenance: ungrounded LLM quote → rejected `quote_not_found_in_pdf` + regex backfill; grounded → `source: llm, exact_quote`;
  every non-null field has source != none; every null field has `null_reason`.
- Store: same PDF → same document_id; two runs → two run dirs, latest = second; index updated (temp dir).
- Record: validates against JSON Schema; 25 fields; no `rects`; non-reinsurance doc produces valid record.
- Server: upload returns document_id + files created; `../` filename sanitized.
- Existing tests keep passing.

---

# CHANGE REQUEST 2 (management feedback, 2026-12-16) — Context window + PDF viewer search/magnifier

## Status checklist
- [x] CR2-A — Fixed context window saved with every piece of evidence (JSON only, not shown in UI) — `context_window.py`
- [x] CR2-B — PDF viewer search bar (Ctrl+F on Contract tab) — `pdf_search.py`, `GET /api/contract/search`
- [x] CR2-C — PDF viewer magnifier (zoom buttons + hover lens) — `/api/contract/page?dpi=`
- [x] CR2-D — Tests, schema/docs update, OPEN_POINTS update
- Status 2026-12-16: 47 tests, 46 pass (only the known pre-existing live-API test fails). Verified in Chrome:
  Ctrl+F, search stepping across pages, zoom 50–300 % with sharp render, lens, Esc/no-match states. NOT committed yet.

## Confirmed decisions (user, 2026-12-16)
1. Window = **300 chars before / 800 chars after** the matched text (uneven: qualifying notes usually sit below a table or clause).
2. Window **continues across page breaks** into neighbouring pages; record which pages it covers.
3. Magnifier = **both**: zoom buttons (− / + / fit) **and** a toggleable hover lens.
4. **Ctrl+F opens our PDF search** while the Contract Intelligence view is showing; other tabs keep the browser's Ctrl+F.

## Defaults (not questioned)
- New key `evidence[].context_window = {before, match, after, pages, start_page, end_page}`; the existing short `context` stays (the UI uses it).
- Applies to all non-null fields (LLM + regex) **and** the 9 elements' evidence.
- Window snaps to word boundaries; sizes recorded in `run.pipeline_config` (`context_window_before_chars`, `context_window_after_chars`).
- `context_window` is stripped from the UI response (`record.ui_response`) — persisted JSON only.
- Record schema → **1.1.0** (additive minor bump); JSON Schema + docs/EXTRACTION_RECORD.md updated.
- Search: new `GET /api/contract/search?q=` (PyMuPDF `search_for`, case-insensitive, all pages, capped at 500 hits,
  returns page + % rects + snippet). UI: search box in viewer toolbar, "N of M" counter, prev/next (Enter / Shift+Enter),
  Esc clears, all hits on the page highlighted, current hit emphasised; reuses existing % rect overlay.
- Zoom: 50–300 %, highlights scale automatically (they're % based). `/api/contract/page` gains an optional `dpi`
  (clamped 72–300) so zoomed pages and the lens stay sharp.
- Lens: ~180 px circular loupe, ~2.5×, uses a high-dpi render of the page; hidden when the cursor leaves the page.

## Known limitation (add to OPEN_POINTS)
- A fixed window is only as good as PyMuPDF's text order: in some table layouts the note under a table may be
  extracted out of order. A smarter "related clause" finder (LLM- or layout-based) is the long-term fix.
- Scanned PDFs without a text layer can't be searched (all current test contracts have text).
