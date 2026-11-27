# ASHA Voice: product

Hackathon: "India Runs on Voice" (Wispr Flow + Scalar). Theme: Healthcare access.
Submission: Monday 30 Nov 2026. Feature freeze: Sunday 29 Nov 2026, 6 PM.

## Who it is for

ASHA workers in India. After a home visit, an ASHA speaks a 30 to 60 second recap in Hinglish
using Wispr Flow, a dictation app that types into any text box. ASHA Voice never records audio
and never calls a speech API. It has one large text box that Wispr fills.

## Problem

ASHAs write visit data on paper and then enter it again in a government app. During a newborn
visit they must examine the baby and record at the same time, so assessment steps get skipped.

## Version 1 scope

HBNC only (Home Based Newborn Care). Visit days:
- institutional delivery: 3, 7, 14, 21, 28, 42
- home delivery: day 1 added to the list above

## The flow (7 steps)

1. She picks a mother and baby. The app shows which visit is due. Next visit date is computed by
   plain code from the birth date. The AI never decides dates.
2. She dictates a recap into one big text box.
3. One LLM call fills a fixed form. Every field has a `value` and a `quote` copied from her words.
4. A code verifier checks that each quote is in her text. If not, the field is cleared.
   Nothing is invented.
5. Gap rules flag required fields that are missing. The app only FLAGS. It never fills a missing field.
6. She fixes each flag by voice in a small box under that flag, then confirms.
7. The app shows copy blocks in the same order as the government form, plus a follow-up list
   (next visit date, referral noted only if she said so). She pastes the blocks into the government app.

## Safety rules

- No medical advice, no diagnosis, no risk score, no inference. Record and flag only.
- Never fill a field the ASHA did not say.
- The ASHA confirms before anything is saved.
- Keep an audit log: raw text, every edit, every flag.
- Mock data only. No real patient data anywhere.
- No claim of integration with any government system. The app produces copy-paste blocks.
