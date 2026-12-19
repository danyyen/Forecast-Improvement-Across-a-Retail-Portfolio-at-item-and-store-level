"""Cheap repository checks that run in CI next to the tests.

    python .github/scripts/check_repo.py

1. Every JSON file in the Power BI project parses, so a bad edit to a report page is caught before it reaches Desktop.
2. Every image and file linked from a markdown file exists, so the README never shows a broken picture.
3. Nothing from `.claude/` or the raw data folders is part of the repository.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")
problems: list[str] = []


SKIP_DIRS = {".git", ".claude", "__pycache__", ".pytest_cache", "data"}


def tracked() -> tuple[list[Path], bool]:
    """Files git tracks and True, or the project files on disk and False when this is not a git checkout."""
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
        return [ROOT / p for p in out if p], True
    except Exception:
        return [p for p in ROOT.rglob("*") if p.is_file() and not SKIP_DIRS & set(p.relative_to(ROOT).parts)], False


files, in_git = tracked()

for p in files:
    if p.suffix == ".json" and "powerbi" in p.parts:
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            problems.append(f"invalid JSON: {p.relative_to(ROOT)} ({e})")

for p in files:
    if p.suffix != ".md":
        continue
    for target in LINK.findall(p.read_text(encoding="utf-8")):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        path = (p.parent / target.split("#")[0].replace("%20", " ")).resolve()
        if not path.exists():
            problems.append(f"broken link in {p.relative_to(ROOT)}: {target}")

for p in (files if in_git else []):
    rel = p.relative_to(ROOT).as_posix()
    if rel.startswith((".claude/", "data/raw_data/", "data/zip_file/", "data/interim/", "data/processed/")):
        problems.append(f"should not be in the repository: {rel}")

print(f"checked {len(files)} files")
if problems:
    print("\n".join(problems))
    sys.exit(1)
print("repository checks passed")
