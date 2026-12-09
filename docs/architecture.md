# Architecture specification

**Course:** Conversational AI (S1-26_AIMLCZG521)
**Assessment:** Assignment 1, Phase I — Core Implementation
**Group:** 82
**Report file name:** Group_82_A1_PhaseI_Report.pdf
**Project:** P10 — Constraint-Aware Travel Planner
**Members:** Sanjay V B (2024ac05231), Prathap Wagle (2025aa05032), Vignesh M (2025ab05307), Gopinath V (2025aa05089). **Coordinator:** Prathap Wagle.

This document is the problem statement and the system architecture the Phase I brief asks the group to submit. It covers the domain, the five use cases, both required diagrams, the sequence of a revision turn, component responsibilities, the data each component passes, and the pinned libraries.

## 1. Allotted project

Last four digits: 5231, 5032, 5307, 5089.
Sum = 20659. `20659 mod 50 = 9`. `P = 9 + 1 = 10`.

P10 requires the group to collect destination, budget, and dates over turns, call validated mock route and cost tools, and revise the itinerary when a constraint changes. The two Phase I capabilities are **L4 tools / function calling** and **L5 memory**. The running service is FastAPI. Streamlit is the web client and only posts each message to that service. Appendix A lists Python, FastAPI, and mock APIs as a possible stack.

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
| UC-02 | First feasible quote | UC-01. The utterance does not say Jaipur. “From Bengaluru, 10–12 Dec 2026, budget 20000.” | Load Jaipur. Store origin, dates, and budget. Call route, stay, budget, and build. Write itinerary v1. | Draft plan from Bengaluru to Jaipur, 2026-12-10 to 2026-12-12. Transport 3600 INR, stay 5000 INR, total 8600 INR. Against your budget of 20000 INR, the difference is 11400 INR. This is a draft and not a booking. The day list is stored on the itinerary, not repeated in this sentence. | Amounts equal the tool JSON. v1 is active. | L2, L4, L5 |
| UC-03 | Revise the budget | UC-02. Active v1. “My budget is 15000.” No city and no date in this text. | Load the other slots. Set budget 15000. Supersede v1. Call the tools with the stored cities and dates. Store v2. | The same draft sentence as UC-02, with budget 15000 and difference 6400 INR. It does not say the budget changed from 20000. Jaipur, Bengaluru, and 10–12 Dec are used from memory. | Tool arguments equal stored slots and are absent from this utterance. v2 active. v1 superseded. | L4, L5 |
| UC-04 | Revise the dates | UC-03. Budget 15000. “Make it only 10–11 Dec 2026.” | Nights become 1. Supersede v2. Stay becomes 2500. Total 6100. Store v3 with two days. | Draft plan from Bengaluru to Jaipur, 2026-12-10 to 2026-12-11. Transport 3600 INR, stay 2500 INR, total 6100 INR. Against your budget of 15000 INR, the difference is 8900 INR. This is a draft and not a booking. | v3 active. v2 superseded. Cities unchanged. Total 6100. | L4, L5 |
| UC-05 | Recall the stored plan | UC-04. Active v3. “What happens on day 1, and what is my budget?” | Read v3 and the budget slot. No tool call. | Day 1: 2026-12-10 train from Bengaluru to Jaipur. Your budget is 15000 INR. | The reply contains the stored day text and the budget slot. This turn’s `tool_trace` is empty. | L3, L5 |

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

One turn follows the path the brief requires: user input, orchestrator, tool and memory operations, validated output. Figure 1 labels where the task row is read and where it is written.

The page at `src/app.py` is Streamlit. It keeps only the session id in the browser. FastAPI in `src/api.py` calls `handle_turn` in `src/orchestrator.py`. That function is the only place that decides the reply.

![Figure 1. Overall architecture](diagrams/overall-architecture.png)

1. Streamlit sends `POST /sessions/{id}/messages` with the user text.
2. Preprocess trims the text, rejects input over 1000 characters, and case-folds the six city names.
3. The orchestrator **reads** the task row before it interprets the message.
4. The extractor returns a JSON slot delta only. It does not return a fare. This is `SlotExtractor` in `src/extractor.py`. The graded path is those rules. It does not call a model.
5. If a required slot changed or was filled, the orchestrator calls `CatalogueTools.run_sequence(slots)`. That runs `lookup_route`, `estimate_stay`, `check_budget`, and `build_itinerary` only when the trip fits the budget. The tools do not invent a fare.
6. `validate_reply` in `src/validate_reply.py` looks at amounts written as "<number> INR". An amount that is not in the tool trace is replaced by the fixed refusal sentence.
7. The orchestrator **writes** the slots, the trace, and the reply to `SqliteMemory`. The file is `data/sessions.sqlite`. A restart still has the trip.

`GET /health` returns `{"status":"ok"}`. `http://127.0.0.1:8000/` has no page, so the browser shows `{"detail":"Not Found"}`. Swagger is at `/docs`.

Orchestration is a workflow, which is the Session 3 pattern for a form-like task. A tool call runs only after the required slots exist. An open agent loop is the later L9 pattern and is not used here.

## 6. Components and how they interact

![Figure 2. Component diagram](diagrams/component-diagram.png)

| Component | Module now | Responsibility | Receives | Produces |
|---|---|---|---|---|
| Streamlit client | `src/app.py` | Draw the chat. Post the text. | User text | `POST` body `{text}` |
| FastAPI | `src/api.py` | Sessions, health, and one message route | HTTP request | `{reply, step, slots, tool_trace, itinerary_id}` |
| Preprocess | `src/preprocess.py` | Length, whitespace, city case-fold | Raw text | Cleaned text or HTTP 422 |
| Orchestrator | `src/orchestrator.py` | `handle_turn` | Cleaned text, task row | Step, reply, save |
| Extractor | `SlotExtractor` in `src/extractor.py` | Slot keys from the user sentence | Text and state | JSON slot delta |
| Memory | `SqliteMemory` in `src/memory/store.py` | Task row in `data/sessions.sqlite` | Session id | Slots, messages, itinerary |
| Tools | `CatalogueTools` in `src/tools/` | Price the saved slots from the catalogue | Saved slots | Trace, itinerary or `not_found` |
| Reply check | `validate_reply` in `src/validate_reply.py` | INR amounts must already be in the trace | Reply and trace | Reply, or a refusal to show a fare |
| Contracts | `src/contracts.py` | The five required slot names and an empty task row | — | Names shared by the modules |

`src/standins.py` still contains the first-shell classes. `src/api.py` does not construct them. The Streamlit file stays a client.

### Interfaces

| Boundary | Contract |
|---|---|
| `POST /sessions` | Response `{session_id}`. Creates an empty task row. |
| `POST /sessions/{id}/messages` | Body `{text}`. Response is the `handle_turn` object. |
| `GET /health` | `{status: "ok"}`. |
| `memory.load` / `memory.save_turn` | Read and write slots, messages, and itinerary for one session. |
| `extractor.slot_delta(text, state)` | Dict of slot keys only. |
| `tools.run_sequence(slots)` | `{tool_trace, itinerary or null, error}`. |
| `lookup_route(origin, destination)` | `{status: ok, origin, destination, mode, distance_km, duration_hours, one_way_inr}` or `{status: not_found}`. |
| `estimate_stay(destination, nights)` | Task 2. `{nightly_inr, stay_inr}`. |
| `check_budget(transport_inr, stay_inr, budget_inr)` | Task 2. `{feasible, total_inr, surplus_or_deficit_inr}`. |
| `build_itinerary(...)` | Task 2. `{days, total_inr}` copied from earlier results. Called only when feasible. |

The tool arguments must be the saved slots. A city that is missing from the current sentence still has to be the city stored on the previous turn.

### Decision logic

This is the order in `handle_turn` today.

1. Preprocess the turn. Empty text or more than 1000 characters returns HTTP 422 and writes nothing.
2. Read the task row.
3. If the text asks to book, pay, or asks about a visa or the weather, reply with the planning scope. No tool call.
4. Obtain a JSON slot delta.
5. Apply the delta. An end date before the start date, or a budget outside 1000 to 200000, is not stored.
6. If the user asks about the stored plan and no slot changed, answer from the task row. No tool call.
7. If a required slot is missing, ask for it. No tool call.
8. If a required slot changed and all five are present, call `tools.run_sequence` with the saved slots.
9. Check INR amounts against the trace when a trace exists.
10. Write the messages, slots, and trace.

L2 controls are a clarification for missing slots, a line that the plan is a draft and not a booking, and a fallback for out-of-scope requests. There is no booking confirmation because the assistant cannot book.

## 7. Sequence: revising a constraint

Figure 3 is the UC-03 path through the code that exists now. The user utterance is only the new budget. The read returns the cities and dates stored on the earlier turn. `run_sequence` receives those saved slots.

`run_sequence` expands into `lookup_route`, `estimate_stay`, `check_budget`, and `build_itinerary`. The write stores itinerary v2 and marks v1 `superseded`.

![Figure 3. UC-03 sequence](diagrams/sequence-uc03.png)

```mermaid
sequenceDiagram
    actor User
    participant Page as Streamlit
    participant API as FastAPI
    participant Orch as handle_turn
    participant Mem as Task memory
    participant Tools as run_sequence
    User->>Page: My budget is 15000
    Page->>API: POST /sessions/{id}/messages
    API->>Orch: cleaned text and session id
    Orch->>Mem: READ slots and active itinerary
    Mem-->>Orch: Bengaluru, Jaipur, 10-12 Dec, budget 20000
    Orch->>Orch: slot delta budget_inr = 15000
    Orch->>Tools: run_sequence with saved slots
    Note over Tools: Task 2 expands this into route, stay, budget, and build
    Tools-->>Orch: trace and itinerary v2
    Orch->>Mem: WRITE budget 15000 and the new reply
    API-->>Page: JSON reply
    Page-->>User: show the reply
```

NT-02 is the tool-failure sequence. `lookup_route(Goa, Delhi)` returns `{status: not_found}`. The reply has no fare.

NT-01 stops before any tool. The slot check rejects an end date before the start date, and the task row is left unchanged.

## 8. What is retained between turns

| Record | Where it is stored | Used for |
|---|---|---|
| Task slots and step | SQLite, `data/sessions.sqlite` | The next tool call and the next question |
| Itinerary | SQLite, `active` or `superseded` | Revision and UC-05 recall |
| Recent messages | SQLite, last six | Short-term wording |
| Tool trace | SQLite, on the saved turn | Reply check and the report evidence |
| Browser session id | `st.session_state` only | So the page can call the same session |
| User profile across sessions | Not stored | Phase I has no cross-session profile |

The L5 evidence is the task row, not the latest sentence. UC-03 passes only when the tool arguments contain Jaipur and the dates even though the current sentence does not. Stopping the API and starting it again still loads that row.

## 9. Frameworks, libraries, and versions

`requirements.txt` is the list a teammate installs. These versions were checked on PyPI on 7 Dec 2026. Python 3.11 or newer is required.

| Piece | Distribution | Version | Why it is here |
|---|---|---|---|
| Runtime | CPython | 3.11 or newer | Course language. 3.12 is the version used while writing this shell. |
| HTTP API | fastapi | 0.165.2 | Session and message endpoints. |
| ASGI server | uvicorn | 0.56.0 | Serves the FastAPI app. |
| Web layer used by FastAPI | starlette | 1.10.0 | Installed with FastAPI. Request and response handling. |
| Schemas | pydantic | 2.14.4 | Checks the message body. |
| Pydantic runtime | pydantic-core | 2.50.5 | Installed with Pydantic 2.14.4. |
| Chat page | streamlit | 1.68.0 | The web client. |
| Client HTTP calls | httpx | 0.29.0 | Streamlit calls the API. Pytest uses it too. |
| Tests | pytest | 9.2.0 | `pytest tests`. |

No model client is installed. `SlotExtractor` is explicit rules, which the brief allows. No API key is required.

### Latency, reliability, and cost

| Choice | Latency | Reliability | Cost |
|---|---|---|---|
| FastAPI plus Streamlit plus Pydantic | Local. One `handle_turn` per message. | The page and the API share one task row. The browser holds only the session id. | No licence fee. |
| SQLite memory | One file read and write per turn. | `data/sessions.sqlite` is still there after the API stops. | None. |
| Catalogue tools | Returns at once from `data/catalogue.json`. | The same slots always get the same fare. A missing pair is `not_found`. No guessed fare. | None. |
| Rule extractor | Local. No network call. | The extractor returns slot keys only. | None. The fare stays with the tools. |

## 10. Error handling

| Case | Where it stops | What the user sees | What is stored |
|---|---|---|---|
| Text over 1000 characters | Preprocess, HTTP 422 | Ask for a shorter message | Nothing new |
| Unknown session id | FastAPI, HTTP 404 | Start again from the home page | Nothing new |
| End date before start date | `apply_delta` | Ask for a valid range | Slots unchanged. No tool call. |
| Budget outside 1000–200000 | `apply_delta` | Ask for a budget in range | Slots unchanged |
| Route missing, such as Goa–Delhi | `lookup_route` | The catalogue has no such route | `not_found` trace. No fare. |
| Total above budget | `check_budget` | Deficit from the tool | No call to `build_itinerary`. |
| INR amount absent from the trace | Reply check | The fare is withheld | The mismatch stays in the reply text |

## 11. Four tasks

The work splits on the function names in `src/contracts.py`. Names and files are also in `CONTRIBUTIONS.md`.

| Task | Owner | What was done | Code |
|---|---|---|---|
| 1. Conversation shell | Prathap Wagle (2025aa05032), coordinator | The Streamlit page only posts the text. FastAPI calls `handle_turn`, which asks for a missing slot, refuses a booking, a payment, a visa, or the weather, and calls the tools only when origin, destination, dates, and budget are all valid. | `src/api.py`, `src/app.py`, `src/orchestrator.py`, `src/preprocess.py`, `src/contracts.py`, `tests/test_shell.py` |
| 2. Tools and catalogue | Sanjay V B (2024ac05231) | Six mock cities in `data/catalogue.json`. `lookup_route`, `estimate_stay`, `check_budget`, and `build_itinerary` price the saved slots. Bengaluru–Jaipur is 8600 INR for two nights and 6100 for one. Goa–Delhi is `not_found`. An over-budget trip is not built. | `data/catalogue.json`, `src/tools/` |
| 3. Memory and slots | Vignesh M (2025ab05307) | SQLite at `data/sessions.sqlite` keeps the slots, the last six messages, and the itinerary after a restart. A reversed date or a budget outside 1000–200000 is rejected. A later change marks the old itinerary `superseded` and stores a new one. | `src/memory/store.py`, `src/slots.py` |
| 4. Extractor, reply check, and dialogue tests | Gopinath V (2025aa05089) | Rules read origin, destination, dates, and budget, including `20,000` as one amount, and never return a fare. `validate_reply` blocks an INR amount that is not in the tool trace. The dialogue tests run UC-01 through UC-05 in one session, then NT-01, NT-02, and NT-03. | `src/extractor.py`, `src/validate_reply.py`, `tests/test_dialogues.py` |

`src/api.py` already points `memory`, `extractor`, and `tools` at those modules. The Streamlit page stays a client. `src/standins.py` is not wired in.

## 12. What this file covers in the brief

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
