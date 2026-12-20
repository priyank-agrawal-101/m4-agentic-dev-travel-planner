"""Printable itinerary generated only from a stored, authoritative planning result."""

from collections import defaultdict
from decimal import Decimal
from html import escape
from io import BytesIO
from pathlib import Path
from threading import Lock

import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Flowable,
    KeepTogether,
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)

from dubai_planner.domain.itinerary import ScheduledStop, TransitLeg
from dubai_planner.domain.result import PlanningResult
from dubai_planner.domain.review import ValidationIssue

_FONT_LOCK = Lock()
INK = colors.HexColor("#183c39")
TEAL = colors.HexColor("#18594e")
SAND = colors.HexColor("#f7f4ee")
LINE = colors.HexColor("#dedfd6")


def _fonts() -> None:
    # ReportLab ships these TrueType fonts on every supported platform, including Linux.
    with _FONT_LOCK:
        if "DubaiSans" not in pdfmetrics.getRegisteredFontNames():
            directory = Path(reportlab.__file__).parent / "fonts"
            pdfmetrics.registerFont(TTFont("DubaiSans", str(directory / "Vera.ttf")))
            pdfmetrics.registerFont(TTFont("DubaiSansBold", str(directory / "VeraBd.ttf")))


def _text(value: str) -> str:
    value = value.translate(str.maketrans({"–": "-", "—": "-", "‑": "-", "→": "to", "×": "x"}))
    return escape("".join(c for c in value if c >= " " or c in "\n\t")).replace("\n", "<br/>")


def export_pdf(result: PlanningResult) -> bytes:
    _fonts()
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=42,
        leftMargin=42,
        topMargin=52,
        bottomMargin=44,
        title="Dubai itinerary",
        author="Dubai, at your pace",
        invariant=1,
    )
    styles = {
        "body": ParagraphStyle(
            "body",
            fontName="DubaiSans",
            fontSize=9,
            leading=13,
            textColor=INK,
            spaceAfter=7,
            splitLongWords=True,
        ),
        "small": ParagraphStyle(
            "small",
            fontName="DubaiSans",
            fontSize=7.5,
            leading=11,
            textColor=INK,
            spaceAfter=5,
            splitLongWords=True,
        ),
        "heading": ParagraphStyle(
            "heading",
            fontName="DubaiSansBold",
            fontSize=16,
            leading=21,
            textColor=TEAL,
            spaceBefore=12,
            spaceAfter=10,
            keepWithNext=True,
        ),
        "title": ParagraphStyle(
            "title",
            fontName="DubaiSansBold",
            fontSize=26,
            leading=32,
            textColor=TEAL,
            spaceAfter=16,
        ),
    }
    story: list[Flowable] = []

    def paragraph(value: str, style: str = "body") -> Paragraph:
        return Paragraph(_text(value), styles[style])

    def add(value: str, style: str = "body") -> None:
        story.append(paragraph(value, style))

    def table(rows: list[list[str]], widths: list[float]) -> None:
        data = [[paragraph(cell, "small") for cell in row] for row in rows]
        value = LongTable(data, colWidths=widths, repeatRows=1, splitInRow=1, hAlign="LEFT")
        value.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SAND),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SAND]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.6, LINE),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        story.extend((value, Spacer(1, 12)))

    def page_footer(canvas: Canvas, doc: SimpleDocTemplate) -> None:
        canvas.saveState()
        canvas.setFont("DubaiSans", 7)
        canvas.setFillColor(INK)
        canvas.drawString(42, A4[1] - 30, "DUBAI, AT YOUR PACE | TRAVEL ITINERARY")
        canvas.drawString(42, 24, "AED party costs | Estimates, not bookings | Asia/Dubai")
        canvas.drawRightString(A4[0] - 42, 24, f"Page {doc.page}")
        canvas.restoreState()

    add("Your Dubai itinerary", "title")
    add(f"Status: {result.status.value.replace('_', ' ')}")
    add(
        f"Run: {result.run_id}\nSchema: {result.schema_version} | "
        f"Dataset: {result.dataset_version or 'unknown'}",
        "small",
    )
    add("Source-aware estimates. Confirm opening hours, availability and prices before travel.")
    if result.requirements:
        req = result.requirements
        add(
            f"{req.duration_days} days | {req.travelers} travelers | "
            f"Party budget AED {req.total_budget_aed:,.2f}"
        )
        add(f"Pace: {req.pace.value} | Flights excluded | Timezone: {result.timezone}", "small")
        if req.interests:
            add("Interests: " + ", ".join(i.value.replace("_", " ") for i in req.interests))
        if req.hard_constraints:
            add("Must-haves: " + "; ".join(req.hard_constraints))
        if req.soft_preferences:
            add("Preferences: " + "; ".join(req.soft_preferences))
    if result.failure:
        add("Planning issue", "heading")
        add(f"{result.failure.code.value}: {result.failure.message}")
    if result.accommodation:
        stay = result.accommodation
        add("Accommodation", "heading")
        add(
            f"{stay.option.name}\nArea: {stay.option.area_id.replace('_', ' ')} | "
            f"{stay.rooms} room(s), {stay.nights} night(s)"
        )
        add(
            "Room and fee allowances are estimates. "
            "This is an area recommendation, not a reservation.",
            "small",
        )
    if result.budget:
        budget = result.budget
        add("Whole-party budget (AED)", "heading")
        table(
            [
                ["Category", "Low", "High"],
                *[
                    [
                        c.category.value.replace("_", " ").title(),
                        f"{c.amount.low:,.2f}",
                        f"{c.amount.high:,.2f}",
                    ]
                    for c in budget.categories
                ],
            ],
            [271, 120, 120],
        )
        add(
            f"Subtotal: AED {budget.subtotal.low:,.2f} - {budget.subtotal.high:,.2f}\n"
            f"Contingency: AED {budget.contingency_aed:,.2f}\n"
            f"Conservative total: AED {budget.planning_total_aed:,.2f}\n"
            f"Remaining budget: AED {budget.remaining_aed:,.2f}"
        )
    costs = {line.cost_line_id: line for line in result.cost_lines}

    def cost_label(ids: tuple[str, ...], *, activity: bool = False) -> str:
        if not ids:
            return "Not priced" if activity else "-"
        if any(key not in costs for key in ids):
            return "Missing cost evidence"
        amount = sum((costs[key].total.high for key in ids), Decimal("0"))
        return f"AED {amount:,.2f}\n" + ", ".join(ids)

    for day in result.days:
        story.append(PageBreak())
        add(f"Day {day.day}: {day.theme}", "heading")
        add(
            f"{day.date.isoformat() if day.date else 'Undated trip - confirm weekday closures'} "
            "| Asia/Dubai",
            "small",
        )
        rows = [["Time", "Your day", "Party cost / references"]]
        events: list[ScheduledStop | TransitLeg] = sorted(
            (*day.stops, *day.transit_legs), key=lambda item: item.start
        )
        for event in events:
            if isinstance(event, ScheduledStop):
                name = (
                    f"{event.name}\n{event.role.value.title()} | "
                    f"{event.place_id or event.area_id or 'Location estimate'}"
                )
                amount = cost_label(
                    event.cost_line_ids, activity=event.role.value in ("meal", "attraction")
                )
            else:
                route = event.estimate
                name = (
                    f"{route.mode.value.replace('_', ' ').title()}: "
                    f"{route.origin_id} to {route.destination_id}\n"
                    f"{route.duration_minutes.low}-{route.duration_minutes.high} min | "
                    f"{route.evidence.kind.value.replace('_', ' ')}"
                )
                amount = cost_label(event.cost_line_ids)
            rows.append([f"{event.start:%H:%M}-{event.end:%H:%M}", name, amount])
        table(rows, [80, 296, 135])
        for note in day.notes:
            add(note, "small")
    story.append(PageBreak())
    add("Review and uncertainties", "heading")
    if result.review:
        add(
            "Deterministic review: "
            + ("passed" if result.review.passed else "constraints unresolved")
        )
        grouped: dict[tuple[str, str, str], list[ValidationIssue]] = defaultdict(list)
        for issue in result.review.issues:
            grouped[(issue.severity.value, issue.code.value, issue.message)].append(issue)
        for (severity, code, message), issues in grouped.items():
            affected = tuple(dict.fromkeys(key for i in issues for key in i.affected_ids))
            add(f"{severity.upper()} | {code} | {message}")
            if affected:
                add("Affected: " + ", ".join(affected), "small")
            actions = tuple(dict.fromkeys(i.suggested_action for i in issues if i.suggested_action))
            for action in actions:
                add(action, "small")
        for note in result.review.qualitative_notes:
            add(note)
    if result.revisions:
        add("Revisions", "heading")
        for revision in result.revisions:
            add(
                f"Revision {revision.revision}: "
                + ", ".join(code.value for code in revision.issue_codes)
            )
            if revision.before_total_aed is not None and revision.after_total_aed is not None:
                add(f"AED {revision.before_total_aed:,.2f} to AED {revision.after_total_aed:,.2f}")
            for change in revision.changes:
                add(change.description, "small")
    add("Assumptions", "heading")
    for assumption in result.assumptions:
        add(f"{assumption.code}: {assumption.message}", "small")
    if result.clarification_questions:
        add("Clarification required", "heading")
        for question in result.clarification_questions:
            add(question.question)
    if costs:
        story.append(PageBreak())
        add("Cost evidence", "heading")
        for cost in result.cost_lines:
            add(f"{cost.cost_line_id}: {cost.description}", "body")
            add(
                f"{cost.basis.value} x {cost.quantity} | "
                f"AED {cost.total.low:,.2f}-{cost.total.high:,.2f}\n"
                f"{cost.evidence.kind.value} | "
                f"Sources: {', '.join(cost.evidence.source_ids) or 'documented estimate'}",
                "small",
            )
            if cost.evidence.estimate_method:
                add(cost.evidence.estimate_method, "small")
    add("Sources", "heading")
    for source in result.sources:
        source_block: list[Flowable] = [paragraph(f"{source.source_id} | {source.publisher}")]
        if source.url:
            url = escape(str(source.url), quote=True)
            source_block.append(
                Paragraph(f'<link href="{url}" color="#18594e">{url}</link>', styles["small"])
            )
        source_block.append(
            paragraph(
                f"Retrieved: {source.retrieved_at or 'unknown'}\n"
                f"{source.license_or_usage_note or ''}",
                "small",
            )
        )
        story.append(KeepTogether(source_block))
    document.build(
        story,
        onFirstPage=page_footer,
        onLaterPages=page_footer,
        canvasmaker=Canvas,
    )
    return output.getvalue()
