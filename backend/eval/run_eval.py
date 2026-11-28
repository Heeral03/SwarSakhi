"""Run the real pipeline over the labeled recaps and score it. Run from backend/:

    python -m eval.run_eval [--compare] [--effort low|medium] [--ids r01,r03] [--no-cache] [--sleep 20]

Writes docs/eval_results.md and eval/results/<timestamp>.json.
Exit code: 0 done, 1 invented values were found, 2 nothing or only part could be run.
"""

import argparse
import hashlib
import json
import logging
import sys
import time
from collections.abc import Callable
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from app.config import get_settings
from app.services.extraction import build_system_prompt, extract
from app.services.llm_cache import rules_hash
from app.services.llm_client import ExtractionError, LLMClient, RateLimited
from app.services.rules import load_rules
from eval import report as reporting
from eval.labels import DEFAULT_PATH, Label, LabelError, load_labels
from eval.metrics import CallRecord, score_case, summarize_calls, totals
from eval.quote_diff import explain_missing_quote

TOKENS_PER_CALL = 2700
MAX_ESTIMATED_TOKENS = 120_000  # the daily limit is 200,000
EFFORTS = ("low", "medium")

BACKEND = Path(__file__).resolve().parents[1]
REPORT_PATH = BACKEND.parent / "docs" / "eval_results.md"
RESULTS_DIR = BACKEND / "eval" / "results"

ClientFactory = Callable[[str | None], LLMClient]


def default_client(effort: str | None) -> LLMClient:
    settings = get_settings()
    return LLMClient(
        api_key=settings.LLM_API_KEY, base_url=settings.LLM_BASE_URL, model=settings.LLM_MODEL,
        reasoning_effort=effort,
    )


class _Pacer:
    """Waits before a call when the call before it used the API."""

    def __init__(self, seconds: float, sleep: Callable[[float], None]) -> None:
        self.seconds, self.sleep, self.owed = seconds, sleep, False

    def before_call(self) -> None:
        if self.owed and self.seconds > 0:
            self.sleep(self.seconds)
        self.owed = False


def run_effort(
    effort: str | None, labels: list[Label], client: LLMClient, rules: dict, pacer: _Pacer
) -> dict:
    scores, records, lines, cleared, failed, gaps = [], [], [], [], [], []
    for label in labels:
        pacer.before_call()
        seen: dict = {}
        tokens_before = getattr(client, "tokens_used", 0)
        waits_before = getattr(client, "rate_limit_waits", 0)
        started = time.monotonic()
        try:
            result = extract(
                label.text, label.visit_day, client, rules,
                observer=lambda output, cached: seen.update(output=output, cached=cached),
            )
        except (ExtractionError, RateLimited) as error:
            failed.append({"id": label.id, "error": str(error)})
            pacer.owed = True
            print(f"  [{effort}] {label.id}: FAILED: {error}", flush=True)
            continue
        cached = seen["cached"]
        pacer.owed = not cached
        tokens = getattr(client, "tokens_used", 0) - tokens_before
        records.append(CallRecord(
            tokens=None if cached or not tokens else tokens,
            seconds=time.monotonic() - started,
            rate_limit_waits=getattr(client, "rate_limit_waits", 0) - waits_before,
            cached=cached,
        ))
        score = score_case(label, result, rules)
        scores.append(score)
        lines += [asdict(line) for line in score.lines]
        gaps += [{"recap_id": label.id, "field": k, "caught": k in score.gaps_caught} for k in score.gaps_expected]
        for item in result.fields:
            if item.reason == "quote_not_found":
                quote = getattr(seen["output"], item.id).quote
                category, detail = explain_missing_quote(quote, label.text)
                cleared.append({"recap_id": label.id, "field": item.id, "quote": quote,
                                "category": category, "detail": detail})
        print(f"  [{effort}] {label.id}: {'cache' if cached else f'{tokens} tokens'}", flush=True)

    def cases(name: str) -> list[dict]:
        return [asdict(finding) for score in scores for finding in getattr(score, name)]

    return {
        "effort": effort or "none",
        "effort_sent": getattr(client, "reasoning_effort", None),
        "totals": totals(scores),
        "calls": summarize_calls(records),
        "lines": lines,
        "gaps": gaps,
        "invented": cases("invented"),
        "silent_wrong": cases("silent_wrong"),
        "silent_missed": cases("silent_missed"),
        "false_flags": cases("false_flags"),
        "cleared": cleared,
        "failed": failed,
    }


def _print_lists(run: dict) -> None:
    print(f"\n=== effort {run['effort']} ===")
    for title, verdict in (("SILENT WRONG", "silent wrong"), ("SILENT MISSED", "silent missed")):
        found = [x for x in reporting.sorted_lines(run["lines"]) if x["verdict"] == verdict]
        print(f"\n{title} ({len(found)})")
        for x in found:
            print(f"  {x['recap_id']} {x['field']}\n    label:     {x['label']}")
            print(f"    extracted: {reporting.extracted(x)}")
            if x["quote"]:
                print(f"    quote:     {x['quote']}")
            print(f"    why:       {'; '.join(x['reasons'])}")
    partial = [x for x in reporting.sorted_lines(run["lines"]) if x["verdict"] == "partial"]
    print(f"\nPARTIAL ({len(partial)})")
    for x in partial:
        print(f"  {x['recap_id']} {x['field']}\n    extracted: {reporting.extracted(x)}")
        print(f"    why:       {'; '.join(x['reasons'])}")
    print(f"\nCLEARED quote_not_found ({len(run['cleared'])})")
    for c in run["cleared"]:
        print(f"  {c['recap_id']} {c['field']}: quote {c['quote']!r}\n    {c['category']}: {c['detail']}")
    if run["invented"]:
        print(f"\nINVENTED ({len(run['invented'])})")
        for f in run["invented"]:
            print(f"  {f['recap_id']} {f['field']}: {f['value']!r} ({f['detail']})")


def main(
    argv: list[str] | None = None,
    *,
    client_factory: ClientFactory = default_client,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    parser = argparse.ArgumentParser(description="Evaluate extraction on the labeled recaps.")
    parser.add_argument("--no-cache", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--effort", choices=EFFORTS, help="default: LLM_REASONING_EFFORT")
    group.add_argument("--compare", action="store_true", help="run low and medium side by side")
    parser.add_argument("--ids", help="comma-separated recap ids")
    parser.add_argument("--sleep", type=float, default=20.0, help="seconds after each uncached call")
    parser.add_argument("--labels", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--report", type=Path, default=REPORT_PATH)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)

    rules = load_rules()
    try:
        labels = load_labels(args.labels, rules)  # validated before every eval
    except LabelError as error:
        print(f"The labels are not valid:\n{error}", file=sys.stderr)
        return 2
    if args.ids:
        wanted = [x.strip() for x in args.ids.split(",") if x.strip()]
        if unknown := set(wanted) - {label.id for label in labels}:
            parser.error(f"not a labeled recap: {', '.join(sorted(unknown))}")
        labels = [label for label in labels if label.id in wanted]
    if not labels:
        print("There are no labeled recaps to run.", file=sys.stderr)
        return 2

    settings = get_settings()
    efforts = list(EFFORTS) if args.compare else [args.effort or settings.LLM_REASONING_EFFORT or None]
    calls = len(labels) * len(efforts)
    estimate = calls * TOKENS_PER_CALL
    print(f"{len(labels)} recaps x {len(efforts)} setting(s) = up to {calls} calls. "
          f"Estimated tokens: {estimate:,} (about {TOKENS_PER_CALL:,} per call; limit for a run "
          f"{MAX_ESTIMATED_TOKENS:,}, daily limit 200,000).")
    if estimate > MAX_ESTIMATED_TOKENS:
        print("Stopped: the estimate is above the limit. Use --ids or one effort.")
        return 2

    settings.LLM_CACHE = not args.no_cache
    pacer = _Pacer(args.sleep, sleep)
    runs = [run_effort(e, labels, client_factory(e), rules, pacer) for e in efforts]

    now = datetime.now()
    meta = {
        "time": now.strftime("%Y-%m-%d %H:%M"),
        "model": settings.LLM_MODEL,
        "ids": [label.id for label in labels],
        "cache": not args.no_cache,
        "prompt_hash": hashlib.sha256(build_system_prompt(rules).encode("utf-8")).hexdigest(),
        "rules_hash": rules_hash(rules),
        "estimated_tokens": estimate,
    }
    args.results_dir.mkdir(parents=True, exist_ok=True)
    results_path = args.results_dir / f"{now.strftime('%Y%m%d-%H%M%S')}.json"
    results_path.write_text(json.dumps({"meta": meta, "runs": runs}, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(reporting.render(meta, runs), encoding="utf-8")

    print("\n" + reporting.console_totals(runs))
    for run in runs:
        _print_lists(run)
    print(f"\nReport:  {args.report}\nResults: {results_path}")
    if any(run["invented"] for run in runs):
        print("EXIT 1: invented values were found.")
        return 1
    if any(run["failed"] for run in runs):
        print("EXIT 2: some recaps failed, so the totals are incomplete.")
        return 2
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    sys.exit(main())
