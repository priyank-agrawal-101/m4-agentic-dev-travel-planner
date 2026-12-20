# Dubai AI Travel Planner — Multi-Agent Systems

## Background

Planning a trip involves interconnected decisions: selecting attractions, finding accommodation, organizing transportation, estimating expenses, and matching the itinerary to the traveler's preferences.

A traditional AI chatbot may generate an itinerary in a single response, but it does not necessarily verify travel times, check budget constraints, or validate recommendations against external information.

This project explores how specialized AI agents can collaborate to solve a real-world travel-planning problem using LangGraph.

## Problem Statement

Build a Dubai-focused AI Travel Planning System that converts a natural-language travel request into a personalized, budget-conscious, and practical travel itinerary.

Divide the planning process among specialized agents responsible for destination research, logistics, budgeting, and quality validation. Use **LangGraph** to demonstrate graph-based orchestration, shared state, parallel execution, conditional decisions, and feedback loops.

The goal is to build an interactive multi-agent prototype that demonstrates coordinated decision-making. Commercial travel booking is outside scope.

## Example User Request

> Plan a 4-day trip to Dubai with a budget of AED 5,000, excluding flights. I enjoy cultural attractions, local food, and beaches. I prefer affordable hotels and want to avoid crowded places.

The system should generate:

- A personalized day-by-day itinerary with suggested timings.
- Recommended attractions, restaurants, and accommodation areas.
- Transportation options and estimated travel durations.
- A category-wise budget breakdown in AED.
- Alternatives when the proposed itinerary exceeds the budget.
- A final itinerary validated against the user's preferences and constraints.

## Multi-Agent System Design

### Agent 1 — Orchestrator Agent

Understands the travel request, extracts constraints, coordinates specialized agents, manages dependencies, and assembles the final itinerary.

### Agent 2 — Destination Research Agent

Researches Dubai attractions, restaurants, cultural experiences, and neighborhoods. Recommends activities based on user interests, location, and preferences.

### Agent 3 — Logistics Agent

Suggests accommodation areas, estimates distances and travel times, identifies transportation options, and organizes activities into a practical geographical sequence.

### Agent 4 — Budget Agent

Estimates accommodation, food, transportation, and activity costs. Calculates the total projected expenditure and recommends alternatives when costs exceed the budget.

### Agent 5 — Review Agent

Evaluates the complete itinerary for budget compliance, schedule feasibility, preference alignment, duplicate activities, and missing information. Requests revisions when necessary.

## Dubai Travel Data — Sources and Integration

Combine publicly available Dubai information, optional free data services, and a small curated dataset to generate recommendations. Google Places, Google Routes, and other paid Google Maps APIs are excluded from the initial implementation.

| Data requirement | Proposed source | Usage |
| --- | --- | --- |
| Attractions and tourism information | Visit Dubai and publicly accessible Data.Dubai / Dubai Pulse information | Research attractions, neighborhoods, and cultural experiences |
| Restaurants and location details | Curated dataset; optionally OpenStreetMap / Overpass | Discover places, categories, and geographical coordinates |
| Routes and transportation | Curated travel-time estimates, OpenStreetMap coordinates, and official Dubai RTA information | Estimate distances, journey durations, transit options, and public transport fares |
| Accommodation | Curated hotel dataset | Suggest accommodation areas and estimate accommodation expenses |
| Activity and food costs | Published attraction prices and curated AED price ranges | Calculate estimated trip expenditure |
| Weather (optional) | Open-Meteo API | Recommend weather-appropriate activities for supported travel dates |

### Data Integration Approach

- Begin with a small, curated Dubai dataset stored in JSON or SQLite for reliable demonstrations.
- Use curated place coordinates, travel-time estimates, and transport information to support the initial logistics workflow.
- Optionally integrate OpenStreetMap / Overpass for place discovery when external access is available.
- Use official RTA fare information and curated attraction prices for budgeting.
- Clearly distinguish sourced information, API-derived results, and estimated costs or travel times. Record sources and update dates where available.
- Provide a fallback to the local dataset when external services are unavailable.
- Do not require paid Google Maps APIs for any MVP functionality.

Live hotel bookings, ticket purchases, and guaranteed real-time prices are outside the initial scope.

## LangGraph Framework Demonstration

Implement the agents as nodes in a stateful graph. Demonstrate:

- **Shared state:** carry requirements, research findings, logistics estimates, budgets, review results, and revision history through the workflow.
- **Parallel execution:** run independent destination research and initial logistics research concurrently.
- **Dependency management:** combine research results before finalizing the geographical schedule and budget.
- **Conditional routing:** route the reviewed itinerary to completion or revision according to validation results.
- **Feedback loops:** revise the itinerary when the review identifies a constraint violation, then recalculate costs and review the updated plan.
- **Bounded revisions:** limit revision attempts and clearly report unresolved constraints when a valid plan cannot be produced.

All agents contribute to a common structured itinerary format. The application uses LangGraph as its sole multi-agent framework.

## End-to-End Workflow

```mermaid
flowchart TD
    A[User Travel Request] --> B[Parse Requirements / Orchestrator]
    B --> C[Destination Research Agent]
    B --> D[Logistics Agent: Initial Research]
    C --> E[Orchestrator: Combine Findings]
    D --> E
    E --> F[Logistics Agent: Finalize Schedule]
    F --> G[Budget Agent]
    G --> H[Review Agent]
    H -->|Pass| I[Final Itinerary]
    H -->|Revise within attempt limit| J[Orchestrator: Coordinate Revisions]
    J --> E
    H -->|Attempt limit reached| K[Report Unresolved Constraints]
```

The application should display which agent is executing, what information it produces, and how the overall plan changes during review.

## Technology Stack

| Component | Technology |
| --- | --- |
| Development environment | Cursor |
| Programming language | Python |
| Multi-agent framework | LangGraph |
| LLM | Configurable LLM provider |
| Frontend | Next.js, React, and TypeScript; deployed on Vercel |
| Backend API | FastAPI exposing the Python/LangGraph planning workflow |
| Backend hosting | Separate persistent Python service; Railway is a candidate |
| Optional development UI | Streamlit for local agent debugging only |
| Data | JSON / SQLite with optional free external data integrations |
| Validation | Pydantic schemas and rule-based budget and itinerary checks |

## MVP Scope and Success Criteria

Initial scope: Dubai only, covering short trips of **1–7 days**, with budget calculations in **AED**.

The project will be considered successful when it can:

1. Accept natural-language travel requirements and produce a structured Dubai itinerary.
2. Demonstrate meaningful collaboration among specialized agents using LangGraph.
3. Generate realistic travel schedules and estimated budgets using available data.
4. Detect and revise at least one itinerary constraint violation.
5. Visualize agent execution, shared context, review feedback, and itinerary revisions.
6. Complete the planning workflow using the curated local dataset without paid Google Maps APIs.
7. Provide a responsive web interface for entering requests, observing agent progress, inspecting revisions, and exploring the itinerary and budget.

## Expected Outcome

A working, interactive multi-agent prototype that helps technical and nontechnical audiences understand agent specialization, orchestration, collaboration, shared context, and validation through a practical travel-planning use case.
