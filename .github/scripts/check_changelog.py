#!/usr/bin/env python3
"""Fail CI when the manifest version has no CHANGELOG.md section."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

MANIFEST = Path("custom_components/strava_cz/manifest.json")
CHANGELOG = Path("CHANGELOG.md")


def main() -> int:
    version = json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]
    changelog = CHANGELOG.read_text(encoding="utf-8")
    if re.search(rf"^## \[{re.escape(version)}\]", changelog, re.MULTILINE) is None:
        print(
            f"CHANGELOG.md is missing a section for version {version}",
            file=sys.stderr,
        )
        return 1
    print(f"CHANGELOG.md has a section for version {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
