# Marrow/BONELAB KB — agent entry point

Knowledge base root: `this repository root`. Read `AGENTS.md` there first; then the topic doc for your task. This file is the compact injection surface.

## What this covers

Marrow SDK 1.2.0/1.2.1, Marrow Backlot 1.2.0, community Extended Marrow SDK 1.2.1, BONELAB build `1.744.58126`, and runtime code modding (MelonLoader 0.7.2, BoneLib, LabFusion). Built 2026-12-10 from SDK source, decompiled IL2CPP assemblies, official wiki, GitHub/registry state, and all Extended forks.

## Route

| Task | Doc |
|---|---|
| Level/spawnable/avatar/pallet authoring | `02-warehouse-crates-pallets.md`, `04-editor-build-backlot.md`, `07-workflows-recipes.md` |
| Zones, circuits, fixtures, impact properties | `03-runtime-systems.md`, `13-level-authoring-deep.md` |
| Custom gun/NPC, Extended SDK | `05-extended-sdk.md`, `05b-extended-weapon-authoring.md` |
| NPC creation, spawning, encounters, ragdolls | `18-npc-creation.md` |
| Custom props/items/spawnables | `19-custom-spawnables-items.md` |
| Custom code + pallet components | `20-custom-runtime-components.md`, `28-mod-architecture-patterns.md` |
| Vehicles/joints/destruction | `21-vehicles-physics-destruction.md` |
| Save/progression | `22-save-data-progression.md` |
| Quest build/performance | `23-quest-build-performance.md` |
| Shaders/materials/URP | `24-shaders-materials-urp.md` |
| LabFusion multiplayer | `25-labfusion-multiplayer.md` |
| Debugging/tooling | `26-debugging-tooling.md` |
| Extended component map | `27-extended-component-map.md` |
| Weapon attachments/ammo | `29-weapon-attachments-ammo.md` |
| UI/BoneMenu/HUD | `30-ui-and-bonemenu.md` |
| Complex level scripting/game modes | `31-level-scripting-and-game-modes.md` |
| Audio/VFX | `32-audio-and-vfx.md` |
| Unity project setup / versions | `01-ecosystem-and-setup.md` |
| MelonLoader/BoneLib mod DLL | `06-code-modding-runtime.md`, `14-code-mod-recipes.md` |
| Pallet/manifest/catalog/bundle internals | `10-file-formats-and-serialization.md` |
| Game-side types, fields, spawn/player/weapon behavior | `11-game-runtime-internals.md` |
| Avatar authoring / import / crate | `12-avatar-and-rig-authoring.md`, `33-avatar-modding-and-import.md` |
| Avatar runtime, selection, save, multiplayer | `34-avatar-runtime-and-selection.md` |
| Avatar performance, optimization, case studies | `35-avatar-performance-and-case-studies.md` |
| Game update history / version correlation | `36-game-update-history.md` |
| Avatar animation, eye/head, visemes, face tracking | `37-avatar-animation-and-face-tracking.md` |
| Distribution, repositories, install/update lifecycle | `38-mod-distribution-and-repositories.md` |
| Custom NPCs from a donor, model/audio replacement | `39-custom-npcs-from-donor-ai.md`, `40-npc-model-and-audio-replacement.md` |
| SDK source navigation / compile boundaries | `16-sdk-source-tour.md` |
| Real installed-mod case studies | `17-real-mod-case-studies.md` |
| Failures and fixes | `08-pitfalls-troubleshooting.md` |
| Exact type/member | `09-api-index/` |
| Terminology | `15-glossary.md` |
| Fast answer | `FAQ.md` |
| Sources | `sources.md` |

## Invariants that prevent wrong work

1. **SDK ≠ runtime.** The SDK compiles authoring facsimiles into an assembly named `SLZ.Marrow`; the game ships the real IL2CPP implementation. Content serializes original namespace + class, and BONELAB binds it at load. Mods do not ship code.
2. **Hollow methods are placeholders.** Seven in 1.2.0 (`CrateSpawner.SpawnSpawnable/SetSpawnable`, `SpawnForce.ApplyForce`, `MarrowSettings.Import/Export/Pack/GeneratePackedAssets`) log `Hollowed Method:` and throw. Do not call from editor tooling; do not “fix” them.
3. **Base SDK cannot author custom spawnables/guns/NPCs.** `Known Issues: Custom Spawnables unsupported` is real in 1.2.0/1.2.1. Use Extended SDK or a runtime mod.
4. **Unity 2021.3.16f1, 3D Built-in Core template.** Never the URP template. Local project `C:\Users\<USER>\Bonerlabs` is 2022.3.22f1 and unsupported.
5. **Two Mods folders.** Code DLLs → `N:\<BONELAB_INSTALL>\Mods`. Packed pallets → `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`.
6. **Extended is two pieces.** `MarrowSDKExt` git package + dummy-script repo zip in `Assets/`; never alongside official SDK/Backlot; Backlot Standalone only.
7. **Zones/circuits/impact FX do not run in Editor Play mode.** Pack and test in BONELAB.
8. **Versions:** SDK 1.2.1 latest (1.2.0 local), Backlot 1.2.0, Extended package 1.2.1, BONELAB Patch 6-era, MelonLoader 0.7.2, BoneLib 3.1.4 installed / 3.2.2 latest.
9. **Code mods compile against `Il2CppAssemblies`, not the SDK.** Types are `Il2Cpp`-prefixed; `Player`/warehouse are null before level load/warehouse ready.
10. **Verify against source.** Every KB claim carries `[src: path:line]`, `[game: assembly]`, `[wiki: ProjectSetup.md]`, or `[web: URL]`. If source disagrees, source wins.

## Fast checks

```bat
rg -n "SpawnSpawnable" "C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\Scripts"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -t "Il2CppSLZ.Marrow.Warehouse.CrateSpawner" "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll"
type "N:\<BONELAB_INSTALL>\MelonLoader\Latest.log"
```

Do not invent types or members. If it is not in `09-api-index/` or source, verify with `rg`/`ilspycmd` before using it.
