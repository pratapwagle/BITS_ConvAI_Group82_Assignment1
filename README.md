# BITS ConvAI Group 82 — Assignment 1

Phase I project **P10, Constraint-Aware Travel Planner**, for Conversational AI (S1-26_AIMLCZG521).

The architecture and problem statement for the Phase I report are in [docs/architecture.md](docs/architecture.md).

Registration numbers: 2024ac05231, 2025aa05032, 2025ab05307, 2025aa05089.

Allotment: 5231 + 5032 + 5307 + 5089 = 20659. 20659 mod 50 = 9. P = 10.


## Conversation shell (Task 1)

Streamlit is only the web client. FastAPI owns the turn.

```text
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn src.api:app --port 8000
streamlit run src/app.py
```

Shell tests, with stand-in memory and tools:

```text
pytest tests/test_shell.py
```

Tasks 2, 3, and 4 still own the catalogue tools, SQLite memory, and the model checker. Until those arrive, the API uses the stand-ins in `src/standins.py` and will not invent a fare.
