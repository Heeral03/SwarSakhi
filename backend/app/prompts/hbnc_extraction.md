# HBNC extraction prompt (placeholder)

Status: placeholder. The real prompt is written in the build phase.

## Rule

Copy a quote from the recap for every value. If the recap does not say it, return null.

## Notes for the build phase

- Input: the ASHA's dictated recap (Hinglish, from Wispr Flow) and the HBNC visit day.
- Output: JSON that matches `HBNCExtraction` in `backend/app/schemas.py`.
- Never infer, diagnose or give medical advice. Record only what she said.
- Never fill a field she did not mention.
