"""Builds the main contract PDF (with placeholder pages for scanned inserts)."""
import json, math, random
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table,
                                TableStyle, PageBreak, Flowable, KeepTogether, CondPageBreak)
from reportlab.pdfgen import canvas as rl_canvas
from gt import *
from wording import ARTICLES

W, H = A4
DOC_TAG = "Synthetic test document - all parties, figures and references are fictitious - EXL RecoverIQ test case 01"

# ------------------------------------------------------------------ styles
def S(name, **kw):
    base = dict(fontName="Helvetica", fontSize=9, leading=11.6, spaceAfter=3)
    base.update(kw)
    return ParagraphStyle(name, **base)

sl = S("sl")                                                    # slip body
slb = S("slb", fontName="Helvetica-Bold")
slh = S("slh", fontName="Helvetica-Bold", fontSize=12, leading=15, spaceBefore=4, spaceAfter=8)
slsmall = S("slsmall", fontSize=7.5, leading=9.4)
wd = S("wd", fontName="Times-Roman", fontSize=11, leading=14.6, alignment=TA_JUSTIFY, spaceAfter=6)
wdh = S("wdh", fontName="Times-Bold", fontSize=11, leading=14.6, spaceBefore=10, spaceAfter=5)
wdtitle = S("wdtitle", fontName="Times-Bold", fontSize=14, leading=18, alignment=TA_CENTER, spaceAfter=6)
wdc = S("wdc", fontName="Times-Roman", fontSize=10.5, leading=13.6, alignment=TA_CENTER)
tcell = S("tcell", fontSize=8.3, leading=10.2, spaceAfter=0)
tcellb = S("tcellb", fontName="Helvetica-Bold", fontSize=8.3, leading=10.2, spaceAfter=0)
tcellr = S("tcellr", fontSize=8.3, leading=10.2, spaceAfter=0, alignment=TA_RIGHT)

def esc(t):
    return t.replace("&", "&amp;").replace("&amp;amp;", "&amp;")

def P(t, st=sl):
    return Paragraph(esc(t), st)

# ------------------------------------------------------------------ canvas with header/footer
PAGEMAP = {}      # key -> page number (for placeholders and anchors)

class NumberedCanvas(rl_canvas.Canvas):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._saved = []
        self._section = ""
        self._skiphf = False
        self._cover = False
        self._sec_start = ""
        self._sec_top = None

    def showPage(self):
        sec = self._sec_top or self._sec_start or self._section
        self._saved.append(dict(section=sec, skip=self._skiphf, cover=self._cover,
                                state=dict(self.__dict__)))
        self._skiphf = False
        self._cover = False
        self._sec_start = self._section
        self._sec_top = None
        self._startPage()

    def save(self):
        total = len(self._saved)
        for i, st in enumerate(self._saved):
            self.__dict__.update(st["state"])
            if not st["skip"] and not st["cover"]:
                self.draw_hf(i + 1, total, st["section"])
            super().showPage()
        super().save()

    def draw_hf(self, n, total, section):
        self.saveState()
        self.setFont("Helvetica", 7.5)
        self.setFillColor(colors.HexColor("#333333"))
        self.drawString(20 * mm, H - 12 * mm, f"UMR: {UMR}")
        self.drawCentredString(W / 2, H - 12 * mm, "Meridian Marine & Energy - Marine & Energy XL 2026")
        self.drawRightString(W - 20 * mm, H - 12 * mm, section)
        self.setStrokeColor(colors.HexColor("#777777"))
        self.setLineWidth(0.4)
        self.line(20 * mm, H - 13.5 * mm, W - 20 * mm, H - 13.5 * mm)
        self.line(20 * mm, 15 * mm, W - 20 * mm, 15 * mm)
        self.drawString(20 * mm, 11 * mm, "Halyard Re Brokers Limited - Contract Document")
        self.drawRightString(W - 20 * mm, 11 * mm, f"Page {n} of {total}")
        self.setFont("Helvetica", 5.5)
        self.setFillColor(colors.HexColor("#9a9a9a"))
        self.drawCentredString(W / 2, 7 * mm, DOC_TAG)
        self.restoreState()


class Section(Flowable):
    def __init__(self, name, anchor=None):
        super().__init__(); self.name = name; self.anchor = anchor
    def wrap(self, *a): return (0, 0)
    def draw(self):
        self.canv._section = self.name
        if self.anchor:
            PAGEMAP[self.anchor] = self.canv.getPageNumber()


class Placeholder(Flowable):
    """Marks the current page as a scanned insert (no header/footer)."""
    def __init__(self, key):
        super().__init__(); self.key = key
    def wrap(self, *a): return (0, 0)
    def draw(self):
        self.canv._skiphf = True
        PAGEMAP[self.key] = self.canv.getPageNumber()


class CoverMark(Flowable):
    def wrap(self, *a): return (0, 0)
    def draw(self): self.canv._cover = True


class Squiggle(Flowable):
    """Fake handwritten initials/signature."""
    def __init__(self, w=40 * mm, h=9 * mm, seed=1, color="#1a2a6c"):
        super().__init__(); self.w, self.h, self.seed, self.color = w, h, seed, color
    def wrap(self, *a): return (self.w, self.h)
    def draw(self):
        c = self.canv; r = random.Random(self.seed)
        c.setStrokeColor(colors.HexColor(self.color)); c.setLineWidth(0.9)
        p = c.beginPath(); x, y = 2, self.h * 0.4; p.moveTo(x, y)
        while x < self.w - 6:
            nx = x + r.uniform(4, 9)
            p.curveTo(x + r.uniform(0, 5), y + r.uniform(-6, 9), nx - r.uniform(0, 4), y + r.uniform(-8, 6),
                      nx, self.h * r.uniform(0.15, 0.75))
            x = nx
        c.drawPath(p, stroke=1, fill=0)


class Stamp(Flowable):
    """Written-line stamp as it appears on an MRC Security Details page."""
    def __init__(self, name, layer, line, date, seed):
        super().__init__()
        self.name, self.layer, self.line, self.date, self.seed = name, layer, line, date, seed
        self.w, self.h = 80 * mm, 30 * mm
    def wrap(self, *a): return (self.w, self.h)
    def draw(self):
        c = self.canv; info = REINSURERS[self.name]
        col = colors.HexColor(["#16365c", "#5a1d1d", "#1d4a2a", "#3b2a5a"][self.seed % 4])
        c.setStrokeColor(col); c.setFillColor(col); c.setLineWidth(1.1)
        c.rect(0, 0, self.w, self.h)
        c.setFont("Helvetica-Bold", 8)
        top = info["full"].split(" - ")[0] if "Syndicate" in self.name else info["full"].split(",")[0]
        c.drawString(3 * mm, self.h - 5 * mm, top[:46])
        c.setFont("Courier", 7.6)
        c.drawString(3 * mm, self.h - 9.5 * mm, f"Layer {self.layer}   Written line: {self.line}%")
        c.drawString(3 * mm, self.h - 13.5 * mm, f"Ref: {info['ref']}")
        c.drawString(3 * mm, self.h - 17.5 * mm, f"Date: {self.date}")
        c.drawString(3 * mm, self.h - 21.5 * mm, "Of order. Subject to signing.")
        c.setFont("Helvetica", 6)
        c.drawString(3 * mm, 2.2 * mm, "Authorised signatory")
        c.saveState(); c.translate(42 * mm, 1.5 * mm)
        Squiggle(34 * mm, 8 * mm, seed=self.seed * 7 + self.layer).drawOn(c, 0, 0)
        c.restoreState()


def tbl(rows, widths, header=True, zebra=False, font=8.3):
    data = []
    for i, r in enumerate(rows):
        st = tcellb if (header and i == 0) else tcell
        data.append([c if isinstance(c, Flowable) else Paragraph(esc(str(c)), st) for c in r])
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#555555")),
             ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
             ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9dde3")))
    t.setStyle(TableStyle(style))
    return t


def mrc(rows):
    """Two-column MRC table: (HEADING, [paragraph strings or flowables])"""
    data = []
    for head, body in rows:
        if isinstance(body, (str, Flowable)):
            body = [body]
        cell = [b if isinstance(b, Flowable) else P(b) for b in body]
        data.append([Paragraph(esc(head), slb), cell])
    t = Table(data, colWidths=[42 * mm, 128 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#bbbbbb")),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                           ("LEFTPADDING", (0, 0), (-1, -1), 2)]))
    return t

# ------------------------------------------------------------------ content builders
def cover():
    s = [CoverMark(), Spacer(1, 18 * mm)]
    s.append(Paragraph("HALYARD RE", S("lg", fontName="Helvetica-Bold", fontSize=26, leading=30,
                                         textColor=colors.HexColor("#16365c"))))
    s.append(Paragraph("Halyard Re Brokers Limited  |  41 Leadenhall Street, London EC3A 2BE  |  "
                       "Authorised and regulated by the Financial Conduct Authority (FRN 0917455 - fictitious)",
                       S("lg2", fontSize=7.5, textColor=colors.HexColor("#555555"))))
    s.append(Spacer(1, 30 * mm))
    big = S("big", fontName="Helvetica-Bold", fontSize=18, leading=23, alignment=TA_LEFT)
    s += [Paragraph("REINSURANCE CONTRACT", big), Spacer(1, 4 * mm),
          Paragraph("MARINE AND ENERGY EXCESS OF LOSS REINSURANCE", S("b2", fontName="Helvetica-Bold", fontSize=13, leading=17)),
          Paragraph("Whole Account Programme - Layers 1 to 4", S("b3", fontSize=11, leading=15)),
          Spacer(1, 12 * mm)]
    rows = [["Unique Market Reference", UMR],
            ["Reinsured", "Meridian Marine & Energy Insurance Company, Houston, Texas, USA\nand Meridian Marine & Energy Insurance (UK) Limited, London"],
            ["Period", "Losses occurring 1 January 2026 to 31 December 2026, both days inclusive, LST"],
            ["Placing Broker", "Halyard Re Brokers Limited (Broker No. 0917)"],
            ["Document status", "Contract document - consolidated copy issued 28 August 2026, "
                                "incorporating Endorsements No. 1 to No. 3 (Endorsement No. 3 appended as executed copy)"]]
    data = [[Paragraph(esc(a), slb), Paragraph(esc(b).replace("\n", "<br/>"), sl)] for a, b in rows]
    t = Table(data, colWidths=[45 * mm, 120 * mm])
    t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, colors.black), ("LINEBELOW", (0, -1), (-1, -1), 1, colors.black),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 5)]))
    s.append(t)
    s.append(Spacer(1, 40 * mm))
    s.append(Paragraph("This document is the contract document for the reinsurance described herein. It comprises the "
                       "Risk Details, Information, Security Details, Subscription Agreement, Fiscal and Regulatory, "
                       "Broker Remuneration and Deductions sections, the attached Wording, Schedules A to D and "
                       "Endorsements. CONFIDENTIAL.", slsmall))
    s.append(Spacer(1, 6 * mm))
    s.append(Paragraph(DOC_TAG, S("tag", fontSize=6.5, textColor=colors.HexColor("#999999"))))
    s.append(PageBreak())
    return s


def contents():
    s = [Section("Contents"), Paragraph("CONTENTS", slh)]
    items = ["Risk Details", "Information", "Security Details", "Subscription Agreement", "Fiscal and Regulatory",
             "Broker Remuneration and Deductions", "Wording - Marine and Energy Excess of Loss Reinsurance Contract"]
    for i, (t, _) in enumerate(ARTICLES, 1):
        items.append(f"      Article {i} - {t.title()}")
    items += ["Execution Page", "Schedule A - Layer Schedule", "Schedule B - Security and Signing Schedule",
              "Schedule C - Inuring and Disregarded Reinsurances", "Schedule D - Gulf of Mexico Area",
              "Schedule E - Clauses and Original Forms Referred To",
              "Endorsement No. 1", "Endorsement No. 2", "Endorsement No. 3 (executed copy)"]
    for it in items:
        s.append(Paragraph(esc(it).replace(" ", "&nbsp;", 6) if it.startswith(" ") else esc(it),
                           S("toc", fontSize=8.6, leading=11.2, spaceAfter=0)))
    s.append(PageBreak())
    return s


def layer_limit_table():
    rows = [["Layer", "Limit each and every Loss Occurrence (100%)", "Excess of (Retention) each and every Loss Occurrence", "Reinstatements", "Agreement Limit (100%)"]]
    for k, Lr in LAYERS.items():
        rows.append([f"Layer {k}", usd(Lr["limit"]), usd(Lr["retention"]),
                     f"{['Nil','One','Two'][Lr['reinst']]} at {Lr['reinst_pct']}%", usd(Lr["agg_limit"])])
    return tbl(rows, [14 * mm, 32 * mm, 34 * mm, 22 * mm, 25 * mm])


def premium_table():
    rows = [["Layer", "Adjustable Rate on GNPI", "Deposit Premium (100%)", "Minimum Premium (100%)"]]
    for k, Lr in LAYERS.items():
        rows.append([f"Layer {k}", f"{Lr['rate']}%", usd(Lr["deposit"]), usd(Lr["minimum"])])
    rows.append(["Total", "", usd(sum(l["deposit"] for l in LAYERS.values())), usd(sum(l["minimum"] for l in LAYERS.values()))])
    return tbl(rows, [16 * mm, 32 * mm, 38 * mm, 38 * mm])


def risk_details():
    s = [Section("Risk Details", "risk_details"), Paragraph("RISK DETAILS", slh)]
    rows = [
        ("UNIQUE MARKET REFERENCE:", UMR),
        ("TYPE:", ["Marine and Energy Excess of Loss Reinsurance.",
                   "Whole account protection written on a Losses Occurring During basis, in four Layers."]),
        ("REINSURED:", ["Meridian Marine & Energy Insurance Company, 2400 Post Oak Boulevard, Suite 1900, Houston, Texas 77056, "
                        "United States of America (NAIC Company Code 49217 - fictitious); and",
                        "Meridian Marine & Energy Insurance (UK) Limited, 12 Mincing Lane, London EC3R 7AT, United Kingdom;",
                        "for their own account and/or as they may have subsidiary, associated and/or affiliated companies, "
                        "jointly and severally."]),
        ("PERIOD:", ["Losses occurring during the period from 1 January 2026 to 31 December 2026, both days inclusive, "
                     "Local Standard Time at the place where the loss occurs."]),
        ("INTEREST:", ["To indemnify the Reinsured in respect of the Ultimate Net Loss arising from losses occurring during "
                       "the period hereon under all Original Policies classified by the Reinsured as Marine and/or Energy "
                       "business, comprising Hull and Machinery, Cargo and Specie, Upstream Energy, Builders' Risks, "
                       "Marine Liabilities and Yachts, all as more fully defined in the attached Wording."]),
        ("LIMIT:", [layer_limit_table(), Spacer(1, 3),
                    "The above Limits, Retentions and Agreement Limits apply to 100% of each Layer.",
                    "<b>Gulf of Mexico Named Windstorm:</b> In respect of Layers 3 and 4 only, the Reinsurers' liability for all "
                    "Loss Occurrences arising from Gulf of Mexico Named Windstorm shall be limited to one Limit in the annual "
                    "aggregate per Layer, being USD 50,000,000 in the aggregate under Layer 3 and USD 75,000,000 in the aggregate "
                    "under Layer 4, and no reinstatement shall apply thereto. Losses so arising shall erode the Agreement Limit "
                    "of the relevant Layer.",
                    "<b>Terrorism:</b> Reinsurers shall not be liable for more than one Limit in the annual aggregate per Layer "
                    "for terrorism losses, as provided in the Wording."]),
        ("RETENTION:", ["Layer 1: USD 10,000,000 each and every Loss Occurrence.",
                        "Layer 2: USD 25,000,000 each and every Loss Occurrence.",
                        "Layer 3: USD 50,000,000 each and every Loss Occurrence.",
                        "Layer 4: USD 100,000,000 each and every Loss Occurrence.",
                        "The Reinsured shall in addition retain net and unreinsured 5% of each Layer, the Reinsurers' "
                        "Order hereon being 95% of 100% of each Layer."]),
        ("ANNUAL AGGREGATE DEDUCTIBLE:", ["Layer 1 only: USD 5,000,000 in the annual aggregate, in accordance with the "
                                          "Annual Aggregate Deductible Article of the Wording. Layers 2, 3 and 4: Nil."]),
        ("REINSTATEMENT:", ["Layer 1: two full reinstatements at 100% additional premium.",
                            "Layers 2, 3 and 4: one full reinstatement at 100% additional premium.",
                            "Reinstatement premium shall be calculated at 100% of the Reinsurers' premium for the relevant "
                            "Layer, pro rata as to the fraction of the Limit reinstated only, irrespective of the unexpired "
                            "period of this Contract.",
                            "Gulf of Mexico Named Windstorm losses under Layers 3 and 4 are not reinstated (see Limit above)."]),
        ("TERRITORIAL LIMITS:", "Worldwide, subject to the Territorial Scope Article and the Exclusions of the Wording."),
        ("CONDITIONS:", ["Marine and Energy Excess of Loss Reinsurance Contract Wording as attached, including but not limited to:",
                         "Loss Occurrence (hours) Article 9; Ultimate Net Loss Article 10 (Loss Adjustment Expenses included "
                         "within the Limit); Extra Contractual Obligations and Loss in Excess of Policy Limits at 90%; "
                         "Inuring Reinsurance per Schedule C; Currency USD with rate of exchange per Article 16; "
                         "Cash Loss USD 2,500,000 (100%); Special Termination; Commutation after 60 months; Offset; "
                         "Sanction Limitation and Exclusion Clause LMA3100; Institute Cyber Attack Exclusion Clause CL380; "
                         "Institute Radioactive Contamination, Chemical, Biological, Bio-chemical and Electromagnetic Weapons "
                         "Exclusion Clause CL370; Several Liability Notice LSW1001 (Reinsurance); Premium Payment Article; "
                         "Claims Control and Co-operation in respect of losses estimated to exceed USD 10,000,000.",
                         "Quarterly bordereaux of paid and outstanding losses in excess of USD 2,500,000 (100%) to be provided "
                         "within 45 days of each calendar quarter end."]),
        ("EXPRESS WARRANTIES:", "None."),
        ("CONDITIONS PRECEDENT:", "None."),
        ("CHOICE OF LAW AND JURISDICTION:", ["This Contract shall be governed by the laws of England and Wales. Disputes "
                                            "shall be referred to arbitration in London in accordance with the Arbitration "
                                            "Article. Service of Suit Article applies to Meridian Marine & Energy Insurance "
                                            "Company only, for the purpose of enforcing an arbitration award."]),
        ("PREMIUM:", [f"Adjustable at the rates below applied to the Reinsured's Gross Net Premium Income (GNPI) for the period "
                      f"of this Contract, estimated at {usd(GNPI_EST)}, subject to the Minimum Premium.", premium_table(),
                      Spacer(1, 3), "Minimum Premium for each Layer is 85% of the Deposit Premium for that Layer. "
                      "Premium to be adjusted within 90 days of expiry."]),
        ("PREMIUM PAYMENT TERMS:", ["Deposit Premium payable in four equal quarterly instalments in advance on 1 January, "
                                    "1 April, 1 July and 1 October 2026. Settlement Due Date: 60 days after each instalment "
                                    "date. Premium Payment Article of the Wording applies.",
                                    "Adjustment premium (if any) payable within 30 days of agreement of the GNPI statement."]),
        ("TAXES PAYABLE BY REINSURED AND ADMINISTERED BY REINSURERS:", "None."),
        ("RECORDING, TRANSMITTING AND STORING INFORMATION:", [
            "Where the Intermediary maintains risk and claim data, information or documents, the Intermediary may hold such "
            "data, information or documents electronically. The Reinsurers agree that a copy of such data held electronically "
            "constitutes an original document for all purposes of this Contract."]),
        ("REINSURER CONTRACT DOCUMENTATION:", [
            "This document details the contract terms entered into by the Reinsurers and constitutes the contract document. "
            "The attached Wording and Schedules form part of this contract document. Any further documentation changing this "
            "contract, agreed in accordance with the contract change provisions set out in the Subscription Agreement, shall "
            "form the evidence of such change."]),
    ]
    s.append(mrc(rows))
    s.append(PageBreak())
    return s


def information():
    s = [Section("Information", "information"), Paragraph("INFORMATION", slh)]
    s.append(P("The following information was presented to Reinsurers at the time of placement. It is provided for "
               "underwriting purposes only and does not form part of the terms of cover. Figures are 100% and in USD unless "
               "otherwise stated."))
    s.append(Paragraph("1. The Reinsured", slb))
    s.append(P("Meridian Marine & Energy is a specialist marine and energy carrier writing business from offices in Houston, "
               "London, Singapore and Oslo. The UK entity writes London market business on an open market and delegated "
               "authority basis; the US entity writes Gulf of Mexico upstream energy, US-domiciled hull and cargo business. "
               "The Reinsured has protected its whole account on an excess of loss basis since 2014."))
    s.append(Paragraph("2. Estimated GNPI 2026 by class", slb))
    gn = [["Class", "Estimated GNPI 2026", "Share"],
          ["Hull and Machinery", "USD 118,000,000", "28.1%"], ["Cargo and Specie", "USD 74,000,000", "17.6%"],
          ["Upstream Energy (net of 30% inuring quota share)", "USD 162,000,000", "38.6%"],
          ["Builders' Risks", "USD 21,000,000", "5.0%"], ["Marine Liabilities", "USD 33,000,000", "7.9%"],
          ["Yachts", "USD 12,000,000", "2.9%"], ["Total", "USD 420,000,000", "100.0%"]]
    s.append(tbl(gn, [80 * mm, 45 * mm, 25 * mm]))
    s.append(Spacer(1, 6))
    s.append(Paragraph("3. Exposure information", slb))
    for t in ["Largest single Upstream Energy risk: Pelican Ridge tension-leg platform, Green Canyon, Gulf of Mexico; total "
              "insured value USD 2,100,000,000; Reinsured's line 3.5% (USD 73,500,000).",
              "Largest Hull and Machinery risk: ultra-deepwater drillship, agreed value USD 610,000,000; Reinsured's line 6.0% "
              "(USD 36,600,000).",
              "Aggregate Gulf of Mexico upstream energy total insured value: USD 18,400,000,000; Reinsured's share "
              "USD 412,000,000.",
              "Modelled Gulf of Mexico Named Windstorm loss to the Reinsured (gross of inuring reinsurance): 1-in-100 year "
              "USD 142,000,000; 1-in-250 year USD 198,000,000. Modelled North Sea windstorm 1-in-100 year USD 38,000,000.",
              "Cargo accumulation: largest port accumulation Rotterdam USD 96,000,000; Houston Ship Channel USD 81,000,000."]:
        s.append(P("- " + t))
    s.append(Paragraph("4. Programme structure history", slb))
    s.append(P("Expiring 2025 programme: USD 140,000,000 excess of USD 10,000,000 in four layers (Layer 1 USD 12,500,000 xs "
               "USD 10,000,000 with no aggregate deductible). For 2026 the programme top has been extended to USD 175,000,000 "
               "and an Annual Aggregate Deductible of USD 5,000,000 introduced on Layer 1."))
    s.append(Paragraph("5. Loss history - Ultimate Net Loss to programme (as at 30 September 2025)", slb))
    lh = [["Year", "Event", "Class", "Ultimate Net Loss", "Recovered from programme"],
          ["2021", "Hurricane Ida (Gulf of Mexico)", "Upstream Energy / Cargo", "USD 61,300,000", "USD 51,300,000"],
          ["2022", "Hurricane Ian (Florida)", "Cargo / Yachts", "USD 14,800,000", "USD 4,800,000"],
          ["2023", "Bulk carrier grounding, Malacca Strait", "Hull and Machinery", "USD 12,600,000", "USD 2,600,000"],
          ["2024", "Container vessel bridge allision, Baltimore", "Hull / Cargo / Liabilities", "USD 27,900,000", "USD 17,900,000"],
          ["2024", "Hurricane Francine (Gulf of Mexico)", "Upstream Energy", "USD 33,400,000", "USD 23,400,000"],
          ["2025", "FPSO fire, offshore West Africa", "Upstream Energy", "USD 46,200,000", "USD 36,200,000"]]
    s.append(tbl(lh, [12 * mm, 52 * mm, 38 * mm, 32 * mm, 34 * mm]))
    s.append(Spacer(1, 4))
    s.append(P("Losses shown net of inuring reinsurance and before application of the programme. No loss has been "
               "commuted. Information on 2025 losses is preliminary.", slsmall))
    s.append(PageBreak())
    return s


STAMP_DATES = {1: "12 Dec 2025", 2: "12 Dec 2025", 3: "15 Dec 2025", 4: "16 Dec 2025"}

def security_details():
    s = [Section("Security Details", "security_details"), Paragraph("SECURITY DETAILS", slh)]
    rows = [
        ("REINSURERS' LIABILITY:", [
            "Reinsurers' obligations under this contract of reinsurance are several and not joint and are limited solely to "
            "the extent of their individual participations. Reinsurers are not responsible for the participation of any "
            "other co-reinsurer who for any reason does not satisfy all or part of its obligations. This is a summary of "
            "the Several Liability Notice LSW1001 (Reinsurance), which is deemed incorporated herein.",
            "The liability of a reinsurer under this contract is determined by applying its signed line to the order. "
            "Where a reinsurer is a Lloyd's syndicate, liability is that of the members of the syndicate for their own "
            "part and not for one another."]),
        ("ORDER HEREON:", "95% of 100% of each Layer."),
        ("BASIS OF WRITTEN LINES:", "Percentage of Order."),
        ("SIGNING PROVISIONS:", [
            "Where the total of the written lines for a Layer exceeds 100% of the order, all written lines for that Layer "
            "shall be reduced proportionately (signed down) so that the total of the signed lines equals 100% of the order, "
            "without the need for further agreement by the Reinsurers. Signed lines shall be rounded to four decimal places "
            "and any rounding difference shall be applied to the line of the slip leader for that Layer.",
            "No line has been written to stand. Signed lines for each Layer are set out in Schedule B and shall "
            "prevail over the written lines shown on the stamps below."]),
    ]
    s.append(mrc(rows))
    seed = 1
    for k in (1, 2, 3, 4):
        lead = LAYERS[k]["lead"]
        s.append(CondPageBreak(70 * mm))
        s.append(Spacer(1, 6))
        s.append(Paragraph(f"WRITTEN LINES - LAYER {k}  ({usd(LAYERS[k]['limit'])} xs {usd(LAYERS[k]['retention'])})", slb))
        s.append(P(f"Slip leader for Layer {k}: {REINSURERS[lead]['full']}.", slsmall))
        stamps = [Stamp(n, k, p, STAMP_DATES[k], seed + i) for i, (n, p) in enumerate(WRITTEN[k])]
        seed += 3
        grid = [stamps[i:i + 2] + ([""] if len(stamps[i:i + 2]) == 1 else []) for i in range(0, len(stamps), 2)]
        t = Table(grid, colWidths=[85 * mm, 85 * mm])
        t.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        s.append(t)
        tot = sum(D(p) for _, p in WRITTEN[k])
        s.append(P(f"Total written lines Layer {k}: {tot:.2f}% of order.", slsmall))
    s.append(PageBreak())
    return s


def subscription():
    s = [Section("Subscription Agreement", "subscription"), Paragraph("SUBSCRIPTION AGREEMENT", slh)]
    rows = [
        ("SLIP LEADER:", ["Layers 1 and 2: Lloyd's Syndicate 7314 (ANC).", "Layers 3 and 4: Northgate Reinsurance AG."]),
        ("BUREAU LEADER:", ["Layers 1 and 2: Lloyd's Syndicate 7314 (ANC).", "Layers 3 and 4: Lloyd's Syndicate 5188 (CRV)."]),
        ("BASIS OF AGREEMENT TO CONTRACT CHANGES:", [
            "Changes to the Limit, Retention, Annual Aggregate Deductible, reinstatement provisions, premium, period or "
            "Exclusions of any Layer require the agreement of all Reinsurers subscribing to that Layer. All other changes "
            "may be agreed by the Agreement Parties below on behalf of all Reinsurers."]),
        ("AGREEMENT PARTIES FOR CONTRACT CHANGES:", ["The slip leader for each Layer, and the bureau leader for that Layer "
                                                     "where it is not the slip leader."]),
        ("CLAIMS AGREEMENT PARTIES:", [
            "Layers 1 and 2: Lloyd's Syndicate 7314 (ANC) alone where the Ultimate Net Loss (100%) is estimated not to exceed "
            "USD 10,000,000; otherwise Lloyd's Syndicate 7314 (ANC) and Northgate Reinsurance AG jointly.",
            "Layers 3 and 4: Northgate Reinsurance AG and Lloyd's Syndicate 5188 (CRV) jointly.",
            "Agreement of the Claims Agreement Parties shall bind all Reinsurers on the relevant Layer."]),
        ("CLAIMS ADMINISTRATION:", "Claims shall be notified and presented through the Intermediary. Lloyd's claims shall be "
                                   "processed through the Lloyd's claims office; company market claims shall be settled "
                                   "directly through the Intermediary."),
        ("RULES AND EXTENT OF ANY OTHER REINSURER'S AGREEMENT:", "All other Reinsurers agree to follow the Agreement Parties "
                                                               "and Claims Agreement Parties as set out above."),
        ("EXPERT(S) FEES COLLECTION:", "Fees of adjusters and experts appointed by the Claims Agreement Parties to be collected "
                                       "by the Intermediary and paid by Reinsurers in proportion to their signed lines."),
        ("SETTLEMENT DUE DATE:", ["Premium: 60 days after each instalment date (1 January, 1 April, 1 July, 1 October 2026).",
                                  "Claims: 30 days after receipt of acceptable proof of loss; Cash Loss: 14 days."]),
        ("BUREAU(X) ARRANGEMENTS:", "Lloyd's syndicates: premium and claims via Lloyd's central accounting. Company market: "
                                    "direct settlement through the Intermediary."),
    ]
    s.append(mrc(rows))
    s.append(Spacer(1, 10))
    s.append(Section("Fiscal and Regulatory", "fiscal"))
    s.append(Paragraph("FISCAL AND REGULATORY", slh))
    fet_on = [n for n, v in REINSURERS.items() if v["fet"]]
    rows = [
        ("TAX PAYABLE BY REINSURERS:", [
            "US Federal Excise Tax at 1% of premium is applicable to the shares of: " + "; ".join(REINSURERS[n]["full"] for n in fet_on if n != "Harrow Bay Reinsurance Ltd") + ".",
            "All other non-US Reinsurers claim exemption under an applicable double taxation treaty or closing agreement. "
            "Tidewater Mutual Reinsurance Company is a US domestic reinsurer and FET does not apply."]),
        ("COUNTRY OF ORIGIN:", "United States of America (Texas) and United Kingdom."),
        ("OVERSEAS BROKER:", "None."),
        ("SURPLUS LINES BROKER:", "Not applicable."),
        ("STATE OF FILING:", "Texas, in respect of Meridian Marine & Energy Insurance Company."),
        ("US CLASSIFICATION:", "Reinsurance - not subject to US surplus lines tax."),
        ("REGULATORY CLIENT CLASSIFICATION:", "Large risk / professional client."),
        ("ALLOCATION OF PREMIUM TO CODING:", "Per class allocation in the Information section, subject to adjustment."),
    ]
    s.append(mrc(rows))
    s.append(Spacer(1, 10))
    s.append(Section("Broker Remuneration and Deductions", "brokerage"))
    s.append(Paragraph("BROKER REMUNERATION AND DEDUCTIONS", slh))
    s.append(mrc([("FEE PAYABLE BY REINSURED:", "No."),
                  ("TOTAL BROKERAGE:", "10.00% of gross premium (including Deposit, Adjustment and Reinstatement Premiums)."),
                  ("OTHER DEDUCTIONS FROM PREMIUM:", "Federal Excise Tax where applicable (see Fiscal and Regulatory)."),
                  ("FOREIGN TAX ALLOWANCE:", "Nil.")]))
    s.append(PageBreak())
    return s


def wording():
    s = [Section("Wording", "wording"), Spacer(1, 6 * mm),
         Paragraph("MARINE AND ENERGY EXCESS OF LOSS REINSURANCE CONTRACT", wdtitle),
         Paragraph("(hereinafter referred to as the \"Contract\")", wdc), Spacer(1, 3),
         Paragraph(f"Unique Market Reference: {UMR}", wdc), Spacer(1, 8 * mm)]
    for i, (title, paras) in enumerate(ARTICLES, 1):
        s.append(Section("Wording", f"art_{i}"))
        block = [Paragraph(f"ARTICLE {i} - {esc(title)}", wdh)]
        for j, p in enumerate(paras):
            if p == "__HOURS_TABLE__":
                rows = [["Peril", "Period of consecutive hours", "Further limitation"]]
                for name, desc, hrs in HOURS:
                    lim = ""
                    if name == "Riot":
                        lim = "Within the limits of one city, town, village or port"
                    if name == "Flood":
                        lim = "Within the same river basin or watershed"
                    rows.append([f"{name}: {desc}", f"{hrs} consecutive hours", lim])
                t = tbl(rows, [80 * mm, 35 * mm, 50 * mm])
                block.append(t); block.append(Spacer(1, 6))
                continue
            block.append(Paragraph(p, wd))
            if j == 0:
                s.append(KeepTogether(block)); block = []
        s += block
    s.append(Spacer(1, 10))
    s.append(Paragraph("[Remainder of page intentionally left blank - Execution Page follows]", wdc))
    s.append(PageBreak())
    # execution page placeholder
    s += [Section("Execution Page", "execution"), Placeholder("scan_execution"), PageBreak()]
    return s


def schedules():
    s = [Section("Schedule A", "sched_a"), Paragraph("SCHEDULE A - LAYER SCHEDULE (AS AT INCEPTION)", slh)]
    rows = [["Layer", "Limit (100%)", "Retention (100%)", "AAD", "Reinst.", "Agreement Limit", "Order", "Deposit Premium", "Slip leader"]]
    for k, Lr in LAYERS.items():
        rows.append([str(k), usd(Lr["limit"]), usd(Lr["retention"]), usd(Lr["aad"]) if Lr["aad"] else "Nil",
                     f"{Lr['reinst']} @ 100%", usd(Lr["agg_limit"]), "95%", usd(Lr["deposit"]),
                     Lr["lead"].replace("Syndicate", "Synd.")])
    s.append(tbl(rows, [10 * mm, 22 * mm, 22 * mm, 18 * mm, 14 * mm, 23 * mm, 11 * mm, 22 * mm, 28 * mm], font=7.5))
    s.append(Spacer(1, 4))
    s.append(P("This Schedule reflects the programme as placed at inception and is not updated for subsequent Endorsements.", slsmall))
    s.append(Spacer(1, 10))
    s.append(Section("Schedule B", "sched_b"))
    s.append(Paragraph("SCHEDULE B - SECURITY AND SIGNING SCHEDULE (AS AT INCEPTION)", slh))
    s.append(P("Signed lines are expressed as a percentage of the Order (95% of 100%). Share of 100% = signed line x 95%."))
    for k in (1, 2, 3, 4):
        lines, tot = SIGNED[k]
        rows = [["Reinsurer", "Reference", "Written line", "Signed line (of order)", "Share of 100%"]]
        for n, w, sg in lines:
            rows.append([REINSURERS[n]["full"], REINSURERS[n]["ref"], f"{w:.2f}%", f"{sg:.4f}%",
                         f"{(sg * D('0.95')).quantize(D('0.000001')):.6f}%"])
        rows.append(["Total", "", f"{tot:.2f}%", f"{sum(x[2] for x in lines):.4f}%", "95.000000%"])
        blk = [Spacer(1, 4), Paragraph(f"Layer {k}", slb), tbl(rows, [70 * mm, 32 * mm, 20 * mm, 26 * mm, 24 * mm])]
        if tot != 100:
            blk.append(P(f"Layer {k} written lines total {tot:.2f}% of order; signed down by a factor of "
                         f"{(D(100) / tot):.6f}.", slsmall))
        s.append(KeepTogether(blk))
    s.append(PageBreak())
    s.append(Section("Schedule C", "sched_c"))
    s.append(Paragraph("SCHEDULE C - INURING AND DISREGARDED REINSURANCES", slh))
    s.append(P("For the purposes of the Inuring Reinsurance and Net Retained Lines Article of the Wording:"))
    rows = [["Reinsurance", "Reference", "Description", "Treatment hereunder"]]
    for name, ref, desc, inures in INURING:
        rows.append([name, ref, desc.replace(" - disregarded - does not inure", ""),
                     "Inures to the benefit of Reinsurers (whether collected or not)" if inures else
                     "Disregarded - for the sole benefit of the Reinsured"])
    rows[4][2] = "Aggregate stop loss protecting the Reinsured's marine whole account net retention"
    rows[5][2] = "Industry loss warranty triggered by industry loss from a Gulf of Mexico Named Windstorm"
    s.append(tbl(rows, [45 * mm, 24 * mm, 55 * mm, 46 * mm]))
    s.append(Spacer(1, 6))
    s.append(P("Upstream Energy Quota Share Treaty: the Reinsured cedes 30% of each Upstream Energy Original Policy to its "
               "quota share reinsurers and retains 70%. The Cargo and Specie Risk Excess of Loss Treaty responds to each and "
               "every risk and its recoveries shall be deducted before the Ultimate Net Loss hereunder is calculated."))
    s.append(Spacer(1, 10))
    s.append(Section("Schedule D", "sched_d"))
    s.append(Paragraph("SCHEDULE D - GULF OF MEXICO AREA", slh))
    s.append(P("The \"Gulf of Mexico Area\" means: (a) all waters of the Gulf of Mexico, being the area bounded by the "
               "coastline of the United States of America from Key West, Florida westward to the border between the "
               "United States of America and Mexico, the coastline of Mexico from that border to Cabo Catoche, Yucatan, "
               "a line drawn from Cabo Catoche to Cabo San Antonio, Cuba, the northern coastline of Cuba from Cabo San "
               "Antonio to Havana, and a line drawn from Havana due north to Key West; and (b) all onshore property situated "
               "in the States of Texas, Louisiana, Mississippi, Alabama and Florida (west of longitude 82 degrees West) "
               "within 150 kilometres of the coastline described in (a); and (c) property in transit within the area "
               "described in (a) or (b)."))
    s.append(Spacer(1, 10))
    s.append(Section("Schedule E", "sched_e"))
    s.append(Paragraph("SCHEDULE E - CLAUSES AND ORIGINAL FORMS REFERRED TO", slh))
    s.append(P("The following market clauses are incorporated by reference or referred to in this Contract. Where a clause "
               "is incorporated by reference, the version current at inception shall apply."))
    rows = [["Reference", "Title", "Where referred to"],
            ["LMA3100", "Sanction Limitation and Exclusion Clause", "Article 30; Risk Details"],
            ["CL380", "Institute Cyber Attack Exclusion Clause", "Exclusion 5.4; Risk Details"],
            ["CL370", "Institute Radioactive Contamination, Chemical, Biological, Bio-chemical and Electromagnetic Weapons Exclusion Clause", "Exclusion 5.3; Risk Details"],
            ["LSW1001 (Reinsurance)", "Several Liability Notice", "Security Details; Article 31"],
            ["-", "Nuclear Incident Exclusion Clause - Physical Damage - Reinsurance", "Exclusion 5.2"],
            ["-", "Nuclear Incident Exclusion Clause - Liability - Reinsurance", "Exclusion 5.2"],
            ["-", "Institute War and Strikes Clauses Hulls - Time; Institute War Clauses (Cargo)", "Exclusion 5.1 (write-back)"],
            ["ARIAS (UK)", "ARIAS (UK) Arbitration Rules", "Article 32"]]
    s.append(tbl(rows, [32 * mm, 95 * mm, 43 * mm]))
    s.append(Spacer(1, 6))
    s.append(P("Principal original policy forms used by the Reinsured: Institute Time Clauses Hulls 1/10/83 and "
               "International Hull Clauses 2003 (Hull and Machinery); Institute Cargo Clauses (A) 1/1/09 (Cargo); EED 8/86 "
               "and WELCAR 2001 (Upstream Energy and Energy Construction); Institute Clauses for Builders' Risks 1/6/88; "
               "Institute Yacht Clauses 1/11/85. Reference to these forms is for information only."))
    s.append(PageBreak())
    return s


def endorsement_header(no, eff, agreed, subject):
    return [Paragraph(f"ENDORSEMENT No. {no}", slh),
            mrc([("UNIQUE MARKET REFERENCE:", UMR),
                 ("REINSURED:", REINSURED_SHORT),
                 ("CONTRACT:", "Marine and Energy Excess of Loss Reinsurance, Layers 1 to 4, period 1 January 2026 to 31 December 2026"),
                 ("EFFECTIVE DATE OF CHANGE:", eff),
                 ("DATE AGREED:", agreed),
                 ("SUBJECT:", subject)]), Spacer(1, 8)]


def endorsements():
    s = [Section("Endorsement No. 1", "endt_1")]
    s += endorsement_header(1, "From inception, 00:01 hours Local Standard Time on 1 January 2026",
                            ENDT1["agreed"], "Amendment to Loss Occurrence hours (Named Windstorm) and Cash Loss limit")
    s += [P("It is hereby noted and agreed by all Reinsurers that, with effect from inception of this Contract, the Contract "
            "is amended as follows:"),
          P("1. Wording, Article 9 (Loss Occurrence), paragraph 9.1: in respect of Named Windstorm (hurricane, typhoon, "
            "cyclone, tropical storm or other named windstorm), the period of 72 consecutive hours is deleted and replaced "
            "by a period of 96 consecutive hours. The periods applicable to all other perils remain unchanged."),
          P("2. Wording, Article 19 (Cash Loss): the amount of USD 2,500,000 (100%) is deleted and replaced by USD 5,000,000 "
            "(100%). The reference to Cash Loss in the Conditions section of the Risk Details is amended accordingly."),
          P("Additional premium: Nil."),
          P("All other terms, conditions, limits and exclusions of this Contract remain unchanged."),
          Spacer(1, 10)]
    s.append(agreed_block([("Lloyd's Syndicate 7314 (ANC)", "Slip leader, Layers 1 and 2"),
                           ("Northgate Reinsurance AG", "Slip leader, Layers 3 and 4")], ENDT1["agreed"], 11))
    s.append(P("Agreed by all other subscribing Reinsurers via the London market electronic placing platform, "
               "14 January 2026 (agreement record HRB-E1-260114 held by the Intermediary).", slsmall))
    s.append(PageBreak())

    e = ENDT2
    s.append(Section("Endorsement No. 2", "endt_2"))
    s += endorsement_header(2, "00:01 hours Local Standard Time on 1 June 2026", e["agreed"],
                            "Restructure of Layer 1 - Limit, Retention, Agreement Limit and premium")
    s += [P("At the request of the Reinsured, and in consideration of the premium adjustment set out below, it is hereby "
            "noted and agreed by all Reinsurers subscribing to Layer 1 that, with effect from 00:01 hours Local Standard Time "
            "on 1 June 2026 and in respect of Loss Occurrences commencing on or after that date only, Layer 1 is amended as "
            "follows:"),
          P("(a) Limit: USD 15,000,000 each and every Loss Occurrence is deleted and replaced by "
            "USD 12,500,000 each and every Loss Occurrence."),
          P("(b) Retention: USD 10,000,000 each and every Loss Occurrence is deleted and replaced by "
            "USD 12,500,000 each and every Loss Occurrence."),
          P("(c) Agreement Limit: the Reinsurers' liability under Layer 1 shall not exceed USD 37,500,000 in all in respect "
            "of all Loss Occurrences during the period of this Contract, inclusive of all amounts paid or payable in respect "
            "of Loss Occurrences commencing prior to 1 June 2026."),
          P("(d) Annual Aggregate Deductible: unchanged at USD 5,000,000. Reinstatements: unchanged at two at 100%. "
            "Reinstatement premium in respect of Loss Occurrences commencing on or after 1 June 2026 shall be calculated by "
            "reference to the amended Limit of USD 12,500,000 and the Layer 1 premium as amended herein."),
          P("(e) Any Loss Occurrence commencing prior to 1 June 2026 shall remain subject to the Limit and Retention in "
            "force at the date of its commencement, notwithstanding that individual losses within it may occur after "
            "that date."),
          P("For the avoidance of doubt, Layers 2, 3 and 4 are not amended by this Endorsement, and the Retention of "
            "Layer 2 remains USD 25,000,000 each and every Loss Occurrence."),
          Paragraph("Premium", slb),
          P("The Layer 1 Adjustable Rate is amended to 1.62% in respect of GNPI written on or after 1 June 2026; the rate of "
            "1.85% continues to apply to GNPI written prior to that date."),
          P(f"Layer 1 Deposit Premium is amended from USD 7,770,000 to {usd(e['deposit'])} (100%). Layer 1 Minimum Premium is "
            f"amended from USD 6,604,500 to {usd(e['minimum'])} (100%)."),
          P(f"Return premium of {usd(e['return_prem'])} (100%) shall be credited against the Layer 1 instalment due on "
            f"1 July 2026, which is accordingly amended to USD 1,379,000 (100%). The instalment due on 1 October 2026 "
            f"remains USD 1,942,500 (100%)."),
          P("All other terms, conditions, limits and exclusions of this Contract remain unchanged."),
          Spacer(1, 10)]
    s.append(agreed_block([("Lloyd's Syndicate 7314 (ANC)", "Slip leader, Layer 1"),
                           ("Northgate Reinsurance AG", "Layer 1 Reinsurer")], e["agreed"], 23))
    s.append(P("Agreed by all other Layer 1 Reinsurers via the London market electronic placing platform, 22 May 2026.", slsmall))
    s.append(PageBreak())
    s += [Section("Endorsement No. 3", "endt_3"), Placeholder("scan_endt3_p1"), PageBreak(),
          Placeholder("scan_endt3_p2")]
    return s


def agreed_block(parties, date, seed):
    cells = []
    for i, (n, role) in enumerate(parties):
        cells.append([Paragraph(f"<b>{esc(n)}</b><br/>{esc(role)}", sl), Squiggle(45 * mm, 10 * mm, seed + i),
                      Paragraph(f"Agreed: {date}", sl)])
    t = Table([[c for c in cells]], colWidths=[85 * mm] * len(cells))
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, colors.grey), ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.grey),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def build(path="main.pdf"):
    doc = BaseDocTemplate(path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm,
                          bottomMargin=20 * mm, title=f"Reinsurance Contract {UMR}", author="Halyard Re Brokers Limited",
                          subject="Marine and Energy Excess of Loss Reinsurance 2026", creator="HRB DocGen 4.2")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame])])
    def after(fl):
        if isinstance(fl, Section) and doc.canv._sec_top is None and frame._y > H - 20 * mm - 45 * mm:
            doc.canv._sec_top = fl.name
    doc.afterFlowable = after
    story = cover() + contents() + risk_details() + information() + security_details() + subscription() + \
            wording() + schedules() + endorsements()
    doc.build(story, canvasmaker=NumberedCanvas)
    json.dump(PAGEMAP, open("pagemap.json", "w"), indent=1)
    return PAGEMAP

if __name__ == "__main__":
    pm = build()
    print(pm)
