"""Extract a work-order JSON object from an issue body or raw input.

Accepts either raw JSON or text containing a ```json fenced block (the issue
form format). Writes the parsed object, re-serialized, to the output path so
downstream steps never interpolate untrusted text into shell commands.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

FENCE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)


def extract(text: str) -> dict:
    candidates = FENCE.findall(text) or [text]
    errors = []
    for candidate in candidates:
        try:
            value = json.loads(candidate.strip())
        except json.JSONDecodeError as exc:
            errors.append(str(exc))
            continue
        if isinstance(value, dict):
            return value
        errors.append("work order must be a JSON object")
    raise ValueError("no valid JSON object found in work order: " + "; ".join(errors))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="File with issue body or raw JSON; default stdin.")
    parser.add_argument("--out", type=Path, required=True, help="Where to write the work-order JSON.")
    args = parser.parse_args()
    text = args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read()
    try:
        order = extract(text)
    except ValueError as exc:
        print(f"extract_work_order: {exc}", file=sys.stderr)
        return 2
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(order, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"work order extracted: {order.get('project', {}).get('id', 'unknown')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
