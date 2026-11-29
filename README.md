<img src="frontend/public/logo.png" alt="SwarSakhi: Aap boliye, documentation hum sambhal lenge." width="320">

# SwarSakhi

Voice-first HBNC (newborn home visit) record for ASHA workers. The ASHA dictates a recap with
Wispr Flow, and the app turns it into a checked form and copy-paste blocks.

What works now (hackathon prototype, mock data only):

- Demo login with a 4-digit PIN. Each ASHA sees only their own babies.
- One continuous record per mother: her pregnancies and ANC/PNC notes, her babies, and each
  baby's HBNC visits, HBYC notes, weights and vaccines. Notes are kept as written; the app sets no
  schedule for them.
- Add a pregnant woman, or a new baby (or twins) on one page; the app works out HBNC visit dates.
- One home page with four choices: Today's visits, Records (mothers and babies), Report (the
  month's visits to copy, and five counts; not an official report) and Add new.
- A visit in three steps: speak, check one doubt at a time, save.
- Pick a baby, then dictate or type the visit recap. The screens are in Hindi, with an English switch.
- The AI picks quotes from the recap; code checks them and flags doubts and missing required fields.
- The ASHA reviews, fixes, can add danger signs, and confirms. Saving keeps an append-only audit log.
- Copy-paste blocks and the next visit date. No connection to any government system.

Not built yet: the week page. See also `docs/product.md`, the known limits below and the
[roadmap](docs/roadmap.md) (ideas only).

## One visit, many records

After Save, the app shows **one saved visit as five records** (`/visit/:id/records`, from
`GET /api/visits/{id}/records`). They are views of the same saved visit: nothing new is saved, there
is no second history table, and no AI writes them. Each card starts closed. Where there is text, the
copy button copies exactly the text on screen.

| Card | Marked | What it is |
|---|---|---|
| फॉर्म की एंट्री (form entry) | generated ("तैयार") | The 24 lines of [docs/formats/annexure9.md](docs/formats/annexure9.md), in its order. **That file has not been compared with the source yet, and the card says so.** A line the app does not hold, or has nothing saved for, says "(हाथ से भरो)" (fill by hand). The app has one answer for all danger signs, so it never answers a single sign's line. |
| ASHA डायरी (diary) | **draft ("मसौदा")** | One line from a fixed template. **The diary format has not been checked.** |
| बच्चे का इतिहास (baby's history) | generated | What was saved in this visit, with a link to the baby's profile. |
| अगली विज़िट (next visit) | generated | The date from the app's visit schedule, and the baby's open follow-ups. It shows today's position, so it can change later. |
| इस महीने का काम (this month) | generated | Four monthly counts without and with this visit, from the monthly count service. Not a government report. |

"Generated" means plain code built the text from saved data. **It does not mean the format was
checked.** The text is Hindi (TODO(verify): [hindi_review.md](docs/hindi_review.md)); the form's
lines are in English, as written in the format file. If that file is missing or cannot be read, the
page says the records could not be made. The app never uses another order instead.

## Requirements

- Python 3.11+
- Node 20+ and npm

For the form PDF, WeasyPrint also needs the **Pango** libraries. On Debian or Ubuntu:
`sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`. The first two draw and
shape the text; without the third it still works but warns. The fonts are bundled
(`backend/assets/fonts`, OFL licence). The [Dockerfile](Dockerfile) (backend API only) installs
these packages: `docker build -t swarsakhi-api .`. Without Pango the rest of the app still runs,
and a PDF download shows an error line.

## Setup

```bash
cp .env.example .env          # fill in LLM_API_KEY, LLM_BASE_URL, LLM_MODEL
cp frontend/.env.example frontend/.env   # optional, defaults to http://localhost:8000
make install
```

Also set `SESSION_SECRET` in `.env` to at least 32 random characters. The backend will not start without it:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

## Run

Two terminals:

```bash
make backend     # API on http://localhost:8000  (GET /api/health)
make frontend    # UI on http://localhost:5173
```

Seed the demo accounts and 8 fictional babies:

```bash
make seed
```

To fill Records and Report for a demo, add mock babies with saved mock visits. This never runs by
itself:

```bash
make seed-demo
```

On a database made before logins existed, this gives the mock babies an owner and keeps all saved
visits and the audit log.

## Demo login

**Demo accounts with mock data only.** Not for real patient data; see
[known limits](docs/known_limits.md). The login screen shows these too.

| ASHA | Village | PIN | Mock babies |
|---|---|---|---|
| आशा देवी | मानपुरा | 1111 | 4 |
| सुनीता | रामगढ़ | 2222 | 4 |

## Try extraction (real LLM)

```bash
cd backend
echo "naal sookhi hai, doodh pee raha hai" | .venv/bin/python -m scripts.try_extract --visit-day 3
```

The app allows `EXTRACT_DAILY_CAP` real LLM calls a day (default 40; cached replies are free). This
script is not limited by it. Use invented text only. It is sent to the LLM provider. Replies are cached in `backend/.cache/llm/`
(git-ignored); set `LLM_CACHE=0` to turn that off.

## Test

```bash
make test                                   # backend
cd frontend && npm test && npm run typecheck
```

## Test on a phone (Wispr Flow)

Needs ngrok, signed in once with `ngrok config add-authtoken`. Three terminals:

```bash
make backend   # API
make phone     # builds the app and serves it with the API on one port (4173)
make tunnel    # public HTTPS link; prints the login
```

Open the `https://...ngrok...` link on the phone. Run `make phone` again after code changes.
Use invented recaps only: the text passes through ngrok and the LLM provider.
Stop the tunnel when you finish.

## Demo without LLM quota

```bash
make backend                                # in one terminal
cd frontend && VITE_USE_MOCK=1 npm run dev  # in another
```

This mode logs in to the first demo account by itself. It needs `make seed` first.

## Layout

See `CLAUDE.md` (folder map) and `docs/architecture.md`.

## Known limits

See [docs/known_limits.md](docs/known_limits.md).

## Notes

- Mock data only. Do not add real patient data.
- Items marked `TODO(verify)` in `backend/app/rules/hbnc.yaml` must be checked against the official form.
