export interface paths {
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Health */
        get: operations["getHealth"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Start */
        post: operations["startRun"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Status */
        get: operations["getRun"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/runs/{run_id}/clarifications": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Resume */
        post: operations["submitClarifications"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/runs/{run_id}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Events */
        get: operations["getRunEvents"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/runs/{run_id}/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Export */
        get: operations["exportRunResult"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/runs/{run_id}/result": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Result */
        get: operations["getRunResult"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/submissions/{submission_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Submission */
        get: operations["resolveSubmission"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AccommodationOption */
        AccommodationOption: {
            /** Area Id */
            area_id: string;
            /**
             * Fee Assumptions
             * @default []
             */
            fee_assumptions: string[];
            /** Max Guests Per Room */
            max_guests_per_room: number;
            /** Name */
            name: string;
            nightly_price: components["schemas"]["PriceEstimate"];
            /** Option Id */
            option_id: string;
        };
        /** AccommodationStay */
        AccommodationStay: {
            /**
             * Cost Line Ids
             * @default []
             */
            cost_line_ids: string[];
            /** Nights */
            nights: number;
            option: components["schemas"]["AccommodationOption"];
            /** Rooms */
            rooms: number;
        };
        /**
         * AgentRole
         * @enum {string}
         */
        AgentRole: "orchestrator" | "destination" | "logistics" | "budget" | "review";
        /** Assumption */
        Assumption: {
            /** Code */
            code: string;
            /** Field */
            field?: string | null;
            /** Message */
            message: string;
        };
        /** BudgetScope */
        BudgetScope: {
            /**
             * Flights Excluded
             * @default true
             * @constant
             */
            flights_excluded: true;
            /**
             * Included Categories
             * @default [
             *       "accommodation",
             *       "food",
             *       "transport",
             *       "activities",
             *       "fees"
             *     ]
             */
            included_categories: components["schemas"]["CostCategory"][];
        };
        /** BudgetSummary */
        BudgetSummary: {
            /** Categories */
            categories: components["schemas"]["CategoryTotal"][];
            /** Contingency Aed */
            contingency_aed: string;
            /** Planning Total Aed */
            planning_total_aed: string;
            /** Remaining Aed */
            remaining_aed: string;
            /** Requested Budget Aed */
            requested_budget_aed: string;
            subtotal: components["schemas"]["MoneyRange"];
        };
        /** CategoryTotal */
        CategoryTotal: {
            amount: components["schemas"]["MoneyRange"];
            category: components["schemas"]["CostCategory"];
        };
        /** ClarificationAnswer */
        ClarificationAnswer: {
            /** Answer */
            answer: string;
            /** Question Id */
            question_id: string;
        };
        /** ClarificationQuestion */
        ClarificationQuestion: {
            /** Field */
            field: string;
            /** Question */
            question: string;
            /** Question Id */
            question_id: string;
        };
        /** ClarificationRequest */
        ClarificationRequest: {
            /** Answers */
            answers: components["schemas"]["ClarificationAnswer"][];
            /** Run Version */
            run_version: number;
            /**
             * Submission Id
             * Format: uuid
             */
            submission_id: string;
        };
        /** ClarificationResponse */
        ClarificationResponse: {
            /**
             * Run Id
             * Format: uuid
             */
            run_id: string;
            /** Run Version */
            run_version: number;
            status: components["schemas"]["JobStatus"];
        };
        /**
         * CostBasis
         * @enum {string}
         */
        CostBasis: "per_person" | "per_room_night" | "per_vehicle" | "per_group" | "per_meal";
        /**
         * CostCategory
         * @enum {string}
         */
        CostCategory: "accommodation" | "food" | "transport" | "activities" | "fees";
        /** CostLine */
        CostLine: {
            basis: components["schemas"]["CostBasis"];
            category: components["schemas"]["CostCategory"];
            /** Cost Line Id */
            cost_line_id: string;
            /** Description */
            description: string;
            evidence: components["schemas"]["EvidenceMetadata"];
            /** Quantity */
            quantity: string;
            total: components["schemas"]["MoneyRange"];
            unit_price: components["schemas"]["MoneyRange"];
        };
        /** DayPlan */
        DayPlan: {
            available_window?: components["schemas"]["LocalTimeWindow"];
            /** Date */
            date?: string | null;
            /** Day */
            day: number;
            /**
             * Notes
             * @default []
             */
            notes: string[];
            /**
             * Stops
             * @default []
             */
            stops: components["schemas"]["ScheduledStop"][];
            /** Theme */
            theme: string;
            /**
             * Transit Legs
             * @default []
             */
            transit_legs: components["schemas"]["TransitLeg"][];
        };
        /** DurationRange */
        DurationRange: {
            /** High */
            high: number;
            /** Low */
            low: number;
        };
        /**
         * ErrorCode
         * @enum {string}
         */
        ErrorCode: "invalid_configuration" | "invalid_input" | "dataset_invalid" | "record_not_found" | "model_output_invalid" | "provider_unavailable" | "execution_limit" | "unsupported_request" | "conflict" | "access_denied" | "backend_unavailable";
        /** ErrorResponse */
        ErrorResponse: {
            error: components["schemas"]["FailureDetail"];
        };
        /**
         * EventType
         * @enum {string}
         */
        EventType: "node_started" | "node_completed" | "data_fallback" | "review_issue" | "revision_started" | "run_completed" | "run_finished";
        /** EventsResponse */
        EventsResponse: {
            /**
             * Events
             * @default []
             */
            events: components["schemas"]["ExecutionEvent"][];
            /**
             * Has More
             * @default false
             */
            has_more: boolean;
            /**
             * Next Cursor
             * @default 0
             */
            next_cursor: number;
            /**
             * Run Id
             * Format: uuid
             */
            run_id: string;
        };
        /**
         * EvidenceKind
         * @enum {string}
         */
        EvidenceKind: "primary_source" | "api_derived" | "curated_estimate" | "assumed";
        /** EvidenceMetadata */
        EvidenceMetadata: {
            /**
             * Assumptions
             * @default []
             */
            assumptions: string[];
            /** Estimate Method */
            estimate_method?: string | null;
            /** @default unknown */
            freshness: components["schemas"]["FreshnessStatus"];
            kind: components["schemas"]["EvidenceKind"];
            /** Last Reviewed At */
            last_reviewed_at?: string | null;
            origin: components["schemas"]["EvidenceOrigin"];
            /** Retrieved At */
            retrieved_at?: string | null;
            /** @default unverified */
            review_status: components["schemas"]["EvidenceReviewStatus"];
            /**
             * Source Ids
             * @default []
             */
            source_ids: string[];
        };
        /**
         * EvidenceOrigin
         * @enum {string}
         */
        EvidenceOrigin: "official_page" | "open_dataset" | "api" | "manual_estimate" | "user_provided";
        /**
         * EvidenceReviewStatus
         * @enum {string}
         */
        EvidenceReviewStatus: "reviewed" | "provisional" | "unverified";
        /** ExecutionEvent */
        ExecutionEvent: {
            /**
             * Affected Ids
             * @default []
             */
            affected_ids: string[];
            agent_role?: components["schemas"]["AgentRole"] | null;
            /** Attempt */
            attempt: number;
            /** Duration Ms */
            duration_ms?: number | null;
            /**
             * Event Id
             * Format: uuid
             */
            event_id: string;
            event_type: components["schemas"]["EventType"];
            /**
             * Issues
             * @default []
             */
            issues: components["schemas"]["ValidationIssue"][];
            /** Node */
            node?: string | null;
            outcome?: components["schemas"]["PlanningStatus"] | null;
            /**
             * Run Id
             * Format: uuid
             */
            run_id: string;
            /** Sequence */
            sequence: number;
            /** Summary */
            summary: string;
            /**
             * Timestamp
             * Format: date-time
             */
            timestamp: string;
        };
        /** FailureDetail */
        FailureDetail: {
            code: components["schemas"]["ErrorCode"];
            /** Message */
            message: string;
        };
        /**
         * FreshnessStatus
         * @enum {string}
         */
        FreshnessStatus: "current" | "stale" | "unknown";
        /** HealthResponse */
        HealthResponse: {
            /**
             * Execution Mode
             * @default fixture
             * @enum {string}
             */
            execution_mode: "fixture" | "live";
            /**
             * Status
             * @enum {string}
             */
            status: "ok" | "unavailable";
            /** Version */
            version: string;
        };
        /**
         * Interest
         * @enum {string}
         */
        Interest: "culture" | "local_food" | "beaches" | "shopping" | "architecture" | "outdoors";
        /**
         * IssueCode
         * @enum {string}
         */
        IssueCode: "BUDGET_EXCEEDED" | "DAY_COUNT_INVALID" | "TIME_OVERLAP" | "DAY_WINDOW_EXCEEDED" | "TRANSFER_TOO_SHORT" | "KNOWN_CLOSURE" | "UNSUPPORTED_PLACE" | "MISSING_COST_BASIS" | "COST_TOTAL_MISMATCH" | "HARD_CONSTRAINT_UNMET" | "DUPLICATE_ACTIVITY" | "UNKNOWN_HOURS" | "ESTIMATED_ROUTE" | "STALE_EVIDENCE" | "SOFT_PREFERENCE_GAP" | "EVIDENCE_GAP" | "PRICE_NOT_APPLICABLE" | "UNSUPPORTED_ROUTE";
        /**
         * JobStatus
         * @enum {string}
         */
        JobStatus: "queued" | "running" | "awaiting_input" | "completed" | "constraints_unresolved" | "unsupported_request" | "failed";
        /** LocalTimeWindow */
        LocalTimeWindow: {
            /**
             * End
             * Format: time
             */
            end: string;
            /**
             * Start
             * Format: time
             */
            start: string;
        };
        /** MoneyRange */
        MoneyRange: {
            /**
             * Currency
             * @default AED
             * @constant
             */
            currency: "AED";
            /** High */
            high: string;
            /** Low */
            low: string;
        };
        /**
         * Pace
         * @enum {string}
         */
        Pace: "relaxed" | "balanced" | "active";
        /** PlanChange */
        PlanChange: {
            /**
             * Affected Ids
             * @default []
             */
            affected_ids: string[];
            /** Description */
            description: string;
        };
        /** PlanningResult */
        PlanningResult: {
            accommodation?: components["schemas"]["AccommodationStay"] | null;
            /**
             * Assumptions
             * @default []
             */
            assumptions: components["schemas"]["Assumption"][];
            budget?: components["schemas"]["BudgetSummary"] | null;
            /**
             * Clarification Questions
             * @default []
             */
            clarification_questions: components["schemas"]["ClarificationQuestion"][];
            /**
             * Cost Lines
             * @default []
             */
            cost_lines: components["schemas"]["CostLine"][];
            /** Dataset Version */
            dataset_version?: string | null;
            /**
             * Days
             * @default []
             */
            days: components["schemas"]["DayPlan"][];
            failure?: components["schemas"]["FailureDetail"] | null;
            requirements?: components["schemas"]["TravelRequirements"] | null;
            review?: components["schemas"]["ReviewReport"] | null;
            /**
             * Revisions
             * @default []
             */
            revisions: components["schemas"]["RevisionRecord"][];
            /**
             * Run Id
             * Format: uuid
             */
            run_id: string;
            /**
             * Schema Version
             * @default 1.1.0
             * @constant
             */
            schema_version: "1.1.0";
            /**
             * Sources
             * @default []
             */
            sources: components["schemas"]["SourceReference"][];
            status: components["schemas"]["PlanningStatus"];
            /**
             * Timezone
             * @default Asia/Dubai
             * @constant
             */
            timezone: "Asia/Dubai";
        };
        /**
         * PlanningStatus
         * @enum {string}
         */
        PlanningStatus: "completed" | "clarification_required" | "constraints_unresolved" | "unsupported_request" | "failed";
        /** PriceApplicability */
        PriceApplicability: {
            /**
             * Adult Only
             * @default false
             */
            adult_only: boolean;
            /** Fees Included */
            fees_included?: boolean | null;
            /** Max Guests Per Room */
            max_guests_per_room?: number | null;
            /** Max Travelers Per Vehicle */
            max_travelers_per_vehicle?: number | null;
            /** Product */
            product: string;
            /** Valid From */
            valid_from?: string | null;
            /** Valid To */
            valid_to?: string | null;
        };
        /** PriceEstimate */
        PriceEstimate: {
            amount: components["schemas"]["MoneyRange"];
            applicability?: components["schemas"]["PriceApplicability"] | null;
            basis: components["schemas"]["CostBasis"];
            /**
             * Conditions
             * @default []
             */
            conditions: string[];
            evidence: components["schemas"]["EvidenceMetadata"];
            /** Price Id */
            price_id: string;
        };
        /** ReviewReport */
        ReviewReport: {
            /**
             * Checks Performed
             * @default []
             */
            checks_performed: string[];
            /**
             * Issues
             * @default []
             */
            issues: components["schemas"]["ValidationIssue"][];
            /** Passed */
            passed: boolean;
            /**
             * Qualitative Notes
             * @default []
             */
            qualitative_notes: string[];
        };
        /** RevisionRecord */
        RevisionRecord: {
            /** After Total Aed */
            after_total_aed?: string | null;
            /** Before Total Aed */
            before_total_aed?: string | null;
            /** Changes */
            changes: components["schemas"]["PlanChange"][];
            /** Issue Codes */
            issue_codes: components["schemas"]["IssueCode"][];
            /** Revision */
            revision: number;
            /**
             * Unresolved Issue Codes
             * @default []
             */
            unresolved_issue_codes: components["schemas"]["IssueCode"][];
        };
        /** RouteEstimate */
        RouteEstimate: {
            /** Destination Id */
            destination_id: string;
            /** Distance Km */
            distance_km?: string | null;
            duration_minutes: components["schemas"]["DurationRange"];
            evidence: components["schemas"]["EvidenceMetadata"];
            mode: components["schemas"]["TransportMode"];
            /** Origin Id */
            origin_id: string;
            price?: components["schemas"]["PriceEstimate"] | null;
            /** Route Id */
            route_id: string;
        };
        /** RunStatusResponse */
        RunStatusResponse: {
            /**
             * Attempt
             * @default 0
             */
            attempt: number;
            /**
             * Clarification Questions
             * @default []
             */
            clarification_questions: components["schemas"]["ClarificationQuestion"][];
            current_agent?: components["schemas"]["AgentRole"] | null;
            /** Current Node */
            current_node?: string | null;
            failure?: components["schemas"]["FailureDetail"] | null;
            /**
             * Result Available
             * @default false
             */
            result_available: boolean;
            /**
             * Run Id
             * Format: uuid
             */
            run_id: string;
            /** Run Version */
            run_version: number;
            status: components["schemas"]["JobStatus"];
        };
        /** ScheduledStop */
        ScheduledStop: {
            /** Area Id */
            area_id?: string | null;
            /**
             * Cost Line Ids
             * @default []
             */
            cost_line_ids: string[];
            /**
             * End
             * Format: time
             */
            end: string;
            /** Name */
            name: string;
            /** Place Id */
            place_id?: string | null;
            /** Reason */
            reason?: string | null;
            role: components["schemas"]["StopRole"];
            /**
             * Start
             * Format: time
             */
            start: string;
            /** Stop Id */
            stop_id: string;
        };
        /**
         * Severity
         * @enum {string}
         */
        Severity: "blocking" | "warning";
        /** SourceReference */
        SourceReference: {
            /** Effective From */
            effective_from?: string | null;
            /** Effective To */
            effective_to?: string | null;
            /** License Or Usage Note */
            license_or_usage_note?: string | null;
            origin: components["schemas"]["EvidenceOrigin"];
            /** Publisher */
            publisher: string;
            /** Retrieved At */
            retrieved_at?: string | null;
            /** Source Id */
            source_id: string;
            /** Url */
            url?: string | null;
        };
        /** StartRunRequest */
        StartRunRequest: {
            /** Request Text */
            request_text: string;
            structured_inputs?: components["schemas"]["StructuredInputs"];
            /**
             * Submission Id
             * Format: uuid
             */
            submission_id: string;
        };
        /** StartRunResponse */
        StartRunResponse: {
            /**
             * Run Id
             * Format: uuid
             */
            run_id: string;
            status: components["schemas"]["JobStatus"];
            /**
             * Submission Id
             * Format: uuid
             */
            submission_id: string;
        };
        /**
         * StopRole
         * @enum {string}
         */
        StopRole: "attraction" | "meal" | "rest";
        /** StructuredInputs */
        StructuredInputs: {
            /** Accommodation Preference */
            accommodation_preference?: string | null;
            /** Arrival Time */
            arrival_time?: string | null;
            /** Departure Time */
            departure_time?: string | null;
            /** Duration Days */
            duration_days?: number | null;
            /** End Date */
            end_date?: string | null;
            /**
             * Hard Constraints
             * @default []
             */
            hard_constraints: string[];
            /**
             * Interests
             * @default []
             */
            interests: components["schemas"]["Interest"][];
            pace?: components["schemas"]["Pace"] | null;
            /**
             * Soft Preferences
             * @default []
             */
            soft_preferences: string[];
            /** Start Date */
            start_date?: string | null;
            /** Total Budget Aed */
            total_budget_aed?: number | string | null;
            /**
             * Transport Preferences
             * @default []
             */
            transport_preferences: components["schemas"]["TransportMode"][];
            /** Travelers */
            travelers?: number | null;
        };
        /**
         * SubmissionResponse
         * @description Read-only resolution of a possibly lost start response.
         */
        SubmissionResponse: {
            /**
             * Run Id
             * Format: uuid
             */
            run_id: string;
            status: components["schemas"]["JobStatus"];
            /**
             * Submission Id
             * Format: uuid
             */
            submission_id: string;
        };
        /** TransitLeg */
        TransitLeg: {
            /**
             * Cost Line Ids
             * @default []
             */
            cost_line_ids: string[];
            /** Destination Stop Id */
            destination_stop_id: string;
            /**
             * End
             * Format: time
             */
            end: string;
            estimate: components["schemas"]["RouteEstimate"];
            /** Leg Id */
            leg_id: string;
            /** Origin Stop Id */
            origin_stop_id: string;
            /**
             * Start
             * Format: time
             */
            start: string;
        };
        /**
         * TransportMode
         * @enum {string}
         */
        TransportMode: "walking" | "public_transport" | "taxi";
        /** TravelRequirements */
        TravelRequirements: {
            /** Accommodation Preference */
            accommodation_preference?: string | null;
            /** Arrival Time */
            arrival_time?: string | null;
            /**
             * Assumptions
             * @default []
             */
            assumptions: components["schemas"]["Assumption"][];
            budget_scope?: components["schemas"]["BudgetScope"];
            /** Departure Time */
            departure_time?: string | null;
            /**
             * Destination
             * @default Dubai
             * @constant
             */
            destination: "Dubai";
            /** Duration Days */
            duration_days: number;
            /** End Date */
            end_date?: string | null;
            /**
             * Hard Constraints
             * @default []
             */
            hard_constraints: string[];
            /**
             * Interests
             * @default []
             */
            interests: components["schemas"]["Interest"][];
            /** @default balanced */
            pace: components["schemas"]["Pace"];
            /**
             * Soft Preferences
             * @default []
             */
            soft_preferences: string[];
            /** Start Date */
            start_date?: string | null;
            /** Total Budget Aed */
            total_budget_aed: string;
            /**
             * Transport Preferences
             * @default []
             */
            transport_preferences: components["schemas"]["TransportMode"][];
            /**
             * Travelers
             * @default 1
             */
            travelers: number;
        };
        /** ValidationIssue */
        ValidationIssue: {
            /**
             * Affected Ids
             * @default []
             */
            affected_ids: string[];
            code: components["schemas"]["IssueCode"];
            /** Message */
            message: string;
            severity: components["schemas"]["Severity"];
            /** Suggested Action */
            suggested_action?: string | null;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    getHealth: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HealthResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HealthResponse"];
                };
            };
        };
    };
    startRun: {
        parameters: {
            query?: never;
            header: {
                "Idempotency-Key": string;
                "X-Session-Id"?: string | null;
                "X-Session-Timestamp"?: string | null;
                "X-Session-Signature"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StartRunRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StartRunResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    getRun: {
        parameters: {
            query?: never;
            header?: {
                "X-Session-Id"?: string | null;
                "X-Session-Timestamp"?: string | null;
                "X-Session-Signature"?: string | null;
            };
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RunStatusResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    submitClarifications: {
        parameters: {
            query?: never;
            header: {
                "Idempotency-Key": string;
                "X-Session-Id"?: string | null;
                "X-Session-Timestamp"?: string | null;
                "X-Session-Signature"?: string | null;
            };
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ClarificationRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ClarificationResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    getRunEvents: {
        parameters: {
            query?: {
                after?: number;
                limit?: number;
            };
            header?: {
                "X-Session-Id"?: string | null;
                "X-Session-Timestamp"?: string | null;
                "X-Session-Signature"?: string | null;
            };
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventsResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    exportRunResult: {
        parameters: {
            query?: {
                format?: "json" | "markdown" | "pdf";
            };
            header?: {
                "X-Session-Id"?: string | null;
                "X-Session-Timestamp"?: string | null;
                "X-Session-Signature"?: string | null;
            };
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanningResult"];
                    "application/pdf": string;
                    "text/markdown": string;
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    getRunResult: {
        parameters: {
            query?: never;
            header?: {
                "X-Session-Id"?: string | null;
                "X-Session-Timestamp"?: string | null;
                "X-Session-Signature"?: string | null;
            };
            path: {
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlanningResult"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    resolveSubmission: {
        parameters: {
            query?: never;
            header?: {
                "X-Session-Id"?: string | null;
                "X-Session-Timestamp"?: string | null;
                "X-Session-Signature"?: string | null;
            };
            path: {
                submission_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SubmissionResponse"];
                };
            };
            /** @description Unauthorized */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Not Found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Conflict */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Unprocessable Content */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Too Many Requests */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Service Unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
}
