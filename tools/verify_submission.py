"""Run local, read-only checks before competition submission."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def fail(message: str) -> None:
    print(f"[FAIL] {message}")
    raise SystemExit(1)


def check_opening_text() -> None:
    path = ROOT / "submission" / "开题报告.md"
    text = path.read_text(encoding="utf-8")
    limits = {1: (50, 300), 2: (300, 600)}
    for part, (minimum, maximum) in limits.items():
        match = re.search(
            rf"<!-- PART{part}-BEGIN -->(.*?)<!-- PART{part}-END -->", text, re.DOTALL
        )
        if not match:
            fail(f"Part {part} markers are missing")
        body = match.group(1).strip()
        count = len(re.sub(r"\s+", "", body))
        if not minimum <= count <= maximum:
            fail(f"Part {part} has {count} non-whitespace characters; expected {minimum}-{maximum}")
        print(f"[OK] Part {part}: {count} non-whitespace characters")


def check_evidence_cards() -> None:
    path = ROOT / "pipeline" / "data" / "evidence_sample.jsonl"
    ids: set[str] = set()
    required = {"id", "kind", "segment", "fact", "source"}
    rows = 0
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            fail(f"Evidence line {line_number} is invalid JSON: {exc}")
        missing = required - record.keys()
        if missing or any(not str(record[key]).strip() for key in required):
            fail(f"Evidence line {line_number} has missing/empty fields: {sorted(missing)}")
        if record["id"] in ids:
            fail(f"Duplicate evidence id: {record['id']}")
        ids.add(record["id"])
        rows += 1
    if rows != 9:
        fail(f"Expected 9 evidence cards, found {rows}")
    print("[OK] Evidence JSONL: 9 unique, complete cards")


def check_local_markdown_links() -> None:
    missing: list[str] = []
    for path in ROOT.rglob("*.md"):
        if ".git" in path.parts or "claude" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"(?<!!)\[[^\]]+\]\(([^)]+)\)", text):
            target = target.split("#", 1)[0].strip()
            if not target or re.match(r"^[a-z]+://", target, re.IGNORECASE):
                continue
            resolved = (path.parent / target).resolve()
            try:
                resolved.relative_to(ROOT.resolve())
            except ValueError:
                missing.append(f"{path.relative_to(ROOT)} -> outside workspace: {target}")
                continue
            if not resolved.exists():
                missing.append(f"{path.relative_to(ROOT)} -> {target}")
    if missing:
        fail("Missing/unsafe Markdown links:\n  " + "\n  ".join(missing))
    print("[OK] All local Markdown links resolve inside the repository")


def check_generated_outputs() -> None:
    expected = [
        ROOT / "submission" / "产品风洞_开题补充材料_评委版.pdf",
        ROOT / "submission" / "产品风洞_开题补充材料_评委版.docx",
        ROOT / "submission" / "产品风洞_评委30秒速览.pdf",
        ROOT / "submission" / "产品风洞_评委30秒速览.png",
    ]
    for path in expected:
        if not path.exists() or path.stat().st_size < 10_000:
            fail(f"Generated attachment missing or unexpectedly small: {path.name}")
    try:
        from pypdf import PdfReader
    except ImportError:
        print("[WARN] pypdf unavailable; skipped PDF page-count check")
    else:
        pages = len(PdfReader(str(expected[0])).pages)
        one_page = len(PdfReader(str(expected[2])).pages)
        if not 8 <= pages <= 10 or one_page != 1:
            fail(f"Unexpected PDF page counts: judge={pages}, overview={one_page}")
        print(f"[OK] Generated attachments: judge PDF {pages} pages; overview PDF {one_page} page")


def check_replay_manifest() -> None:
    path = ROOT / "pipeline" / "outputs" / "run_manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("provider_mode") != "replay":
        fail("Latest run manifest is not an explicit replay")
    if len(manifest.get("outputs", [])) != 7:
        fail("Replay manifest should list seven stage outputs")
    print("[OK] Latest pipeline run is explicitly recorded as a seven-stage replay")


def main() -> None:
    check_opening_text()
    check_evidence_cards()
    check_local_markdown_links()
    check_generated_outputs()
    check_replay_manifest()
    print("[PASS] Submission package passed all local checks")


if __name__ == "__main__":
    main()
