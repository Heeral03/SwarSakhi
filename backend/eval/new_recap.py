"""Add a label stub for a dictated recap. No AI call. Run from backend/:

    python -m eval.new_recap recap.txt --visit-day 3
    python -m eval.new_recap --visit-day 7          # paste the text, then Ctrl+D

Use invented recaps only: the label file is committed to git.
"""

import argparse
import json
import sys
from pathlib import Path

from app.services.rules import field_specs, load_rules
from app.services.sentences import split_sentences
from eval.labels import DEFAULT_PATH, LabelError, guess_setting, read_json, required_fields


def numbered_sentences(text: str) -> list[tuple[int, str]]:
    """The sentences exactly as the app splits them."""
    return [(n, text[a:b].strip()) for n, (a, b) in enumerate(split_sentences(text), start=1)]


def add_stub(
    path: Path, text: str, *, visit_day: int, setting: str | None = None, recap_id: str | None = None
) -> dict:
    """Append an unfilled label to the file. Existing entries are never changed."""
    entries = read_json(path) if path.exists() else []
    if not isinstance(entries, list):
        raise LabelError([f"{path} must hold a JSON list"])
    used = {entry.get("id") for entry in entries if isinstance(entry, dict)}
    if recap_id is None:
        recap_id = next(f"r{n:02d}" for n in range(1, len(used) + 2) if f"r{n:02d}" not in used)
    elif recap_id in used:
        raise LabelError([f"id {recap_id} is already in {path}"])
    text = text.strip()
    stub = {
        "id": recap_id,
        "setting": setting or guess_setting(text),
        "visit_day": visit_day,
        "text": text,
        "expected": {},
        "expected_gaps": [],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps([*entries, stub], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
    return stub


def main() -> int:
    parser = argparse.ArgumentParser(description="Add a label stub for one recap.")
    parser.add_argument("file", nargs="?", help="recap text file; stdin when omitted")
    parser.add_argument("--visit-day", type=int, required=True)
    parser.add_argument("--setting", choices=["hinglish", "hindi"], help="guessed from the script if omitted")
    parser.add_argument("--id", dest="recap_id")
    parser.add_argument("--labels", type=Path, default=DEFAULT_PATH)
    args = parser.parse_args()

    rules = load_rules()
    days = sorted({d for values in rules["visit_days"].values() for d in values})
    if args.visit_day not in days:
        print(f"--visit-day must be one of {days}", file=sys.stderr)
        return 1
    text = Path(args.file).read_text(encoding="utf-8") if args.file else sys.stdin.read()
    if not text.strip():
        print("The recap is empty.", file=sys.stderr)
        return 1
    try:
        stub = add_stub(args.labels, text, visit_day=args.visit_day, setting=args.setting, recap_id=args.recap_id)
    except LabelError as error:
        print(error, file=sys.stderr)
        return 1

    print(f"Added {stub['id']} ({stub['setting']}, visit day {stub['visit_day']}) to {args.labels}\n")
    print("Sentences, as the app splits them (copy them exactly into \"sentence\"):")
    for number, sentence in numbered_sentences(stub["text"]):
        print(f"  {number}. {sentence}")
    required = required_fields(rules, args.visit_day)
    yes_no = set(rules["polarity_fields"])
    print("\nField ids (* = required on this day):")
    for spec in field_specs(rules):
        extra = " [number]" if spec.kind == "number" else " [polarity]" if spec.id in yes_no else ""
        print(f"  {'*' if spec.id in required else ' '} {spec.id}{extra}")
    print("\nPut each field that was SAID in \"expected\", and each * field that was NOT said in")
    print("\"expected_gaps\". Then check with: python -m eval.labels")
    return 0


if __name__ == "__main__":
    sys.exit(main())
