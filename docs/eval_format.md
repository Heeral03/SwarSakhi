# Eval format

Eval cases live in `backend/data/mock_recaps.json` as a JSON array. Each case is one recap
with the expected extraction and expected gaps.

## One case

```json
{
  "id": "hbnc-d3-001",
  "visit_day": 3,
  "text": "Bachcha aaj theek hai, doodh peeta hai. Naal sookhi hai. Bukhar nahi hai.",
  "expected": {
    "baby_weight": null,
    "baby_temperature": null,
    "feeding": "doodh peeta hai",
    "cord": "naal sookhi hai",
    "baby_danger_signs": null,
    "mother_bleeding": null
  },
  "expected_gaps": ["baby_temperature", "baby_danger_signs", "mother_bleeding", "baby_weight"]
}
```

## Fields

| Key | Type | Meaning |
|---|---|---|
| `id` | string | Unique case id |
| `visit_day` | int | HBNC visit day (1, 3, 7, ...) |
| `text` | string | The recap exactly as dictated (Hinglish, Wispr output) |
| `expected` | object | Each field key from `HBNCExtraction` mapped to the expected value, or `null` when the recap does not say it |
| `expected_gaps` | list of strings | Field keys the gap rules should flag for this visit day (either gap kind) |

## Rules for writing cases

- Use fictional content only. No real patient data.
- Expected values must appear in `text` (verifier rule). Do not expect a value the text does not contain.
- Every key in `expected` is one of the 15 keys in `HBNCExtraction`.
- Add a case with a missing required field so the gap rule is tested.
