#!/usr/bin/env python3
"""Extract one version section from CHANGELOG.md for a GitHub release."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPOSITORY = "Vojta01/ha-strava-cz"


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: extract_changelog.py <tag>", file=sys.stderr)
        return 2

    version = sys.argv[1].removeprefix("v")
    changelog = Path("CHANGELOG.md").read_text(encoding="utf-8")
    pattern = re.compile(
        rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(changelog)
    if match is None:
        print(f"CHANGELOG.md has no section for {version}", file=sys.stderr)
        return 1

    body = match.group(1).strip()
    if not body:
        print(f"CHANGELOG.md section for {version} is empty", file=sys.stderr)
        return 1

    print(body)
    print()
    print(
        f"Celý changelog: "
        f"https://github.com/{REPOSITORY}/blob/main/CHANGELOG.md"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
