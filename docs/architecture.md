# Architecture

## Stack

- Backend: Python 3.11+, FastAPI, Pydantic v2, SQLModel with SQLite, PyYAML, httpx, pytest.
  LLM through an OpenAI-compatible endpoint. Default provider Groq. Base URL and model come from env vars.
- Frontend: React, TypeScript, Vite, Tailwind CSS, React Router, lucide-react. Mobile-first.
- Secrets live in `.env` only (never committed).

## The 7-step flow

```mermaid
flowchart TD
    A[1. Pick mother and baby<br/>Due visit from plain code] --> B[2. Dictate recap<br/>Wispr fills one text box]
    B --> C[3. LLM fills fixed HBNC form<br/>value + quote per field]
    C --> D[4. Verifier checks each quote<br/>not found = field cleared]
    D --> E[5. Gap rules flag missing required fields<br/>flag only, never fill]
    E --> F[6. Voice fix per flag<br/>ASHA confirms]
    F --> G[7. Copy blocks in form order<br/>+ follow-up list]
    G --> H[(Audit log: raw text, edits, flags)]
    B -.-> H
    E -.-> H
    F -.-> H
```

## Layers

| Layer | Path | Role |
|---|---|---|
| Config | `backend/app/config.py` | Reads `.env` |
| Rules | `backend/app/rules/hbnc.yaml` | Visit days, required fields, copy block order |
| Prompt | `backend/app/prompts/hbnc_extraction.md` | LLM instructions |
| Services | `backend/app/services/` | extraction, llm_client, llm_cache, sentences, snapping, numbers, number_checks, confirm, visits, auth, registration, records, monthly_summary, daily_cap, mothers, mother_links, names, verifier, gaps, scheduling, output_blocks, audit, clock, today, annexure, visit_records, record_words, form_answers, form_pdf, cleanup |
| API | `backend/app/routers/` | auth, households, mothers, visits, followups, form, numbers, reports, today. All but health and login need a session (`deps.py`) |
| Data | `backend/app/models.py` | SQLModel tables |
| UI | `frontend/src/pages/` | Login, Home, Today, AddNew, Recap, Review, VisitResult, Questions, Records, Mother, Baby, VisitRecord, Report, Register, MotherNew |

## Open items

See the `TODO(verify)` markers in `backend/app/rules/hbnc.yaml`.

After saving, `GET /api/visits/{id}/records` (`services/visit_records.py`) returns read-only views
of that one visit: the summary card, four other records and the form questions. The form's order,
keys and answer types come only from `docs/formats/annexure9.md` (`services/annexure.py`). Her
answers (`POST /api/visits/{id}/form-answers`, `services/form_answers.py`) are the only write after
a visit: they go to `Visit.form_answers`, with an audit row, and never to `VisitField`. The form
PDF (`services/form_pdf.py`, WeasyPrint) reads this baby's saved visits and answers. No AI is used
after the review step. `GET /api/today` (`services/today.py`) groups her babies for the Today page,
with dates from `services/clock.py`.
