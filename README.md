# BITS ConvAI Group 82 — Assignment 1

Phase I project **P10, Constraint-Aware Travel Planner**, for Conversational AI (S1-26_AIMLCZG521).

Registration numbers: 2024ac05231, 2025aa05032, 2025ab05307, 2025aa05089.

Allotment: 5231 + 5032 + 5307 + 5089 = 20659. 20659 mod 50 = 9. P = 10.

The design is in [docs/architecture.md](docs/architecture.md).

What runs today is **Task 1, the conversation shell**. Streamlit is only the chat page. FastAPI decides each reply. The catalogue tools, SQLite memory, and the model are still stand-ins in `src/standins.py`. Those stand-ins save the slots you type, and they do not invent a fare.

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
| pytest | 9.2.0 | The shell tests |

No API key is required for this task. `.env.example` only sets the address of the API. Copy it if you want the chat page to call a different machine:

```text
copy .env.example .env
```

On Linux or macOS use `cp .env.example .env`. Leave `API_BASE_URL=http://127.0.0.1:8000` unless the API is somewhere else. Do not commit `.env`.

## Run

Keep the virtual environment active in both terminals.

Terminal 1, the API:

```text
uvicorn src.api:app --port 8000
```

Leave that terminal open. You should see `Uvicorn running on http://127.0.0.1:8000`.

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

You can do the same call from Swagger. Open `/docs`, use `POST /sessions`, then `POST /sessions/{session_id}/messages` with body:

```json
{"text": "Plan a trip to Jaipur."}
```

## Tests

From the repository folder, with the virtual environment active:

```text
pytest tests/test_shell.py
```

Six tests should pass. They use fakes, so they do not need the two servers to be running.

## What the other tasks still add

| Task | Folder | Replaces |
|---|---|---|
| 2. Tools and catalogue | `src/tools/`, `data/` | `StandInTools` in `src/standins.py` |
| 3. Memory and slots | `src/memory/` | `StandInMemory` |
| 4. Model and reply check | `src/llm.py`, `src/validate_reply.py` | `StandInExtractor` |

The chat page does not need a change when those arrive. It only posts text to the API.
