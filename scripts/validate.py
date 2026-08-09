#!/usr/bin/env python3
"""Validate the repository without network access or filesystem mutation."""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO_ROOT / "skills" / "journal-generator"
NAME_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warning(self, message: str) -> None:
        self.warnings.append(message)


def parse_frontmatter(path: Path, report: Report) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        report.error("SKILL.md must start with YAML frontmatter")
        return {}
    try:
        _, frontmatter, _ = text.split("---", 2)
    except ValueError:
        report.error("SKILL.md frontmatter is not closed")
        return {}

    values: dict[str, str] = {}
    for line in frontmatter.strip().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            report.error(f"invalid frontmatter line: {line}")
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip().strip('"\'')
    return values


def validate_structure(report: Report) -> None:
    required = (
        REPO_ROOT / "README.md",
        REPO_ROOT / "README.zh-CN.md",
        REPO_ROOT / "RELEASE_CHECKLIST.md",
        REPO_ROOT / "LICENSE",
        REPO_ROOT / "requirements.txt",
        REPO_ROOT / "requirements-heif.txt",
        SKILL_DIR / "SKILL.md",
        SKILL_DIR / "agents" / "openai.yaml",
        SKILL_DIR / "scripts" / "gen_journal.py",
        SKILL_DIR / "references" / "copywriting.md",
        SKILL_DIR / "requirements.txt",
        SKILL_DIR / "requirements-heif.txt",
        REPO_ROOT / ".github" / "workflows" / "ci.yml",
        REPO_ROOT / "tests" / "test_journal_generator.py",
        REPO_ROOT / "tests" / "test_security_scan.py",
        REPO_ROOT / "tests" / "fixtures" / "captions.example.json",
        REPO_ROOT / "tests" / "fixtures" / "captions.en.example.json",
        REPO_ROOT / "previews" / "journal-s-preview.png",
        REPO_ROOT / "previews" / "journal-checklist-preview.png",
        REPO_ROOT / "previews" / "journal-s-preview-en.png",
        REPO_ROOT / "previews" / "journal-checklist-preview-en.png",
    )
    for path in required:
        if not path.is_file():
            report.error(f"missing required file: {path.relative_to(REPO_ROOT)}")

    for path in REPO_ROOT.rglob("*"):
        if ".git" in path.parts:
            continue
        if path.is_symlink():
            report.error(f"symlinks are not allowed in the release: {path.relative_to(REPO_ROOT)}")


def validate_skill(report: Report) -> None:
    skill_md = SKILL_DIR / "SKILL.md"
    if not skill_md.is_file():
        return
    values = parse_frontmatter(skill_md, report)
    name = values.get("name", "")
    description = values.get("description", "")
    if name != SKILL_DIR.name:
        report.error("frontmatter name must match the skill directory name")
    if not NAME_PATTERN.fullmatch(name):
        report.error("skill name must contain only lowercase letters, digits, and hyphens")
    if not description:
        report.error("frontmatter description is required")
    elif len(description) > 1024:
        report.error("frontmatter description exceeds 1024 characters")
    unexpected = sorted(set(values) - {"name", "description"})
    if unexpected:
        report.error(f"unexpected SKILL.md frontmatter fields: {', '.join(unexpected)}")
    line_count = len(skill_md.read_text(encoding="utf-8").splitlines())
    if line_count > 500:
        report.error(f"SKILL.md has {line_count} lines; keep it at or below 500")

    metadata = (SKILL_DIR / "agents" / "openai.yaml").read_text(encoding="utf-8")
    for key in ("display_name:", "short_description:", "default_prompt:"):
        if key not in metadata:
            report.error(f"agents/openai.yaml is missing {key[:-1]}")


def validate_dependencies(report: Report) -> None:
    pairs = (
        (REPO_ROOT / "requirements.txt", SKILL_DIR / "requirements.txt"),
        (REPO_ROOT / "requirements-heif.txt", SKILL_DIR / "requirements-heif.txt"),
    )
    for root_file, skill_file in pairs:
        if root_file.is_file() and skill_file.is_file():
            if root_file.read_text(encoding="utf-8") != skill_file.read_text(encoding="utf-8"):
                report.error(f"dependency files differ: {root_file.name}")


def validate_source_files(report: Report) -> None:
    for path in REPO_ROOT.rglob("*.py"):
        if any(part in {".git", ".venv", "venv", "__pycache__"} for part in path.parts):
            continue
        try:
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            report.error(f"Python syntax error in {path.relative_to(REPO_ROOT)}: {exc}")

    for path in REPO_ROOT.rglob("*.json"):
        if ".git" in path.parts:
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            report.error(f"invalid JSON in {path.relative_to(REPO_ROOT)}: {exc}")


def validate_markdown_links(report: Report) -> None:
    link_pattern = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    for path in REPO_ROOT.rglob("*.md"):
        if ".git" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        for target in link_pattern.findall(text):
            clean = target.strip().strip("<>").split("#", 1)[0]
            if not clean or "://" in clean or clean.startswith("mailto:"):
                continue
            resolved = (path.parent / clean).resolve()
            try:
                resolved.relative_to(REPO_ROOT)
            except ValueError:
                report.error(f"link leaves repository in {path.relative_to(REPO_ROOT)}: {target}")
                continue
            if not resolved.exists():
                report.error(f"broken link in {path.relative_to(REPO_ROOT)}: {target}")


def main() -> int:
    report = Report()
    validate_structure(report)
    validate_skill(report)
    validate_dependencies(report)
    validate_source_files(report)
    validate_markdown_links(report)

    for message in report.warnings:
        print(f"[warning] {message}")
    for message in report.errors:
        print(f"[error] {message}")
    if report.errors:
        print(f"validation failed: {len(report.errors)} error(s)")
        return 1
    print("validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
