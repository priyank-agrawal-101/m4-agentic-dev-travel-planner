"""Complete deterministic planning service; the graph can reuse its ordinary calls."""

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID, uuid4

from dubai_planner.adapters.json_catalog import CatalogSnapshot
from dubai_planner.domain.budget import accommodation_cost_lines, make_cost_line
from dubai_planner.domain.catalog import AccommodationOption, PlaceCategory
from dubai_planner.domain.common import (
    Assumption,
    CostCategory,
    Interest,
    PlanningStatus,
    TransportMode,
)
from dubai_planner.domain.errors import RecordNotFoundError
from dubai_planner.domain.itinerary import AccommodationStay, CostLine, DayPlan
from dubai_planner.domain.requirements import TravelRequirements
from dubai_planner.domain.result import PlanningResult
from dubai_planner.domain.review import IssueCode, Severity, ValidationIssue
from dubai_planner.services.drafts import ConstructedDraft, assemble_result
from dubai_planner.services.requirements import (
    NormalizedRequirements,
    PlanningOptions,
    normalize_requirements,
)
from dubai_planner.services.review import review_draft
from dubai_planner.services.routing import PlanningCatalog
from dubai_planner.services.scheduling import construct_day
from dubai_planner.services.selection import accommodation_options, day_groups, ranked_places


@dataclass(frozen=True)
class PlanningService:
    snapshot: CatalogSnapshot
    contingency_rate: Decimal = Decimal("0.10")
    transition_buffer_minutes: int = 15

    def plan(
        self,
        requirements: TravelRequirements,
        *,
        options: PlanningOptions | None = None,
        run_id: UUID | None = None,
    ) -> PlanningResult:
        normalized = normalize_requirements(requirements, options)
        catalog = PlanningCatalog(self.snapshot)
        identifier = run_id or uuid4()
        try:
            stays = accommodation_options(catalog, normalized)
            if not stays:
                raise RecordNotFoundError(
                    "No supported accommodation/base area matches the request"
                )
            for key in (*normalized.required_ids, *normalized.excluded_ids):
                catalog.get_place(key)
            if set(normalized.required_ids).intersection(normalized.excluded_ids):
                raise RecordNotFoundError("A place is both required and excluded")
            drafts = []
            failures = []
            for economical in (
                (False, True) if normalized.options.candidate_ids is None else (False,)
            ):
                for stay in stays:
                    try:
                        drafts.append(
                            self._draft(normalized, catalog, stay, economical, identifier)
                        )
                    except RecordNotFoundError as error:
                        failures.append(error)
            if not drafts:
                raise failures[0]
        except RecordNotFoundError as error:
            issue = ValidationIssue(
                code=IssueCode.EVIDENCE_GAP,
                severity=Severity.BLOCKING,
                message=str(error),
                suggested_action="Choose supported IDs/areas or publish the missing evidence",
            )
            budget, review = review_draft(
                normalized,
                (),
                (),
                catalog,
                buffer=self.transition_buffer_minutes,
                contingency_rate=self.contingency_rate,
                initial_issues=(issue,),
            )
            return PlanningResult(
                run_id=identifier,
                dataset_version=self.snapshot.dataset_version,
                status=PlanningStatus.CONSTRAINTS_UNRESOLVED,
                requirements=normalized.requirements,
                budget=budget,
                review=review,
                assumptions=normalized.assumptions,
            )

        def quality(result: PlanningResult) -> tuple[int, int, int, Decimal]:
            assert result.review and result.budget
            places = {s.place_id for d in result.days for s in d.stops if s.place_id}
            blockers = sum(i.severity == Severity.BLOCKING for i in result.review.issues)
            interests = {
                interest for key in places for interest in catalog.get_place(key).interests
            }
            return (
                -int(result.review.passed),
                blockers,
                -len(interests.intersection(requirements.interests)) * 100 - len(places),
                result.budget.planning_total_aed,
            )

        return min(drafts, key=quality)

    def _draft(
        self,
        normalized: NormalizedRequirements,
        catalog: PlanningCatalog,
        stay: AccommodationOption,
        economical: bool,
        identifier: UUID,
    ) -> PlanningResult:
        draft = self.construct_draft(normalized, catalog, stay, economical, identifier)
        budget, review = review_draft(
            normalized,
            draft.days,
            draft.cost_lines,
            catalog,
            buffer=self.transition_buffer_minutes,
            contingency_rate=self.contingency_rate,
            initial_issues=draft.initial_issues,
        )
        return assemble_result(draft, budget, review)

    def construct_draft(
        self,
        normalized: NormalizedRequirements,
        catalog: PlanningCatalog,
        stay: AccommodationOption,
        economical: bool,
        identifier: UUID,
    ) -> ConstructedDraft:
        places = ranked_places(catalog, normalized, economical=economical)
        groups = day_groups(places, normalized)
        restaurant = (
            next((p for p in places if p.category == PlaceCategory.RESTAURANT), None)
            if Interest.LOCAL_FOOD in normalized.requirements.interests
            or any(
                p.category == PlaceCategory.RESTAURANT and p.place_id in normalized.required_ids
                for p in places
            )
            else None
        )
        days: list[DayPlan] = []
        costs: list[CostLine] = []
        issues: list[ValidationIssue] = []
        for number, group in enumerate(groups, 1):
            # A named local-food dinner is attempted on the last coastal day, otherwise last day.
            restaurant_day = max(
                (
                    i
                    for i, g in enumerate(groups, 1)
                    if any(p.category == PlaceCategory.BEACH for p in g)
                ),
                default=len(groups),
            )
            day, lines, day_issues = construct_day(
                catalog,
                normalized,
                number,
                group,
                stay.area_id,
                self.transition_buffer_minutes,
                restaurant=restaurant if number == restaurant_day else None,
                economical=economical,
            )
            days.append(day)
            costs.extend(lines)
            issues.extend(day_issues)
        public_legs = tuple(
            leg
            for day in days
            for leg in day.transit_legs
            if leg.estimate.mode == TransportMode.PUBLIC_TRANSPORT
        )
        if public_legs:
            tickets = (len(public_legs) + 9) // 10
            costs.append(
                make_cost_line(
                    catalog.get_price("red_ticket_acquisition"),
                    cost_line_id="transport.red.acquisition",
                    category=CostCategory.TRANSPORT,
                    description=(
                        f"Red ticket acquisition: {tickets} tickets per traveler "
                        "(up to 10 journeys each)"
                    ),
                    travelers=normalized.requirements.travelers,
                    units=tickets,
                )
            )
        accommodation = None
        if normalized.nights:
            fees = tuple(
                catalog.get_price(key)
                for key in self.snapshot.accommodation_records[stay.option_id].fee_price_ids
            )
            stay_costs = accommodation_cost_lines(
                stay,
                travelers=normalized.requirements.travelers,
                nights=normalized.nights,
                fee_prices=fees,
            )
            costs.extend(stay_costs)
            accommodation = AccommodationStay(
                option=stay,
                nights=normalized.nights,
                rooms=(normalized.requirements.travelers + stay.max_guests_per_room - 1)
                // stay.max_guests_per_room,
                cost_line_ids=tuple(line.cost_line_id for line in stay_costs),
            )
        source_ids = {key for line in costs for key in line.evidence.source_ids}
        evidence = []
        for day in days:
            for stop in day.stops:
                if stop.place_id:
                    place = catalog.get_place(stop.place_id)
                    evidence.append(place.evidence)
                    if place.opening_hours:
                        evidence.append(place.opening_hours.evidence)
                        evidence.extend(
                            exception.evidence for exception in place.opening_hours.date_exceptions
                        )
        evidence.extend(leg.estimate.evidence for d in days for leg in d.transit_legs)
        for value in evidence:
            source_ids.update(value.source_ids)
        sources = tuple(
            catalog.get_source(key) for key in sorted(source_ids) if key in self.snapshot.sources
        )
        assumptions = (
            *normalized.assumptions,
            Assumption(
                code="BASE_AREA",
                message=(
                    f"Use {stay.area_id} as the starting/finishing area; "
                    "exact property location remains provisional."
                ),
            ),
            Assumption(
                code="MEAL_METHOD",
                message=(
                    "Exactly one allowance per scheduled meal; generic vendors use the"
                    " reviewed Al Barsha menu reference, without branch or dietary"
                    " guarantees."
                ),
            ),
            Assumption(
                code="CATALOG_SNAPSHOT",
                message=f"Pinned catalog snapshot {self.snapshot.snapshot_id}",
            ),
            Assumption(
                code="COST_PROFILE",
                message="Lower-cost supported attractions and meal allowances"
                if economical
                else "Standard supported attraction and meal selection",
            ),
        )
        draft = ConstructedDraft(
            run_id=identifier,
            dataset_version=self.snapshot.dataset_version,
            requirements=normalized.requirements,
            days=tuple(days),
            accommodation=accommodation,
            cost_lines=tuple(costs),
            sources=sources,
            assumptions=assumptions,
            initial_issues=tuple(issues),
        )
        return ConstructedDraft.model_validate(draft.model_dump())
