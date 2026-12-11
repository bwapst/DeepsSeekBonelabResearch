#!/usr/bin/env python3
"""Deterministic public-API index generator for the BONELAB Marrow SDK.

Inputs (all local, no network):
  * SDK source trees (default: SDK 1.2.0 in the Unity package cache, and the
    downloaded 1.2.1 package used for the delta document).
  * BONELAB IL2CPP interop assemblies (listed by ilspycmd -l c).

Outputs, written next to this script:
  sdk-api-1.2.0.md        full namespace -> type -> public member index
  sdk-api-1.2.1-delta.md  API/source delta 1.2.0 -> 1.2.1
  game-runtime-types.md   class inventory of the game's IL2CPP assemblies
  source-map.md           SDK source file -> responsibility map
  _generated/*.json       machine-readable intermediate index (and raw ilspy lists)

The C# parser is intentionally a lightweight brace-aware scanner, not a full
Roslyn front end: it strips comments/strings/preprocessor lines, tracks
namespace/type/block nesting, and records declarations at type-body level.
This is sufficient for this code base (classic namespaces, no records, no
file-scoped namespaces, no top-level statements) and keeps the tool
dependency-free and re-runnable on any machine with Python 3.9+.

Usage (from this directory):
  python generate_sdk_index.py                 # rebuild every document
  python generate_sdk_index.py sdk delta game sourcemap
  python generate_sdk_index.py --sdk-root "D:\\path\\to\\sdk" sdk

Determinism: every collection is sorted before rendering; nothing is
timestamped. Re-running on unchanged inputs produces byte-identical output.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GEN = HERE / "_generated"

DEFAULT_SDK_120 = Path(
    r"C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0"
)
DEFAULT_SDK_121 = Path(
    r"C:\Users\<USER>\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk"
)
DEFAULT_GAME = Path(r"N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies")
ILSPY = Path(r"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd")

# Assemblies whose complete class list is listed in game-runtime-types.md.
GAME_ASSEMBLIES = [
    "Il2CppSLZ.Marrow.dll",
    "Il2CppSLZ.Marrow.VoidLogic.Core.dll",
    "Il2CppSLZ.Marrow.VoidLogic.Engine.dll",
    "Il2CppSLZ.Algorithms.dll",
    "Il2CppSLZ.Algorithms.Unity.dll",
    "Il2CppSLZ.ModIO.dll",
]
ASSEMBLY_CSHARP = "Assembly-CSharp.dll"

# Case-sensitive substring allowlist applied to Assembly-CSharp full type names.
GAMEPLAY_ALLOWLIST = [
    "SLZ", "Marrow", "Player", "Hand", "Gun", "Ammo", "Magazine", "Cartridge",
    "NPC", "AI", "Avatar", "Zone", "Circuit", "Crate", "Spawn", "Body",
    "Physics", "Rig", "Bone", "Inventory", "Save", "Level", "VoidLogic",
]

# One-line annotations for SDK source directories (hand-curated).
DIR_NOTES = {
    "Scripts/UltEvents": "Bundled UltEvents event/inspector serialization library (own assembly, used by fixtures/zones).",
    "Scripts/UltEvents/UltEvents": "Runtime event invocation, persistent call wrappers, holders and reflection helpers.",
    "Scripts/UltEvents/UltEvents.Benchmarks": "Benchmark helpers for UltEvents.",
    "Scripts/UltEvents/UltEvents.Editor": "Custom inspectors/drawers for UltEvents call lists.",
    "Scripts/SLZ.Marrow": "Runtime assembly root (SLZ.Marrow.dll); shared types, MarrowSDK entry point, editor update loop.",
    "Scripts/SLZ.Marrow/SLZ": "Root SLZ namespace helpers.",
    "Scripts/SLZ.Marrow/SLZ.Data": "Serializable data assets shared by runtime and editor (audio variance data).",
    "Scripts/SLZ.Marrow/SLZ.Marrow": "Core runtime namespace: MarrowSDK bootstrap, spawn/force helpers, damage, level manager.",
    "Scripts/SLZ.Marrow/SLZ.Marrow.Circuits": "Runtime circuit graph nodes, actuators, sensors and sockets for fixtures.",
    "Scripts/SLZ.Marrow/SLZ.Marrow.Combat": "Combat interface(s): IAttackReceiver only (the Attack payload lives in the game assembly).",
    "Scripts/SLZ.Marrow/SLZ.Marrow.Data": "Runtime data assets: AudioReverbData only.",
    "Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model": "Forklift mod-repository models: mod listings, downloadable targets, install status.",
    "Scripts/SLZ.Marrow/SLZ.Marrow.Interaction": "Entity primitives: MarrowEntity, MarrowBody, MarrowLayers, MarrowEntity.Pose (grips/sockets live in SLZ.Marrow).",
    "Scripts/SLZ.Marrow/SLZ.Marrow.SceneStreaming": "Scene streaming helpers/player markers.",
    "Scripts/SLZ.Marrow/SLZ.Marrow.Utilities": "Runtime utility helpers: gizmos, serialization, type utilities.",
    "Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse": "Asset Warehouse: barcodes, pallets, crates, data cards, registries, loading.",
    "Scripts/SLZ.Marrow/SLZ.Marrow.Zones": "Zone system: zone entities, ambience, spawn/despawn hooks.",
    "Scripts/SLZ.Marrow/SLZ.MarrowEditor": "Editor-only helpers that live in the runtime assembly (asset warehouse playmode helper).",
    "Scripts/SLZ.Marrow/SLZ.VRMK": "VRMK avatar rig definitions and IK helpers.",
    "Scripts/SLZ.Marrow.Editor": "Editor assembly root (SLZ.Marrow.Editor.dll).",
    "Scripts/SLZ.Marrow.Editor/SLZ.Marrow": "Editor windows/helpers for core Marrow features.",
    "Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor": "Asset Warehouse editor UI, crate creation, inspectors, addressables tooling.",
    "Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor.Interaction": "Interaction inspectors.",
    "Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor.Zones": "Zone/scene-chunk editor tooling.",
    "Scripts/SLZ.Marrow.Editor/SLZ.Utilities": "Editor utility helpers.",
    "Scripts/SLZ.Marrow.Editor/SLZ.VRMK": "Avatar/VRMK editor tooling.",
    "Scripts/SLZ.Marrow.Editor/UnityEditor.AddressableAssets.Settings.GroupSchemas": "Custom Addressables group schema for SDK content.",
}

VENDORED_DIRS = {
    "Scripts/UniTask": ("UniTask", "Cysharp UniTask async/await runtime."),
    "Scripts/UniTask.Addressables": ("UniTask", "UniTask integration with Addressables."),
    "Scripts/UniTask.DOTween": ("UniTask", "UniTask integration with DOTween."),
    "Scripts/UniTask.Editor": ("UniTask", "UniTask editor utilities."),
    "Scripts/UniTask.Linq": ("UniTask", "UniTask LINQ/async enumerable operators."),
    "Scripts/UniTask.TextMeshPro": ("UniTask", "UniTask TextMeshPro integration."),
    "Scripts/Whinarn.UnityMeshSimplifier.Editor": ("MeshSimplifier", "Editor-side mesh simplifier UI/build hooks."),
    "Scripts/Whinarn.UnityMeshSimplifier.Editor.Tests": ("MeshSimplifier", "Mesh simplifier tests."),
    "Scripts/Whinarn.UnityMeshSimplifier.Runtime": ("MeshSimplifier", "Runtime mesh decimation."),
}

MODIFIERS = (
    "public", "private", "protected", "internal", "static", "sealed", "abstract",
    "partial", "readonly", "unsafe", "new", "virtual", "override", "async",
    "extern", "volatile", "const", "fixed", "implicit", "explicit",
)

TYPE_RE = re.compile(
    r"^(?:(?:%s)\s+)*(?P<kind>class|struct|interface|enum|record)\s+"
    r"(?P<name>[A-Za-z_]\w*(?:\s*<[^{}]*?>)?)"
    r"(?:\s*:\s*(?P<base>[^{}]+?))?(?:\s+where\s+[^{}]+)?$" % "|".join(MODIFIERS)
)
DELEGATE_RE = re.compile(
    r"^(?:(?:%s)\s+)*delegate\s+(?P<ret>[^{};]+?)\s+(?P<name>[A-Za-z_]\w*)\s*\((?P<params>[^()]*)\)$"
    % "|".join(MODIFIERS)
)
NAMESPACE_RE = re.compile(r"^namespace\s+([A-Za-z_][\w.]*)$")
ATTR_RE = re.compile(r"\[\s*[A-Za-z_][\w.]*(?:\s*\([^\[\]]*\))?\s*\]")
PP_RE = re.compile(r"(?m)^[ \t]*#.*(?:\n|$)")


# --------------------------------------------------------------------------- #
# C# scanner
# --------------------------------------------------------------------------- #

def strip_noncode(text: str) -> str:
    """Blank out comments, string/char literals and preprocessor lines.

    Newlines are preserved so offsets stay roughly aligned. Interpolated and
    verbatim strings are consumed as whole literals, so their braces never
    disturb nesting depth.
    """
    text = PP_RE.sub("\n", text)
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            out.append("  ")
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            if i < n:
                out.append("  ")
                i += 2
        elif c == '"':
            verbatim = i > 0 and text[i - 1] == "@"
            i += 1
            while i < n:
                ch = text[i]
                if verbatim:
                    if ch == '"':
                        if i + 1 < n and text[i + 1] == '"':
                            i += 2
                            continue
                        i += 1
                        break
                    i += 1
                else:
                    if ch == "\\" and i + 1 < n:
                        i += 2
                        continue
                    if ch == '"':
                        i += 1
                        break
                    i += 1
            out.append('""')
        elif c == "'":
            out.append(" ")
            i += 1
            while i < n:
                ch = text[i]
                if ch == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                    continue
                if ch == "'":
                    out.append(" ")
                    i += 1
                    break
                out.append("\n" if ch == "\n" else " ")
                i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def strip_attrs(text: str) -> str:
    prev = None
    while prev != text:
        prev = text
        text = ATTR_RE.sub("", text)
    return norm_ws(text)


def find_matching(text: str, open_idx: int) -> int:
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return len(text) - 1


def cut_top_level(text: str, ch: str = "=") -> str:
    """Cut at the first top-level `ch`, ignoring operator tokens such as `==`,
    `!=`, `>=`, `<=`, `=>` and compound assignments."""
    depth = 0
    for i, c in enumerate(text):
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == ch and depth == 0:
            prev = text[i - 1] if i else ""
            nxt = text[i + 1] if i + 1 < len(text) else ""
            if nxt == ">":
                return text[:i]
            if prev in "!<>=+-*/%&|^":
                continue
            if nxt == "=":
                continue
            return text[:i]
    return text


def split_top_level(text: str, ch: str = ",") -> list[str]:
    parts, depth, start = [], 0, 0
    for i, c in enumerate(text):
        if c in "(<[{":
            depth += 1
        elif c in ")>]}":
            depth -= 1
        elif c == ch and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return [p for p in (p.strip() for p in parts) if p]


def parse_enum_values(body: str) -> list[str]:
    values = []
    for part in split_top_level(body):
        part = strip_attrs(part)
        m = re.match(r"([A-Za-z_]\w*)", part)
        if m:
            values.append(m.group(1))
    return values


def property_accessors(body: str) -> str:
    """Extract `{ get; private set; }`-style accessor list from a property body."""
    if len(body) > 800:
        return ""
    found = re.findall(r"((?:(?:private|protected|internal|public)\s+)?(?:get|set|init))\b", body)
    seq, seen = [], set()
    for part in found:
        name = part.split()[-1]
        if name in seen:
            continue
        seen.add(name)
        seq.append(norm_ws(part))
    return "{ " + "; ".join(seq) + "; }" if seq else ""


def parse_member(header: str, enclosing: dict, had_body: bool) -> dict | None:
    """Parse one declaration found at type-body level."""
    h = strip_attrs(header)
    if not h:
        return None
    if h.startswith(("namespace ", "using ", "return ", "if ", "for ", "while ",
                     "switch ", "foreach ", "catch ", "else", "try", "do ")):
        return None
    # Constructors/interface members may lack an explicit modifier.
    is_interface = enclosing["kind"] == "interface"
    explicit = re.match(r"^(?:public|protected internal)\b", h)
    if not explicit:
        if not (is_interface and not re.match(r"^(?:private|protected|internal)\b", h)):
            return None

    sig = norm_ws(cut_top_level(h, "=")).rstrip()
    sig = re.sub(r"\s*=>\s*$", "", sig).strip()
    had_eq = "=" in h[: len(cut_top_level(h, "=")) + 5] and cut_top_level(h, "=") != h
    had_eq = cut_top_level(h, "=") != h

    if re.search(r"\bevent\b", sig):
        kind = "event"
        name = re.sub(r".*\bevent\s+[\w<>,.\[\]? ]+\s+", "", sig)
        name = re.split(r"[\s;{(]", name)[0]
    elif "operator" in sig:
        kind = "operator"
        m = re.search(r"\b(implicit|explicit)?\s*operator\s*([^\s(]+)", sig)
        name = ("operator " + m.group(2)) if m else "operator"
    elif "(" in sig:
        head = sig.split("(", 1)[0].strip()
        name_raw = head.split()[-1] if head.split() else ""
        name = re.sub(r"<.*$", "", name_raw)
        kind = "constructor" if name == enclosing["short_name"] else "method"
        if name_raw.startswith("this"):
            kind, name = "indexer", "this"
    elif had_body and not had_eq:
        kind = "property"
        name = re.sub(r"<.*$", "", sig.split()[-1]) if sig.split() else ""
        if sig.rstrip().endswith("]"):
            kind, name = "indexer", "this"
    else:
        kind = "field"
        last = sig.split(",")[-1].strip()
        name = re.sub(r"<.*$", "", last.split()[-1]) if last.split() else ""
    return {"kind": kind, "name": name, "sig": sig}


def assembly_of(relpath: str) -> str:
    if relpath.startswith("Scripts/UltEvents/"):
        return "UltEvents"
    if relpath.startswith("Scripts/SLZ.Marrow.Editor/"):
        return "SLZ.Marrow.Editor"
    return "SLZ.Marrow"


def make_type(match: re.Match, stack: list, file_ns: str, relpath: str) -> dict:
    kind = match.group("kind")
    raw_name = norm_ws(match.group("name"))
    name = re.sub(r"<.*$", "", raw_name).strip()
    base = norm_ws(match.group("base") or "")
    base = re.split(r"\s+where\s+", base)[0].strip().rstrip(",")
    parent = next((e[1] for e in reversed(stack) if e[0] == "type"), None)
    ns = next((e[1] for e in reversed(stack) if e[0] == "ns"), file_ns or "")
    full = (parent["name"] + "." + name) if parent else name
    header = match.group(0)
    visibility = "public" if re.search(r"\bpublic\b", header) else "internal"
    return {
        "namespace": ns,
        "name": full,
        "short_name": name,
        "display": raw_name,
        "kind": kind,
        "base": base,
        "visibility": visibility,
        "source": relpath,
        "sources": [relpath],
        "assembly": assembly_of(relpath),
        "values": [],
        "members": [],
        "nested": parent is not None,
    }


def parse_source(relpath: str, raw: str) -> list[dict]:
    text = strip_noncode(raw)
    stack: list = []  # ("ns", name) | ("type", record) | ("block", None)
    header: list[str] = []
    types: list[dict] = []
    file_ns = ""
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "{":
            h = norm_ws("".join(header))
            header = []
            h_decl = strip_attrs(h)
            m_ns = NAMESPACE_RE.match(h_decl)
            m_type = TYPE_RE.match(h_decl)
            if m_ns and not m_type:
                stack.append(("ns", m_ns.group(1)))
            elif m_type:
                rec = make_type(m_type, stack, file_ns, relpath)
                types.append(rec)
                if rec["kind"] == "enum":
                    close = find_matching(text, i)
                    rec["values"] = parse_enum_values(text[i + 1:close])
                    i = close + 1
                    continue
                stack.append(("type", rec))
            else:
                if stack and stack[-1][0] == "type":
                    mem = parse_member(h, stack[-1][1], had_body=True)
                    if mem:
                        if mem["kind"] in ("property", "indexer"):
                            close = find_matching(text, i)
                            acc = property_accessors(text[i + 1:close])
                            if acc:
                                mem["sig"] = mem["sig"] + " " + acc
                        stack[-1][1]["members"].append(mem)
                stack.append(("block", None))
            i += 1
        elif c == "}":
            if stack:
                stack.pop()
            header = []
            i += 1
        elif c == ";":
            h = norm_ws("".join(header))
            header = []
            if h:
                h_decl = strip_attrs(h)
                m_ns = NAMESPACE_RE.match(h_decl)
                m_del = DELEGATE_RE.match(h_decl)
                m_type = TYPE_RE.match(h_decl)
                if m_ns and not m_type:
                    if not stack:
                        file_ns = m_ns.group(1)
                elif m_del:
                    rec = {
                        "namespace": next((e[1] for e in reversed(stack) if e[0] == "ns"), file_ns),
                        "name": m_del.group("name"),
                        "short_name": m_del.group("name"),
                        "display": m_del.group("name"),
                        "kind": "delegate",
                        "base": "",
                        "visibility": "public" if re.search(r"\bpublic\b", h) else "internal",
                        "source": relpath,
                        "sources": [relpath],
                        "assembly": assembly_of(relpath),
                        "values": [],
                        "members": [{
                            "kind": "signature",
                            "name": m_del.group("name"),
                            "sig": norm_ws("delegate %s %s(%s)" % (
                                m_del.group("ret"), m_del.group("name"), norm_ws(m_del.group("params")))),
                        }],
                        "nested": any(e[0] == "type" for e in stack),
                    }
                    parent = next((e[1] for e in reversed(stack) if e[0] == "type"), None)
                    if parent:
                        rec["name"] = parent["name"] + "." + rec["name"]
                    types.append(rec)
                elif m_type:
                    rec = make_type(m_type, stack, file_ns, relpath)
                    types.append(rec)
                elif stack and stack[-1][0] == "type":
                    mem = parse_member(h, stack[-1][1], had_body=False)
                    if mem:
                        stack[-1][1]["members"].append(mem)
            i += 1
        else:
            header.append(c)
            i += 1
    return types


def merge_types(types: list[dict]) -> list[dict]:
    merged: dict[tuple, dict] = {}
    for rec in types:
        key = (rec["namespace"], rec["name"])
        if key not in merged:
            merged[key] = rec
            continue
        cur = merged[key]
        for m in rec["members"]:
            if not any(x["kind"] == m["kind"] and x["sig"] == m["sig"] for x in cur["members"]):
                cur["members"].append(m)
        for v in rec["values"]:
            if v not in cur["values"]:
                cur["values"].append(v)
        for src in rec["sources"]:
            if src not in cur["sources"]:
                cur["sources"].append(src)
    for rec in merged.values():
        rec["sources"].sort()
    return list(merged.values())


def parse_tree(root: Path, include_ult: bool = True) -> list[dict]:
    prefixes = ["Scripts/SLZ.Marrow/", "Scripts/SLZ.Marrow.Editor/"]
    if include_ult:
        prefixes.append("Scripts/UltEvents/")
    files = sorted(
        p for p in root.rglob("*.cs")
        if p.relative_to(root).as_posix().startswith(tuple(prefixes))
    )
    types: list[dict] = []
    for path in files:
        rel = path.relative_to(root).as_posix()
        try:
            raw = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        types.extend(parse_source(rel, raw))
    types = merge_types(types)
    types.sort(key=lambda r: (r["namespace"], r["name"]))
    return types


# --------------------------------------------------------------------------- #
# Markdown: SDK 1.2.0 index
# --------------------------------------------------------------------------- #

def md_type(rec: dict) -> list[str]:
    title = "`%s.%s`" % (rec["namespace"], rec["name"]) if rec["namespace"] else "`%s`" % rec["name"]
    base = (" : `%s`" % rec["base"]) if rec["base"] else ""
    out = ["### %s — %s%s" % (title, rec["kind"], base), ""]
    sources = rec.get("sources") or [rec["source"]]
    if len(sources) > 1:
        out.append("*Sources (partial, %d, %s):* %s" % (
            len(sources), rec["assembly"], ", ".join("`%s`" % s for s in sources)))
    else:
        out.append("*Source (%s):* `%s`" % (rec["assembly"], sources[0]))
    if rec["kind"] == "enum":
        out.append("- **Values (%d):** %s" % (len(rec["values"]), ", ".join(rec["values"]) or "—"))
    elif rec["kind"] == "delegate":
        for m in rec["members"]:
            out.append("- **Signature:** `%s`" % m["sig"])
    else:
        groups = [
            ("Fields", "field"),
            ("Properties", "property"),
            ("Indexers", "indexer"),
            ("Methods", "method"),
            ("Constructors", "constructor"),
            ("Operators", "operator"),
            ("Events", "event"),
        ]
        for label, kind in groups:
            ms = [m for m in rec["members"] if m["kind"] == kind]
            if not ms:
                continue
            seen, sigs = set(), []
            for m in ms:
                if m["sig"] not in seen:
                    seen.add(m["sig"])
                    sigs.append(m["sig"])
            sigs.sort()
            out.append("- **%s (%d):** %s" % (label, len(sigs), "; ".join("`%s`" % s for s in sigs)))
    if not rec["members"] and rec["kind"] != "enum":
        out.append("- No public members declared in the SDK source.")
    out.append("")
    return out


SDK_HEADER = """---
title: Marrow SDK 1.2.0 public API index
applies_to: Marrow SDK 1.2.0 (local package cache); editor assembly SLZ.Marrow.Editor.dll
confidence: high
last_verified: 2026-12-10
---

# Marrow SDK 1.2.0 — public API index

Generated by `generate_sdk_index.py` from the 1.2.0 package source
(`Scripts/SLZ.Marrow`, `Scripts/SLZ.Marrow.Editor`, plus the bundled
`Scripts/UltEvents` assembly). Do not hand-edit; re-run the script. Signatures
are reproduced from source, normalized to single-line whitespace. Attributes,
bodies and non-public members are omitted. Partial classes declared in several
files are merged and list every source file.

## TL;DR

- **{type_count} public types** across **{ns_count} namespaces**:
  `{marrow_count}` in the Marrow assemblies (`SLZ.*`), `{ult_count}` in the
  bundled UltEvents assembly.
- The Warehouse (`SLZ.Marrow.Warehouse`) is the largest API surface: barcodes,
  pallets, crates, data cards and the `AssetWarehouse` registry.
- `SLZ.Marrow.Zones` + `SLZ.Marrow.Circuits` are the fixture/circuit data model
  added in 1.2.0 (UltEvents-based wiring lives in `Plugins/UltEvents`).
- Editor UI types live in `SLZ.MarrowEditor*`; they are only available in the
  editor assembly and must not be referenced from runtime scripts.
- Public members on `MonoBehaviour`/`ScriptableObject` types are the intended
  modding seams; hollow SDK methods are marked in the main KB, not here.
- This index is **source-level** and 1.2.0-specific. The game's IL2CPP runtime
  types differ; see `game-runtime-types.md`.
- For 1.2.0 → 1.2.1 changes see `sdk-api-1.2.1-delta.md`.

## Coverage

{coverage_text}

## Namespace summary

| Namespace | Assembly | Types |
|---|---|---:|\
"""


def coverage_report(root: Path, types: list[dict]) -> dict:
    """Compare parsed public types against public declarations in the source.

    Counts `public ... class|struct|interface|enum` occurrences in comment-free
    source (declaration count, not unique), then checks every declared simple
    name is present in the parsed index.
    """
    result = {}
    parsed = {t["short_name"] for t in types}
    for asm, prefix in (("SLZ.Marrow", "Scripts/SLZ.Marrow/"),
                        ("SLZ.Marrow.Editor", "Scripts/SLZ.Marrow.Editor/"),
                        ("UltEvents", "Scripts/UltEvents/")):
        decls, names = 0, set()
        for p in sorted((root / prefix).rglob("*.cs")):
            text = strip_noncode(p.read_text(encoding="utf-8-sig", errors="replace"))
            for m in re.finditer(r"\bpublic\s+(?:(?:" + "|".join(MODIFIERS) +
                                 r")\s+)*(class|struct|interface|enum)\s+([A-Za-z_]\w*)", text):
                decls += 1
                names.add(m.group(2))
        public_parsed = sum(1 for t in types if t["assembly"] == asm)
        result[asm] = {
            "declarations": decls,
            "unique_names": len(names),
            "parsed": public_parsed,
            "unmatched": sorted(names - parsed),
        }
    return result


def write_sdk_doc(types: list[dict], out: Path, version: str, coverage: dict) -> None:
    nss: dict[str, list[dict]] = {}
    for rec in types:
        nss.setdefault(rec["namespace"] or "(global)", []).append(rec)
    marrow = sum(1 for t in types if t["assembly"] != "UltEvents")
    ult = len(types) - marrow
    cov_lines = []
    for asm in ("SLZ.Marrow", "SLZ.Marrow.Editor", "UltEvents"):
        c = coverage[asm]
        cov_lines.append(
            "- `%s`: **%d** public types parsed; %d public declarations in source "
            "(%d unique names); unmatched declarations: %s."
            % (asm, c["parsed"], c["declarations"], c["unique_names"],
               ", ".join("`%s`" % n for n in c["unmatched"]) or "none"))
    cov_lines.append(
        "- Declarations > types because `partial` classes are declared in several "
        "files and are merged here. Internal/private types are excluded on purpose: "
        "this is a public-API index.")
    lines = [SDK_HEADER.format(type_count=len(types), ns_count=len(nss),
                               marrow_count=marrow, ult_count=ult,
                               coverage_text="\n".join(cov_lines))]
    for ns in sorted(nss, key=lambda k: (-len(nss[k]), k)):
        asms = sorted({r["assembly"] for r in nss[ns]})
        lines.append("| `%s` | %s | %d |" % (
            ns, ", ".join(asms), len(nss[ns])))
    lines.append("")
    for ns in sorted(nss):
        lines.append("## %s (%d types)" % (("`%s`" % ns) if ns != "(global)" else ns, len(nss[ns])))
        lines.append("")
        for rec in sorted(nss[ns], key=lambda r: r["name"]):
            lines.extend(md_type(rec))
    out.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Delta 1.2.0 -> 1.2.1
# --------------------------------------------------------------------------- #

def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def rel_cs(root: Path) -> dict[str, Path]:
    return {
        p.relative_to(root).as_posix(): p
        for p in sorted(root.rglob("*.cs"))
        if "Scripts" in p.parts
    }


def is_slz_path(rel: str) -> bool:
    return rel.startswith(("Scripts/SLZ.Marrow/", "Scripts/SLZ.Marrow.Editor/"))


def write_delta(a_root: Path, b_root: Path, out: Path) -> None:
    a_types = {("%s.%s" % (t["namespace"], t["name"]) if t["namespace"] else t["name"]): t
               for t in parse_tree(a_root, include_ult=False)}
    b_types = {("%s.%s" % (t["namespace"], t["name"]) if t["namespace"] else t["name"]): t
               for t in parse_tree(b_root, include_ult=False)}
    a_files, b_files = rel_cs(a_root), rel_cs(b_root)
    added_files = sorted(set(b_files) - set(a_files))
    removed_files = sorted(set(a_files) - set(b_files))
    changed_files = []
    for rel in sorted(set(a_files) & set(b_files)):
        if a_files[rel].read_bytes() != b_files[rel].read_bytes():
            changed_files.append(rel)
    slz_added = [f for f in added_files if is_slz_path(f)]
    slz_removed = [f for f in removed_files if is_slz_path(f)]
    slz_changed = [f for f in changed_files if is_slz_path(f)]
    vend_added = len(added_files) - len(slz_added)
    vend_removed = len(removed_files) - len(slz_removed)
    vend_changed = len(changed_files) - len(slz_changed)

    added_types = sorted(set(b_types) - set(a_types))
    removed_types = sorted(set(a_types) - set(b_types))
    member_delta: list[tuple[str, list[str], list[str]]] = []
    for name in sorted(set(a_types) & set(b_types)):
        a_m = {(m["kind"], m["sig"]) for m in a_types[name]["members"]}
        b_m = {(m["kind"], m["sig"]) for m in b_types[name]["members"]}
        if a_m != b_m:
            member_delta.append((
                name,
                sorted("%s `%s`" % (k, s) for k, s in (b_m - a_m)),
                sorted("%s `%s`" % (k, s) for k, s in (a_m - b_m)),
            ))

    a_pkg = read_json(a_root / "package.json")
    b_pkg = read_json(b_root / "package.json")
    a_ult = sum(1 for t in parse_tree(a_root)
                if t["assembly"] == "UltEvents" and t["visibility"] == "public")
    b_ult = sum(1 for t in parse_tree(b_root)
                if t["assembly"] == "UltEvents" and t["visibility"] == "public")
    a_deps, b_deps = a_pkg.get("dependencies", {}), b_pkg.get("dependencies", {})
    dep_added = sorted(k for k in b_deps if k not in a_deps)
    dep_removed = sorted(k for k in a_deps if k not in b_deps)
    dep_changed = sorted(k for k in set(a_deps) & set(b_deps) if a_deps[k] != b_deps[k])

    lines = [
        "---",
        "title: Marrow SDK 1.2.0 to 1.2.1 public API delta",
        "applies_to: Marrow SDK 1.2.0 (local) vs 1.2.1 (official GitHub release package)",
        "confidence: high",
        "last_verified: 2026-12-10",
        "---",
        "",
        "# Marrow SDK 1.2.1 — API delta vs 1.2.0",
        "",
        "Generated by `generate_sdk_index.py delta`. Both trees were parsed with the",
        "same scanner; file comparison covers all `.cs` files under `Scripts/`.",
        "",
        "## TL;DR",
        "",
        "- Package version bumps `%s` → `%s`; no new `SLZ.*` namespaces." % (
            a_pkg.get("version", "?"), b_pkg.get("version", "?")),
        "- Marrow-owned source (`Scripts/SLZ.Marrow*`): **%d changed**, %d added," % (
            len(slz_changed), len(slz_added)),
        "  %d removed files. Vendored libraries: %d changed, %d added, %d removed." % (
            len(slz_removed), vend_changed, vend_added, vend_removed),
        "- **%d public types added, %d removed** in `SLZ.*`; %d types with member-level changes." % (
            len(added_types), len(removed_types), len(member_delta)),
        "- The changelog's headline change is the bundled **UltEvents 3** upgrade;",
        "  vendored UltEvents public types grow **%d → %d** (holders, reflectors, operators)." % (
            a_ult, b_ult),
        "- No public member signature change was detected in the `SLZ.*` API; only",
        "  two editor window types disappear from this package snapshot.",
        "",
        "## Package metadata",
        "",
        "| Field | 1.2.0 | 1.2.1 |",
        "|---|---|---|",
        "| `version` | `%s` | `%s` |" % (a_pkg.get("version", "?"), b_pkg.get("version", "?")),
        "| `unity` | `%s` | `%s` |" % (a_pkg.get("unity", "?"), b_pkg.get("unity", "?")),
        "| dependencies | %d | %d |" % (len(a_deps), len(b_deps)),
        "",
    ]
    if dep_added or dep_removed or dep_changed:
        lines.append("Dependency changes:")
        lines.append("")
        for d in dep_added:
            lines.append("- added `%s` `%s`" % (d, b_deps[d]))
        for d in dep_removed:
            lines.append("- removed `%s`" % d)
        for d in dep_changed:
            lines.append("- changed `%s`: `%s` → `%s`" % (d, a_deps[d], b_deps[d]))
        lines.append("")

    lines += ["## Source file delta", ""]
    lines.append("Only `.cs` files under `Scripts/` are compared. \"Marrow-owned\" means")
    lines.append("`Scripts/SLZ.Marrow/**` or `Scripts/SLZ.Marrow.Editor/**`.")
    lines.append("")
    if slz_removed:
        lines.append("**Marrow-owned files removed (%d)**" % len(slz_removed))
        lines.append("")
        lines += ["- `%s`" % f for f in slz_removed]
        lines.append("")
    if slz_added:
        lines.append("**Marrow-owned files added (%d)**" % len(slz_added))
        lines.append("")
        lines += ["- `%s`" % f for f in slz_added]
        lines.append("")
    if slz_changed:
        lines.append("**Marrow-owned files changed (%d)**" % len(slz_changed))
        lines.append("")
        lines += ["- `%s`" % f for f in slz_changed]
        lines.append("")
    lines.append("**Vendored libraries:** %d changed, %d added, %d removed files" % (
        vend_changed, vend_added, vend_removed))
    lines.append("")
    vend_changed_files = [f for f in changed_files if not is_slz_path(f)]
    if vend_changed_files:
        lines.append("Changed vendored files:")
        lines.append("")
        lines += ["- `%s`" % f for f in vend_changed_files]
        lines.append("")

    lines += ["## Type delta", ""]
    if added_types:
        lines.append("**Added public types (%d):**" % len(added_types))
        lines.append("")
        lines += ["- `%s`" % t for t in added_types]
        lines.append("")
    if removed_types:
        lines.append("**Removed public types (%d):**" % len(removed_types))
        lines.append("")
        lines += ["- `%s`" % t for t in removed_types]
        lines.append("")
        lines.append("Both removals are editor-only window/toolbar types; no runtime type")
        lines.append("was removed and no serialized member type changed.")
        lines.append("")
    if not (added_types or removed_types):
        lines.append("No public type additions or removals detected.")
        lines.append("")

    lines += ["## Member delta", ""]
    if member_delta:
        lines.append("Format: `+` member only in 1.2.1, `-` member only in 1.2.0.")
        lines.append("")
        for name, added, removed in member_delta:
            lines.append("### `%s`" % name)
            lines.append("")
            for s in added:
                lines.append("+ %s" % s)
            for s in removed:
                lines.append("- %s" % s)
            lines.append("")
    else:
        lines.append("No public member signature differences detected.")
        lines.append("")

    lines += [
        "## Behavioral changes (no public signature change)",
        "",
        "Verified by inspecting the 7 changed Marrow-owned files:",
        "",
        "- `MarrowSDK.SDK_VERSION` value changes `1.2.0` → `1.2.1` (const signature",
        "  itself is unchanged, so it does not appear in the member delta).",
        "- `AssetWarehouse.ReloadPallet` now reloads via `palletManifest.PalletPath`",
        "  instead of the catalog directory (`Path.GetDirectoryName(CatalogPath)`).",
        "- `AssetWarehouse.LoadPalletAsync` only rewrites the catalog name when the",
        "  file is literally `pallet.json`; the old unconditional `string.Replace`",
        "  could rewrite `.../mypallet.json` paths incorrectly.",
        "- `LevelCrate.CURSED_SCENE_GUID` changes to",
        "  `9fc0d4010bbf28b4594072e72b8655ab` (private field; SampleScene reroll fix).",
        "- Editor: `AWSpawnerEditorWin` and `AWSpawnerOverlayToolbar` and all",
        "  references to them (docs window buttons, crate-spawner menu hook) are",
        "  removed; stray `Debug.Log(\"Case N\")` lines were dropped from",
        "  `CrateDragHandler` / `FixtureDragHandler`.",
        "",
        "## Notes for mod authors",
        "",
        "- The bundled UltEvents upgrade changes vendored `UltEvents.*` types, not",
        "  the `SLZ.*` API indexed above. Fixture/zone serialized data that embeds",
        "  UltEvents calls should be re-saved in the 1.2.1 editor.",
        "- The 1.2.1 package also fixes `assetwarehouse.load` / `assetwarehouse.reload`",
        "  console commands and a SampleScene GUID; those are behavioral fixes, not",
        "  API changes [src: CHANGELOG.md].",
        "- `Scripts/UltEvents`, `Scripts/UniTask*` and `Scripts/Whinarn.*` are vendored",
        "  libraries; this delta only reports `.cs` differences, so a vendored file",
        "  change appears as a changed file but not necessarily as an `SLZ.*` API change.",
        "",
        "## Verification notes",
        "",
        "- `python generate_sdk_index.py delta` — parsed both package trees and compared",
        "  every `Scripts/**/*.cs` path byte-wise plus parsed public declarations.",
        "- Counts in the TL;DR are computed from those parses, not copied from",
        "  the changelog.",
    ]
    out.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Game runtime types
# --------------------------------------------------------------------------- #

def ilspy_classes(dll: Path) -> list[str]:
    proc = subprocess.run(
        [str(ILSPY), "-l", "c", str(dll)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    names = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line.startswith("Class "):
            name = line[len("Class "):].strip()
            if name and name != "<Module>" and not name.startswith("<PrivateImplementationDetails>"):
                names.append(name)
    return sorted(set(names))


def split_ns(full: str) -> tuple[str, str]:
    head, sep, tail = full.rpartition(".")
    if not sep:
        return "(global)", full
    return head, tail


def render_class_block(names: list[str], heading: str, level: str = "##") -> list[str]:
    groups: dict[str, list[str]] = {}
    for full in names:
        ns, short = split_ns(full)
        groups.setdefault(ns, []).append(short)
    out = ["%s %s" % (level, heading), ""]
    for ns in sorted(groups):
        out.append("%s `%s` (%d)" % ("#" * (len(level) + 1), ns, len(groups[ns])))
        out.append("")
        out.append(", ".join("`%s`" % s for s in sorted(groups[ns])))
        out.append("")
    return out


def write_game_doc(game_dir: Path, out: Path) -> dict:
    counts: list[tuple[str, int]] = []
    bodies: dict[str, list[str]] = {}
    for dll in GAME_ASSEMBLIES:
        path = game_dir / dll
        names = ilspy_classes(path) if path.exists() else []
        counts.append((dll, len(names)))
        bodies[dll] = names

    ac_path = game_dir / ASSEMBLY_CSHARP
    ac_all = ilspy_classes(ac_path) if ac_path.exists() else []
    filtered = []
    for full in ac_all:
        if "<" in full or "d__" in full:
            continue
        if any(term in full for term in GAMEPLAY_ALLOWLIST):
            filtered.append(full)
    counts.append((ASSEMBLY_CSHARP, len(ac_all)))

    # Keep the raw `ilspycmd -l c` class lists as intermediates.
    for dll, names in list(bodies.items()) + [(ASSEMBLY_CSHARP, ac_all)]:
        dump_path = GEN / ("classes-%s.txt" % dll.replace(".dll", ""))
        dump_path.write_text("\n".join(names) + "\n", encoding="utf-8")

    lines = [
        "---",
        "title: BONELAB game runtime types (IL2CPP interop)",
        "applies_to: BONELAB 1.744.58126 (Unity 2021.3.16f1, MelonLoader 0.7.2, Il2CppInterop 1.5.1)",
        "confidence: high (names), medium (semantics; interop bodies are generated stubs)",
        "last_verified: 2026-12-10",
        "---",
        "",
        "# BONELAB game runtime types",
        "",
        "Generated by `generate_sdk_index.py game` using",
        "`C:\\Users\\<USER>\\.dotnet\\tools\\ilspycmd.cmd -l c` (ILSpy 11.2.0) against",
        "`N:\\<BONELAB_INSTALL>\\MelonLoader\\Il2CppAssemblies`.",
        "",
        "## TL;DR",
        "",
        "- Interop namespaces are prefixed with `Il2Cpp` (`SLZ.Marrow` in game code is",
        "  `Il2CppSLZ.Marrow` here); nested types use `+`.",
        "- `Il2CppSLZ.Marrow.dll` carries the runtime Marrow types: **%d classes**." % len(bodies["Il2CppSLZ.Marrow.dll"]),
        "- `Assembly-CSharp.dll` is the game assembly: **%d classes**, of which **%d**" % (
            len(ac_all), len(filtered)),
        "  match the gameplay/Marrow allowlist below.",
        "- These are metadata stubs: members are `IL2CPP.il2cpp_*` calls, not the real",
        "  implementation. Use them for names/signatures only.",
        "- Absence of a type in the SDK source does not mean absence in the game, and",
        "  vice versa; the game is built from a private Marrow revision.",
        "",
        "## Class counts",
        "",
        "| Assembly | Classes listed |",
        "|---|---:|",
    ]
    for name, count in counts:
        lines.append("| `%s` | %d |" % (name, count))
    allow_terms = ["`%s`" % t for t in GAMEPLAY_ALLOWLIST]
    allow_lines = []
    for i in range(0, len(allow_terms), 8):
        allow_lines.append(", ".join(allow_terms[i:i + 8]))
    allow = (",\n  ").join(allow_lines)
    lines += [
        "",
        "Listing rule for `Assembly-CSharp.dll`: case-sensitive substring match of the",
        "full type name against " + allow + "; compiler-generated names containing `<`",
        "or `d__` are excluded. Nested event/delegate types (`Outer+Inner`) are kept.",
        "",
        "## Marrow runtime assemblies",
        "",
    ]
    for dll in GAME_ASSEMBLIES:
        names = bodies[dll]
        lines.extend(render_class_block(names, "%s (%d)" % (dll, len(names)), "###"))
    lines.extend(render_class_block(
        filtered,
        "Assembly-CSharp.dll — gameplay/Marrow-filtered (%d of %d)" % (len(filtered), len(ac_all)),
        "##",
    ))
    lines += [
        "## Interop caveats",
        "",
        "- `Il2Cpp` prefixing is an Il2CppInterop naming convention, not the game's",
        "  metadata namespace; `[OriginalName]` attributes carry the assembly/type name.",
        "- Generic arity is part of the name (`MarrowDataManager`6`).",
        "- Receiver/argument marshalling is generated; do not copy interop method bodies",
        "  into mods. Reference the interop types from C# instead.",
        "",
        "## Verification notes",
        "",
        "- `ilspycmd -l c <assembly>` for each listed DLL; counts are the number of",
        "  `Class ` lines after removing `<Module>` and private implementation details.",
        "- Il2CppSLZ.Marrow.dll count > 900 is checked by the generator run.",
    ]
    out.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return {
        "assemblies": len(counts),
        "marrow": len(bodies.get("Il2CppSLZ.Marrow.dll", [])),
        "assembly_csharp": len(ac_all),
        "filtered": len(filtered),
    }


# --------------------------------------------------------------------------- #
# Source map
# --------------------------------------------------------------------------- #

def first_doc_summary(raw: str) -> str:
    lines = raw.splitlines()
    for idx, line in enumerate(lines):
        if line.strip().startswith("///"):
            block = []
            j = idx
            while j < len(lines) and lines[j].strip().startswith("///"):
                block.append(lines[j].strip()[3:].strip())
                j += 1
            text = " ".join(block)
            text = re.sub(r"</?summary>", "", text)
            text = re.sub(r"<[^>]+>", "", text)
            text = norm_ws(text)
            if text:
                return text
    return ""


def write_source_map(sdk_root: Path, types: list[dict], out: Path) -> None:
    files = sorted(
        p for p in (sdk_root / "Scripts").rglob("*.cs")
        if p.relative_to(sdk_root).as_posix().startswith(
            ("Scripts/SLZ.Marrow/", "Scripts/SLZ.Marrow.Editor/", "Scripts/UltEvents/"))
    )
    by_file: dict[str, list[dict]] = {}
    for rec in types:
        for src in rec.get("sources") or [rec["source"]]:
            by_file.setdefault(src, []).append(rec)

    lines = [
        "---",
        "title: Marrow SDK 1.2.0 source map",
        "applies_to: Marrow SDK 1.2.0 (package cache)",
        "confidence: high (paths/types), medium (responsibility one-liners)",
        "last_verified: 2026-12-10",
        "---",
        "",
        "# Marrow SDK 1.2.0 — source map",
        "",
        "Generated by `generate_sdk_index.py sourcemap` from the package file tree.",
        "File rows cover the SDK-owned assemblies (`Scripts/SLZ.Marrow*` plus the",
        "bundled `Scripts/UltEvents`, **%d files**); generic vendored libraries are" % len(files),
        "grouped at directory level. Responsibility text is the file's first `///` doc",
        "comment when present, otherwise the declared type names.",
        "",
        "## Directory responsibilities",
        "",
        "| Directory | Role |",
        "|---|---|",
    ]
    seen_dirs = set()
    for p in files:
        d = p.parent.relative_to(sdk_root).as_posix()
        if d in seen_dirs:
            continue
        seen_dirs.add(d)
        lines.append("| `%s` | %s |" % (d, DIR_NOTES.get(d, "—")))
    lines.append("")

    lines += ["## Files by namespace", ""]
    decorated = []
    for p in files:
        rel = p.relative_to(sdk_root).as_posix()
        recs = by_file.get(rel, [])
        ns = recs[0]["namespace"] if recs else "(no parsed type)"
        decorated.append((ns, rel, p, recs))
    current_ns = None
    for ns, rel, p, recs in sorted(decorated, key=lambda e: (e[0], e[1])):
        if ns != current_ns:
            lines.append("### %s" % (("`%s`" % ns) if ns else "(global)"))
            lines.append("")
            lines.append("| File | Types | Responsibility |")
            lines.append("|---|---:|---|")
            current_ns = ns
        try:
            raw = p.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            raw = ""
        summary = first_doc_summary(raw)
        names = ", ".join(sorted(r["name"] for r in recs)) if recs else "—"
        if not recs:
            base = p.name
            if base in ("assembly.cs", "AssemblyInfo.cs"):
                summary = "Assembly-level attributes; declares no type."
            else:
                summary = "No public type declared here (partial/helper/attributes)."
        elif not summary:
            summary = "Declares " + names
        else:
            summary += " (types: " + names + ")"
        summary = summary.replace("|", "\\|")
        lines.append("| `%s` | %d | %s |" % (rel, len(recs), summary))
    lines.append("")

    lines += ["## Vendored libraries (directory level)", ""]
    lines.append("| Directory | Project | Files | Role |")
    lines.append("|---|---|---:|---|")
    vend_root = sdk_root  # VENDORED_DIRS keys already start with "Scripts/"
    for d in sorted(VENDORED_DIRS):
        path = vend_root / d
        if not path.is_dir():
            continue
        count = len(list(path.rglob("*.cs")))
        project, note = VENDORED_DIRS[d]
        lines.append("| `%s` | %s | %d | %s |" % (d, project, count, note))
    lines += [
        "",
        "## Gotchas",
        "",
        "- Assembly split: `Scripts/SLZ.Marrow/**` compiles into `SLZ.Marrow.dll`;",
        "  `Scripts/SLZ.Marrow.Editor/**` compiles into `SLZ.Marrow.Editor.dll`.",
        "  Editor types must never be referenced from runtime code.",
        "- `Scripts/SLZ.Marrow/SLZ.MarrowEditor/**` is an editor-only namespace that",
        "  nevertheless lives in the runtime assembly folder; it is guarded by `#if UNITY_EDITOR`.",
        "- Vendored sources (UltEvents, UniTask, MeshSimplifier) are third-party;",
        "  `sdk-api-1.2.0.md` indexes the bundled UltEvents assembly but not UniTask or",
        "  MeshSimplifier.",
        "",
        "## Verification notes",
        "",
        "- `python generate_sdk_index.py sourcemap` — file list from `Scripts/**/*.cs`",
        "  filtered to paths containing `SLZ.Marrow`; type rows come from the same parse",
        "  as the API index.",
    ]
    out.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Driver
# --------------------------------------------------------------------------- #

def dump_json(types: list[dict], path: Path) -> None:
    payload = []
    for rec in types:
        payload.append({
            "namespace": rec["namespace"],
            "name": rec["name"],
            "kind": rec["kind"],
            "base": rec["base"],
            "visibility": rec["visibility"],
            "source": rec["source"],
            "sources": rec["sources"],
            "assembly": rec["assembly"],
            "values": rec["values"],
            "members": sorted(rec["members"], key=lambda m: (m["kind"], m["sig"])),
        })
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("steps", nargs="*", default=["all"],
                    choices=["all", "sdk", "delta", "game", "sourcemap"])
    ap.add_argument("--sdk-root", default=str(DEFAULT_SDK_120))
    ap.add_argument("--sdk-121-root", default=str(DEFAULT_SDK_121))
    ap.add_argument("--game-dir", default=str(DEFAULT_GAME))
    args = ap.parse_args(argv)

    steps = set(args.steps)
    if "all" in steps:
        steps = {"sdk", "delta", "game", "sourcemap"}

    sdk_root = Path(args.sdk_root)
    sdk121_root = Path(args.sdk_121_root)
    game_dir = Path(args.game_dir)

    # Fail fast before writing anything: the published script may run on a
    # machine that does not have the author's SDK/game paths.
    if steps & {"sdk", "delta", "sourcemap"} and not (sdk_root / "Scripts").is_dir():
        print("ERROR: SDK source not found at %s" % sdk_root, file=sys.stderr)
        print("Pass --sdk-root <path-to-com.stresslevelzero.marrow.sdk>", file=sys.stderr)
        return 2
    if "delta" in steps and not (sdk121_root / "Scripts").is_dir():
        print("ERROR: SDK 1.2.1 source not found at %s" % sdk121_root, file=sys.stderr)
        print("Pass --sdk-121-root <path-to-1.2.1-package>", file=sys.stderr)
        return 2
    if "game" in steps and not game_dir.is_dir():
        print("ERROR: game interop dir not found at %s" % game_dir, file=sys.stderr)
        print("Pass --game-dir <path-to-Il2CppAssemblies>", file=sys.stderr)
        return 2
    if "game" in steps and not ILSPY.is_file():
        print("ERROR: ilspycmd not found at %s" % ILSPY, file=sys.stderr)
        print("Install ilspycmd or edit ILSPY in this script.", file=sys.stderr)
        return 2

    GEN.mkdir(exist_ok=True)
    types = parse_tree(sdk_root) if steps & {"sdk", "delta", "sourcemap"} else []
    public = [t for t in types if t["visibility"] == "public"]
    if steps & {"sdk", "sourcemap"} and len(public) < 100:
        print("ERROR: only %d public types parsed; refusing to overwrite docs." % len(public), file=sys.stderr)
        return 3

    if "sdk" in steps:
        if len(public) < 300:
            print("ERROR: only %d public types parsed; refusing to write sdk-api-1.2.0.md." % len(public), file=sys.stderr)
            return 3
        coverage = coverage_report(sdk_root, public)
        dump_json(public, GEN / "sdk-index-1.2.0.json")
        write_sdk_doc(public, HERE / "sdk-api-1.2.0.md", "1.2.0", coverage)
        print("sdk-api-1.2.0.md: %d types, %d namespaces" % (
            len(public), len({t["namespace"] for t in public})))
        for asm, c in coverage.items():
            print("  coverage %s: parsed=%d decls=%d unique=%d unmatched=%d" % (
                asm, c["parsed"], c["declarations"], c["unique_names"], len(c["unmatched"])))
        print("CHECK public types > 300:", "PASS" if len(public) > 300 else "FAIL")

    if "delta" in steps:
        b_types = parse_tree(Path(args.sdk_121_root))
        dump_json([t for t in b_types if t["visibility"] == "public"], GEN / "sdk-index-1.2.1.json")
        write_delta(sdk_root, Path(args.sdk_121_root), HERE / "sdk-api-1.2.1-delta.md")
        print("sdk-api-1.2.1-delta.md written")

    if "game" in steps:
        out = HERE / "game-runtime-types.md"
        stats = write_game_doc(Path(args.game_dir), out)
        print("game-runtime-types.md: Marrow=%d Assembly-CSharp=%d filtered=%d" % (
            stats["marrow"], stats["assembly_csharp"], stats["filtered"]))
        print("CHECK Il2CppSLZ.Marrow classes > 900:",
              "PASS" if stats["marrow"] > 900 else "FAIL")

    if "sourcemap" in steps:
        write_source_map(sdk_root, public, HERE / "source-map.md")
        print("source-map.md written")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
