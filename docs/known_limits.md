# Known limits

- The danger-sign field holds one quote. If the recap mentions several signs in different places, the AI may keep only one. The Review screen shows the full recap and a reminder so the ASHA can check. This is a known limit, not solved.
  - The ASHA can now add signs the AI missed, by typing or dictating them on the danger-sign card. This works only if the ASHA notices that one is missing. The AI still keeps one quote.
  - Added signs are saved and copied as written, marked as added by the ASHA. The app does not check them against the recap or against any list of signs.
  - Added signs that are not yet confirmed are lost on reload, or if the recap is changed and checked again.

## Login (demo only)

- The login is for the demo. It uses a 4-digit PIN. **It is not a security design for real patient data.** Real use needs real identity (for example phone OTP), encryption at rest, a consent flow and a data protection review. Nothing here is certified or connected to any government system.
- The two demo PINs are in the code and shown on the login screen. Anyone who can open the app can log in, read the demo babies and use the LLM quota. When using `make tunnel`, the tunnel's own password is what keeps strangers out.
- Wrong-PIN limit: 5 tries in 10 minutes, then locked: 1 minute for the demo accounts, 10 for others. It is kept in memory, so a restart clears it, and it works for one server process only. Anyone can lock a demo account for a minute at a time by typing wrong PINs.
- Real LLM calls are capped per day for the whole app (`EXTRACT_DAILY_CAP`, default 40). Anyone logged in can use up the day's calls. A saved sample recap takes that visit day for that baby, like any other saved visit.
- A session lasts 12 hours. "Log out" ends it on that phone only. There is no way to change a PIN or end all of a person's sessions.
- The database is not encrypted. Names, villages, notes and recaps are stored as plain text.
- Each ASHA sees only their own babies. There is no supervisor view and no way to move a baby to another ASHA.

## Adding a baby

- Two babies with the same mother and birth date can be added only as twins (tick "Twin"). Triplets cannot. A twin number cannot be changed or removed.
- Duplicates are found by the spelling of the mother's name. A different spelling or script is added as a new baby.
- Birth date and delivery place can be corrected once within 24 hours, and not after a visit is saved. Name, note and village can be edited. **The server does both, but there is no screen for either yet.**
- The mother's name, baby's sex and the record itself cannot be changed or deleted.
- Text boxes refuse 9 or more digits in a row (spaces and punctuation allowed between). This catches a phone or ID number typed by mistake. It does not catch numbers written in words, or anything else private, such as caste or religion.
- Dictation can add a full stop to a name. The app keeps names exactly as typed.
- A baby older than 42 days when added, or with every visit saved, is not listed on Today. Until a records page exists, it can be opened only through its link or the "already added" message.
- A half-filled form is lost on reload.

## Monthly counts

- **TODO(verify):** the real monthly reporting formats have not been checked. The counts are an example only, not a government report.
- A visit is counted in the month it was saved, even if the home was visited earlier.
- "Late now" keeps counting missed visits after a baby passes 42 days.
- Counts include saved sample recaps and demo data. The screen does not separate them.

## Mothers' profiles and notes

- **These are notes, not a care schedule.** The app works out no expected delivery date and no ANC, PNC, HBYC or vaccine due date, shows no reminders for them, and makes no judgement about weight or health. TODO(verify) the official schedules and registers before building any of that.
- The notes are free text and a date. They do not match any official ANC, PNC, HBYC or immunisation record form. Monthly counts do not include them.
- A saved note cannot be edited or deleted, and a pregnancy cannot be closed except by recording a delivery. There is no way to record a pregnancy that ended any other way. **Do not use this with real women until that is designed with health workers.**
- Two profiles for one woman cannot be merged. This can happen for babies added before mothers had profiles.
- A half-filled pregnancy form or note is lost on reload or when the language is switched.
- Voice recap extraction covers only the HBNC visit. ANC, PNC and HBYC notes are saved exactly as typed, with no AI.

## One visit, five records

- **No format here is verified.** `docs/formats/annexure9.md` is a typed copy not yet compared with the source, and the diary line is our own template. TODO(verify) both.
- Most form lines must be filled by hand: the app holds 12 fields, and its single danger answer fills no single sign's line.
- Row 10 (cracked nipples or painful breast) is filled from the app's "mother's general condition", as the format file maps it. **That text may not answer the form's question.** Rows 2 and 23 are also approximate.
- The form lines are in English and long: about six screens on a small phone.
- The first card's full copy page uses a different, also unchecked, order (`hbnc.yaml`).
- The next visit and the monthly counts show today's position. Open an old visit and they can differ from what was shown just after saving.

## The simpler layout

- **A visit made before its day cannot be recorded yet.** Today's visits shows only visits due today or late.
- The layout has been checked only by automated tests and screenshots. **No ASHA has used it.**
- On a small phone, the danger-sign card needs scrolling: the full recap stays above the yes and no buttons.

