# Known limits

- The danger-sign field holds one quote. If the recap mentions several signs in different places, the AI may keep only one. The Review screen shows the full recap and a reminder so the ASHA can check. This is a known limit, not solved.
  - The ASHA can now add signs the AI missed, by typing or dictating them on the danger-sign card. This works only if the ASHA notices that one is missing. The AI still keeps one quote.
  - Added signs are saved and copied as written, marked as added by the ASHA. The app does not check them against the recap or against any list of signs.
  - Added signs that are not yet confirmed are lost on reload, or if the recap is changed and checked again.

## Login (demo only)

- The login is for the demo. It uses a 4-digit PIN. **It is not a security design for real patient data.** Real use needs real identity (for example phone OTP), encryption at rest, a consent flow and a data protection review. Nothing here is certified or connected to any government system.
- The two demo PINs are in the code and shown on the login screen. Anyone who can open the app can log in, read the demo babies and use the LLM quota. `make tunnel` has no password, so while it runs this means anyone who has the link. They can also add and change records in the database the backend is using, and download the form PDF.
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

## The result page and the form questions

- **The form match is not checked.** `docs/formats/annexure9.md` is a typed copy that has not been
  compared with the source: items, order, wording, visit columns, weight days, which rows can be
  answered and how. **The page images supplied were from the high-risk baby form (Annexure 10, 13
  visits); the normal baby form (Annexure 9) must be compared** before "Checked by" is filled.
- The Hindi form items, which are also the questions, are the team's own translation.
- **Answers she enters are not AI-extracted and not evaluated.** The app cannot tell whether an
  answer is right. It does not ask whether a row applies on this visit day.
- The 5 demo questions were picked for the demo, not by importance. Most rows, including most
  danger-sign rows, are only under "show all questions".
- A "yes" on a danger-sign row gives no advice and starts no follow-up. The only line the app adds
  is the check against a saved "no". With the saved answer "yes" or "not taken" there is no line.
- Answers can be changed at any time, with no time limit. Each change is in the audit log.
- Switching the language in the middle of the questions starts again from the first one left.
- The number ranges that flag a typing mistake were chosen by the team. TODO(verify).
- The file says weight is asked from day 7, but the app's rules require it on day 3 too. One of
  them is wrong. TODO(verify).
- Rows 21 and 22 are marked approximate in the file.
- Card 1 shows at most 8 rows. Further saved fields are in the baby's history record.
- The ASHA diary line is our own template. **The diary format has not been checked.**
- The next visit and the monthly counts show today's position. Open an old visit and they can
  differ from what was shown just after saving.

## Today and names

- A missed visit stays "late" until it is saved, even after the baby passes day 42. TODO(verify)
  what should happen then.
- Visit dates are counted from the birth date, not from the last visit. If late visits are saved
  one after another, the next one can already be due or past. TODO(verify) the rule.
- There is no automatic transliteration. A name typed in one script is shown in that script in both
  languages. The other spelling cannot be added or changed after saving.
- Text the ASHA wrote or said (notes, answers, recaps) is never translated.
- Changing a baby's name or village drops its second spelling.
- Seeded babies get older each day. After the seeding day, Today no longer shows the planned mix
  (see "Demo data for today" in the README).

## The form PDF

- **The layout has not been matched to the printed form.** It is not a government form, and no health worker or supervisor has said it is acceptable.
- **It has no "Action by the ASHA" column.** Printed beside a value, it would read as advice from the app. Her typed action and referral words are in the tables below the grid.
- In the grid, a Yes or No she tapped looks the same as one from the recap would. Only the Notes table says who gave an answer.
- The signature lines and the "Supervisor check" column are blank; there is no supervisor feature.
- Hindi is drawn correctly, but **copying or searching text inside the Hindi PDF can garble vowel signs**. This is how Devanagari is stored in PDFs here.
- A long record takes two or more pages. The grid was checked to fit on the first page with every answer filled on all seven days and short sample text.
- The PDF holds names and health notes. Once downloaded it is an ordinary, unprotected file on the phone: the app cannot delete it or control who it is sent to.
- Download was tested in desktop Chrome at phone width, **not on a real phone**.
- It needs the Pango system libraries. Without them the download fails with an error line.

## The simpler layout

- **A visit made before its day cannot be recorded yet.** Today's visits shows only visits due today or late.
- The layout has been checked only by automated tests and screenshots. **No ASHA has used it.** The 320 px check is a separate Chrome script, not part of the test suite.
- On a small phone, the danger-sign card needs scrolling: the full recap stays above the yes and no buttons.

