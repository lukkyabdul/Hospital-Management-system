"""
pdf_generator.py — ReportLab PDF generation for HMS (Hospital Management System)
Provides two public functions:
  - generate_bill_pdf(bill_data: dict) -> bytes
  - generate_prescription_pdf(prescription_data: dict) -> bytes
"""

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
    HRFlowable,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# ---------------------------------------------------------------------------
# Shared colour palette
# ---------------------------------------------------------------------------
BRAND_BLUE = colors.HexColor("#1A73E8")
BRAND_DARK = colors.HexColor("#1C2B4B")
LIGHT_GREY = colors.HexColor("#F3F6FA")
MID_GREY = colors.HexColor("#B0BEC5")
SUCCESS_GREEN = colors.HexColor("#2E7D32")
WARNING_ORANGE = colors.HexColor("#E65100")
WHITE = colors.white
BLACK = colors.black


# ---------------------------------------------------------------------------
# Helper: build a shared style registry
# ---------------------------------------------------------------------------
def _build_styles():
    base = getSampleStyleSheet()

    styles = {
        "hospital_name": ParagraphStyle(
            "hospital_name",
            parent=base["Title"],
            fontSize=18,
            textColor=BRAND_DARK,
            spaceAfter=2,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        ),
        "tagline": ParagraphStyle(
            "tagline",
            parent=base["Normal"],
            fontSize=9,
            textColor=BRAND_BLUE,
            spaceAfter=2,
            alignment=TA_CENTER,
            fontName="Helvetica-Oblique",
        ),
        "section_header": ParagraphStyle(
            "section_header",
            parent=base["Normal"],
            fontSize=11,
            textColor=WHITE,
            spaceBefore=10,
            spaceAfter=4,
            fontName="Helvetica-Bold",
            leftIndent=6,
        ),
        "field_label": ParagraphStyle(
            "field_label",
            parent=base["Normal"],
            fontSize=9,
            textColor=colors.HexColor("#607D8B"),
            fontName="Helvetica-Bold",
        ),
        "field_value": ParagraphStyle(
            "field_value",
            parent=base["Normal"],
            fontSize=9,
            textColor=BRAND_DARK,
            fontName="Helvetica",
        ),
        "normal": ParagraphStyle(
            "normal_custom",
            parent=base["Normal"],
            fontSize=9,
            textColor=BRAND_DARK,
            fontName="Helvetica",
        ),
        "small": ParagraphStyle(
            "small",
            parent=base["Normal"],
            fontSize=8,
            textColor=colors.HexColor("#607D8B"),
            fontName="Helvetica",
        ),
        "total_label": ParagraphStyle(
            "total_label",
            parent=base["Normal"],
            fontSize=11,
            textColor=BRAND_DARK,
            fontName="Helvetica-Bold",
            alignment=TA_RIGHT,
        ),
        "total_value": ParagraphStyle(
            "total_value",
            parent=base["Normal"],
            fontSize=12,
            textColor=BRAND_BLUE,
            fontName="Helvetica-Bold",
        ),
        "footer": ParagraphStyle(
            "footer",
            parent=base["Normal"],
            fontSize=8,
            textColor=MID_GREY,
            alignment=TA_CENTER,
            fontName="Helvetica-Oblique",
        ),
        "diagnosis_text": ParagraphStyle(
            "diagnosis_text",
            parent=base["Normal"],
            fontSize=9,
            textColor=BRAND_DARK,
            fontName="Helvetica",
            leftIndent=12,
            spaceAfter=4,
        ),
    }
    return styles


# ---------------------------------------------------------------------------
# Helper: hospital header block (shared by both PDFs)
# ---------------------------------------------------------------------------
def _hospital_header(styles):
    elements = []
    elements.append(
        Paragraph("City General Hospital", styles["hospital_name"])
    )
    elements.append(
        Paragraph(
            "Smart Systems for Smarter Healthcare",
            styles["tagline"],
        )
    )
    elements.append(
        Paragraph(
            "123, Healthcare Avenue, MedCity – 400001 &nbsp;|&nbsp; "
            "Ph: +91-22-1234-5678 &nbsp;|&nbsp; info@citygeneralhospital.in",
            styles["small"],
        )
    )
    elements.append(Spacer(1, 0.3 * cm))
    elements.append(
        HRFlowable(
            width="100%",
            thickness=2,
            color=BRAND_BLUE,
            spaceAfter=6,
        )
    )
    return elements


# ---------------------------------------------------------------------------
# Helper: coloured section banner
# ---------------------------------------------------------------------------
def _section_banner(title, styles, page_width, bg_color=BRAND_DARK):
    banner_data = [[Paragraph(title, styles["section_header"])]]
    banner_table = Table(banner_data, colWidths=[page_width])
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg_color),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("BOX", (0, 0), (-1, -1), 0, WHITE),
            ]
        )
    )
    return banner_table


# ---------------------------------------------------------------------------
# Helper: two-column info grid
# ---------------------------------------------------------------------------
def _info_grid(rows, styles, page_width):
    """
    rows: list of (label, value) pairs; laid out as a 4-column table
    (label | value | label | value) for compact 2-per-line display.
    """
    col_w = page_width / 4
    table_data = []
    for i in range(0, len(rows), 2):
        left_label, left_val = rows[i]
        if i + 1 < len(rows):
            right_label, right_val = rows[i + 1]
        else:
            right_label, right_val = "", ""
        table_data.append(
            [
                Paragraph(left_label, styles["field_label"]),
                Paragraph(str(left_val), styles["field_value"]),
                Paragraph(right_label, styles["field_label"]),
                Paragraph(str(right_val), styles["field_value"]),
            ]
        )

    grid = Table(table_data, colWidths=[col_w] * 4)
    grid.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [WHITE, LIGHT_GREY]),
            ]
        )
    )
    return grid


# ===========================================================================
# 1. generate_bill_pdf
# ===========================================================================

def generate_bill_pdf(bill_data: dict) -> bytes:
    """
    Generate a hospital billing PDF.

    Expected keys in bill_data (all optional with defaults):
        patient_name, patient_id, age, gender, ward,
        appointment_date, doctor_name, department,
        consultation_fee, lab_charges, misc_charges,
        payment_mode, payment_status,
        bill_number, bill_date
    Returns:
        bytes — raw PDF content.
    """
    buffer = BytesIO()

    # Page layout
    PAGE_W, PAGE_H = A4
    LEFT_MARGIN = RIGHT_MARGIN = 1.8 * cm
    TOP_MARGIN = BOTTOM_MARGIN = 1.5 * cm
    CONTENT_WIDTH = PAGE_W - LEFT_MARGIN - RIGHT_MARGIN

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title="Hospital Bill",
    )

    styles = _build_styles()
    elements = []

    # -- Header ----------------------------------------------------------------
    elements += _hospital_header(styles)

    # Bill title + bill number row
    bill_no = bill_data.get("bill_number", "BL-000001")
    bill_date = bill_data.get("bill_date", "N/A")
    title_data = [
        [
            Paragraph(
                "<font size='14'><b>PATIENT BILL / INVOICE</b></font>",
                ParagraphStyle("t", alignment=TA_LEFT, fontName="Helvetica-Bold", fontSize=14, textColor=BRAND_DARK),
            ),
            Paragraph(
                f"<b>Bill No:</b> {bill_no}<br/><b>Date:</b> {bill_date}",
                ParagraphStyle("r", alignment=TA_RIGHT, fontName="Helvetica", fontSize=9, textColor=BRAND_DARK),
            ),
        ]
    ]
    title_table = Table(title_data, colWidths=[CONTENT_WIDTH * 0.6, CONTENT_WIDTH * 0.4])
    title_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    elements.append(title_table)
    elements.append(Spacer(1, 0.3 * cm))

    # -- Patient Information ---------------------------------------------------
    elements.append(_section_banner("PATIENT INFORMATION", styles, CONTENT_WIDTH))
    elements.append(Spacer(1, 0.15 * cm))

    patient_rows = [
        ("Patient Name:", bill_data.get("patient_name", "N/A")),
        ("Patient ID:", bill_data.get("patient_id", "N/A")),
        ("Age / Gender:", f"{bill_data.get('age', 'N/A')} / {bill_data.get('gender', 'N/A')}"),
        ("Ward / Room:", bill_data.get("ward", "N/A")),
        ("Appointment Date:", bill_data.get("appointment_date", "N/A")),
        ("Doctor:", bill_data.get("doctor_name", "N/A")),
        ("Department:", bill_data.get("department", "N/A")),
        ("Ref. Doctor:", bill_data.get("ref_doctor", "—")),
    ]
    elements.append(_info_grid(patient_rows, styles, CONTENT_WIDTH))
    elements.append(Spacer(1, 0.4 * cm))

    # -- Itemised Charges ------------------------------------------------------
    elements.append(_section_banner("ITEMISED CHARGES", styles, CONTENT_WIDTH, bg_color=BRAND_BLUE))
    elements.append(Spacer(1, 0.15 * cm))

    consultation_fee = float(bill_data.get("consultation_fee", 0))
    lab_charges = float(bill_data.get("lab_charges", 0))
    misc_charges = float(bill_data.get("misc_charges", 0))
    subtotal = consultation_fee + lab_charges + misc_charges
    gst_rate = 0.18
    gst_amount = round(subtotal * gst_rate, 2)
    total = round(subtotal + gst_amount, 2)

    def rupee(val):
        return f"\u20b9 {val:,.2f}"

    charge_header = ["#", "Description", "Amount (₹)"]
    charge_rows = [
        ["1", "Consultation Fee", rupee(consultation_fee)],
        ["2", "Lab Charges", rupee(lab_charges)],
        ["3", "Miscellaneous Charges", rupee(misc_charges)],
        ["", "Sub-Total", rupee(subtotal)],
        ["", f"GST @ 18%", rupee(gst_amount)],
        ["", "TOTAL AMOUNT DUE", rupee(total)],
    ]

    col_widths_charges = [
        CONTENT_WIDTH * 0.08,
        CONTENT_WIDTH * 0.60,
        CONTENT_WIDTH * 0.32,
    ]
    charge_table_data = [charge_header] + charge_rows
    charge_table = Table(charge_table_data, colWidths=col_widths_charges)
    charge_table.setStyle(
        TableStyle(
            [
                # Header row
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_DARK),
                ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
                ("TOPPADDING", (0, 0), (-1, 0), 7),
                # Data rows
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
                ("ALIGN", (0, 1), (0, -1), "CENTER"),
                ("ALIGN", (2, 1), (2, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
                ("TOPPADDING", (0, 1), (-1, -1), 5),
                ("RIGHTPADDING", (2, 0), (2, -1), 8),
                # Alternating row colours (data rows only)
                ("ROWBACKGROUNDS", (0, 1), (-1, -4), [WHITE, LIGHT_GREY]),
                # Sub-total separator
                ("LINEABOVE", (0, -3), (-1, -3), 1, MID_GREY),
                ("FONTNAME", (0, -3), (-1, -3), "Helvetica-Bold"),
                ("BACKGROUND", (0, -3), (-1, -3), LIGHT_GREY),
                # GST row
                ("FONTNAME", (0, -2), (-1, -2), "Helvetica"),
                ("BACKGROUND", (0, -2), (-1, -2), LIGHT_GREY),
                # Total row
                ("BACKGROUND", (0, -1), (-1, -1), BRAND_DARK),
                ("TEXTCOLOR", (0, -1), (-1, -1), WHITE),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, -1), (-1, -1), 11),
                ("LINEABOVE", (0, -1), (-1, -1), 1.5, BRAND_BLUE),
                # Outer border
                ("BOX", (0, 0), (-1, -1), 1, MID_GREY),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, MID_GREY),
            ]
        )
    )
    elements.append(charge_table)
    elements.append(Spacer(1, 0.4 * cm))

    # -- Payment Info ----------------------------------------------------------
    elements.append(_section_banner("PAYMENT DETAILS", styles, CONTENT_WIDTH, bg_color=colors.HexColor("#37474F")))
    elements.append(Spacer(1, 0.15 * cm))

    payment_mode = bill_data.get("payment_mode", "Cash")
    payment_status = bill_data.get("payment_status", "Pending").upper()

    if payment_status == "PAID":
        badge_bg = SUCCESS_GREEN
        badge_text = "✔  PAID"
    elif payment_status in ("PARTIAL", "PARTIALLY PAID"):
        badge_bg = WARNING_ORANGE
        badge_text = "⚠  PARTIALLY PAID"
    else:
        badge_bg = colors.HexColor("#C62828")
        badge_text = "✖  UNPAID / PENDING"

    badge_style = ParagraphStyle(
        "badge",
        fontSize=10,
        textColor=WHITE,
        fontName="Helvetica-Bold",
        alignment=TA_CENTER,
    )

    payment_data = [
        [
            Paragraph(f"<b>Payment Mode:</b> {payment_mode}", styles["normal"]),
            Paragraph(badge_text, badge_style),
        ]
    ]
    payment_table = Table(
        payment_data, colWidths=[CONTENT_WIDTH * 0.65, CONTENT_WIDTH * 0.35]
    )
    payment_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (1, 0), (1, 0), badge_bg),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("BOX", (0, 0), (-1, -1), 0.5, MID_GREY),
            ]
        )
    )
    elements.append(payment_table)
    elements.append(Spacer(1, 0.6 * cm))

    # -- Signature & Footer ----------------------------------------------------
    sig_data = [
        [
            Paragraph("Patient / Authorised Signatory", styles["small"]),
            Paragraph("Cashier / Billing Officer", styles["small"]),
            Paragraph("Hospital Seal", styles["small"]),
        ],
        [
            Paragraph("________________________", styles["normal"]),
            Paragraph("________________________", styles["normal"]),
            Paragraph("________________________", styles["normal"]),
        ],
    ]
    sig_table = Table(sig_data, colWidths=[CONTENT_WIDTH / 3] * 3)
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(sig_table)
    elements.append(Spacer(1, 0.4 * cm))
    elements.append(
        HRFlowable(width="100%", thickness=0.5, color=MID_GREY, spaceAfter=4)
    )
    elements.append(
        Paragraph(
            "This is a computer-generated document. No physical signature is required. "
            "For queries, contact billing@citygeneralhospital.in | Helpline: 1800-XXX-XXXX",
            styles["footer"],
        )
    )

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


# ===========================================================================
# 2. generate_prescription_pdf
# ===========================================================================

def generate_prescription_pdf(prescription_data: dict) -> bytes:
    """
    Generate a medical prescription PDF.

    Expected keys in prescription_data (all optional with defaults):
        patient_name, patient_id, age, gender, blood_group, contact,
        doctor_name, doctor_qualification, doctor_reg_no, department,
        prescription_date, diagnosis,
        medicines  -> list of dicts with keys: name, dosage, frequency, duration
        lab_tests  -> list of str
        follow_up_date, notes
    Returns:
        bytes — raw PDF content.
    """
    buffer = BytesIO()

    PAGE_W, PAGE_H = A4
    LEFT_MARGIN = RIGHT_MARGIN = 1.8 * cm
    TOP_MARGIN = BOTTOM_MARGIN = 1.5 * cm
    CONTENT_WIDTH = PAGE_W - LEFT_MARGIN - RIGHT_MARGIN

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=LEFT_MARGIN,
        rightMargin=RIGHT_MARGIN,
        topMargin=TOP_MARGIN,
        bottomMargin=BOTTOM_MARGIN,
        title="Prescription",
    )

    styles = _build_styles()
    elements = []

    # -- Header ----------------------------------------------------------------
    elements += _hospital_header(styles)

    # Prescription title + Rx number
    rx_no = prescription_data.get("rx_number", "RX-000001")
    rx_date = prescription_data.get("prescription_date", "N/A")
    title_data = [
        [
            Paragraph(
                "<font size='14'><b>MEDICAL PRESCRIPTION</b></font>",
                ParagraphStyle("t2", alignment=TA_LEFT, fontName="Helvetica-Bold", fontSize=14, textColor=BRAND_DARK),
            ),
            Paragraph(
                f"<b>Rx No:</b> {rx_no}<br/><b>Date:</b> {rx_date}",
                ParagraphStyle("r2", alignment=TA_RIGHT, fontName="Helvetica", fontSize=9, textColor=BRAND_DARK),
            ),
        ]
    ]
    title_table = Table(title_data, colWidths=[CONTENT_WIDTH * 0.6, CONTENT_WIDTH * 0.4])
    title_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    elements.append(title_table)
    elements.append(Spacer(1, 0.3 * cm))

    # -- Patient Demographics --------------------------------------------------
    elements.append(_section_banner("PATIENT INFORMATION", styles, CONTENT_WIDTH))
    elements.append(Spacer(1, 0.15 * cm))

    patient_rows = [
        ("Patient Name:", prescription_data.get("patient_name", "N/A")),
        ("Patient ID:", prescription_data.get("patient_id", "N/A")),
        ("Age:", prescription_data.get("age", "N/A")),
        ("Gender:", prescription_data.get("gender", "N/A")),
        ("Blood Group:", prescription_data.get("blood_group", "N/A")),
        ("Contact:", prescription_data.get("contact", "N/A")),
    ]
    elements.append(_info_grid(patient_rows, styles, CONTENT_WIDTH))
    elements.append(Spacer(1, 0.3 * cm))

    # -- Doctor Information ----------------------------------------------------
    elements.append(
        _section_banner("ATTENDING PHYSICIAN", styles, CONTENT_WIDTH, bg_color=BRAND_BLUE)
    )
    elements.append(Spacer(1, 0.15 * cm))

    doctor_rows = [
        ("Doctor Name:", prescription_data.get("doctor_name", "N/A")),
        ("Qualification:", prescription_data.get("doctor_qualification", "N/A")),
        ("Reg. No.:", prescription_data.get("doctor_reg_no", "N/A")),
        ("Department:", prescription_data.get("department", "N/A")),
    ]
    elements.append(_info_grid(doctor_rows, styles, CONTENT_WIDTH))
    elements.append(Spacer(1, 0.3 * cm))

    # -- Diagnosis -------------------------------------------------------------
    elements.append(
        _section_banner("DIAGNOSIS", styles, CONTENT_WIDTH, bg_color=colors.HexColor("#37474F"))
    )
    elements.append(Spacer(1, 0.15 * cm))

    diagnosis = prescription_data.get("diagnosis", "N/A")
    if isinstance(diagnosis, list):
        diagnosis_text = "<br/>".join(f"• {d}" for d in diagnosis)
    else:
        diagnosis_text = str(diagnosis)
    elements.append(Paragraph(diagnosis_text, styles["diagnosis_text"]))
    elements.append(Spacer(1, 0.3 * cm))

    # -- Medicines Table -------------------------------------------------------
    elements.append(
        _section_banner("PRESCRIBED MEDICINES  (Rx)", styles, CONTENT_WIDTH, bg_color=BRAND_DARK)
    )
    elements.append(Spacer(1, 0.15 * cm))

    med_header = ["#", "Medicine Name", "Dosage", "Frequency", "Duration"]
    medicines = prescription_data.get("medicines", [])
    med_rows = []
    for idx, med in enumerate(medicines, start=1):
        med_rows.append(
            [
                str(idx),
                med.get("name", "N/A"),
                med.get("dosage", "N/A"),
                med.get("frequency", "N/A"),
                med.get("duration", "N/A"),
            ]
        )

    if not med_rows:
        med_rows = [["—", "No medicines prescribed", "—", "—", "—"]]

    med_col_widths = [
        CONTENT_WIDTH * 0.06,
        CONTENT_WIDTH * 0.34,
        CONTENT_WIDTH * 0.16,
        CONTENT_WIDTH * 0.26,
        CONTENT_WIDTH * 0.18,
    ]
    med_table_data = [med_header] + med_rows
    med_table = Table(med_table_data, colWidths=med_col_widths)
    med_table.setStyle(
        TableStyle(
            [
                # Header
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_DARK),
                ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("ALIGN", (0, 0), (-1, 0), "CENTER"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                # Data
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 9),
                ("ALIGN", (0, 1), (0, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
                ("TOPPADDING", (0, 1), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GREY]),
                ("BOX", (0, 0), (-1, -1), 1, MID_GREY),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, MID_GREY),
            ]
        )
    )
    elements.append(med_table)
    elements.append(Spacer(1, 0.3 * cm))

    # -- Lab Tests Recommended -------------------------------------------------
    lab_tests = prescription_data.get("lab_tests", [])
    if lab_tests:
        elements.append(
            _section_banner(
                "LABORATORY / DIAGNOSTIC TESTS RECOMMENDED",
                styles,
                CONTENT_WIDTH,
                bg_color=colors.HexColor("#0288D1"),
            )
        )
        elements.append(Spacer(1, 0.15 * cm))
        lab_items = "    •    ".join(lab_tests)
        elements.append(Paragraph(f"• {lab_items}", styles["diagnosis_text"]))
        elements.append(Spacer(1, 0.3 * cm))

    # -- Additional Notes ------------------------------------------------------
    notes = prescription_data.get("notes", "")
    if notes:
        elements.append(
            _section_banner(
                "ADDITIONAL NOTES / INSTRUCTIONS",
                styles,
                CONTENT_WIDTH,
                bg_color=colors.HexColor("#558B2F"),
            )
        )
        elements.append(Spacer(1, 0.1 * cm))
        elements.append(Paragraph(str(notes), styles["diagnosis_text"]))
        elements.append(Spacer(1, 0.3 * cm))

    # -- Follow-up -------------------------------------------------------------
    follow_up = prescription_data.get("follow_up_date", "As advised")
    followup_data = [
        [
            Paragraph(
                f"<b>Follow-Up Date:</b>  {follow_up}",
                ParagraphStyle(
                    "fu",
                    fontSize=10,
                    textColor=BRAND_DARK,
                    fontName="Helvetica-Bold",
                    alignment=TA_LEFT,
                ),
            )
        ]
    ]
    followup_table = Table(followup_data, colWidths=[CONTENT_WIDTH])
    followup_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("BOX", (0, 0), (-1, -1), 0.5, MID_GREY),
            ]
        )
    )
    elements.append(followup_table)
    elements.append(Spacer(1, 0.6 * cm))

    # -- Doctor Signature Line -------------------------------------------------
    doctor_name = prescription_data.get("doctor_name", "Doctor")
    doctor_qual = prescription_data.get("doctor_qualification", "")
    doctor_reg = prescription_data.get("doctor_reg_no", "")

    sig_data = [
        [
            Paragraph("", styles["normal"]),
            Paragraph(
                f"<b>{doctor_name}</b><br/>{doctor_qual}<br/>Reg. No.: {doctor_reg}",
                ParagraphStyle(
                    "ds",
                    fontSize=9,
                    textColor=BRAND_DARK,
                    fontName="Helvetica",
                    alignment=TA_CENTER,
                ),
            ),
        ],
        [
            Paragraph("Patient's Signature: ___________________", styles["small"]),
            Paragraph("________________________", styles["small"]),
        ],
        [
            Paragraph("", styles["normal"]),
            Paragraph("Doctor's Signature & Stamp", styles["small"]),
        ],
    ]
    sig_table = Table(
        sig_data,
        colWidths=[CONTENT_WIDTH * 0.5, CONTENT_WIDTH * 0.5],
    )
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
                ("ALIGN", (0, 1), (0, 1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("LINEABOVE", (1, 1), (1, 1), 1, BRAND_DARK),
            ]
        )
    )
    elements.append(sig_table)
    elements.append(Spacer(1, 0.4 * cm))

    # -- Footer ----------------------------------------------------------------
    elements.append(
        HRFlowable(width="100%", thickness=0.5, color=MID_GREY, spaceAfter=4)
    )
    elements.append(
        Paragraph(
            "This prescription is valid for 30 days from the date of issue. "
            "Issued by City General Hospital — Smart Systems for Smarter Healthcare. "
            "For emergencies call: 1800-XXX-XXXX",
            styles["footer"],
        )
    )

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


# ===========================================================================
# Quick smoke-test (run directly: python pdf_generator.py)
# ===========================================================================
if __name__ == "__main__":
    import os

    # --- Bill PDF ---
    bill_sample = {
        "bill_number": "BL-2024-0042",
        "bill_date": "24-Nov-2024",
        "patient_name": "Ramesh Kumar",
        "patient_id": "P-10987",
        "age": "45",
        "gender": "Male",
        "ward": "General Ward - Bed 12",
        "appointment_date": "24-Nov-2024",
        "doctor_name": "Dr. Priya Sharma",
        "department": "Internal Medicine",
        "ref_doctor": "Dr. Anand Mehta",
        "consultation_fee": 800,
        "lab_charges": 1500,
        "misc_charges": 300,
        "payment_mode": "UPI / PhonePe",
        "payment_status": "Paid",
    }
    bill_bytes = generate_bill_pdf(bill_sample)
    out_bill = os.path.join(os.path.dirname(__file__), "sample_bill.pdf")
    with open(out_bill, "wb") as f:
        f.write(bill_bytes)
    print(f"Bill PDF written → {out_bill} ({len(bill_bytes):,} bytes)")

    # --- Prescription PDF ---
    prescription_sample = {
        "rx_number": "RX-2024-0099",
        "prescription_date": "24-Nov-2024",
        "patient_name": "Ramesh Kumar",
        "patient_id": "P-10987",
        "age": "45",
        "gender": "Male",
        "blood_group": "B+",
        "contact": "+91-98765-43210",
        "doctor_name": "Dr. Priya Sharma",
        "doctor_qualification": "MBBS, MD (Internal Medicine)",
        "doctor_reg_no": "MCI-2019-56789",
        "department": "Internal Medicine",
        "diagnosis": [
            "Type 2 Diabetes Mellitus (E11)",
            "Hypertension — Stage 1 (I10)",
            "Vitamin D Deficiency (E55.9)",
        ],
        "medicines": [
            {
                "name": "Metformin 500 mg",
                "dosage": "1 tablet",
                "frequency": "Twice daily (after meals)",
                "duration": "90 days",
            },
            {
                "name": "Amlodipine 5 mg",
                "dosage": "1 tablet",
                "frequency": "Once daily (morning)",
                "duration": "90 days",
            },
            {
                "name": "Vitamin D3 60K IU",
                "dosage": "1 sachet",
                "frequency": "Once weekly",
                "duration": "8 weeks",
            },
            {
                "name": "Pantoprazole 40 mg",
                "dosage": "1 tablet",
                "frequency": "Once daily (before breakfast)",
                "duration": "30 days",
            },
        ],
        "lab_tests": [
            "HbA1c",
            "Fasting Blood Sugar (FBS)",
            "Lipid Profile",
            "Serum Vitamin D (25-OH)",
            "Kidney Function Test (KFT)",
        ],
        "notes": (
            "• Maintain a low-carb, low-sodium diet.\n"
            "• 30 minutes brisk walk daily.\n"
            "• Monitor BP at home twice a day and log readings.\n"
            "• Avoid OTC NSAIDs without consultation."
        ),
        "follow_up_date": "24-Dec-2024",
    }
    rx_bytes = generate_prescription_pdf(prescription_sample)
    out_rx = os.path.join(os.path.dirname(__file__), "sample_prescription.pdf")
    with open(out_rx, "wb") as f:
        f.write(rx_bytes)
    print(f"Prescription PDF written → {out_rx} ({len(rx_bytes):,} bytes)")
