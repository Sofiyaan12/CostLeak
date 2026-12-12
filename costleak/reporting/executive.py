from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.graphics.shapes import Drawing, Rect, String

from costleak.api.services.serialization import serialize


NAVY = colors.HexColor("#0F172A")
BLUE = colors.HexColor("#0369A1")
SLATE = colors.HexColor("#475569")
BORDER = colors.HexColor("#CBD5E1")
LIGHT = colors.HexColor("#F1F5F9")
AMBER = colors.HexColor("#92400E")

RULE_NAMES = {
    "CL-001": "Duplicate payments",
    "CL-002": "Supplier overpayments",
    "CL-003": "Quantity anomalies",
    "CL-004": "Recurring redundancy",
}


def money(value, currency):
    if value is None:
        return "Unavailable"

    return f"{currency} {Decimal(str(value)):,.2f}"


def percentage(value):
    if value is None:
        return "Unavailable"

    return f"{Decimal(str(value)):.2f}%"


def generate_executive_pdf(session, analysis_id, currency, persistent_cases=None):
    result = session["result"]

    kpis = serialize(result.financial.kpis)

    kpi = next(
        (item for item in kpis if item["currency"] == currency),
        None,
    )

    if kpi is None:
        raise ValueError("Currency not available in this analysis.")

    findings = [
        item for item in serialize(result.analysis.findings)
        if item["currency"] == currency
    ]

    suppliers = [
        item for item in serialize(result.financial.suppliers)
        if item["currency"] == currency
    ]

    cases = [
        item for item in (persistent_cases if persistent_cases is not None else serialize(result.cases))
        if item["currency"] == currency
    ]

    historical = [
        item for item in cases
        if item["case_type"] == "historical"
    ]

    prospective = [
        item for item in cases
        if item["case_type"] == "prospective"
    ]

    suppliers.sort(
        key=lambda item: Decimal(item["reconciled_exposure"]),
        reverse=True,
    )

    counts = Counter(item["rule_id"] for item in findings)
    statuses = Counter(item["status"] for item in cases)

    verified = result.evidence.verify()

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=66,
        bottomMargin=52,
        title="CostLeak Executive Financial Report",
        author="CostLeak",
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="CLTitle",
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=29,
        textColor=NAVY,
        spaceAfter=12,
    ))

    styles.add(ParagraphStyle(
        name="CLHeading",
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=19,
        textColor=NAVY,
        spaceBefore=16,
        spaceAfter=10,
        keepWithNext=True,
    ))

    styles.add(ParagraphStyle(
        name="CLBody",
        fontName="Helvetica",
        fontSize=10,
        leading=15,
        textColor=SLATE,
        spaceAfter=8,
        splitLongWords=True,
    ))

    styles.add(ParagraphStyle(
        name="CLCell",
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=NAVY,
        splitLongWords=True,
    ))

    styles.add(ParagraphStyle(
        name="CLHeaderCell",
        parent=styles["CLCell"],
        fontName="Helvetica-Bold",
        textColor=colors.white,
    ))

    styles.add(ParagraphStyle(
        name="CLWarning",
        parent=styles["CLBody"],
        textColor=AMBER,
        backColor=colors.HexColor("#FFFBEB"),
        borderPadding=10,
        spaceBefore=8,
        spaceAfter=12,
    ))

    story = []

    def paragraph(text, style="CLBody"):
        story.append(
            Paragraph(escape(str(text)), styles[style])
        )

    def heading(text):
        paragraph(text, "CLHeading")

    def table(headers, rows, widths):
        data = [[
            Paragraph(escape(str(value)), styles["CLHeaderCell"])
            for value in headers
        ]]

        data.extend([
            [
                Paragraph(escape(str(value)), styles["CLCell"])
                for value in row
            ]
            for row in rows
        ])

        component = Table(
            data,
            colWidths=widths,
            repeatRows=1,
            hAlign="LEFT",
        )

        component.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, LIGHT]),
            ("LINEBELOW", (0, 0), (-1, 0), 1, BLUE),
            ("LINEBELOW", (0, 1), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ]))

        story.append(component)
        story.append(Spacer(1, 10))

    generated = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M UTC"
    )

    # PAGE 1: EXECUTIVE SUMMARY

    paragraph("Executive Financial Intelligence Report", "CLTitle")
    paragraph(f"Dataset: {session['dataset_name']}")
    paragraph(f"Reporting currency: {currency}")
    paragraph(f"Generated: {generated}")

    if session["is_demo"]:
        paragraph(
            "SYNTHETIC DEMONSTRATION - This report contains "
            "simulated financial transactions and does not "
            "represent actual business losses.",
            "CLWarning",
        )

    heading("01. Executive summary")

    table(
        ["Financial metric", "Value"],
        [
            ["Total paid expenditure",
             money(kpi["total_paid_spend"], currency)],
            ["Reconciled historical exposure",
             money(kpi["reconciled_exposure"], currency)],
            ["Historical exposure rate",
             percentage(kpi["exposure_rate_pct"])],
            ["Paid transactions", kpi["paid_transactions"]],
            ["Affected transactions", kpi["affected_transactions"]],
            ["Financial findings", len(findings)],
            ["Investigation cases", len(cases)],
        ],
        [290, 220],
    )

    heading("02. Financial reconciliation")

    table(
        ["Reconciliation metric", "Value"],
        [
            ["Raw historical exposure",
             money(kpi["raw_exposure"], currency)],
            ["Overlap adjustment",
             money(kpi["overlap_adjustment"], currency)],
            ["Reconciled historical exposure",
             money(kpi["reconciled_exposure"], currency)],
        ],
        [290, 220],
    )

    paragraph(
        "Reconciliation removes overlapping estimates to reduce "
        "double counting. Estimated exposure is not confirmed "
        "fraud, realized savings or recovered cash.",
        "CLWarning",
    )

    story.append(PageBreak())

    # PAGE 2: DETECTION ANALYSIS

    heading("03. Detection analysis")

    paragraph(
        "Distribution of financial findings for the selected "
        "reporting currency."
    )

    drawing = Drawing(510, 180)
    maximum = max(counts.values(), default=1) or 1

    for index, (rule, label) in enumerate(RULE_NAMES.items()):
        y = 145 - index * 40
        value = counts.get(rule, 0)

        drawing.add(String(
            0, y + 14, label,
            fontName="Helvetica",
            fontSize=10,
            fillColor=NAVY,
        ))

        drawing.add(String(
            505, y + 14, str(value),
            fontSize=10,
            textAnchor="end",
            fillColor=NAVY,
        ))

        drawing.add(Rect(
            0, y, 510, 8,
            fillColor=LIGHT,
            strokeColor=None,
        ))

        if value:
            drawing.add(Rect(
                0, y, 510 * value / maximum, 8,
                fillColor=BLUE,
                strokeColor=None,
            ))

    story.append(drawing)

    table(
        ["Detection rule", "Findings"],
        [
            [label, counts.get(rule, 0)]
            for rule, label in RULE_NAMES.items()
        ],
        [390, 120],
    )

    heading("04. Recurring expense analysis")

    table(
        ["Prospective metric", "Value"],
        [
            ["Redundancy candidates", counts.get("CL-004", 0)],
            ["Annualized review exposure",
             money(kpi["annualized_review_exposure"], currency)],
            ["Prospective investigation cases", len(prospective)],
        ],
        [290, 220],
    )

    paragraph(
        "Recurring redundancy represents potential future cost "
        "avoidance. It is separate from historical exposure and "
        "requires contract, usage and business-need verification."
    )

    story.append(PageBreak())

    # PAGE 3: SUPPLIER INTELLIGENCE

    heading("05. Supplier intelligence")

    affected = sum(
        item["affected_transactions"] > 0
        for item in suppliers
    )

    paragraph(
        f"Suppliers analyzed: {len(suppliers)}. "
        f"Suppliers associated with historical findings: {affected}."
    )

    paragraph("Top 10 suppliers ranked by reconciled historical exposure.")

    rows = [
        [
            item["entity_name"],
            money(item["paid_spend"], currency),
            money(item["reconciled_exposure"], currency),
            percentage(item["exposure_rate_pct"]),
        ]
        for item in suppliers[:10]
    ]

    table(
        ["Supplier", "Paid spend", "Exposure", "Rate"],
        rows or [["No suppliers", "-", "-", "-"]],
        [160, 135, 145, 70],
    )

    paragraph(
        "Supplier exposure is an analytical signal. It does not "
        "establish supplier misconduct or contractual liability.",
        "CLWarning",
    )

    story.append(PageBreak())

    # PAGE 4: INVESTIGATIONS AND RECOVERY

    heading("06. Investigation and recovery summary")

    table(
        ["Investigation metric", "Cases"],
        [
            ["Total cases", len(cases)],
            ["Historical cases", len(historical)],
            ["Prospective cases", len(prospective)],
            ["Pending", statuses.get("pending", 0)],
            ["Under review", statuses.get("under_review", 0)],
            ["Confirmed", statuses.get("confirmed", 0)],
            ["Rejected", statuses.get("rejected", 0)],
            ["Resolved", statuses.get("resolved", 0)],
        ],
        [390, 120],
    )

    def total_field(field):
        values = [item.get(field) for item in historical]

        if any(value is None for value in values):
            return None

        return sum(
            (Decimal(str(value)) for value in values),
            Decimal("0.00"),
        )

    confirmed = total_field("confirmed_amount")
    recovered = total_field("recovered_amount")

    outstanding = (
        confirmed - recovered
        if confirmed is not None
        and recovered is not None
        and confirmed >= recovered
        else None
    )

    table(
        ["Recovery metric", "Value"],
        [
            ["Confirmed amount", money(confirmed, currency)],
            ["Recorded recovery", money(recovered, currency)],
            ["Outstanding balance", money(outstanding, currency)],
        ],
        [290, 220],
    )

    paragraph(
        ("Recovery figures are simulated persistent demo records; no actual cash recovery is verified."
         if persistent_cases is not None else
         "Recovery figures are read-only analysis snapshots, not verified bank records."),
        "CLWarning",
    )

    story.append(PageBreak())

    # PAGE 5: INTEGRITY AND METHODOLOGY

    heading("07. Evidence integrity")

    table(
        ["Integrity metric", "Result"],
        [
            ["Evidence records (entire dataset)",
             len(result.evidence.records)],
            ["Registry verification",
             "Verified" if verified else "Failed"],
            ["Dataset transactions (all currencies)",
             result.transactions.height],
            ["Analysis execution time",
             f"{result.execution_time:.3f} seconds"],
        ],
        [290, 220],
    )

    paragraph("Analysis session ID:")
    paragraph(analysis_id)

    paragraph("Dataset fingerprint (SHA-256):")
    paragraph(result.evidence.dataset_hash)

    paragraph("Evidence registry fingerprint (SHA-256):")
    paragraph(result.evidence.registry_hash)

    paragraph(
        "Hash verification checks internal evidence consistency. "
        "It does not establish external authenticity or verify "
        "the persistent workflow audit chain."
    )

    heading("08. Methodology and limitations")

    for text in [
        "Duplicate payments: exact matching of eligible payment records.",
        "Supplier overpayments: internal median unit-price benchmarking.",
        "Quantity anomalies: robust statistical comparison using "
        "median, MAD and interquartile-range methods.",
        "Recurring redundancy: detection of potentially overlapping "
        "recurring commitments.",
        "Financial reconciliation: adjustment of overlapping "
        "historical exposure estimates.",
        "Currency handling: independent reporting by currency; "
        "no foreign-exchange conversion is performed.",
        "Human oversight: all findings require contextual review "
        "before financial or operational decisions.",
    ]:
        paragraph(text)

    def decorate(canvas, document):
        width, height = A4

        canvas.setFillColor(NAVY)
        canvas.rect(0, height - 40, width, 40, fill=1, stroke=0)

        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 12)
        canvas.drawString(42, height - 25, "CostLeak")

        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(
            width - 42,
            height - 25,
            "FINANCIAL INTELLIGENCE",
        )

        canvas.setStrokeColor(BORDER)
        canvas.line(42, 38, width - 42, 38)

        canvas.setFillColor(SLATE)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(
            42, 24, "Confidential | Generated locally by CostLeak"
        )
        canvas.drawRightString(
            width - 42, 24, f"Page {document.page}"
        )

    doc.build(
        story,
        onFirstPage=decorate,
        onLaterPages=decorate,
    )

    return buffer.getvalue()
