"""Turns eval results into a Markdown report and a side-by-side totals table. Plain text work."""

VERDICT_ORDER = ["silent wrong", "wrong", "partial", "silent missed", "missed", "correct"]


def _cell(text: object) -> str:
    return str(text if text not in (None, "") else "-").replace("|", "\\|").replace("\n", " ⏎ ")


def _table(header: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return out + ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]


def _ratio(part: dict, key: str = "correct") -> str:
    percent = "n/a" if part["percent"] is None else f"{part['percent']}%"
    return f"{part[key]}/{part['expected']} ({percent})"


def total_rows(run: dict) -> list[tuple[str, str]]:
    totals, calls, lines = run["totals"], run["calls"], run["lines"]
    verdicts = {v: sum(line["verdict"] == v for line in lines) for v in VERDICT_ORDER}
    cut = sum(any(r.startswith("cut words") for r in line["reasons"]) for line in lines)
    unflagged = sum(x["verdict"] == "partial" and not (x["warnings"] or x["gaps"]) for x in lines)
    show = lambda value: "-" if value is None else str(value)  # noqa: E731
    return [
        ("Recaps scored / failed", f"{totals['recaps']} / {len(run['failed'])}"),
        ("Invented values (must be 0)", str(totals["invented"])),
        ("Fields correct (metric 2)", _ratio(totals["fields"])),
        ("... of those, text cut that changes meaning", str(cut)),
        ("Lines with verdict 'correct'", str(verdicts["correct"])),
        ("Partial (some labeled danger signs left out)", str(verdicts["partial"])),
        ("... of those, with no flag", str(unflagged)),
        ("Gaps caught", _ratio(totals["gaps"], "caught")),
        ("SILENT WRONG", str(totals["silent_wrong"])),
        ("SILENT MISSED", str(totals["silent_missed"])),
        ("Wrong, but flagged", str(verdicts["wrong"])),
        ("Missed, but flagged", str(verdicts["missed"])),
        ("False flags", str(totals["false_flags"])),
        ("API calls / cache hits", f"{calls['calls']} / {calls['cache_hits']}"),
        ("Mean tokens per call", show(calls["mean_tokens"])),
        ("Seconds per call, mean / max", f"{show(calls['mean_seconds'])} / {show(calls['max_seconds'])}"),
        ("429 waits", str(calls["rate_limit_waits"])),
    ]


def totals_table(runs: list[dict]) -> list[str]:
    columns = [dict(total_rows(run)) for run in runs]
    return _table(["Metric", *(run["effort"] for run in runs)],
                  [[name, *(c[name] for c in columns)] for name in columns[0]])


def console_totals(runs: list[dict]) -> str:
    columns = [dict(total_rows(run)) for run in runs]
    names = list(columns[0])
    width = max(map(len, names))
    head = f"{'Metric':<{width}}  " + "  ".join(f"{r['effort']:>16}" for r in runs)
    return "\n".join([head, "-" * len(head)] + [
        f"{n:<{width}}  " + "  ".join(f"{c[n]:>16}" for c in columns) for n in names])


def extracted(line: dict) -> str:
    if line["status"] != "verified_exact":
        return f"({line['status']})"
    if line["is_number"]:
        shown = f"{line['number'] or 'no number'} (shown: {line['value']})"
    else:
        shown = line["value"] or "-"
    return f"{shown} [{line['polarity']}]" if line["polarity"] else shown


def _flags(line: dict) -> str:
    return ", ".join([*line["warnings"], *(f"gap:{g}" for g in line["gaps"])])


def _verdict_cell(line: dict) -> str:
    detail = "; ".join([*line["reasons"], *([line["note"]] if line["note"] else [])])
    return f"{line['verdict']} ({detail})" if detail else line["verdict"]


def sorted_lines(lines: list[dict]) -> list[dict]:
    return sorted(lines, key=lambda x: (VERDICT_ORDER.index(x["verdict"]), x["recap_id"], x["field"]))


def _run_section(run: dict) -> list[str]:
    out = [f"## Effort: {run['effort']}", ""]
    sent = run["effort_sent"] or "not sent (rejected or empty)"
    out += [f"reasoning_effort sent to the API: {sent}", ""]
    if run["failed"]:
        out += ["**INCOMPLETE: these recaps failed and are not in any number above.**", ""]
        out += _table(["Recap", "Error"], [[f["id"], f["error"]] for f in run["failed"]]) + [""]
    out += ["### Invented values", ""]
    out += (_table(["Recap", "Field", "Value", "Quote", "Why"],
                   [[f["recap_id"], f["field"], f["value"], f["quote"], f["detail"]] for f in run["invented"]])
            if run["invented"] else ["None."]) + [""]
    out += ["### Every field", "", "Worst first. Read every `correct` line against the recap.", ""]
    out += _table(
        ["Recap", "Field", "Label", "Extracted", "Warnings and gaps", "Verdict"],
        [[x["recap_id"], x["field"], x["label"], extracted(x), _flags(x), _verdict_cell(x)]
         for x in sorted_lines(run["lines"])],
    ) + [""]
    out += ["### Expected gaps", ""]
    out += _table(["Recap", "Expected missing", "Caught"],
                  [[g["recap_id"], g["field"], "yes" if g["caught"] else "NO"] for g in run["gaps"]]) + [""]
    out += ["### False flags", ""]
    out += (_table(["Recap", "Field", "Flags"],
                   [[f["recap_id"], f["field"], f["detail"]] for f in run["false_flags"]])
            if run["false_flags"] else ["None."]) + [""]
    out += ["### Cleared with quote_not_found", ""]
    out += (_table(["Recap", "Field", "Model's quote", "Difference", "Detail"],
                   [[c["recap_id"], c["field"], c["quote"], c["category"], c["detail"]] for c in run["cleared"]])
            if run["cleared"] else ["None."]) + [""]
    return out


def _rescored_note(meta: dict) -> list[str]:
    if not meta.get("rescored_from"):
        return []
    return [
        f"- **Re-scored** on {meta['rescored_at']} from `{meta['rescored_from']}` with the current scorer.",
        "  No API calls: the saved run's replies were read from the local cache and checked against",
        "  the saved answers. Calls, tokens, seconds and 429 waits are from the original run.", "",
    ]


def render(meta: dict, runs: list[dict]) -> str:
    out = [
        "# Eval results", "",
        "> Draft labels r01-r09 written by Claude; to be reviewed by the author before the numbers are used.", "",
        f"- Run: {meta['time']} | model: {meta['model']} | recaps: {', '.join(meta['ids'])}",
        f"- Cache: {'on' if meta['cache'] else 'off'} | prompt {meta['prompt_hash'][:12]} | rules {meta['rules_hash'][:12]}",
        "- Small sample of invented recaps from one speaker, one run per setting. The model's answers can vary",
        "  between runs. These numbers say nothing about clinical safety.",
        "- Scored by plain code (`backend/eval/metrics.py`). No AI judges anything.", "",
        *_rescored_note(meta),
        "## Totals", "",
        *totals_table(runs), "",
        "Metric 2 can count a field correct that is also listed as silent wrong, when its text cut words",
        "that change the meaning. The verdict column in each table is the stricter reading.", "",
        "`partial`: the danger-sign box holds only some of the signs in the label. It is not in",
        "'Fields correct', SILENT WRONG or 'Wrong, but flagged'. A flag on such a field does not",
        "say that a sign is left out.", "",
    ]
    keys = sorted({k for run in runs for k in run["totals"]["per_field"]})
    out += ["## Fields correct, by field", ""]
    out += _table(["Field", *(r["effort"] for r in runs)], [
        [key, *(_ratio(r["totals"]["per_field"][key]) if key in r["totals"]["per_field"] else "-" for r in runs)]
        for key in keys]) + [""]
    settings = sorted({k for run in runs for k in run["totals"]["by_setting"]})
    out += ["## Fields correct, by setting", ""]
    out += _table(["Setting", *(r["effort"] for r in runs)], [
        [s, *(_ratio(r["totals"]["by_setting"][s]) if s in r["totals"]["by_setting"] else "-" for r in runs)]
        for s in settings]) + [""]
    for run in runs:
        out += _run_section(run)
    return "\n".join(out).rstrip() + "\n"
