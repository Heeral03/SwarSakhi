"""The home visit form as a PDF, laid out like the handbook's table. Plain code, no AI, reads only.

A day column is filled only from a saved visit of this baby on that day. A cell holds a number
with its unit, the yes or no that was saved or that she entered for that very row, or a mark
pointing to words below the table. Everything else is left empty, to be filled by hand: a
sentence is never turned into yes or no, and the app's one danger-sign answer fills no single
sign. Text is only tidied (cleanup.py), never rewritten. Who gave an answer is said in the
Notes table; the squares stay clean.

The form's "Action by the ASHA" column is not printed: beside a value it would read as advice
from the app. What she said about a referral is kept in the second table.
"""

import logging
from dataclasses import dataclass, field
from datetime import tzinfo
from html import escape
from pathlib import Path

from sqlmodel import Session, select

from app.models import Asha, FollowUp, Household, Visit
from app.services.annexure import EXTRA_NOTE, FormRow, load_form
from app.services.cleanup import clean_text
from app.services.extraction import DANGER_SIGN_FIELD
from app.services.form_answers import answers_of
from app.services.names import household_names, person
from app.services.record_words import Lang, Saved, Value, answer_words, baby_name, long_date, quoted, say
from app.services.records import local_time
from app.services.rules import Rules

FONTS = Path(__file__).resolve().parents[2] / "assets" / "fonts"

# The PDF libraries log their progress, and the font one lists the letters a page uses, which
# comes from saved words. Keep both out of the logs.
for _name in ("fontTools", "weasyprint.progress"):
    logging.getLogger(_name).setLevel(logging.WARNING)


class PdfUnavailable(Exception):
    """WeasyPrint or the Pango libraries it needs cannot run here."""


@dataclass
class GridRow:
    number: int
    label: str
    cells: list[str]  # one for each day column


@dataclass
class Group:
    heading: str
    rows: list[GridRow]


@dataclass
class Note:
    number: int
    day: int
    row: str
    words: str
    who: str  # "from what was said" or "filled in by the ASHA"


@dataclass
class Other:
    day: int | None  # None: a follow-up, which belongs to no one visit
    label: str
    value: str


@dataclass
class FormData:
    lang: Lang
    title: str
    header: list[tuple[str, str]]
    days: list[int]
    groups: list[Group]
    check_column: str
    sign: list[str]
    footer: list[str]
    notes: list[Note] = field(default_factory=list)
    other: list[Other] = field(default_factory=list)


def _tidy(value: Value) -> Value:
    return Value(value.answer, tuple((clean_text(words), tag) for words, tag in value.words))


def _said(value: Value, lang: Lang) -> str:
    value = _tidy(value)
    words = f"{say(lang, 'your_words')}: {value.quotes()}" if value.words else None
    return " · ".join(part for part in (value.answer, words) if part)


def _note(data: FormData, day: int, item: str, words: str, who: str) -> str:
    """Adds a line to the Notes table and returns the mark that points to it."""
    data.notes.append(Note(len(data.notes) + 1, day, item, words, say(data.lang, who)))
    return say(data.lang, "pdf.note", number=len(data.notes))


def _entered(answers: dict, row: FormRow, day: int, data: FormData) -> str:
    """The square for a row she answers herself: only her own answer to that row."""
    value, lang = answers.get(row.key, {}).get("value"), data.lang
    if value is None:
        return ""
    if row.answer_type == "text":
        words = quoted(clean_text(value))
        return _note(data, day, f"{row.number}. {_row_label(row, lang)}", words, "pdf.by_asha")
    if value == "na":
        return say(lang, "pdf.na")
    return answer_words(row, value, lang)


def _cell(saved: Saved, row: FormRow, day: int, data: FormData) -> str:
    """What goes in one square. Empty unless this row's own saved value may stand in it."""
    key, lang = row.field, saved.lang
    if key is None or key == DANGER_SIGN_FIELD or (row.days and day not in row.days):
        return ""
    stored, value = saved.rows.get(key), saved.value(key)
    if value is None or stored.source == "skipped":
        return ""
    if saved.specs[key].kind == "number":
        return value.answer or ""
    if key in saved.rules["polarity_fields"] and stored.polarity in ("present", "absent"):
        return say(lang, "yes" if stored.polarity == "present" else "no")
    if not value.words:
        return ""
    return _note(data, day, f"{row.number}. {_row_label(row, lang)}", _tidy(value).quotes(), "pdf.by_speech")


def _row_label(row: FormRow, lang: Lang) -> str:
    return row.label_hi if lang == "hi" else row.label_en


def build_form(
    session: Session, home: Household, asha: Asha, rules: Rules, lang: Lang, zone: tzinfo | None = None
) -> FormData:
    """Everything the PDF shows. Call only after checking the baby is hers.

    Raises FormFormatError when the form's format file cannot be used.
    """
    form = load_form(rules)
    query = select(Visit).where(
        Visit.household_id == home.id, Visit.asha_id == home.asha_id, Visit.status == "saved"
    ).order_by(Visit.visit_day, Visit.saved_at, Visit.id)
    visits = [(visit, Saved(session, visit, rules, lang)) for visit in session.exec(query)]
    printed = [row for row in form.rows if not row.is_action]

    names = household_names(session, home, lang)
    data = FormData(
        lang=lang,
        title=say(lang, "pdf.title"),
        header=[
            (say(lang, "baby"), baby_name(session, home, lang)),
            (say(lang, "pdf.mother"), names["mother_display_name"]),
            (say(lang, "pdf.born"), long_date(home.birth_date, lang)),
            (say(lang, "pdf.village"), names["display_village"]),
            (say(lang, "pdf.asha"), person(asha, lang)),
            (say(lang, "pdf.place"), say(lang, f"pdf.place.{home.delivery_type}")),
        ],
        days=list(form.columns),
        groups=[],
        check_column=say(lang, "pdf.check"),
        sign=[say(lang, key) for key in ("pdf.asha", "date", "pdf.trainer")],
        footer=[say(lang, "pdf.footer"), *([] if form.checked else [say(lang, "note.unchecked")])],
    )

    cells = {row.number: [""] * len(data.days) for row in printed}
    # Visit by visit, so the note numbers run in the order of the visits.
    for visit, saved in visits:
        day, answers = visit.visit_day, answers_of(visit)
        if day in data.days:
            index = data.days.index(day)
            for row in printed:
                cells[row.number][index] = (
                    _entered(answers, row, day, data) if row.answerable else _cell(saved, row, day, data)
                )
        # What has no square: her action, and the note she added at the end.
        for row in form.rows:
            if row.is_action and row.answerable and (value := answers.get(row.key, {}).get("value")):
                _note(data, day, say(lang, "pdf.action_item"), quoted(clean_text(value)), "pdf.by_asha")
        if extra := answers.get(EXTRA_NOTE, {}).get("value"):
            _note(data, day, say(lang, "pdf.added_note"), quoted(clean_text(extra)), "pdf.by_asha")
    groups: dict[str, list[GridRow]] = {}
    for row in printed:
        groups.setdefault(row.group, []).append(
            GridRow(row.number, _row_label(row, lang), cells[row.number])
        )
    data.groups = [Group(f"{name}. {say(lang, f'group.{name}')}", rows) for name, rows in groups.items()]

    # What the grid has no place for, by visit: nothing she saved is left out of the PDF.
    action = [row.field for row in form.rows if row.is_action and row.field]
    for visit, saved in visits:
        in_grid = {
            row.field for row in printed
            if row.field and row.field != DANGER_SIGN_FIELD and visit.visit_day in data.days
            and not (row.days and visit.visit_day not in row.days)
        }
        wanted = [DANGER_SIGN_FIELD, "activity", "advice_given", *action, *form.extras,
                  *(row.field for row in printed if row.field)]
        for key in dict.fromkeys(wanted):
            value = saved.value(key)
            if value is None:
                continue
            # A field with a row of its own is only repeated here if its square stayed empty,
            # which for a saved value means "not taken".
            if key in in_grid and saved.rows[key].source != "skipped":
                continue
            label = saved.label(key)
            if key == DANGER_SIGN_FIELD:
                label = f"{label} ({say(lang, 'one_answer')})"
            data.other.append(Other(visit.visit_day, label, _said(value, lang)))

    follow_ups = select(FollowUp).where(
        FollowUp.household_id == home.id, FollowUp.done == False,  # noqa: E712
        FollowUp.kind != "next_visit",
    ).order_by(FollowUp.due_date, FollowUp.id)
    data.other += [
        Other(None, say(lang, "pdf.follow_up"),
              f"{long_date(item.due_date, lang)} · {quoted(clean_text(item.note or item.kind))}")
        for item in session.exec(follow_ups)
    ]
    return data


def _css_string(lines: list[str]) -> str:
    joined = "\\A ".join(line.replace("\\", "\\\\").replace('"', '\\"') for line in lines)
    return f'"{joined}"'


def _style(footer: list[str]) -> str:
    faces = "".join(
        f"@font-face{{font-family:'{family}';font-weight:{weight};"
        f"src:url('{(FONTS / f'{file}-{name}.ttf').as_uri()}')}}"
        for family, file in (("FormSans", "NotoSans"), ("FormDevanagari", "NotoSansDevanagari"))
        for weight, name in ((400, "Regular"), (700, "Bold"))
    )
    fonts = "'FormSans','FormDevanagari'"
    return faces + f"""
@page {{ size: A4 landscape; margin: 8mm 9mm 14mm;
  @bottom-center {{ content: {_css_string(footer)}; white-space: pre; text-align: center;
    font-family: {fonts}; font-size: 7.5pt; line-height: 1.3; }} }}
body {{ font-family: {fonts}; font-size: 8.2pt; line-height: 1.22; margin: 0; color: #14241B; }}
h1 {{ font-size: 12pt; margin: 0 0 1mm; color: #174B35; }}
h2 {{ font-size: 10.5pt; margin: 4mm 0 1.5mm; color: #174B35; }}
table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
th, td {{ border: 0.5pt solid #4C5B51; padding: 0.45mm 1.2mm; vertical-align: top;
  text-align: left; overflow-wrap: anywhere; }}
thead {{ display: table-header-group; }}
tr {{ page-break-inside: avoid; }}
th {{ background: #DCE8DC; }}
.who td {{ border: none; padding: 0 3mm 0.6mm 0; }}
.group td {{ background: #F6F1E5; font-weight: 700; }}
.day {{ width: 16mm; text-align: center; }}
.check {{ width: 20mm; }}
.small {{ width: 22mm; }}
.sign {{ margin-top: 7mm; page-break-inside: avoid; }}
.sign p {{ margin: 0 0 5mm; }}
.line {{ display: inline-block; width: 70mm; border-bottom: 0.5pt solid #14241B; margin-left: 3mm; }}
"""


def _table(headings: list[tuple[str, str]], rows: list[list[str]]) -> str:
    head = "".join(f'<th class="{css}">{escape(text)}</th>' for text, css in headings)
    body = "".join("<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def to_html(data: FormData) -> str:
    """The page. Every word that came from a person is escaped."""
    lang = data.lang
    who = "".join(
        "<tr>" + "".join(f"<td><b>{escape(label)}:</b> {escape(value)}</td>" for label, value in data.header[i:i + 3]) + "</tr>"
        for i in range(0, len(data.header), 3)
    )
    days = "".join(f'<th class="day">{escape(say(lang, "pdf.day", day=day))}</th>' for day in data.days)
    body = []
    for group in data.groups:
        body.append(f'<tr class="group"><td colspan="{len(data.days) + 2}">{escape(group.heading)}</td></tr>')
        for row in group.rows:
            cells = "".join(f'<td class="day">{escape(cell)}</td>' for cell in row.cells)
            body.append(f"<tr><td>{row.number}. {escape(row.label)}</td>{cells}<td></td></tr>")
    parts = [
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">',
        f"<title>{escape(data.title)}</title><style>{_style(data.footer)}</style></head><body>",
        f'<h1>{escape(data.title)}</h1><table class="who">{who}</table>',
        f'<table><thead><tr><th>{escape(say(lang, "pdf.item"))}</th>{days}',
        f'<th class="check">{escape(data.check_column)}</th></tr></thead><tbody>{"".join(body)}</tbody></table>',
    ]
    if data.notes:
        parts.append(f"<h2>{escape(say(lang, 'pdf.notes'))}</h2>")
        parts.append(_table(
            [(say(lang, "pdf.note_head"), "small"), (say(lang, "day"), "small"), (say(lang, "pdf.item"), ""),
             (say(lang, "pdf.written"), ""), (say(lang, "pdf.who"), "check")],
            [[str(n.number), str(n.day), n.row, n.words, n.who] for n in data.notes],
        ))
    parts.append(
        '<div class="sign">'
        + "".join(f'<p>{escape(label)}:<span class="line">&#160;</span></p>' for label in data.sign)
        + "</div>"
    )
    parts.append(f"<h2>{escape(say(lang, 'pdf.other'))}</h2>")
    if data.other:
        parts.append(_table(
            [(say(lang, "day"), "small"), (say(lang, "pdf.item"), ""), (say(lang, "pdf.recorded"), "")],
            [["—" if item.day is None else str(item.day), item.label, item.value] for item in data.other],
        ))
    else:
        parts.append(f"<p>{escape(say(lang, 'pdf.nothing'))}</p>")
    return "".join(parts) + "</body></html>"


def render_pdf(html: str) -> bytes:
    # Imported here, so the rest of the app still runs where Pango is not installed.
    try:
        from weasyprint import HTML
        from weasyprint.text.fonts import FontConfiguration
    except (ImportError, OSError) as exc:
        raise PdfUnavailable(str(exc)) from None
    return HTML(string=html).write_pdf(font_config=FontConfiguration())
