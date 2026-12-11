---
title: Ecosystem and setup — Marrow SDK, Backlot, Extended SDK, BoneLib, MelonLoader, LabFusion
applies_to: Marrow SDK 1.2.0 / 1.2.1 / Backlot 1.2.0 / Extended 1.2.1 / BONELAB 1.744.58126
confidence: medium
last_verified: 2026-12-10
---

# Ecosystem and setup

## TL;DR

- The live PC build on this machine, `1.744.58126`, is **Patch 6-era**; BONELAB has not shipped a game update since the 2024-10-31 controller-tracking hotfix (Steam build `16240753`). [web: https://changelog.gg/games/bonelab-1592190/updates] [web: https://steamdb.info/patchnotes/16240753/]
- The SLZ registry now serves **Marrow SDK 1.2.1**, published 2026-12-08 — the first SDK release since 1.2.0 on 2024-08-27. The local project still has **1.2.0**. [web: https://registry.stresslevelzero.com/com.stresslevelzero.marrow.sdk] [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/1.2.1]
- Official authoring stack: Unity **2021.3.16f1**, **3D (Built-in Render Pipeline) Core** template, SLZ scoped registry, then **Marrow SDK** + **Marrow Backlot** from My Registries. Do **not** use URP; the wiki says the Universal SRP causes errors. [wiki: ProjectSetup.md]
- Marrow Backlot is still **1.2.0** (2024-08-27) and is a pure asset package that depends on SDK 1.2.0. [web: https://registry.stresslevelzero.com/com.stresslevelzero.marrow.backlot]
- Extended SDK is a *separate* community stack: git package `MarrowSDKExt` + dummy-script repo zip + **Backlot Standalone**. Never install the official SDK/Backlot next to it. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]
- Two different `Mods` folders exist: **code mods** in the game root (`...\BONELAB\Mods`), **packed pallets/content** in `%LocalLow%\Stress Level Zero\BONELAB\Mods`. Mixing them is the most common install failure. [wiki: BuildPallet.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:33]
- Runtime stack here: MelonLoader **0.7.2** (latest 0.7.3), BoneLib **3.1.4** (latest 3.2.2), LabFusion **1.14.3** (latest). [local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:3]
- The local Unity project `C:\Users\<USER>\Bonerlabs` is on **2022.3.22f1**, not the supported 2021.3.16f1. It compiled the SDK once, but treat it as experimental and recreate in 2021.3.16f1 before shipping. [local: C:\Users\<USER>\Bonerlabs\ProjectSettings\ProjectVersion.txt:1]

## 1. Component map

### Marrow SDK (authoring — official)

Stress Level Zero's Unity **editor** package (`com.stresslevelzero.marrow.sdk`) for authoring Pallets, Crates and DataCards: the Asset Warehouse, barcode system, level/avatar/spawnable authoring components, Addressables-based pallet packing, and the in-editor "install to BONELAB" path. It is the only officially supported way to produce Marrow content; the wiki is its manual. [wiki: PalletsAndCrates.md] [web: https://registry.stresslevelzero.com/com.stresslevelzero.marrow.sdk]

It does **not** ship the game's runtime implementation. Several runtime-facing methods are deliberately hollow and log `Hollowed Method:` before throwing `NotImplementedException` (e.g. `CrateSpawner.SpawnSpawnable`, `SpawnForce.ApplyForce`, `MarrowSettings.Pack`); the shipped game substitutes its own implementations when content loads. Never design editor tooling that assumes those methods actually run in the Editor. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:71]

It also does not provide art, levels, or gameplay code, and it is versioned to a game patch: 1.2.0 shipped the same day as Patch 6. [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/1.2.0]

### Marrow Backlot (level kit — official)

`com.stresslevelzero.marrow.backlot` is SLZ's ready-made asset package for Marrow levels: grid/wall/panel/ramp prefabs and materials, circuit meshes/materials, and fixture frames (`frame_button_1x`…`3x`, `frame_slider`, `frame_switch`). It is what the "Marrow Backlot" install in Project Setup adds. [web: https://registry.stresslevelzero.com/com.stresslevelzero.marrow.backlot] [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.backlot@1.2.0\Assets]

It contains **no code and no game systems** — only `Assets` — and its manifest pins `com.stresslevelzero.marrow.sdk` 1.2.0, so it is not interchangeable with the Extended SDK. It does not make a level playable by itself; you still author a Level Crate and pack it. [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.backlot@1.2.0\package.json] [wiki: Levels.md]

### Extended Marrow SDK (community — dummy game scripts + SDK fork)

A community extension (maintained by `notnotnotswipez`, originally by Kairus101/RevOcelotMGS/dotbenj/goodboy10) that exposes the game's non-Marrow types (guns, NPCs, PuppetMaster, etc.) as **dummy scripts** so content can reference them without decompiling the game. It has two installable halves: the `MarrowSDKExt` Unity package (a maintained fork of the SDK, package name `com.stresslevelzero.marrow.sdk.extended`, currently 1.2.1) and a repo zip of dummy `Assembly-CSharp`/plugin scripts that you drop into `Assets`. Install instructions and troubleshooting live in the maintained repo README. [web: https://github.com/notnotnotswipez/MarrowSDKExt] [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]

It is **not** maintained by SLZ and has no official support. The dummy scripts are intentionally non-functional — the game replaces them at load — so they do not implement gun/NPC behavior themselves. It deliberately omits game art/IP, is not compatible with the official Backlot (use Backlot Standalone), and breaks whenever the game or official SDK changes serialization. [web: https://github.com/meowsandstuff/Marrow-ExtendedSDK] [web: https://github.com/EvroDeveloper/Marrow-Backlot-Standalone]

### BoneLib (runtime mod API — community)

A community MelonLoader mod (`BoneLib.dll`, repo `yowchap/BoneLib`; main developers Gnonme/Lvna/Adi/adamdev) that is the de-facto API layer for BONELAB code mods: BoneMenu, player/avatar/controller access, hooks for guns, grabbing, NPC death, scene load, safe action invocation, dialogue boxes, spawning helpers. It is a dependency library, not a loader. [web: https://github.com/yowchap/BoneLib] [web: https://thunderstore.io/c/bonelab/p/bonelib/BoneLib]

It does **not** load assemblies (MelonLoader does), does not add pallets/content, and is not required by the game — it only exists for mods that link against it. Mods that do not reference BoneLib run without it. It targets the current game build and must be updated when the game updates.

### MelonLoader (loader — LavaGang)

The universal Unity mod loader that injects into BONELAB (IL2CPP, x64), generates the interop assemblies under `MelonLoader\Il2CppAssemblies`, and loads `Mods`, `Plugins` and `UserLibs` at startup. It is what makes any `*.dll` code mod possible. [web: https://github.com/LavaGang/MelonLoader] [web: https://melonwiki.xyz/]

It provides **no game API of its own** — no player hooks, no menu, no content support. It does not install mods, manage versions, or guarantee compatibility; a MelonLoader update can break mods built against a different loader generation. BONELAB needs the IL2CPP/.NET 6 path, not the Mono one.

### LabFusion (multiplayer — community)

`LabFusion.dll` (branded "Fusion") is the community multiplayer mod for BONELAB: Steam networking, synced physics/props, campaign sync, gamemodes, cosmetics and an SDK for mods/maps. [web: https://github.com/Lakatrazz/BONELAB-Fusion] [web: https://thunderstore.io/c/bonelab/p/Lakatrazz/Fusion]

It does **not** help with content authoring, is not required for single-player or for the SDK, and explicitly supports **Patch 6 only** — its wiki says it will not work after a game update until the mod updates. [web: https://github.com/Lakatrazz/BONELAB-Fusion/wiki]

## 1.1 Which stack does a task need?

| Task | Authoring stack | Runtime requirement | Where the result goes |
|---|---|---|---|
| Level, spawnable, avatar | Official SDK + Backlot (Unity 2021.3.16f1) | none | packed pallet → `%LocalLow%\Stress Level Zero\BONELAB\Mods` |
| Custom gun / NPC / other game-script type | Extended SDK + dummy scripts (+ Backlot Standalone) | none — the game substitutes real scripts | packed pallet → same content `Mods` |
| Code mod (menu, hooks, gameplay) | C# project against interop + BoneLib | MelonLoader + BoneLib | DLL → `<game>\Mods` |
| Multiplayer | none | MelonLoader + LabFusion (+ content packs) | DLLs → `<game>\Mods` |
| Play/downloaded content | none | none (in-game mod.io login) | auto-downloaded into content `Mods` |

## 2. Version matrix (2026-12-10)

`[INFERENCE]` marks version-to-patch mappings that no official table states; the evidence is in the row/section.

| Component | Latest known | Date / source | Local installed | Compatible BONELAB |
|---|---|---|---|---|
| BONELAB (PC) | build `16240753`, game `1.744.58126` | 2024-10-31 hotfix; SteamDB + changelog.gg [web: https://steamdb.info/patchnotes/16240753/] | same (`1.744.58126`) [local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:21] | itself |
| Unity Editor | 2021.3.16f1 (required) | SLZ wiki [wiki: ProjectSetup.md] | 2022.3.22f1 project [local: C:\Users\<USER>\Bonerlabs\ProjectSettings\ProjectVersion.txt:1] | 2021.3.16f1 only (official) |
| Marrow SDK | **1.2.1** | 2026-12-08, GitHub release + registry [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/1.2.1] | **1.2.0** (release 2024-08-27; files 2025-03-16) [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\package.json] | 1.2.0 ↔ Patch 6 `[INFERENCE]` (same-day release); 1.2.1 `[UNVERIFIED]` in-game |
| Marrow Backlot | **1.2.0** | 2024-08-27, registry + release [web: https://github.com/StressLevelZero/MarrowBacklot/releases/tag/1.2.0] | 1.2.0 | Patch 6 (pins SDK 1.2.0) |
| Extended SDK package (`MarrowSDKExt`) | **1.2.1** | commit 2026-12-09 [web: https://github.com/notnotnotswipez/MarrowSDKExt] | not installed (no Extended project) | Patch 6 content; 1.2.1 pairing `[UNVERIFIED]` |
| Extended dummy scripts (`Marrow-ExtendedSDK-MAINTAINED`) | no tags; last commit 2026-07-24 | [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED] | not installed | Patch 6 (`README`) |
| Extended original (`meowsandstuff/Marrow-ExtendedSDK`) | last commit 2023-09-10; **archived** | [web: https://github.com/meowsandstuff/Marrow-ExtendedSDK] | not installed | obsolete; do not use |
| Extended PATCH-2 fork | last commit 2024-03-07 | [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-PATCH-2] | not installed | Patch 2 (explicit) |
| Extended Labworks fork | last commit 2024-08-27 ("Update to Patch 6") | [web: https://github.com/volx64/Marrow-ExtendedSDK-Labworks] | not installed | Patch 6 (commit message) |
| Backlot Standalone | package **1.2.0**; last commit 2024-08-27 | [web: https://github.com/EvroDeveloper/Marrow-Backlot-Standalone] | not installed | Extended SDK only |
| BoneLib | **3.2.2** | 2026-08-13, GitHub + Thunderstore [web: https://thunderstore.io/c/bonelab/p/bonelib/BoneLib/versions] | **3.1.4** (2025-12-22 release, DLL 2026-01-22) [local: N:\<BONELAB_INSTALL>\Mods\BoneLib.dll] | Patch 6; requires MelonLoader 0.6.6+ |
| MelonLoader | **0.7.3** | 2026-05-14 [web: https://github.com/LavaGang/MelonLoader/releases] | **0.7.2** (2026-03-03) [local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:3] | BONELAB IL2CPP, .NET 6 |
| LabFusion | **1.14.3** | 2026-10-24 [web: https://github.com/Lakatrazz/BONELAB-Fusion/releases] | 1.14.3 [local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:71] | Patch 6 only (wiki) |

Game-version mapping evidence: the local install's Unity/IL2CPP build reports `1.744.58126` [local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:21]; the newest public Steam build is `16240753` from 2024-10-31 [web: https://steamdb.info/patchnotes/16240753/]; the Fusion wiki (updated for current mod releases) states Patch #6 is still the default/live version on Steam and Meta [web: https://github.com/Lakatrazz/BONELAB-Fusion/wiki]. No official SLZ page maps build number to version string, so the `1.744.58126` = "Patch 6 + Oct-2024 hotfix" mapping is `[INFERENCE]` from those three facts.

**Update history:** for the dated timeline of which game patch shipped with which SDK release (and which era a claim belongs to), see `36-game-update-history.md`.

### Repository status (checked 2026-12-10)

| Repository | Status | Last activity |
|---|---|---|
| `StressLevelZero/MarrowSDK` | active — 1.2.1 released | push 2026-12-09; release 2026-12-08 |
| `StressLevelZero/MarrowBacklot` | dormant — no 1.2.1 | push 2024-08-27; release 1.2.0 |
| `notnotnotswipez/MarrowSDKExt` | active — tracks official | commit 2026-12-09 ("1.2.1") |
| `notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED` | maintained, low activity | commit 2026-07-24 |
| `meowsandstuff/Marrow-ExtendedSDK` | **archived** (read-only) | commit 2023-09-10 |
| `notnotnotswipez/Marrow-ExtendedSDK-PATCH-2` | unmaintained | commit 2024-03-08 |
| `volx64/Marrow-ExtendedSDK-Labworks` | unmaintained | commit 2024-08-27 |
| `EvroDeveloper/Marrow-Backlot-Standalone` | dormant | commit 2024-08-27 |
| `Kairus101/MarrowSDKExt` | stale (old git URL) | push 2023-01-27 |
| `yowchap/BoneLib` | active | release 3.2.2, 2026-08-13 |
| `LavaGang/MelonLoader` | active | release 0.7.3, 2026-05-14 |
| `Lakatrazz/BONELAB-Fusion` | active | release 1.14.3, 2026-10-24 |

"Active" means the repository received a commit/release after the last BONELAB patch (2024-10-31); it does not imply SLZ support. All statuses from the GitHub REST API on 2026-12-10; per-repo URLs are in `sources.md`.

## 3. Setup A — official content project

Authoritative source: the SLZ wiki Project Setup page, last cloned 2026-12-09 (wiki commit "Updated Spawnables"). [wiki: ProjectSetup.md]

1. **Install Unity 2021.3.16f1** through Unity Hub (`unityhub://2021.3.16f1`). Add modules: **Android Build Support** + **Android SDK & NDK Tools** + **OpenJDK**, and **Windows Build Support (IL2CPP)**. Both build targets are required — packing for Quest/PC and several SDK code paths fail without them, with misleading `catalog.json`/`NativeList.cs` errors. [wiki: ProjectSetup.md] [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED#installation-troubleshooting]
2. **Create a new project** with that exact Editor version and the **3D (Built-in Render Pipeline) Core** template. This is a *template* choice, not the final pipeline: installing the SDK brings SLZ's modified URP fork and its SRP assets, and content materials must use **Universal Render Pipeline/Lit** (not Built-in `Standard`). Do not pick the Universal 3D *template*; the wiki warns it causes setup errors. [wiki: ProjectSetup.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:37]
3. **Add the SLZ scoped registry**: `Window → Package Manager → gear → Advanced Project Settings`. Name `SLZ`; URL `https://registry.stresslevelzero.com`; scopes, one per line: `com.stresslevelzero`, `com.unity.render-pipelines`, `com.unity.shadergraph`. Save. The render-pipeline scopes are needed because the SDK's URP dependency is SLZ's fork (`8148.0.7-4`), not Unity's. [wiki: ProjectSetup.md] [web: https://registry.stresslevelzero.com/com.stresslevelzero.marrow.sdk]
4. **Install from My Registries**: select `Packages: My Registries`, open the **Stress Level Zero** group, install **Marrow SDK**. The wiki says this pulls all three SLZ packages; the resolved project acquires `com.stresslevelzero.marrow.sdk`, `com.stresslevelzero.marrow.backlot`, and transitively `com.stresslevelzero.static-batching` (1.0.1). Confirm **Marrow Backlot** is installed; if not, install it explicitly. [wiki: ProjectSetup.md] [local: C:\Users\<USER>\Bonerlabs\Packages\packages-lock.json:17]
5. **Let the SDK detect BONELAB.** On first launch the *Getting Started* window checks for the game install automatically; if it fails, the **Game Installation Locator** (`Stress Level Zero → MarrowSDK Getting Started`) lets you browse to it. For local install/auto-detect, the Editor derives `…\Stress Level Zero\BONELAB` from `Application.persistentDataPath`, so the `%LocalLow%` folder must exist (run the game once). Detection adds the **External BONELAB Content Pallet** (all vanilla levels, avatars, spawnables, audio) to the Asset Warehouse. [wiki: Home.md] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ModBuilder.cs:36] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/SDKWelcomeEditorWin.cs:20]
6. **Create the first pallet.** Open the Asset Warehouse (button top-left, or `Stress Level Zero → Asset Warehouse`), click **Create Pallet+**, fill **Pallet Title** and **Pallet Author**, Create. This is the working pallet that will hold your Crates. [wiki: PalletsAndCrates.md]
7. **Create a Level Crate.** Select the pallet → **Create Level Crate** → set Level Title; leaving the default creates a scene from the Marrow template with lighting, light/reflection probes, Zones, baked volumetric fog and a Player Marker. Use `Custom Scene` to point at an existing `.unity` file. [wiki: PalletsAndCrates.md] [wiki: Levels.md]
8. **Pack.** Select the pallet in the Asset Warehouse → **Pack Pallet** → **Pack for PC** (or **Pack for Quest**). The build is an Addressables content build; output is `<project>\BuiltPallets\StandaloneWindows64\<Author>.<PalletName>` `[INFERENCE]` from the shipped Addressables profile (`Pallet.BuildPath = [PalletBuildPath]/[BuildTarget]/[PalletBarcode]`, `PalletBuildPath = BuiltPallets`). [src: Editor/AA/Presets/AddressableAssetSettings.preset:318] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:37]
9. **Install locally.** In 1.2.0 the pallet inspector shows **Install Pallet** (the wiki calls it "Install for BONELAB on PC"); it copies the packed folder into the game's runtime `Mods` directory. Manually, copy the `Author.PalletName` folder into `C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`. Launch BONELAB → Mods → Levels. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:350] [wiki: BuildPallet.md]

**Render pipeline, precisely:** "Built-in RP" refers only to the Unity project template. The SDK installs `com.unity.render-pipelines.universal 8148.0.7-4` (SLZ's fork) and the project's quality levels use SLZ SRP assets. Author content with **URP/Lit** materials; Built-in/`Standard` shaders can compile in the Editor but render pink/invisible in BONELAB. See `12-avatar-and-rig-authoring.md` §Materials and `13-level-authoring-deep.md` §1.2.

**Setup A verification checklist**

- `Packages/manifest.json` contains `com.stresslevelzero.marrow.sdk`, `com.stresslevelzero.marrow.backlot`, and the scoped registry with all three scopes.
- Asset Warehouse lists "External Pallets" with the BONELAB content pallet; if missing, game detection failed.
- `Window → Package Manager` shows no compile errors from the SDK; `Library/PackageCache/com.stresslevelzero.marrow.sdk@<version>` exists.
- The packed folder contains `<barcode>.pallet.json`, `catalog_<barcode>.json`, `catalog_<barcode>.hash`, and the group/bundle folders. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1348]
- In game: the level appears under `Mods → Levels`.

## 4. Setup B — Extended SDK project

Authoritative install: maintained repo README (not the official wiki); community guides agree on the git URL but one contains a wrong template instruction. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]

Order matters:

1. **Install Git** (`git-scm.com`) and restart the PC (and Unity Hub) so `git` is on PATH. Missing git produces `No 'git' executable was found` in the Unity Console. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]
2. **Create the Unity project** exactly as Setup A steps 1–2: Unity 2021.3.16f1, **3D Built-in** template. Ignore the mod.io guide that says "3d URP" — it contradicts SLZ's wiki and the Extended README; URP is the wrong template. [wiki: ProjectSetup.md] [web: https://mod.io/g/bonelab/r/how-to-install-the-extended-marrow-sdk-tutorial]
3. **Add the SLZ scoped registry** (Setup A step 3) but **stop there**. Do **not** install `Marrow SDK` or `Marrow Backlot` from My Registries. If you are converting an existing project, uninstall both first. The registry is still required: the Extended package depends on the same SLZ URP fork (`com.unity.render-pipelines.universal 8148.0.7-4`). [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED] [web: https://github.com/notnotnotswipez/MarrowSDKExt/blob/main/package.json]
4. **Add the git package**: Package Manager → `+` → *Add package from git URL* → `https://github.com/notnotnotswipez/MarrowSDKExt.git`. Wait for the full resolve (it pulls SLZ's URP packages and installs the SDK fork). The installed package must read **Extended Marrow SDK**, package `com.stresslevelzero.marrow.sdk.extended`, version **1.2.1**. [web: https://github.com/notnotnotswipez/MarrowSDKExt/blob/main/package.json]
5. **Download the dummy-script zip**: green **Code → Download ZIP** at `notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED`, then extract it so the project has exactly one `Assets/Marrow-ExtendedSDK-MAINTAINED-main/` folder. On updates, delete the old folder completely before extracting the new zip. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]
6. **Add Backlot Standalone** only if you need Backlot assets: `+` → git URL → `https://github.com/EvroDeveloper/Marrow-Backlot-Standalone.git`. The official `com.stresslevelzero.marrow.backlot` is **not** compatible with Extended. [web: https://github.com/EvroDeveloper/Marrow-Backlot-Standalone]
7. **Open the project**, resolve compile errors, then use the same Getting Started → Pallet → Crate workflow as Setup A. The dummy scripts only supply types; behavior comes from the game at runtime. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]

**Conflicts / warnings**

- Installing official SDK/Backlot and Extended together duplicates SDK types and yields `The namespace '…' already contains a definition for '…'`. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]
- Two Extended folders (or a `.unitypackage` that bundled scripts) cause the same duplicate-type errors.
- `The type or namespace name '…' does not exist` usually means the git package installed but the dummy-script zip was not extracted into `Assets`.
- `Could not find a part of the path` / `catalog.json` during packing is usually a hidden compile error, not a path bug — check the Console; missing PC/Android build modules are common causes. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]
- Git in a project outside its "safe directory" produces `fatal: not in a git directory`; fix with `git config --global --add safe.directory "D:/Path/To/Project"`. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]
- Version risk: the `MarrowSDKExt` 1.2.1 package ships UltEvents **3.0.6** and was committed hours after the official 1.2.1, while the dummy-script repo's last code change is 2026-07-24. That exact pairing is new and `[UNVERIFIED]` in the Editor; if it fails, pin the previous `MarrowSDKExt` commit or use the 1.2.0 SDK fork. [local: C:\Users\<USER>\marrow-research\extended\MarrowSDKExt\Scripts\UltEvents\AssemblyInfo.cs:13]

**Setup B verification checklist**

- Package Manager lists "Extended Marrow SDK" 1.2.1 and no "Marrow SDK"/"Marrow Backlot" from SLZ.
- `Packages/manifest.json` has a git entry for `MarrowSDKExt.git` (and optionally `Marrow-Backlot-Standalone.git`) but **no** `com.stresslevelzero.marrow.sdk` / `...marrow.backlot` version entries.
- `Assets/` has one Extended dummy folder; no duplicate `Assembly-CSharp` dummies elsewhere.
- Console has zero `CS####` errors; Asset Warehouse opens and `MarrowSDK Getting Started` exists.
- Pack a trivial pallet; if it fails, read the first Console error, not the pack error.

## 5. Setup C — runtime code-mod environment

This is the stack for *code* mods (`BoneLib`, `LabFusion`, custom DLLs), not for content authoring.

1. **Close BONELAB.** Install the **.NET 6 Desktop Runtime (x64)** — required for IL2CPP MelonLoader. [web: https://melonwiki.xyz/]
2. **Run the MelonLoader installer.** Pick BONELAB from the detected Steam list, or **Add Game Manually** and point at `N:\<BONELAB_INSTALL>`. Choose a 0.7.x build (local: 0.7.2; latest: 0.7.3). Do not enable nightlies. [web: https://melonwiki.xyz/] [web: https://github.com/LavaGang/MelonLoader/releases]
3. **Launch once** so MelonLoader generates `MelonLoader\Il2CppAssemblies` and creates `Mods`, `Plugins`, `UserLibs`, `UserData`. This first run can take minutes while Cpp2IL runs. [web: https://github.com/LavaGang/MelonLoader]
4. **Install BoneLib** (and other mods) by copying the DLLs into the **game-root** `Mods` folder: `N:\<BONELAB_INSTALL>\Mods\BoneLib.dll`. BoneLib declares MelonLoader 0.6.6+ as its only dependency. Put shared libraries in `UserLibs`; Mono-era plugins go in `Plugins`. [web: https://thunderstore.io/c/bonelab/p/bonelib/BoneLib/required] [web: https://github.com/LavaGang/MelonLoader/blob/master/MelonLoader/Utils/MelonEnvironment.cs]
5. **Optional multiplayer**: copy `LabFusion.dll` to the same `Mods` folder; Fusion requires Steam running/logged in and Patch 6, plus the mod.io "Fusion Content"/"Fusion Cosmetics" packs. [web: https://github.com/Lakatrazz/BONELAB-Fusion/wiki]
6. **Confirm it loaded** by reading `N:\<BONELAB_INSTALL>\MelonLoader\Latest.log` (rotated copies in `MelonLoader\Logs\`): look for `Melon Assembly loaded: '.\Mods\BoneLib.dll'` and the mod's version banner (`BoneLib v3.1.4`, `LabFusion v1.14.3`). A mod with no banner either failed to initialize or logs nothing; cross-check the loader lines above it. [local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:51] [local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:63]
7. **Write/compile mods** against the generated interop assemblies in `MelonLoader\Il2CppAssemblies` and `Mods\BoneLib.dll`; BoneLib's project expects the `BONELAB_DIR` environment variable to point at the game folder. [web: https://github.com/yowchap/BoneLib]

**Folder semantics (MelonLoader)**

| Folder | Purpose |
|---|---|
| `<game>\Mods` | MelonLoader mods (IL2CPP assemblies referencing generated interop) |
| `<game>\Plugins` | Mono/legacy plugins |
| `<game>\UserLibs` | Libraries loaded for mods but not themselves Melon mods |
| `<game>\UserData` | `Loader.cfg`, `MelonPreferences.cfg` |
| `<game>\MelonLoader\Il2CppAssemblies` | Generated interop assemblies to compile against |
| `<game>\MelonLoader\Latest.log`, `Logs\` | Startup log and rotated logs |

Source for the folder constants: `MelonEnvironment.cs` (`ModsDirectory`, `PluginsDirectory`, `UserLibsDirectory`, `UserDataDirectory`, `MelonLoaderLogsDirectory`). [web: https://github.com/LavaGang/MelonLoader/blob/master/MelonLoader/Utils/MelonEnvironment.cs]

**Confirm-loaded checks**

- `Latest.log` starts with the expected `MelonLoader v0.7.x` and `Game Version: 1.744.58126`; if the version differs, the game updated and mods may be stale.
- Each expected DLL has a `Melon Assembly loaded` line; failures appear as red errors immediately after.
- In game, BoneLib's menu appears (B/Y) under Preferences → BoneMenu; Fusion appears under Preferences → Fusion.
- Bisect with the `--no-mods` launch argument; it loads no plugins or mods and proves whether a crash is mod-related. [web: https://melonwiki.xyz/]

## 6. Known-good stacks (and caveats)

### (a) Level / spawnable authoring (official, content only)

**Use:** Unity **2021.3.16f1** + **3D Built-in** + **Marrow SDK 1.2.0** + **Marrow Backlot 1.2.0**.

Why: that is the pairing SLZ released on the same day as Patch 6 (SDK and Backlot both 2024-08-27), and it is what this machine's project has. It produces content for the live `1.744.58126` build with no runtime mods required. [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/1.2.0] [web: https://github.com/StressLevelZero/MarrowBacklot/releases/tag/1.2.0]

Caveats: the registry's default is now 1.2.1 (2 days old); 1.2.1 upgrades UltEvents to v3 and fixes security/console issues, but no shipped game build has exercised it yet — `[UNVERIFIED]`. If you need maximum parity with existing tutorials/assets, pin 1.2.0; if you need the UltEvents fixes, test 1.2.1 on a copy first. Do not open the project in 2022.3 (as the local one is) and expect support.

### (b) Custom gun / NPC / non-Marrow component authoring

**Use:** Unity 2021.3.16f1 + **Extended SDK** (`MarrowSDKExt.git`, currently 1.2.1) + **Marrow-ExtendedSDK-MAINTAINED** dummy scripts + **Backlot Standalone** (only if needed).

Why: only Extended exposes the game's gun/NPC/PuppetMaster dummy types; the official SDK deliberately does not. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]

Caveats: community-only, no support, dummy scripts are last touched 2026-07-24 against Patch 6; the 1.2.1 fork sync landed 2026-12-09, so the combined 1.2.1 pair is untested. Never install the official SDK/Backlot in the same project. Expect missing-script references if you migrate an old Extended project, and expect breakage on any future game patch.

### (c) Code mods (BoneLib / LabFusion / custom DLLs)

**Use:** BONELAB Patch 6 (`1.744.58126`) + **MelonLoader 0.7.2** (installed and verified here) or **0.7.3** + **BoneLib 3.2.2** (latest; 3.1.4 verified here) + **LabFusion 1.14.3** if you need multiplayer.

Why: 0.7.x is the current loader generation; BoneLib 3.x targets it and Patch 6; Fusion 1.14.3 explicitly supports Patch 6. [web: https://thunderstore.io/c/bonelab/p/bonelib/BoneLib/versions] [web: https://github.com/Lakatrazz/BONELAB-Fusion/wiki]

Caveats: all of this is pinned to a game that has not updated since Oct 2024. If BONELAB ships Patch 7, Fusion's wiki says it will stop working until updated, and BoneLib/mod DLLs may need rebuilds against new interop assemblies. MelonLoader 0.7.3 is newer than the installed 0.7.2 but has not been exercised on this machine; upgrade only with a backup of `Mods`/`UserData`.

## 7. Where things live on this machine

| What | Path |
|---|---|
| Unity project | `C:\Users\<USER>\Bonerlabs` (Editor `2022.3.22f1` — not supported) |
| Project manifest / lock | `C:\Users\<USER>\Bonerlabs\Packages\manifest.json`, `packages-lock.json` |
| SDK 1.2.0 package cache | `C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0` |
| Backlot 1.2.0 cache | `C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.backlot@1.2.0` |
| Compiled SDK editor assemblies | `C:\Users\<USER>\Bonerlabs\Library\ScriptAssemblies\SLZ.Marrow.Editor.dll`, `SLZ.Marrow.dll` |
| SDK project preferences (game paths) | `C:\Users\<USER>\Bonerlabs\Library\SDKPreferences.json` |
| Packed pallet output | `C:\Users\<USER>\Bonerlabs\BuiltPallets\StandaloneWindows64\<Author>.<PalletName>` `[INFERENCE]`; not created on this machine yet |
| BONELAB install | `N:\<BONELAB_INSTALL>` |
| Code mods | `N:\<BONELAB_INSTALL>\Mods` (`BoneLib.dll`, `LabFusion.dll`, `MThreadFBT.dll`, `RagdollPlayer.dll`, `RagdollView.dll`) |
| User libraries / plugins | `N:\<BONELAB_INSTALL>\UserLibs` (empty), `...\Plugins` |
| MelonLoader config | `N:\<BONELAB_INSTALL>\UserData\Loader.cfg` |
| MelonLoader logs | `N:\<BONELAB_INSTALL>\MelonLoader\Latest.log`, `...\MelonLoader\Logs\*.log` |
| IL2CPP interop assemblies | `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies` |
| Content/pallet mods (game runtime) | `C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods` |
| Game player log / Fusion data | `C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Player.log`, `...\Fusion` |

Note: the local `Latest.log` header records `Core::BasePath = O:\<OLD_INSTALL>\BONELAB`, while the folder on this machine is `N:\<BONELAB_INSTALL>`. Treat `N:` as authoritative; the log was produced from a copy/moved install. [local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:12]

## Gotchas

- **Two `Mods` folders.** Packed pallets go to `%LocalLow%\Stress Level Zero\BONELAB\Mods`; code DLLs go to `<game>\Mods`. Putting a pallet in the game root silently does nothing, and putting a DLL in LocalLow does nothing. [wiki: BuildPallet.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:33]
- **Wrong Unity version.** 2021.3.16f1 is mandatory for official support; the local project is 2022.3.22f1. A newer Editor can compile the SDK but package serialization/Addressables output is not validated by SLZ. [wiki: ProjectSetup.md] [local: C:\Users\<USER>\Bonerlabs\ProjectSettings\ProjectVersion.txt:1]
- **URP is not supported.** Use the Built-in 3D Core template; URP produces shader/render errors. One popular mod.io Extended guide tells you to use URP — it is wrong. [wiki: ProjectSetup.md] [web: https://mod.io/g/bonelab/r/how-to-install-the-extended-marrow-sdk-tutorial]
- **1.2.1 is two days old.** The registry now hands new projects 1.2.1 while Backlot remains 1.2.0 with a `com.stresslevelzero.marrow.sdk: 1.2.0` dependency. A fresh install combining them is what the registry yields today, but Editor/package-manager behaviour with the pinned dependency is `[UNVERIFIED]` here. [web: https://registry.stresslevelzero.com/com.stresslevelzero.marrow.backlot]
- **Extended and official SDK cannot coexist.** The conflict is duplicate types, not a load-order issue. [web: https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED]
- **Extended Backlot is a different package.** `Marrow-Backlot-Standalone` has the same package name (`com.stresslevelzero.marrow.backlot`) but is maintained separately; use it only with Extended. [local: C:\Users\<USER>\marrow-research\online\Marrow-Backlot-Standalone\package.json]
- **Dummy scripts are not implementations.** Do not debug gun/NPC behavior in the Editor expecting dummy-script logic to run; the game swaps them at load. [web: https://github.com/meowsandstuff/Marrow-ExtendedSDK]
- **Hollow SDK methods.** `CrateSpawner.SpawnSpawnable`, `SpawnForce.ApplyForce`, `MarrowSettings.Pack` etc. log `Hollowed Method:` in the Editor; runtime behavior only exists in-game. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64]
- **Game update risk is existential.** Fusion states it works only on Patch 6; BoneLib and every code mod are built against 1.744.58126 interop assemblies. A Patch 7 would invalidate the whole runtime stack until each project updates. [web: https://github.com/Lakatrazz/BONELAB-Fusion/wiki]
- **For BONELAB, MelonLoader 0.7.x uses the IL2CPP/.NET 6 path.** The Mono layout and `Plugins` semantics do not apply; use `Mods` for Melon mods. [web: https://melonwiki.xyz/]

## Verification notes

- `curl https://registry.stresslevelzero.com/com.stresslevelzero.marrow.sdk` and `.../com.stresslevelzero.marrow.backlot` — confirmed latest versions 1.2.1 and 1.2.0, exact package dependency lists, and the `unity`/`unityRelease` fields.
- GitHub REST API (`/repos/...`, `/releases`, `/commits`) — confirmed release dates (SDK 1.2.1 2026-12-08, 1.2.0 2024-08-27; Backlot 1.2.0 2024-08-27), archived status of `meowsandstuff/Marrow-ExtendedSDK`, last-commit dates for every Extended fork, BoneLib 3.2.2 (2026-08-13), MelonLoader 0.7.2/0.7.3, LabFusion 1.14.3 (2026-10-24), and that `LavaGang/LabFusion` is a dead URL (real repo is `Lakatrazz/BONELAB-Fusion`).
- `git -C <repo> log -1 --format='%H %ci %s'` on all local Extended/Backlot/SDK clones — confirmed the local clone dates and versions (including `MarrowSDKExt` commit `4e67145` "1.2.1", 2026-12-09).
- Read `C:\Users\<USER>\marrow-research\online\MarrowSDK.wiki\ProjectSetup.md`, `Home.md`, `PalletsAndCrates.md`, `BuildPallet.md`, `Levels.md`, `ModRepositories.md` — canonical Unity version, modules, registry scopes, template, first-pallet flow, build/install flow.
- Read the maintained Extended README in full — install ordering, no-official-SDK rule, Backlot Standalone requirement, duplicate-type/git/catalog troubleshooting.
- `stat` + `cat` on `C:\Users\<USER>\Bonerlabs\ProjectSettings\ProjectVersion.txt`, `Packages\manifest.json`, and `Packages\packages-lock.json` — proved the local project is Unity 2022.3.22f1 with SDK/Backlot 1.2.0, static-batching 1.0.1, and the SLZ registry entry.
- `grep`/`sed` on SDK 1.2.0 source — confirmed `SDK_VERSION = "1.2.0"`, `RUNTIME_MODS_DIRECTORY_NAME = "Mods"`, `BUILT_PALLETS_NAME = "BuiltPallets"`, hollowed methods, the pack/install button labels, `SDKPreferences.json` path, and `ModBuilder`'s LocalLow-based game detection.
- `grep` on `N:\<BONELAB_INSTALL>\MelonLoader\Latest.log` — confirmed MelonLoader 0.7.2, game 1.744.58126, Unity 2021.3.16f1, BoneLib 3.1.4, LabFusion 1.14.3, and loaded DLL paths.
- `strings` on `BONELAB_Steam_Windows64_Data\globalgamemanagers` — confirmed the baked version string `1.744.58126`.
- Read Steam news API, changelog.gg, SteamDB patch pages, and the Fusion wiki — established that Patch #6 (2024-08-27) plus the 2024-10-31 hotfix (build 16240753) is the newest public build.

## Open questions

- No official SLZ artifact maps game version `1.744.58126` to a build number; the Patch 6 + hotfix mapping is `[INFERENCE]`, not a quoted fact.
- Whether UPM accepts SDK 1.2.1 alongside Backlot 1.2.0's exact `1.2.0` dependency in a clean project was not tested (Unity was not run).
- Whether `MarrowSDKExt` 1.2.1 + the 2026-07-24 dummy scripts compile and pack cleanly in 2021.3.16f1 is `[UNVERIFIED]`.
- The exact packed-pallet path (`BuiltPallets\StandaloneWindows64\<barcode>`) is inferred from the shipped Addressables profile; no pallet has been packed in the local project.
