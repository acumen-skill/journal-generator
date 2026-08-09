#!/usr/bin/env python3
"""Run a conservative, offline security scan over a skill repository."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path


DEFAULT_ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "dist", "build"}
EXECUTABLE_SUFFIXES = {".py", ".sh", ".ps1", ".bat", ".cmd"}
TEXT_SUFFIXES = {
    "",
    ".gitignore",
    ".json",
    ".md",
    ".py",
    ".sh",
    ".ps1",
    ".bat",
    ".cmd",
    ".txt",
    ".toml",
    ".yaml",
    ".yml",
}


@dataclass(frozen=True)
class Finding:
    severity: str
    rule: str
    path: str
    line: int
    message: str


def patterns() -> tuple[list[tuple[str, re.Pattern[str], str]], list[tuple[str, re.Pattern[str], str]], list[tuple[str, re.Pattern[str], str]]]:
    privacy = [
        ("local-macos-path", re.compile("/" + "Users" + r"/[^/\s\"'`]+/"), "developer-specific macOS path"),
        ("local-linux-path", re.compile("/" + "home" + r"/[^/\s\"'`]+/"), "developer-specific Linux path"),
        ("local-windows-path", re.compile(r"[A-Za-z]:\\" + "Users" + r"\\[^\\\s\"']+\\"), "developer-specific Windows path"),
        ("legacy-project-path", re.compile("Work" + "Buddy", re.IGNORECASE), "legacy local project name"),
        ("legacy-product-name", re.compile("xiao" + "hongshu", re.IGNORECASE), "legacy product name"),
        ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key material"),
        ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key"),
        ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"), "GitHub token"),
        ("openai-key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "API key-like value"),
        (
            "assigned-secret",
            re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|client[_-]?secret|password|passwd)\b\s*[:=]\s*[\"'][^\"']{8,}[\"']"),
            "hardcoded credential-like assignment",
        ),
    ]
    dangerous = [
        ("recursive-delete", re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f\b"), "recursive forced deletion"),
        ("pipe-to-shell", re.compile(r"\b(curl|wget)\b[^\n|]*\|\s*(ba|z|a)?sh\b"), "download piped directly to a shell"),
        ("shell-true", re.compile(r"\bshell\s*=\s*True\b"), "subprocess shell execution"),
        ("os-system", re.compile(r"\bos\.system\s*\("), "os.system command execution"),
        ("dynamic-eval", re.compile(r"\beval\s*\("), "dynamic evaluation"),
    ]
    network = [
        ("python-network", re.compile(r"\b(import|from)\s+(requests|httpx|urllib\.request|http\.client|socket)\b"), "network-capable Python import"),
        ("shell-network", re.compile(r"(^|[;&|]\s*)(curl|wget)\s+"), "network-capable shell command"),
    ]
    return privacy, dangerous, network


def iter_text_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {"LICENSE", ".gitignore"}:
            continue
        try:
            yield path, path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue


def scan(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    privacy, dangerous, network = patterns()
    for path, text in iter_text_files(root):
        relative = path.relative_to(root).as_posix()
        executable = path.suffix.lower() in EXECUTABLE_SUFFIXES
        for line_number, line in enumerate(text.splitlines(), start=1):
            for rule, pattern, message in privacy:
                if pattern.search(line):
                    findings.append(Finding("high", rule, relative, line_number, message))
            if executable:
                for rule, pattern, message in dangerous:
                    if pattern.search(line):
                        findings.append(Finding("high", rule, relative, line_number, message))
                for rule, pattern, message in network:
                    if pattern.search(line):
                        findings.append(Finding("high", rule, relative, line_number, message))
            if any(unicodedata.bidirectional(char) in {"RLO", "LRO", "RLE", "LRE", "PDF", "RLI", "LRI", "FSI", "PDI"} for char in line):
                findings.append(Finding("high", "bidi-control", relative, line_number, "hidden bidirectional Unicode control"))

    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts) or not path.is_symlink():
            continue
        try:
            path.resolve().relative_to(root)
        except ValueError:
            findings.append(Finding("high", "external-symlink", path.relative_to(root).as_posix(), 0, "symlink leaves repository"))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline security scan for a skill repository")
    parser.add_argument("path", nargs="?", default=str(DEFAULT_ROOT))
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args()
    root = Path(args.path).expanduser().resolve()
    if not root.is_dir():
        print(f"[error] scan path is not a directory: {root}", file=sys.stderr)
        return 2

    findings = scan(root)
    if args.as_json:
        print(json.dumps([asdict(item) for item in findings], ensure_ascii=False, indent=2))
    else:
        for item in findings:
            location = f"{item.path}:{item.line}" if item.line else item.path
            print(f"[{item.severity}] {item.rule} {location} — {item.message}")
        print(f"security scan {'failed' if findings else 'passed'}: {len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
