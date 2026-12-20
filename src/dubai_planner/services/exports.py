"""Render exports directly from the authoritative PlanningResult."""

from dubai_planner.domain.result import PlanningResult


def export_json(result: PlanningResult) -> str:
    return result.model_dump_json(indent=2) + "\n"


def _text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\n", " ")
        .replace("\r", " ")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def export_markdown(result: PlanningResult) -> str:
    lines = [
        "# Dubai travel plan",
        "",
        f"Status: **{result.status.value}**",
        f"Run: {result.run_id}",
        f"Schema: {result.schema_version}; dataset: {result.dataset_version or 'unknown'}",
        f"Timezone: {result.timezone}",
        "",
    ]
    if result.requirements:
        req = result.requirements
        lines.extend(
            (
                f"{req.duration_days} days; {req.travelers} travelers; "
                f"party budget AED {req.total_budget_aed:.2f} (flights excluded).",
                "",
            )
        )
    if result.accommodation:
        stay = result.accommodation
        lines.extend(
            (
                "## Accommodation",
                "",
                f"{_text(stay.option.name)}: {stay.rooms} room(s), {stay.nights} night(s).",
                "Room/fee allowances are estimates, not booked offers.",
                "",
            )
        )
    for day in result.days:
        lines.extend(
            (
                f"## Day {day.day}: {_text(day.theme)}",
                "",
                f"Date: {day.date or 'undated'}",
                "",
                "| Time | Stop | Location | Cost references |",
                "| --- | --- | --- | --- |",
            )
        )
        for stop in day.stops:
            lines.append(
                f"| {stop.start:%H:%M}–{stop.end:%H:%M} | {_text(stop.name)} | "
                f"{_text(stop.place_id or stop.area_id or 'estimated')} | "
                f"{', '.join(stop.cost_line_ids)} |"
            )
        if day.transit_legs:
            lines.extend(("", "Transport:"))
            for leg in day.transit_legs:
                route = leg.estimate
                lines.append(
                    f"- {leg.start:%H:%M}–{leg.end:%H:%M}: {_text(route.origin_id)} "
                    f"→ {_text(route.destination_id)}, {route.mode.value}, "
                    f"{route.duration_minutes.low}–{route.duration_minutes.high} minutes; "
                    f"{route.evidence.kind.value}."
                )
        lines.extend(("", *(_text(note) for note in day.notes), ""))
    if result.budget:
        budget = result.budget
        lines.extend(("## AED budget", "", "| Category | Low | High |", "| --- | ---: | ---: |"))
        for category in budget.categories:
            lines.append(
                f"| {category.category.value} | {category.amount.low:.2f} | "
                f"{category.amount.high:.2f} |"
            )
        lines.extend(
            (
                "",
                f"Subtotal: AED {budget.subtotal.low:.2f}–{budget.subtotal.high:.2f}.",
                f"Contingency: AED {budget.contingency_aed:.2f}.",
                f"Conservative total: AED {budget.planning_total_aed:.2f}.",
                f"Remaining: AED {budget.remaining_aed:.2f}.",
                "",
            )
        )
    lines.extend(("## Cost evidence", ""))
    for cost in result.cost_lines:
        evidence = cost.evidence
        lines.append(
            f"- `{cost.cost_line_id}`: {_text(cost.description)}; "
            f"{cost.basis.value} × {cost.quantity}; "
            f"AED {cost.total.low:.2f}–{cost.total.high:.2f}; "
            f"{evidence.kind.value}/{evidence.review_status.value}; "
            f"sources: {', '.join(evidence.source_ids) or 'documented estimate'}. "
            f"{_text(evidence.estimate_method or '')} "
            f"{_text('; '.join(evidence.assumptions))}"
        )
    lines.extend(("", "## Review", ""))
    if result.review:
        lines.append(f"Passed: {result.review.passed}.")
        for issue in result.review.issues:
            lines.append(
                f"- {issue.severity.value} `{issue.code.value}`: {_text(issue.message)}; "
                f"affected: {', '.join(issue.affected_ids) or 'plan'}. "
                f"{_text(issue.suggested_action or '')}"
            )
    lines.extend(("", "## Assumptions", ""))
    lines.extend(f"- `{a.code}`: {_text(a.message)}" for a in result.assumptions)
    lines.extend(("", "## Sources", ""))
    for source in result.sources:
        lines.append(
            f"- `{source.source_id}`: {_text(source.publisher)}; "
            f"{source.url or 'authored estimate'}; retrieved {source.retrieved_at or 'unknown'}. "
            f"{_text(source.license_or_usage_note or '')}"
        )
    if result.revisions:
        lines.extend(("", "## Revisions", ""))
        for revision in result.revisions:
            lines.append(
                f"- Revision {revision.revision}: "
                f"{', '.join(code.value for code in revision.issue_codes)}"
            )
            lines.extend(f"  - {_text(change.description)}" for change in revision.changes)
    if result.clarification_questions:
        lines.extend(("", "## Clarification", ""))
        lines.extend(f"- {_text(q.question)}" for q in result.clarification_questions)
    if result.failure:
        lines.extend(
            ("", f"Failure `{result.failure.code.value}`: {_text(result.failure.message)}")
        )
    return "\n".join(lines) + "\n"
