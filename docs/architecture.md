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

One turn follows the path the brief requires: user input, orchestrator, tool and memory operations, validated output. Figure 1 labels where the task row is read and where it is written.

The page at `src/app.py` is Streamlit. It keeps only the session id in the browser. FastAPI in `src/api.py` calls `handle_turn` in `src/orchestrator.py`. That function is the only place that decides the reply.

![Figure 1. Overall architecture](diagrams/overall-architecture.png)

1. Streamlit sends `POST /sessions/{id}/messages` with the user text.
2. Preprocess trims the text, rejects input over 1000 characters, and case-folds the six city names.
3. The orchestrator **reads** the task row before it interprets the message.
4. The extractor returns a JSON slot delta only. It does not return a fare. Today this is `StandInExtractor`. Task 4 replaces it with the model at temperature 0.
5. If a required slot changed or was filled, the orchestrator calls `tools.run_sequence(slots)`. Today `StandInTools` returns `tools_not_connected` and does not invent a fare. Task 2 replaces that call with `lookup_route`, `estimate_stay`, `check_budget`, and `build_itinerary`.
6. The reply check looks at amounts written as "<number> INR". Task 4 moves this check into `src/validate_reply.py`.
7. The orchestrator **writes** the slots, the trace, and the reply. Today the write goes to `StandInMemory`, which is a dictionary and is cleared when the API process stops. Task 3 replaces it with SQLite.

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
| Extractor | `StandInExtractor` in `src/standins.py` | Slot keys from a few plain phrases | Text and state | JSON slot delta |
| Memory | `StandInMemory` in `src/standins.py` | Task row for this process | Session id | Slots, messages, itinerary |
| Tools | `StandInTools` in `src/standins.py` | Keep the call shape without a fare | Saved slots | `error: tools_not_connected` |
| Reply check | inside `handle_turn` until Task 4 | INR amounts must already be known | Reply and trace | Reply, or a refusal to show a fare |
| Contracts | `src/contracts.py` | The five required slot names and an empty task row | — | Names the other tasks implement |

Task 2 replaces `StandInTools` with `src/tools/` and `data/catalogue.json`. Task 3 replaces `StandInMemory` with `src/memory/store.py` and `src/slots.py`. Task 4 replaces `StandInExtractor` and adds `src/validate_reply.py`. The Streamlit file stays a client.

### Interfaces

| Boundary | Contract |
|---|---|
| `POST /sessions` | Response `{session_id}`. Creates an empty task row. |
| `POST /sessions/{id}/messages` | Body `{text}`. Response is the `handle_turn` object. |
| `GET /health` | `{status: "ok"}`. |
| `memory.load` / `memory.save_turn` | Read and write slots, messages, and itinerary for one session. |
| `extractor.slot_delta(text, state)` | Dict of slot keys only. |
| `tools.run_sequence(slots)` | `{tool_trace, itinerary or null, error}`. |
| `lookup_route(origin, destination)` | Task 2. `{mode, distance_km, duration_hr, one_way_inr}` or `{status: not_found}`. |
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
6. If a required slot is missing, ask for it. No tool call.
7. If the user asks about the stored plan and no slot changed, answer from the task row. No tool call.
8. If a required slot changed and all five are present, call `tools.run_sequence` with the saved slots.
9. Check INR amounts against the trace when a trace exists.
10. Write the messages, slots, and trace.

L2 controls are a clarification for missing slots, a line that the plan is a draft and not a booking, and a fallback for out-of-scope requests. There is no booking confirmation because the assistant cannot book.

## 7. Sequence: revising a constraint

Figure 3 is the UC-03 path through the code that exists now. The user utterance is only the new budget. The read returns the cities and dates stored on the earlier turn. `run_sequence` receives those saved slots.

Today the stand-in tool returns `tools_not_connected`, so the reply says a fare cannot be given. When Task 2 replaces that stand-in, the same call expands into `lookup_route`, `estimate_stay`, `check_budget`, and `build_itinerary`, and the write stores itinerary v2.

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
    Tools-->>Orch: trace, or tools_not_connected today
    Orch->>Mem: WRITE budget 15000 and the new reply
    API-->>Page: JSON reply
    Page-->>User: show the reply
```

NT-02 is the tool-failure sequence once Task 2 is connected. `lookup_route(Goa, Delhi)` returns `{status: not_found}`. The reply has no fare.

NT-01 stops before any tool. The slot check rejects an end date before the start date, and the task row is left unchanged.

## 8. What is retained between turns

| Record | Where it is now | Where Task 3 puts it | Used for |
|---|---|---|---|
| Task slots and step | `StandInMemory` dictionary | SQLite | The next tool call and the next question |
| Itinerary | Same dictionary, lost on restart | SQLite, `active` or `superseded` | Revision and UC-05 recall |
| Recent messages | Last six in that dictionary | SQLite, copied into the prompt | Short-term wording |
| Tool trace | On the saved turn | SQLite, on the itinerary row | Reply check and the report evidence |
| Browser session id | `st.session_state` only | Not the task memory | So the page can call the same session |
| User profile across sessions | Not stored | Not stored | Phase I has no cross-session profile |

The L5 evidence is the task row, not the latest sentence. UC-03 passes only when the tool arguments contain Jaipur and the dates even though the current sentence does not. The stand-in already keeps that row until the API process stops. Task 3 makes the same row survive a restart.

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
| Tests | pytest | 9.2.0 | `tests/test_shell.py`. |

A model client is not in `requirements.txt` yet. Task 4 adds it when the stand-in extractor is replaced. No API key is required to run Task 1.

### Latency, reliability, and cost

| Choice | Latency | Reliability | Cost |
|---|---|---|---|
| FastAPI plus Streamlit plus Pydantic | Local. One `handle_turn` per message. | The page and the API share one task row. The browser holds only the session id. | No licence fee. |
| Stand-in memory | Read and write in the process. | The row is lost when the API stops. Task 3's SQLite file is the restart-safe store. | None. |
| Stand-in tools | Returns at once. | The same slots always get `tools_not_connected`. No guessed fare. | None. |
| One extractor call per turn | The stand-in is local. A later model call should stay at one call. | The extractor returns slot keys only. | Log tokens when the model is connected. Do not invent the price. |

## 10. Error handling

| Case | Where it stops | What the user sees | What is stored |
|---|---|---|---|
| Text over 1000 characters | Preprocess, HTTP 422 | Ask for a shorter message | Nothing new |
| Unknown session id | FastAPI, HTTP 404 | Start again from the home page | Nothing new |
| End date before start date | `apply_delta` | Ask for a valid range | Slots unchanged. No tool call. |
| Budget outside 1000–200000 | `apply_delta` | Ask for a budget in range | Slots unchanged |
| Tools not connected yet | `StandInTools` | The constraints are saved and no fare is given | Slots saved. No itinerary. |
| Route missing, such as Goa–Delhi | Task 2 `lookup_route` | The catalogue has no such route | `not_found` trace. No fare. |
| Total above budget | Task 2 `check_budget` | Deficit from the tool | No call to `build_itinerary`. |
| INR amount absent from the trace | Reply check | The fare is withheld | The mismatch stays in the reply text |

## 11. Four tasks

The work splits on the function names in `src/contracts.py`. No person is named here. The contribution matrix records who did the work after the code exists.

| Task | Code | Finished when |
|---|---|---|
| 1. Conversation shell | `src/api.py`, `src/app.py`, `src/orchestrator.py`, `src/preprocess.py`, `src/contracts.py`, `src/standins.py`, `tests/test_shell.py` | Built. Streamlit only posts to FastAPI. A partial request saves the destination and does not call a tool. |
| 2. Tools and catalogue | `data/catalogue.json`, `src/tools/` | Replaces `StandInTools`. Bengaluru–Jaipur is 8600 for two nights and 6100 for one night. Delhi–Mumbai at budget 3000 is total 12000. Goa–Delhi returns `not_found`. |
| 3. Memory and slots | `src/memory/store.py`, `src/slots.py` | Replaces `StandInMemory`. A restart still has the slots. A budget change marks the previous itinerary superseded. |
| 4. Model contract and acceptance tests | the extractor object in `src/api.py`, `src/validate_reply.py`, the eight dialogue tests | Replaces `StandInExtractor`. UC-01 through UC-05, NT-01, NT-02, and NT-03 run against the API. |

Integration is one change in `src/api.py`: point `memory`, `extractor`, and `tools` at the real modules. The Streamlit page stays as it is.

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
