# Contributions

Group 82, project P10. Coordinator: Prathap Wagle (2025aa05032). Coordination does not add marks.

| Member | Registration number | Task | What was done | Owns |
|---|---|---|---|---|
| Prathap Wagle (coordinator) | 2025aa05032 | 1. Conversation shell | The Streamlit page only posts the text. FastAPI calls `handle_turn`, which asks for a missing slot, refuses a booking, a payment, a visa, or the weather, and calls the tools only when origin, destination, dates, and budget are all valid. | `src/api.py`, `src/app.py`, `src/orchestrator.py`, `src/preprocess.py`, `src/contracts.py`, `tests/test_shell.py` |
| Sanjay V B | 2024ac05231 | 2. Tools and catalogue | Six mock cities in `data/catalogue.json`. `lookup_route`, `estimate_stay`, `check_budget`, and `build_itinerary` price the saved slots. Bengaluru–Jaipur is 8600 INR for two nights and 6100 for one. Goa–Delhi is `not_found`. An over-budget trip is not built. | `src/tools/`, `data/catalogue.json`, `tests/test_tools.py` |
| Vignesh M | 2025ab05307 | 3. Memory and slots | SQLite at `data/sessions.sqlite` keeps the slots, the last six messages, and the itinerary after a restart. A reversed date or a budget outside 1000–200000 is rejected. A later change marks the old itinerary `superseded` and stores a new one. | `src/memory/`, `src/slots.py`, `tests/test_memory.py` |
| Gopinath V | 2025aa05089 | 4. Extractor, reply check, and dialogue tests | Rules read origin, destination, dates, and budget, including `20,000` as one amount, and never return a fare. `validate_reply` blocks an INR amount that is not in the tool trace. The dialogue tests run UC-01 through UC-05 in one session, then NT-01, NT-02, and NT-03. | `src/extractor.py`, `src/validate_reply.py`, `tests/test_extractor.py`, `tests/test_validate_reply.py`, `tests/test_dialogues.py` |

`src/api.py` wires the three later tasks: it constructs `SqliteMemory`, `SlotExtractor`, and `CatalogueTools`, then calls `handle_turn`. `src/standins.py` is leftover from the first shell and is not used by the API.
