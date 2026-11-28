"""Score a saved run again with the current scorer. Never calls the API. Run from backend/:

    python -m eval.rescore eval/results/<run>.json

A results file keeps the checked answers, not the model's raw replies. So the replies are
read from the local LLM cache, run through the app again, and compared with the saved
answers. If a reply is not cached, or anything differs, it stops and writes nothing.

Writes <run>-rescored.json beside the saved file (which is not changed) and the report.
Exit code: 0 done, 2 stopped.
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

from app.config import get_settings
from app.services.extraction import build_system_prompt
from app.services.llm_cache import rules_hash
from app.services.rules import load_rules
from eval import report as reporting
from eval.labels import DEFAULT_PATH, LabelError, load_labels
from eval.run_eval import REPORT_PATH, _Pacer, run_effort

# What the app answered, and the label it was scored against. Verdicts may change; these may not.
SAME = ("label", "value", "number", "polarity", "quote", "status", "warnings", "gaps")


class NeedsApiCall(Exception):
    pass


class CacheOnlyClient:
    """Has no way to reach the API: a reply that is not cached stops the re-score."""

    def __init__(self, model: str, reasoning_effort: str | None) -> None:
        self.model, self.reasoning_effort = model, reasoning_effort

    def complete(self, *_args):
        raise NeedsApiCall("a reply is not in the cache, so this would need a new API call")


class Stop(Exception):
    pass


def _answers(lines: list[dict]) -> dict:
    return {(x["recap_id"], x["field"]): {key: x[key] for key in SAME} for x in lines}


def _rescore(saved: dict, labels_path: Path) -> list[dict]:
    meta, rules = saved["meta"], load_rules()
    current = {
        "prompt_hash": hashlib.sha256(build_system_prompt(rules).encode("utf-8")).hexdigest(),
        "rules_hash": rules_hash(rules),
    }
    for name, value in current.items():
        if meta[name] != value:
            raise Stop(f"{name} has changed since the saved run")
    by_id = {label.id: label for label in load_labels(labels_path, rules)}
    if missing := [i for i in meta["ids"] if i not in by_id]:
        raise Stop(f"no label for: {', '.join(missing)}")

    get_settings().LLM_CACHE = True
    runs = []
    for old in saved["runs"]:
        if old["failed"]:
            raise Stop("the saved run has failed recaps")
        client = CacheOnlyClient(meta["model"], old["effort_sent"])
        new = run_effort(old["effort"], [by_id[i] for i in meta["ids"]], client, rules, _Pacer(0, lambda _: None))
        before, after = _answers(old["lines"]), _answers(new["lines"])
        shared = before.keys() & after.keys()
        if before.keys() != after.keys() or any(before[k] != after[k] for k in shared):
            odd = sorted(before.keys() ^ after.keys()) + sorted(k for k in shared if before[k] != after[k])
            raise Stop(f"the answers or labels differ from the saved run: {odd}")
        runs.append(new | {"calls": old["calls"]})  # what the original run cost
    return runs


def _totals_diff(old: list[dict], new: list[dict]) -> str:
    out = []
    for before, after in zip(old, new):
        rows = dict(reporting.total_rows(before))
        out += [f"\nTotals, effort {after['effort']} (* = changed)",
                f"  {'Metric':<46} {'before':>16} {'after':>16}"]
        out += [f"{'*' if rows[name] != value else ' '} {name:<46} {rows[name]:>16} {value:>16}"
                for name, value in reporting.total_rows(after)]
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Re-score a saved eval run without any API call.")
    parser.add_argument("results", type=Path)
    parser.add_argument("--labels", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    args = parser.parse_args(argv)

    saved = json.loads(args.results.read_text(encoding="utf-8"))
    try:
        runs = _rescore(saved, args.labels)
    except (Stop, NeedsApiCall, LabelError) as problem:
        print(f"Stopped, nothing written: {problem}", file=sys.stderr)
        return 2

    meta = saved["meta"] | {
        "rescored_from": args.results.name,
        "rescored_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    out = args.results.with_name(f"{args.results.stem}-rescored.json")
    out.write_text(json.dumps({"meta": meta, "runs": runs}, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    args.report.write_text(reporting.render(meta, runs), encoding="utf-8")
    print(_totals_diff(saved["runs"], runs))
    print(f"\nReport:  {args.report}\nResults: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
