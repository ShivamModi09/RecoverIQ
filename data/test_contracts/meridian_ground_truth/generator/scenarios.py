"""Three loss scenarios with expected recoveries computed strictly from the contract terms (incl. endorsements).
Applied in date order: Scenario 1 (March) erodes AAD/limits used by Scenario 2 (September)."""
from decimal import Decimal as D
from gt import *

ORDER = D("0.95")

def layer_terms(layer, date):
    Lr = LAYERS[layer]
    lim, ret, prem = D(Lr["limit"]), D(Lr["retention"]), D(Lr["deposit"])
    if layer == 1 and date >= "2026-06-01":
        lim, ret, prem = D(ENDT2["limit"]), D(ENDT2["retention"]), D(ENDT2["deposit"])
    return lim, ret, prem

def shares(layer, date):
    lines, _ = SIGNED[layer]
    d = {n: s for n, w, s in lines}
    if date >= "2026-08-15" and layer in ENDT3_REPL:
        d.pop("Castellan Reinsurance Ltd")
        for n, s in ENDT3_REPL[layer]:
            d[n] = d.get(n, D(0)) + s
    return d

def run():
    state = dict(aad_left=D(5_000_000), paid={1: D(0), 2: D(0), 3: D(0), 4: D(0)},
                 reinst_left={1: D(25_000_000), 2: D(25_000_000), 3: D(50_000_000), 4: D(75_000_000)},
                 gom_left={3: D(50_000_000), 4: D(75_000_000)})
    out = []

    # ---------------- Scenario 1: North Sea collision, 3 March 2026
    s1 = dict(id="S1", name="MV Nordic Tern collision and total loss, North Sea", date="2026-03-03",
              facts=["Hull & Machinery total loss: agreed value GBP 21,000,000 (Reinsured 100% line), paid 15 April 2026 at the Reinsured's book rate of 1.2700 USD/GBP",
                     "Collision liability (4/4ths running down clause) paid: USD 4,200,000",
                     "External loss adjustment expenses (average adjusters, lawyers): USD 350,000",
                     "Reinsured's internal claims staff time allocated: USD 120,000"],
              uln_build=[("H&M total loss GBP 21,000,000 x 1.2700", D("26670000")), ("Collision liability", D("4200000")),
                         ("External LAE (included within ULN, Art. 10.2)", D("350000")),
                         ("Internal staff costs - EXCLUDED (Art. 10.1)", D("0"))])
    # Scenario 2: Hurricane Delphine
    s2 = dict(id="S2", name="Hurricane Delphine, Gulf of Mexico", date="2026-09-14",
              facts=["First recorded individual loss 14 Sep 2026 06:00 CDT; last individual loss 17 Sep 2026 14:00 CDT (80 hours)",
                     "Upstream Energy gross loss to Reinsured's line before quota share: USD 92,000,000 (30% QS-UE-2026 inures)",
                     "Hull & Machinery (supply vessels, drillship): USD 18,000,000",
                     "Cargo: one risk USD 6,000,000 (RXL-CS-2026 7.5m xs 2.5m inures -> recovers USD 3,500,000); other cargo risks USD 3,000,000 in total, each below USD 2,500,000",
                     "External LAE: USD 1,600,000",
                     "Gulf of Mexico ILW (ILW-GOM-2026) paid the Reinsured USD 10,000,000 - disregarded"],
              uln_build=[("Upstream Energy 92,000,000 less 30% inuring QS", D("64400000")), ("Hull & Machinery", D("18000000")),
                         ("Cargo 9,000,000 less RXL recovery 3,500,000", D("5500000")), ("External LAE", D("1600000")),
                         ("ILW recovery - DISREGARDED, not deducted (Schedule C)", D("0"))])
    s3 = dict(id="S3", name="Ransomware attack on Rotterdam terminal operator - reefer cargo spoilage", date="2026-10-20",
              facts=["Ransomware deployed against terminal operator's systems disabled reefer monitoring; cargo spoilage across 40 Original Policies",
                     "Original cargo policies contained a cyber write-back", "ULN as presented: USD 14,000,000"],
              uln_build=[("Cargo spoilage (presented)", D("14000000"))], excluded="Exclusion 5.4 (CL380) applies irrespective of original write-back - recovery nil")

    for sc in (s1, s2, s3):
        uln = sum(v for _, v in sc["uln_build"])
        res = dict(id=sc["id"], name=sc["name"], loss_occurrence_date=sc["date"], facts=sc["facts"],
                   uln_build_up=[{"item": a, "usd": float(b)} for a, b in sc["uln_build"]], uln_100=float(uln), layers=[], notes=[])
        if sc.get("excluded"):
            res["notes"].append(sc["excluded"])
            res["notes"].append("Naive calculation ignoring the exclusion would give Layer 1 USD 1,500,000 (100%) - this is a false recovery.")
            res.update(total_recoverable_100=0.0, total_recoverable_order_95=0.0, reinstatement_premium_due_95=0.0, net_recovery_95=0.0)
            out.append(res); continue
        tot = D(0); rp_tot = D(0)
        for k in (1, 2, 3, 4):
            lim, ret, prem = layer_terms(k, sc["date"])
            layer_loss = min(max(uln - ret, D(0)), lim)
            note = []
            if k == 1 and layer_loss > 0:
                aad_used = min(state["aad_left"], layer_loss)
                state["aad_left"] -= aad_used
                if aad_used: note.append(f"AAD absorbs {usd(aad_used)}")
                layer_loss -= aad_used
            if k == 1:
                cap = D(45_000_000) if sc["date"] < "2026-06-01" else D(ENDT2["agg_limit"])
                layer_loss = min(layer_loss, cap - state["paid"][1])
            gom = sc["id"] == "S2" and k in (3, 4)
            if gom:
                layer_loss = min(layer_loss, state["gom_left"][k]); state["gom_left"][k] -= layer_loss
            state["paid"][k] += layer_loss
            if gom:
                reinst_amt = D(0)
                if layer_loss: note.append("GoM Named Windstorm - no reinstatement (Risk Details LIMIT)")
            else:
                reinst_amt = min(layer_loss, state["reinst_left"][k]); state["reinst_left"][k] -= reinst_amt
            rp100 = (reinst_amt / lim * prem).quantize(D("0.01")) if reinst_amt else D(0)
            rec95 = layer_loss * ORDER; rp95 = rp100 * ORDER
            tot += layer_loss; rp_tot += rp95
            terms = f"{usd(lim)} xs {usd(ret)}"
            per_re = {REINSURERS[n]["full"]: float((rec95 * s / 100).quantize(D("0.01"))) for n, s in shares(k, sc["date"]).items()} if layer_loss else {}
            res["layers"].append(dict(layer=k, terms_applied=terms, recoverable_100=float(layer_loss), recoverable_order_95=float(rec95),
                                      amount_reinstated_100=float(reinst_amt), reinstatement_premium_100=float(rp100),
                                      reinstatement_premium_due_95=float(rp95), notes=note, recoverable_by_reinsurer=per_re))
        res.update(total_recoverable_100=float(tot), total_recoverable_order_95=float(tot * ORDER),
                   reinstatement_premium_due_95=float(rp_tot), net_recovery_95=float(tot * ORDER - rp_tot))
        if sc["id"] == "S1":
            res["notes"] += ["Loss Occurrence commenced before 1 June 2026: Layer 1 at USD 15m xs USD 10m (pre-Endorsement No. 2).",
                             "Castellan Reinsurance Ltd participates (before 15 Aug 2026).",
                             "Mandatory notification: total loss of vessel with insured value > USD 25m (Art. 17.1).",
                             "Claims Agreement Parties: ULN > USD 10m, so Syndicate 7314 and Northgate jointly.",
                             "Cash loss applies: claim exceeds USD 5,000,000 (Endorsement No. 1), payable within 14 days."]
        if sc["id"] == "S2":
            res["notes"] += ["80-hour event is ONE Loss Occurrence under the 96-hour Named Windstorm clause (Endorsement No. 1); under the unamended 72-hour wording it would split into two Loss Occurrences, each with its own retention.",
                             "Layer 1 at USD 12.5m xs USD 12.5m (Endorsement No. 2); AAD already exhausted by S1.",
                             "Layer 2 reinstatement limited to remaining USD 18,780,000 (USD 6,220,000 already reinstated after S1).",
                             "Security after 15 Aug 2026: Harrow Bay replaces Castellan; Northgate 25% on Layer 3.",
                             "Layer 3 GoM Named Windstorm aggregate remaining after S2: USD 10,500,000."]
        out.append(res)
    return out, state

if __name__ == "__main__":
    import json
    o, st = run()
    for r in o:
        print(r["id"], r["uln_100"], r["total_recoverable_100"], r["total_recoverable_order_95"], r["reinstatement_premium_due_95"])
        for l in r["layers"]:
            print("   ", l["layer"], l["terms_applied"], l["recoverable_100"], l["amount_reinstated_100"], l["reinstatement_premium_100"], l["notes"])
