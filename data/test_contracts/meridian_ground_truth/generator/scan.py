"""Creates 'scanned' insert pages (execution page + Endorsement No. 3) and merges them into the final PDF."""
import json, random, subprocess, io, os
import numpy as np
from PIL import Image, ImageFilter, ImageDraw, ImageEnhance
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak)
from reportlab.pdfgen import canvas as rl_canvas
from pypdf import PdfReader, PdfWriter
from build import S, sl, slb, slh, slsmall, esc, P, mrc, tbl, Squiggle, Stamp
from gt import *

W, H = A4
wd = S("swd", fontName="Times-Roman", fontSize=11, leading=14.5, spaceAfter=7)
wdb = S("swdb", fontName="Times-Bold", fontSize=11, leading=14.5, spaceAfter=7)


class Seal(Squiggle):
    def __init__(self, text, seed=3):
        super().__init__(34 * mm, 34 * mm, seed); self.text = text
    def draw(self):
        c = self.canv; r = 16 * mm; cx = cy = 17 * mm
        c.setStrokeColor(colors.HexColor("#3a3a8a")); c.setFillColor(colors.HexColor("#3a3a8a"))
        c.setLineWidth(1.4); c.circle(cx, cy, r); c.setLineWidth(0.7); c.circle(cx, cy, r - 3 * mm)
        c.setFont("Helvetica-Bold", 6.2)
        import math
        txt = self.text; n = len(txt)
        for i, ch in enumerate(txt):
            a = math.radians(90 + 160 - i * 320 / n)
            c.saveState(); c.translate(cx + (r - 2.2 * mm) * math.cos(a), cy + (r - 2.2 * mm) * math.sin(a))
            c.rotate(math.degrees(a) - 90); c.drawCentredString(0, 0, ch); c.restoreState()
        c.setFont("Helvetica-Bold", 7); c.drawCentredString(cx, cy - 1 * mm, "SEAL")


def received_stamp(c, x, y, text_lines, rot=-8):
    c.saveState(); c.translate(x, y); c.rotate(rot)
    c.setStrokeColor(colors.HexColor("#8a1c1c")); c.setFillColor(colors.HexColor("#8a1c1c"))
    c.setLineWidth(1.6); c.roundRect(0, 0, 62 * mm, 20 * mm, 3 * mm)
    c.setFont("Helvetica-Bold", 10); c.drawCentredString(31 * mm, 13.5 * mm, text_lines[0])
    c.setFont("Helvetica-Bold", 13); c.drawCentredString(31 * mm, 6.5 * mm, text_lines[1])
    c.setFont("Helvetica", 6.5); c.drawCentredString(31 * mm, 2.2 * mm, text_lines[2])
    c.restoreState()


def execution_story():
    s = [Spacer(1, 8 * mm), Paragraph("EXECUTION PAGE", slh),
         Paragraph(f"Unique Market Reference: {UMR}", sl), Spacer(1, 6 * mm),
         Paragraph("IN WITNESS WHEREOF the Reinsured has caused this Contract, comprising the Risk Details, Information, "
                   "Security Details, Subscription Agreement, Fiscal and Regulatory section, Broker Remuneration and "
                   "Deductions section, Wording (Articles 1 to 44) and Schedules A to E, to be executed by its duly "
                   "authorised officers.", wd), Spacer(1, 8 * mm)]
    def block(entity, place, date, name, title, seed):
        t = Table([[Paragraph(f"Signed for and on behalf of<br/><b>{esc(entity)}</b><br/>at {place}, on {date}", wd), ""],
                   [Squiggle(60 * mm, 14 * mm, seed), Seal(entity.upper()[:34] + " * ", seed)],
                   [Paragraph(f"Name: {name}<br/>Title: {title}", wd), ""]],
                  colWidths=[110 * mm, 50 * mm])
        t.setStyle(TableStyle([("SPAN", (1, 1), (1, 2)), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("LINEBELOW", (0, 1), (0, 1), 0.6, colors.black)]))
        return t
    s.append(block("Meridian Marine & Energy Insurance Company", "Houston, Texas", "19 January 2026",
                   "Daniel R. Okafor", "Chief Underwriting Officer, Marine & Energy", 41))
    s.append(Spacer(1, 12 * mm))
    s.append(block("Meridian Marine & Energy Insurance (UK) Limited", "London", "21 January 2026",
                   "Priya Venkataraman", "Head of Outwards Reinsurance", 57))
    s.append(Spacer(1, 12 * mm))
    s.append(Paragraph("Reinsurers' acceptance is evidenced by their stamps and written lines in the Security Details and "
                       "their signed lines in Schedule B. Contract document checked and issued by Halyard Re Brokers "
                       "Limited, contract certainty reference HRB/CC/26/0451.", wd))
    return s


def endt3_story():
    e = ENDT3
    s = [Paragraph("ENDORSEMENT No. 3", slh),
         mrc([("UNIQUE MARKET REFERENCE:", UMR), ("REINSURED:", REINSURED_SHORT),
              ("CONTRACT:", "Marine and Energy Excess of Loss Reinsurance, Layers 1 to 4, period 1 January 2026 to 31 December 2026"),
              ("EFFECTIVE DATE OF CHANGE:", "00:01 hours Local Standard Time on 15 August 2026"),
              ("DATE AGREED:", e["agreed"]),
              ("SUBJECT:", "Change of security - Special Termination of Castellan Reinsurance Ltd")]),
         Spacer(1, 6),
         Paragraph("WHEREAS on 4 August 2026 A.M. Best downgraded the financial strength rating of Castellan Reinsurance Ltd "
                   "from A- to B++; AND WHEREAS on 7 August 2026 the Reinsured gave written notice to Castellan Reinsurance "
                   "Ltd under Article 22 (Special Termination), paragraph 22.1(a), terminating its participation hereon with "
                   "effect from 15 August 2026; NOW IT IS HEREBY NOTED AND AGREED as follows:", wd),
         Paragraph("1. The participation of Castellan Reinsurance Ltd in Layers 1, 2 and 3 is terminated on a run-off basis "
                   "with effect from 00:01 hours Local Standard Time on 15 August 2026. Castellan Reinsurance Ltd shall remain "
                   "liable for its signed share of all Loss Occurrences commencing prior to that time.", wd),
         Paragraph("2. In respect of Loss Occurrences commencing on or after 00:01 hours Local Standard Time on 15 August 2026, "
                   "the signed lines of Castellan Reinsurance Ltd are replaced as follows (all lines expressed as a "
                   "percentage of the Order):", wd)]
    rows = [["Layer", "Castellan signed line terminated", "Replacement Reinsurer", "Replacement signed line"],
            ["Layer 1", "10.0000%", "Harrow Bay Reinsurance Ltd, Dublin", "10.0000%"],
            ["Layer 2", "10.0000%", "Harrow Bay Reinsurance Ltd, Dublin", "10.0000%"],
            ["Layer 3", "12.5000%", "Northgate Reinsurance AG (increasing its signed line from 20.0000% to 25.0000%)", "5.0000%"],
            ["", "", "Harrow Bay Reinsurance Ltd, Dublin", "7.5000%"]]
    s.append(tbl(rows, [18 * mm, 38 * mm, 78 * mm, 36 * mm]))
    s += [Spacer(1, 6),
          Paragraph("3. The replacement Reinsurers shall assume the terminated shares of the remaining Limits, "
                    "reinstatements and Agreement Limits of the relevant Layers as they stand at 00:01 hours Local Standard "
                    "Time on 15 August 2026.", wd),
          Paragraph("4. Premium: Castellan Reinsurance Ltd shall be entitled to 226/365ths of its share of the premium for "
                    "each Layer, being the period 1 January 2026 to 14 August 2026 inclusive. The replacement Reinsurers "
                    "shall be entitled to 139/365ths of the shares assumed. Castellan Reinsurance Ltd's share of the "
                    "instalment due 1 October 2026 shall be paid to the replacement Reinsurers.", wd)]
    s.append(PageBreak())
    s += [Paragraph(f"Endorsement No. 3 (continued) - UMR {UMR}", slb), Spacer(1, 4),
          Paragraph("5. Layer 4 is not affected by this Endorsement, Castellan Reinsurance Ltd not participating thereon.", wd),
          Paragraph("6. Harrow Bay Reinsurance Ltd: financial strength rating A (Standard &amp; Poor's). Federal Excise Tax "
                    "is not applicable to Harrow Bay Reinsurance Ltd, which claims exemption under the applicable double "
                    "taxation treaty. Harrow Bay Reinsurance Ltd is an Unauthorised Reinsurer for the purposes of Article 42.", wd),
          Paragraph("All other terms, conditions, limits and exclusions of this Contract remain unchanged.", wd),
          Spacer(1, 6), Paragraph("Agreed:", slb)]
    st = [Stamp("Harrow Bay Reinsurance Ltd", 1, "10.0000", "20 Aug 2026", 5),
          Stamp("Harrow Bay Reinsurance Ltd", 2, "10.0000", "20 Aug 2026", 5),
          Stamp("Harrow Bay Reinsurance Ltd", 3, "7.5000", "20 Aug 2026", 5),
          Stamp("Northgate Reinsurance AG", 3, "5.0000 (addl.)", "20 Aug 2026", 6)]
    t = Table([st[:2], st[2:]], colWidths=[85 * mm, 85 * mm]); s.append(t); s.append(Spacer(1, 4))
    s.append(Paragraph("Note: Harrow Bay and Northgate stamps above evidence lines of the Order effective 15 August 2026; "
                       "stated lines are signed lines and are not subject to signing down.", slsmall))
    s.append(Spacer(1, 6))
    ag = Table([[Paragraph("<b>Lloyd's Syndicate 7314 (ANC)</b><br/>Slip leader Layers 1 and 2", sl),
                 Paragraph("<b>Northgate Reinsurance AG</b><br/>Slip leader Layers 3 and 4", sl),
                 Paragraph("<b>For the Reinsured</b><br/>P. Venkataraman", sl)],
                [Squiggle(45 * mm, 10 * mm, 81), Squiggle(45 * mm, 10 * mm, 82), Squiggle(45 * mm, 10 * mm, 83)]],
               colWidths=[57 * mm] * 3)
    ag.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, colors.grey), ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.grey)]))
    s.append(ag)
    return s


def make_src(story, path, footer):
    def fp(c, d):
        c.saveState(); c.setFont("Helvetica", 7.5)
        c.drawString(20 * mm, 11 * mm, footer); c.drawRightString(W - 20 * mm, 11 * mm, f"Page {d.page}")
        c.restoreState()
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=20 * mm)
    doc.build(story, onFirstPage=fp, onLaterPages=fp)


def degrade(png_in, seed, stamp=None):
    r = random.Random(seed)
    im = Image.open(png_in).convert("L")
    w, h = im.size
    if stamp:  # draw received stamp onto the clean image before degradation
        pass
    im = im.rotate(r.uniform(-1.1, 1.1), resample=Image.BICUBIC, fillcolor=255, expand=False)
    im = im.filter(ImageFilter.GaussianBlur(0.55))
    a = np.asarray(im).astype(np.float32)
    a = a * 0.93 + 10                                    # greyish paper
    a += np.random.default_rng(seed).normal(0, 7, a.shape)  # sensor noise
    # speckles
    rng = np.random.default_rng(seed + 1)
    ys, xs = rng.integers(0, h, 900), rng.integers(0, w, 900)
    a[ys, xs] = rng.uniform(60, 160, 900)
    # photocopier edge shadow on the left and a faint vertical streak
    a[:, :int(w * 0.012)] *= 0.55
    sx = int(w * r.uniform(0.6, 0.8)); a[:, sx:sx + 2] -= 18
    # uneven illumination
    grad = np.linspace(0.97, 1.03, w)[None, :]
    a = np.clip(a * grad, 0, 255).astype(np.uint8)
    out = Image.fromarray(a)
    out = ImageEnhance.Contrast(out).enhance(1.15)
    buf = io.BytesIO(); out.save(buf, "JPEG", quality=42); buf.seek(0)
    return Image.open(buf)


def image_page(img, path):
    c = rl_canvas.Canvas(path, pagesize=A4)
    from reportlab.lib.utils import ImageReader
    c.drawImage(ImageReader(img), 0, 0, W, H)
    c.showPage(); c.save()


def add_stamp_overlay(src_pdf, out_pdf, page_index, lines, x, y):
    """Draw a red 'received' stamp onto one page of src before rasterising."""
    r = PdfReader(src_pdf); w = PdfWriter()
    buf = io.BytesIO(); c = rl_canvas.Canvas(buf, pagesize=A4); received_stamp(c, x, y, lines); c.save(); buf.seek(0)
    ov = PdfReader(buf).pages[0]
    for i, p in enumerate(r.pages):
        if i == page_index:
            p.merge_page(ov)
        w.add_page(p)
    w.write(out_pdf)


def main():
    os.makedirs("scan", exist_ok=True)
    make_src(execution_story(), "scan/exec_src.pdf", "Halyard Re Brokers Limited - Execution copy")
    make_src(endt3_story(), "scan/endt3_src.pdf", f"Endorsement No. 3 - UMR {UMR}")
    add_stamp_overlay("scan/endt3_src.pdf", "scan/endt3_stamped.pdf", 0,
                      ["HALYARD RE - RECEIVED", "21 AUG 2026", "Contract Services - London"], W - 88 * mm, H - 45 * mm)
    pages = {}
    for key, src, idx, seed in [("scan_execution", "scan/exec_src.pdf", 1, 11),
                                ("scan_endt3_p1", "scan/endt3_stamped.pdf", 1, 22),
                                ("scan_endt3_p2", "scan/endt3_stamped.pdf", 2, 33)]:
        subprocess.run(["pdftoppm", "-r", "140", "-gray", "-png", "-f", str(idx), "-l", str(idx), "-singlefile",
                        src, f"scan/{key}"], check=True)
        img = degrade(f"scan/{key}.png", seed)
        image_page(img, f"scan/{key}.pdf")
        pages[key] = f"scan/{key}.pdf"
    pm = json.load(open("pagemap.json"))
    repl = {pm[k] - 1: v for k, v in pages.items()}
    r = PdfReader("main.pdf"); w = PdfWriter()
    for i, p in enumerate(r.pages):
        w.add_page(PdfReader(repl[i]).pages[0] if i in repl else p)
    w.add_metadata({"/Title": f"Reinsurance Contract {UMR} - Marine & Energy XL 2026", "/Author": "Halyard Re Brokers Limited",
                    "/Subject": "Marine and Energy Excess of Loss Reinsurance 2026 - consolidated contract incl. Endorsements 1-3",
                    "/Creator": "HRB DocGen 4.2", "/Producer": "HRB DocGen 4.2 / scan merge",
                    "/Keywords": "SYNTHETIC TEST DOCUMENT - fictitious parties - EXL RecoverIQ test case 01"})
    out = "Meridian_ME_XL_2026_Contract_B0917ME2604512.pdf"
    w.write(out)
    print(out, len(w.pages), repl)

if __name__ == "__main__":
    main()
