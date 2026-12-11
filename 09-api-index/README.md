---
title: API index generator and reference set
applies_to: Marrow SDK 1.2.0 / 1.2.1, BONELAB 1.744.58126
confidence: high
last_verified: 2026-12-10
---

# 09-api-index — generated API reference set

Everything here is produced by `generate_sdk_index.py` from local sources and
assemblies. Do not hand-edit the generated markdown; edit the script and re-run.

## Files

| File | What it is |
|---|---|
| `generate_sdk_index.py` | Deterministic generator: C# source scanner + `ilspycmd` class lister + Markdown writers. |
| `sdk-api-1.2.0.md` | Public API index for SDK 1.2.0: 320 types, 22 namespaces, 1,612 member signatures, grouped by namespace. |
| `sdk-api-1.2.1-delta.md` | 1.2.0 → 1.2.1 delta: source file changes, type removals, member signature comparison, behavioral notes. |
| `game-runtime-types.md` | Class inventory of BONELAB's IL2CPP interop assemblies, generated with `ilspycmd -l c`. |
| `source-map.md` | SDK source tree map: directory → role, file → (public) types + first doc summary. |
| `_generated/` | Intermediates: `sdk-index-1.2.0.json`, `sdk-index-1.2.1.json`, and raw `classes-<assembly>.txt` lists from `ilspycmd -l c`. |

`_generated/` is disposable: every file is rewritten on each run. Only class-name
lists are captured from ILSpy (no method-body decompilation).

## Inputs (hard-coded defaults, override with flags)

| Input | Default path |
|---|---|
| SDK 1.2.0 source | `C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0` |
| SDK 1.2.1 source | `C:\Users\<USER>\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk` |
| BONELAB interop DLLs | `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies` |
| Decompiler | `C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd` (ILSpy 11.2.0.10050) |

`ilspycmd` is used only with `-l c` (list classes). The script never
decompiles method bodies.

## Regeneration

Run from this directory (Windows paths; `python` must be 3.9+):

```bat
python generate_sdk_index.py                 :: everything
python generate_sdk_index.py sdk             :: sdk-api-1.2.0.md + JSON
python generate_sdk_index.py delta           :: sdk-api-1.2.1-delta.md + 1.2.1 JSON
python generate_sdk_index.py game            :: game-runtime-types.md
python generate_sdk_index.py sourcemap       :: source-map.md
```

Overrides:

```bat
python generate_sdk_index.py --sdk-root "D:\sdk-1.2.0" --sdk-121-root "D:\sdk-1.2.1" sdk delta
python generate_sdk_index.py --game-dir "D:\BONELAB\MelonLoader\Il2CppAssemblies" game
```

Requirements: `python` on PATH, `ilspycmd.cmd` at the hard-coded path (or edit
`ILSPY` in the script), and read access to the paths above. No network access.

## How the scanner works

- Strips `//`, `/* */`, string/char literals (replaced by `""`/`''`),
  `#if`/`#region` lines so braces inside non-code never break nesting.
- Tracks `namespace`/`type`/`block` context with a brace stack. Declarations at
  type-body level are recorded; method bodies are skipped.
- Records public `class`/`struct`/`interface`/`enum`/`delegate` declarations,
  including nested types and generic `where` constraints.
- Members: public fields, properties (with `{ get; private set; }` accessor
  text), methods, constructors, operators, events, indexers. Attributes and
  bodies are omitted; signatures are whitespace-normalized.
- `partial` classes declared in several files are merged; every source path is
  listed. `#if` branches are all kept (no preprocessor evaluation).
- Output order is fully sorted, so repeated runs are byte-identical.

Not modelled: call-site semantics, serialized data, default parameter values
other than their literal placeholder, `internal` bodies, IL2CPP stubs.

## Coverage assertion

The generator compares its parsed set against a regex count of public
declarations in the same trees and prints the result (`unmatched=0`):

| Tree | Parsed public types | Public declarations | Unique names |
|---|---:|---:|---:|
| `Scripts/SLZ.Marrow` | 163 | 164 | 158 |
| `Scripts/SLZ.Marrow.Editor` | 125 | 125 | 122 |
| `Scripts/UltEvents` | 32 | 40 | 32 |

Total 320 > 300. Declarations exceed types only because `partial` classes are
declared in multiple files (e.g. `SLZ.VRMK.Avatar` in `Avatar.cs`,
`AvatarGizmos.cs`, `AvatarSoftBody.cs`). Every public declaration name is
matched by a parsed type; `unmatched=0` for all three trees.

The Marrow-only count is 288 public types. 63 non-enum types declare no public
members in the SDK source (hollowed stubs such as `Zone`, `Circuit`,
`SpawnableCrate`); they are real source files, not parse misses.

## Caveats

- **Source-level, not the game's API.** SDK 1.2.0 is the local package cache.
  The game runs a private Marrow revision; use `game-runtime-types.md` for the
  runtime names actually present in BONELAB.
- **IL2CPP interop signatures are metadata stubs.** `game-runtime-types.md`
  names come from `ilspycmd -l c`; bodies are `IL2CPP.il2cpp_*` calls and are
  not the game's implementation. Interop namespaces carry an `Il2Cpp` prefix and
  nested types use `+`. Generic arity appears as a backtick suffix.
- **1.2.1 is source-only.** The delta compares the 1.2.0 package tree against
  the official 1.2.1 source package; there is no 1.2.1 compiled assembly to
  compare. It reports public signatures, not binary compatibility.
- **Vendored libraries.** `sdk-api-1.2.0.md` indexes the bundled `UltEvents`
  assembly (32 public types) because fixtures/zones serialize UltEvents calls.
  `UniTask*` and `Whinarn.UnityMeshSimplifier*` are excluded from member-level
  indexing to keep the document usable. UltEvents is not SLZ-authored.
- **Editor vs runtime.** `SLZ.MarrowEditor*` types live in the editor assembly
  (or in `#if UNITY_EDITOR` regions of a few runtime-assembly files). They are
  not available to runtime mods.
- The 1.2.0 tree's local `ScriptAssemblies` DLLs (`SLZ.Marrow.dll`,
  `SLZ.Marrow.Editor.dll`, dated 2025-03-16) are not used by this generator;
  source is authoritative for signatures.

## Verification notes

Commands run on 2026-12-10 from `09-api-index/`:

```bat
python generate_sdk_index.py
```

Output / assertions:

- `sdk-api-1.2.0.md`: **320 public types, 22 namespaces**; 1,612 member
  signatures (`_generated/sdk-index-1.2.0.json`).
  `CHECK public types > 300: PASS`.
- Coverage: `SLZ.Marrow` parsed=163 decls=164 unique=158 unmatched=0;
  `SLZ.Marrow.Editor` parsed=125 decls=125 unique=122 unmatched=0;
  `UltEvents` parsed=32 decls=40 unique=32 unmatched=0.
- `sdk-api-1.2.1-delta.md`: Marrow-owned source **7 changed, 0 added, 2 removed**
  files; **0 public types added, 2 removed**; **0 types with member changes**.
  UltEvents public types **32 → 56**.
- `game-runtime-types.md`: `Il2CppSLZ.Marrow.dll` **986** classes;
  Assembly-CSharp **2083** classes, **1142** after the allowlist filter.
  Other assemblies: VoidLogic.Core 14, VoidLogic.Engine 3, Algorithms 6,
  Algorithms.Unity 1, ModIO 85.
  `CHECK Il2CppSLZ.Marrow classes > 900: PASS`.
- `source-map.md`: 234 SDK-owned `.cs` files enumerated (200 under
  `Scripts/SLZ.Marrow*`, 34 under `Scripts/UltEvents`).
- Determinism: two consecutive `python generate_sdk_index.py` runs produced
  identical md5 sums for all four markdown files.
- Cross-check: `grep -rhoE "public (sealed |abstract |static |partial |readonly )*(class|struct|enum|interface) [A-Za-z_][A-Za-z0-9_]*" Scripts/SLZ.Marrow`
  yielded 164 declarations / 158 unique names, matching the coverage row.
- The 1.2.1 tree was read from the clean extraction (441 `.cs`) at the path
  above; the delta does not use the earlier truncated extraction.

## Open questions

- Whether the 1.2.1 registry package ships the same editor-window removals as
  the GitHub release tarball (`AWSpawnerEditorWin` / `AWSpawnerOverlayToolbar`);
  the local 1.2.1 source has no references to them.
- Whether any `SLZ.Marrow` public member changed only in its **value** (e.g.
  constants) beyond `MarrowSDK.SDK_VERSION`; the signature comparison cannot
  see values, so only the three obvious constants were checked by hand.
