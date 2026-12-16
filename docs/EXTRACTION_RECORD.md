# Contract Extraction Record — Format Reference (v1.2.0)

Every time the Contract Intelligence agent analyses a PDF, it persists one **run record**.
Downstream agents should read these records rather than calling the extractor or the UI API.

- Formal contract: [`contract_intelligence/contract_extraction.schema.json`](../contract_intelligence/contract_extraction.schema.json) (JSON Schema 2020-12)
- Writer: `contract_intelligence.store.persist_extraction(...)`
- Reader: `contract_intelligence.store.LocalJsonStore().get_latest(document_id)` or the HTTP endpoints below

## Storage layout

```
data/extractions/                      root; override with env RECOVERIQ_EXTRACTION_STORE (future: S3 prefix)
  index.json                           catalog of all documents
  doc_<sha256[:16]>/
    source.pdf                         exact bytes that were analysed
    latest.json                        copy of the newest run's extraction.json
    runs/run_<YYYYMMDDTHHMMSSZ>_<6hex>/
      extraction.json                  ← the record downstream agents consume
      llm_raw.json                     full prompts + raw LLM responses (audit / replay only)
```

- **`document_id`** is derived from the file's SHA-256. The same PDF always has the same ID, whatever its filename; a changed PDF gets a new ID.
- **Runs are never overwritten.** Re-analysing a PDF adds a new run folder and refreshes `latest.json`.
- Writes are atomic, so a crash never leaves a half-written JSON file.
- Gatekeeper-rejected (non-reinsurance) documents are persisted too, with `run.status = NON_REINSURANCE_DOCUMENT`.

## HTTP endpoints (read-only)

| Endpoint | Returns |
|---|---|
| `GET /api/extractions` | `{documents: [...]}` from `index.json`, newest first |
| `GET /api/extractions/<document_id>` | latest record |
| `GET /api/extractions/<document_id>/runs` | `{runs: [run_id, ...]}` |
| `GET /api/extractions/<document_id>/runs/<run_id>` | that run's record |

`POST /api/contract/upload` and `GET /api/contract/sample` now return a `persistence` block
(`persisted`, `document_id`, `run_id`, `record_uri`, ...). If saving fails, the UI still gets its result, with `persisted: false` and the error.

## Record top-level keys (`extraction.json`)

| Key | Content |
|---|---|
| `record_type`, `record_schema_version` | `"contract_extraction"`, `"1.2.0"` |
| `canonical_schema` | version, SHA-256 of the 25-field schema definition, field count |
| `document` | `document_id`, `sha256`, `original_filename`, `file_size_bytes`, `page_count`, `source_uri`, `pdf_metadata` |
| `run` | `run_id`, `status`, `trigger` (upload/sample/evaluation/api), timestamps, `duration_ms`, `extraction_mode`, `engine` (version, git commit, dirty flag), `pipeline_config` |
| `classification` | gatekeeper verdict, document sub-type, markers found |
| `routing` | pages sent to the LLM, char/token estimates, per-page scores |
| `llm` | `provider` (who produced the output: `azure_foundry` / `groq` / null), `model_used`, `model_display`, `cascade` (provider + model + effort, in order), prompt SHA-256s, every `attempts[]` entry (provider, model, `skipped`, effort, latency, success/error, stop_reason, request_id, usage), `total_usage`, `discarded_items`, `raw_trace_ref` |
| `summary` | `umr`, `cedant`, `document_type` as `{value, source}`, plus `review_status` and `rejection_reason` |
| `fields` | **always 25**, in canonical order: `field_id, category, label, value, confidence, has_endorsement_override, override_details, evidence[], provenance`. Each evidence item has `page, quote, context, context_window` |
| `elements` | the 9 structural elements (active flag, linked fields, evidence, provenance) |
| `participants` | cedant summary + reinsurer list + `provenance` (which field or PDF scan each cedant value came from) |
| `kpis` | counts, including `fields_by_source` |
| `warnings` | e.g. `llm_unavailable:deterministic_rules_only`, `llm_provider_not_configured:azure_foundry:claude-opus-5-5`, `llm_cascade_fallback:...`, `engine_code_has_uncommitted_changes` |

Values are still **free text**. Typed values (amounts, currencies, dates) are planned for a later version.
UI-only data (highlight `rects`, `quick_jumps`) is not persisted.

## LLM providers (added in v1.2.0)

The extractor tries providers in this order and records every attempt:

1. **Claude Opus 5.5 on Azure AI Foundry** (`azure_foundry`, primary). Skipped with no network call when
   `ANTHROPIC_FOUNDRY_API_KEY` is empty; the attempt is kept with `skipped: true` and the record gets
   `llm_provider_not_configured:...` (a skip does not count as a cascade failure).
2. **Groq** (`groq`, fallback): `qwen/qwen3.8-27b` → `openai/gpt-oss-120b` → `openai/gpt-oss-20b`.

Claude usage is stored with both Anthropic keys (`input_tokens`, `output_tokens`, cache counters, `effort`) and
OpenAI-style keys (`prompt_tokens`, `completion_tokens`, `total_tokens`) so `total_usage` sums across providers.
A Claude refusal, truncated (`max_tokens`) answer or invalid JSON is a failed attempt and the cascade moves on.

## Context window (added in v1.1.0)

Every evidence item (all non-null fields and the 9 elements) carries a fixed window of the surrounding
document text, so a downstream agent sees qualifying notes next to a value. For example, a deposit premium table
followed by *"Minimum Premium for each Layer is 85% of the Deposit Premium for that Layer"*.

```json
"context_window": {
  "before": "…up to 300 characters before the match…",
  "match":  "the matched text (the evidence quote span)",
  "after":  "…up to 800 characters after the match…",
  "pages": [3, 4], "start_page": 3, "end_page": 4
}
```

- Sizes are recorded in `run.pipeline_config.context_window_before_chars` / `context_window_after_chars` (300 / 800).
  The window is uneven on purpose, because qualifying notes usually sit **below** a table or clause.
- The window **continues across page breaks**; `pages` lists every page it covers.
- It is cut to whole words, and the text is whitespace-normalised (same text the extractor reads).
- `context` (short, ~100 chars) is unchanged and is what the UI shows. `context_window` is **record-only** and never sent to the UI.
- Limitation: the window follows PyMuPDF's text order. In some table layouts a note can be extracted out of
  visual order and fall outside the window (see OPEN_POINTS.md).

## Field provenance — where each value came from

```json
"provenance": {
  "source": "llm | deterministic_rule | none",
  "model": "qwen/qwen3.8-27b",
  "llm_raw": { "val": "...", "pg": 4, "q": "...", "ov": true, "ov_note": "..." },
  "rule": { "rule_id": "contract.broker#2", "pattern": "...", "matched_page": 2 },
  "grounding": { "method": "exact_quote", "claimed_page": 4, "matched_page": 5, "page_drift": 1, "highlighted": true },
  "override_flag": { "llm_said": true, "accepted": true, "doc_has_amendment_markers": true },
  "post_processing": ["remapped_from:contract.umr"],
  "rejected_candidates": [ { "source": "llm", "reason": "quote_not_found_in_pdf", "raw_val": "...", "model": "..." } ],
  "null_reason": null
}
```

**`source`**
- `llm`: the LLM proposed the value **and** its verbatim quote was found in the PDF.
- `deterministic_rule`: a regex rule (`rule.rule_id` = `<field_id>#<pattern index>`) matched the PDF text.
- `none`: the value is null; `null_reason` explains why.

**`grounding.method`**
- `exact_quote`: the LLM's quote was found verbatim.
- `anchor_window_N`: only an N-word window of the quote was found (weaker).
- `regex_match`: the value came from a rule match.

**`rejected_candidates[].reason`**

| Reason | Meaning |
|---|---|
| `null_or_absent` | LLM said the field is not in the contract |
| `quote_not_found_in_pdf` | LLM value discarded because its quote couldn't be located (possible hallucination) |
| `redacted_without_markers_in_doc` / `_on_page` | LLM claimed "Redacted" but there are no redaction markers |
| `duplicate_field_id` | LLM returned the field more than once; the first grounded answer wins |
| `superseded_by_llm_value` | a rule also matched, but the grounded LLM value took precedence |
| `remapped_to:contract.reference`, `no_umr_label_in_pdf`, `removed_duplicate_of:contract.umr` | UMR / contract-reference clean-up |

**`null_reason`**

| Reason | Meaning |
|---|---|
| `llm_returned_null_and_no_rule_matched` | genuinely absent from the contract as far as the engine can tell |
| `llm_value_rejected_and_no_rule_matched` | the LLM answered, but its answer failed verification; worth a human look |
| `llm_omitted_field_and_no_rule_matched` | the LLM did not return the field at all |
| `llm_unavailable_and_no_rule_matched` | every model in the cascade failed |
| `removed_by_post_processing` | see `rejected_candidates` |
| `document_rejected_by_gatekeeper` | not a reinsurance contract |

## Versioning rules
- Additive changes (new keys) bump the minor version (e.g. `1.0.0` → `1.1.0` added `context_window`). Consumers must ignore unknown keys.
- Renaming or removing keys, or changing meanings, bumps the major version (`2.0.0`).
- `canonical_schema.hash` changes whenever a field id, category, label or LLM instruction in `schema.py` changes. Compare hashes before mixing records across runs.
