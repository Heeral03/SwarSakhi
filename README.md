# ASHA Voice

Voice-first HBNC (newborn home visit) record for ASHA workers. The ASHA dictates a recap with
Wispr Flow, and the app turns it into a checked form and copy-paste blocks.

Status: setup only. Features are built in the next phase. See `docs/product.md`.

## Requirements

- Python 3.11+
- Node 20+ and npm

## Setup

```bash
cp .env.example .env          # fill in LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
cp frontend/.env.example frontend/.env   # optional, defaults to http://localhost:8000
make install
```

## Run

Two terminals:

```bash
make backend     # API on http://localhost:8000  (GET /api/health)
make frontend    # UI on http://localhost:5173
```

Seed 8 fictional households:

```bash
make seed
```

## Try extraction (real LLM)

```bash
cd backend
echo "naal sookhi hai, doodh pee raha hai" | .venv/bin/python -m scripts.try_extract --visit-day 3
```

Use invented text only. It is sent to the LLM provider. Replies are cached in `backend/.cache/llm/`
(git-ignored); set `LLM_CACHE=0` to turn that off.

## Test

```bash
make test                                   # backend
cd frontend && npm test && npm run typecheck
```

## Demo without LLM quota

```bash
make backend                                # in one terminal
cd frontend && VITE_USE_MOCK=1 npm run dev  # in another
```

## Layout

See `CLAUDE.md` (folder map) and `docs/architecture.md`.

## Notes

- Mock data only. Do not add real patient data.
- Items marked `TODO(verify)` in `backend/app/rules/hbnc.yaml` must be checked against the official form.
