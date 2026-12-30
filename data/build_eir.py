"""Build the synthetic Employer's Information Requirements (EIR) PDF.

FICTIONAL document for a university RAG project. Written from public BIM
principles; ISO 19650 is referenced by name only, no standard text is copied.

The output is PDF/A-2b, the format that clause EIR-4.5 asks for in delivered documents.
Fonts are embedded (Bitstream Vera, which ships inside reportlab) and the result is
validated before it is written.

Usage: python3 build_eir.py <output.pdf>
Requires: reportlab and pikepdf with its PDF/A extra: pip install reportlab "pikepdf[pdfa]"
Runs on Python 3.9 or newer.
"""

# Clause texts are long, so they are wrapped across adjacent string literals on purpose.
# ruff: noqa: ISC004

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TYPE_CHECKING

import pikepdf
from pikepdf import pdfa
from reportlab import rl_config
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

if TYPE_CHECKING:
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.platypus import BaseDocTemplate

MARGIN_X = 22 * mm
FONT = "Vera"
FONT_BOLD = "VeraBd"

# Each section is (heading, [(clause id, clause heading, clause text), ...]).
SECTIONS = [
    (
        "1. Purpose and Scope",
        [
            (
                "EIR-1.1",
                "Purpose",
                "This document sets out the information that the Appointing Party requires from each Appointed Party "
                "for the Spreeblick Office Campus project, in line with the information management approach described "
                "in ISO 19650.",
            ),
            (
                "EIR-1.2",
                "Scope",
                "These requirements apply to Building A (six storeys above ground), Building B (four storeys above "
                "ground) and the shared underground garage.",
            ),
            (
                "EIR-1.3",
                "Document status",
                "This is Revision 3, issued on 2026-03-01. It supersedes Revision 2, issued on 2025-11-15. "
                "Revision 3 replaces the level of information need table of Revision 2 and adds the embodied "
                "carbon requirement in EIR-3.6.",
            ),
            (
                "EIR-1.4",
                "Order of precedence",
                "If documents conflict, the appointment contract prevails over this EIR, and this EIR prevails "
                "over any BIM Execution Plan (BEP) submitted by an Appointed Party.",
            ),
        ],
    ),
    (
        "2. Roles and Responsibilities",
        [
            (
                "EIR-2.1",
                "Appointing Party",
                "The Appointing Party is Spreeblick Development GmbH, a fictional company used for this exercise.",
            ),
            (
                "EIR-2.2",
                "Information Manager",
                "The Appointing Party's Information Manager reviews and approves every information delivery before it "
                "is accepted.",
            ),
            (
                "EIR-2.3",
                "BIM coordinator",
                "Each Appointed Party shall name one BIM coordinator within 10 working days of its appointment.",
            ),
            (
                "EIR-2.4",
                "Common Data Environment",
                "All information shall be exchanged through the project Common Data Environment, named SpreeCDE. "
                "Information sent by email is not accepted as a delivery.",
            ),
        ],
    ),
    (
        "3. Information Content",
        [
            (
                "EIR-3.1",
                "Level of information need",
                "At the technical design stage, every modelled element shall carry detailed geometry and the "
                "alphanumeric properties listed in EIR-3.2, EIR-3.3, EIR-3.4 and EIR-3.6. At the concept and developed "
                "design stages, only geometry and the MaterialCode property of EIR-3.3 are required.",
            ),
            (
                "EIR-3.2",
                "Fire rating",
                "Every wall, door and floor slab object shall carry the property FireRating_Minutes. Permitted values "
                "are the integers 0, 30, 60, 90 and 120.",
            ),
            (
                "EIR-3.3",
                "Material code",
                "Every wall and floor slab object shall carry the property MaterialCode, using the codes defined in "
                "Appendix A of the project classification list.",
            ),
            (
                "EIR-3.4",
                "Space data",
                "Every room object shall carry the properties RoomNumber, NetArea_m2 (two decimal places) and "
                "OccupancyType.",
            ),
            (
                "EIR-3.5",
                "Asset data for handover",
                "Every item of mechanical, electrical and plumbing equipment shall carry Manufacturer, ModelNumber, "
                "SerialNumber, InstallDate (format YYYY-MM-DD) and WarrantyEndDate (format YYYY-MM-DD). These "
                "properties are required at final handover only.",
            ),
            (
                "EIR-3.6",
                "Embodied carbon (new in Revision 3)",
                "From the technical design stage, every structural element shall carry the property GWP_kgCO2e, "
                "giving its global warming potential in kilograms of CO2 equivalent. Revision 2 did not require this "
                "property.",
            ),
            (
                "EIR-3.7",
                "Cost classification",
                "From the technical design stage, every element shall be classified to the third level of the "
                "DIN 276 cost groups, stored in the property CostGroup.",
            ),
            (
                "EIR-3.8",
                "Coordinate system",
                "All models shall use the coordinate reference system ETRS89 / UTM zone 33N (EPSG:25833) and share the "
                "project origin published in SpreeCDE.",
            ),
        ],
    ),
    (
        "4. Naming and File Formats",
        [
            (
                "EIR-4.1",
                "File naming pattern",
                "Every file shall be named with seven fields separated by hyphens: PROJECT-ORIGINATOR-ZONE-LEVEL-"
                "TYPE-ROLE-NUMBER. The PROJECT field is always SOC. Example: SOC-ABC-A-L02-M3-ARC-0001.",
            ),
            (
                "EIR-4.2",
                "Status codes",
                "Each file in SpreeCDE shall carry one status code: S1 (shared for coordination), S2 (shared for "
                "information), S3 (shared for review) or A (authorised for use).",
            ),
            (
                "EIR-4.3",
                "Revision codes",
                "Revisions before contract issue use the codes P01, P02, P03 and so on. Revisions after contract issue "
                "use the codes C01, C02, C03 and so on.",
            ),
            (
                "EIR-4.4",
                "Model formats",
                "Each model shall be delivered in its native format and as an IFC4 file using the Reference View "
                "model view definition.",
            ),
            ("EIR-4.5", "Drawing and document formats", "Drawings and documents shall be delivered as PDF/A-2b files."),
        ],
    ),
    (
        "5. Delivery Milestones",
        [
            ("EIR-5.1", "Concept design", "The concept design information delivery is due on 2026-06-30."),
            ("EIR-5.2", "Developed design", "The developed design information delivery is due on 2026-10-30."),
            (
                "EIR-5.3",
                "Technical design",
                "The technical design information delivery is due on 2027-02-26. It shall meet EIR-3.1 in full.",
            ),
            ("EIR-5.4", "Construction handover", "The as-built models are due on 2028-04-28."),
            (
                "EIR-5.5",
                "Final handover",
                "The asset information required by EIR-3.5 is due within 60 days after practical completion.",
            ),
            (
                "EIR-5.6",
                "Regular coordination upload",
                "A coordinated federated model shall be uploaded to SpreeCDE every 14 days, on a Thursday, by 17:00 "
                "Central European Time.",
            ),
        ],
    ),
    (
        "6. Quality Checks",
        [
            (
                "EIR-6.1",
                "Clash detection",
                "Before every upload from the technical design stage onward, the Appointed Party shall run clash "
                "detection. No hard clashes between structure and mechanical systems are permitted in a delivery.",
            ),
            (
                "EIR-6.2",
                "Property completeness",
                "At status S3, at least 98 percent of the required properties for each object class shall be filled "
                "in. At final handover, 100 percent shall be filled in.",
            ),
            (
                "EIR-6.3",
                "Naming compliance",
                "A file whose name does not follow EIR-4.1 shall be rejected automatically and shall not be reviewed.",
            ),
            (
                "EIR-6.4",
                "Review period",
                "The Information Manager shall review each delivery within 5 working days of receipt.",
            ),
            (
                "EIR-6.5",
                "Resubmission",
                "A rejected delivery shall be corrected and resubmitted within 10 working days of the rejection "
                "notice.",
            ),
            (
                "EIR-6.6",
                "Validation rule set",
                "IFC files shall be validated against the Appointing Party's rule set, version 2026.1, before "
                "acceptance.",
            ),
            (
                "EIR-6.7",
                "Information security",
                "All project models are classified as Internal. Access is limited to named users registered in "
                "SpreeCDE.",
            ),
        ],
    ),
]


def register_fonts() -> None:
    """Register the Vera fonts bundled with reportlab so they are embedded in the PDF."""
    pdfmetrics.registerFont(TTFont(FONT, "Vera.ttf"))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, "VeraBd.ttf"))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=FONT_BOLD, italic=FONT, boldItalic=FONT_BOLD)
    # reportlab otherwise adds the non-embedded Helvetica as a default font to every file, which PDF/A forbids.
    rl_config.canvas_basefontname = FONT


def make_pdfa(source: Path, target: Path) -> None:
    """Convert `source` to PDF/A-2b at `target`; raises if the written file fails validation."""
    with pikepdf.open(source) as pdf:
        for page in pdf.pages:
            # reportlab writes an empty page-transition dictionary that the PDF/A validator does not recognise.
            if "/Trans" in page.obj:
                del page.obj["/Trans"]
        pdfa.save(pdf, target, "2b")


def build(path: Path) -> int:
    """Write the EIR PDF/A-2b file to `path` and return the number of clauses written."""
    register_fonts()
    styles = getSampleStyleSheet()
    title = ParagraphStyle("T", parent=styles["Title"], fontName=FONT_BOLD, fontSize=20, spaceAfter=6)
    sub = ParagraphStyle("S", parent=styles["Normal"], fontName=FONT, fontSize=11, textColor="#444444", spaceAfter=10)
    note = ParagraphStyle(
        "N",
        parent=styles["Normal"],
        fontName=FONT,
        fontSize=9,
        leading=12,
        textColor="#8a1c1c",
        borderColor="#8a1c1c",
        borderWidth=0.6,
        borderPadding=6,
        spaceAfter=14,
    )
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontName=FONT_BOLD, fontSize=14, spaceBefore=14, spaceAfter=6)
    body = ParagraphStyle("B", parent=styles["Normal"], fontName=FONT, fontSize=10.5, leading=14, spaceAfter=8)

    draft = path.with_name(path.name + ".draft")
    doc = SimpleDocTemplate(
        str(draft),
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title="Employer's Information Requirements, Spreeblick Office Campus, Revision 3",
        author="Synthetic document for a university project",
    )

    def footer(canvas: Canvas, d: BaseDocTemplate) -> None:
        canvas.setFont(FONT, 8)
        canvas.drawString(MARGIN_X, 10 * mm, "SOC EIR Rev 3 | FICTIONAL, for teaching use")
        canvas.drawRightString(A4[0] - MARGIN_X, 10 * mm, f"Page {d.page}")

    s = [
        Paragraph("Employer's Information Requirements", title),
        Paragraph("Spreeblick Office Campus, Berlin | Revision 3 | 2026-03-01", sub),
        Paragraph(
            "<b>Synthetic document.</b> This EIR is fictional and was written for a university RAG "
            "project from public BIM principles. ISO 19650 is cited by name only; no text from the "
            "standard is reproduced. Under ISO 19650 these are also called exchange information "
            "requirements.",
            note,
        ),
    ]
    count = 0
    for name, clauses in SECTIONS:
        s.append(Paragraph(name, h1))
        for cid, head, text in clauses:
            s.append(Paragraph(f"<b>{cid} {head}.</b> {text}", body))
            count += 1
    try:
        doc.build(s, onFirstPage=footer, onLaterPages=footer)
        make_pdfa(draft, path)
    finally:
        draft.unlink(missing_ok=True)
    return count


def main() -> None:
    """Parse the command line and build the PDF."""
    parser = argparse.ArgumentParser(description="Build the synthetic EIR PDF.")
    parser.add_argument("output", type=Path, help="path of the PDF to write, for example data/Spreeblick_EIR_Rev3.pdf")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    print(f"clauses: {build(args.output)}")


if __name__ == "__main__":
    main()
