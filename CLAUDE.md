# CLAUDE.md: SwarSakhi (repo folder `asha-voice`)

## Product summary

Voice-first HBNC (newborn home visit) record for ASHA workers in India. The ASHA dictates a
30 to 60 second Hinglish recap with Wispr Flow. Wispr types it into one big text box. The app
never records audio and never calls a speech API. The app extracts fields with quotes, verifies
the quotes, flags missing required fields, and produces copy blocks for the government form.
Full brief: `docs/product.md`. Flow and layers: `docs/architecture.md`.

## Stack (decided, do not change)

- Backend: Python 3.11+, FastAPI, Pydantic v2, SQLModel (SQLite), PyYAML, httpx, pytest.
  Extra: pydantic-settings (config), uvicorn (server). LLM via OpenAI-compatible endpoint (Groq default).
- Frontend: React, TypeScript, Vite, Tailwind CSS v3, React Router, lucide-react. Mobile-first. No PWA yet.
- Secrets: `.env` only. Never print or commit keys.

## Folder map

```
backend/app/          main.py config.py db.py models.py schemas.py demo.py
backend/app/routers/ households.py visits.py followups.py form.py numbers.py auth.py deps.py reports.py mothers.py today.py
backend/app/services/ extraction.py verifier.py gaps.py scheduling.py output_blocks.py audit.py rules.py llm_client.py llm_cache.py sentences.py snapping.py numbers.py number_checks.py confirm.py visits.py auth.py registration.py records.py monthly_summary.py daily_cap.py mothers.py mother_links.py names.py annexure.py visit_records.py record_words.py form_pdf.py form_answers.py cleanup.py clock.py today.py
backend/app/prompts/  hbnc_extraction.md
backend/app/rules/    hbnc.yaml           (config: form fields, visit days, required fields, copy blocks)
backend/assets/fonts/ Noto Sans and Noto Sans Devanagari for the PDF (OFL)
backend/data/         eval_recaps.json    (hand-written eval labels, invented text only)
backend/scripts/      seed.py seed_demo.py demo_visits.py try_extract.py (manual test with the real LLM, invented text only)
backend/tests/        test_*.py
backend/eval/         labels.py metrics.py quote_diff.py report.py run_eval.py rescore.py new_recap.py convert_labels.py
frontend/src/pages/     Login Home Today AddNew Register Records Baby Mother MotherNew VisitRecord Report Recap Review VisitResult Questions
frontend/src/components/ Button PageHeader BackPill TopBar MenuRow StepBar PersonCard Avatar StatusPill FieldCard FieldValue FieldMessages FieldEditor NumberChoices YesNoButtons DangerSignNote AddedSigns ReviewList DemoNotice CopyBlock CopyButton Collapsible SayList Choices BabyProfile AddNote EntryForm DetailList SavedBanner MotherChooser RecordCard RecordTable PdfButton SummaryCard StillToFill VisitSchedule
frontend/src/lib/       api.ts mock.ts types.ts i18n.ts draft.tsx auth.tsx register.ts review.ts cards.ts confirm.ts clipboard.ts format.ts useLoad.ts download.ts
frontend/src/styles/    index.css
docker/                 start-api.sh nginx.conf (with docker-compose.yml and Dockerfile)
docs/                   product.md architecture.md decisions.md eval_format.md eval_results.md hindi_review.md known_limits.md roadmap.md formats/annexure9.md
```

## Commands

- `docker compose up --build`: the whole app on http://localhost:3000, no `.env` needed.
- `make install`: create `backend/.venv`, install backend deps, install frontend deps.
- `make backend`: run the API on http://localhost:8000.
- `make frontend`: run the Vite dev server on http://localhost:5173.
- `make test`: run pytest in `backend/`.
- In `frontend/`: `npm test` (vitest), `npm run typecheck`, `npm run build`. A bare `tsc --noEmit` checks nothing.
- `VITE_USE_MOCK=1 npm run dev`: canned recap check, no LLM quota. The backend must still run.
- `make seed`: create the 2 demo ASHAs, 6 fictional babies each and their earlier mock visits, dated from today (empty database only).
- `make seed-demo`: add mock babies with saved mock visits. Run by hand only.

## Safety rules (never break these)

- The AI selects spans; it does not write. It returns a quote (and polarity). Code derives every value.
  A text value is the recap clause (or sentence) that holds the quote, copied word for word.
- The form's field list lives only in `fields` in `rules/hbnc.yaml`.
- Never log the recap text, the API key, or LLM response bodies.
- No medical advice, no diagnosis, no risk score, no inference. Record and flag only.
- Never fill a field the ASHA did not say. Every AI value needs a `quote` from her recap. What she
  types or dictates herself (fixes, added danger signs) is saved as her own words and marked so.
- The verifier clears any field whose quote is not in the recap, word for word. No fuzzy matching.
- Fail closed: when the verifier is unsure, it clears or flags the field. A wrong flag costs one tap;
  a wrong accepted fact becomes a wrong health record.
- Gap rules flag; they never fill.
- The ASHA confirms before anything is saved.
- Keep the audit log: raw text, every edit, every flag. It is append only (database triggers);
  only `services/audit.py` writes it. Add no update or delete route.
- Confirm never trusts flags or AI values from the browser: it rebuilds them from the recap.
- Every data route needs a session (`current_asha`) and checks ownership with `routers/deps.py`.
  Another ASHA's record gets the same 404 as a missing one. Never log a PIN or session token.
- Collect no ID number, phone number, bank detail, caste or religion. Demo names have no surnames.
- ANC, PNC, HBYC, weight and vaccine entries are records only: no due dates, schedules or judgement.
- Never link a record to a mother by a matching name without asking.
- Tests must not touch the real database or the network.
- Mock data only. No real patient data in code, tests, seeds or docs.
- Do not claim integration with any government system. Output is copy-paste blocks.
- Dates come from plain code (scheduling.py), never from the LLM.
- The records after Save and the form PDF are read-only: no writes and no AI. They never fill a
  blank from another visit. The form order comes only from `docs/formats/annexure9.md`.
- A form row or PDF square is filled only by its own saved value or her own answer to that row.
  Never turn a sentence into yes/no, and never put the one danger-sign answer on a single sign. The
  PDF has no "Action by the ASHA" column.
- Answers she enters (`Visit.form_answers`) are kept apart from AI-extracted fields, never change
  them, are audited with old and new value, and are not covered by the evaluation.
- Never transliterate a name. Show the spelling that was typed or seeded.

## Design rules

- Colours: cream background `#F6F1E5`; white cards with soft shadow; light green `#DCE8DC` for soft
  fills and chips; dark green `#174B35` for the header, main buttons, headings and links; text
  `#14241B`, secondary `#4C5B51`. Terracotta `#C2661F` (text `#8A3B0C`, fill `#FDEEDD`) only for
  flags, late and missing items. No red.
- The user is a village ASHA worker: Hindi (Devanagari) by default with an English switch; one task
  per screen, few everyday words, big targets, the next step obvious.
- Font: system-ui, Noto Sans, Noto Sans Devanagari. Body 20px in Hindi (18px English), line height
  at least 1.5, headings 24 to 28px.
- Tap targets at least 8px apart. At most two buttons on a card (see `docs/decisions.md` item 152).
  The danger-sign card also has "add" and one "remove" per added sign (item 200).
- Optional fields she did not mention are grey, never orange. Every status has a word.
- Tap targets at least 48px high. One main action per screen, full width at the bottom on mobile.
- Below 1024px: content max width 480px, centred. Radius 16px. Soft shadows only.
- 1024px and up (laptop): lists and records use columns (up to 1120px); forms, checking and questions
  stay a 640px centred column. Use only `lg:` classes for this, so phones never change.
- No modals, no tables, no icon-only buttons. Every button has a text label. Icons are small and support the text.
- Dictation box at least 40% of screen height. Placeholder: "बोलिए या लिखिए".
- Every visible string goes through `t()` in `lib/i18n.ts`. Field labels go through `fieldLabel()`.
- Transitions 150ms at most. Respect `prefers-reduced-motion`.
- Colour contrast meets WCAG AA.

## UI rules

- Built for a rural ASHA: plain words, few choices, one thing at a time. Do not add a button, tab or
  second way to do something without a strong reason.
- Home is the only menu (four choices). Other pages have one "back". No tab bar.
- Speak visits only from आज की विज़िट (and the "अगला घर" button after saving), and only when due or
  late; add people only from नया जोड़ो.
- Checking shows one card at a time, then one list with a single Save. The danger-sign card is
  always shown before Save.

- The review screen must show each value next to its quote.
- A cleared field shows why it was cleared.
- A field with a warning is shown in orange and asks the ASHA to check it.

## TODO(verify) convention

Anything uncertain in medical content, form order, or rules is marked `TODO(verify)` in the file
where it lives (currently `backend/app/rules/hbnc.yaml` and `backend/app/services/scheduling.py`). Do not remove a marker until the item is
checked against the official home visit form. Do not invent medical content to fill a gap.

## Working agreements

- Setup is done. Build features only when asked, one step at a time.
- Record new choices in `docs/decisions.md`.
- Commit messages end with the attribution line given by the harness.
