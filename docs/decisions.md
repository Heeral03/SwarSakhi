# Decisions

Choices made during setup. Each one is the simplest option that fits the brief.

1. **Project folder.** The repo lives at `asha-voice/` inside the working directory.
2. **Config loader.** `pydantic-settings` is added to read `.env`. The brief names this
   module but not the package, so it is the one dependency added beyond the listed stack.
3. **Uvicorn.** Added to run FastAPI. The brief does not list a server.
4. **LLM client.** No `openai` package yet. The build phase can call the OpenAI-compatible
   endpoint with `httpx`, which is already listed. This keeps the dependency list to the brief.
5. **Database path.** `sqlite:///./asha.db` is relative to the process folder. `make backend`
   and `make seed` run from `backend/`, so the file is `backend/asha.db`.
6. **Env file location.** `.env` sits at the repo root, not in `backend/`. The config loader
   reads it from there.
7. **Orange text.** `#EA580C` on white or on `#FFF7ED` is about 3.6:1 contrast, below WCAG AA
   for body text. The accent stays `#EA580C` for borders and icons. Flag and missing text uses
   `#9A3412` (about 7.7:1 on white).
8. **Status values.** `VisitField.status` allows confirmed, flagged, missing and edited.
   The frontend `StatusPill` shows confirmed, flagged and missing. `edited` gets a pill in the build phase.
9. **Scheduling return type.** (Replaced in P1, see item 15.) The caller passes the completed
   visit days in, so scheduling stays free of database access.
10. **Mock data.** Household names are fictional ("Mock Mother 1", "Mock Baby 1") and villages are
    placeholders. Birth dates are offsets from the run date, so the due mix changes each day it is seeded.
    Seed does nothing if households already exist.
11. **Routers.** Each router file defines the prefix and tags, with no routes yet.
12. **Language.** `i18n.ts` holds `en` and `hi`. The active language is `en`. A switcher is a build-phase task.
13. **Git.** One commit, "chore: project scaffold".
14. **Hindi font.** `Noto Sans Devanagari` is named in the font stack but not loaded. Web font loading is a build-phase task.

## P1: scheduling

15. **Visit states.** `due_visits` returns every scheduled visit as a `VisitStatus`
    (`done`, `due_today`, `overdue`, `upcoming`). It replaces the setup stubs
    `due_visits` and `next_visit_date`.
16. **Day counting assumption.** Due date = birth date + (visit day + `day_offset`) days, and
    `day_offset` is 0, so days count from birth. TODO(verify): birth or discharge.
17. **Next visit.** The first visit that is not done, even if it is overdue.
18. **Future birth date.** `due_visits` and `next_visit` raise `ValueError`. `visit_due_date` is
    plain date arithmetic with no `today`, so it does not check this.
19. **Rules loading.** `services/rules.py` (new file) loads `rules/hbnc.yaml` once and caches it.
    Passing `rules={}` is respected; only `None` loads the file.
