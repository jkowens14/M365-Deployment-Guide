#!/usr/bin/env python3
"""Basic repository documentation checks."""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
excluded_dirs = {
    ".git",
    "__pycache__",
    "test-results",
    "Tenants",
}
markdown_files = sorted(
    path
    for path in ROOT.rglob("*.md")
    if not any(part in excluded_dirs for part in path.relative_to(ROOT).parts)
)
errors = []

if not markdown_files:
    errors.append("No Markdown files found.")

for path in markdown_files:
    relative = path.relative_to(ROOT)
    text = path.read_text(encoding="utf-8")

    if not text.strip():
        errors.append(f"{relative}: file is empty")

    fence_count = sum(
        1 for line in text.splitlines() if line.startswith("```")
    )
    if fence_count % 2:
        errors.append(f"{relative}: unmatched fenced code block")

    for line_number, line in enumerate(text.splitlines(), 1):
        match = re.search(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]+)?\)", line)
        if not match:
            continue
        target = match.group(1)
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        target_path = target.replace("%20", " ")
        resolved = (path.parent / target_path).resolve()
        if not resolved.exists():
            errors.append(
                f"{relative}:{line_number}: broken relative link: {target}"
            )

for path in markdown_files:
    relative = path.relative_to(ROOT)
    text = path.read_text(encoding="utf-8")
    for marker in ("TODO", "FIXME", "TBD", "PLACEHOLDER"):
        if marker in text:
            line_number = next(
                i
                for i, line in enumerate(text.splitlines(), 1)
                if marker in line
            )
            errors.append(
                f"{relative}:{line_number}: unresolved {marker} marker"
            )

if errors:
    print("Documentation checks failed:")
    for error in errors:
        print(f"- {error}")
    sys.exit(1)

print(f"Documentation checks passed: {len(markdown_files)} Markdown files.")
