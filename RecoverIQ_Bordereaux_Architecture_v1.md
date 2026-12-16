# RecoverIQ — Bordereaux Intelligence Architecture (v1)

## 1. Objective
Add a Bordereaux Intelligence module to the existing RecoverIQ application. It must ingest broker Excel/CSV bordereaux, normalize and validate claim/premium/exposure records, roll claims up into loss-run views, match records to the correct approved treaty wording, calculate treaty response deterministically, and produce evidence-backed reconciliation findings.

This is an architecture proposal based on the supplied RecoverIQ ZIP. The separate Agentic Loss Run implementation was not available for code inspection; its screenshots only establish that its project has PDF, Excel, and Post_Processing areas with filenames suggesting extraction, segmentation, validation, aggregation and roll-up. Those implementation details and business rules remain unverified.

## 2. Existing RecoverIQ baseline (observed in ZIP)

- `server.py`: Python standard-library HTTP server and existing JSON APIs.
- `contract_intelligence/`: treaty document extraction, schema, evaluation, participants and routing.
- `contract_intelligence/schema.py`: canonical 25-field schema. It includes contract reference/period, layer retentions and limits, aggregate deductible, reinstatements, participation, hours clauses, loss occurrence definition, LAE/cash-loss rules, exclusions and endorsements. It does not currently expose a dedicated normalized `treaty_id` field in the listed canonical fields.
- `src/calculator.py`: deterministic single-claim and catastrophe-event calculations. Current simplified logic checks treaty date and peril, applies retention, caps by limit/capacity, and returns an audit trail.
- `src/reconciler.py`: reconciles calculated entitlement with bordereau billed/remitted transactions and emits leakage categories.
- `src/extractor.py` and `src/agents/`: document extraction, treaty agent, Groq client and explanation agent.
- `static/index.html`: single-page frontend with tabs for Contract Intelligence, workflow, Audit Workbench, Treaty Policy Intelligence and Treaty Capacity & Loss Run.
- Existing synthetic data includes `broker_bordereau.csv`, `claims_list.csv`, `treaties.json`, `events.json`, `treaty_loss_run.json` and reconciliation results.
- `broker_bordereau.csv` fields include `bdx_record_id`, `claim_id`, `policy_number`, `treaty_id`, broker, transaction date/type, gross loss reported, billed and remitted amounts, settlement status and aging.
- `claims_list.csv` fields include claim/policy/insured/location, loss date, peril, event, treaty ID, gross/paid/reserves, status, billed/received and report ID.

## 3. Target high-level architecture

```text
Contract PDF ──> Contract Intelligence ──> Treaty Terms Repository
                                              │
                                              │ treaty_id + effective dates + version
                                              ▼
Excel/CSV ──> Bordereaux Ingestion ──> Normalized Claim / Premium / Exposure Records
                                              │
                                              ▼
                                    Treaty Matching & Eligibility
                                              │
                                              ▼
                                    Loss Run Roll-up Engine
                                  (claim → occurrence → treaty/year)
                                              │
                                              ▼
                              Deterministic Treaty Calculation Engine
                                              │
                                              ▼
                           Billed / Received Reconciliation & Findings
                                              │
                                              ▼
                               Bordereaux Intelligence UI / Evidence
```

## 4. Proposed backend package

Create `src/bordereaux/` with the following modules:

- `models.py`: typed records for upload batch, source row, normalized claim, premium/exposure record, validation issue, roll-up and finding.
- `ingestion.py`: accept `.xlsx`, `.xls` (only if a supported reader is installed), and `.csv`; enforce size/type limits; preserve source filename, sheet and row number. Do not execute spreadsheet formulas/macros.
- `workbook_inspector.py`: enumerate worksheets, dimensions, headers and likely data regions; never silently assume the first sheet is the correct one.
- `column_mapping.py`: map source columns to canonical fields; support user confirmation for ambiguous mappings and persist mapping profiles.
- `normalization.py`: normalize dates, currencies, numeric values, identifiers, peril/status labels while retaining original values.
- `validation.py`: required-field, date, numeric, duplicate, referential-integrity and conflicting-record checks. Return row-level issues, not silent drops.
- `rollup.py`: deterministic claim → occurrence/event → treaty → treaty-year/portfolio aggregation, with traceable membership and explicit aggregation rules.
- `treaty_matching.py`: match by normalized treaty ID, then validate coverage period, treaty version, layer, currency and relevant contract references. Ambiguous or missing matches go to human review; do not fuzzy-match into an automatic financial decision.
- `evidence.py`: attach source workbook, sheet, row, original cell values, normalized values, treaty document/page/section citations and calculation steps.
- `service.py`: orchestrate the pipeline and provide stable service functions for the HTTP layer.

Potential dependencies: `openpyxl` for `.xlsx`; `xlrd` only if legacy `.xls` support is required; use Python `csv` for CSV. Add dependencies only after checking the project environment and tests.

## 5. Treaty terms repository and matching

Contract Intelligence remains the owner of treaty document extraction. Bordereaux Intelligence must not re-extract the treaty PDF on every spreadsheet upload.

Introduce a normalized treaty record (initially JSON-backed to fit the existing project; move to a database only if required):

- `treaty_id` (normalized stable key)
- `contract_reference` / `umr`
- `version_id`
- `effective_from`, `effective_to`
- `status` (`draft`, `needs_review`, `approved`, `superseded`)
- `currency`
- `layers[]`: layer identifier, attachment/retention, limit, participation, basis
- `covered_perils[]`, `excluded_perils[]`
- occurrence definition and hours clause
- aggregate deductible/limit and reinstatement terms
- LAE/cash-loss treatment
- inuring terms and endorsements
- source document ID, page/section references and extracted quotations
- extraction confidence and human approval metadata

Important: the existing canonical 25-field schema has useful wording fields but no explicit dedicated treaty ID field. Add a mapping/normalization layer rather than assuming contract reference and treaty ID are interchangeable. Preserve multiple treaty versions and endorsements; effective date selection must be explicit.

## 6. Matching sequence

1. Read `treaty_id` from the bordereaux row or mapped column.
2. Normalize formatting only (case/whitespace/known separators); retain raw value.
3. Find exact treaty ID in the approved treaty repository.
4. Filter by loss date and treaty effective period.
5. Resolve contract version and endorsement precedence.
6. Determine applicable layer and currency.
7. Validate peril, coverage basis, occurrence definition, hours clause and exclusions.
8. If any required term is missing, contradictory, unapproved or ambiguous, mark `REVIEW_REQUIRED` and do not calculate a definitive recovery.
9. Send resolved, approved terms and eligible loss basis to the deterministic calculator.
10. Store full match rationale and source evidence.

## 7. Loss Run Roll-up requirements

Provide four levels, each drillable to its source rows:

- Claim: gross incurred, paid, case reserves, expenses/LAE if supplied, recoveries, dates and status.
- Occurrence/event: claims grouped only where event/occurrence rules support it; retain grouping rationale and hours-clause window.
- Treaty/layer: eligible loss, retention/attachment erosion, recoverable, limit usage, billed, received and remaining capacity.
- Treaty year/portfolio: aggregate deductible/limit usage, cumulative recoveries, reinstatements and year-to-date totals where treaty wording supports them.

Do not equate gross incurred with ultimate net loss. Do not add paid + incurred if incurred already includes paid. Define canonical financial fields and formulas explicitly, with currency and valuation/as-of date. Handle reserve development as dated snapshots if available; otherwise label it unavailable.

## 8. Calculation guardrails

The existing `src/calculator.py` is a useful baseline but currently implements simplified per-claim and catastrophe-event formulas. It does not yet demonstrate full treaty-wording interpretation, multi-layer allocation, reinstatement handling, aggregate deductible/exhaustion, participation, inuring reinsurance, LAE treatment or robust hours-clause grouping.

Extend it only through explicit, tested treaty-term inputs. Do not use an LLM to calculate money. LLMs may assist extraction/classification/explanation; deterministic code performs arithmetic. Every result must show formula, inputs, rounding, currency, source records and treaty wording citations. Uncertain treaty terms require human review.

## 9. Proposed API surface

Follow the existing `server.py` JSON API conventions initially, but keep business logic outside the handler:

- `POST /api/bordereaux/upload`: receive one workbook/CSV and create an upload batch.
- `GET /api/bordereaux/batches/{batch_id}`: batch status and summary.
- `GET /api/bordereaux/batches/{batch_id}/preview`: sheets, mapped columns and sample rows.
- `POST /api/bordereaux/batches/{batch_id}/mapping`: confirm column mapping.
- `POST /api/bordereaux/batches/{batch_id}/process`: validate, normalize, match and roll up.
- `GET /api/bordereaux/batches/{batch_id}/results`: KPIs, roll-ups and findings.
- `GET /api/bordereaux/findings/{finding_id}`: full calculation and evidence drill-down.

Use safe path handling, upload size limits, filename sanitization, JSON error responses and batch-scoped storage. If the standard-library server's routing complexity becomes limiting, discuss a framework migration separately; do not silently migrate as part of this feature.

## 10. Frontend experience

Add one new top-level `Bordereaux Intelligence` tab to `static/index.html`, reusing existing typography, colors, cards, tables, buttons and navigation conventions. Internal sections:

1. Upload & batch selection.
2. Workbook preview & column mapping.
3. Validation exceptions.
4. Loss Run Roll-up (claim / occurrence / treaty / treaty-year).
5. Treaty matching and wording evidence.
6. Financial analysis and reconciliation.
7. Findings and export.

Do not expose internal Python module names as user-facing navigation. Keep Contract Intelligence and all existing tabs unchanged. Make every displayed financial metric drillable to supporting rows and treaty clauses.

## 11. Testing strategy

- Unit tests for file validation, mapping, normalization, duplicate detection and each roll-up level.
- Treaty matching tests: exact match, unknown ID, duplicate IDs, overlapping versions, out-of-period loss, unapproved treaty and missing wording.
- Calculation tests for attachment/retention, limit, participation, aggregate deductible, occurrence grouping, reinstatement and exclusions once approved business rules are specified.
- Reconciliation tests for billed vs entitled vs received and transaction aggregation.
- API tests for upload, preview, mapping, process, results and malformed inputs.
- Regression tests for all existing Contract Intelligence, calculator, reconciler and server tests.
- Synthetic fixtures only; no confidential EXL material.

## 12. Implementation phases

**Phase 0 — Baseline:** run existing tests, document current API/data contracts and capture a clean Git checkpoint.

**Phase 1 — Data model and ingestion:** models, CSV/XLSX reader, workbook preview and source-row lineage. No recovery calculations yet.

**Phase 2 — Mapping and validation:** user-confirmed column mapping, normalization, duplicate and quality checks.

**Phase 3 — Treaty repository/matching:** normalized treaty ID, versioning, approval status and wording evidence. Start with existing synthetic treaty data and Contract Intelligence output mapping.

**Phase 4 — Loss Run Roll-up:** claim, occurrence, treaty and treaty-year summaries with traceable aggregation.

**Phase 5 — Treaty calculations and reconciliation:** extend deterministic engine only for verified business rules and tested treaty terms.

**Phase 6 — Frontend:** add the new tab and drill-down screens using current UI patterns.

**Phase 7 — Regression and acceptance:** verify existing modules remain functional and test the end-to-end synthetic workflow.

## 13. Decisions required before financial logic is finalized

- Exact definition and source of `TTF` in the business requirement.
- Whether bordereaux include claims only, or premium and exposure files too.
- Canonical definition of gross incurred, paid, outstanding, ultimate net loss and LAE.
- Occurrence/event grouping rules and hours-clause interpretation.
- Per-risk vs per-occurrence basis, layer ordering, participation and inuring order.
- Aggregate deductible/limit and reinstatement mechanics.
- Whether billed/remitted amounts are transaction-level or cumulative snapshots.
- Currency conversion policy and valuation/as-of date.
- Human approval requirements for extracted treaty wording and ambiguous matches.

## 14. Non-goals for the first release

- Replacing Contract Intelligence.
- Automatically interpreting uncertain treaty wording into binding financial decisions.
- Building a generic spreadsheet formula execution engine.
- Treating every claim with the same Treaty ID as one occurrence.
- Treating the screenshot-only Agentic Loss Run architecture as verified source-code behavior.

## 15. Definition of done

A user can upload a synthetic bordereaux workbook, preview and map columns, see row-level validation, match records to an approved treaty version, inspect claim/occurrence/treaty roll-ups, view deterministic calculations with source evidence, and export findings. Existing Contract Intelligence and current regression tests continue to pass.
