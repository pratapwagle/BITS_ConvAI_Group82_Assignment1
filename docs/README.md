# docs

`architecture.md` is the Phase I problem statement and architecture for Group 82, project P10.

It matches the planner that runs now: `SlotExtractor`, `SqliteMemory`, `CatalogueTools`, and `validate_reply`.

Diagrams:

- `diagrams/overall-architecture.png` — Streamlit to FastAPI to `handle_turn`, with the SQLite read and write labelled
- `diagrams/component-diagram.png` — the modules the API constructs
- `diagrams/sequence-uc03.png` — a budget change that uses slots saved on an earlier turn and stores itinerary v2

SVG sources sit next to the PNG files.
