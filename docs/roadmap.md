# Roadmap: ideas, not features

**Nothing on this page is built, tested or evaluated.** The only thing built is the newborn home
visit (HBNC) record, as a prototype with mock data. Our evaluation numbers cover **only that
visit**, on a few invented recaps from one speaker, scored against draft labels. They say nothing
about any idea below. Nothing here is connected to any government system.

## The engine

1. **Speak.** Wispr Flow types what is said into a text box. The app records no audio.
2. **Pick the exact words.** The AI only points to words that are in the text. It writes nothing.
3. **Check in code.** Words that are not in the text are cleared. Doubts and gaps are flagged.
4. **The ASHA confirms.** Every flag is dealt with before saving. Each change is logged.
5. **Copy blocks.** The ASHA copies the text into whatever they already use.

The same steps could serve other registers. It is not a settings change. Each one needs its own
field list, checks, screens, word lists and its own evaluation. Today's checks were written for
the HBNC visit.

For every idea below: **the real register formats have not been checked (TODO(verify)).** The
fields are our guesses.

## 1. Medicine stock by voice

- **Fields:** item name; quantity; unit (tablets, strips, bottles); received, given out or left;
  date, only if said.
- **Checks:** the item and quantity are the speaker's exact words; code reads the number from
  those words; flag a missing unit, two numbers for one item, an item said twice, or an item not on
  an agreed list. No totals are filled in unless a person confirms them.
- **Not built:** several items in one recap (today each field takes one quote), the item list,
  matching spellings of medicine names, numbers said as words ("dhai", "बीस"), running stock,
  reorder or expiry alerts.

## 2. Meeting minutes (for example a village health meeting)

- **Fields:** date and place; who attended; topics; action items, each with who and by when.
- **Checks:** every name, action and date is quoted from the text; flag an action with no person or
  no date. The app does not summarize or decide what was agreed.
- **Not built:** any list of any length, telling speakers apart, matching names. Attendance is
  personal data, so consent and data protection come first.

## 3. Other visit types (for example pregnancy or child follow-up visits)

- **Fields:** whatever that visit's official form asks for, taken from the form itself.
- **Checks:** the same quote, yes/no and number checks; required fields and visit dates from that
  programme's rules, worked out by code.
- **Not built:** their fields, schedules, required fields, danger-sign lists (these need a checked
  official source and a health professional's review), copy blocks, and their evaluation.

## Smaller idea

- **Add a new baby by voice.** Today the new-baby page has ordinary text boxes that dictation can
  fill one at a time. Filling the whole form from one recap is not built.

## Not built around the visit records

Neither format has **been verified**.

- **ASHA diary format:** the diary card is one draft line from our own template. The real diary or
  register layout has not been seen or checked.
- **Supervisor review:** there is no supervisor login, review, approval or sharing of records.
- **Automatic transliteration** of names into the other script.
- **PDF of the other records:** only the home visit form has a PDF, and its layout is not verified.
  The diary, history, next visit and monthly cards are only copied as text.

## Before any of this

Test with real ASHAs, have Hindi checked, check each format against its official source, and for
real patient data add real sign-in, encryption, consent and a data protection review (see
[known limits](known_limits.md)).
