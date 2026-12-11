---
title: Pitfalls and troubleshooting
applies_to: Marrow SDK 1.2.0 / 1.2.1, Backlot 1.2.0, Extended 1.2.1, BONELAB 1.744.58126
confidence: high
last_verified: 2026-12-10
---

# Pitfalls and troubleshooting

Symptom → cause → fix. Start with the first table; it covers the failures that account for most lost hours.

## 1. Setup and project

| Symptom | Cause | Fix |
|---|---|---|
| Package Manager cannot find Marrow SDK | SLZ scoped registry missing/mistyped | `Edit → Project Settings → Package Manager → Scoped Registries`: name `SLZ`, URL `https://registry.stresslevelzero.com`, scopes `com.stresslevelzero`, `com.unity.render-pipelines`, `com.unity.shadergraph`. Use the copy buttons in the wiki. [wiki: ProjectSetup.md] |
| URP errors after creating the project | Project created from the Universal 3D template | Create a **3D (Built-in Render Pipeline) Core** project; the SLZ registry supplies its own URP packages. [wiki: ProjectSetup.md] |
| Editor version warnings / compile errors in SDK | Wrong Unity version | Use exactly `2021.3.16f1`. Newer editors are not supported by the SDK packages. [wiki: ProjectSetup.md] |
| “Game install not found”, no `BONELAB Content` pallet | SDK cannot locate the game | Set the install path in the SDK's Getting Started/Game Install Locator. It writes `Library/MarrowSDK/SDKPreferences.json` with `_marrowGameInstallPaths` pointing at the `..._Data` folder, e.g. `N:/<BONELAB_INSTALL>/BONELAB_Steam_Windows64_Data`. |
| Project compiles but content components are missing from Add Component | SDK package not fully imported / compile errors | Check Console; ensure both `com.stresslevelzero.marrow.sdk` and Backlot are installed; reimport. Components are under the `MarrowSDK` Add Component category. |
| Layers appear missing | Project layers not set up | Run Marrow Project Validation; it enforces the Marrow layers. Changelog 0.6.0 notes layers still work but validation flags them. [src: CHANGELOG.md] |

## 2. Authoring model

| Symptom | Cause | Fix |
|---|---|---|
| `NotImplementedException: ... Hollowed Method` in play mode/editor | Calling an SDK stub that only the game implements | Do not call hollow methods from editor code. In a built level the game's implementation is used. Known stubs in 1.2.0: `CrateSpawner.SpawnSpawnable`, `CrateSpawner.SetSpawnable`, `SpawnForce.ApplyForce`, `MarrowSettings.ImportPackedAssets`, `ExportPackedAssets`, `Pack`, `GeneratePackedAssets`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64] |
| Custom weapon/gun cannot be created | Base SDK explicitly does not support custom spawnables | Use Extended SDK (`05-extended-sdk.md`) or ship the item via a code mod. Do not promise this with official SDK 1.2.x. [src: CHANGELOG.md] |
| Spawned object appears in editor but not in game | Missing/incorrect crate reference, pallet not installed, or barcode collision | Check the pallet folder is in `Mods/`, barcode is unique, and the game loaded the pallet (`MelonLoader/Latest.log` or DevMode `aw.reload`). |
| Barcode rejected / duplicate | Barcodes are derived from pallet + crate title; duplicates are invalid | Rename the crate or regenerate the barcode; keep titles unique per pallet. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs] |
| Zone events do nothing | Activator tags empty (Zone Events default to no permissions) | Add the Player BoneTag (or another activator) to the Zone Event's activator list. Linked Zones default to Player; Zone Events do not. [wiki: ZoneEvents.md] |
| CrateSpawner fires immediately instead of on cue | It is not in Manual Mode, or not parented under its Zone | Enable `manualMode` and call `SpawnSpawnable()` from a Zone Event/UltEvent; parent the spawner under the Zone that should trigger it. [wiki: Spawnables.md] |
| Enemies/items vanish when a scene chunk streams out | CrateSpawner lives in a streamed additive scene | Move gameplay CrateSpawners to the Root Persistent Scene; use Scene Chunks only for static geometry/lighting. [wiki: SceneChunks.md] |
| Zones, circuits, and impact FX do nothing in Editor Play mode | SDK components are skeleton facsimiles; the runtime logic lives in the game's IL2CPP assemblies | Expected. Pack and test in BONELAB; do not debug zone/circuit behavior in the Editor. See `03-runtime-systems.md`. |
| Avatar invisible or T-poses in game | Materials use non-URP shaders, or prefab overrides were not applied | Set materials to `Universal Render Pipeline/Lit`; edit the prefab directly or Apply Overrides before packing. [wiki: Avatars.md] |

## 3. Packing, Addressables, installation

| Symptom | Cause | Fix |
|---|---|---|
| Packing fails or produces empty bundles | Addressables build error | Read the Console; rebuild via the pallet's Pack button. Changelog notes historical Addressables breakage fixed in 0.6.0; stale Addressables state can still require a clean rebuild. [src: CHANGELOG.md] |
| Packed mod does not appear in game | Folder copied to wrong path or wrong layout | Copy the generated `Author.PalletName` **folder** into `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods` (PC). Quest: `Android/data/com.StressLevelZero.BONELAB/files/Mods`. [wiki: BuildPallet.md] |
| Pallet reload does nothing | Pallet changed but not repacked/reinstalled | Repack, copy the folder again, then run `aw.reload` in Developer Mode. [wiki: DeveloperMode.md] |
| Black skybox after build | Known 0.6.0 issue | Update the SDK (fixed in 1.0/1.1 line per changelog history); if it persists, verify the level's skybox/lighting setup against the default Marrow scene. [src: CHANGELOG.md] |
| Mod works locally, fails for others | Missing dependency pallet, platform mismatch (PC vs Quest), or absolute paths | Declare pallet dependencies, pack for the target platform, test on a clean install. [wiki: PalletsAndCrates.md, BuildPallet.md] |
| Game install path has spaces / non-ASCII | Tooling path handling | Prefer a simple path; SDK stores the path as a string and builds Addressables content from it. `[INFERENCE]` based on path handling in `MarrowSDK.cs`. |

## 4. Extended SDK

| Symptom | Cause | Fix |
|---|---|---|
| `No 'git' executable was found` in Package Manager | Git not installed or not on PATH | Install Git, add `C:\Program Files\Git\cmd` to PATH, restart Unity/PC. [src: extended/Marrow-ExtendedSDK-MAINTAINED/README.md] |
| `fatal: not in a git directory` / ownership error | Project path not owned by current Git user | Add the project path to Git's `safe.directory` (README gives the PowerShell steps). [src: extended/Marrow-ExtendedSDK-MAINTAINED/README.md] |
| Missing scripts everywhere after installing Extended | Repo zip not extracted into `Assets`, or leftover old Extended folder | Delete the old `Marrow-ExtendedSDK-*` folder completely, re-extract the new zip into `Assets/`, let Unity recompile. [src: extended/Marrow-ExtendedSDK-MAINTAINED/README.md] |
| Duplicate type/assembly errors (`SLZ.Marrow` already defined) | Official Marrow SDK package and Extended package installed together | Do not install the official `Marrow SDK`/`Backlot` packages with the Extended package. Follow the Extended README ordering; install `MarrowSDKExt` only. [src: extended/Marrow-ExtendedSDK-MAINTAINED/README.md] |
| Backlot prefabs break under Extended | Official Backlot is incompatible | Install `Marrow-Backlot-Standalone` instead. [src: extended/Marrow-ExtendedSDK-MAINTAINED/README.md] |
| NPC references show missing scripts after switching to PATCH-2 | PATCH-2 adds PuppetMaster dummy scripts that collide with older hand-made ones | Delete your old PuppetMaster/behavior/NPC dummy scripts before importing PATCH-2. [src: extended/Marrow-ExtendedSDK-PATCH-2/README.md] |
| Extended project breaks after a game patch | Dummy scripts mirror a specific game build | Use the fork matching your patch (Labworks = Patch 6), or update `MarrowSDKExt`; re-import the repo zip. Never mix forks. [src: extended/Marrow-ExtendedSDK-Labworks/README.md] |

## 5. Runtime code mods

| Symptom | Cause | Fix |
|---|---|---|
| Mod DLL not loaded | Wrong folder, wrong framework, or MelonLoader failed to generate assemblies | DLL goes in `BONELAB\Mods`. Check `MelonLoader\Latest.log` for load errors. MelonLoader 0.7.2 / Il2CppInterop 1.5.1 on this install. |
| `TypeLoadException`/`MissingMethodException` after game update | IL2CPP metadata changed; mod compiled against an older interop assembly | Rebuild against the current `Il2CppAssemblies`; update BoneLib; check the mod's target game version. |
| Missing dependency at load | Required DLL not in `Mods`/`UserLibs` | Put runtime dependencies in `Mods` (loaded) or reference-only assemblies in `UserLibs`; verify versions. |
| Harmony patch silently not applied | Wrong type/method signature, or the method is hollow in the SDK but implemented at runtime | Patch the **game** assembly type (`Il2Cpp...` in interop), not the SDK facsimile; log patch success in `OnInitializeMelon`. |
| Mod works in singleplayer, desyncs/crashes in Fusion | Multiplayer mods need LabFusion integration | Read `06-code-modding-runtime.md`; test without Fusion first. |
| `Player.RigManager`/`Player.Head` are null in `OnInitializeMelon` | Player does not exist until a level loads | Gate access on `BoneLib.Hooking.OnLevelLoaded` or null-check; use `OnWarehouseReady` for the warehouse. |
| Compile errors about missing `SLZ.Marrow` types or hollow methods | Compiling against the editor SDK instead of the game interop assemblies | Reference `MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll` / `Assembly-CSharp.dll`, not the package's `SLZ.Marrow.dll`. Interop types are `Il2Cpp`-prefixed. |
| Spawned item is invisible or zero-sized | `HelperMethods.SpawnCrate` passes its default `Vector3` as a non-null zero scale | Pass `Vector3.one` (or the intended scale) explicitly. |
| BoneMenu page missing in game | Page created before BoneLib initializes, or wrong API | Create it in `OnInitializeMelon` with `Page.Root.CreatePage(...)`; BoneLib loads first via its `MelonPriority`. |
| `MissingMethodException`/`TypeLoadException` only after a game or loader update | Stale `Il2CppAssemblies` proxies or an old mod build | Launch once to regenerate interop assemblies, rebuild the mod against them, and update BoneLib. |

## 6. Cross-cutting traps

- **SDK ≠ runtime.** The SDK is an authoring facsimile; it does not implement gameplay. Do not “fix” a hollow method locally and expect the game to use it.
- **Assembly identity is the contract.** Content serializes original namespace + class (e.g. `SLZ.Marrow.Warehouse.CrateSpawner`). Renaming/moving an Extended dummy class breaks binding. `[INFERENCE]` from `[OriginalName]` metadata and dummy-script design; see `05`.
- **Never mix SDK versions.** Package cache may contain multiple versions; Unity uses the one in `Packages/manifest.json`. Newer 1.2.1 content built with 1.2.0 APIs is usually fine, but pin consciously.
- **Version your pallet.** Barcodes persist in save data; renaming a crate can orphan saves/mod references.
- **Test on a clean profile.** Editor play mode does not exercise Addressables/mod loading the way a packed build does.
- **Logs are the first stop.** Unity Console for authoring; `MelonLoader/Latest.log` for runtime; `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB` for game-side files.

## Verification notes

- Hollow methods confirmed by `grep -rn "Hollowed Method"` over SDK 1.2.0: 7 hits, line numbers cited.
- Install/packing paths and validation rules cross-checked against `MarrowSDK.wiki/ProjectSetup.md`, `BuildPallet.md`, `Spawnables.md`, `ZoneEvents.md`, `SceneChunks.md`, `Avatars.md`, `DeveloperMode.md`.
- Extended install failure modes read from `Marrow-ExtendedSDK-MAINTAINED/README.md` and `Marrow-ExtendedSDK-PATCH-2/README.md`.
- Runtime loader versions read from `N:\<BONELAB_INSTALL>\MelonLoader\Latest.log`.
