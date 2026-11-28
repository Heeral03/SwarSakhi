"""Manual test with the real LLM. Run from backend/:

    python -m scripts.try_extract recap.txt --visit-day 3
    echo "naal sookhi hai" | python -m scripts.try_extract

Use invented recaps only. The text is sent to the LLM provider.
"""

import argparse
import logging
import sys
from pathlib import Path

from app.services.extraction import extract
from app.services.llm_client import ExtractionError, RateLimited, get_llm_client


def main() -> int:
    parser = argparse.ArgumentParser(description="Run extraction on one invented recap.")
    parser.add_argument("file", nargs="?", help="recap file; stdin when omitted")
    parser.add_argument("--visit-day", type=int, default=3)
    args = parser.parse_args()
    recap = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    if not recap.strip():
        print("The recap is empty.", file=sys.stderr)
        return 1

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    client = get_llm_client()
    try:
        result = extract(recap, args.visit_day, client)
    except (ExtractionError, RateLimited) as exc:
        print(f"Failed: {exc}", file=sys.stderr)
        return 1

    rows = [("field", "status", "quote", "value", "shown", "warnings")]
    rows += [
        (
            f.id,
            f.status,
            f.quote or "-",
            f.value or "-",
            "(= value)" if f.value and f.display_text == f.value else f.display_text or "-",
            ", ".join(f.warnings) or f.reason or "-",
        )
        for f in result.fields
    ]
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    for row in rows:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())
    print("\ngaps:", ", ".join(f"{g.field_key} ({g.kind})" for g in result.gaps) or "none")
    if client.requests_sent:
        effort = client.reasoning_effort or ("rejected by the API" if client.reasoning_effort_rejected else "not sent")
        print(f"API requests: {client.requests_sent}; JSON mode used: {client.json_mode}; reasoning_effort: {effort}")
    else:
        print("API requests: 0 (answered from the cache)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
