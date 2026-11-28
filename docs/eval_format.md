# Eval label format

Labels live in `backend/data/eval_recaps.json`: a JSON list, one object per dictated recap.
A person writes them by hand. Use invented content only: the file is committed to git.

> Draft labels r01-r09 written by Claude; to be reviewed by the author before the numbers are used.

## Steps (run from `backend/`)

1. `.venv/bin/python -m eval.new_recap recap.txt --visit-day 3` (or paste the text, then Ctrl+D).
   It prints the sentences as the app splits them and adds an unfilled entry. No AI is called.
2. Fill `expected` and `expected_gaps`.
3. `.venv/bin/python -m eval.labels` checks every entry and lists all problems.

## One entry

```json
{
  "id": "r01",
  "setting": "hinglish",
  "visit_day": 3,
  "text": "Naal sookhi hai. Vajan 2.8 nahi 3.2 kilo hai. Maa ko zyada bleeding nahi hai.",
  "expected": {
    "cord": {"sentence": "Naal sookhi hai."},
    "baby_weight": {"sentence": "Vajan 2.8 nahi 3.2 kilo hai.", "number": "3.2"},
    "mother_bleeding": {"sentence": "Maa ko zyada bleeding nahi hai.", "polarity": "absent"}
  },
  "expected_gaps": ["feeding", "baby_temperature", "baby_danger_signs"]
}
```

| Key | Meaning |
|---|---|
| `id` | Unique id |
| `setting` | `hinglish` or `hindi` |
| `visit_day` | HBNC visit day |
| `text` | The recap exactly as Wispr Flow typed it. Do not correct it |
| `expected` | Only the fields that **were said**. A field that was not said must not appear |
| `expected.<field>.sentence` | The exact sentence from `text` that holds the fact |
| `expected.<field>.span` | Optional. The exact words for this one fact: a string, or a list where any one counts. Must be in `text` (any sentence). Text field: the app's value must hold the whole span; this replaces the sentence-overlap rule. Number field: the number rule is unchanged, and a span only adds an allowed place |
| `expected.<field>.number` | Number fields. The number that counts (after a correction, the corrected one). Leave it out if no number can be read, for example if she said only "bukhar nahi" |
| `expected.<field>.polarity` | `present` or `absent`. **Required** for yes/no fields, not allowed elsewhere |
| `expected_gaps` | Required fields for this day that were **not** said |
| `labeled` | Optional. `false` means the answers are not written yet: the entry is skipped, with a note. After filling it, set `true` (or remove the key) |

## Run the eval (from `backend/`)

`.venv/bin/python -m eval.run_eval --compare` runs low and medium effort. Options: `--effort`,
`--ids r01,r03`, `--no-cache`, `--sleep N` (default 20 s after an uncached call). It prints the
token estimate first and stops above 120,000. It writes `docs/eval_results.md` and
`eval/results/<time>.json`. Exit code 1 means invented values were found; 2 means it did not
fully run.

## Checks

- Each `sentence` must be found in `text` (same word matching as the app).
- Field ids must exist in the rules.
- If the sentence has digits, `number` must be one of them.
- Every required field for the visit day is in exactly one of `expected` and `expected_gaps`.
- Unknown keys are errors, so a typing mistake cannot silently drop an answer.

## Old format

`python -m eval.convert_labels old.json new.json` converts entries with `fields_mentioned`,
`numbers` and `expected_gaps`. It cannot invent `sentence` or `polarity`: add them yourself.
