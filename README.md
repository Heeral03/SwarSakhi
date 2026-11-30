<img src="frontend/public/logo.png" alt="SwarSakhi: Aap boliye, documentation hum sambhal lenge." width="320">

# SwarSakhi

Voice-first HBNC (newborn home visit) record for ASHA workers. The ASHA dictates a recap with
Wispr Flow, and the app turns it into a checked form and copy-paste blocks.

## Demo video

▶ [Watch the SwarSakhi demo on YouTube](https://youtu.be/cA2BZbiHKgA)

## Screenshots

Taken on an Android phone, in English view, with made-up demo data.

| Login | Home | Speak | Check |
|---|---|---|---|
| <img src="docs/screenshots/1-login.png" alt="Login screen with two demo ASHAs" width="200"> | <img src="docs/screenshots/2-home.png" alt="Home screen with four choices" width="200"> | <img src="docs/screenshots/3-speak.png" alt="Visit recap typed into one text box" width="200"> | <img src="docs/screenshots/4-check.png" alt="A doubtful field shown for checking" width="200"> |

## Features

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

## Run with Docker

```bash
docker compose up --build
```

Open **http://localhost:3000**. Tap a name and enter its demo PIN (`1111` or `2222`, also shown
on the login screen). No `.env` file and no keys are needed: the demo babies are made on the first
start, and a session secret is made and kept in the Docker volume.

- **Without an AI key**, checking a new recap says "AI key not set (LLM_API_KEY)" and offers the
  built-in sample, which can be reviewed and saved (marked as made up). Today, Records, Report,
  the form questions and the form PDF work without a key.
- **With a key:** `cp .env.example .env`, fill in `LLM_API_KEY` (the address and model default to
  Groq), then run the same command again.
- The data stays in a Docker volume, and the demo babies get older each day. For a set dated from
  today: `docker compose down -v`, then start again. This deletes everything saved in Docker.
- The screens fit both phones and laptops: from 1024px wide, lists and records use columns.
- Port 3000 serves the app and passes `/api` to the API, which has no public port of its own.
- This is a demo setup with mock data and public demo PINs, not a way to run it with real data.

## Deploy on Render (demo only)

Create a Web Service from this repo with the Docker runtime and `./Dockerfile`. That one container
serves both the app and the API. Set the health check path to `/api/health`. The demo accounts and
mock babies are made on start. Add `LLM_API_KEY` in Render's environment settings to check new
recaps. Without a persistent disk, saved records are lost on a restart or redeploy. The link is
public and so are the demo PINs: use made-up data only.

## Today and the visit schedule

**Today** (`GET /api/today`) shows the date, four counts, then the houses in this order: late, due
today, done today, and coming in the next 7 days (closed until tapped). Each baby appears once.
Work still waiting comes first: a baby with a late or due visit stays there even if another visit
was saved today. A visit can be started only when it is due or late; the other cards open the
record or the baby. "Today" is the date in `APP_TIMEZONE` (default `Asia/Kolkata`), wherever the
server runs. A baby's page lists every visit day with one state in words: done (and when), today,
late (and how many days) or coming. Visit dates are counted from the birth date, not from the
last visit.

## After Save: the result page

`/visit/:id/records`, from `GET /api/visits/{id}/records?lang=hi|en`:

1. **"आपने क्या बोला" / What you said:** at most 8 rows. Weight, temperature, feeding, cord, danger
   signs and mother's bleeding come first (saved or "not said"), then other filled fields. The
   ASHA's own words stand in quotation marks under each answer. If more than 8 fields were saved,
   a line says how many are in the baby's history.
2. **"अभी बाकी" / Still to do:** how many form questions are left (see below).
3. **Download the form PDF** (the main button) and **copy the summary** (the same rows as card 1).
4. **"और रिकॉर्ड (4)" / More records:** ASHA diary (a draft from our own template, **format not
   checked**), the baby's history, the next visit and this month's counts (not a government
   report), each closed until tapped.

The summary and the four records are read-only views of the one saved visit. No AI writes them and
there is no second history table. "Ready" means plain code built it from saved data, **not that a
format was checked.**

## Form questions the ASHA answers herself

Many rows of the home visit form are not in what the app extracts. "जवाब दो" asks them one at a
time: yes, no or not asked (row 3 also "does not apply"), a number keypad for counts, and a text
box that Wispr Flow can type into. Nothing is preselected, each answer is saved as she goes, and
"not asked" stores nothing. A last box takes anything else as a note. "सब सवाल दिखाओ" shows every
question, with earlier answers, so one can be changed or cleared.

- **These answers are not AI-extracted, and the evaluation says nothing about them.** They are what
  the ASHA taps or types. They are stored apart from the visit's fields (`Visit.form_answers`,
  marked `by: "asha"`), never change an extracted field, and each set, change or clear is written to
  the append-only audit log with the old and new value. No AI is called.
- **Demo question limit:** `FORM_QUESTION_LIMIT` (default 5) is how many questions are offered
  first. The rows marked "Demo" in [the form file](docs/formats/annexure9.md) come first. The rest
  are one tap away, and the card never says all is filled while any are left. The choice of demo
  rows says nothing about which questions matter more. `0` offers them all.
- Which rows can be answered, and how, is set in the form file (columns Key and Answer type). Rows
  the app already holds from the recap cannot be answered again.
- If a danger-sign row is answered "yes" while the saved danger answer is "no", the result page
  says so and asks her to check. Nothing is changed.
- Numbers outside a plain range are saved and flagged. The ranges are typing checks, not medical
  limits (TODO(verify)).

## Names in two scripts

The app shows a name or village in the chosen language when it has that spelling, else the one that
was typed. There is **no automatic transliteration**: the second spelling is typed in the optional
"name in the other script" box, or written by hand for the demo people by the seed.

## The home visit form as a PDF

"फॉर्म PDF डाउनलोड करो" on the result page and on the baby's profile downloads
`HBNC_form_<baby id>_<date>.pdf` (`GET /api/households/{id}/form.pdf?lang=hi|en`): A4 landscape,
laid out like the handbook's table. **It is not a government form, and the layout has not been
compared with the normal baby form.** Every page says so in its footer.

**Filled:**
- Header: baby, mother, birth date, village, ASHA name, place of delivery.
- A day column (1, 3, 7, 14, 21, 28, 42), only from a saved visit of this baby on that day:
  - a number with its unit, from the recap or from her answer;
  - Yes, No or NA only for that row's own saved yes/no or **her own answer to that row**;
  - "note N", with the words in the Notes table under the grid.
- The Notes table: her spoken words for a row, her typed answers (such as the action taken) and
  added notes. Its last column says "from what was said" or "ASHA filled this in". The grid squares
  carry no such mark.
- A second table, "Other information recorded in the app", by visit day: the one danger-sign
  answer, activity, advice, referral words, other saved fields with no row (cord, mother's
  bleeding and general condition), readings the form does not ask that day, items "not taken",
  and open follow-ups.

Printed text is tidied by fixed rules only (`services/cleanup.py`): spaces and line breaks,
leading list marks and doubled closing punctuation. No word is rephrased or translated, and the
database keeps the original.

**Stays blank, to fill by hand:**
- Every square without its own saved value or answer. The app's **one danger-sign answer fills no
  single sign's row**, and a sentence is never turned into Yes or No.
- Weight on days 1 and 3, and extracted items marked "not taken".
- Days with no saved visit. A baby with no visits gives a blank form.
- The "Supervisor check" column, and the lines for the ASHA's name, date and trainer or
  facilitator.
- The form's "Action by the ASHA" column is **not printed**: beside a value it would read as advice
  from the app.

## Requirements

- Python 3.11+
- Node 20+ and npm

For the form PDF, WeasyPrint also needs the **Pango** libraries. On Debian or Ubuntu:
`sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`. The first two draw and
shape the text; without the third it still works but warns. The fonts are bundled
(`backend/assets/fonts`, OFL licence). The [Dockerfile](Dockerfile) installs these packages.
Without Pango the rest of the app still runs,
and a PDF download shows an error line.

## Setup without Docker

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

Seed the demo accounts, and for each of them 6 fictional babies with saved mock visits:

```bash
make seed
```

### Demo data for today

Birth dates are counted back from the day you seed, so on that day each ASHA has 1 late visit, 2
due today, 1 done today and 2 coming this week. The babies get older each day, and seeding again
adds nothing to a database that already has babies. For a set dated from today, stop the backend,
move the old database aside (it is kept, with its audit log) and seed a new one:

```bash
mv backend/asha.db backend/asha.old-$(date +%F-%H%M).db
make seed
make backend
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
| आशा देवी | मानपुरा | 1111 | 6 |
| सुनीता | रामगढ़ | 2222 | 6 |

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
