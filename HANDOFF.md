# BONELAB Marrow research — handoff and operating manual

Last updated: **2026-12-12**  
Repository: **https://github.com/bwapst/DeepsSeekBonelabResearch**  
Published HEAD before this handoff commit: **`fce27b3`** (the handoff commit follows it; always verify current HEAD)  
Working KB: **`%USERPROFILE%\.omp\work\marrow-kb`**  
Published clone: **`%USERPROFILE%\.omp\work\DeepsSeekBonelabResearch`**

Read this file first, then `AGENTS.md`, then the routing table in `README.md` or `ENTRYPOINT.md`. This project is a research knowledge base about modding **BONELAB**, the **Marrow SDK**, **Marrow Backlot**, and the community **Extended Marrow SDK**. The goal is deep, source-grounded, reproducible documentation for humans and coding agents who build complex BONELAB mods.

---

## 0. The five non-negotiables

1. **At least one dedicated privacy agent must work on every research wave.** Its job is to remove personal links and personal information from documentation, not to write content. It runs again after the final content edits, immediately before publication.
2. **At least one independent verification agent must work on every research wave.** It must not be a writer for the same material. It checks the documentation against SDK source, decompiled game assemblies, installed mods, and reproducible scans. "The writer says it is correct" is not verification.
3. **New or corrected documentation must be uploaded to the GitHub repository.** An unpublished local doc is unfinished work.
4. **Source wins.** If a summary, an old KB doc, a wiki page, or a remembered API contradicts the SDK source or the game's IL2CPP interop assembly, the source wins and the doc is corrected.
5. **No fabricated runtime observations.** If Unity/game/device testing was not performed, say so and mark the claim `[INFERENCE]` or `[UNVERIFIED]`.

These are mandatory roles and gates, not optional polish. A wave with writers but no privacy agent and no independent verifier is not complete.

---

## 1. Current state

- **44 published markdown docs**, roughly **21,000 lines**, **1,801 validated citations** at the last handoff.
- Single-file bundle: **44 sections**, `marrow-kb.full.md`.
- Published repo before this handoff: **55 files**, including `audit.md`, `audit-avatar.md`, `tools/`, and API indexes; this file adds one more.
- Current docs cover ecosystem/setup, warehouse/crates/pallets, runtime systems, editor/Backlot, Extended SDK, code modding, workflows, pitfalls, pallets/serialization, game internals, avatars, levels, weapons, NPCs, custom components, vehicles, save data, Quest, shaders, LabFusion, debugging, architecture, UI, level scripting, audio/VFX, and avatar import/runtime/performance.
- Latest completed wave: **custom avatars** — `33-avatar-modding-and-import.md`, `34-avatar-runtime-and-selection.md`, `35-avatar-performance-and-case-studies.md`, plus corrections to `12-avatar-and-rig-authoring.md`.
- Current known-good audit reports: `audit.md` (docs 01–16, 17 where it intersects), `audit-avatar.md` (12, 33–35), plus internal wave reports in `_research/`.

Verify the current state rather than trusting this snapshot:

```bat
cd "%USERPROFILE%\.omp\work\DeepsSeekBonelabResearch"
git fetch origin
git status
git log --oneline -5
python _research\validate_citations.py
python _research\build_bundle.py
```

Numbers drift. If the README status, the bundle section count, and the actual files disagree, fix the docs and rebuild after the research/audit pass.

---

## 2. Mandatory agent topology

Use separate agents with separate file ownership. The exact tools matter less than the separation of duties.

| Role | Required? | Writes? | Job |
|---|---:|---|---|
| Research writers | yes, 1–4 | yes, one file each | Research assigned slices and write source-grounded docs. |
| Independent verifier | **yes, at least 1** | no (report only) | Re-derive facts from source/decompiles/local data; find compile-breaking names, stale counts, contradictions, uncited claims. |
| Privacy agent | **yes, at least 1** | yes, redaction only | Scan current docs, new docs, scripts, and published tree for personal/machine-identifying data; redact; report. |
| Integrator | yes, 1 | routing/bundle/publish | Update routes, cross-links, bundle order, counts; run gates; publish. |
| Scout | optional | no | Map a repository, API surface, or corpus before slicing. Use when locations are unknown. |

**Hard rules**

- A writer must not be the verifier for their own document.
- The privacy agent must run **after** writers and fixers have stopped editing. A privacy pass before final edits is stale.
- The verifier must be read-only with respect to audited docs. Findings go in `_research/audit-*.md`; a separate fixer/integrator applies them.
- One file has one owner. Do not let two writers edit the same doc.
- If an agent is blocked, it may ask another agent for a specific fact, but it must not silently rewrite another agent's file.

Recommended shape for a large wave: **3 parallel writers + 1 independent verifier + 1 privacy agent + 1 integrator**. For a small correction, a writer plus one independent verifier and one privacy pass is enough — but both roles still exist.

---

## 3. Research workflow

### Phase A — Reconnaissance

1. Read `AGENTS.md` and the relevant existing docs. Do not duplicate a topic that already has a deep dive.
2. Identify the exact source of truth for every claim: SDK source, Extended dummy/source, game interop, installed content, public wiki/web.
3. Map the slice: what the new doc owns, what it links to, what it must not repeat.
4. Decide the file name and one owner. New topic docs use the next free number, e.g. `36-...md`. Do not renumber existing docs.

### Phase B — Parallel writing

Each writer gets:
- Target file and non-goals.
- Existing docs to read first.
- Source paths and version pins.
- Citation/format/PII contract.
- Acceptance length, required sections, and verification commands.
- A rule that unresolved claims are marked `[UNVERIFIED]`, never guessed.

### Phase C — Independent verification

The verifier:
- Reads the new docs and the sources independently.
- Checks exact type/member names, namespaces, signatures, serialized fields, line numbers, and corpus counts.
- Flags compile-breaking snippets, wrong units, stale totals, contradictions with other docs, and unsupported runtime claims.
- Writes `_research/audit-<wave>.md` with severity, doc:line, evidence, and an exact correction.
- Does **not** edit the audited docs.

### Phase D — Fix and re-check

Apply findings in the owning docs. Ask the verifier for a short **post-fix recheck** of the applied items. Do not accept "fixed" without a check if the finding was compile-breaking or a numeric contradiction.

### Phase E — Privacy

The privacy agent scans the final docs, scripts, and published tree; redacts; verifies citations still resolve; writes a report. It must run after the last content edit, not before.

### Phase F — Integration and publication

The integrator updates routing/counts/bundle, runs all gates, publishes, commits, pushes, and verifies the remote HEAD. See §9.

---

## 4. Source hierarchy and environment

The authoritative local working set is the private KB plus the installed SDK/game/research trees. Published docs must not expose the private machine layout.

| Source | Typical location | Use |
|---|---|---|
| Marrow SDK 1.2.0 source | `%USERPROFILE%\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0` | Primary authoring/runtime source; field tables, editor code, crate/pallet behavior |
| Marrow SDK 1.2.1 source | `%USERPROFILE%\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk` | Delta checks against 1.2.0 |
| Marrow Backlot 1.2.0 | `%USERPROFILE%\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.backlot@1.2.0` | Level/fixture assets and authoring |
| Extended SDK repos | `%USERPROFILE%\marrow-research\extended` | Dummy scripts, game-side facsimiles, repo/PATCH/Labworks comparisons |
| BONELAB game interop | `<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies` | Real runtime type/member surface |
| BoneLib | `<BONELAB_INSTALL>\Mods\BoneLib.dll` | Code-mod APIs |
| LabFusion | `<BONELAB_INSTALL>\Mods\LabFusion.dll` | Multiplayer/avatar sync behavior |
| Installed content | `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods` | Real pallets, bundles, avatar/level/weapon corpus |
| Public wiki/pages | Stress Level Zero wiki, mod.io, creator docs | User-facing setup; verify against source |

Discovery notes:

- BONELAB install: find the folder containing `BONELAB_Steam_Windows64.exe`; check Steam `libraryfolders.vdf` and the `1592190` app manifest. Do not assume a drive letter.
- `ilspycmd` on Windows needs a **Windows path** such as `N:/<BONELAB_INSTALL>/...`; an MSYS path such as `/n/Video Games/...` may be rejected even though bash can read it.
- Decompiler used here: `%USERPROFILE%\.dotnet\tools\ilspycmd.cmd`.
- UnityPy 1.25.4 is used for read-only bundle/prefab scans. Installed content is read-only; never modify mod/game files.
- If the local SDK/game layout is absent, clone the GitHub repo and re-point the tool paths; do not pretend local scans were run.

### Version pins to check first

- Unity **2021.3.16f1** for the supported content project.
- Marrow SDK **1.2.0** locally / **1.2.1** registry snapshot; avatar code is byte-identical across those versions.
- Marrow Backlot **1.2.0**.
- Extended package **1.2.1**.
- BONELAB build **1.744.58126** (`[INFERENCE]` Patch 6 + Oct-2024 hotfix).
- MelonLoader **0.7.2**, Il2CppInterop **1.5.1**, BoneLib **3.1.4** installed, LabFusion **1.14.3**.

If a version changes, snapshot the new package/game assembly, diff it, update `01-ecosystem-and-setup.md`, regenerate/update the API index, and mark which claims target which version.

---

## 5. Documentation contract

Every topic doc follows the existing house style:

```markdown
---
title: ...
applies_to: ...
confidence: high/medium/low for ...
last_verified: YYYY-MM-DD
---

# Title

## TL;DR
## 1. ...
...
## Gotchas
## Verification notes
## Open questions
```

Rules:

- **No duplicate deep dives.** `12` owns the full avatar field tables; `33` owns import; `34` owns runtime/selection; `35` owns measured performance. Link, don't copy.
- **Citations at claim level.** Use `[src: Scripts/...:line]`, `[src: ext/...:line]`, `[game: Il2CppSLZ.Marrow.dll › Type]`, `[local: ...]`, `[web: URL]`.
- **Exact lines.** Cite the declaration/assignment/body that supports the claim, not a whole file. Re-read anchors after edits.
- **Mark uncertainty.** `[INFERENCE]` for reasoning from field names/signatures; `[UNVERIFIED]` for native behavior, device behavior, or missing repro.
- **No invented members.** If it is not in source/decompile, it does not go in a signature table.
- **No full third-party JSON/assets.** Short redacted snippets only; no binaries, game assets, or redistributable mod content.
- **No PII.** Use `<USER>`, `<BONELAB_INSTALL>`, `<MODS>`, `<timestamp>`. Public mod creator handles are allowed attribution; private paths, save names/hashes/timestamps, emails, IDs, IPs, tokens are not.
- **Update the status numbers** in `README.md` and `_research/repo-readme.md` after adding docs; rebuild the bundle.

---

## 6. Verification gates

Run from the local KB unless stated otherwise.

```bat
python _research\validate_citations.py
python _research\build_bundle.py
python -m py_compile _research\publish.py _research\scan_avatars_perf.py _research\scan_avatar_textures.py
```

Expected:

- Citation validator exits `0`; every `[src:]`, `[wiki:]`, `[game:]` resolves to a real file and in-range line.
- Bundle builder exits `0`; section count equals the `ORDER` entry count and includes all docs.
- Link check: no broken relative `.md` links.
- Independent verifier reports no unresolved P0/P1/P2 findings before publication. P3s must be either fixed or explicitly accepted with a reason.
- No unfilled placeholder sections, no "TODO", no fake fallback.

Published preflight:

```bat
cd "%USERPROFILE%\.omp\work\DeepsSeekBonelabResearch"
python ..\marrow-kb\_research\publish.py
git status --short
```

Then inspect the published clone: docs present, bundle sections, no real username/install root/email/save data, links resolve. The `publish.py` sanitizer is not proof; the privacy agent's independent scan is.

**Do not run Unity or BONELAB and claim runtime verification** unless the user asked for it and you actually did it. Static source/decompile/local-corpus research is the default.

---

## 7. Privacy and personal-information protocol

Mandatory. The published repo is public; the private working tree is not.

### What counts as personal/machine-identifying

- Windows usernames and profile paths (`C:\Users\<name>`), drive-specific game paths, hostnames.
- Real save filenames, timestamps, ciphertext/base64 prefixes, hashes.
- Emails, Steam/Discord IDs, routable IPs, tokens, credentials.
- Full third-party pallet/manifest JSON, private creator data, or complete inventory dumps that fingerprint the user.
- Exact machine-state timestamps that are not needed as evidence.

Public mod creator handles for attribution are allowed. Machine-state dates used as measurement evidence are allowed only when they are not identity-bearing; prefer generalizing.

### Redaction rules

- Use `C:\Users\<USER>`, `<BONELAB_INSTALL>`, `<MODS>`, `<timestamp>`.
- Preserve citation validity. If a `[src:]`/`[wiki:]`/`[game:]` path is redacted, update or remove it and run the validator.
- `_research/`, `_BRIEF.md`, private routing files, and the generated bundle are **not published**.
- Never rewrite git history without explicit user authorization. If a real leak reaches public history, stop, report it, and ask; a normal revert does not unpublish old blobs.
- The privacy agent must complete a **second pass after the final content edits**, and its report must list every change and residual risk.

### Current baseline

- Published tree at the last handoff is clean: no real username, profile path, email, ID, token, save data, or complete third-party JSON.
- `publish.py` sanitizes known local paths; it is not a proofreader.
- Public docs 33–35 use `<MODS>`/`<BONELAB_INSTALL>` and no real private paths.

---

## 8. Publishing to GitHub

The repo is the deliverable. Every completed wave must be uploaded.

1. Run the local gates in §6.
2. Run `python _research\publish.py` from the KB. It copies root docs, numbered docs, API docs, audits, and reusable tools, sanitizes paths, and rebuilds the published bundle.
3. Inspect `git status` in `%USERPROFILE%\.omp\work\DeepsSeekBonelabResearch`.
4. Commit only the changes this wave made. In omp, prefer the selective `commit` namespace rather than `git add -A`/`git commit -a` in a shared worktree.
5. `git push origin main`.
6. Verify `git ls-remote origin refs/heads/main` matches local HEAD, the worktree is clean, links resolve, and no PII was published.
7. Report the pushed HEAD in the final answer.

Do not leave local-only docs, uncommitted scripts, or an unpushed commit. If GitHub auth fails, report it and do not fabricate a push.

If a new doc is added, also update:

- `README.md` doc map and status/counts.
- `_research/repo-readme.md` (published README source).
- `AGENTS.md` routing.
- `ENTRYPOINT.md` routing.
- `_research/build_bundle.py` `ORDER` (if it should be in the bundle).
- `_research/publish.py` `ROOT_DOCS` only if the file is outside the numbered-doc glob.

---

## 9. Known limitations and unverified areas

Carry these forward instead of overclaiming:

- **Native IL2CPP bodies are opaque.** Signatures/fields are verified; method bodies, ordering, and callback timing are often `[UNVERIFIED]`.
- **`SwapAvatarCrate` cache/callback ordering** and whether `_avatarCrate` is updated before `onAvatarSwapped` are unverified. Treat Fusion's reimplementation as evidence, not proof.
- **No Unity Editor/game/device runs** were performed for most research. Quest budgets are guidance, not measured FPS/VRAM/PSS.
- **No Android-built avatar pallet** is installed; Quest avatar behavior is not directly measured.
- **Avatar menu grouping key** is inferred; `avatarGroupDictionary` internals are not readable.
- **LabFusion** is pinned to 1.14.3; newer versions may change avatar sync, messages, or download behavior.
- **Extended dummy types** are authoring/serialization scaffolding, not runtime implementations. `NpcAvatar`, `ForceAvatar`, `AvatarProxyMap` are old SDK Extras dummies, not current game types.
- **API index** is generated for 1.2.0 with a 1.2.1 delta; verify before using a newer SDK.
- **Validator scope.** `_research/validate_citations.py` checks `[src:]`, `[wiki:]`, `[game:]`. `[local:]` and `[web:]` are not automatically resolved.

---

## 10. Recommended next research waves

Confirm a real gap before starting; do not duplicate existing docs.

1. **New SDK/game version delta.** Snapshot the new package and game assembly, diff against 1.2.0/1.2.1, update version pins, regenerate API index, add a delta doc. Highest priority when the game updates.
2. **Avatar animation/viseme/face-tracking layer.** Docs 33–35 cover import/performance; the actual blendshape/animator/face-tracking driver is thin. Test what drives blendshapes, visemes, eye/face tracking, and custom Animator controllers.
3. **Quest device profiling.** Measure avatar/level load, frame time, memory, texture compression, and streaming on actual Quest hardware; turn the current budget guidance into observed data.
4. **LabFusion module authoring and sync edge cases.** Custom messages, modules, ownership, late join, avatar/content downloads, and host/client mismatch. Pin the tested Fusion version.
5. **Extended SDK weapon internals.** `29` covers attachments/ammo; deepen `Gun`/magazine/projectile/recoil/animation internals only if source/decompile supports it.
6. **Mod distribution and release engineering.** Pallet naming, versioning, dependencies, mod.io upload, load order, manifests, licensing/attribution. Avoid claiming a store workflow that was not verified.
7. **Level/game-mode case studies.** Real complex levels: checkpointing, encounters, VoidLogic, save interactions, multiplayer host authority.
8. **Automated CI for the KB.** Link checker, citation validator, bundle section check, PII regex, and a published-vs-local diff. The current checks are manual commands.

For every wave, write new docs as `36-...`, `37-...`, etc. Do not renumber existing files.

---

## 11. Copy-paste prompts for future agents

### Research writer

```text
You are a research writer for the BONELAB Marrow knowledge base.
Read C:\Users\<USER>\.omp\work\marrow-kb\HANDOFF.md first, then AGENTS.md and the existing docs for your topic.
Target file: <36-topic.md>. Own only this file.
Research from SDK/Extended/game source and installed content; cite exact lines; mark [INFERENCE]/[UNVERIFIED]; no PII; no duplicate coverage.
Write the doc, run python _research\validate_citations.py, and report line count, sources checked, and unresolved claims.
```

### Independent verifier

```text
You are the independent verifier. You did not write the docs under audit and you must not edit them.
Read HANDOFF.md, then audit <docs/files> against SDK/Extended/game source, installed content, and reproducible scans.
Prioritize compile-breaking API/namespace/signature errors, wrong counts/units, and contradictions with existing docs.
Write _research/audit-<wave>.md with severity, doc:line, evidence, exact correction, and verdict. Mark unresolved claims [UNVERIFIED].
Report P0/P1/P2/P3 findings; do not accept writer claims without source evidence.
```

### Privacy agent

```text
You are the privacy agent. Do not write research content.
Scan the current KB docs, new docs, scripts, and published tree for usernames/profile paths, save filenames/timestamps/hashes, emails, Steam/Discord IDs, IPs/hostnames, tokens, full third-party JSON, and private data.
Public mod creator handles are allowed attribution. Redact with <USER>, <BONELAB_INSTALL>, <MODS>, <timestamp>.
Preserve citations and run python _research\validate_citations.py. Write _research/privacy-<wave>.md listing every change and residual risk.
Do not rewrite git history. Run after the final content edits.
```

### Integrator / publisher

```text
You are the integrator. Read HANDOFF.md.
Update README, _research/repo-readme.md, AGENTS.md, ENTRYPOINT.md, cross-links, _research/build_bundle.py, and publish.py as needed.
Run the citation validator, bundle builder, link check, py_compile, independent verifier sign-off, and final privacy sign-off.
Publish with python _research\publish.py, inspect the clone, commit only this wave's changes, push origin main, and verify the remote HEAD.
Report changed files, counts, checks, and the pushed SHA. Never fabricate a push or a test.
```

---

## 12. Definition of done

A research wave is done only when all are true:

- [ ] The requested docs exist, are routed, and do not duplicate existing deep dives.
- [ ] Claims are source-grounded with exact citations; uncertain claims are marked.
- [ ] Independent verifier audit exists; no unresolved P0/P1/P2 findings.
- [ ] Privacy agent ran **after** the final edits; no PII in docs/scripts/published tree.
- [ ] Citation validator exits 0; bundle builder exits 0; links resolve.
- [ ] README/repo-readme status counts and bundle sections are current.
- [ ] Published repo contains the docs and any reusable tools.
- [ ] Commit is pushed; remote HEAD matches local; worktree clean.
- [ ] Final report names the checks run and any residual limitations.

If any box is unchecked, the wave is not done — continue working or state exactly what is blocked and what was tried.
