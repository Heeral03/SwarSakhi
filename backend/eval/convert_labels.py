"""Convert an old-format label file. Run from backend/:

    python -m eval.convert_labels old.json new.json

Nothing is overwritten. Fill in the sentences and polarities it lists, then check the
result with: python -m eval.labels new.json
"""

import argparse
import json
import sys
from pathlib import Path

from eval.labels import LabelError, convert_old, read_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert old eval labels to the new format.")
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    if args.target.exists():
        print(f"{args.target} already exists; choose a new name.", file=sys.stderr)
        return 1
    try:
        old = read_json(args.source)
    except LabelError as error:
        print(error, file=sys.stderr)
        return 1
    if not isinstance(old, list) or not all(isinstance(entry, dict) for entry in old):
        print("The old file must hold a JSON list of recaps.", file=sys.stderr)
        return 1
    converted, notes = [], []
    for entry in old:
        new, entry_notes = convert_old(entry)
        converted.append(new)
        notes += entry_notes
    args.target.write_text(json.dumps(converted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(converted)} recap(s) to {args.target}. Still to do:")
    print("\n".join(f"  {note}" for note in notes) or "  nothing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
