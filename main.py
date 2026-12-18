"""Command-line interface for Ground Checker."""

import argparse
import json
from pathlib import Path

from checker import check_answer


def main() -> None:
    parser = argparse.ArgumentParser(description="Check answer claims against a policy.")
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--answer", required=True, type=Path)
    args = parser.parse_args()

    def read(path: Path) -> str:
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as error:
            parser.error(f"Cannot read {path}: {error}")
        if not text.strip():
            parser.error(f"Empty input: {path}")
        return text

    print(json.dumps(check_answer(read(args.policy), read(args.answer)), indent=2))


if __name__ == "__main__":
    main()
