#!/usr/bin/env python3
"""Validate [src: path:line(-line)] and [wiki: Page.md, Other.md] citations."""
from __future__ import annotations

import re
import sys
from pathlib import Path

KB = Path(__file__).resolve().parents[1]
ROOTS = [
    Path(r"C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0"),
    Path(r"C:\Users\<USER>\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk"),
    Path(r"C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.backlot@1.2.0"),
    Path(r"C:\Users\<USER>\marrow-research\packages\sdk-1.2.0"),
    Path(r"C:\Users\<USER>\marrow-research\extended"),
    Path(r"C:\Users\<USER>\marrow-research\online"),
]
WIKI = Path(r"C:\Users\<USER>\marrow-research\online\MarrowSDK.wiki")
GAME_ROOTS = [
    Path(r"N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies"),
    Path(r"N:\<BONELAB_INSTALL>\Mods"),
    Path(r"N:\<BONELAB_INSTALL>\MelonLoader\net6"),
]

SRC_RE = re.compile(r"\[src:\s*([^\]:]+\.cs):(\d+)(?:-(\d+))?\]")
WIKI_RE = re.compile(r"\[wiki:\s*([^\]]+)\]")
GAME_RE = re.compile(r"\[game:\s*([^\]]+?\.dll)")
PLACEHOLDERS = {"Page.md", "AssemblyName.dll", "Assembly.dll", "Other.md"}
PREFIXES = {
    "ext/": Path(r"C:\Users\<USER>\marrow-research\extended"),
    "sdk/": Path(r"C:\Users\<USER>\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk"),
    "sdk120/": Path(r"C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0"),
    "bl/": Path(r"C:\Users\<USER>\marrow-research\online\Marrow-Backlot-Standalone"),
}

problems: list[str] = []
checked = 0
seen: set[tuple[str, str, int]] = set()


def resolve(rel: str) -> Path | None:
    rel = rel.replace("\\", "/").lstrip("/")
    for prefix, root in PREFIXES.items():
        if rel.startswith(prefix):
            p = root / rel[len(prefix):]
            return p if p.is_file() else None
    for root in ROOTS:
        p = root / rel
        if p.is_file():
            return p
        for candidate in root.glob("*"):
            p = candidate / rel
            if p.is_file():
                return p
    return None


for doc in sorted(KB.glob("*.md")):
    if doc.name in {"_BRIEF.md", "marrow-kb.full.md"}:
        continue
    text = doc.read_text(encoding="utf-8", errors="replace")
    for rel, start_s, end_s in SRC_RE.findall(text):
        checked += 1
        key = (doc.name, rel, int(start_s))
        if key in seen:
            continue
        seen.add(key)
        path = resolve(rel)
        if path is None:
            problems.append(f"{doc.name}: missing source file {rel!r}")
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        start, end = int(start_s), int(end_s or start_s)
        if start < 1 or end > len(lines) or start > end:
            problems.append(f"{doc.name}: {rel}:{start}-{end} out of range (file has {len(lines)} lines)")
            continue
        print(f"{doc.name}: {rel}:{start}: {lines[start-1].strip()[:120]}")
    for group in WIKI_RE.findall(text):
        for page in (p.strip() for p in group.split(",")):
            if not page or page in PLACEHOLDERS:
                continue
            checked += 1
            if not (WIKI / page).is_file():
                problems.append(f"{doc.name}: missing wiki page {page!r}")
    for asm in GAME_RE.findall(text):
        if asm in PLACEHOLDERS:
            continue
        checked += 1
        if not any((root / asm).exists() for root in GAME_ROOTS):
            problems.append(f"{doc.name}: missing game assembly {asm!r}")

print(f"\nchecked {checked} citations across {len(list(KB.glob('*.md')))} docs")
if problems:
    print("\nPROBLEMS:")
    for p in problems:
        print(" -", p)
    sys.exit(1)
print("OK: all checked citations resolve")
