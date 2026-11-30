"""Generates and verifies the answer key against the final PDF.
Every evidence quote is located in the PDF text (or OCR text for scanned pages); the build fails if any quote
cannot be found."""
import json, re, csv, subprocess, os
from decimal import Decimal as D
from pypdf import PdfReader
from gt import *

PDF = "Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf"
PM = json.load(open("pagemap.json"))
SCANNED = {PM["scan_execution"], PM["scan_endt3_p1"], PM["scan_endt3_p2"]}

def norm(t):
    t = t.replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", t).strip().lower()

def alnum(t):
    return re.sub(r"[^a-z0-9%.]", "", t.lower())

reader = PdfReader(PDF)
TEXT = {}
for i, p in enumerate(reader.pages, 1):
    if i in SCANNED:
        subprocess.run(["pdftoppm", "-r", "220", "-gray", "-png", "-f", str(i), "-l", str(i), "-singlefile", PDF, f"/tmp/ocr{i}"], check=True)
        TEXT[i] = ("ocr", subprocess.run(["tesseract", f"/tmp/ocr{i}.png", "-"], capture_output=True, text=True).stdout)
    else:
        TEXT[i] = ("text", subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), PDF, "-"], capture_output=True, text=True).stdout)

def locate(quote, after=None):
    q = norm(quote); qa = alnum(quote)
    start = PM[after] if after else 1
    hits = []
    for i in range(1, len(reader.pages) + 1):
        kind, t = TEXT[i]
        ok = (q in norm(t)) if kind == "text" else (qa in alnum(t))
        if ok:
            hits.append(i)
    chosen = [h for h in hits if h >= start]
    return (chosen[0] if chosen else (hits[0] if hits else None)), hits

FIELDS = []
def F(fid, cat, label, value, quotes, after=None, difficulty="easy", trap=None, effective=None, notes=None):
    ev = []
    for q in quotes:
        if isinstance(q, tuple):
            q, aft = q
        else:
            aft = after
        pg, hits = locate(q, aft)
        ev.append(dict(page=pg, quote=q, source="scanned page (OCR required)" if pg in SCANNED else "text layer"))
    FIELDS.append(dict(field_id=fid, category=cat, label=label, value=value, effective=effective,
                       evidence=ev, difficulty=difficulty, trap=trap, notes=notes))

# ======================================================= A. identification
F("contract.umr", "Identification", "Unique Market Reference", UMR, ["B0917ME2604512"], "risk_details")
F("contract.type", "Identification", "Contract type", "Marine and Energy Excess of Loss Reinsurance (whole account, 4 layers)",
  ["Whole account protection written on a Losses Occurring During basis, in four Layers."])
F("contract.basis", "Identification", "Coverage basis", "Losses Occurring During (LOD)",
  ["This Contract is written on a Losses Occurring During basis."])
F("contract.reinsured", "Parties", "Reinsured entities", REINSURED,
  ["Meridian Marine & Energy Insurance Company, 2400 Post Oak Boulevard", "Meridian Marine & Energy Insurance (UK) Limited, 12 Mincing Lane"])
F("contract.broker", "Parties", "Placing broker / Intermediary", "Halyard Re Brokers Limited (Broker No. 0917)",
  ["Halyard Re Brokers Limited is hereby recognised as the Intermediary"])
F("contract.period", "Period", "Period of cover", {"from": "2026-01-01 00:01 LST", "to": "2026-12-31 24:00 LST", "time_basis": "Local Standard Time at place of loss"},
  ["commencing at 00:01 hours Local Standard Time on 1 January 2026 and ending at 24:00 hours Local Standard Time on 31 December 2026"])
F("contract.currency", "Currency", "Contract currency", "USD",
  ["The currency of this Contract is United States Dollars (USD)"])
F("contract.governing_law", "Legal", "Governing law", "England and Wales",
  ["This Contract shall be governed by and construed in accordance with the laws of England and Wales."])
F("contract.arbitration", "Legal", "Dispute resolution", "Arbitration, seat London, three arbitrators (ARIAS (UK) Rules); 10 years' experience required",
  ["The seat of arbitration shall be London, England"])
F("contract.service_of_suit", "Legal", "Service of Suit", "Applies to Meridian Marine & Energy Insurance Company only, solely to enforce an arbitration award; agent Calloway Pryce LLP, New York",
  ["solely for the purpose of enforcing an arbitration award"], difficulty="medium")

# ======================================================= B. business covered
F("cover.classes", "Business covered", "Classes of business covered",
  ["Hull and Machinery (incl. IV, disbursements, freight, mortgagees' interest, LoH)", "Cargo and Specie (incl. stock throughput, fine art in transit)",
   "Upstream Energy (PD, OEE, Control of Well, Energy Construction, LOPI in package)", "Builders' Risks (vessels and offshore units)",
   "Marine Liabilities (Charterers', Ports & Terminals, Ship Repairers', Stevedores')", "Yachts and Pleasure Craft"],
  ["(f) Yachts and Pleasure Craft"])
F("cover.sublimit.specie", "Business covered", "Specie limit any one Original Policy (100%)", 10_000_000,
  ["Specie shall be limited to USD 10,000,000 any one Original Policy (100%)"], difficulty="medium")
F("cover.sublimit.control_of_well", "Business covered", "Control of Well limit any one Original Policy (100%)", 25_000_000,
  ["the latter limited to USD 25,000,000 any one Original Policy (100%)"], difficulty="medium")
F("cover.sublimit.marine_liabilities", "Business covered", "Marine Liabilities limit any one Original Policy (100%)", 50_000_000,
  ["limited to USD 50,000,000 any one Original Policy (100%)"], difficulty="medium")
F("cover.territory", "Territory", "Territorial scope",
  "Worldwide incl. transit; excludes Upstream Energy E&P north of 70 deg N except Norwegian Continental Shelf south of 72 deg N",
  ["This Contract shall cover losses occurring anywhere in the world", "situated north of latitude 70 degrees North"], difficulty="medium")

# ======================================================= C. layers / limits / retentions
for k, Lr in LAYERS.items():
    lim_q = {1: "USD 15,000,000", 2: "USD 25,000,000", 3: "USD 50,000,000", 4: "USD 75,000,000"}
    ret_q = {1: "Layer 1: USD 10,000,000 each and every Loss Occurrence.", 2: "Layer 2: USD 25,000,000 each and every Loss Occurrence.",
             3: "Layer 3: USD 50,000,000 each and every Loss Occurrence.", 4: "Layer 4: USD 100,000,000 each and every Loss Occurrence."}
    if k == 1:
        F("layer_1.limit", "Limits", "Layer 1 limit each and every Loss Occurrence (100%)",
          [{"value": 15_000_000, "applies_to": "Loss Occurrences commencing 2026-01-01 to 2026-05-31"},
           {"value": 12_500_000, "applies_to": "Loss Occurrences commencing on/after 2026-06-01 (Endorsement No. 2)"}],
          [(f"WRITTEN LINES - LAYER 1 (USD 15,000,000 xs USD 10,000,000)", "security_details"),
           ("(a) Limit: USD 15,000,000 each and every Loss Occurrence is deleted and replaced by USD 12,500,000 each and every Loss Occurrence.", "endt_2")],
          difficulty="hard", trap="Endorsement No. 2 changes Layer 1 mid-term; Schedule A still shows inception values.")
        F("layer_1.retention", "Retentions / Attachments", "Layer 1 retention (attachment point) each and every Loss Occurrence",
          [{"value": 10_000_000, "applies_to": "Loss Occurrences commencing 2026-01-01 to 2026-05-31"},
           {"value": 12_500_000, "applies_to": "Loss Occurrences commencing on/after 2026-06-01 (Endorsement No. 2)"}],
          [(ret_q[1], "risk_details"), ("(b) Retention: USD 10,000,000 each and every Loss Occurrence is deleted and replaced by USD 12,500,000 each and every Loss Occurrence.", "endt_2")],
          difficulty="hard", trap="Endorsement No. 2. Also: Information section shows expiring 2025 Layer 1 as USD 12,500,000 xs USD 10,000,000 - a distractor.")
        F("layer_1.agreement_limit", "Agreement limits", "Layer 1 Agreement Limit (100%)",
          [{"value": 45_000_000, "applies_to": "as placed at inception"},
           {"value": 37_500_000, "applies_to": "whole period, from 2026-06-01, inclusive of amounts paid on earlier Loss Occurrences (Endorsement No. 2)"}],
          [("the Reinsurers' liability under Layer 1 shall not exceed USD 37,500,000 in all", "endt_2")], difficulty="hard",
          trap="Agreement limit is not simply limit x (1 + reinstatements) after the restructure.")
        F("layer_1.deposit_premium", "Premium", "Layer 1 Deposit Premium (100%)",
          [{"value": 7_770_000, "applies_to": "at inception"}, {"value": ENDT2["deposit"], "applies_to": "as amended by Endorsement No. 2"}],
          [(f"Layer 1 Deposit Premium is amended from USD 7,770,000 to {usd(ENDT2['deposit'])} (100%)", "endt_2")], difficulty="hard")
        F("layer_1.minimum_premium", "Premium", "Layer 1 Minimum Premium (100%)",
          [{"value": 6_604_500, "applies_to": "at inception"}, {"value": ENDT2["minimum"], "applies_to": "as amended by Endorsement No. 2"}],
          [(f"Layer 1 Minimum Premium is amended from USD 6,604,500 to {usd(ENDT2['minimum'])} (100%)", "endt_2")], difficulty="hard")
        F("layer_1.rate", "Premium", "Layer 1 adjustable rate on GNPI",
          [{"value": "1.85%", "applies_to": "GNPI written before 2026-06-01"}, {"value": "1.62%", "applies_to": "GNPI written on/after 2026-06-01"}],
          [("The Layer 1 Adjustable Rate is amended to 1.62% in respect of GNPI written on or after 1 June 2026", "endt_2")], difficulty="hard")
        F("layer_1.return_premium_endt2", "Premium", "Layer 1 return premium under Endorsement No. 2 (100%)", ENDT2["return_prem"],
          [(f"Return premium of {usd(ENDT2['return_prem'])} (100%) shall be credited", "endt_2")], difficulty="medium")
    else:
        F(f"layer_{k}.limit", "Limits", f"Layer {k} limit each and every Loss Occurrence (100%)", Lr["limit"],
          [(f"WRITTEN LINES - LAYER {k} ({usd(Lr['limit'])} xs {usd(Lr['retention'])})", "security_details")])
        F(f"layer_{k}.retention", "Retentions / Attachments", f"Layer {k} retention (attachment point) each and every Loss Occurrence", Lr["retention"],
          [(ret_q[k], "risk_details")], trap=("Unchanged by Endorsement No. 2 (explicitly confirmed)." if k == 2 else None))
        F(f"layer_{k}.agreement_limit", "Agreement limits", f"Layer {k} Agreement Limit (100%)", Lr["agg_limit"],
          [(usd(Lr["agg_limit"]), "risk_details")], difficulty="medium")
        F(f"layer_{k}.deposit_premium", "Premium", f"Layer {k} Deposit Premium (100%)", Lr["deposit"], [(usd(Lr["deposit"]), "risk_details")])
        F(f"layer_{k}.minimum_premium", "Premium", f"Layer {k} Minimum Premium (100%)", Lr["minimum"], [(usd(Lr["minimum"]), "risk_details")])
        F(f"layer_{k}.rate", "Premium", f"Layer {k} adjustable rate on GNPI", f"{Lr['rate']}%", [(f"{Lr['rate']}%", "risk_details")])
    F(f"layer_{k}.reinstatements", "Reinstatements", f"Layer {k} number of reinstatements and premium",
      {"count": Lr["reinst"], "premium_pct": 100},
      [("Layer 1: two full reinstatements at 100% additional premium." if k == 1 else
        "Layers 2, 3 and 4: one full reinstatement at 100% additional premium.", "risk_details")])

F("programme.exhaustion_point", "Limits", "Programme exhaustion point (top of Layer 4)", 175_000_000,
  ["the programme top has been extended to USD 175,000,000"], difficulty="medium",
  notes="Derivable from Layer 4: USD 75m xs USD 100m.")
F("programme.order", "Treaty participation", "Reinsurers' order / cedant co-participation",
  {"order_pct_of_100": 95, "reinsured_retains_net_pct": 5},
  ["95% of 100% of each Layer.", "The Reinsured shall in addition retain net and unreinsured 5% of each Layer"], difficulty="medium",
  trap="Signed lines are % of the 95% order, not of 100%.")
F("layer_1.aad", "Retentions / Attachments", "Annual Aggregate Deductible", {"layer_1": 5_000_000, "layers_2_4": None},
  ["Layer 1 only: USD 5,000,000 in the annual aggregate"], difficulty="medium",
  notes="AAD unchanged by Endorsement No. 2. Losses within the AAD do not trigger reinstatement premium or erode the Agreement Limit (Art. 7.2).")
F("limit.gom_named_windstorm", "Limits", "Gulf of Mexico Named Windstorm special aggregate (Layers 3 and 4)",
  {"layer_3_annual_aggregate": 50_000_000, "layer_4_annual_aggregate": 75_000_000, "reinstatement": "none", "erodes_agreement_limit": True},
  ["being USD 50,000,000 in the aggregate under Layer 3 and USD 75,000,000 in the aggregate under Layer 4"], difficulty="hard",
  trap="Buried in the LIMIT section of Risk Details; GoM area defined only in Schedule D.")
F("limit.terrorism", "Limits", "Terrorism aggregate", "One Limit in the annual aggregate per Layer",
  ["Reinsurers shall not be liable for more than one Limit in the annual aggregate per Layer for terrorism losses"], difficulty="medium")

# ======================================================= D. reinstatement premium basis (conflict)
F("reinstatement.premium_basis", "Reinstatements", "Reinstatement premium calculation basis",
  "100% of Reinsurers' premium for the Layer, pro rata as to amount reinstated only, irrespective of unexpired period",
  [("pro rata as to the fraction of the Limit reinstated only, irrespective of the unexpired period of this Contract", "risk_details"),
   ("calculated pro rata as to the amount reinstated and pro rata as to the unexpired period", "art_8"),
   ("In the event of any inconsistency or conflict between the Risk Details and this Wording, the Risk Details shall prevail.", "art_38")],
  difficulty="hard", trap="Wording Art. 8.2 says pro rata as to amount AND time; Risk Details prevail per Art. 38.2.")
F("reinstatement.calc_and_payment", "Reinstatements", "Reinstatement premium calculation & payment",
  "Calculated on Deposit Premium, adjusted on Adjusted Premium; payable with the loss settlement; Reinsurers may deduct from loss payment",
  ["Reinstatement premium shall be calculated in the first instance on the Deposit Premium"], difficulty="medium")

# ======================================================= E. loss occurrence / hours
F("loss_occurrence.definition", "Loss occurrence", "Loss Occurrence definition",
  "All individual losses arising out of and directly occasioned by one catastrophe or one event, limited by hours clause; marine aggregation rules for H&M (one accident), cargo (one vessel/conveyance/location per voyage), upstream energy (one event at one installation/field)",
  ["shall mean all individual losses arising out of and directly occasioned by one catastrophe or one event"], difficulty="medium")
F("hours.named_windstorm", "Hours clause", "Named Windstorm hours", {"value": 96, "original_wording_value": 72},
  [("96 consecutive hours", "endt_1"), ("Named Windstorm: hurricane, typhoon, cyclone, tropical storm or other named windstorm", "art_9")],
  difficulty="hard", trap="Wording table says 72 hours; Endorsement No. 1 amends to 96 from inception.")
for key, (name, desc, hrs) in zip(["earthquake", "riot", "flood", "freeze", "other"], HOURS[1:]):
    lim = {"riot": "within one city, town, village or port", "flood": "within same river basin or watershed"}.get(key)
    F(f"hours.{key}", "Hours clause", f"{name} hours", {"value": hrs, "further_limitation": lim},
      [({"earthquake": "seaquake, tsunami", "riot": "Within the limits of one city, town,", "flood": "Within the same river basin or",
         "freeze": "Freeze: freeze, ice, snow and/or ice floe", "other": "Other: any other catastrophic event not specified above"}[key], "art_9")],
      difficulty="medium")
F("hours.selection_rules", "Hours clause", "Hours clause selection rules",
  "Reinsured chooses start; not earlier than first recorded individual loss; no overlap; may split longer events into multiple Loss Occurrences",
  ["no two periods of consecutive hours shall overlap"], difficulty="medium")
F("loss_occurrence.aggregation", "Loss occurrence", "Aggregation across policies/classes", "Permitted",
  ["arising from the same Loss Occurrence may be aggregated"])

# ======================================================= F. ULN / expenses / ECO
F("uln.definition", "Expense treatment", "Ultimate Net Loss", "Sum actually paid after deducting recoveries, salvages and inuring reinsurance (whether collected or not)",
  ["shall mean the sum actually paid by the Reinsured in settlement of losses or liability after making deductions"], difficulty="medium")
F("expenses.lae_treatment", "Expense treatment", "Loss Adjustment Expense treatment",
  "Included within ULN (not in addition) - subject to Retention and Limit; staff salaries/overheads excluded",
  ["shall be included within, and not in addition to, the Ultimate Net Loss"], difficulty="medium")
F("expenses.dj_expenses", "Expense treatment", "Declaratory Judgment Expenses", "Included within ULN", ["Declaratory Judgment Expenses, interest on judgments and expenses of litigation"])
F("expenses.excluded_internal", "Expense treatment", "Internal staff costs", "Excluded",
  ["but shall exclude all salaries and office expenses of the Reinsured's permanent staff"])
F("eco_xpl", "Expense treatment", "ECO / XPL", {"covered_pct": 90, "retained_pct": 10, "within_limit": True, "fraud_carve_out": True},
  ["to the extent of 90% of such loss; the remaining 10% shall be retained by the Reinsured net and unreinsured"], difficulty="medium")

# ======================================================= G. inuring
F("inuring.list", "Inuring reinsurance", "Inuring reinsurances",
  [{"name": "Upstream Energy Quota Share Treaty", "ref": "QS-UE-2026", "terms": "30% ceded", "inures": True},
   {"name": "Cargo & Specie Risk Excess of Loss Treaty", "ref": "RXL-CS-2026", "terms": "USD 7.5m xs USD 2.5m each risk", "inures": True},
   {"name": "Facultative reinsurances", "ref": "various", "inures": True}],
  [("QS-UE-2026", "sched_c"), ("RXL-CS-2026", "sched_c"), ("whether such recoveries are actually collected or not", "art_12")],
  difficulty="hard", trap="Wording only cross-refers to Schedule C.")
F("inuring.disregarded", "Inuring reinsurance", "Reinsurances disregarded (do not inure)",
  [{"name": "Marine Whole Account Aggregate Stop Loss", "ref": "ASL-MW-2026"}, {"name": "Gulf of Mexico Industry Loss Warranty", "ref": "ILW-GOM-2026"}],
  [("ASL-MW-2026", "sched_c"), ("ILW-GOM-2026", "sched_c")], difficulty="hard")
F("net_retained_lines", "Inuring reinsurance", "Net retained lines", "Applies only to portion retained net",
  ["This Contract applies only to that portion of any Original Policy which the Reinsured retains net"])

# ======================================================= H. exclusions
F("exclusions.list", "Exclusions", "Exclusions",
  ["War etc. (write-back: hull & cargo war/strikes on standard clauses with <=7 days notice, excl. JWC Listed Areas)",
   "Nuclear (NIEC PD & Liability - Reinsurance)", "CL370 radioactive / CBBE weapons", "CL380 cyber attack (applies despite original write-back)",
   "Communicable disease (carve-back for cargo deterioration from quarantine delay)", "P&I (except Charterers' Liability)",
   "Seepage/pollution unless sudden & accidental (72h discovery / 30 days report); wreck removal capped at 25% of PD loss",
   "Financial guarantee, credit, political risk, surety, bonds, contract frustration", "Stand-alone LOPI/BI or waiting period < 30 days",
   "Energy Construction > USD 1.5bn TCV; drilling in > 3,000 m water depth (unless leader agrees)", "Punitive/exemplary damages (save ECO/XPL)",
   "Pools/associations; XL assumed (except upstream risk XL)", "Land-based property > 25 km inland (except cargo in transit, onshore upstream)",
   "Terrorism (except with permitted war/strikes; 1 limit annual aggregate)", "Sanctioned business (LMA3100)"],
  [("Institute Cyber Attack Exclusion Clause (CL380)", "art_5"), ("Energy Construction risks where the original total contract value exceeds USD 1,500,000,000", "art_5"),
   ("shall in any event be limited to 25% of the physical damage loss to the same vessel or unit", "art_5")],
  difficulty="hard", notes="15 numbered exclusions plus an inadvertent-acceptance proviso for 5.6, 5.8, 5.9, 5.12 (30 days).")

# ======================================================= I. premium & money
F("premium.gnpi_estimate", "Premium", "Estimated GNPI", GNPI_EST, [("estimated at USD 420,000,000", "risk_details")])
F("premium.minimum_pct", "Premium", "Minimum premium as % of deposit", 85, ["Minimum Premium for each Layer is 85% of the Deposit Premium"])
F("premium.instalments", "Premium", "Deposit premium instalments",
  "4 equal quarterly instalments in advance: 1 Jan, 1 Apr, 1 Jul, 1 Oct 2026; settlement due 60 days after each",
  ["four equal quarterly instalments in advance on 1 January, 1 April, 1 July and 1 October 2026"])
F("premium.adjustment", "Premium", "Premium adjustment", "GNPI statement within 90 days of expiry; adjustment premium within 30 days of agreement",
  ["Premium to be adjusted within 90 days of expiry."])
F("premium.brokerage", "Premium", "Brokerage", "10% of gross premium (incl. deposit, adjustment and reinstatement premiums)", ["10.00% of gross premium"])
F("tax.fet", "Currency & tax", "US Federal Excise Tax", {"rate_pct": 1, "applies_to": [n for n, v in REINSURERS.items() if v["fet"]]},
  [("US Federal Excise Tax at 1% of premium is applicable to the shares of", "fiscal")], difficulty="medium")
F("currency.rate_of_exchange", "Currency & tax", "Rate of exchange provisions",
  "Non-USD premiums/losses converted at Reinsured's book rates on date booked/paid; LAE at date paid; retention test in USD",
  ["converted into USD at the rates of exchange used by the Reinsured in its books of account"], difficulty="medium")
F("late_payment_interest", "Currency & tax", "Late payment interest", "3-month USD SOFR + 2% p.a. after 30 days (not on bona fide disputes)",
  ["Secured Overnight Financing Rate (SOFR) plus 2% per annum"])

# ======================================================= J. claims
F("claims.notice", "Claims", "Notice of loss",
  "Within 30 days of loss estimated to hit the programme or reaching 50% of Layer 1 retention; always notify GoM NW, fatality, TL > USD 25m insured value, blowout",
  ["or which reaches 50% of the Retention of Layer 1"], difficulty="medium")
F("claims.settlement_days", "Claims", "Loss settlement period", "30 days after acceptable proof of loss", ["Loss settlements shall be payable by the Reinsurers within 30 days"])
F("claims.cooperation_threshold", "Claims", "Claims control threshold", 10_000_000, ["is estimated to exceed USD 10,000,000, the Reinsured shall consult"])
F("claims.agreement_parties", "Claims", "Claims agreement parties",
  {"layers_1_2": "Syndicate 7314 alone if ULN <= USD 10m, else 7314 + Northgate jointly", "layers_3_4": "Northgate + Syndicate 5188 jointly"},
  [("Layers 3 and 4: Northgate Reinsurance AG and Lloyd's Syndicate 5188 (CRV) jointly.", "subscription")], difficulty="medium")
F("claims.cash_loss", "Claims", "Cash loss limit (100%)", {"value": 5_000_000, "original_value": 2_500_000, "payable_within_days": 14},
  [("the amount of USD 2,500,000 (100%) is deleted and replaced by USD 5,000,000", "endt_1"), ("in excess of USD 2,500,000 (100%)", "art_19")],
  difficulty="hard", trap="Risk Details and Art. 19 say USD 2.5m; Endorsement No. 1 amends both to USD 5m.")
F("claims.bordereaux", "Claims", "Loss bordereaux", "Quarterly, within 45 days, losses > USD 2.5m (100%)", ["within 45 days of each calendar quarter end"])

# ======================================================= K. other clauses
F("clause.special_termination", "Other clauses", "Special termination triggers",
  ["Rating below A- (S&P) or A- (AM Best) or withdrawn", "Surplus reduced > 25%", "Insolvency/liquidation/scheme", "Ceased underwriting / merger / acquisition", "War between domiciles"],
  ["financial strength rating is downgraded below A- by Standard & Poor's or A- by A.M. Best"], notes="7 days' notice; run-off basis default, cut-off at Reinsured's option.")
F("clause.commutation", "Other clauses", "Commutation", "Either party may request after 60 months from expiry; independent actuary if no agreement",
  ["At any time after 60 months from the expiry of this Contract"])
F("clause.offset", "Other clauses", "Offset", "Mutual offset permitted", ["shall have the right to offset any balance"])
F("clause.extended_expiration", "Other clauses", "Extended expiration", "Applies to hours-clause events in progress at expiry",
  ["the Reinsurers shall be liable as if the entire Loss Occurrence had occurred during the period of this Contract"])
F("clause.funding_of_reserves", "Other clauses", "Funding of reserves (unauthorised reinsurers)",
  "Clean irrevocable LoC for share of outstanding reserves (incl. IBNR and LAE) and UPR; US entity only",
  ["clean, irrevocable and unconditional letter of credit"], difficulty="medium")
F("clause.sanctions", "Other clauses", "Sanctions", "LMA3100", ["Sanction Limitation and Exclusion Clause (LMA3100)"])

# ======================================================= L. reinsurers / participation
def share_table(layer, post_endt3=False):
    lines, _ = SIGNED[layer]
    rows = {n: s for n, w, s in lines}
    if post_endt3 and layer in ENDT3_REPL:
        rows.pop("Castellan Reinsurance Ltd")
        for n, s in ENDT3_REPL[layer]:
            rows[n] = rows.get(n, D(0)) + s
    return {n: float(s) for n, s in rows.items()}

participation = {}
for k in (1, 2, 3, 4):
    lines, tot = SIGNED[k]
    participation[f"layer_{k}"] = {
        "written_total_pct": float(tot),
        "lines_at_inception": [{"reinsurer": REINSURERS[n]["full"], "written_pct_of_order": float(w),
                                "signed_pct_of_order": float(s), "share_of_100_pct": float((s * D("0.95")).quantize(D("0.000001")))}
                               for n, w, s in lines],
        "signed_lines_from_2026_08_15": {REINSURERS[n]["full"]: v for n, v in share_table(k, True).items()},
    }
F("participation.reinsurer_count", "Treaty participation", "Number of reinsurers",
  {"distinct_at_inception": 12, "distinct_from_2026_08_15": 12, "distinct_ever": 13, "lloyds_syndicates": 3,
   "per_layer_at_inception": {f"layer_{k}": len(WRITTEN[k]) for k in WRITTEN},
   "per_layer_from_2026_08_15": {"layer_1": 8, "layer_2": 9, "layer_3": 9, "layer_4": 8}},
  [("Total written lines Layer 1: 125.00% of order.", "security_details")], difficulty="hard",
  trap="Castellan replaced by Harrow Bay (scanned Endorsement No. 3); Northgate's L3 line rises to 25%.")
F("participation.signed_lines", "Treaty participation", "Signed lines by layer", participation,
  [("signed down by a factor of", "sched_b"), ("increasing its signed line from", "endt_3")],
  difficulty="hard", trap="Stamps show WRITTEN lines (L1 125%, L2 110%, L4 104%); signed lines only in Schedule B. L4 signed lines are 4dp with rounding on the leader.")
F("participation.slip_leaders", "Treaty participation", "Slip leaders", {"layers_1_2": "Lloyd's Syndicate 7314 (ANC)", "layers_3_4": "Northgate Reinsurance AG"},
  [("Layers 3 and 4: Northgate Reinsurance AG.", "subscription")])
F("participation.security_change", "Treaty participation", "Mid-term security change",
  {"departing": "Castellan Reinsurance Ltd", "reason": "AM Best downgrade A- to B++ on 2026-08-04", "effective": "2026-08-15 00:01 LST",
   "basis": "run-off", "replacement": "Harrow Bay Reinsurance Ltd (L1 10%, L2 10%, L3 7.5%) + Northgate L3 +5%", "premium_split": "226/365 Castellan; 139/365 replacements"},
  ["Special Termination of Castellan Reinsurance Ltd"], after="endt_3", difficulty="hard", trap="Scanned pages - no text layer; OCR required.")

# ======================================================= M. endorsements & documents
F("endorsements.list", "Endorsements", "Endorsements",
  [{"no": 1, "effective": "2026-01-01 (inception)", "agreed": "2026-01-14", "change": "NW hours 72->96; cash loss 2.5m->5m"},
   {"no": 2, "effective": "2026-06-01 00:01 LST", "agreed": "2026-05-22", "change": "Layer 1 restructure 12.5m xs 12.5m, agg 37.5m, premium"},
   {"no": 3, "effective": "2026-08-15 00:01 LST", "agreed": "2026-08-20", "change": "Castellan special termination; Harrow Bay / Northgate replacement (scanned)"}],
  [("ENDORSEMENT No. 1", "endt_1"), ("ENDORSEMENT No. 2", "endt_2")])
F("precedence", "Legal", "Order of precedence", "Endorsements (as stated) > Risk Details > Wording",
  ["Endorsements agreed after inception shall prevail over both the Risk Details"], difficulty="medium")

# ======================================================= distractors
DISTRACTORS = [
    dict(text="Expiring 2025 Layer 1 USD 12,500,000 xs USD 10,000,000 (Information section)", why="Prior-year structure, not 2026 terms"),
    dict(text="Modelled GoM NW 1-in-100 USD 142,000,000", why="Exposure information, not a limit"),
    dict(text="Pelican Ridge line USD 73,500,000", why="Original risk exposure, not a limit"),
    dict(text="Written lines on stamps (e.g. Syndicate 7314 25.00% on Layer 1)", why="Signed lines differ (20.0000%)"),
    dict(text="Schedule A / Schedule B 'as at inception'", why="Not updated for Endorsements 2 and 3"),
    dict(text="Wording Art. 9 Named Windstorm 72 hours / Art. 19 Cash Loss USD 2,500,000", why="Amended by Endorsement No. 1"),
    dict(text="Wording Art. 8.2 'pro rata as to the unexpired period'", why="Risk Details prevail (Art. 38.2)"),
    dict(text="Loss history table 'Recovered from programme'", why="Historical, prior programmes"),
]

# ======================================================= verify
missing = [(f["field_id"], e["quote"]) for f in FIELDS for e in f["evidence"] if e["page"] is None]
if missing:
    for m in missing:
        print("MISSING:", m)
    raise SystemExit(1)
print(f"{len(FIELDS)} fields, {sum(len(f['evidence']) for f in FIELDS)} evidence quotes - all located")
json.dump(dict(fields=FIELDS, distractors=DISTRACTORS), open("_fields.json", "w"), indent=1, default=str)
