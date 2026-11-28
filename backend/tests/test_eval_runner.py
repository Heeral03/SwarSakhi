"""P3 C2: the runner, the report and the quote-difference check. Fake client only."""

import json

import pytest

from app.config import get_settings
from app.services.extraction import extract
from app.services.llm_client import ExtractionError
from eval import run_eval
from eval.labels import Label
from eval.metrics import Finding
from eval.quote_diff import explain_missing_quote
from eval.report import extracted
from tests.conftest import FakeClient

# --- why was a quote not found? ---


@pytest.mark.parametrize(
    ("quote", "recap", "category"),
    [
        ("माँ को बुखार", "मां को बुखार नहीं है", "chandrabindu or nukta"),
        ("जरूरत नहीं", "कोई ज़रूरत नहीं है", "chandrabindu or nukta"),
        ("माँ को ज़रूरत", "मां को जरूरत है", "chandrabindu or nukta"),
        ("bachche ka 3.2 kg", "Bachche ka 3.2 وزن kg hai", "script"),
        ("3.2 vajan kg", "Bachche ka 3.2 وزن kg hai", "script"),
        ("बच्चे का weight 3", "बच्चे का वजन 3 है", "script"),
        ("naal geeli hai", "Naal sookhi hai", "other"),
        ("naal sookh", "Naal sookhi hai", "other"),
        ("completely different words", "Naal sookhi hai", "other"),
    ],
)
def test_explain_missing_quote(quote, recap, category) -> None:
    got, detail = explain_missing_quote(quote, recap)
    assert got == category, detail
    assert detail


# --- what the runner needs from the app ---


def test_observer_gets_the_raw_reply_and_whether_it_was_cached(rules, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "LLM_CACHE", True)
    seen = []
    client = FakeClient({"cord": "never said these words"})
    for _ in range(2):
        extract("naal sookhi hai", 3, client, rules, observer=lambda out, cached: seen.append((out.cord.quote, cached)))
    assert seen == [("never said these words", False), ("never said these words", True)]


# --- the runner ---


def label(recap_id="r01", text="Naal sookhi hai. Doodh pee raha hai.") -> dict:
    return {
        "id": recap_id, "setting": "hinglish", "visit_day": 14, "text": text,
        "expected": {"cord": {"sentence": "Naal sookhi hai.", "span": "Naal sookhi"}},
        "expected_gaps": ["feeding"],
    }


class CountingClient(FakeClient):
    """Pretends each call costs tokens and one rate-limit wait."""

    def __init__(self, answers=None, error=None, effort="low") -> None:
        super().__init__(answers, error)
        self.reasoning_effort = effort
        self.reasoning_effort_rejected = False
        self.tokens_used = 0
        self.rate_limit_waits = 0

    def complete(self, *args):
        self.tokens_used += 2700
        self.rate_limit_waits += 1
        return super().complete(*args)


@pytest.fixture
def run(tmp_path, rules, monkeypatch):
    """run(args, answers) -> (exit code, clients by effort, sleeps, report text, results json)"""
    monkeypatch.setattr(run_eval, "load_rules", lambda: rules)

    def _run(args=(), answers=None, labels=None, error=None):
        path = tmp_path / "labels.json"
        path.write_text(json.dumps(labels or [label("r01"), label("r02", "Naal sookhi hai. Ok.")]), encoding="utf-8")
        clients, sleeps = {}, []

        def factory(effort):
            clients[effort] = CountingClient(answers or {"cord": "Naal sookhi hai"}, error, effort)
            return clients[effort]

        report, results = tmp_path / "report.md", tmp_path / "results"
        code = run_eval.main(
            ["--labels", str(path), "--report", str(report), "--results-dir", str(results), *args],
            client_factory=factory, sleep=sleeps.append,
        )
        files = sorted(results.glob("*.json")) if results.exists() else []
        data = json.loads(files[-1].read_text(encoding="utf-8")) if files else None
        return code, clients, sleeps, report.read_text(encoding="utf-8") if report.exists() else "", data

    return _run


def test_a_run_writes_the_report_and_json(run, capsys) -> None:
    code, clients, sleeps, report, data = run(["--effort", "low"])
    assert code == 0
    assert len(clients["low"].calls) == 2
    assert sleeps == [20]  # between the two calls, not after the last one
    (only,) = data["runs"]
    assert only["totals"]["fields"] == {"correct": 2, "expected": 2, "percent": 100.0}
    assert only["calls"] == {
        "calls": 2, "cache_hits": 0, "mean_tokens": 2700, "mean_seconds": only["calls"]["mean_seconds"],
        "max_seconds": only["calls"]["max_seconds"], "rate_limit_waits": 2,
    }
    assert "Draft labels r01-r09 written by Claude" in report
    assert "| r01 | cord | span: Naal sookhi | Naal sookhi hai. |" in report
    out = capsys.readouterr().out
    assert "Estimated tokens: 5,400" in out and "Invented values" in out


def test_the_cache_is_used_by_default_and_cached_calls_do_not_sleep(run) -> None:
    run(["--effort", "low"])
    code, clients, sleeps, _, data = run(["--effort", "low"])
    assert (code, len(clients["low"].calls), sleeps) == (0, 0, [])
    assert (data["runs"][-1]["calls"]["calls"], data["runs"][-1]["calls"]["cache_hits"]) == (0, 2)


def test_no_cache_calls_again(run) -> None:
    run(["--effort", "low", "--no-cache"])
    _, clients, _, _, _ = run(["--effort", "low", "--no-cache", "--sleep", "3"])
    assert len(clients["low"].calls) == 2


def test_ids_and_sleep(run) -> None:
    _, clients, sleeps, report, _ = run(["--ids", "r02", "--sleep", "7"])
    assert len(clients["low"].calls) == 1 and sleeps == [] and "| r01 |" not in report
    with pytest.raises(SystemExit):
        run(["--ids", "r99"])


def test_compare_runs_both_efforts_and_shows_them_side_by_side(run, capsys) -> None:
    code, clients, sleeps, report, data = run(["--compare", "--sleep", "5"])
    assert code == 0 and sorted(clients) == ["low", "medium"]
    assert [r["effort"] for r in data["runs"]] == ["low", "medium"]
    assert sleeps == [5, 5, 5]
    assert "| Metric | low | medium |" in report
    assert "Estimated tokens: 10,800" in capsys.readouterr().out


def test_too_big_a_run_stops_before_any_call(run, capsys) -> None:
    many = [label(f"r{n:02d}", f"Naal sookhi hai. Baat {n}.") for n in range(1, 24)]  # 23 x 2 x 2700
    code, clients, _, report, data = run(["--compare"], labels=many)
    assert code == 2 and clients == {} and report == "" and data is None
    assert "124,200" in capsys.readouterr().out


def test_invented_values_give_exit_code_1(run, monkeypatch) -> None:
    real = run_eval.score_case

    def with_invention(lab: Label, result, rules):
        score = real(lab, result, rules)
        score.invented.append(Finding(lab.id, "cord", "q", "made up", "x", "text is not in the recap"))
        return score

    monkeypatch.setattr(run_eval, "score_case", with_invention)
    code, _, _, report, data = run()
    assert code == 1 and data["runs"][0]["totals"]["invented"] == 2 and "made up" in report


def test_a_failed_call_is_reported_and_not_scored_as_success(run) -> None:
    code, _, _, report, data = run(error=ExtractionError("boom"))
    assert code == 2
    assert [f["id"] for f in data["runs"][0]["failed"]] == ["r01", "r02"]
    assert data["runs"][0]["totals"]["recaps"] == 0 and "INCOMPLETE" in report


def test_cleared_quotes_are_listed_with_the_reason(run) -> None:
    _, _, _, report, data = run(["--ids", "r01"], answers={"cord": "naal sookhi", "feeding": "dudh pee raha"})
    (cleared,) = data["runs"][0]["cleared"]
    assert (cleared["recap_id"], cleared["field"], cleared["quote"]) == ("r01", "feeding", "dudh pee raha")
    assert cleared["category"] == "other" and "dudh pee raha" in report


def test_wrong_lines_come_before_correct_ones(run) -> None:
    bad = label("r01")
    bad["expected"]["feeding"] = {"sentence": "Doodh pee raha hai."}
    bad["expected_gaps"] = []
    _, _, _, report, _ = run(labels=[bad], answers={"cord": "Naal sookhi hai", "feeding": "Naal sookhi hai"})
    table = report[report.index("### Every field") :]
    assert table.index("| silent wrong (") < table.index("| correct |")


@pytest.mark.parametrize(
    ("line", "shown"),
    [
        ({"is_number": True, "number": "3.2", "value": "Vajan 3.2 kilo."}, "3.2 (shown: Vajan 3.2 kilo.)"),
        ({"is_number": True, "number": None, "value": "bukhar nahi"}, "no number (shown: bukhar nahi)"),
        ({"is_number": False, "number": None, "value": "Naal sookhi."}, "Naal sookhi."),
        ({"is_number": False, "number": None, "value": "bleeding nahi", "polarity": "absent"}, "bleeding nahi [absent]"),
        ({"is_number": False, "number": None, "value": None, "status": "cleared"}, "(cleared)"),
    ],
)
def test_how_an_extracted_value_is_written(line, shown) -> None:
    assert extracted({"status": "verified_exact", "polarity": None} | line) == shown


def test_invalid_labels_stop_the_run(run, capsys) -> None:
    broken = label()
    broken["expected"]["cord"]["sentence"] = "not in the text"
    code, clients, _, _, _ = run(labels=[broken])
    assert code == 2 and clients == {}
