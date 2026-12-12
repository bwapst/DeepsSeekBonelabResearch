# AGENTS.md — operating guide for the Marrow/BONELAB KB

You are an agent working on BONELAB content or code. This file tells you what to read, what is true, and what will bite you. Read `README.md` for the file map, then the one or two topic docs that match your task.

## First, classify the task

| Task | Read | Do not confuse with |
|---|---|---|
| Build a level, spawnable, avatar, pallet | `02-warehouse-crates-pallets.md`, `04-editor-build-backlot.md`, `07-workflows-recipes.md` | Runtime code modding |
| Author a custom gun / weapon / NPC / game-side component | `05-extended-sdk.md` (+ `02` for crates) | Official SDK alone cannot do this |
| Set up a Unity project | `01-ecosystem-and-setup.md` | Installing runtime mods |
| Write a MelonLoader/BoneLib mod DLL | `06-code-modding-runtime.md` | Marrow content authoring |
| Debug a build/pack/install failure | `08-pitfalls-troubleshooting.md` + `04` | Code mod load failures |
| Look up an exact type/member | `09-api-index/sdk-api-1.2.0.md`, `game-runtime-types.md` | Guessing from memory |
| Zones, circuits, fixtures, impact properties | `03-runtime-systems.md`, `13-level-authoring-deep.md` | — |
| Inspect/understand pallet, manifest, catalog, bundle files | `10-file-formats-and-serialization.md` | Guessing at JSON schemas |
| Game-side types, fields, spawn/player/weapon behavior | `11-game-runtime-internals.md` | Treating SDK facsimiles as runtime |
| Build an avatar | `12-avatar-and-rig-authoring.md`, `33-avatar-modding-and-import.md` | Treating an NPC rig as an `AvatarCrate` |
| Avatar runtime, selection, save, multiplayer | `34-avatar-runtime-and-selection.md` | Assuming an `AvatarManager` exists |
| Avatar performance, optimization, case studies | `35-avatar-performance-and-case-studies.md` | Guessing budgets instead of measuring |
| Game update history / version correlation | `36-game-update-history.md` | Inferring old version strings from build IDs |
| Avatar animation, eyes/head, visemes, face tracking | `37-avatar-animation-and-face-tracking.md` | Assuming player avatars get a face/viseme driver |
| Ship/distribute a mod, repositories, install/update lifecycle | `38-mod-distribution-and-repositories.md` | Treating a repo listing title or zip name as the install identity |
| Custom NPC from a donor's AI, reskin, replace NPC audio | `39-custom-npcs-from-donor-ai.md`, `40-npc-model-and-audio-replacement.md` | Copying/shipping the donor prefab or clips; authoring from scratch when cloning is safer |
| Build a gun/NPC prefab in Extended | `05b-extended-weapon-authoring.md`, `18-npc-creation.md` | — |
| Create/spawn NPCs, encounters, ragdolls | `18-npc-creation.md` | Using the gun guide's inferred NPC section alone |
| Build custom props/items/spawnables | `19-custom-spawnables-items.md` | — |
| Mix custom code with pallet content | `20-custom-runtime-components.md`, `28-mod-architecture-patterns.md` | Assuming pallet scripts ship |
| Vehicles, joints, destructibles | `21-vehicles-physics-destruction.md` | — |
| Save/progression integration | `22-save-data-progression.md` | — |
| Quest build/performance | `23-quest-build-performance.md` | — |
| Shaders/materials/lighting | `24-shaders-materials-urp.md` | — |
| Multiplayer/LabFusion | `25-labfusion-multiplayer.md` | — |
| Debug logs/tools | `26-debugging-tooling.md` | — |
| Find an Extended component | `27-extended-component-map.md` | — |
| Weapon attachments/ammo | `29-weapon-attachments-ammo.md` | — |
| UI/BoneMenu/HUD | `30-ui-and-bonemenu.md` | — |
| Complex level scripting/game modes | `31-level-scripting-and-game-modes.md` | — |
| Audio/VFX | `32-audio-and-vfx.md` | — |
| Copy a working code-mod recipe | `14-code-mod-recipes.md` | Writing from memory |
| Navigate SDK source/compile boundaries | `16-sdk-source-tour.md` | — |
| Terminology | `15-glossary.md` | — |
| Start here / handoff | `HANDOFF.md` | — |
| Fast answer | `FAQ.md` | — |

## Non-negotiable truths

1. **Two different `SLZ.Marrow` assemblies exist.** The SDK/Extended package compiles authoring-time facsimiles into an assembly named `SLZ.Marrow`; the game ships its own runtime `SLZ.Marrow.dll`. Content prefabs serialize type references (original namespace + class, e.g. `SLZ.Marrow.Warehouse.CrateSpawner`), and BONELAB binds them to the real IL2CPP types at load. Mods do **not** ship C# code. Source: internal KB brief; verified in `Il2CppSLZ.Marrow.dll` via `[OriginalName("SLZ.Marrow.dll", ...)]`.
2. **Hollow SDK methods are not bugs.** In SDK 1.2.0, seven methods log `Hollowed Method:` and throw `NotImplementedException` (e.g. `CrateSpawner.SpawnSpawnable`, `SpawnForce.ApplyForce`, `MarrowSettings.ImportPackedAssets`). They are placeholders for runtime implementations. Do not call them from editor tooling and expect behavior; do not report them as broken.
3. **Base SDK cannot author custom spawnables/guns/NPCs.** `CHANGELOG.md` lists `Known Issues: Custom Spawnables unsupported` for 1.2.0 (still true for 1.2.1). Use Extended SDK or a code mod. Do not promise custom weapons with the official SDK alone.
4. **Unity version is pinned.** Official setup: Unity `2021.3.16f1`, 3D **Built-in Render Pipeline** Core *template*. The SLZ registry supplies customized URP packages, so content materials must be **URP/Lit** even though the project template says Built-in; do not create a Universal 3D project.
5. **Versions matter.** Local installed SDK: `1.2.0`. Registry latest: `1.2.1`. Extended package: `1.2.1` (package name `com.stresslevelzero.marrow.sdk.extended`). BONELAB install here: build `1.744.58126`, MelonLoader `0.7.2`. Always say which version a claim targets.
6. **Extended SDK is two pieces.** The `MarrowSDKExt` git package replaces the official SDK package; the repo zip goes into `Assets/` and supplies game-side dummy scripts/data. Do not install official `Marrow SDK` + Extended together. Backlot with Extended requires `Marrow-Backlot-Standalone`, not the official Backlot. Read `05-extended-sdk.md` before touching an Extended project.
7. **Code mods and content mods are separate pipelines.** Content mods are Unity assets packed into `Author.PalletName` folders under `Mods/`. Code mods are DLLs loaded by MelonLoader from `Mods/` (references in `UserLibs/`). They can coexist but are built, versioned, and debugged differently.
8. **Windows paths on this machine.** Game: `N:\<BONELAB_INSTALL>`; project: `C:\Users\<USER>\Bonerlabs`; KB: this repository root. Do not assume drive letters from logs are current.

## Working rules

- **Verify before writing code.** Grep the SDK source or decompile the game assembly. The KB gives you `path:line` citations; use them to find the source, then read it.
- **Cite.** When you add knowledge, use `[src: relative/path.cs:line]`, `[wiki: Page.md]`, `[web: URL]`, `[game: AssemblyName.dll]`. Mark deductions `[INFERENCE]`.
- **Never invent members.** If a type/method is not in `09-api-index` or source, do not use it. Decompile with `C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd` (Windows paths required).
- **Check the assembly boundary.** Editor-only code is guarded by `#if UNITY_EDITOR`; runtime code cannot use `UnityEditor`. SDK editor tooling lives in `SLZ.Marrow.Editor`.
- **Respect serialization.** Fields must match the runtime type's serialized names/types. Renaming a field or changing its type breaks existing content. Use `FormerlySerializedAs` only if the runtime type does too.
- **Do not “fix” hollow methods** by adding implementations to the SDK. The game's implementation wins at runtime; local overrides create drift.
- **Test in the actual surface.** Unity Editor play mode is not BONELAB. Pack and load the content in-game for final verification. For code mods, check `MelonLoader\Latest.log`.

## Fast commands

```bat
:: List SDK types quickly
rg -n "^\s*(public|internal).*(class|struct|enum|interface)" "C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\Scripts"

:: Find a symbol in SDK
rg -n "SpawnSpawnable" "C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\Scripts"

:: Decompile a game type (Windows paths!)
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -t "Il2CppSLZ.Marrow.Warehouse.CrateSpawner" "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll"

:: List all game Marrow types
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -l c "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll"

:: Unity/game logs
type "N:\<BONELAB_INSTALL>\MelonLoader\Latest.log"
```

## Version snapshot (2026-12-10)

| Component | Version | Note |
|---|---|---|
| Marrow SDK | 1.2.1 | Registry latest; local project 1.2.0 |
| Marrow Backlot | 1.2.0 | Registry latest |
| Extended Marrow SDK package | 1.2.1 | `com.stresslevelzero.marrow.sdk.extended`, commit 2026-12-08 |
| BONELAB | build 1.744.58126 | Patch 6 + 2024-10-31 hotfix `[INFERENCE]`; Unity 2021.3.16f1 |
| MelonLoader | 0.7.2 | Il2CppInterop 1.5.1 |
| BoneLib | 3.1.4 installed / 3.2.2 latest | DLL dated 2026-01-22 |
| Local Unity project | Editor 2022.3.22f1 | **unsupported**; official is 2021.3.16f1 |

If a fact conflicts with this table, the topic doc + its citations win. Update the table only with a source.
