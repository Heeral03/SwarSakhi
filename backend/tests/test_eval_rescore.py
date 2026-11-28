"""P3E: re-scoring a saved run from the cached replies. It must never call the API."""

import json

import pytest

from app.config import get_settings
from app.services import llm_cache
from eval import rescore, run_eval
from tests.conftest import FakeClient

LABELS = [
    {
        "id": "r01", "setting": "hinglish", "visit_day": 14, "text": "Naal sookhi hai. Doodh pee raha hai.",
        "expected": {"cord": {"sentence": "Naal sookhi hai."}}, "expected_gaps": ["feeding"],
    }
]


@pytest.fixture
def saved(tmp_path, rules, monkeypatch):
    """A finished run on disk, with its reply in the (throwaway) cache."""
    monkeypatch.setattr(run_eval, "load_rules", lambda: rules)
    monkeypatch.setattr(rescore, "load_rules", lambda: rules)
    monkeypatch.setattr(get_settings(), "LLM_CACHE", True)
    labels = tmp_path / "labels.json"
    labels.write_text(json.dumps(LABELS), encoding="utf-8")

    def factory(effort):
        client = FakeClient({"cord": "Naal sookhi hai"})
        client.model, client.reasoning_effort = get_settings().LLM_MODEL, effort
        return client

    code = run_eval.main(
        ["--labels", str(labels), "--report", str(tmp_path / "first.md"),
         "--results-dir", str(tmp_path / "results"), "--effort", "low"],
        client_factory=factory, sleep=lambda _: None,
    )
    assert code == 0
    (results,) = (tmp_path / "results").glob("*.json")
    report = tmp_path / "again.md"
    args = [str(results), "--labels", str(labels), "--report", str(report)]
    return results, report, args


def test_it_rescores_without_a_call_and_keeps_the_call_numbers(saved, capsys) -> None:
    results, report, args = saved
    before = results.read_text(encoding="utf-8")
    assert rescore.main(args) == 0

    assert results.read_text(encoding="utf-8") == before  # the saved run is never changed
    again = json.loads(results.with_name(f"{results.stem}-rescored.json").read_text(encoding="utf-8"))
    old = json.loads(before)
    assert again["runs"][0]["calls"] == old["runs"][0]["calls"]  # not "0 calls, 1 cache hit"
    assert again["runs"][0]["lines"] == old["runs"][0]["lines"]
    assert again["meta"]["time"] == old["meta"]["time"]
    assert again["meta"]["rescored_from"] == results.name
    text = report.read_text(encoding="utf-8")
    assert "Re-scored" in text and "No API calls" in text and results.name in text
    assert "before" in capsys.readouterr().out


def test_a_missing_cached_reply_stops_and_writes_nothing(saved, capsys) -> None:
    results, report, args = saved
    for cached in llm_cache.CACHE_DIR.glob("*.json"):
        cached.unlink()
    assert rescore.main(args) == 2
    assert "new API call" in capsys.readouterr().err
    assert not report.exists() and list(results.parent.glob("*-rescored.json")) == []


@pytest.mark.parametrize("what", ["value", "quote", "warnings"])
def test_an_answer_that_differs_from_the_saved_one_stops(saved, capsys, what) -> None:
    results, report, args = saved
    data = json.loads(results.read_text(encoding="utf-8"))
    data["runs"][0]["lines"][0][what] = ["x"] if what == "warnings" else "something else"
    results.write_text(json.dumps(data), encoding="utf-8")
    assert rescore.main(args) == 2
    assert "differ" in capsys.readouterr().err and not report.exists()


@pytest.mark.parametrize("what", ["prompt_hash", "rules_hash"])
def test_a_changed_prompt_or_rules_stops(saved, capsys, what) -> None:
    results, report, args = saved
    data = json.loads(results.read_text(encoding="utf-8"))
    data["meta"][what] = "0" * 64
    results.write_text(json.dumps(data), encoding="utf-8")
    assert rescore.main(args) == 2
    assert what in capsys.readouterr().err and not report.exists()
