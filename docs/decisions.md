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

## P1: verifier

20. **Normalization.** Unicode NFKC, lowercase, Devanagari digits to ASCII, then every character
    outside Unicode categories `L`, `M` and `N` becomes a space, and spaces are collapsed. `\w` is
    not used because it drops Devanagari vowel signs. This also turns zero-width joiners into spaces.
21. **Minimum quote.** A normalized quote under 3 characters is cleared (`quote_too_short`).
22. **(Replaced in P1b) Fuzzy match.** Exact substring first. Fuzzy only for normalized quotes of at least 12
    characters, with `rapidfuzz.fuzz.partial_ratio` of 90 or more.
23. **(Replaced in P1b) Fuzzy length guard (added).** No fuzzy match when the quote is longer than the recap.
    `partial_ratio` would then score 100 for a quote that adds words around the whole recap.
24. **Number check.** Each digit sequence in the value must be a whole digit sequence in the
    normalized quote ("9" does not match "98"). If not, the value is kept with the warning
    `number_not_in_quote`, because spoken numbers may be written in words.
25. **(Replaced in P1b) Statuses.** `empty`, `verified_exact`, `verified_fuzzy`, and `cleared` (with `reason`).
    A blank string counts as no value or no quote.
26. **(Replaced in P1b) Known limits (confirmed by a probe, open).** Each of these passes verification with no warning:
    - fuzzy: a long quote that drops "nahi" (also "नहीं") from the recap, which flips the meaning;
    - fuzzy: a long quote with one digit changed (99.6 against a spoken 98.6). The number check
      compares the value with the quote, not with the recap, so it does not catch this;
    - exact: a quote cut off mid-word, or cut just before "nahi", because it is still a substring.
    Possible fix, not applied because it changes the specified rule: for fuzzy matches, require the
    digits and negation words to be the same as in the matched part of the recap, and flag any
    quote that is followed or preceded by a negation word in the recap.
27. **Frontend types.** `frontend/src/lib/types.ts` still has the old `VerifiedField` and `Gap`
    shapes, because P1 excludes frontend changes. Update it before the review screen is built.

## P1: gap rules

28. **One gap per field.** `missing` when a required field has no value, otherwise `needs_check`
    when it has the `number_not_in_quote` warning. `message_key` is `gap.<kind>`. The i18n
    strings are not added yet (no frontend changes in P1).
29. **Order.** `required_fields`, then `required_by_visit_day` keys, in rules-file order. Warned
    fields that the rules do not list follow in form-schema order.
30. **Warnings do not depend on rules.** `needs_check` applies to any warned field. So empty rules
    give no `missing` gaps, but a warning is still flagged. A check is never hidden by config.
31. **Cleared fields.** A cleared required field is `missing`. A cleared field that is not
    required raises no gap; its `reason` stays on the `VerifiedField` for the review screen.
32. **Rules typos.** A field key in the rules file that is not in the schema raises an error
    instead of being skipped. Missing `required_fields` or `required_by_visit_day` means none.

## LLM model

33. **Model.** `openai/gpt-oss-120b` on Groq, checked 27 Nov 2026. It is not on the Groq
    deprecation page and supports strict JSON schema output, which fits the fixed form. Limits seen
    on this account: 1,000 requests per day and 8,000 tokens per minute (the Groq docs also list
    30 requests per minute and 200,000 tokens per day). `openai/gpt-oss-20b` is the lighter
    fallback. Hinglish extraction accuracy is not yet measured; use the eval set to compare.
    Strict mode requires every field in `required` and `additionalProperties: false`.
34. **One env file.** The real file is `.env` in the folder above the repo; `asha-voice/.env`
    is a git-ignored symlink to it.

## P1b: fail-closed verifier

35. **Principle.** When unsure, clear or flag. These replace items 22, 23, 25 and 26.
36. **Whole tokens only.** The normalized quote's tokens must be a contiguous run in the recap's
    tokens. Fuzzy matching is gone, and so is the `rapidfuzz` dependency. A quote longer than the
    recap can never be such a run, so it is cleared. The 3-character minimum stays. Cost: a quote
    with one spelling slip by the model is now cleared.
37. **Statuses.** `empty`, `verified_exact`, `cleared`. `verified_fuzzy` is removed.
38. **(Window now stops at sentence ends, P2b) (Window size replaced in P1c) Negation guard.** Up to 2 tokens before and 2 after every occurrence, overlaps included.
    "Not part of the quote" is read as position: a token outside the matched span counts, even if
    the quote has the same word elsewhere. Punctuation is removed first, so a negation in the next
    sentence also warns. That is an accepted false flag. The warning is added once per field.
39. **("None does nothing" replaced in P1c) Polarity.** Checked only for `polarity_fields`, and only when `polarity` is set. "Contains a
    negation word" means a whole token of the quote.
40. **Guard config fails loudly.** A missing `negation_words` or `polarity_fields` key, a
    non-text negation word, or an unknown polarity field raises an error.
41. **verify_field signature.** `verify_field(field, raw_text, rules=None, *, field_key=None)`.
    Without `field_key` the polarity check cannot run; `verify_extraction` always passes it.
42. **Gaps.** Any verifier warning gives one `needs_check` gap, so a new warning cannot be missed.
43. **Cleared fields.** `reason` stays on the result, optional fields included. No gap is added
    for an optional one.
44. **P1 tests changed.** Removed `test_fuzzy_match_on_long_quote_with_one_wrong_character`
    (replaced by `test_one_wrong_character_in_a_long_quote_is_cleared`, which expects the
    opposite), `test_fuzzy_match_not_allowed_on_short_quote` (no fuzzy path left; covered by the
    whole-token tests) and `test_fuzzy_not_used_when_quote_is_longer_than_recap` (renamed
    `test_quote_longer_than_recap_is_cleared`). The other P1 verifier tests now pass the fixture
    rules in, so they no longer read the real YAML.
45. **Frontend types.** Item 27 still applies; `ExtractedField.polarity` is also missing there.
46. **(Partly closed in P1c, see item 52) Open gaps (confirmed by a probe with the real rules).** Each passes with no warning:
    - a decimal cut at the point: quote "temperature 98" against a spoken "98.6", because
      normalization splits "98.6" into the tokens "98" and "6";
    - a negation three or more words away ("bukhar bilkul bhi nahi");
    - a spelling that is not in `negation_words` ("nai");
    - a wrong `value` beside a correct quote when `polarity` is not set, or on any field outside
      `polarity_fields`. The value is only checked for its numbers. The review screen shows the
      value next to its quote so the ASHA can catch it.
    Possible fixes, not applied: keep digits joined by "." as one token (changes the specified
    normalization); flag a polarity field that has a value but no polarity (the spec says to do
    nothing).

## P1c: remaining verifier gaps

47. **Decimals (approved change to item 20).** A "." with a digit on both sides is kept, checked
    after the Devanagari digits are converted. Every other "." becomes a space. So "98.6." is the
    token "98.6", and "1.2.3" stays one token. A comma is not a decimal point.
48. **Number check.** It compares whole numbers, decimals included, and also finds them inside a
    token such as "2.5kg". "98" does not match "98.6", and "98.60" does not match "98.6", which
    raises a flag. This refines item 24.
49. **Missing polarity.** A `polarity_fields` field that keeps a value and has no `polarity` gets
    `polarity_missing`. Empty and cleared fields get no warning.
50. **Negation window.** `negation_window` in the rules, now 3. It must be a whole number of 1 or
    more; missing, text, decimals, true/false, 0 and negatives raise an error, because 0 would
    switch the guard off.
51. **Spellings.** Added nahee, nhin, nai, nahii, bagair, nil. TODO(verify). No Devanagari form of
    "bagair" was added, because only the listed words were requested.
52. **Open gaps (confirmed by a probe with the real rules).** Each passes with no warning:
    - a number cut where the decimal is not written as digit-dot-digit: "98 point 6",
      "98. 6" or "2,5" (a quote ending at "98" or "2" still matches);
    - a negation four or more words away;
    - a word that is not in `negation_words`, for example Devanagari "बगैर";
    - a wrong `value` beside a correct quote: on any field outside `polarity_fields`, or on a
      polarity field when `polarity` agrees with the quote but the value text does not. The review
      screen must show the value next to the quote.
    How Wispr Flow types spoken decimals has not been tested.
53. **P1b tests changed.** The "outside the window" test now uses four words, the overlapping
    occurrences test has one more filler word, and the two `polarity=None` cases now expect
    `polarity_missing`.

## P2: extractive LLM extraction

54. **("Text value = quote" replaced in P2b) The model selects, code writes.** The reply has only `quote` and `polarity` per field
    (a `value` key makes the reply invalid). Text value = quote. So a text value can no longer
    contradict its quote.
55. **One field list.** `fields` (id, label, kind) in `rules/hbnc.yaml`. `HBNCExtraction`,
    `VerifiedExtraction`, `FIELD_KEYS`, the LLM schema and the prompt are built from it.
    The form models come from the real file at import, so a rules dict passed to `extract` may
    list a subset of those fields but no new ones.
56. **`ExtractedField`.** The verifier already used this name for its input, so the API fields
    (`id`, `status`, `warnings`, and `reason` for the UI rule) were added to it as optional.
    `verifier.py` and `gaps.py` are unchanged.
57. **Number fields.** Numbers are read from the normalized quote. Two or more different numbers:
    last one said, plus `multiple_numbers` ("3.2" and "3.20" are the same). No digits ("dhai
    kilo"): value is null, quote kept, warning `number_not_found`. The quote stands in as the
    value during verification only. Number warnings are added only to quotes that pass.
58. **Number kinds.** `baby_weight`, `baby_temperature`, `mother_temperature`. TODO(verify). So
    "bukhar nahi hai" in a temperature field has no value and is always flagged.
59. **Polarity** is dropped for fields outside `polarity_fields`, and for empty or cleared fields.
60. **LLM client.** `httpx`, no new dependency. Temperature 0, 30 s timeout. Strict `json_schema`
    worked with `openai/gpt-oss-120b` (28 Nov 2026). It falls back to `json_object` only when an
    HTTP 400 names the response format or schema; the fallback is tested with a fake server only.
61. **Retries.** Invalid reply: one retry with the error added. 429: up to 3 tries, waiting
    `retry-after` capped at 30 s (5 s if unusable), then `RateLimited`. 5xx: one immediate retry.
    Timeouts, connection errors and other 4xx: `ExtractionError`, no retry. A worst-case request
    can take a few minutes.
62. **Logging.** Token counts at INFO. Never the recap, key, or response bodies, and exception
    messages carry none of them.
63. **(Key also has reasoning effort, P2b) Cache.** Key = SHA-256 of model, built system prompt, a hash of the rules in use (not the
    file on disk, which may be newer than the loaded rules), recap and visit day. Only valid
    replies are stored. Verification and gaps run again on every hit. `LLM_CACHE` defaults to on.
    Cached files hold words from recaps, unencrypted and with no expiry: mock data only.
    Turn it off before any real use.
64. **Endpoint input.** Blank recap, over 5000 characters, or a `visit_day` in neither schedule
    gives 422. A wrong day would silently drop that day's required fields.
65. **Prompt.** `<` and `>` are removed from the recap sent to the model so it cannot close its
    tags. Beyond the brief, the prompt says never to join separate words, to keep words of amount
    ("zyada", "thoda"), and how to quote a correction with no subject word. Reason: in the first
    real run "zyada bleeding nahi" came back as "bleeding nahi" with no warning, and the corrected
    weight was cleared (`quote_not_found`; that reply was not kept, so the cause is not confirmed).
    The second run had neither problem. Two runs on one recap are not an accuracy measure.
66. **Open limits.** Only the prompt stops a quote from dropping a qualifier such as "zyada".
    The verifier proves words were said, not that they belong to the field: if a recap contains
    "return weight 9" and the model quotes it, it passes.
67. **Token cost.** About 2,100 prompt and 800 to 900 completion tokens per call, so roughly two
    calls a minute within 8,000 tokens a minute. Plan the P3 eval around this.

## P2b: sentence snapping, sentence-bound negation, reasoning effort

68. **Sentences.** One splitter (`services/sentences.py`) for the negation guard and snapping.
    Ends are ".", "?", "!", "।" and new lines, except a "." between two digits. A run such as
    "...\n\n" is one boundary. The sentence text keeps its end punctuation, because "?" matters.
69. **Snapping.** Text fields that passed quote verification get `value` = the recap sentence(s),
    copied as typed. `quote` is unchanged for the audit log. Cleared fields stay cleared.
70. **`display_text`** (new API field). The sentence for every surviving field. A number field
    keeps the number in `value`. When the recap is not snapped it is the quote.
71. **`not_snapped`.** Fewer than 2 boundaries and more than 150 characters (after trimming).
    The final full stop counts as a boundary. Only text fields get the warning; they keep the
    old value and old checks. A short recap with no punctuation is one sentence.
72. **Re-check after snapping.** The sentence counts as the quote. `negation_next_to_quote` is
    dropped, since a negation in the sentence is now in the value and the window cannot leave
    the sentence. Polarity is checked again on the sentence. Other warnings are kept.
    Number fields are not snapped, so they keep the window check inside their sentence.
73. **Quote in several places (added).** If the quote is in sentences with different words, the
    value holds each of them, with `quote_in_multiple_sentences`, and polarity is checked on each.
    Picking one silently could pick the wrong meaning. Identical sentences count once.
74. **Reasoning effort.** `LLM_REASONING_EFFORT`, default `low`; empty means not sent. If a 400
    names `reasoning_effort`, the client drops it, logs a warning and sends again. Groq accepted
    it (28 Nov 2026). The requested setting is part of the cache key. The prompt is unchanged.
75. **Tokens** on the P2b recap, one run each: not sent 2123 prompt + 834 completion = 2957;
    `low` 2075 + 592 = 2667 (about 10% less). Both runs filled the same fields. One run each is
    not an accuracy comparison. Completion tokens vary between runs.
76. **P2 test changed.** `test_text_value_always_equals_the_quote` is now
    `test_text_value_is_the_sentence_that_holds_the_quote`.
77. **(Partly closed in P2c) Open gaps (confirmed by an offline probe with the real rules).** Each has no warning:
    - polarity "absent" is wrong, but a "nahi" about something else is in the same sentence
      ("bukhar nahi hai, bleeding zyada hai"). Before P2b this was flagged;
    - dictation puts a full stop before the negation ("doodh pee raha. Nahi hai."), so the value
      drops it and the window does not cross. Before P2b this was flagged;
    - the same with an abbreviation ("approx. nahi hai");
    - a short recap with no punctuation is one sentence, so any "nahi" in it satisfies "absent".
    Possible fixes, not applied because they change the specified rules: end the polarity check
    at commas as well, and flag a sentence whose next sentence starts with a negation word.
    A very long sentence also snaps whole when the recap has 2 or more boundaries.

## P2c: two flag-only checks for polarity fields

78. **Flag only, polarity fields only, any polarity.** Neither check clears a field or changes an
    existing one. Both live in `verifier.py` and look at every place the quote occurs. Snapping
    keeps both warnings. Existing checks do not split at commas.
79. **`negation_in_next_sentence`.** The first word of the sentence right after the quote's last
    sentence is in `negation_words`.
80. **`negation_in_other_clause`.** Clauses end at "," and at a whole word in `clause_breaks`
    (and at a sentence end). The break word belongs to no clause. A quote that covers several
    clauses owns all of them. The warning means a no-word sits in a clause the quote does not touch.
81. **`clause_breaks`.** In the rules: aur, lekin, par, but, and. TODO(verify). A missing key, an
    empty list, a non-text entry, or an entry that is not exactly one word raises an error.
    "par" also means "on" in Hinglish, which can cause extra flags.
82. **Warning codes.** The frontend lists none yet, so nothing was added to `types.ts`. Both give
    a `needs_check` gap through the existing rule.
83. **Open gaps (confirmed by an offline probe with the real rules).** No flag for:
    - the model quoting the whole two-clause sentence with a wrong "absent": the quote owns both
      clauses. Real runs so far often quoted whole sentences, so this case is likely;
    - clauses joined by "और" with no comma (not in `clause_breaks`);
    - a word before the no-word in the next sentence ("Bilkul nahi.");
    - an abbreviation before "bilkul nahi";
    - two clauses with no comma and no clause word.
    Possible fix, not applied: also flag when the quote itself covers several clauses and only
    some of them hold a no-word.
    Known false flag: a next sentence that starts with "Nahi" about something else.

## P4: frontend (Home, Recap, Review)

84. **New read endpoints.** `GET /api/households` (next unsaved visit from `scheduling.py`, sorted
    overdue, due, later; a baby with every visit saved is left out) and `GET /api/form?visit_day=N`
    (fields in `copy_blocks` order, the government-form order, with labels and `required`).
    `/api/form` repeats the gap rules' "required" set for display; `gaps.py` is unchanged.
    CORS now exposes `Retry-After`. No verification logic changed.
85. **Field labels** come from the rules through the API, so field names are not listed again in
    the UI. They pass through `fieldLabel()` in `i18n.ts`, which can override one per language.
86. **Language.** `en` holds Hinglish where the brief gave Hinglish. `hi` is a copy of `en`
    (TODO(verify)), including the keys that had Hindi text at setup.
87. **"Aapne kaha:"** shows the recap sentence when it differs from the value (number fields),
    otherwise the quote (text fields, whose value already is the sentence).
88. **Card status order:** edited, check (any warning), cleared, required, empty, ok. A cleared
    required field says "Nahi mila" plus "Ye zaroori hai", because it may have been said.
    An unknown warning code still flags the card.
89. **Summary count** includes flagged, missing-required and cleared fields the ASHA has not
    edited. Empty optional fields are orange, as specified, but not counted.
90. **Editing.** Any save marks "Aapne badla" and hides the old warnings, also when unchanged.
    Saving a blank required field shows it as required again. Typed values are not validated, and
    the draft keeps `polarity` and gaps as first returned. P5 must handle edits on save.
91. **Draft.** In memory only, one baby at a time. Typing for another baby replaces it, so one
    baby's recap is never shown for another. Changing the text drops the result and edits.
    Leaving the recap screen cancels the request. Review without a result goes back to Recap.
92. **Cancel** stops the browser waiting. The backend call still finishes and uses quota.
93. **Mock mode** fakes only the recap check; households and form still come from the backend.
    A banner says the result is canned. The canned data follows the brief's mix, so unlike the
    real rules it has an empty always-required field with no gap (`mother_bleeding`).
94. **Sample button** works only when the box is empty, so it cannot overwrite dictation.
95. **Review route** is `/visit/:householdId/review`. No visit record exists until P5.
96. **Test tools.** vitest, jsdom and Testing Library (dev only). `npm run typecheck` checks the
    real tsconfig files; plain `tsc --noEmit` checks nothing with this solution-style config.
97. **Home** no longer shows the setup "Connected" text; the header is the app name only.
98. **Phone testing.** `make phone` serves the production build (not the dev server, which can
    serve source files) and passes `/api` to the local backend, so the page and API share one
    address and CORS is not involved. `make tunnel` exposes it through ngrok with HTTP basic
    auth, because the API has no login of its own and every check spends LLM quota. The
    password is generated into `.phone/policy.yml` (git-ignored). Invented data only.

## P2d: snap text values to the clause

99. **Clause cut** (changes items 69, 70 and 72). Inside the quote's sentence, clauses end at
    commas and at `clause_breaks` words. The text runs from the start to the end of the clause(s)
    the quote touches, and always holds the whole quote. A comma directly between two digits
    ("2,5") is not a break. P2c's own clause splitting and warnings are unchanged in code.
100. **Whole sentence instead** when: the quote crosses sentences; the cut would keep every word
    (so end punctuation stays); fewer than 2 words would be left; or a symbol (such as "№") stops
    words being matched to their place. A "?" right after a clause is kept.
101. **Fillers.** Break words fall outside the clause. `clause_fillers` (haan, हां, हाँ) are
    dropped from the start of a clause, never from inside the quote. TODO(verify).
102. **New break words** और, लेकिन, पर were not in the rules before. TODO(verify). They also feed
    P2c, so Hindi-script sentences joined by them can now get `negation_in_other_clause`. More
    break words can only add that warning, not remove it.
103. **Negation check on the clause** (reading of "run the checks on the clause"). A no-word within
    `negation_window` words outside the shown text, in the same sentence, gives
    `negation_next_to_quote` on any text field. Without this, cutting at a clause could drop a
    "nahi" with no warning on fields that are not yes/no. Polarity is checked on the clause.
104. **P2c test changes.** Two end-to-end tests expected the whole sentence as the value; they now
    expect the clause. Their warning assertions are unchanged.
105. **Open gaps (confirmed by an offline probe with the real rules).** No flag for:
    - the model's quote covering both facts: the value keeps both (the quote is never cut);
    - a no-word past the window ("doodh pee raha hai, par achhe se nahi");
    - a cut qualifier with no no-word ("... lekin bahut kam", "... aur kam se kam");
    - "par"/"पर" meaning "on" ("naal par laali hai" becomes "laali hai").
    The review screen now shows the clause, not the full sentence, so the ASHA cannot see the cut
    words there. Possible fix, not applied: send the full sentence as a separate field and show it
    on the card; drop "par" and "पर" from `clause_breaks`.

## P5 part 0

106. **"par" and "पर"** are no longer in `clause_breaks` (they often mean "on"). This closes that gap
    in item 105. TODO(verify): when they mean "but", the parts are no longer split.
107. **`sentence_text`** on every field that passed: the full sentence(s) holding the quote, for the
    review screen. `value` and `display_text` stay the clause. It is the clause when sentences
    cannot be told apart, and null for empty or cleared fields.

## P5 part A: review screen

108. **Number reading** moved to `services/numbers.py`, used by extraction, `POST /api/numbers/parse`
    (new, no LLM) and confirm, so a dictated fix is read by the same code. With two or more
    different numbers the card asks her to pick; it never picks. Text with none is not accepted,
    so a number field cannot be blanked.
109. **Units** are `unit` in the rules (kg, °F), sent by `/api/form` with `yes_no`. TODO(verify).
    A unit is only a label: nothing converts or checks what was said.
110. **Card text.** "Poora sentence" shows when it differs from the shown value, with the form
    clause in bold. "Aapne kaha" shows when it differs from both. A difference in case or closing
    ".", "!", "।", "," does not count; "?" does. On yes/no cards the quote sits under the big
    word. This replaces item 87.
111. **Blocking.** A card blocks Confirm when it has a gap, a warning or a cleared value and no
    complete fix. Cleared optional fields block too (something may have been lost). Empty
    optional fields stay orange, with "Sahi hai" and "Badlo", but do not block.
112. **Sources.** `dictated_fix` when the AI had no answer for the field; `typed_edit` when she
    changes the AI's answer, including a yes/no tap or a number pick. `accepted_flagged` is
    "Sahi hai"; `skipped` is "Nahi liya".
113. **Yes/no fields.** New words clear the yes/no answer, and the card blocks until "Hai" or
    "Nahi hai" is tapped. A missing one is answered by tapping, with no text box.
114. **"Sahi hai"** is not offered where it would leave a required field empty. "Nahi liya" is
    offered only for a required field the recap gave nothing for.

## P5 part B: save and audit

115. **Confirm rebuilds the AI result** from the recap and each sent AI quote and polarity, with
    the extraction pipeline (no LLM call). Flags and required fields come from that rebuild. A
    sent AI value, quote or polarity that differs is 422, so removing warnings in the browser
    does not remove a flag. Limit: the server cannot prove a quote came from the model, and a
    cleared field sent as empty would lose its flag on optional fields.
116. **Rules per source.** A flagged field (gap or cleared) cannot stay `ai_verified`.
    `ai_verified` and `accepted_flagged` must equal the AI answer. `skipped` is only for a
    required field with no AI answer, and `skipped[]` must match. A changed number must be one
    the code reads from the dictated text. A changed yes/no field needs an answer. A required
    field needs an answer or `skipped`. Every form field is sent exactly once.
117. **Errors.** 404 unknown household, 422 with field ids and problem codes (no recap text),
    409 for a visit already saved (also a unique index). The visit day must be in the schedule
    for the delivery type; it does not have to be the next one.
118. **Saving** is one transaction: Visit, a VisitField per form field (new columns `number`,
    `polarity`, `source`; `quote` is the AI quote), a follow-up and the audit row.
    `ai_source` ("llm" or "mock") is extra in the request so canned results are marked.
119. (Replaced in P6, item 139) **Next visit** is `scheduling.next_visit`: the first visit with no saved record, which can
    be an earlier overdue one with a past date. Older open next-visit follow-ups are marked done.
120. **Audit.** One `visit_confirmed` row: recap, AI output (with warnings as rebuilt and as
    sent), flags, one edit per field not left as `ai_verified` (old and new value, number,
    yes/no, source), model, SHA-256 of the system prompt, rules hash and time. Model, prompt and
    rules are the server's at confirm time. Only the final answer is kept, not earlier changes
    on the screen. `audit.log` now takes the caller's session.
121. **Append only** is enforced by SQLite triggers (update, delete, replace), and tests check
    that no route uses PUT, PATCH or DELETE. Someone with the database file can still remove the
    triggers or the file. A non-SQLite database would need its own guard.
122. **Old databases** gain missing nullable columns at startup; rows are kept.

## P5 part C: wiring

123. **Saved page** is `/saved/:visitId` and loads `GET /api/visits/{id}`, so it survives a reload.
    The draft is cleared there, not on Review, which would redirect to Recap first.
    "Copy blocks" is a disabled placeholder until P6.
124. **Failed save** keeps the draft and fixes. 409 says the visit is already saved. While saving,
    the cards are disabled.
125. **Mock mode saves for real** into the local database, marked `ai_source: mock`. Because
    confirm rebuilds the result, the canned data must match the real rules for the sample recap.
    The sample gained "Maa ko zyada bleeding nahi hai." and bleeding is a fourth good field
    (replaces item 93's mix). A canned result cannot be saved against a different recap (422).
    A rules change can make the canned data stop matching.
126. **Open risks.** Units are not checked against what was said ("2800 gram" would show as
    "2800 kg" with no flag, and "37" as "37 °F"). Typed text values are not validated. A text
    edit on a number field keeps whatever number she picks from her words.

## P6 part A: unit and range checks

127. **Settings** `conflict_unit_words` and `plausible_range` on number fields in the rules. Every
    value was chosen by the team, with no official source. TODO(verify). They are data-entry
    checks: they add `unit_mismatch` or `number_out_of_range` and never convert, change or clear.
128. **Matching.** Whole words after normalization, with digits split from letters ("2800g").
    Unit words are looked for in the quote only. The range uses the number being recorded; one
    that cannot be read as a number counts as out of range. Limits are included in the range.
129. **Fixes are checked too.** A number she dictates or picks is checked on her own words
    (`/api/numbers/parse` now takes `field_id` and returns warnings per number). The card stays
    orange until "Sahi hai", sent as `acknowledged`. Confirm checks again and answers 422
    `number_needs_check` without it. A pick from a quote is checked on the picked number, so the
    pick itself answers a unit word elsewhere in that quote.
130. **`accepted_flag`** (new VisitField column): "Sahi hai" on a flagged card, either the AI's
    flag or a warning on her own number. The audit edit also lists `fix_warnings`.

## P6 part B: output blocks and follow-ups

131. **Blocks** are Baby, Mother, and Advice and referral. Feeding moved into Baby, so the flat
    field order is unchanged. Every field must be in exactly one block, or the build fails.
    TODO(verify) order, grouping and titles.
132. **Lines** are "label: value unit", one line per field (line breaks in a value become spaces).
    "nahi liya" for skipped; the yes/no word for a yes/no field with an answer, or her words
    when it has none; the number with its unit for number fields (her other words are not
    written); otherwise her clause. Nothing saved is "-".
133. **Words and labels** (`label`, `label_hi`, `output_words`) come from the rules. `?lang=hi`
    uses the Hindi ones. All Hindi is a draft. TODO(verify).
134. **Follow-ups:** next visit, then each "nahi liya" field, then each `accepted_flag` field.
    "Sahi hai" on an empty optional card that had no flag is not listed. No referral
    follow-up is derived: the referral line shows only what she said.
135. **Open risk.** A yes/no line shows only "Hai" or "Nahi hai", as specified, so amount words
    are lost: "zyada bleeding nahi hai" (no heavy bleeding) is written as "Nahi hai".

## P6 part C: Output page

136. **Copy.** The clipboard API first, then a hidden read-only textarea with `execCommand`.
    "Copy ho gaya" shows for 2 seconds only when a copy worked. A failure message stays, and
    the block text can be selected by hand. "Sab copy karo" copies each title and its lines,
    with a blank line between blocks.
137. **Layout.** Blocks, then "Aage ka kaam", then "Sab copy karo" and Home. The page uses the
    current UI language for `?lang`. "Copy blocks" on Saved is now the main button.
138. **Text.** "Saari visit ho gayi" was replaced by "Is ke baad koi visit tay nahi hai": with
    part D, no later visit does not mean every visit was done.

## P6 part D: next visit

139. **After a save** the Saved page, the output follow-ups, the confirm reply and the follow-up
    row use `scheduling.next_visit_after`: the first scheduled day after the saved one that is
    not saved. It can be overdue. After the last day there is none. Home still uses
    `next_visit`, the earliest unsaved visit.
140. **In the normal flow both rules give the same date,** because Home only opens the earliest
    unsaved visit. Past dates on seeded babies come from their seed birth dates: those visit
    days really have passed relative to those dates.

## P4b part 0: yes/no safety (changes items 132, 135 and 113)

141. **Yes/no lines** are "word (her clause)". Her words are printed only when they agree with
    the word: a negation word in them means "absent", none means "present". Otherwise, or with
    no words, the line is "word (aapne chuna)". This is a word check, so a clause such as
    "bleeding nahi ruk rahi" answered "Hai" prints "(aapne chuna)". Closing punctuation is
    dropped inside the brackets. TODO(verify) whether the government form accepts the extra words.
142. **Tap-only flags.** A yes/no field with polarity_absent_without_negation,
    polarity_present_with_negation, polarity_missing, negation_next_to_quote,
    negation_in_other_clause or negation_in_next_sentence cannot be `accepted_flagged`
    (422 `needs_yes_no_tap`, checked on the rebuilt warnings). The card offers only the two
    answers until one is tapped. The list is repeated in `lib/review.ts`.
143. **Accepted empty field** in the follow-ups reads "<field>: AI ko nahi mila, aapne khali maana".
    The UI recognises it by the "-" value; the API shape is unchanged.

## P4b step 1: Hindi first

144. **Language.** Hindi is the default. A header button switches to English; the choice is kept
    in localStorage (guarded). The routes are redrawn on a switch; the draft is kept, an open
    edit box or a request in progress is not. `en` is now plain English; the Hinglish is gone.
    All Hindi is a draft. TODO(verify). This replaces items 86 and 85's override table.
145. **Field labels** use `label_hi` from the rules; `/api/form` now also returns it (added
    field, nothing else changed). The output page asks for `?lang=hi`, so **copy blocks are in
    Hindi by default**. Her own words stay in whatever script Wispr typed.
146. **Size.** Hindi body 20px, small text 18px; English 18px and 16px. Line height is at least
    1.5 everywhere (1.6 for body) so Devanagari marks are not clipped.
147. **Reason code** is no longer shown on cleared cards; the sentence says why.
148. **Mock and sample** are in Devanagari and live in `mock.ts`, not translated, because
    confirm rebuilds the canned result from those exact words. They were checked against the
    real rules.

## P4b step 2: Recap

149. **Title** "आज की विज़िट बोलो", with the baby and visit day under it.
150. **Memory list** is a closed `<details>`. Fields and order come from `/api/form`; short words
    (`say.<id>`) and icons are decoration, with the rules label as fallback. It detects nothing.
    If the form cannot load, the list is left out. The text box is at least 42% of the screen.

## P4b step 3: Review

151. **Groups** are decided from the AI result, so a card never moves while she works:
    flagged or missing required (always open); verified (folded); empty optional (folded, grey,
    pill "नहीं बोला"). Cleared optional fields are in the first group. A folded group stays open
    while a card inside it blocks Confirm. Empty optional cards are no longer orange and no
    longer offer "सही है" (replaces item 89 and part of 111).
152. **Two buttons at most.** Exactly two numbers: only the two number buttons, then "बदलो"
    after the pick. Three or more: "सही है" and "बदलो" (typing then offers the numbers).
    Required and empty: "बोलो" and "नहीं लिया"; "बोलो" opens the box (no always-open box now).
    Exception: a missing required yes/no has "है", "नहीं है" and "नहीं लिया", or it could never
    be left empty on purpose.
153. **Yes/no cards** have only the two answers, so their words can no longer be edited by hand
    (replaces item 113). If her words disagree with the tap, the copy line says "(आपने चुना)".
154. **One solid blue action:** the sticky bottom button. "रखो" in the edit box is outlined.
    The bar is in the page flow, so it never covers the last card at the end, and
    `scroll-padding-bottom` keeps focused boxes clear of it.

## P4b step 4: Home and Saved

155. **Home** asks "आज किसके घर जाना है?". Each baby is one button: name, pill, mother's name
    (kept so she picks the right house), visit day and date. The API order is kept.
156. **Saved** is a check icon with "हो गया", the baby and day, the next date large, and two
    buttons: "कॉपी करो" and "होम".

## P4b step 5: general

157. **Header.** The language button sits at the top right on the back link's row; the app name was
    taken off the screens to save height. Screens without a back link keep that row empty.
158. **One solid button:** on Output the per-block copy buttons are outlined, beside each title,
    and "सब कॉपी करो" is solid (changes item 137 and the P6 "large blue Copy buttons").
159. **Scroll height** (page height / screen height, mock mode, Hindi, measured in headless Chrome).
    360x740: Home 1.59, Recap 1.04, Review 1.97 (folded; 4.28 all open), Saved 1.0, Output 1.88.
    320x568: Home 2.34 (8 babies), Recap 1.23, Review 2.57, Saved 1.19, Output 2.59, so three
    screens are over two heights at 320. A phone browser's own bars leave less height than this.
160. **Hindi review list** is `docs/hindi_review.md`, generated from the strings and rules.

## P3 part A: eval labels

161. **Labels** are in `backend/data/eval_recaps.json` (format in `docs/eval_format.md`). A
    `sentence` is found by the app's word matching, so case and punctuation do not matter.
162. **Stricter than the brief, so a label mistake cannot hide a wrong answer:** a yes/no field
    must have a polarity; a number must be one of the sentence's digits when it has any; each
    required field must be in `expected` or `expected_gaps`; unknown keys are errors.
163. **Old format.** No old-format recaps existed and no recap sheet was saved. The converter
    assumes `fields_mentioned` is a list of field ids and `numbers` maps field id to number.
    It leaves sentences and polarities empty and lists them.
164. **`new_recap`** appends to the label file and never changes existing entries. The setting
    is guessed from the script.

## P3 part B: metrics (`eval/metrics.py`, plain code)

165. **Invented values** (metric 1): a filled text value that is not a run of the recap's words;
    a filled number not among the recap's numbers; a yes/no answer with no quote. A value the
    app joined from several places (`quote_in_multiple_sentences`) passes only if it splits into
    runs that are each in the recap and each hold the quote. Warnings do not excuse invention.
166. **Correct** (metric 2): the shown words (number fields: the display text) overlap the
    labeled sentence, the number matches (or both have none), and the yes/no answer matches.
167. **Metric 4** is two lists. `silent_wrong`: a filled field that is wrong, cuts meaning, or
    was never said, with no warning, gap or cleared state. `silent_missed`: said, left empty
    and not flagged (an optional field). Report both, so neither hides in the other.
168. **Meaning cut:** a text value leaves out a "no" word (rules) or an amount word
    (`AMOUNT_WORDS`, TODO(verify)) of the labeled sentence, and no other filled field shows it.
    It does not change "correct" (metric 2) but counts as wrong for metric 4.
169. **False flags** (metric 5): one per field. A warning or gap on a field that is correct with
    no meaning cut, or a "missing" gap on a field that was said. The brief's "counted again in
    metric 4" for correct-but-warned fields was read as metric 5, since metric 4 is only about
    answers with no warning.
170. **Known weak spots (confirmed on hand-made cases). `silent_wrong` can be too low:**
    - two facts in one labeled sentence: the wrong half still overlaps, so it counts correct,
      and is not listed unless it drops a "no" or amount word;
    - a cut that changes meaning with no listed word ("..., kal raat ko" left out).
    Read the correct fields by hand before quoting the number.
171. **Call numbers** (metric 6): the summary leaves cache hits out of the averages. Collecting
    tokens, seconds and 429 waits from the client is part of the runner (part C, not built).

172. **Unlabeled entries** carry `"labeled": false`. `python -m eval.labels` lists them and
    checks only their id, setting, visit day and text; they are never scored. Answers on an
    entry still marked false are pointed out in a note.

## P3 C0: list markers

173. A leading "- ", "• ", "* " or "– " (a space is required after it) is removed, on every line,
    from `value`, `display_text` and `sentence_text`, including unsplittable recaps. The quote,
    the recap, verification and sentence splitting are unchanged. "-2" and "खाने-पीने" stay.

## P3 C1: span labels

174. **Text field with a span:** correct only if the value holds one whole span (verifier word
    matching), in whichever sentence. Without a span the overlap rule stays. If the value misses
    its own span but holds another field's span from the same sentence, that is named.
175. **Number fields with a span** (reading of "use the number rule as before"): their value is
    only the number, so containment cannot apply. Correct means the shown words overlap the
    labeled sentence or a span, and the number matches. No current number span lies outside its
    sentence, so spans change no number result; two equal numbers in one sentence stay
    indistinguishable.
176. **Both facts in one box** (own span plus another's) stays "correct", as specified; the
    report notes it on the line.
177. **Unchanged:** the meaning-cut check still compares against the whole labeled sentence.
    This updates item 170: a wrong half is now caught for text fields that have a span.
178. **37 spans** were added to 7 draft labels (r03 has none). They are part of the draft to be
    reviewed.

## P3 C2: runner and report

179. **App changes for the eval only:** `extract` takes an optional `observer` (the model's raw
    reply and whether it was cached), and the LLM client counts tokens and 429 waits. The
    prompt, verifier and results are unchanged.
180. **Runner.** Cache on by default (even if `.env` turns it off). The estimate assumes every
    call is uncached. It sleeps before any call that follows an uncached one. A failed recap is
    listed, left out of the totals, and the run exits 2 ("INCOMPLETE"); invented values exit 1.
    Tokens are everything one recap used, retries included. Seconds include 429 waits.
181. **Report verdicts:** correct, wrong, silent wrong, missed, silent missed. A text field that
    meets metric 2 but cuts meaning gets "wrong" or "silent wrong", so verdict "correct" can be
    lower than metric 2. Fields filled but never said have their own lines.
182. **quote_not_found diagnosis** (`eval/quote_diff.py`): "chandrabindu or nukta", "script"
    (another-script word left out or rewritten), or "other". It only describes; no folding.

## P3 C3: first run (28 Nov 2026, 8 draft-labeled recaps, one run per setting)

183. **Results** are in `docs/eval_results.md`. Read the lines with these points in mind. Nothing
    was changed because of them.
    - **r07 danger signs missed at both settings.** The recap says "Saans tez chal rahi hai" (and
      "doodh nahi pee raha hai"); the field came back empty. It was flagged only as a missing
      required field. The prompt does not say what counts as a danger sign. TODO(verify) the
      official list before changing the prompt.
    - **Scorer false alarm, r09 mother_bleeding (low).** The value holds exactly the labeled span.
      The cut check still compares with the whole two-fact sentence and counted the "नहीं" about
      fever as lost. At medium the temperature box held that clause, so the same bleeding value
      counted as correct (and its warning as a false flag).
    - **Label-dependent cases:** r07 advice_given (low), r07 mother_general and r09
      mother_temperature (medium) are "not said" in the draft labels, but the app took them from
      real sentences. The author should decide. r08 activity (medium) did drop "और जोर से रोता है".
    - **Cleared quotes (6 across both runs):** none was a ँ/ं or nukta difference, so that folding
      would have changed nothing. In 2 the model rewrote Roman "hain" as Devanagari "हैं". In 4
      (all medium) it skipped words ("bhi", or a whole phrase), so the quote was not one run.
      `quote_diff` labels those 4 only "other".
    - Medium used more tokens and time and scored lower on this one run. One run per setting
      does not show that low is better in general.

## P3D A: danger-sign hints (28 Nov 2026)

184. **`danger_sign_hints`** in `rules/hbnc.yaml`: five signs from the MoHFW ASHA job aid for home
    visits, as given in the P3D task (read through a summary; the PDF was not read here). The
    whole list and every spoken form are TODO(verify). Some spoken forms come from the task; the
    rest were written by Claude. "बच्चा सुस्त है" was given under "weak cry or limp": a person
    should confirm that "sust" belongs there.
185. The prompt builder adds the section under the `baby_danger_signs` line only. The
    instruction text is in `services/extraction.py`; the signs come only from the rules. A missing
    list raises KeyError; a wrong shape or empty list raises ValueError.
186. The older `baby_danger_signs_hint` list in the rules is not used by any code. It names
    "convulsion", which is not in the new list. Left unchanged. TODO(verify) against the PDF.
187. **Not an independent test:** "saans tez chal rahi hai" and "doodh nahi pee raha" are in the
    prompt now and are also what eval recap r07 says. A pass on r07 shows the model uses the
    list. It does not show that it finds danger signs said in other words.

## P3D B: cut check by clause (28 Nov 2026)

188. **With a span**, the meaning-cut check looks only at the clause(s) of the labeled span that
    the value touches. Clauses are the app's own: sentence ends, commas and `clause_breaks`
    (`verifier._clause_ids` is imported as it is; the verifier is unchanged).
189. **Without a span** the whole labeled sentence is still checked, as before: the label then
    says the sentence is the fact.
190. **What the scorer no longer catches:** a real qualification in another clause of a field
    with a span, such as a span "doodh pee raha hai" in "doodh pee raha hai, par achhe se
    nahi". It would score "correct". The label's span must include the qualifying clause for
    the scorer to require it. Read the `correct` lines with this in mind.

## P3D C: second run (28 Nov 2026, low effort, 8 draft-labeled recaps, one run)

191. **Results:** `docs/eval_results.md` and `backend/eval/results/20261128-170934.json`. The report
    now holds this low run only. The first run, low and medium, is in
    `backend/eval/results/20261128-170008.json` and commit 61c25df.
    - **r07: breathing fast is still lost.** baby_danger_signs now holds "Baccha doodh nahi pee
      raha hai." only. "Saans tez chal rahi hai" is in no field. The field takes one quote; the
      label accepts any one of three spans, so the scorer says "correct" and silent missed is 0.
      The field is flagged (polarity_present_with_negation), but that flag does not say that
      another sign is absent from the box. Nothing was changed because of this.
    - See item 187: the r07 phrases are in the prompt, so this is not an independent test.
    - Verdict changes against the first low run: 7. One comes from the scorer fix (r09
      mother_bleeding, same reply). In the other 6 the model's reply differs; one run cannot
      separate the effect of the new prompt from run-to-run variation.
    - r08 activity became silent wrong: "और जोर से रोता है" was dropped with no flag.

## P3E A: danger-sign reminder on the Review screen (28 Nov 2026)

192. The `baby_danger_signs` card always shows one reminder line (`review.dangerNote`, Hindi and
    English) and the full recap, above its buttons. The recap box scrolls when long. The note
    changes no flag, answer or count.
193. **This card is never folded away.** A filled, unflagged answer (or an empty optional one)
    would otherwise sit in a closed group, with the note hidden. It is placed under "Look at
    these first" in every state. It stays grey or plain when it has no flag.
194. **Open gap:** yes/no cards have only the yes and no buttons (plus "not taken" when a required
    one is missing). If the reminder shows her a sign is missing, she has no way on this card to
    type or dictate it. Not changed in P3E.

## P3E B: "partial" for danger signs (28 Nov 2026)

195. **Rule:** when a `baby_danger_signs` label lists more than one span, "correct" needs the value
    to hold every span. Holding some, with nothing else wrong, is **partial**. Holding none is
    wrong, as before. Partial plus another error (answer, cut words) is wrong or silent wrong.
    Other fields with a span list still accept any one span.
196. Partial is not in "Fields correct", SILENT WRONG or "Wrong, but flagged", and its warnings are
    not false flags. So that it cannot hide an unflagged omission, the totals table also shows
    "... of those, with no flag", and the console lists every partial line.
197. A span list for this field now means "all of these were said". Do not use it for two
    wordings of one sign.
198. **Re-score without the API** (`eval/rescore.py`): results files do not hold the model's raw
    replies, so they are read from the local cache and run through the app again. It stops,
    writing nothing, if a reply is missing, the prompt or rules changed, or any answer or label
    differs from the saved run. Call counts and timings stay from the original run. The cache is
    git-ignored, so this works only on a machine that has it.
199. **Result:** r07 baby_danger_signs went from correct to partial (1 of 3 signs). Fields correct
    76/78 → 75/78; correct lines 76 → 75; false flags 3 → 2. Nothing else changed.

## P3F: the ASHA adds danger signs (28 Nov 2026). Closes the gap in item 194.

200. **Buttons:** the danger-sign card has yes, no, "add" and one "remove" per added sign. This
    is an agreed exception to the two-button rule.
201. **Answer reset:** adding or removing a sign takes the yes/no answer back. With a sign on the
    card only "yes" can be saved: "no", "not taken" and no answer are refused by the screen and
    the server. "Not taken" returns if all signs are removed from a missing required field; she
    may also tap yes or no.
202. **Text left in the box blocks Confirm**, so dictated words are not lost without notice. It
    does not reset the answer; only "add" and "remove" do.
203. **Text rules:** trimmed, runs of spaces and line breaks become one space, 1 to 120
    characters. Long text is refused with a message, never cut (the box has no `maxLength`).
    Not compared with the recap; no number read; repeats allowed. The server also caps a request
    at 50 signs and 500 add/remove events; the screen has no such cap.
204. **Removals:** the server cannot see a removal, so the confirm payload also has
    `sign_events` (add or remove, text, place, phone time). Replaying them must give
    `added_signs`, or the request is refused. One `danger_sign_added` or `danger_sign_removed`
    audit row each. `time` is the phone's clock and is not verified (`time_from`);
    `recorded_at` is the server's. Without a history, each sign gets one "added" row with the
    server time. As with fixes, nothing is recorded for a visit that is never confirmed, and
    changing the recap and checking again starts over, history included.
205. **Storage:** `VisitField.added_signs` (JSON list) and `VisitField.ai_sign_words`, on the
    danger-sign row. Older databases gain both columns at startup.
206. **Copy line**, one per field as before: `<label>: Hai (<AI words>); <sign> (ASHA ne joda)`.
    The mark is `output_words.added`; in the Hindi output it is "आशा ने जोड़ा". TODO(verify)
    with the other output words.
207. **Bug fixed:** a danger sign said with a "no" word ("doodh nahi pee raha") was treated as
    contradicting "yes", and the copy line showed only "Hai (aapne chuna)". The words are now
    kept when the AI's rebuilt answer was also "present". If the AI said "absent" and the ASHA
    answers "yes", the old rule still applies. Other fields are unchanged.
    **Risk:** if the AI wrongly marks a "no danger" sentence as "present" and she taps yes, that
    sentence is printed after "Hai". The card is flagged in that case.
208. **Cache:** the new output word changed the rules hash. The prompt is unchanged, but earlier
    cached replies no longer match, so a repeated recap calls the model again, and
    `eval/rescore.py` can no longer re-score the saved run from item 199.

## P8: demo login and baby registration (28 Nov 2026)

209. **Not collected, on purpose:** Aadhaar, ABHA or any ID number, phone number, bank details, caste and religion. Less sensitive data means less risk: what is never stored cannot leak or be misused, and the HBNC record and its visit dates need none of it. The register request refuses unknown fields. A mock-up shared with the task showed Aadhaar and ABHA lookup and a green theme; neither was taken.
210. **PIN hashing:** argon2id (`argon2-cffi`, added to requirements) with the library's defaults. An unknown user is checked against a dummy hash, so timing matches a wrong PIN.
211. **Tables:** `ashas` (id, name, village_or_ward, pin_hash, created_at, plus `is_demo`) and `revokedsession`. No username: login uses the ASHA id, which the screen gets from the demo list.
212. **Session:** `asha_id.expiry.random-id` signed with HMAC-SHA256 and `SESSION_SECRET`, 12 hours. Logout stores the random id as revoked, so a copied cookie stops working while the same account on another phone stays signed in.
213. **Cookie, not bearer token:** httpOnly, SameSite=Strict, Secure when the request arrived over HTTPS (also read from `X-Forwarded-Proto`, which can only make it stricter). SameSite=Strict is the protection against cross-site requests. A bearer token would also clash with the tunnel's password header. The dev UI and API must both use `localhost` (not one on `127.0.0.1`).
214. **`SESSION_SECRET`:** at least 32 characters, not the example value. The server does not start without it. A random one was added to the local `.env` and never printed.
215. **Public routes:** health, login, logout and demo-accounts. Every other route needs a session, including form and number reading. A test goes through the API's own route list.
216. **Demo list:** `GET /api/auth/demo-accounts` returns only seeded accounts marked `is_demo`, with the PINs from `app/demo.py` (**demo PINs, mock data only**: आशा देवी 1111, सुनीता 2222). Other accounts are never listed.
217. **Ownership:** another ASHA's baby or visit gets the same 404 body as a missing one. A visit must match both its own `asha_id` and its baby's. Rows with no owner are shown to nobody. There are no follow-up routes yet; follow-ups appear only inside an owned visit's output. There is no route that reads the audit log.
218. **Audit:** `auditlog` gained `asha_id` and `household_id`. Adding columns changes no row, and the append-only triggers are unchanged (tested). Rows written earlier have neither.
219. **Old databases:** columns are added at startup. `make seed` creates the demo ASHAs and gives unowned "Mock Mother 1-8" rows and their visits to them, odd to the first and even to the second, so each has a mix of due dates. Nothing else changes, so **no need to delete `asha.db` and the audit log is kept.** A fresh seed puts each ASHA's village on their babies; adopted rows keep their old village.
220. **Lockout:** each try is counted before its PIN is checked, so many sent at once cannot pass the limit. A correct PIN clears the count. A locked account refuses the right PIN too.
221. **422 replies** no longer include the values that were sent, so a PIN or recap is never echoed back.
222. **Mock mode** still needs the backend, which now needs a session. With `VITE_USE_MOCK=1` the app logs in to the first demo account by itself on first load (a real session; the backend has no bypass). After logout it shows the login screen.
223. **Session ends mid-work:** the app returns to login and keeps the draft in memory. The same ASHA returns to the same page. Another ASHA starts at Today and the draft is dropped. Logout drops it at once. A failed logout stays logged in and says so, because the page cannot remove an httpOnly cookie itself.
224. **Edits use POST** (`/edit`, `/correct`): the app still has no update or delete methods. Only baby_name, family_note and village can be edited; each change is audited with old and new values.
225. **Correction:** one per baby (birth date, delivery place or both), within 24 hours of registration. Refused once a visit is saved, because that record was made against these dates. A refused request does not use up the one correction. Seeded babies have no registration time and cannot be corrected.
226. **Age limits:** 60 days is `MAX_AGE_DAYS` in `services/registration.py`, TODO(verify). It is in code and not `hbnc.yaml` because any rules change also invalidates the LLM reply cache. "No visits" starts after the last day in the rules (42). It is fixed at registration (`hbnc_closed`): a baby added at 42 days or younger keeps the schedule. A closed baby has no visit dates, is not on Today and cannot have a visit confirmed.
227. **A baby added late** (for example at 10 days) shows the earlier visits as late, as the existing scheduling rule does.
228. **Names:** only outer spaces are removed. For duplicate checking only, names are compared without case, extra spaces or closing punctuation. An empty baby name is stored empty and shown as "<mother> का बच्चा".
229. **Boy or girl** need not be tapped; nothing is pre-selected, and untouched is saved as "not told".
230. **Number guard:** 9 or more digits in a text field are refused (a date has 8). Long text is refused with a reason, never cut: the boxes have no `maxLength`.
231. **Duplicate check and insert** run under a lock, so a double tap cannot create two. One server process is assumed.
232. **Screens:** `/baby/:id` is both the confirmation page and what "open it" shows. The name list comes first and the PIN pad appears after a name is tapped; the fourth digit logs in. The top bar replaces the lone language button and wraps on narrow phones. "नया बच्चा जोड़ो" is fixed to the bottom of Today. The register page has no automatic keyboard, so the phone does not cover the first field.

## P7 0a: twins

233. With "जुड़वाँ बच्चा" ticked, one other baby may share the mother and birth date. The screen and server then need "first or second". A third is refused as a duplicate. Without the tick the rule is as before. Different names are required only when both babies have one; an edit cannot make them equal.
234. If the first baby was added without the tick, adding the second as a twin gives the first the other number, with a `baby_marked_twin` audit row, so both can be told apart. A refused request changes nothing. There is no way yet to remove a twin number.
235. The twin number is part of the baby's shown name everywhere (list, recap, review, saved, copy page), so a visit is not recorded for the wrong twin.

## P7 0b: demo protection

236. **Daily cap:** `EXTRACT_DAILY_CAP` (default 40, 0 = none), counted per calendar day on the server's clock, in table `extractusage`, for all ASHAs together. The route wraps the LLM client, so only a call to the model counts; cached replies are free and still work at the cap. The prompt and extraction code are unchanged. A failed call counts, because it may have used provider quota. One count is one recap; the client's own retries are not counted separately. The command-line eval and try scripts are not capped.
237. At the cap the API answers 429 with `{"code": "daily_cap"}`. The recap page shows the Hindi message and "नमूना रिकैप खोलो". Filling the sample text alone would hit the cap again, so the button opens the **built-in canned result** on the review page, with no call. It is marked with the demo notice and, if saved, recorded with `ai_source: mock`. Her typed words come back if she goes back.
238. **Demo accounts** (`is_demo`) are locked for 1 minute after 5 wrong PINs; others, and unknown ids, for 10.

## P7 0c: records list every baby

239. `GET /api/households/records` returns all of the ASHA's babies. Status: **all_done** (every scheduled visit saved), else **over_42** (older than the last visit day, or registered too old), else **pending**. All done wins over age. A baby past 42 days that was not closed at registration keeps its next (late) visit, as Today does. Order: pending by due date, then over_42, then all done. Today's list is unchanged.

## P7 steps 1 and 2: tabs and records

240. Tabs show on `/`, `/records`, `/baby/:id` (Records marked) and `/report`, and nowhere else; the register page hides them too. The old `/week` placeholder is untouched and has no tab. Today's "add baby" button sits just above the tabs.
241. New route `GET /api/households/{id}/visits` (nothing existing listed them): visit id, day, saved date in the server's local time, and `reviews_resolved`. That counts fields flagged at confirm, or raising a new number warning; confirm refuses an unresolved flag. It is kept in a new column, `visitfield.needed_review`. Older visits show null, not a guess. The screen does not show the count.
242. `/baby/:id` is the P8 confirmation page right after adding a baby, and the profile at any other time (including "already added"). The profile lists saved visits, not the whole future schedule; its date is the day the visit was saved. "आज की विज़िट बोलो" shows only when the next visit is due or late. "पीछे" goes to Records.
243. The copy page opened from a profile goes back to that profile. Search runs on the phone over the shown name, given name and mother's name.

## P7 step 3: monthly counts

244. **TODO(verify): real monthly reporting formats have not been checked. These five counts are an example only**, and the screen and the copied text say "यह सरकारी रिपोर्ट नहीं है".
245. A visit belongs to the month it was **saved**, by the server's local date (there is no separate visit date). Only visits and babies both owned by the ASHA count.
246. **"Overdue now"** counts scheduled visits (not babies) that are late today, from `scheduling.py`, whichever month is shown; the label gives the date. It includes missed visits of babies who have since passed 42 days, and leaves out babies registered too old. So a month with no data has zeros in the other four counts, but this one still shows today's number (zero for an ASHA with nothing late).
247. "Danger sign recorded as है" counts saved visits where the danger-sign answer is `present`. "नहीं लिया" counts visits with at least one skipped field; only required fields can be skipped. Each visit counts once.
248. The screen works out "this month" and "last month" from the phone's date; without `month` the API uses the server's.

## P7 step 4: demo data

249. `make seed-demo` (`scripts/seed_demo.py`) is run only by hand; `seed`, startup and every other target leave it alone (tested). For each `is_demo` ASHA it registers two babies ("नमूना माँ 1/2", note "डेमो के लिए नकली डेटा") born last month, and saves their day 3, 7 and 14 visits that are due. The set includes a recorded danger sign and a missing temperature marked "नहीं लिया". Running it again adds no second baby or woman (changed in redesign B): it reuses the demo ones and only adds visits that have become due.
250. **Same save path, audit rules unchanged:** babies go through `registration.register`, visits through `check_confirmation` and `save_visit`. The script never writes the audit table. No model is called; the invented quotes are checked against the invented recap like any others.
251. **One addition to `save_visit`:** `visited_at` dates a mock visit in the past. It is refused unless `ai_source` is `mock`, no route passes it, and the audit rows keep the **real** time, adding `mock_visit_dated`. So the visit's date is made up and says so; the audit log's times are not. The audit table, its triggers and `services/audit.py` are unchanged.
252. New column `visit.is_mock`, set for every visit saved from a canned result (demo data and the sample recap). Older visits are empty.

## Redesign A: new look and demo names (28 Nov 2026)

253. **Palette changed by the author:** dark green `#174B35`, cream `#F6F1E5`, light green `#DCE8DC`, white cards. This replaces the earlier "no green" rule and blue primary. Terracotta stays for flags only (text `#8A3B0C`).
254. Lists lead with the **mother's name** and an initial in a circle. Seeded babies have no name. Invented names have **no surnames**, because many surnames show caste, which is not collected.
255. `make seed` renames earlier placeholder rows ("Mock Mother n", "नमूना माँ n") of demo ASHAs, with a `demo_renamed` audit row. A baby name someone typed is kept.

## Redesign B: one linked record per mother (28 Nov 2026)

256. **Tables:** `mother`, `pregnancy`, `careentry`, and `household.mother_id`. A woman has pregnancies and babies; `anc` and `pnc` entries are hers, `hbyc`, `weight` and `immunisation` entries are the baby's.
257. **Record only. No schedules.** The app works out no expected delivery date, ANC, PNC, HBYC or vaccine date, no late or due state for them, and no judgement on any weight. None of those schedules has been checked. Each value is what the ASHA enters. TODO(verify) the entry limits (`services/mothers.py`: expected date from 60 days back to 300 ahead, entries up to 300 days old, weight above 0 and up to 100 kg). They only catch typing mistakes.
258. **Never merged by guess.** A baby or pregnancy for a name already on the list gets a 409 `mother_exists` with each woman's village, baby count and pregnancy state. The ASHA picks one (`mother_id`) or says it is another woman (`new_mother`). Twins share one mother. With `mother_id` the profile's spelling of the name is used.
259. Adding a baby to a pregnant woman records the delivery (date and place from the baby) if the birth date is on or after the day the pregnancy was added. An older baby leaves the pregnancy open. Delivery can also be recorded alone.
260. ANC needs an open pregnancy; PNC needs a delivery or a baby. An identical entry (same kind, date, value and note) is refused, which covers double taps. Entries cannot be edited or deleted. Every write is audited with the ASHA and the mother's id.
261. **Babies saved earlier** get profiles at startup and in `make seed`: only twins (same name and birth date) share one. Two same-named babies with different birth dates get two profiles even if she is one woman; there is no merge screen.
262. `make seed-demo` also adds two invented pregnant women per demo ASHA with two ANC notes each, and a vaccine and weight notes for one demo baby, through the same checked functions.
263. **Test isolation bug fixed:** the extraction API tests used the real database, so test runs added to the real daily LLM counter. Every test now gets a throwaway database.

## Redesign C: screens (28 Nov 2026)

264. **Home:** today's date, two record books (Mothers, Babies) with real counts (a dash if not loaded, never 0), two add buttons, then visits due today or late; later visits are folded. This replaces the fixed bottom "add baby" button.
265. **Records:** Mothers (first) or Babies, kept in the address (`?show=`). Search and the add button follow the list shown.
266. **Mother's profile:** Overview (expected date as entered, delivery, ANC or PNC notes, her babies), Visits (ANC, PNC and her babies' HBNC visits, newest first), Pregnancy (each pregnancy in date order; an expected date stays last).
267. **Baby's profile:** Overview (with a link to the mother), HBNC and HBYC, Weight and vaccines. Weights are listed as written: **no growth chart, percentile or "low/normal"**, which would be a judgement.
268. Notes are written on the profile itself (no modal). The date starts empty; "आज की तारीख" fills it with one tap.
269. A name that is already on the list is asked about on the register pages. From a mother's profile the baby is linked to her and her name cannot be changed there.
270. Screen tests now block the network. Some had been reaching a running backend.
271. On phones narrower than 360px, decorative icons are hidden.

## SwarSakhi: logo, home page and saved records (28 Nov 2026)

272. **Name and logo:** the app is **SwarSakhi**, with the logo and tagline the author supplied. `frontend/public/logo.png` is that image with its outer cream made transparent; `logo-mark.png` and the icons are its artwork without the words. The repo folder keeps its old name. Older text in these docs says "ASHA Voice".
273. **Home** has three headed parts in a fixed order: saved records, add new, today's visits (three shown, then "see more"; later ones folded). The first tab is now "होम".
274. **Saved means findable.** Every profile has a "सेव की गई जानकारी" list with each saved value, empty ones marked "नहीं लिखा". A mother's ANC and PNC notes are on her first screen. Records lists newest first. After each save a "सेव हो गया" box appears, naming where to find it.
275. **A saved visit has its own page** (`/record/visit/:id`): every recorded answer, which ones the ASHA wrote or changed, the signs added, and the whole recap. The copy page opens from there. `SavedField` gained `label_hi`.
276. Reloading a page's data keeps it on screen, so the "saved" box and the open part do not flash away. Loading a different record still clears the old one.

## Simpler layout, built around the ASHA's day (28 Nov 2026)

Replaces items 232, 240, 242, 264-268 and 273 where they differ.

277. **Home is the only menu:** four large choices (आज की विज़िट with a count, रिकॉर्ड, रिपोर्ट, नया जोड़ो). The bottom tab bar is removed. Every other page has one "पीछे".
278. **One place for each action.** A visit is spoken only from आज की विज़िट. A woman or baby is added only from नया जोड़ो (the same-name question still links them). Removed: "speak this visit" on profiles and after adding a baby, "add this mother's baby", "new pregnancy", and add buttons on Records.
279. **आज की विज़िट lists only visits due today or late.** Later visits are no longer listed anywhere to start, so a visit made early cannot be recorded until its day.
280. **The steps** बोलो, जाँचो, सेव are shown on top of the three visit screens.
281. **Checking is one card at a time.** Each card that needs the ASHA fills the screen; answering moves on. When none is left, one list shows every value with the words behind it; a row opens its card; things not said are folded. Save exists only on this list. **The danger-sign card is always one of the cards**, flagged or not, with "आगे बढ़ो", so nothing can be saved without passing the reminder and recap. The checks and the confirm request are unchanged.
282. An empty doubt offers "खाली रहने दो", not "सही है". A card shows the full sentence or the quote, not both. An unanswered yes/no says "जवाब बाकी".
283. **Profiles are one page** (no inner tabs), with one "बात लिखो" button that asks which kind only when there is more than one.
284. **Reports** lists the month's saved visits first, each opening the saved visit with "सब कॉपी करो" (new route `GET /api/reports/visits`), then the monthly counts. The separate copy page and its follow-up list are removed; the saved visit page copies everything or part by part. The unused week page is removed.
285. **Forms** show only what is needed (mother's name, birth date, place; or woman's name and expected date). The rest is under "और जानकारी", which opens itself if something in it needs attention.

## One visit, five records (29 Nov 2026)

Replaces the "Saved" page, and item 281 where it mentions what follows Save.

286. **Five views of one saved visit, not five records in the database.** `GET /api/visits/{id}/records` builds all five on each read and writes nothing. One saved visit stays the only thing to correct and audit; stored copies could drift from it or from each other, and a second history table would be one more place to be wrong. No AI: the ASHA confirmed the visit, so no new wording should appear after it.
287. **The diary line is a draft** because no ASHA diary format has been checked. The line is our own template. "Draft" and "फॉर्मेट जाँचा नहीं" stay until the real format is verified.
288. **The form order comes only from `docs/formats/annexure9.md`,** read on each request. Missing or unreadable: the endpoint answers 503, with no fallback to the order in `hbnc.yaml`. The file says "NOT CHECKED", so the card says so; the note goes when the file's "Checked by" line names a person.
289. **One danger answer never fills one sign's line.** Rows 17-19, 21 and 22 always say "(हाथ से भरो)". The saved overall answer is shown once below the form lines. Writing it beside "Chest indrawing" would state something the ASHA never said.
290. **Rows the file calls approximate (2, 10, 23)** show the app's field name before the words, and the note lists the ones that hold a value. Row 10 is the weakest: the general condition of the mother is not an answer about nipples or breasts.
291. **Weight on days 1 and 3,** which the file says the form does not ask: the row says "(इस दिन फॉर्म में नहीं)" and a saved weight is shown below the form lines. The app's own required-field rules are unchanged.
292. **Follow-ups:** the app itself stores only next-visit rows, which are the date already shown, so the card says "ऐप में कोई और काम दर्ज नहीं" instead of "कोई बाकी काम नहीं": a referral the ASHA spoke of is not a stored follow-up. Other open rows are listed if their date is on or after the day this visit was saved (they do not record which visit made them).
293. **Month:** `monthly_summary` gained `exclude_visit_id`; "before" and "after" are the same service with and without this visit. Four counts are shown. "Late now" is left out, as it depends on today, not on this visit. Only the visit count is sure to rise by one. The counts include later visits of the same month.
294. **Screen:** `/visit/:id/records` replaces the Saved page; `/saved/:id` redirects. Cards start closed. "पूरी कॉपी (क्रम बिना जाँचा)" on the first card opens the existing copy page, whose order is from `hbnc.yaml` and is also unchecked. In an open card, lines to fill by hand are grey; the text is unchanged.
295. **Two buttons:** "अगला घर: <mother>" opens the next house due or late, and "आज पर वापस" opens the list. ("अगली विज़िट" is already a card's name, and both buttons opening the list would be one too many.) With no house waiting, only the second shows. This is a second way to start a speaking screen, beside the Today list.
296. **Mock mode** reads the records from the backend like the real app, so they always match the saved visit. There are no canned records.

## One language, tables and the form PDF (29 Nov 2026)

Replaces items 290, 291, 294 and 296 where they differ.

297. **Form file:** rows 2, 10 and 23 have no app field (a count, nipples and pus are different questions from what we store). Row 7 shows 37.8°C, as printed; the old typo note is gone. A Hindi item column was added (our translation, TODO(verify)), and an "Open check" line about Annexure 9 and 10.
298. **One language per reply.** `?lang=hi|en` renders titles, labels, notes, answers, dates ("29 नवंबर 2026" / "29 Nov 2026"), units (किग्रा / kg, °F) and form items. Her words are never translated; they are in “ ” under "आपके शब्द" / "In your words", so tests can tell them apart. People's names stay as typed. Tests scan both languages on the server's text and on the whole screen, using replies generated by the server.
299. **Copy text is made from the lines the card shows** (`copy_text`), so they cannot drift. The one difference: rows to fill by hand are folded on screen under "इन्हें हाथ से भरो: N बातें", and written out in the copied text.
300. **Cards are "label | value" lists,** not HTML tables (the design rule is no tables). The monthly card has two named columns. The form card is open after Save.
301. **Late means due today or earlier,** as asked. This differs from the Today page, which calls a visit due today "आज".
302. **Why a next visit can be today's date:** visit days count from birth. A seeded baby born 18 Oct was 42 days old on 29 Nov; saving the day-28 visit that day (14 days late) made day 42, due 29 Nov, the next one. Scheduling was not changed. TODO(verify) `day_offset` and whether a missed visit should still be recordable.
303. **Fields without a form row** (cord, mother's bleeding and condition, since 297, and readings on a day the form does not ask) are listed below the form on the card and in the PDF's second table, so nothing saved disappears.
304. **PDF with WeasyPrint** and bundled Noto fonts: Pango and HarfBuzz shape Devanagari. reportlab was ruled out because it does not. It is imported only when a PDF is made. The font libraries' progress logs are turned off, since they list the letter shapes of saved words.
305. **A PDF square is filled only by that row's own saved value:** number, that row's yes/no, or "note N". Danger rows stay empty. "Not taken" leaves the square empty and is listed in the second table.
306. **No "Action by the ASHA" column** (row 24): beside values it would read as the app's advice. Her referral words go in the second table.
307. **The second table holds more than the request listed** (danger, activity, advice, follow-ups): also referral words and every other saved field with no square, so the PDF does not silently drop saved information.
308. **Dockerfile added** (there was none): backend only. It copies named folders so `.env` and databases cannot enter the image. It was built, and made a Hindi PDF inside the container.

## Tunnel without a password

309. **No ngrok password** (changes item 98), at the owner's request. `make tunnel` is now a plain public link, and `tunnel_policy.py` is removed. What is left: the PIN login (the demo PINs are shown on the login screen), the wrong-PIN limit and the daily cap on LLM calls. So run the tunnel only with invented data, and stop it after use.

## P13: result page, form questions, Today, names

310. **Form file columns:** Key, Answer type, Demo. A row mapped to an extracted field must have type "-" (the reader refuses the file otherwise), except the danger rows (one saved answer covers no single row) and the action row.
311. **Names:** `name_hi`/`name_en` and `village_hi`/`village_en`, nullable. Replies keep the stored fields and add display fields, so forms and duplicate checks still see what was typed. A mother's pair lives on her profile; a baby row's `name_hi`/`name_en` is the baby's name. The "other script" box takes the other place from the typed name's script. Nothing is transliterated.
312. **Dates are India's** (`APP_TIMEZONE`), for "today", saved dates and the month.
313. **Date fault found:** "day 28 saved today, next visit day 42 today". Scheduling was right: days count from birth. The test baby was 42 days old with nothing saved, so day 28 was two weeks late. It came from the old seed (fixed ages, no earlier visits, drifting each day). The fix is the new seed; scheduling is unchanged.
314. **Seed:** six babies for each demo ASHA with earlier mock visits saved on their due days through the normal checks. It only creates babies in an empty database; it never rewrites an existing one.
315. **Today buckets:** late, due, done today, coming (7 days), one per baby, waiting work first. Only late and due cards start a visit: the request asked for "start visit" on each card, but a done or future visit must not be started early (still an open decision), so those two open the record and the baby.
316. **Result page** replaces the five cards. The form card is gone: the PDF is the form. Card 1 shows the six main fields even when empty, plus others up to 8, and counts what did not fit. A number's quote is hidden once she typed a different number.
317. **Her answers** are stored in `Visit.form_answers`, never in `VisitField`; one answer per request; "not asked" deletes; each change is audited. Text answers refuse long numbers, like other text boxes.
318. **Question limit:** the short list is the first N rows (demo first), answered or not, so no new question moves up. When it is done and rows remain, the card says how many more, not "all filled".
319. **"Nothing preselected"** also for earlier answers: they are written above the buttons. The note box alone starts with the saved note, so adding to it cannot wipe it.
320. **PDF:** her answers fill their own row and day. Who gave an answer is said only in the Notes table's last column; yes/no and number squares are unmarked. Her typed action goes to Notes, as the Action column is still not printed. English "does not apply" prints as "NA".
321. **Cleanup** (`cleanup.py`) is fixed rules at print time. A hyphen counts as a list mark only before a space, so "-5" stays. A run of closing punctuation keeps its first mark, so "..." prints as ".".
322. **Docker:** `docker compose up --build` serves the app on port 3000: nginx serves the built app and proxies `/api` to the API, so there is one address and the login cookie needs no setup. The app code did not need to serve files itself.
323. **Start without `.env`:** the Docker start script makes a random session secret on first start when none (or the example placeholder) is set, keeps it in the data volume, and seeds the demo. The app's own refusal of a weak secret is unchanged.
324. **No AI key:** extraction replies 503 `key_not_set`, not counted against the daily limit, and the recap page says so and offers the sample.
325. **Laptop layout:** judges run the app on laptops, so from 1024px the home, login, Today, records, report, result, recap, baby and mother pages use columns; one-task pages stay narrow. Same colours, words and order. Every added style is `lg:` only; screenshots of 17 screens at 320, 360, 390 and 768px were pixel-identical before and after.
326. **One-container hosting:** Render builds only the last Docker stage, so the API image also holds the built app and serves it (`app/web.py`), and seeds the demo by default. Compose still serves the app with nginx.
