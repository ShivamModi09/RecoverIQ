"""Ground truth for the synthetic Marine & Energy XL contract.
Everything rendered in the PDF is derived from these values, so the answer key and the
document cannot drift apart. ALL PARTIES ARE FICTITIOUS."""
from decimal import Decimal as D, ROUND_HALF_UP

UMR = "B0917ME2604512"
TITLE = "Marine and Energy Excess of Loss Reinsurance"
PROGRAMME = "Whole Account Marine & Energy Excess of Loss Programme 2026 (Layers 1 to 4)"
BROKER = "Halyard Re Brokers Limited"
BROKER_ADDR = "41 Leadenhall Street, London EC3A 2BE, United Kingdom"
BROKER_NO = "0917"
REINSURED = [
    "Meridian Marine & Energy Insurance Company, Houston, Texas, United States of America",
    "Meridian Marine & Energy Insurance (UK) Limited, London, United Kingdom",
]
REINSURED_SHORT = "Meridian Marine & Energy Insurance Company and Meridian Marine & Energy Insurance (UK) Limited"
PERIOD_FROM = "1 January 2026"
PERIOD_TO = "31 December 2026"
BASIS = "Losses Occurring During"
ORDER_PCT = D("95")          # Reinsurers' order hereon: 95% of 100%
GNPI_EST = 420_000_000
BROKERAGE_PCT = D("10")
CONTRACT_DATE = "19 January 2026"

def usd(n):
    n = D(str(n))
    q = n.quantize(D("1"))
    if q == n:
        return "USD " + f"{int(q):,}"
    return "USD " + f"{n:,.2f}"

# ---------------------------------------------------------------- layers (as at inception)
LAYERS = {
    1: dict(limit=15_000_000, retention=10_000_000, reinst=2, reinst_pct=100,
            rate=D("1.85"), aad=5_000_000, lead="Syndicate 7314 ANC"),
    2: dict(limit=25_000_000, retention=25_000_000, reinst=1, reinst_pct=100,
            rate=D("1.05"), aad=None, lead="Syndicate 7314 ANC"),
    3: dict(limit=50_000_000, retention=50_000_000, reinst=1, reinst_pct=100,
            rate=D("0.88"), aad=None, lead="Northgate Reinsurance AG"),
    4: dict(limit=75_000_000, retention=100_000_000, reinst=1, reinst_pct=100,
            rate=D("0.71"), aad=None, lead="Northgate Reinsurance AG"),
}
for k, L in LAYERS.items():
    L["deposit"] = int(D(GNPI_EST) * L["rate"] / 100)
    L["minimum"] = int((D(L["deposit"]) * D("0.85")).quantize(D("1"), ROUND_HALF_UP))
    L["agg_limit"] = L["limit"] * (1 + L["reinst"])
MIN_PREM_PCT = 85

# Endorsement 2 – Layer 1 restructure from 1 June 2026 (losses occurring on or after)
ENDT2 = dict(eff="1 June 2026", agreed="22 May 2026", limit=12_500_000, retention=12_500_000,
             agg_limit=37_500_000, rate_after=D("1.62"))
# deposit = 1.85% on 5/12 of GNPI + 1.62% on 7/12 of GNPI
_pre = D(GNPI_EST) * 5 / 12 * D("1.85") / 100
_post = D(GNPI_EST) * 7 / 12 * D("1.62") / 100
ENDT2["deposit"] = int((_pre + _post).quantize(D("1")))
ENDT2["minimum"] = int((D(ENDT2["deposit"]) * D("0.85")).quantize(D("1"), ROUND_HALF_UP))
ENDT2["return_prem"] = LAYERS[1]["deposit"] - ENDT2["deposit"]

# Endorsement 1 – from inception
ENDT1 = dict(eff="1 January 2026", agreed="14 January 2026", nw_hours_old=72, nw_hours_new=96,
             cash_loss_old=2_500_000, cash_loss_new=5_000_000)

# Endorsement 3 – security change (scanned)
ENDT3 = dict(eff="15 August 2026", agreed="20 August 2026", downgrade_date="4 August 2026",
             departing="Castellan Reinsurance Ltd", replacement="Harrow Bay Reinsurance Ltd")

# Hours clause (wording, before endorsement 1)
HOURS = [
    ("Named Windstorm", "hurricane, typhoon, cyclone, tropical storm or other named windstorm", 72),
    ("Earthquake", "earthquake, seaquake, tsunami and/or volcanic eruption", 168),
    ("Riot", "riot, riot attending a strike, civil commotion, vandalism and malicious damage", 72),
    ("Flood", "flood (whether caused by river, lake or other inland water)", 168),
    ("Freeze", "freeze, ice, snow and/or ice floe", 168),
    ("Other", "any other catastrophic event not specified above", 72),
]

# ---------------------------------------------------------------- reinsurers (fictitious)
REINSURERS = {
    "Syndicate 7314 ANC": dict(full="Lloyd's Syndicate 7314 (ANC) - Anchorage Marine Syndicate", ref="ANC26XL0117", country="UK", fet=False, rating="A+ (S&P, Lloyd's)"),
    "Syndicate 6602 BWR": dict(full="Lloyd's Syndicate 6602 (BWR) - Brightwater Specialty Syndicate", ref="BWR/MX/26/0331", country="UK", fet=False, rating="A+ (S&P, Lloyd's)"),
    "Syndicate 5188 CRV": dict(full="Lloyd's Syndicate 5188 (CRV) - Corvane Marine Syndicate", ref="CRV-RX-26-4471", country="UK", fet=False, rating="A+ (S&P, Lloyd's)"),
    "Northgate Reinsurance AG": dict(full="Northgate Reinsurance AG, Zurich, Switzerland", ref="NRAG/MAR/2026/8812", country="Switzerland", fet=False, rating="AA- (S&P)"),
    "Haldane Re SE": dict(full="Haldane Re SE, Luxembourg", ref="HRSE-26-MEXL-019", country="Luxembourg", fet=False, rating="A+ (S&P)"),
    "Pelagic Re Ltd": dict(full="Pelagic Re Ltd, Hamilton, Bermuda", ref="PEL26/0942", country="Bermuda", fet=True, rating="A (AM Best)"),
    "Castellan Reinsurance Ltd": dict(full="Castellan Reinsurance Ltd, Hamilton, Bermuda", ref="CRL-MX-2026-07", country="Bermuda", fet=True, rating="A- (AM Best) at inception"),
    "Ostara Ruckversicherungs-AG": dict(full="Ostara Ruckversicherungs-AG, Cologne, Germany", ref="OST-T-26/55102", country="Germany", fet=False, rating="AA- (S&P)"),
    "Tidewater Mutual Reinsurance Company": dict(full="Tidewater Mutual Reinsurance Company, Hartford, Connecticut, USA", ref="TMR-2026-MX-118", country="USA", fet=False, rating="A (AM Best)"),
    "Fjordline Re ASA": dict(full="Fjordline Re ASA, Oslo, Norway", ref="FJR/26/XL/0078", country="Norway", fet=False, rating="A (S&P)"),
    "Kestrel Re Asia Pte Ltd": dict(full="Kestrel Re Asia Pte Ltd, Singapore", ref="KRA-SG-26-3310", country="Singapore", fet=True, rating="A- (S&P)"),
    "Saffron Global Re (IFSC Branch)": dict(full="Saffron Global Re Limited - IFSC Branch, GIFT City, Gujarat, India", ref="SGR/IFSC/26/MX/014", country="India", fet=True, rating="A- (AM Best)"),
    "Harrow Bay Reinsurance Ltd": dict(full="Harrow Bay Reinsurance Ltd, Dublin, Ireland", ref="HBR-26-ENDT-0045", country="Ireland", fet=False, rating="A (S&P)"),
}

# Written lines per layer (percent of the 95% order)
WRITTEN = {
    1: [("Syndicate 7314 ANC", "25.00"), ("Northgate Reinsurance AG", "20.00"), ("Syndicate 6602 BWR", "18.75"),
        ("Pelagic Re Ltd", "15.00"), ("Castellan Reinsurance Ltd", "12.50"), ("Ostara Ruckversicherungs-AG", "12.50"),
        ("Tidewater Mutual Reinsurance Company", "11.25"), ("Fjordline Re ASA", "10.00")],
    2: [("Syndicate 7314 ANC", "22.00"), ("Northgate Reinsurance AG", "16.50"), ("Syndicate 6602 BWR", "13.75"),
        ("Haldane Re SE", "11.00"), ("Castellan Reinsurance Ltd", "11.00"), ("Pelagic Re Ltd", "11.00"),
        ("Fjordline Re ASA", "11.00"), ("Kestrel Re Asia Pte Ltd", "8.25"), ("Saffron Global Re (IFSC Branch)", "5.50")],
    3: [("Northgate Reinsurance AG", "20.00"), ("Syndicate 5188 CRV", "15.00"), ("Haldane Re SE", "12.50"),
        ("Castellan Reinsurance Ltd", "12.50"), ("Ostara Ruckversicherungs-AG", "10.00"),
        ("Tidewater Mutual Reinsurance Company", "10.00"), ("Kestrel Re Asia Pte Ltd", "7.50"),
        ("Syndicate 7314 ANC", "7.50"), ("Saffron Global Re (IFSC Branch)", "5.00")],
    4: [("Northgate Reinsurance AG", "22.50"), ("Syndicate 5188 CRV", "17.50"), ("Haldane Re SE", "15.00"),
        ("Pelagic Re Ltd", "12.50"), ("Ostara Ruckversicherungs-AG", "10.00"), ("Syndicate 6602 BWR", "10.00"),
        ("Kestrel Re Asia Pte Ltd", "9.00"), ("Saffron Global Re (IFSC Branch)", "7.50")],
}

def signed_lines(layer):
    w = [(n, D(p)) for n, p in WRITTEN[layer]]
    tot = sum(p for _, p in w)
    if tot == 100:
        return [(n, p, p) for n, p in w], tot
    s = [(n, p, (p * 100 / tot).quantize(D("0.0001"), ROUND_HALF_UP)) for n, p in w]
    diff = D(100) - sum(x[2] for x in s)
    n0, p0, s0 = s[0]
    s[0] = (n0, p0, s0 + diff)  # balancing adjustment on the leader
    return s, tot

SIGNED = {k: signed_lines(k) for k in WRITTEN}

# Endorsement 3 replacement shares (of 95% order), losses occurring on/after 15 Aug 2026
ENDT3_REPL = {
    1: [("Harrow Bay Reinsurance Ltd", D("10.0000"))],
    2: [("Harrow Bay Reinsurance Ltd", D("10.0000"))],
    3: [("Northgate Reinsurance AG", D("5.0000")), ("Harrow Bay Reinsurance Ltd", D("7.5000"))],
}

INURING = [
    ("Upstream Energy Quota Share Treaty", "QS-UE-2026", "30% quota share of the Reinsured's Upstream Energy account", True),
    ("Cargo & Specie Risk Excess of Loss Treaty", "RXL-CS-2026", "USD 7,500,000 excess of USD 2,500,000 each and every risk", True),
    ("Facultative reinsurances", "various", "all facultative reinsurances, whether proportional or non-proportional", True),
    ("Marine Whole Account Aggregate Stop Loss", "ASL-MW-2026", "disregarded - does not inure", False),
    ("Gulf of Mexico Industry Loss Warranty", "ILW-GOM-2026", "disregarded - does not inure", False),
]
QS_UE_PCT = 30
