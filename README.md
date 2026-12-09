# BITS ConvAI Group 82 — Assignment 1

Phase I project **P10, Constraint-Aware Travel Planner**, for Conversational AI (S1-26_AIMLCZG521).

Members: Sanjay V B (2024ac05231), Prathap Wagle (2025aa05032), Vignesh M (2025ab05307), Gopinath V (2025aa05089). Coordinator: Prathap Wagle.

Allotment: 5231 + 5032 + 5307 + 5089 = 20659. 20659 mod 50 = 9. P = 10.

Who owns which files is in [CONTRIBUTIONS.md](CONTRIBUTIONS.md). The use cases, pinned fares, and the full component contracts are in [docs/architecture.md](docs/architecture.md).

## Architecture

One turn is user text, then `handle_turn`, then the tool and memory calls, then a checked reply. Streamlit does not decide the trip. FastAPI is the only caller of `handle_turn`.

![Figure 1. Overall architecture](docs/diagrams/overall-architecture.png)

1. The page sends `POST /sessions/{id}/messages` with the user text. The browser keeps only the session id.
2. Preprocess trims the text, rejects more than 1000 characters, and fixes the six city names.
3. `handle_turn` **reads** the task row in `data/sessions.sqlite` before it interprets the message.
4. `SlotExtractor` returns only slot keys: origin, destination, start date, end date, and budget. It does not return a fare. The graded path is these rules. It does not call a model.
5. If a required slot was filled or changed, and all five are present, `CatalogueTools.run_sequence` calls `lookup_route`, `estimate_stay`, `check_budget`, and `build_itinerary` when the trip fits the budget. The arguments are the saved slots, so a later sentence can name only the budget and still use the earlier cities and dates.
6. `validate_reply` looks at amounts written as a number plus `INR`. An amount that is not in the tool trace is replaced by a fixed sentence. The reply does not invent a fare.
7. `handle_turn` **writes** the slots, the trace, and the reply. A restart still has the trip. A budget or date change marks the previous itinerary `superseded` and stores a new one.

![Figure 2. Components](docs/diagrams/component-diagram.png)

| Component | Module | What it does |
|---|---|---|
| Chat page | `src/app.py` | Draws the chat and posts the text |
| API | `src/api.py` | Sessions, health, and one message route |
| Preprocess | `src/preprocess.py` | Length, whitespace, and city case |
| Orchestrator | `src/orchestrator.py` | `handle_turn` chooses collect, quote, revise, or answer |
| Extractor | `src/extractor.py` | Slot keys from this sentence only |
| Memory | `src/memory/store.py` | SQLite task row, last six messages, itinerary versions |
| Tools | `src/tools/` | Prices the saved slots from `data/catalogue.json` |
| Reply check | `src/validate_reply.py` | INR amounts must already be in the tool trace |

`GET /health` returns `{"status":"ok"}`. `http://127.0.0.1:8000/` has no page. Swagger is at `/docs`.

A tool call runs only after origin, destination, dates, and budget are valid. Booking, payment, a visa, and the weather are refused and do not call a tool. A question about the stored plan, such as day 1 or the budget, is answered from SQLite and does not call a tool. L6–L16 and the Phase II live inventory are not in this build. `src/standins.py` is leftover from the first shell and is not wired in.

![Figure 3. A budget change uses the saved cities and dates](docs/diagrams/sequence-uc03.png)

## What you need

- Python 3.11 or newer. The packages in `requirements.txt` refuse older Python.
- Two terminals. One runs the API. The other runs the chat page.
- Git, so you can clone this repository.

Check Python:

```text
python --version
```

If that command is missing, try `python3 --version`.

## Setup

Clone the repository and move into it:

```text
git clone https://github.com/pratapwagle/BITS_ConvAI_Group82_Assignment1.git
cd BITS_ConvAI_Group82_Assignment1
```

Create a virtual environment and install the pinned packages from `requirements.txt`.

On Windows PowerShell:

```text
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

On Linux, macOS, or WSL:

```text
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The prompt should then start with `(.venv)`. Install into that environment, not into the system Python.

`requirements.txt` pins the versions we agreed to use:

| Package | Version | Why it is there |
|---|---|---|
| fastapi | 0.165.2 | The API that handles every chat turn |
| uvicorn | 0.56.0 | Runs the API |
| pydantic | 2.14.4 | Checks the JSON body of a message |
| streamlit | 1.68.0 | The chat page |
| httpx | 0.29.0 | The chat page calls the API with this |
| pytest | 9.2.0 | The tests |

No API key is required. The graded path does not call a model. `.env.example` only names the address of the API. Copy it when the chat page should call a different machine:

```text
copy .env.example .env
```

On Linux or macOS use `cp .env.example .env`. `src/app.py` reads `API_BASE_URL` from that file when the variable is not already exported. An exported variable wins over the file. Leave `API_BASE_URL=http://127.0.0.1:8000` unless the API is somewhere else. Do not commit `.env`.

## Run

Keep the virtual environment active in both terminals.

Terminal 1, the API:

```text
uvicorn src.api:app --port 8000
```

Leave that terminal open. You should see `Uvicorn running on http://127.0.0.1:8000`. The first run creates `data/sessions.sqlite`. That file is local and is not committed.

Terminal 2, the chat page:

```text
streamlit run src/app.py
```

Then open the addresses below.

| What | Address |
|---|---|
| Chat page | http://127.0.0.1:8501 |
| Swagger, to try the API | http://127.0.0.1:8000/docs |
| Health check | http://127.0.0.1:8000/health |

`http://127.0.0.1:8000/` by itself returns `{"detail":"Not Found"}`. That path has no page. The API pages are `/docs` and `/health`.

## Try one turn

On the chat page, type:

```text
Plan a trip to Jaipur.
```

The reply should name Jaipur and ask for the city you are travelling from, the dates, and the budget. The tool trace stays empty. A fare is not invented.

Then, in the same chat:

```text
From Bengaluru, 10-12 Dec 2026, budget 20000.
```

The reply is a draft, not a booking. Transport is 3600 INR, stay is 5000 INR, and the total is 8600 INR. Those figures come from the catalogue. A later message such as `My budget is 15000.` keeps Bengaluru, Jaipur, and the dates, and stores a new itinerary.

You can do the same calls from Swagger. Open `/docs`, use `POST /sessions`, then `POST /sessions/{session_id}/messages` with body:

```json
{"text": "Plan a trip to Jaipur."}
```

## Tests

From the repository folder, with the virtual environment active:

```text
pytest tests
```

The run does not need the two servers. `tests/test_shell.py` uses fakes and does not check fares. `tests/test_tools.py` reads `data/catalogue.json`. `tests/test_memory.py` uses a temporary SQLite file. `tests/test_extractor.py` and `tests/test_validate_reply.py` call those modules directly. `tests/test_dialogues.py` runs UC-01 through UC-05 in one session, then NT-01, NT-02, and NT-03 in new sessions, against the real tools and the real database.

## Limits

The catalogue has six cities: Bengaluru, Mumbai, Delhi, Jaipur, Goa, and Chennai. Fares are the mock rows in `data/catalogue.json`. The assistant does not book, take payment, check a visa, or report the weather. It does not call a live inventory. A route that is not in the catalogue, such as Goa to Delhi, returns `not_found` and no fare.

## Who owns which part

| Member | Registration number | Task | What was done | Owns |
|---|---|---|---|---|
| Prathap Wagle (coordinator) | 2025aa05032 | 1. Conversation shell | The Streamlit page only posts the text. FastAPI calls `handle_turn`, which asks for a missing slot, refuses a booking, a payment, a visa, or the weather, and calls the tools only when origin, destination, dates, and budget are all valid. | `src/api.py`, `src/app.py`, `src/orchestrator.py`, `src/preprocess.py`, `src/contracts.py`, `tests/test_shell.py` |
| Sanjay V B | 2024ac05231 | 2. Tools and catalogue | Six mock cities in `data/catalogue.json`. `lookup_route`, `estimate_stay`, `check_budget`, and `build_itinerary` price the saved slots. Bengaluru–Jaipur is 8600 INR for two nights and 6100 for one. Goa–Delhi is `not_found`. An over-budget trip is not built. | `src/tools/`, `data/catalogue.json`, `tests/test_tools.py` |
| Vignesh M | 2025ab05307 | 3. Memory and slots | SQLite at `data/sessions.sqlite` keeps the slots, the last six messages, and the itinerary after a restart. A reversed date or a budget outside 1000–200000 is rejected. A later change marks the old itinerary `superseded` and stores a new one. | `src/memory/`, `src/slots.py`, `tests/test_memory.py` |
| Gopinath V | 2025aa05089 | 4. Extractor, reply check, and dialogue tests | Rules read origin, destination, dates, and budget, including `20,000` as one amount, and never return a fare. `validate_reply` blocks an INR amount that is not in the tool trace. The dialogue tests run UC-01 through UC-05 in one session, then NT-01, NT-02, and NT-03. | `src/extractor.py`, `src/validate_reply.py`, `tests/test_extractor.py`, `tests/test_validate_reply.py`, `tests/test_dialogues.py` |
