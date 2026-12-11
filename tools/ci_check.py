#!/usr/bin/env python3
"""Public CI for the published BONELAB Marrow KB. Standard library only.

Runs over the checkout that contains it. It never needs the local SDK, game
install, interop assemblies, or corpus scans, so it is safe on GitHub-hosted
runners:

  * every relative Markdown link resolves;
  * build_bundle.py ORDER matches the numbered docs and the committed bundle;
  * PII baseline: profile paths, install roots, emails, long numeric IDs;
  * Markdown code-fence balance;
  * every published Python tool compiles.

The generated bundle is checked for section markers only; its content is not
re-scanned, so a regenerated bundle cannot fail the link/fence/PII checks.

Exit code 0 = pass, 1 = one or more failures.
"""
from __future__ import annotations

import ast
import os
import py_compile
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "marrow-kb.full.md"
BUILDER = ROOT / "tools" / "build_bundle.py"

MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
SECTION_RE = re.compile(r"^<!-- ===== (.+?) ===== -->$", re.MULTILINE)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
UID_RE = re.compile(r"(?<![\d.])\d{17,20}(?![\d.])")
URL_RE = re.compile(r"https?://\S+")
PROFILE_RE = re.compile(r"C:[\\/]Users[\\/](?!<)")
INSTALL_RE = re.compile(r"[NOD]:[\\/]Video Games[\\/]BONELAB", re.IGNORECASE)

failures: list[str] = []


def fail(name: str, detail: str) -> None:
    failures.append(f"{name}: {detail}")
    print(f"[FAIL] {name}: {detail}")


def ok(name: str, detail: str) -> None:
    print(f"[PASS] {name}: {detail}")


def rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def markdown_files() -> list[Path]:
    return sorted(p for p in ROOT.rglob("*.md") if ".git" not in p.parts)


def python_files() -> list[Path]:
    return sorted(p for p in ROOT.rglob("*.py") if ".git" not in p.parts)


def strip_fences(text: str) -> list[str]:
    """Return lines outside fenced code blocks."""
    out: list[str] = []
    fence: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if fence is None:
                fence = marker
            elif marker == fence:
                fence = None
            continue
        if fence is None:
            out.append(line)
    return out


def check_links() -> None:
    missing: list[str] = []
    checked = 0
    for doc in markdown_files():
        if doc == BUNDLE:
            continue
        for line_no, line in enumerate(strip_fences(read(doc)), 1):
            for raw in MD_LINK_RE.findall(line):
                target = raw.strip().strip("<>")
                if not target or target.startswith(("#", "http://", "https://", "mailto:", "tel:")):
                    continue
                if "<" in target or ">" in target:
                    continue
                target = target.split("#", 1)[0]
                if not target:
                    continue
                checked += 1
                if not (doc.parent / target).resolve().exists():
                    missing.append(f"{rel(doc)}:{line_no} -> {target}")
    if missing:
        fail("links", f"{len(missing)} missing target(s): " + "; ".join(missing[:8]))
    else:
        ok("links", f"{checked} relative links resolve")


def load_order() -> list[str]:
    if not BUILDER.is_file():
        fail("bundle", "tools/build_bundle.py missing")
        return []
    tree = ast.parse(read(BUILDER))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "ORDER":
                    return [str(item) for item in ast.literal_eval(node.value)]
    fail("bundle", "ORDER not found in tools/build_bundle.py")
    return []


def check_bundle() -> None:
    order = load_order()
    if not order:
        return
    missing = [name for name in order if not (ROOT / name).is_file()]
    numbered = sorted(p.name for p in ROOT.glob("[0-9][0-9]*.md") if p.is_file())
    unlisted = [name for name in numbered if name not in order]
    if missing:
        fail("bundle order", "ORDER entries with no file: " + ", ".join(missing[:6]))
    if unlisted:
        fail("bundle order", "numbered docs missing from ORDER: " + ", ".join(unlisted[:6]))
    if not missing and not unlisted:
        ok("bundle order", f"{len(order)} ORDER entries exist, {len(numbered)} numbered docs listed")
    if not BUNDLE.is_file():
        fail("bundle", "marrow-kb.full.md missing")
        return
    markers = SECTION_RE.findall(read(BUNDLE))
    if markers != order:
        absent = [name for name in order if name not in markers]
        extra = [name for name in markers if name not in order]
        fail(
            "bundle",
            f"{len(markers)} sections != {len(order)} ORDER entries; "
            f"absent={absent[:4]} extra={extra[:4]}",
        )
    else:
        ok("bundle sections", f"{len(markers)} sections in ORDER order")


def pii_hits(text: str) -> list[str]:
    hits: list[str] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if PROFILE_RE.search(line):
            hits.append(f"{line_no}: profile path")
        if INSTALL_RE.search(line):
            hits.append(f"{line_no}: install path")
        for match in EMAIL_RE.findall(line):
            if match.lower().endswith("users.noreply.github.com"):
                continue
            hits.append(f"{line_no}: email")
        spans = [(m.start(), m.end()) for m in URL_RE.finditer(line)]
        for match in UID_RE.finditer(line):
            if any(start <= match.start() < end for start, end in spans):
                continue  # public Steam/news item IDs in cited URLs
            hits.append(f"{line_no}: long numeric ID")
    return hits


def check_pii() -> None:
    targets = [p for p in markdown_files() if p != BUNDLE] + python_files()
    problems: list[str] = []
    for path in targets:
        hits = pii_hits(read(path))
        if hits:
            problems.append(f"{rel(path)}: " + ", ".join(hits[:4]))
    if problems:
        fail("pii", f"{len(problems)} hit(s): " + "; ".join(problems[:8]))
    else:
        ok("pii", f"{len(targets)} Markdown/Python files clean (placeholders <USER>/<BONELAB_INSTALL> allowed)")


def check_fences() -> None:
    bad: list[str] = []
    for doc in markdown_files():
        if doc == BUNDLE:
            continue
        fences = {"```": 0, "~~~": 0}
        for line in read(doc).splitlines():
            stripped = line.strip()
            for marker in fences:
                if stripped.startswith(marker):
                    fences[marker] += 1
        odd = [marker for marker, count in fences.items() if count % 2]
        if odd:
            bad.append(f"{rel(doc)} ({'/'.join(odd)})")
    if bad:
        fail("fences", "; ".join(bad[:6]))
    else:
        ok("fences", f"{len([p for p in markdown_files() if p != BUNDLE])} docs balanced")


def check_syntax() -> None:
    broken: list[str] = []
    scripts = python_files()
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        for index, script in enumerate(scripts):
            try:
                py_compile.compile(
                    str(script),
                    cfile=os.path.join(tmp, f"script{index}.pyc"),
                    doraise=True,
                )
            except py_compile.PyCompileError as exc:
                broken.append(f"{rel(script)} ({str(exc).splitlines()[-1][:90]})")
    if broken:
        fail("py_compile", f"{len(broken)} file(s): " + "; ".join(broken[:5]))
    else:
        ok("py_compile", f"{len(scripts)} scripts compile")


def main() -> int:
    print(f"KB public CI — {ROOT}\n")
    check_links()
    check_bundle()
    check_pii()
    check_fences()
    check_syntax()
    print()
    if failures:
        print(f"FAILED: {len(failures)} check(s)")
        return 1
    print("OK: all public checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
