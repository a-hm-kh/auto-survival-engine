"""Build a scene blueprint from a script JSON file.

Usage:
  python -m engine.production.cli examples/columbus_script.json output/columbus_blueprint.json
"""
from __future__ import annotations

import argparse
from pathlib import Path

from .blueprint import build_from_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert narration into an editable scene blueprint.")
    parser.add_argument("script", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = build_from_file(args.script, args.output)
    print(f"Created {len(result.scenes)} scenes; estimated duration {result.total_duration_seconds:.1f}s")
    print(f"Blueprint: {args.output}")


if __name__ == "__main__":
    main()
