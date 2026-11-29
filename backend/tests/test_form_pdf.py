"""P12 part C: the home visit form as a PDF. Reads only, invented data."""

import json
import re
import shutil
import subprocess
from datetime import date, timedelta

import pytest

from sqlmodel import select

from app.models import Asha, FollowUp, Visit, VisitField
from app.services import annexure
from app.services.form_pdf import build_form, render_pdf, to_html
from app.services.rules import load_rules
from tests.conftest import TEST_ASHA_ID
from tests.test_visit_records import FULL, IST, TODAY, baby, client, dump, said, session, visit  # noqa: F401

DAYS = [1, 3, 7, 14, 21, 28, 42]
ASHA = Asha(id=TEST_ASHA_ID, name="आशा देवी", village_or_ward="मानपुरा", pin_hash="unused")
needs_pdftotext = pytest.mark.skipif(not shutil.which("pdftotext"), reason="pdftotext (poppler) is not installed")


def form(session, home, lang="hi"):
    return build_form(session, home, ASHA, load_rules(), lang, IST)


def grid(data) -> dict[int, list[str]]:
    """Cells by form row number."""
    return {row.number: row.cells for group in data.groups for row in group.rows}


def filled(data) -> dict[tuple[int, int], str]:
    return {(number, DAYS[i]): cell for number, cells in grid(data).items() for i, cell in enumerate(cells) if cell}


def text_of(pdf: bytes, tmp_path) -> str:
    path = tmp_path / "form.pdf"
    path.write_bytes(pdf)
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout


def test_the_columns_come_from_the_format_file(session) -> None:
    assert list(annexure.load_form(load_rules()).columns) == DAYS
    assert form(session, baby(session)).days == DAYS


def test_a_baby_with_no_visits_gives_a_blank_form(session) -> None:
    data = form(session, baby(session))
    assert (filled(data), data.notes, data.other) == ({}, [], [])
    assert [group.heading for group in data.groups] == [
        "A. माँ से पूछो", "B. माँ की जाँच", "C. बच्चे की जाँच", "D. संक्रमण के संकेत और आगे का काम"]
    assert render_pdf(to_html(data)).startswith(b"%PDF")


def test_the_action_row_is_not_printed(session) -> None:
    home = baby(session)
    visit(session, home, 7, FULL)
    data = form(session, home, "en")
    assert sorted(grid(data)) == list(range(1, 24))  # row 24 is the form's Action column
    assert "Action by the ASHA" not in to_html(data)


def test_cells_hold_numbers_and_note_marks_only(session) -> None:
    home = baby(session)
    visit(session, home, 7, FULL)
    data = form(session, home)
    assert filled(data) == {
        (4, 7): "टिप्पणी 1", (6, 7): "99.1 °F", (11, 7): "टिप्पणी 2", (12, 7): "3.2 किग्रा", (13, 7): "98.6 °F",
    }
    assert [(note.number, note.day, note.row.split(".")[0], note.words) for note in data.notes] == [
        (1, 7, "4", "“बच्चा दूध पी रहा है”"), (2, 7, "11", "“आँखें साफ़ हैं”"),
    ]


def test_one_danger_answer_fills_no_row_and_no_sentence_becomes_yes_or_no(session) -> None:
    home = baby(session)
    visit(session, home, 7, FULL)
    data = form(session, home, "en")
    cells = grid(data)
    for number in (2, 10, 17, 18, 19, 20, 21, 22, 23):
        assert cells[number] == [""] * 7, number
    assert not {"Yes", "No"} & set(filled(data).values())


def test_yes_or_no_only_where_that_row_has_its_own_yes_or_no(session, tmp_path, monkeypatch) -> None:
    changed = annexure.FORMAT_PATH.read_text(encoding="utf-8").replace(
        "how many pads are changed in a day | A. माँ से पूछो: रक्तस्राव, दिन में कितने पैड बदलती है | - | a_pads | number | yes |",
        "how many pads are changed in a day | A. माँ से पूछो: रक्तस्राव, दिन में कितने पैड बदलती है | mother_bleeding | a_pads | - | |")
    (tmp_path / "f.md").write_text(changed, encoding="utf-8")
    monkeypatch.setattr(annexure, "FORMAT_PATH", tmp_path / "f.md")
    home = baby(session)
    visit(session, home, 3, {"mother_bleeding": said("ब्लीडिंग नहीं है", polarity="absent")})
    visit(session, home, 7, {"mother_bleeding": said("खून आ रहा है", polarity="unknown")})
    assert filled(form(session, home)) == {(2, 3): "नहीं", (2, 7): "टिप्पणी 1"}


def test_not_taken_and_weight_on_a_day_the_form_does_not_ask_stay_blank(session) -> None:
    home = baby(session)
    visit(session, home, 3, {"baby_weight": FULL["baby_weight"], "baby_temperature": {"source": "skipped"}})
    data = form(session, home)
    assert filled(data) == {}
    assert [(item.day, item.label, item.value) for item in data.other] == [
        (3, "बच्चे का वज़न", "3.2 किग्रा"), (3, "बच्चे का तापमान", "नहीं लिया")]


def test_only_saved_visits_of_this_baby_fill_columns(session) -> None:
    home, sibling = baby(session), baby(session, mother="गीता")
    visit(session, home, 7, {"baby_temperature": FULL["baby_temperature"]})
    visit(session, home, 14, FULL, status="draft")
    visit(session, sibling, 21, FULL)
    data = form(session, home)
    assert filled(data) == {(13, 7): "98.6 °F"}
    assert data.notes == [] and data.other == []


def test_the_second_table_keeps_what_has_no_form_row_by_visit_day(session) -> None:
    home = baby(session)
    visit(session, home, 14, {"activity": said("हिल रहा है")})
    visit(session, home, 7, FULL)
    session.add(FollowUp(household_id=home.id, due_date=date(2026, 3, 25), kind="referral", note="बुलाया"))
    session.add(FollowUp(household_id=home.id, due_date=date(2026, 3, 25), kind="next_visit", note="visit day 28"))
    session.commit()
    data = form(session, home)
    day7 = [item.label for item in data.other if item.day == 7]
    assert day7 == [
        "बच्चे में खतरे के लक्षण (सभी संकेतों का एक जवाब)", "बच्चे की हलचल और रोना", "आशा के अनुसार दी गई सलाह",
        "आशा ने रेफ़रल के बारे में जो कहा", "नाल", "माँ को रक्तस्राव", "माँ की सामान्य हालत",
    ]
    assert [item.day for item in data.other] == [7] * 7 + [14, None]
    assert data.other[0].value == "हाँ · आपके शब्द: “दूध नहीं पी रहा”"
    assert data.other[-1].value == "25 मार्च 2026 · “बुलाया”"
    assert "visit day 28" not in to_html(data)


def test_the_header_and_the_empty_lines_to_sign(session) -> None:
    home = baby(session, name="मुन्नी")
    data = form(session, home)
    assert data.header == [
        ("बच्चा", "मुन्नी"), ("माँ", "सीता"), ("जन्म की तारीख", "10 मार्च 2026"), ("गाँव", "V"),
        ("ASHA का नाम", "आशा देवी"), ("प्रसव की जगह", "अस्पताल"),
    ]
    assert data.sign == ["ASHA का नाम", "तारीख", "प्रशिक्षक / फ़ैसिलिटेटर का नाम"]
    assert data.check_column == "सुपरवाइज़र जाँच"


def test_the_footer_says_it_is_unchecked_only_while_the_file_does(session, tmp_path, monkeypatch) -> None:
    home = baby(session)
    first = "ASHA की पुष्टि की हुई जानकारी से बना। सरकारी फॉर्म नहीं।"
    assert form(session, home).footer == [first, "फॉर्म से मिलान अभी जाँचा नहीं"]
    done = re.sub(r"(?m)^Checked by:.*$", "Checked by: A. Reviewer, 1 March",
                  annexure.FORMAT_PATH.read_text(encoding="utf-8"))
    (tmp_path / "f.md").write_text(done, encoding="utf-8")
    monkeypatch.setattr(annexure, "FORMAT_PATH", tmp_path / "f.md")
    assert form(session, home).footer == [first]


def test_typed_words_cannot_put_markup_into_the_page(session) -> None:
    home = baby(session, name="<img src=x>")
    visit(session, home, 7, {"feeding": said("<b>bold</b> & more")})
    html = to_html(form(session, home))
    assert "<img" not in html and "<b>bold" not in html
    assert "&lt;b&gt;bold&lt;/b&gt; &amp; more" in html


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_each_pdf_is_in_one_language_apart_from_her_words_and_names(session, lang) -> None:
    home = baby(session)
    visit(session, home, 7, FULL)
    answered(session, home, 14, EVERY_ANSWER)
    page = re.sub(r"(?s)<style>.*</style>|<[^>]*>|&\w+;|&#\d+;", " ", to_html(form(session, home, lang)))
    page = re.sub(r"“[^”]*”", "", page)
    for name in ("सीता", "आशा देवी", " V "):
        page = page.replace(name, " ")
    if lang == "en":
        assert re.findall(r"[\u0900-\u097F]+", page) == []
    else:
        page = re.sub(r"ASHA|PDF|°[FC]|\b[ABCD]\.", "", page)
        assert re.findall(r"[A-Za-z]+", page) == []


@needs_pdftotext
def test_the_english_pdf_holds_the_headings_the_saved_weight_and_the_footer(session, tmp_path) -> None:
    home = baby(session)
    visit(session, home, 7, FULL)
    text = text_of(render_pdf(to_html(form(session, home, "en"))), tmp_path)
    for wanted in (
        "Home Visit Form (Examination of Mother and Newborn)", "A. Ask the mother", "B. Examination of mother",
        "C. Examination of baby", "D. Signs of sepsis and follow-up", "3.2 kg", "Other information recorded in the app",
        "Name of Trainer/Facilitator", "Not a government form", "Not yet compared with the form",
    ):
        assert wanted in text, wanted
    # Every page carries the footer.
    pages = text.split("\f")[:-1]
    assert pages and all("Not a government form" in page for page in pages)


@needs_pdftotext
@pytest.mark.parametrize("lang", ["en", "hi"])
def test_the_whole_grid_fits_on_the_first_page(session, tmp_path, lang) -> None:
    home = baby(session)
    visit(session, home, 7, FULL)
    first = text_of(render_pdf(to_html(form(session, home, lang))), tmp_path).split("\f")[0]
    numbers = {int(line.split(".")[0]) for line in map(str.strip, first.splitlines())
               if line.split(".")[0].isdigit() and "." in line}
    assert set(range(1, 24)) <= numbers


def test_the_pdf_libraries_do_not_log_what_is_on_the_page(session, caplog) -> None:
    home = baby(session)
    visit(session, home, 7, FULL)
    with caplog.at_level("INFO"):
        render_pdf(to_html(form(session, home)))
    assert [r for r in caplog.records if r.name.startswith(("fontTools", "weasyprint")) and r.levelname == "INFO"] == []


@needs_pdftotext
def test_the_hindi_pdf_holds_its_headings_and_the_weight(session, tmp_path) -> None:
    home = baby(session)
    visit(session, home, 7, FULL)
    pdf = render_pdf(to_html(form(session, home, "hi")))
    text = text_of(pdf, tmp_path)
    # Text taken out of a Devanagari PDF can lose or move vowel signs, so these have no "ि".
    for wanted in ("माँ से पूछो", "माँ की जाँच", "बच्चे की जाँच", "3.2"):
        assert wanted in text, wanted
    fonts = subprocess.run(["pdffonts", str(tmp_path / "form.pdf")], capture_output=True, text=True).stdout
    names = [line.split()[0].split("+")[-1] for line in fonts.splitlines()[2:]]
    assert names and all(name.startswith(("FormSans", "FormDevanagari")) for name in names), names


def test_the_endpoint_sends_an_attachment_named_for_the_baby_and_day(client, session) -> None:
    home = baby(session)
    visit(session, home, 7, FULL)
    before = dump(session)
    for lang in ("hi", "en"):
        response = client.get(f"/api/households/{home.id}/form.pdf?lang={lang}")
        assert response.status_code == 200 and response.content.startswith(b"%PDF")
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["content-disposition"] == (
            f'attachment; filename="HBNC_form_{home.id}_{TODAY.isoformat()}.pdf"')
        assert response.headers["cache-control"] == "no-store"
    assert dump(session) == before
    assert client.get(f"/api/households/{home.id}/form.pdf?lang=fr").status_code == 422


def test_another_ashas_baby_looks_like_no_baby_and_a_login_is_needed(client, session) -> None:
    theirs = baby(session, asha_id=TEST_ASHA_ID + 1)
    missing = client.get("/api/households/9999/form.pdf")
    response = client.get(f"/api/households/{theirs.id}/form.pdf")
    assert (response.status_code, response.json()) == (404, missing.json())
    from app.main import app
    from app.routers.deps import current_asha
    app.dependency_overrides.pop(current_asha)
    assert client.get(f"/api/households/{theirs.id}/form.pdf").status_code == 401


def test_a_broken_format_file_gives_no_pdf(client, session, tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(annexure, "FORMAT_PATH", tmp_path / "nothing.md")
    response = client.get(f"/api/households/{baby(session).id}/form.pdf")
    assert (response.status_code, response.json()["detail"]) == (503, {"code": "form_format"})


def test_if_the_pdf_engine_cannot_run_it_says_so(client, session, monkeypatch) -> None:
    from app.services import form_pdf

    def broken(_html):
        raise form_pdf.PdfUnavailable("no pango")

    monkeypatch.setattr("app.routers.households.render_pdf", broken)
    response = client.get(f"/api/households/{baby(session).id}/form.pdf")
    assert (response.status_code, response.json()["detail"]) == (503, {"code": "pdf_unavailable"})


# --- P13 part E: what she answered herself ---


def answered(session, home, day, values: dict, fields=None) -> "Visit":
    row = visit(session, home, day, fields or {})
    row.form_answers = json.dumps(
        [{"key": key, "value": value, "by": "asha", "time": "2026-03-10T06:00:00+00:00"}
         for key, value in values.items()], ensure_ascii=False)
    session.add(row)
    session.commit()
    return row


@pytest.mark.parametrize("lang, words", [
    ("hi", ("3 बार", "2 पैड", "लागू नहीं", "हाँ", "नहीं")),
    ("en", ("3 times", "2 pads", "NA", "Yes", "No")),
])
def test_entered_numbers_and_choices_go_in_their_row_and_day(session, lang, words) -> None:
    home = baby(session, days_old=30)
    meals, pads, na, yes, no = words
    answered(session, home, 7, {"a_meals": "3", "a_pads": "2", "a_warm": "na", "d_limp": "yes", "c_jaundice": "no"})
    answered(session, home, 14, {"a_pads": "2", "d_umbilicus_pus": "yes"})
    assert filled(form(session, home, lang)) == {
        (1, 7): meals, (2, 7): pads, (3, 7): na, (17, 7): yes, (16, 7): no, (2, 14): pads, (23, 14): yes,
    }


def test_one_entered_danger_row_fills_only_that_row(session) -> None:
    home = baby(session)
    answered(session, home, 7, {"d_cry_weak": "no"}, FULL)
    cells = grid(form(session, home, "en"))
    assert cells[19][DAYS.index(7)] == "No"
    for number in (17, 18, 20, 21, 22, 23):
        assert cells[number] == [""] * 7, number


def test_entered_text_and_notes_go_to_the_notes_table_with_who_gave_them(session) -> None:
    home = baby(session)
    typed = "- अस्पताल   भेजा।।"
    row = answered(session, home, 7, {"action_taken": typed, "extra_note": "• दादी साथ थीं.."},
                   {"feeding": said("बच्चा दूध पी रहा है")})
    data = form(session, home)
    assert [(n.day, n.row, n.words, n.who) for n in data.notes] == [
        (7, "4. क्या बच्चे को ठीक से दूध पिलाया जा रहा है (भूख लगने पर या 24 घंटे में कम से कम 7-8 बार)",
         "“बच्चा दूध पी रहा है”", "बोली हुई बात से"),
        (7, "क्या किया गया", "“अस्पताल भेजा।”", "ASHA ने भरा"),
        (7, "जोड़ी गई टिप्पणी", "“दादी साथ थीं.”", "ASHA ने भरा"),
    ]
    session.refresh(row)
    assert typed in [entry["value"] for entry in json.loads(row.form_answers)]  # the original is kept
    english = form(session, home, "en")
    assert [(n.row, n.who) for n in english.notes][1:] == [
        ("What was done", "ASHA filled this in"), ("Added note", "ASHA filled this in")]


def test_spoken_words_are_tidied_for_print_and_kept_as_saved(session) -> None:
    home = baby(session)
    row = visit(session, home, 7, {"eyes": said("-  आँखें   साफ़ हैं।।")})
    assert [n.words for n in form(session, home).notes] == ["“आँखें साफ़ हैं।”"]
    saved = session.exec(select(VisitField).where(VisitField.visit_id == row.id)).one()
    assert saved.value == "-  आँखें   साफ़ हैं।।"


def test_cells_stay_clean_of_who_gave_the_answer(session) -> None:
    home = baby(session)
    answered(session, home, 7, {"a_meals": "3", "action_taken": "भेजा"}, FULL)
    cells = " ".join(cell for row in grid(form(session, home)).values() for cell in row)
    assert "भरा" not in cells and "बोली" not in cells


def test_an_answer_she_cleared_leaves_the_square_empty(session) -> None:
    home = baby(session)
    row = answered(session, home, 7, {"a_meals": "3"})
    row.form_answers = None
    session.add(row)
    session.commit()
    assert filled(form(session, home)) == {}


def test_typed_markup_in_an_answer_cannot_reach_the_page(session) -> None:
    home = baby(session)
    answered(session, home, 7, {"extra_note": "<img src=x onerror=1>"})
    assert "<img" not in to_html(form(session, home))


@needs_pdftotext
def test_the_pdf_holds_the_entered_answers(session, tmp_path) -> None:
    home = baby(session)
    answered(session, home, 7, {"a_meals": "3", "extra_note": "grandmother was there"})
    text = text_of(render_pdf(to_html(form(session, home, "en"))), tmp_path)
    assert "3 times" in text and "grandmother was there" in text


EVERY_ANSWER = {key: "na" if key == "a_warm" else "9" if key in ("a_meals", "a_pads") else "yes" for key in (
    "a_meals", "a_pads", "a_warm", "a_crying", "b_discharge", "b_speech_fits", "b_milk", "b_breast",
    "c_pustules", "c_skin_fold", "c_jaundice", "d_limp", "d_feeding_less", "d_cry_weak", "d_abdomen_vomit",
    "d_cold_or_fever", "d_chest_indrawing", "d_umbilicus_pus")}


@needs_pdftotext
@pytest.mark.parametrize("lang", ["hi", "en"])
def test_a_grid_full_of_answers_still_fits_on_the_first_page(session, tmp_path, lang) -> None:
    home = baby(session, days_old=60)
    for day in DAYS:
        answered(session, home, day, EVERY_ANSWER, FULL)
    pages = text_of(render_pdf(to_html(form(session, home, lang))), tmp_path).split("\f")
    numbers = {int(line.split(".")[0]) for line in map(str.strip, pages[0].splitlines())
               if line.split(".")[0].isdigit() and "." in line}
    assert set(range(1, 24)) <= numbers
