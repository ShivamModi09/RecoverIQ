# RecoverIQ Test Case 01: Marine & Energy XL 2026 (synthetic)

**Contract:** `Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf`, 32 pages, London-market MRC slip plus full wording.
All parties, references and figures are fictitious. A small grey footer and the PDF metadata mark it as synthetic.

## What's in the folder
| File | Use |
|---|---|
| `Meridian_ME_XL_2026_Contract_...pdf` | Input to the extraction agent. **Do not give the agent the answer key.** |
| `answer_key.json` | Ground truth: 95 fields, each with value, exact quote and page; distractors; 3 loss scenarios |
| `answer_key_flat.csv` | Same fields, one row each, for eyeballing or for an eval script |
| `generator/` | Python that produced everything (`gt.py` = single source of truth). Rebuild with `python build.py && python scan.py && python answer_key.py && python write_outputs.py` (needs reportlab, pypdf, poppler, tesseract) |

## Document map
p1 cover · p2 contents · p3–5 Risk Details · p6 Information · p7–9 Security Details (written-line stamps) · p10 Subscription Agreement + Fiscal · p11 Brokerage · p12–24 Wording (44 articles) · **p25 Execution page (scanned)** · p26–27 Schedule B signed lines · p28 Schedules C/D/E · p29 Endt 1 · p30 Endt 2 · **p31–32 Endt 3 (scanned, no text layer)**

## Programme at a glance (100%, USD)
| Layer | Limit xs Retention | Reinst. | Notes |
|---|---|---|---|
| 1 | 15m xs 10m → **12.5m xs 12.5m from 1 Jun 2026** | 2 @ 100% | AAD 5m; agreement limit 45m → **37.5m** |
| 2 | 25m xs 25m | 1 @ 100% | |
| 3 | 50m xs 50m | 1 @ 100% | GoM Named Windstorm: 1 limit annual aggregate, no reinstatement |
| 4 | 75m xs 100m | 1 @ 100% | GoM Named Windstorm: 1 limit annual aggregate, no reinstatement |

Order is 95% of 100%. There are 12 reinsurers at inception, including 3 Lloyd's syndicates. Castellan is replaced by Harrow Bay from 15 Aug 2026.

## Built-in traps (what a good agent must get right)
1. **Endorsements override the base text.** Named Windstorm hours 72 → 96 and cash loss 2.5m → 5m (Endt 1); Layer 1 restructure from 1 Jun (Endt 2); security change (Endt 3).
2. **Slip vs wording conflict.** Wording Art. 8.2 says reinstatement premium is pro rata as to amount *and time*. The Risk Details say amount only and prevail under Art. 38.2.
3. **Written vs signed lines.** The stamps show written lines (L1 125%, L2 110%, L4 104%). Signed lines appear only in Schedule B, and L4 has 4-decimal rounding on the leader.
4. **Cross-references.** Inuring covers are only listed in Schedule C, and the GoM area is only defined in Schedule D. The GoM sub-limit sits inside the Risk Details LIMIT section.
5. **Disregarded covers.** The Aggregate Stop Loss and the GoM ILW do *not* inure.
6. **Scanned pages.** Endt 3 and the execution page need OCR, and a "Received" stamp overlaps the header text.
7. **Distractors.** Expiring 2025 structure, modelled PMLs, the largest-risk line, loss history, and Schedules A/B labelled "as at inception".

## Loss scenarios (applied in date order)
| ID | Event | ULN (100%) | Expected recovery (95% order) | Reinstatement premium due | What it tests |
|---|---|---|---|---|---|
| S1 | North Sea collision, 3 Mar 2026 | 31.22m | **15,409,000** | 5,963,347.60 | GBP→USD conversion, AAD, LAE in / staff costs out, pre-Endt 2 terms, Castellan on risk |
| S2 | Hurricane Delphine (GoM), 14 Sep 2026 | 89.50m | **73,150,000** | 9,993,327.40 | 96h clause (one event, not two), inuring QS and cargo XL, ILW disregarded, post-Endt 2/3 terms, partial L2 reinstatement, GoM no-reinstatement |
| S3 | Ransomware at Rotterdam terminal, 20 Oct 2026 | 14.00m | **0** | 0 | CL380 cyber exclusion overrides the original policy write-back |

Per-layer and per-reinsurer splits are in `answer_key.json → loss_scenarios`.

## Suggested eval metrics
- Field accuracy: value matches the key, with time-varying values requiring every version and its effective date.
- Evidence accuracy: the cited page matches and the quote is found in the document.
- Trap score: the 7 trap types above, pass or fail each.
- Human-review calibration: low-confidence flags should fall mainly on the `difficulty: hard` fields.
