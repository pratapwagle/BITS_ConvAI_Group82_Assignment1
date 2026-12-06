# Architecture specification

**Course:** Conversational AI (S1-26_AIMLCZG521)
**Assessment:** Assignment 1, Phase I — Core Implementation
**Group:** 82
**Report file name:** Group_82_A1_PhaseI_Report.pdf
**Project:** P10 — Constraint-Aware Travel Planner
**Registration numbers:** 2024ac05231, 2025aa05032, 2025ab05307, 2025aa05089

This document is the problem statement and the system architecture the Phase I brief asks the group to submit. It covers the domain, the five use cases, both required diagrams, the sequence of a revision turn, component responsibilities, the data each component passes, and the pinned libraries. Legal names and the coordinator still go on the report cover.

## 1. Allotted project

Last four digits: 5231, 5032, 5307, 5089.
Sum = 20659. `20659 mod 50 = 9`. `P = 9 + 1 = 10`.

P10 requires the group to collect destination, budget, and dates over turns, call validated mock route and cost tools, and revise the itinerary when a constraint changes. The two Phase I capabilities are **L4 tools / function calling** and **L5 memory**. The Appendix A stack is Python, FastAPI, and mock APIs.

Phase II is a plan only: live inventory tools and itinerary replanning. It is not built or tested in this phase. L6–L8 (embeddings, vector search, RAG) and L9–L16 are outside this design.

## 2. Problem statement

**Title.** Constraint-Aware Travel Planner (P10).

**Domain and problem.** A traveller planning one domestic round trip must hold a single itinerary inside an origin, a destination, a date window, and a total budget in INR. When a constraint changes, the day plan and the cost have to be recomputed from a fixed catalogue. A one-shot form does not show which earlier constraint is still in force or what the new total is.

**Expected benefit.** After each turn the user sees either the next missing field or a costed day plan whose figures match the tool output, including a revised plan after a budget or date change.

**Intended users.** One person drafting a synthetic domestic trip. The assistant informs only. It does not book, pay, or read live inventory.

**Why a conversation.** Destination, origin, dates, and budget arrive on different turns and are then revised. The assistant asks only for missing fields, keeps the rest, calls route and cost tools, and explains the new plan.

**Functional requirements.**

| ID | Requirement | Lessons |
|---|---|---|
| FR1 | Accept a session and a text turn. Preprocess the text, then update explicit slots. | L1–L3 |
| FR2 | Ask for any missing required slot. Call no tool until origin, destination, start date, end date, and budget are valid. | L2, L3 |
| FR3 | When the required slots are valid, emit allowlisted tool calls and run them in the application. | L4 |
| FR4 | Persist slots, messages, tool traces, and itinerary versions in SQLite. | L5 |
| FR5 | On a later change to one slot, keep the other slots, supersede the active itinerary, call the tools again, and store a new itinerary when the trip is feasible. | L4, L5 |
| FR6 | Reject invalid dates, unknown routes, and over-budget totals with the tool or validator result. Do not invent a fare. | L2, L4 |
| FR7 | Answer a follow-up about the active plan from the stored itinerary. | L5 |

**Constraints.** Synthetic catalogue only. Six cities. Round trip only: transport cost is twice the one-way fare. Nights = `(end_date - start_date).days` and must be at least 1. Budget is an integer from 1000 to 200000 INR. One traveller. User text at most 1000 characters. Tools do not use the network. Phase I code maps only to L1–L5.

**Exclusions.** Live APIs, payments, bookings, multi-city trips, visas, weather, group travel, hotel-class search, embeddings, and RAG. Phase II live inventory and automatic replanning.

**Measurable objectives.**

- UC-01 through UC-05 run on the API and match the pinned totals in section 4.
- UC-03 calls `lookup_route` and `estimate_stay` with Jaipur, Bengaluru, and 10–12 Dec 2026 even though that utterance contains none of those values.
- UC-03 and UC-04 each leave exactly one active itinerary, and the previous id is `superseded`.
- NT-01 makes no tool call. NT-02 returns `not_found` and no fare. NT-03 returns deficit 9000 and stores no itinerary.

### Why L4 and L5 fit

L4 fits because a fare or a route is external catalogue data. Session 1 states that an LLM has no access to that data and is unreliable at arithmetic. The only source of distance, duration, and rupees is a validated tool result.

L5 fits because a revision turn often names only the field that changed. Session 5 states that a finished turn is discarded unless memory keeps it. The L5 mechanism is the SQLite task record: slots plus itinerary versions. The last six messages are short-term prompt context. A test passes L5 only when the tool arguments equal the stored slots and those city and date values do not appear in the current user utterance.

## 3. Five use cases

One session, in this order. The graded report table uses these columns.

| ID | Task goal | User input and prior context | Expected system operation | Expected response | Success condition | Lessons |
|---|---|---|---|---|---|---|
| UC-01 | Collect a partial request | Empty session. “Plan a trip to Jaipur.” | Write `destination=Jaipur`. Step stays `collect`. No tool call. State write. | Ask for origin, dates, and budget. Name Jaipur as already stored. | Slot is Jaipur. `tool_trace` is empty. | L1–L3, L5 |
| UC-02 | First feasible quote | UC-01. The utterance does not say Jaipur. “From Bengaluru, 10–12 Dec 2026, budget 20000.” | Load Jaipur. Store origin, dates, and budget. Call route, stay, budget, and build. Write itinerary v1. | Three-day draft. Transport 3600, stay 5000, total 8600, surplus 11400. State that this is not a booking. | Amounts equal the tool JSON. v1 is active. | L2, L4, L5 |
| UC-03 | Revise the budget | UC-02. Active v1. “My budget is 15000.” No city and no date in this text. | Load the other slots. Set budget 15000. Supersede v1. Call the tools with the stored cities and dates. Store v2. | Budget changed from 20000 to 15000. Jaipur, Bengaluru, and 10–12 Dec come from memory. Total 8600. Surplus 6400. | Tool arguments equal stored slots and are absent from this utterance. v2 active. v1 superseded. | L4, L5 |
| UC-04 | Revise the dates | UC-03. Budget 15000. “Make it only 10–11 Dec 2026.” | Nights become 1. Supersede v2. Stay becomes 2500. Total 6100. Store v3 with two days. | Two-day plan. Stay 2500, transport 3600, total 6100, surplus 8900. | v3 active. v2 superseded. Cities unchanged. Total 6100. | L4, L5 |
| UC-05 | Recall the stored plan | UC-04. Active v3. “What happens on day 1, and what is my budget?” | Read v3 and the budget slot. No tool call. | Day 1 is 10 Dec 2026, train Bengaluru to Jaipur. Budget is 15000. | Sentences match the stored day text and slot. This turn’s `tool_trace` is empty. | L3, L5 |

UC-03 is the multi-turn case that uses prior context. L4 is evidenced by the tool traces of UC-02, UC-03, and UC-04. L5 is evidenced by UC-03 and UC-05.

Two further executions are required, plus one over-budget run:

- **NT-01.** “From Delhi to Mumbai, 12 Dec 2026 to 10 Dec 2026, budget 15000.” End before start. No tool call. Slots are not stored.
- **NT-02.** “From Goa to Delhi, 10–12 Dec 2026, budget 20000.” `lookup_route` returns `not_found`. No fare.
- **NT-03.** “From Delhi to Mumbai, 10–11 Dec 2026, budget 3000.” Tools run. Total 12000. Deficit 9000. `build_itinerary` is not called.

## 4. Pinned catalogue

File `data/catalogue.json`. Tests read this file. Routes are one-way and symmetric. Any other pair, including Goa–Delhi, returns `status: not_found`.

| Origin | Destination | Mode | km | Hours | One-way INR |
|---|---|---|---|---|---|
| Bengaluru | Jaipur | train | 1500 | 24 | 1800 |
| Delhi | Mumbai | flight | 1150 | 2 | 4000 |
| Delhi | Jaipur | train | 280 | 5 | 800 |
| Mumbai | Goa | train | 600 | 12 | 1200 |
| Chennai | Bengaluru | train | 350 | 6 | 900 |
| Bengaluru | Mumbai | flight | 850 | 2 | 4500 |

Nightly stay, standard only: Jaipur 2500, Mumbai 4000, Delhi 3000, Goa 3500, Bengaluru 3000, Chennai 2800.

Round-trip transport = `2 * one_way`. Stay = `nights * nightly`. Total = transport + stay.

- Bengaluru–Jaipur, 2026-12-10 to 2026-12-12: nights 2, transport 3600, stay 5000, **total 8600**.
- Same cities, 2026-12-10 to 2026-12-11: nights 1, transport 3600, stay 2500, **total 6100**.
- Delhi–Mumbai, 2026-12-10 to 2026-12-11: nights 1, transport 8000, stay 4000, **total 12000**.

For 10–12 Dec the day plan is depart, stay, return. For 10–11 Dec it is depart, then return. Costs in the plan are copied from the tool results. The model does not add them.

## 5. Overall architecture

One turn follows the path the brief requires: user input, orchestrator, tool and memory operations, validated output. Figure 1 labels where conversation state is read and where it is written.

![Figure 1. Overall architecture](diagrams/overall-architecture.png)

1. The CLI or HTTP client sends the user text with a session id.
2. Preprocess trims the text, rejects input over 1000 characters, and case-folds city names against the catalogue.
3. The orchestrator **reads** the SQLite task row before the model call.
4. The model returns a JSON slot delta only. Temperature is 0. It does not return the fare.
5. If a required slot changed or was filled, the registry runs the allowlisted tools against the catalogue.
6. The reply validator checks every INR amount against the tool trace.
7. The orchestrator **writes** the new slots, the trace, and the itinerary version after validation.

Orchestration is a workflow, which is the Session 3 pattern for a form-like task. A bounded tool loop runs only after the required slots exist. An open agent loop is the later L9 pattern and is not used here.

## 6. Components and how they interact

![Figure 2. Component diagram](diagrams/component-diagram.png)

| Component | Module | Responsibility | Receives | Produces |
|---|---|---|---|---|
| CLI | `src/cli.py` | Demo client for the video and the evaluator | User text | `POST` body `{text}` |
| FastAPI | `src/app.py` | Session and message endpoints | HTTP request | `{reply, step, slots, tool_trace, itinerary_id}` |
| Preprocess | `src/preprocess.py` | Length, whitespace, city case-fold | Raw text | Cleaned text or a length error |
| Orchestrator | `src/orchestrator.py` | Goal step and the per-turn loop | Cleaned text, task row | Slot delta applied, tool calls, save |
| Prompt builder | inside the orchestrator | Assemble this call’s context | Rules, slots, last 6 messages | Message list |
| LLM client | `src/llm.py` | Structured slot extraction | Prompt, temperature 0 | JSON slot delta |
| Offline extractor | `src/llm.py` | Same JSON contract without an API key | Prompt | Slot delta and tool-call JSON, never canned prose |
| Slot checks | `src/slots.py` | Dates, city enum, budget range | Slot delta | Accepted slots or a validation error |
| Tool registry | `src/tools/registry.py` | Allowlist, Pydantic, cap of 4, no third identical call | Tool name and arguments | Tool result or a structured error |
| `lookup_route` | `src/tools/route.py` | Route and one-way fare | origin, destination | Route object or `{status: not_found}` |
| `estimate_stay` | `src/tools/stay.py` | Stay cost | destination, nights | `{nightly_inr, stay_inr}` |
| `check_budget` | `src/tools/budget.py` | Feasibility | transport, stay, budget | `{feasible, total_inr, surplus_or_deficit_inr}` |
| `build_itinerary` | `src/tools/itinerary.py` | Day plan from tool figures | Earlier tool results | `{days, total_inr}`, only when feasible |
| Reply validator | `src/validate_reply.py` | Stop a guessed fare | Draft reply, tool trace | Reply whose INR amounts exist in the trace |
| Memory store | `src/memory/store.py` | L5 task memory | Session id | Task row, messages, itinerary versions |
| Catalogue | `data/catalogue.json` | Synthetic fares | Tool read | One route or one nightly rate |
| Error paths | registry and orchestrator | Return the failure instead of a fare | Invalid input or `not_found` | Clarification, `not_found`, or deficit |

### Interfaces

| Boundary | Contract |
|---|---|
| `POST /sessions` | Response `{session_id}`. Creates an empty task row. |
| `POST /sessions/{id}/messages` | Body `{text}`. Response `{reply, step, slots, tool_trace, itinerary_id}`. |
| Memory `load` / `save_turn` | Read and write slots, messages, and itinerary status for one session. |
| `lookup_route(origin, destination)` | `{mode, distance_km, duration_hr, one_way_inr}` or `{status: not_found}`. |
| `estimate_stay(destination, nights)` | `{nightly_inr, stay_inr}`. |
| `check_budget(transport_inr, stay_inr, budget_inr)` | `{feasible, total_inr, surplus_or_deficit_inr}`. |
| `build_itinerary(...)` | `{days, total_inr}` copied from earlier results. Called only when `feasible` is true. |

The registry refuses tool arguments that differ from the stored slots. A model cannot substitute a city the user did not give and that memory does not hold.

### Decision logic

1. Preprocess the turn.
2. Read the task row and the last six messages.
3. Obtain a JSON slot delta. Temperature 0.
4. Apply the delta in code. Invalid dates or an out-of-range budget are not stored.
5. If a required slot is missing, ask for it. No tool call.
6. If all required slots are valid and this turn filled or changed one, call `lookup_route`, `estimate_stay`, `check_budget`, and `build_itinerary` only when feasible.
7. If the user asks about the active plan and no slot changed, read SQLite and answer. No tool call.
8. If the request is booking, payment, a visa, or weather, reply with the planning scope. No tool call.
9. Validate the reply. On an INR mismatch, replace the amounts from the trace and log the failure.
10. Write messages, slots, trace, token counts, and latency. Supersede the previous active itinerary when a new one is stored.

L2 controls are a clarification for missing slots, a line that the plan is a draft and not a booking, a fallback for out-of-scope requests, and an uncertainty line when the route tool returns `not_found`. There is no booking confirmation because the assistant cannot book.

## 7. Sequence: revising a constraint

Figure 3 is UC-03. The user utterance is only the new budget. The read returns Bengaluru, Jaipur, and 10–12 Dec 2026 from the previous turn. When `check_budget` returns feasible, `build_itinerary` copies those figures into the day plan, and the write then marks v1 superseded and v2 active.

![Figure 3. UC-03 sequence](diagrams/sequence-uc03.png)

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI
    participant Orch as Orchestrator
    participant Mem as SQLite memory
    participant Model as LLM client
    participant Tools as Tool registry
    User->>API: My budget is 15000
    API->>Orch: text and session id
    Orch->>Mem: READ slots and itinerary v1
    Mem-->>Orch: Bengaluru, Jaipur, 10-12 Dec, budget 20000
    Orch->>Model: rules, slot JSON, last 6 messages, utterance
    Model-->>Orch: slot delta budget_inr = 15000
    Orch->>Tools: lookup_route(Bengaluru, Jaipur)
    Tools-->>Orch: one_way 1800, transport 3600
    Orch->>Tools: estimate_stay(Jaipur, 2)
    Tools-->>Orch: stay 5000
    Orch->>Tools: check_budget(3600, 5000, 15000)
    Tools-->>Orch: feasible, total 8600, surplus 6400
    Orch->>Tools: build_itinerary from those figures
    Tools-->>Orch: three-day plan, total 8600
    Orch->>Mem: WRITE budget 15000, v1 superseded, v2 active
    API-->>User: revised draft, total 8600, not a booking
```

NT-02 is the tool-failure sequence. After the slots are valid, `lookup_route(Goa, Delhi)` returns `{status: not_found}`. The orchestrator does not call `estimate_stay` or `build_itinerary`. The reply says the catalogue has no such route and contains no fare.

NT-01 stops before any tool. The slot check rejects an end date before the start date, and the task row is left unchanged.

## 8. What is retained between turns

| Record | Where | Lifetime | Used for |
|---|---|---|---|
| Task slots and step | SQLite | This session, including a process restart | The next tool call and the next question |
| Itinerary versions | SQLite, status `active` or `superseded` | This session | Revision and UC-05 recall |
| Last 6 messages | SQLite, copied into the prompt | This session | Pronouns and short-term wording |
| Tool trace | SQLite, on the itinerary row | This session | Reply validation and the report evidence |
| User profile across sessions | Not stored | — | Phase I has no cross-session profile |

The L5 evidence is the task row. Repeating the latest message is not enough, because UC-03’s latest message does not contain the cities or the dates that the tools receive.

## 9. Frameworks, libraries, and versions

These pins are the Phase I stack. They were read from PyPI on 6 Dec 2026. The application is not built yet, so these versions are the ones `requirements.txt` will install. Python 3.12.3 is the runtime used to check this document. FastAPI 0.165.2 and Uvicorn 0.55.0 both require Python 3.11 or newer.

| Piece | Distribution | Version | Why it is here |
|---|---|---|---|
| Runtime | CPython | 3.12.3 | Course language. Minimum for this stack is 3.11. |
| HTTP API | fastapi | 0.165.2 | Appendix A stack. Session and message endpoints. |
| ASGI server | uvicorn | 0.55.0 | Serves the FastAPI app. |
| Web layer pulled in by FastAPI | starlette | 1.10.0 | Request and response handling. Pin it so the install is repeatable. |
| Schemas and tool arguments | pydantic | 2.14.4 | Slot schema and tool-argument checks before a tool runs. |
| Pydantic runtime | pydantic-core | 2.50.5 | Required by Pydantic 2.14.4. |
| Model client | openai | 3.65.0 | OpenAI-compatible chat. Temperature 0. JSON schema for the slot delta. |
| Settings file | python-dotenv | 1.2.4 | Reads placeholders from `.env.example`. No secrets are committed. |
| Tests | pytest | 9.2.0 | Unit tests and the five dialogues. |
| Test HTTP client | httpx | 0.29.0 | Calls the API from pytest. |
| Task memory | sqlite3 in the standard library | SQLite 3.45.1 | External task store. No extra database package. |
| Catalogue | json in the standard library | — | `data/catalogue.json`. |

The OpenAI 3.65.0 client depends on the separate package `httpx2`. That package name is not the test client `httpx` 0.29.0, so both can be installed. `OFFLINE_LLM=1` runs the same tool and memory code without calling the model. Graded transcripts are the live-model runs.

### Latency, reliability, and cost

| Choice | Latency | Reliability | Cost |
|---|---|---|---|
| FastAPI, Pydantic, local tools | Tools under 50 ms. | The same catalogue input returns the same fare. Bad arguments are rejected before the tool body runs. | No licence fee. |
| SQLite | Read and write under 50 ms. | One file. A restart reloads the slots and the active itinerary. | None. |
| One chat call per turn, temperature 0 | Log the latency. Target is one call, not a free loop. | The reply validator replaces INR amounts that are absent from the trace. | Log input and output tokens. Multiply by the provider’s published price for that run. Do not invent the figure. |
| Prompt size | Keeps the call small. | Slots are a structured record, so the full chat is not the memory. | System rules, slot JSON, the last six messages, and the current turn. |

## 10. Error handling

| Case | Where it stops | What the user sees | What is stored |
|---|---|---|---|
| Text over 1000 characters | Preprocess | Ask for a shorter message | Nothing new |
| End date before start date | Slot checks | Ask for a valid range | Slots unchanged. No tool call. |
| Budget outside 1000–200000 | Slot checks | Ask for a budget in range | Slots unchanged |
| Route missing, such as Goa–Delhi | `lookup_route` | The catalogue has no such route | `not_found` trace. No fare. No itinerary. |
| Total above budget | `check_budget` | Deficit from the tool | No call to `build_itinerary`. No itinerary row. |
| Tool arguments differ from stored slots | Registry | Structured error, then one retry inside the cap of 4 | Failed call is logged |
| Same tool and arguments a third time | Registry | Stop and explain | No further call |
| Reply contains an INR amount absent from the trace | Reply validator | Amounts replaced from the trace | The mismatch is logged |

## 11. What this file covers in the brief

| Brief item | Section |
|---|---|
| Problem statement items (a) to (e), benefit, requirements, constraints, exclusions, objectives | Section 2 |
| Five use cases with every required column | Section 3 |
| L1–L8 map and why L4 and L5 were selected | Sections 1 and 2 |
| Overall architecture and component diagram, with state read and state write labelled | Sections 5 and 6, Figures 1 and 2 |
| Interaction and interfaces | Section 6 |
| Sequence of a multi-turn revision | Section 7, Figure 3 |
| Context retained between turns, beyond the latest message | Section 8 |
| Frameworks, libraries, and versions, with latency, reliability, and cost | Section 9 |
| Input preprocessing, prompting, application logic, state, L4, L5, output validation, error handling | Sections 6 and 10 |
| One Phase II enhancement, not implemented | Section 1 |

The graded PDF still needs the live transcripts, the test table, the contribution matrix, and the Microsoft Stream link. Those depend on the implementation. This specification is the design those parts must follow.
