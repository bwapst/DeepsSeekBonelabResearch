# BONELAB Marrow SDK & Extended Marrow SDK — Research Knowledge Base

Source-grounded documentation for building BONELAB content and code mods with
the **Marrow SDK**, **Marrow Backlot**, the community **Extended Marrow SDK**,
and the runtime modding stack (MelonLoader, BoneLib, LabFusion).

> **Unofficial.** Not affiliated with or endorsed by Stress Level Zero.
> No game assets, decompiled game code, or redistributable mod files are
> included. See [DISCLAIMER.md](DISCLAIMER.md).
>
> **Scope since 2026-12-12: PCVR only.** Quest build/profiling notes are retained as
> history and are not expanded.

This repository is written to be read by both humans and AI agents. Every
non-obvious claim is cited to SDK source, a decompiled game type, an official
documentation page, a real installed mod, or a dated URL. The docs deliberately
separate **verified facts** from **inference** and **unverified behavior**.

## Start here

| If you are… | Read |
|---|---|
| New to the project | [`01-ecosystem-and-setup.md`](01-ecosystem-and-setup.md), then [`FAQ.md`](FAQ.md) |
| An AI agent | [`AGENTS.md`](AGENTS.md) — routing, invariants, fast checks |
| Looking for a compact injection file | [`ENTRYPOINT.md`](ENTRYPOINT.md) or [`marrow-kb.full.md`](marrow-kb.full.md) |
| Building a level | [`02-warehouse-crates-pallets.md`](02-warehouse-crates-pallets.md), [`04-editor-build-backlot.md`](04-editor-build-backlot.md), [`13-level-authoring-deep.md`](13-level-authoring-deep.md) |
| Building a custom item/spawnable | [`19-custom-spawnables-items.md`](19-custom-spawnables-items.md) |
| Building an avatar | [`12-avatar-and-rig-authoring.md`](12-avatar-and-rig-authoring.md), [`33-avatar-modding-and-import.md`](33-avatar-modding-and-import.md) |
| Avatar runtime/selection/save/multiplayer | [`34-avatar-runtime-and-selection.md`](34-avatar-runtime-and-selection.md) |
| Avatar performance and case studies | [`35-avatar-performance-and-case-studies.md`](35-avatar-performance-and-case-studies.md) |
| Game update history / version correlation | [`36-game-update-history.md`](36-game-update-history.md) |
| Avatar animation, eyes/head, visemes, face tracking | [`37-avatar-animation-and-face-tracking.md`](37-avatar-animation-and-face-tracking.md) |
| Distribution, repositories, install/update lifecycle | [`38-mod-distribution-and-repositories.md`](38-mod-distribution-and-repositories.md) |
| Custom NPCs from a donor's AI | [`39-custom-npcs-from-donor-ai.md`](39-custom-npcs-from-donor-ai.md), [`40-npc-model-and-audio-replacement.md`](40-npc-model-and-audio-replacement.md) |
| Building a gun | [`05b-extended-weapon-authoring.md`](05b-extended-weapon-authoring.md) |
| Building an NPC | [`18-npc-creation.md`](18-npc-creation.md) |
| Building a vehicle or destructible | [`21-vehicles-physics-destruction.md`](21-vehicles-physics-destruction.md) |
| Writing a code mod | [`06-code-modding-runtime.md`](06-code-modding-runtime.md), [`14-code-mod-recipes.md`](14-code-mod-recipes.md) |
| Adding custom runtime components | [`20-custom-runtime-components.md`](20-custom-runtime-components.md) |
| Adding save/progression | [`22-save-data-progression.md`](22-save-data-progression.md) |
| Shipping to Quest | [`23-quest-build-performance.md`](23-quest-build-performance.md) |
| Fixing materials/shaders | [`24-shaders-materials-urp.md`](24-shaders-materials-urp.md) |
| Multiplayer/LabFusion | [`25-labfusion-multiplayer.md`](25-labfusion-multiplayer.md) |
| Debugging a build/mod | [`26-debugging-tooling.md`](26-debugging-tooling.md) |
| Looking up an exact API | [`09-api-index/`](09-api-index/) |
| Finding a component in Extended | [`27-extended-component-map.md`](27-extended-component-map.md) |
| Weapon attachments/ammo | [`29-weapon-attachments-ammo.md`](29-weapon-attachments-ammo.md) |
| UI/BoneMenu/HUD | [`30-ui-and-bonemenu.md`](30-ui-and-bonemenu.md) |
| Level scripting/game modes | [`31-level-scripting-and-game-modes.md`](31-level-scripting-and-game-modes.md) |
| Audio/VFX | [`32-audio-and-vfx.md`](32-audio-and-vfx.md) |

## What is covered

- **Marrow SDK 1.2.0 / 1.2.1** — warehouse, barcodes, crates, pallets,
  Addressables, validation, packing, editor tooling, Backlot.
- **Extended Marrow SDK 1.2.1** — dummy-script mechanism, install matrix, forks,
  guns/ammo, NPCs/PuppetMaster, vehicles, destruction, save data, Blueprints,
  LateReferences, UI/Input, VoidLogic.
- **Game runtime** — IL2CPP interop types, spawn/pool pipeline, player/rig,
  weapons, NPC AI, zones/culling, physics, save/progression.
- **Code modding** — MelonLoader 0.7.2, Il2CppInterop, BoneLib, HarmonyX,
  LabFusion 1.14.3, compile-verified recipes.
- **Real data** — pallet/manifest/catalog/bundle formats, 88 installed mods,
  vanilla NPC prefab hierarchy, barcodes, artifact layouts.
- **Operations** — Quest/PC packing, shaders/URP, debugging/tooling,
  compatibility and failure tables.

## Verification

- Every `[src: path:line]` citation is mechanically checked to resolve to a real
  file and in-range line (1,987 validated citations).
- The code-mod recipe project was compiled against the installed BONELAB
  assemblies with `0 warnings / 0 errors`.
- The KB is 53 markdown docs (~22.1k lines), audited in waves: docs 01–16 (17 where it
  intersects) by the independent audit (verdict **pass after fixes**, no remaining Critical/Major
  findings), 18–28 by separate wave-2 audits, 29–32 by a dedicated wave-3 audit,
  33–35 by an avatar-wave audit, 36 by a game-history audit, 37 by a face-animation audit,
  38 by a distribution/repository audit, and 39/40 by two custom-NPC audits.
- Runtime claims that could not be observed in-game are marked `[INFERENCE]` or
  `[UNVERIFIED]`; no Unity Editor or in-game test was performed for most docs.

## Repository layout

```
HANDOFF.md               Operating manual and agent handoff
*.md                     Topic docs + FAQ/glossary/entry points
09-api-index/            Generated SDK/game API indexes and source map
tools/                   Citation validator, bundle builder, avatar corpus scanners, public CI checker
audit.md                 Independent audit report (docs 01–16)
audit-avatar.md          Avatar-wave audit (12, 33–35)
audit-avatar-face.md     Face-animation audit (37)
audit-mod-distribution.md  Distribution/repository audit (38)
audit-custom-npcs-clone.md  Donor-clone audit (39)
audit-npc-visual-audio.md  NPC model/audio audit (40)
marrow-kb.full.md        Single-file concatenation of the docs
```

## Using this with an agent

Give the agent `AGENTS.md` plus the one or two topic docs for the task. For a
single injection, use `marrow-kb.full.md` or the compact `ENTRYPOINT.md`.

## Corrections

This is research, not vendor documentation. If source or a newer game/SDK
release disagrees, the source wins. Open an issue or PR with the file, line, and
evidence.
