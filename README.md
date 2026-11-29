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
`GET /api/visits/{id}/records?lang=hi|en`). They are views of the same saved visit: nothing new is
saved, there is no second history table, and no AI writes them. The whole page is in Hindi or in
English. The ASHA's own words are never translated: they stand in quotation marks under "आपके शब्द" /
"In your words". Each card is a list of "label | value" lines, and its copy button copies the same
lines as text. The form card opens by itself; the other four start closed.

| Card | Marked | What it is |
|---|---|---|
| Form entry | ready | The 24 lines of [docs/formats/annexure9.md](docs/formats/annexure9.md) under headings A to D. **That file has not been compared with the source, and the card says so.** Rows with nothing to show are counted in one line ("fill these by hand") and listed on "show"; the copied text writes each of them out as "(fill by hand)". Saved fields that no row takes are listed below the form. The app has one answer for all danger signs, so it never answers a single sign's row. |
| ASHA diary | **draft** | Our own template: date, baby, visit day, weight, temperature, feeding, danger signs, next visit. **The diary format has not been checked.** |
| Baby's history | ready | What was saved in this visit, with a link to the baby's profile. |
| Next visit | ready | The date from the app's visit schedule, and the baby's open follow-ups. A date that is today or past reads "Late, date …". It shows today's position. |
| This month's work | ready | Four monthly counts without and with this visit. Not a government report. |

"Ready" means plain code built it from saved data. **It does not mean the format was checked.** All
Hindi is TODO(verify): [hindi_review.md](docs/hindi_review.md). If the format file is missing or
cannot be read, the page says the records could not be made; no other order is used instead.

## The home visit form as a PDF

"PDF डाउनलोड करो" on the form card and on the baby's profile downloads
`HBNC_form_<baby id>_<date>.pdf` (`GET /api/households/{id}/form.pdf?lang=hi|en`): A4 landscape,
laid out like the handbook's table. **It is not a government form, and the layout has not been
compared with the normal baby form.** Every page says so in its footer.

**Filled:**
- Header: baby, mother, birth date, village, ASHA name, place of delivery.
- A day column (1, 3, 7, 14, 21, 28, 42), only from a saved visit of this baby on that day:
  a number with its unit; Yes or No only if that row itself has a saved yes/no answer; or "note N",
  with the ASHA's own words in the Notes table under the grid.
- A second table, "Other information recorded in the app", by visit day: the one danger-sign
  answer, activity, advice, referral words, other saved fields with no row (cord, mother's
  bleeding and general condition), readings the form does not ask that day, items "not taken",
  and open follow-ups.

**Stays blank, to fill by hand:**
- Every other square, including **all danger-sign rows** (one saved answer cannot fill a single
  sign), rows 2, 10 and 23, weight on days 1 and 3, and items marked "not taken".
- Days with no saved visit. A baby with no visits gives a blank form.
- The "Supervisor check" column, and the lines for the ASHA's name, date and trainer or
  facilitator.
- The form's "Action by the ASHA" column is **not printed**: beside a value it would read as advice
  from the app.

A sentence is never turned into Yes or No. With today's form file, no row takes a saved yes/no
field, so no square says Yes or No.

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
make tunnel    # public HTTPS link, no password
```

Open the `https://...ngrok...` link on the phone. Run `make phone` again after code changes.
Use invented recaps only: the text passes through ngrok and the LLM provider.
The link has no password, and the login screen shows the demo PINs, so anyone with the link can
log in, change the demo data and use up the day's LLM calls. Stop the tunnel when you finish.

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
