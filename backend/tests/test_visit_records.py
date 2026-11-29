"""P11 part A: one saved visit, shown as five records. Reads only, no AI, invented data."""

import json
import os
import re
from pathlib import Path
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, create_engine
from sqlmodel.pool import StaticPool

from app.db import create_db_and_tables, get_session
from app.main import app
from app.models import FollowUp, Household, Visit, VisitField
from app.routers.deps import current_asha
from app.routers.households import get_today
from app.services import annexure
from app.services.monthly_summary import monthly_summary
from app.services.rules import field_specs, load_rules
from app.services.visit_records import visit_records
from tests.conftest import TEST_ASHA_ID, sign_in

TODAY = date(2026, 3, 20)
IST = timezone(timedelta(hours=5, minutes=30))
KEYS = ["form_line", "diary_line", "history_entry", "next_visit", "monthly_effect"]
BY_HAND = "(हाथ से भरो)"


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    create_db_and_tables(engine)
    with Session(engine) as db:
        yield db


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    sign_in()
    yield TestClient(app)
    for dependency in (get_session, get_today, current_asha):
        app.dependency_overrides.pop(dependency, None)


def baby(session, *, name="", mother="सीता", asha_id=TEST_ASHA_ID, days_old=10) -> Household:
    home = Household(mother_name=mother, baby_name=name, village="V", delivery_type="institutional",
                     birth_date=TODAY - timedelta(days=days_old), asha_id=asha_id)
    session.add(home)
    session.commit()
    return home


def visit(session, home, day=7, fields=None, *, when="2026-03-10T06:00", status="saved") -> Visit:
    row = Visit(household_id=home.id, visit_day=day, status=status, asha_id=home.asha_id,
                raw_text="invented", saved_at=datetime.fromisoformat(when).replace(tzinfo=timezone.utc))
    session.add(row)
    session.commit()
    for key, values in (fields or {}).items():
        session.add(VisitField(visit_id=row.id, field_key=key, **values))
    session.commit()
    return row


def said(words, **more):
    return {"value": words, "source": "ai_verified", **more}


FULL = {
    "baby_weight": {"value": "3.2", "number": "3.2", "source": "typed_edit"},
    "baby_temperature": {"value": "98.6", "number": "98.6", "source": "ai_verified"},
    "feeding": said("बच्चा दूध पी रहा है"),
    "cord": said("नाल सूखी है"),
    "eyes": said("आँखें साफ़ हैं"),
    "activity": said("बच्चा हिल रहा है"),
    "baby_danger_signs": said("दूध नहीं पी रहा", polarity="present", ai_sign_words="दूध नहीं पी रहा"),
    "mother_bleeding": said("ब्लीडिंग नहीं है", polarity="absent"),
    "mother_temperature": {"value": "99.1", "number": "99.1", "source": "ai_verified"},
    "mother_general": said("माँ ठीक है"),
    "advice_given": said("गरम रखने को कहा"),
    "referral_noted": said("अस्पताल जाने को कहा"),
}


def records(session, row, zone=IST, lang="hi") -> dict:
    home = session.get(Household, row.household_id)
    return {b.key: b for b in visit_records(session, row, home, TODAY, load_rules(), zone, lang=lang).blocks}


def own(words: str) -> str:
    """Her words, as every record shows them."""
    return f"आपके शब्द: “{words}”"


def form_rows(text: str) -> dict[int, str]:
    """The numbered form lines, by their number."""
    found = {}
    for line in text.splitlines():
        number, dot, rest = line.partition(". ")
        if dot and number.isdigit():
            found[int(number)] = rest
    return found


def dump(session) -> list[str]:
    return list(session.connection().connection.driver_connection.iterdump())


# --- the format file ---


def test_the_form_order_comes_from_the_format_file() -> None:
    form = annexure.load_form(load_rules())
    assert [row.number for row in form.rows] == list(range(1, 25))
    assert form.rows[0].item.startswith("A. Ask mother: No. of times")
    assert form.rows[-1].item.startswith("Action by the ASHA")
    assert form.checked is False  # the file says NOT CHECKED
    # The two the file lists, then the saved fields that now have no row.
    assert form.extras[:2] == ("activity", "advice_given")
    assert set(form.extras) == {"activity", "advice_given", "cord", "mother_bleeding", "mother_general"}
    assert form.approximate == {21, 22}


def test_rows_our_values_do_not_answer_have_no_app_field() -> None:
    rows = {row.number: row for row in annexure.load_form(load_rules()).rows}
    assert [rows[n].field for n in (2, 10, 23)] == [None, None, None]
    assert "100°F (37.8°C)" in rows[7].item
    text = annexure.FORMAT_PATH.read_text(encoding="utf-8")
    assert "57.8" not in text and text.splitlines()[0].startswith("Open check:")


def test_every_row_has_its_group_and_a_hindi_item() -> None:
    rows = annexure.load_form(load_rules()).rows
    assert "".join(row.group for row in rows) == "AAAAA" + "BBBBB" + "CCCCCC" + "DDDDDDDD"
    for row in rows:
        assert re.search(r"[\u0900-\u097F]", row.label_hi), row.number
        latin = re.sub(r"°[FC]", "", row.label_hi)
        assert not re.search(r"[A-Za-z]", latin), (row.number, row.label_hi)
    assert rows[0].label_en == "No. of times mother takes full meal in 24 hrs"
    assert rows[20].label_en.startswith("Mother says")
    assert rows[23].label_en == "Action by the ASHA / Action taken"


def test_every_app_field_has_a_place_in_the_form_or_below_it() -> None:
    form = annexure.load_form(load_rules())
    placed = {row.field for row in form.rows if row.field} | set(form.extras)
    assert placed == {spec.id for spec in field_specs(load_rules())}


# P13 part 0: which rows she can answer, and how.
ANSWERS = {
    1: ("a_meals", "number"), 2: ("a_pads", "number"), 3: ("a_warm", "yes_no_na"), 4: ("a_feeding", "-"),
    5: ("a_crying", "yes_no"), 6: ("b_temperature", "-"), 7: ("b_discharge", "yes_no"),
    8: ("b_speech_fits", "yes_no"), 9: ("b_milk", "yes_no"), 10: ("b_breast", "yes_no"), 11: ("c_eyes", "-"),
    12: ("c_weight", "-"), 13: ("c_temperature", "-"), 14: ("c_pustules", "yes_no"), 15: ("c_skin_fold", "yes_no"),
    16: ("c_jaundice", "yes_no"), 17: ("d_limp", "yes_no"), 18: ("d_feeding_less", "yes_no"),
    19: ("d_cry_weak", "yes_no"), 20: ("d_abdomen_vomit", "yes_no"), 21: ("d_cold_or_fever", "yes_no"),
    22: ("d_chest_indrawing", "yes_no"), 23: ("d_umbilicus_pus", "yes_no"), 24: ("action_taken", "text"),
}


def test_each_row_has_a_stable_key_an_answer_type_and_the_demo_mark() -> None:
    rows = annexure.load_form(load_rules()).rows
    assert {row.number: (row.key, row.answer_type) for row in rows} == ANSWERS
    assert [row.number for row in rows if row.demo] == [1, 2, 5, 14, 16]


def test_a_value_the_app_already_holds_can_never_be_answered_again(tmp_path, monkeypatch) -> None:
    """Only the danger rows (one saved answer for all) and the action row may share a field."""
    for row in annexure.load_form(load_rules()).rows:
        if row.field and row.field != "baby_danger_signs" and not row.is_action:
            assert row.answer_type == "-", row.number
    text = annexure.FORMAT_PATH.read_text(encoding="utf-8")
    broken = text.replace("| eyes | c_eyes | - | |", "| eyes | c_eyes | yes_no | |")
    assert broken != text
    (tmp_path / "f.md").write_text(broken, encoding="utf-8")
    monkeypatch.setattr(annexure, "FORMAT_PATH", tmp_path / "f.md")
    with pytest.raises(annexure.FormFormatError):
        annexure.load_form(load_rules())


@pytest.mark.parametrize("old, new", [
    ("| a_pads | number | yes |", "| a_meals | number | yes |"),  # a key used twice
    ("| a_pads | number | yes |", "| a_pads | colour | yes |"),  # an unknown type
    ("| a_pads | number | yes |", "| extra_note | number | yes |"),  # the app's own key
    ("| a_pads | number | yes |", "| a_pads | - | yes |"),  # a demo question nobody can answer
])
def test_a_bad_answer_column_is_an_error(tmp_path, monkeypatch, old, new) -> None:
    text = annexure.FORMAT_PATH.read_text(encoding="utf-8")
    assert old in text
    (tmp_path / "f.md").write_text(text.replace(old, new), encoding="utf-8")
    monkeypatch.setattr(annexure, "FORMAT_PATH", tmp_path / "f.md")
    with pytest.raises(annexure.FormFormatError):
        annexure.load_form(load_rules())


@pytest.mark.parametrize("content", [None, "no table here", "| 1 | Item | not_a_field |\n"])
def test_a_missing_or_broken_format_file_is_an_error_never_another_order(
    client, session, tmp_path, monkeypatch, content
) -> None:
    path = tmp_path / "annexure9.md"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    monkeypatch.setattr(annexure, "FORMAT_PATH", path)
    row = visit(session, baby(session), fields=FULL)
    response = client.get(f"/api/visits/{row.id}/records")
    assert response.status_code == 503
    assert response.json()["detail"] == {"code": "form_format"}


# --- the endpoint ---


def test_all_five_blocks_in_order_even_when_everything_is_missing(client, session) -> None:
    row = visit(session, baby(session))
    body = client.get(f"/api/visits/{row.id}/records").json()
    assert [b["key"] for b in body["blocks"]] == KEYS
    assert [b["status"] for b in body["blocks"]] == ["generated", "draft", "generated", "generated", "generated"]
    assert [b["title"] for b in body["blocks"]] == [
        "फॉर्म की एंट्री", "ASHA डायरी", "बच्चे का इतिहास", "अगली विज़िट", "इस महीने का काम"]
    for block in body["blocks"]:
        assert block["copyable"] is bool(block["text"])
    history = body["blocks"][2]
    assert (history["text"], history["copyable"], history["sources"]) == (None, False, [])


def test_reading_writes_nothing_and_repeats_exactly(client, session) -> None:
    home = baby(session)
    row = visit(session, home, fields=FULL)
    session.add(FollowUp(household_id=home.id, due_date=TODAY, kind="next_visit", note="visit day 14"))
    session.commit()
    url = f"/api/visits/{row.id}/records"
    before = dump(session)
    wrote = []
    event.listen(session, "after_flush", lambda *_: wrote.append(True))
    first, second = client.get(url), client.get(url)
    assert first.status_code == 200
    assert first.json() == second.json()
    assert not wrote and not session.new and not session.dirty
    assert dump(session) == before


def test_another_ashas_visit_and_a_draft_look_like_no_visit(client, session) -> None:
    theirs = visit(session, baby(session, asha_id=TEST_ASHA_ID + 1), fields=FULL)
    draft = visit(session, baby(session), fields=FULL, status="draft")
    missing = client.get("/api/visits/9999/records")
    for row in (theirs, draft):
        response = client.get(f"/api/visits/{row.id}/records")
        assert (response.status_code, response.json()) == (404, missing.json())
    assert missing.status_code == 404


def test_it_needs_a_login(session) -> None:
    row = visit(session, baby(session))
    app.dependency_overrides[get_session] = lambda: session
    try:
        assert TestClient(app).get(f"/api/visits/{row.id}/records").status_code == 401
    finally:
        app.dependency_overrides.pop(get_session, None)


# --- the form lines ---


def test_form_lines_hold_saved_fields_and_leave_the_rest_to_her_hand(session) -> None:
    block = records(session, visit(session, baby(session), fields=FULL))["form_line"]
    rows = form_rows(block.text)
    assert list(rows) == list(range(1, 25))
    assert rows[4].endswith(f": {own('बच्चा दूध पी रहा है')}")
    assert rows[13].endswith(": 98.6 °F")
    assert rows[24].endswith(f": {own('अस्पताल जाने को कहा')}")
    for unsupported in (1, 3, 5, 7, 8, 9, 14, 15, 16, 20):
        assert rows[unsupported].endswith(f": {BY_HAND}"), unsupported
    assert "57.8" not in block.text
    assert set(block.sources) == set(FULL)
    assert block.note == "फॉर्म से मिलान अभी जाँचा नहीं"


def test_one_danger_answer_never_fills_a_single_sign(session) -> None:
    text = records(session, visit(session, baby(session), fields=FULL))["form_line"].text
    rows = form_rows(text)
    for one_sign in (17, 18, 19, 21, 22):
        assert rows[one_sign].endswith(f": {BY_HAND}"), one_sign
    below = text.split("\n\n")[-1]
    assert f"हाँ · {own('दूध नहीं पी रहा')}" in below
    assert "बच्चा हिल रहा है" in below and "गरम रखने को कहा" in below


def test_values_that_answer_another_question_stay_off_the_form_rows(session) -> None:
    text = records(session, visit(session, baby(session), fields=FULL))["form_line"].text
    rows = form_rows(text)
    for number in (2, 10, 23):
        assert rows[number].endswith(f": {BY_HAND}"), number
    below = text.split("\n\n")[-1]
    for kept in ("माँ ठीक है", "नाल सूखी है", "ब्लीडिंग नहीं है"):
        assert kept in below


def test_weight_is_not_put_on_a_day_the_form_does_not_ask_it(session) -> None:
    text = records(session, visit(session, baby(session), day=3, fields=FULL))["form_line"].text
    assert form_rows(text)[12].endswith(": (इस दिन फॉर्म में नहीं)")
    assert "3.2 किग्रा" in text.split("\n\n")[-1]


def test_not_taken_is_shown_as_saved_and_missing_is_never_filled(session) -> None:
    fields = {"baby_temperature": {"source": "skipped"}, "feeding": {"source": "ai_verified"}}
    block = records(session, visit(session, baby(session), fields=fields))["form_line"]
    rows = form_rows(block.text)
    assert rows[13].endswith(": नहीं लिया")
    assert rows[4].endswith(f": {BY_HAND}")
    assert block.sources == ["baby_temperature"]
    assert block.note and "जाँचा नहीं" in block.note


# --- the diary line ---


def test_the_diary_line_is_one_draft_line(session) -> None:
    block = records(session, visit(session, baby(session, name="मुन्नी"), fields=FULL))["diary_line"]
    assert block.status == "draft" and block.note == "फॉर्मेट जाँचा नहीं"
    assert block.text.splitlines() == [
        "तारीख: 10 मार्च 2026", "बच्चा: मुन्नी", "विज़िट दिन: 7", "वज़न: 3.2 किग्रा", "तापमान: 98.6 °F",
        f"दूध पिलाना: {own('बच्चा दूध पी रहा है')}", "खतरे के लक्षण: हाँ",
        "अगली विज़िट: विज़िट दिन 14, 24 मार्च 2026",
    ]


@pytest.mark.parametrize("danger, word", [
    ({"polarity": "present", "source": "typed_edit", "value": "x"}, "हाँ"),
    ({"polarity": "absent", "source": "ai_verified", "value": "x"}, "नहीं"),
    ({"source": "skipped"}, "नहीं लिया"),
    ({"polarity": "unknown", "source": "typed_edit"}, BY_HAND),
    (None, BY_HAND),
])
def test_the_diary_danger_word(session, danger, word) -> None:
    fields = {"baby_danger_signs": danger} if danger else {}
    text = records(session, visit(session, baby(session), fields=fields))["diary_line"].text
    assert f"खतरे के लक्षण: {word}\n" in text
    assert f"वज़न: {BY_HAND}" in text and "सीता का बच्चा" in text


# --- no borrowing from other visits ---


def test_no_block_fills_a_blank_from_another_visit(session) -> None:
    home = baby(session)
    mine = visit(session, home, day=3)
    visit(session, home, day=7, fields=FULL)
    visit(session, baby(session, mother="गीता"), day=3, fields=FULL)
    blocks = records(session, mine)
    for key in ("form_line", "diary_line", "history_entry", "next_visit"):
        text = blocks[key].text or ""
        for other in ("3.2", "98.6", "99.1", "दूध पी रहा", "सूखी", "गरम रखने", "गीता"):
            assert other not in text, (key, other)
        assert blocks[key].sources == []


# --- history ---


def test_the_history_entry_is_this_visit_and_links_to_the_baby(session) -> None:
    home = baby(session)
    block = records(session, visit(session, home, fields={"cord": said("नाल सूखी है")}))["history_entry"]
    assert block.text == f"विज़िट दिन 7 · 10 मार्च 2026 को सेव\nनाल: {own('नाल सूखी है')}"
    assert (block.link, block.sources) == (f"/baby/{home.id}", ["cord"])


# --- next visit and follow-ups ---


def test_next_visit_date_comes_from_the_schedule(session) -> None:
    block = records(session, visit(session, baby(session), day=7))["next_visit"]
    # Born 10 March. Day 3 is not saved, but the next visit after day 7 is day 14.
    assert block.text == "विज़िट दिन 14: 24 मार्च 2026\nबाकी काम: ऐप में कोई और काम दर्ज नहीं"


def test_no_next_date_is_said_plainly(session) -> None:
    block = records(session, visit(session, baby(session, days_old=50), day=42))["next_visit"]
    assert block.text == "अगली विज़िट: अगली तारीख तय नहीं\nबाकी काम: ऐप में कोई और काम दर्ज नहीं"


def test_only_this_babys_open_follow_ups_from_this_visit_on_are_listed(session) -> None:
    home, other = baby(session), baby(session)
    row = visit(session, home)

    def follow(home_id, day, note, kind="referral", done=False):
        session.add(FollowUp(household_id=home_id, due_date=date(2026, 3, day), kind=kind, note=note, done=done))

    follow(home.id, 12, "shown")
    follow(home.id, 5, "before this visit")
    follow(home.id, 12, "finished", done=True)
    follow(home.id, 24, "visit day 14", kind="next_visit")
    follow(other.id, 12, "other baby")
    session.commit()
    text = records(session, row)["next_visit"].text
    assert "shown" in text and "12 मार्च 2026" in text
    for hidden in ("before this visit", "finished", "visit day 14", "other baby", "कोई और काम"):
        assert hidden not in text


# --- this month ---


def counted(text: str) -> dict[str, tuple[int, int]]:
    found = {}
    for line in text.splitlines():
        label, colon, numbers = line.rpartition(": ")
        if colon and "→" in numbers:
            before, after = numbers.split("→")
            found[label] = (int(before), int(after))
    return found


def test_the_month_before_and_after_this_visit(session) -> None:
    home, other = baby(session), baby(session)
    visit(session, other, 3, fields=FULL)
    mine = visit(session, home, 7, fields=FULL)
    changes = counted(records(session, mine)["monthly_effect"].text)
    assert changes == {
        "हो चुकी विज़िट": (1, 2),
        "जिन बच्चों की विज़िट हुई": (1, 2),
        "विज़िट जिनमें खतरे का निशान ‘है’ लिखा": (1, 2),
        "विज़िट जिनमें कोई ज़रूरी बात ‘नहीं लिया’": (0, 0),
    }


def test_a_second_visit_to_the_same_baby_does_not_add_a_baby(session) -> None:
    home = baby(session)
    visit(session, home, 3)
    changes = counted(records(session, visit(session, home, 7))["monthly_effect"].text)
    assert changes["हो चुकी विज़िट"] == (1, 2)
    assert changes["जिन बच्चों की विज़िट हुई"] == (1, 1)


def test_the_month_is_the_local_month_the_visit_was_saved(session) -> None:
    home = baby(session, days_old=60)
    visit(session, home, 3, when="2026-02-10T06:00")
    late = visit(session, home, 7, when="2026-02-28T19:00")  # 1 March in India
    text = records(session, late)["monthly_effect"].text
    assert text.startswith("महीना: मार्च 2026")
    assert counted(text)["हो चुकी विज़िट"] == (0, 1)
    assert counted(records(session, late, timezone.utc)["monthly_effect"].text)["हो चुकी विज़िट"] == (1, 2)


def test_leaving_a_visit_out_changes_only_that_count(session) -> None:
    home = baby(session)
    mine = visit(session, home, 7)
    count = lambda **extra: monthly_summary(session, TEST_ASHA_ID, "2026-03", TODAY, load_rules(), IST, **extra)
    assert (count().visits_done, count(exclude_visit_id=mine.id).visits_done) == (1, 0)
    assert count().visits_done == 1  # nothing was changed


# --- one language for the whole page ---

NAMES = ("सीता", "मुन्नी")
UNITS = r"ASHA|PDF|kg|°F|°C"


def ours(block: dict) -> str:
    """Every string we wrote in a block: her quoted words and people's names taken out."""
    parts = [block["title"], block["note"] or "", block["text"] or "", *block["source_labels"]]
    text = re.sub(r"“[^”]*”", "“”", "\n".join(parts))
    for name in NAMES:
        text = text.replace(name, "")
    return text


@pytest.fixture
def both(client, session):
    """One full visit read in each language. Her words are Hindi in one field, Hinglish in one."""
    home = baby(session, name="मुन्नी")
    fields = {**FULL, "cord": said("naal sookhi hai")}
    row = visit(session, home, fields=fields)
    return {lang: client.get(f"/api/visits/{row.id}/records?lang={lang}").json()["blocks"] for lang in ("hi", "en")}


def test_the_english_records_hold_no_devanagari_of_ours(both) -> None:
    for block in both["en"]:
        assert not re.findall(r"[\u0900-\u097F]+", ours(block)), block["key"]


def test_the_hindi_records_hold_no_latin_of_ours(both) -> None:
    for block in both["hi"]:
        text = re.sub(UNITS, "", ours(block))
        if block["key"] == "form_line":
            text = re.sub(r"(?m)^[ABCD]\. ", "", text)  # the form's heading letters
        assert not re.findall(r"[A-Za-z]+", text), block["key"]


def test_every_string_changes_with_the_language_and_her_words_do_not(both) -> None:
    for hindi, english in zip(both["hi"], both["en"]):
        assert hindi["title"] != english["title"]
        assert hindi["text"] != english["text"]
        assert hindi["note"] != english["note"] or hindi["note"] is None
        assert re.findall(r"“[^”]*”", hindi["text"] or "") == re.findall(r"“[^”]*”", english["text"] or "")
    assert "“naal sookhi hai”" in both["hi"][2]["text"] and "“बच्चा दूध पी रहा है”" in both["en"][2]["text"]


def test_dates_units_and_answers_in_english(session) -> None:
    home = baby(session)
    fields = {**FULL, "baby_temperature": {"source": "skipped"}}
    blocks = records(session, visit(session, home, fields=fields), lang="en")
    assert blocks["diary_line"].text.splitlines() == [
        "Date: 10 Mar 2026", "Baby: सीता's baby", "Visit day: 7", "Weight: 3.2 kg", "Temperature: Not taken",
        "Feeding: In your words: “बच्चा दूध पी रहा है”", "Danger signs: Yes",
        "Next visit: Visit day 14, 24 Mar 2026",
    ]
    assert blocks["monthly_effect"].text.startswith("Month: Mar 2026")
    assert "Mother's bleeding: No · In your words" in blocks["history_entry"].text


def test_an_answer_she_chose_does_not_quote_words_that_say_otherwise(session) -> None:
    fields = {"mother_bleeding": said("ब्लीडिंग है", polarity="absent")}
    text = records(session, visit(session, baby(session), fields=fields))["history_entry"].text
    assert "माँ को रक्तस्राव: नहीं (आपने चुना)" in text and "ब्लीडिंग है" not in text


def test_signs_she_added_are_her_words_and_are_marked(session) -> None:
    fields = {"baby_danger_signs": {**said("दूध नहीं पी रहा", polarity="present", ai_sign_words="दूध नहीं पी रहा"),
                                    "added_signs": '["saans tez"]'}}
    row = visit(session, baby(session), fields=fields)
    for lang, tag in (("hi", "आशा ने जोड़ा"), ("en", "added by ASHA")):
        assert f"“दूध नहीं पी रहा”; “saans tez” ({tag})" in records(session, row, lang=lang)["history_entry"].text


def test_an_unknown_language_is_refused_and_hindi_is_the_default(client, session) -> None:
    row = visit(session, baby(session), fields=FULL)
    assert client.get(f"/api/visits/{row.id}/records?lang=fr").status_code == 422
    assert client.get(f"/api/visits/{row.id}/records").json()["blocks"][0]["title"] == "फॉर्म की एंट्री"


def test_the_activity_label_is_the_plain_one(session) -> None:
    row = visit(session, baby(session), fields={"activity": said("हिल रहा है")})
    assert records(session, row)["history_entry"].source_labels == ["बच्चे की हलचल और रोना"]
    assert records(session, row, lang="en")["history_entry"].source_labels == ["Baby's movement and cry"]


# --- the tables the cards show ---


def lines_of(block) -> list:
    return [line for section in block.sections for line in section.lines]


def test_the_copy_text_is_made_from_the_same_lines_the_card_shows(session) -> None:
    row = visit(session, baby(session), fields=FULL)
    for lang in ("hi", "en"):
        for block in records(session, row, lang=lang).values():
            for section in block.sections:
                assert section.heading is None or section.heading in block.text
            for line in lines_of(block):
                if line.compare:
                    assert f"{line.label}: {line.compare[0]} → {line.compare[1]}" in block.text.splitlines()
                    continue
                words = f"{line.words_caption}: {line.words}" if line.words else None
                said = " · ".join(part for part in (line.value, words) if part)
                assert f"{line.label}: {said}" in block.text.splitlines(), (block.key, line.label)
            shown = sum(len(section.lines) + bool(section.heading) + bool(section.columns)
                        for section in block.sections)
            assert len([text for text in block.text.splitlines() if text]) == shown  # nothing extra


def test_the_form_card_has_the_four_headings_and_then_the_app_only_fields(session) -> None:
    row = visit(session, baby(session), fields=FULL)
    block = records(session, row)["form_line"]
    assert [section.heading for section in block.sections] == [
        "A. माँ से पूछो", "B. माँ की जाँच", "C. बच्चे की जाँच", "D. संक्रमण के संकेत और आगे का काम",
        "ऐप में दर्ज, फॉर्म की पंक्ति नहीं",
    ]
    assert [len(section.lines) for section in block.sections[:4]] == [5, 5, 6, 8]
    assert [line.label for line in block.sections[4].lines][:3] == [
        "बच्चे में खतरे के लक्षण (सभी संकेतों का एक जवाब)", "बच्चे की हलचल और रोना",
        "आशा के अनुसार दी गई सलाह",
    ]
    assert block.sections[0].lines[3].label.startswith("4. क्या बच्चे को")
    english = records(session, row, lang="en")["form_line"]
    assert english.sections[0].heading == "A. Ask the mother"
    assert english.sections[1].lines[0].label == "6. Temperature, measure and record"


def test_rows_to_fill_by_hand_are_counted_under_each_heading_and_copied_in_full(session) -> None:
    block = records(session, visit(session, baby(session), fields=FULL))["form_line"]
    for section in block.sections[:4]:
        by_hand = [line for line in section.lines if line.hand]
        assert all(line.value == BY_HAND and line.blank and not line.words for line in by_hand)
        assert section.hand_title == f"इन्हें हाथ से भरो: {len(by_hand)} {'बात' if len(by_hand) == 1 else 'बातें'}"
    assert [sum(line.hand for line in section.lines) for section in block.sections[:4]] == [4, 4, 3, 7]
    assert block.text.count(BY_HAND) == 18
    assert all(not line.hand for line in block.sections[4].lines)


def test_the_app_only_section_lists_only_what_was_saved(session) -> None:
    block = records(session, visit(session, baby(session), fields={"cord": said("नाल सूखी है")}))["form_line"]
    assert [line.label for line in block.sections[-1].lines] == ["नाल"]
    empty = records(session, visit(session, baby(session)))["form_line"]
    assert len(empty.sections) == 4


@pytest.mark.parametrize("age", [13, 14, 20])
def test_a_next_date_today_or_past_is_said_to_be_late(session, age) -> None:
    home = baby(session, days_old=age)
    line = lines_of(records(session, visit(session, home, day=7))["next_visit"])[0]
    due = home.birth_date + timedelta(days=14)
    shown = f"{due.day} मार्च 2026"
    assert line.label == "विज़िट दिन 14"
    assert line.value == (shown if due > TODAY else f"देर हो गई, तारीख {shown}")
    assert (due <= TODAY) == (age >= 14)


def test_the_diary_says_late_too(session) -> None:
    row = visit(session, baby(session, days_old=20), day=7)
    assert "अगली विज़िट: विज़िट दिन 14, देर हो गई, तारीख 14 मार्च 2026" in records(session, row)["diary_line"].text
    english = records(session, row, lang="en")["next_visit"]
    assert lines_of(english)[0].value == "Late, date 14 Mar 2026"


def test_the_month_columns_are_named(session) -> None:
    block = records(session, visit(session, baby(session)))["monthly_effect"]
    assert block.sections[0].columns == ["इस विज़िट के बिना", "इस विज़िट के साथ"]
    assert block.sections[0].lines[0].compare == ["0", "1"]


FIXTURE = Path(__file__).resolve().parents[2] / "frontend" / "src" / "test" / "fixtures" / "records.json"


def test_the_screen_tests_use_what_the_server_really_sends(session) -> None:
    """The screen's language scan reads this file. To remake it after a wording change:
    UPDATE_FIXTURES=1 pytest tests/test_visit_records.py"""
    home = baby(session, name="मुन्नी")
    row = visit(session, home, fields={**FULL, "cord": said("naal sookhi hai")})
    now = {lang: visit_records(session, row, home, TODAY, load_rules(), IST, lang=lang).model_dump(mode="json")
           for lang in ("hi", "en")}
    text = json.dumps(now, ensure_ascii=False, indent=1) + "\n"
    if os.environ.get("UPDATE_FIXTURES"):
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(text, encoding="utf-8")
    assert FIXTURE.read_text(encoding="utf-8") == text
