---
title: Workflows and recipes
applies_to: Marrow SDK 1.2.0 / 1.2.1, Backlot 1.2.0, Extended 1.2.1, BONELAB 1.744.58126
confidence: high
last_verified: 2026-12-10
---

# Workflows and recipes

End-to-end procedures. Each recipe lists the exact entry point, the expected result, and the check that proves it worked. Editor UI paths are for Unity 2021.3.16f1 with SDK 1.2.x; code APIs are verified against the 1.2.0 source unless noted.

## 1. Bootstrap an official content project

1. Install Unity Hub and Unity **2021.3.16f1** with Windows Build Support (IL2CPP), Android Build Support + SDK/NDK/OpenJDK if targeting Quest. [wiki: ProjectSetup.md]
2. Create a **3D (Built-in Render Pipeline) Core** project. This is the project *template* only: the SDK installs SLZ's URP fork, and all content materials must be **URP/Lit**. Do not use the URP template.
3. `Window → Package Manager → Gear → Advanced Project Settings`; add scoped registry:
   - Name `SLZ`
   - URL `https://registry.stresslevelzero.com`
   - Scopes: `com.stresslevelzero`, `com.unity.render-pipelines`, `com.unity.shadergraph`
4. In Package Manager select `My Registries`, install **Marrow SDK** (pulls URP/Core/etc.) and **Marrow Backlot**.
5. First launch: the Getting Started window asks for the BONELAB install. Point it at `.../BONELAB/BONELAB_Steam_Windows64_Data`. Confirm the external `BONELAB Content` pallet appears in the Asset Warehouse.
6. Check `Library/MarrowSDK/SDKPreferences.json` contains the path. Example on this machine: `N:/<BONELAB_INSTALL>/BONELAB_Steam_Windows64_Data`.

**Verification:** Asset Warehouse lists `BONELAB Content`; Console has no compile errors; Project Validation passes.

## 2. Create a pallet and a level crate

1. Open Asset Warehouse (`Stress Level Zero → Void Tools → Asset Warehouse` in 1.2.0; the 1.2.1 menu drops the `(1.2.0)` suffix, or use the toolbar warehouse button).
2. `Create Pallet+` → set Pallet Title and Author → Create. The pallet becomes the working pallet.
3. Select the pallet in the tree → Inspector → `Create Level Crate`.
4. Choose default scene (recommended) or `Custom Scene`; set Level Title → Create.

The default scene includes lighting, light/reflection probes, baked volumetric fog, Zones, and a Player Marker. [wiki: PalletsAndCrates.md, Levels.md]

**Verification:** the crate appears under the pallet; the generated scene opens and contains a `PlayerMarker`.

## 3. Build a playable level

### Geometry and impact surfaces
- Add geometry (ProBuilder/Blender), colliders, and baked lighting.
- Add `ImpactProperties` to static/dynamic surfaces. Use the **Surface Painter** overlay (Scene view → Spacebar → Surface Painter) to paint `SurfaceDataCard`s and apply suggested physics materials. Magenta checkerboard = missing ImpactProperties; cyan = missing SurfaceDataCard. [wiki: ImpactProperties.md]

### Zones and spawning
- Scene view → Spacebar → **Zone Creation and Linking** overlay.
- Create zones from geometry bounds/dimensions, inset them so they do not overlap, and link zones by line of sight. Unique names are required. [wiki: ZoneLinks.md]
- Add spawners: drag a Spawnable Crate from the Asset Warehouse into the scene, or `GameObject → MarrowSDK → Crate Spawner`, then assign the crate. Parent the spawner under the Zone that should trigger it.
- For on-demand spawning: enable `Manual Mode` on the CrateSpawner, create a Zone Event (`GameObject → MarrowSDK → Zone Event`), add the Player BoneTag as activator, and call `SpawnSpawnable()` from On Zone Enter. [wiki: Spawnables.md, ZoneEvents.md]
- Player spawn point: exactly one `PlayerMarker` in the level. [wiki: Levels.md, PlayerMarker.md]

### Fixtures and circuits (SDK 1.2+)
- Drag a Fixture DataCard (button, lever, switch, slider, airlock) from the Asset Warehouse into the scene. Fixtures output 0–1.
- Add an Actuator (`EventActuator`, `MaterialSwitchActuator`) and wire the fixture's `CircuitSocket`/decorator to the actuator's input.
- Use `Value`, `Add`, `Multiply`, `Remap`, `Flipflop`, `Xor` nodes to transform signals; set Low/High thresholds on actuators. [wiki: Fixtures.md]

### Audio
- `ZoneMusic` and `ZoneAmbience` are ZoneLinkItems; add them to zones and assign `MonoDisc` tracks / `AudioReverbData`. [wiki: ZoneMusic.md, ZoneAmbience.md]

### Large levels
- Enable `Multi Scene` on the Level Crate for Scene Chunks.
- Root Persistent Scene: PlayerMarker, Zones, CrateSpawners, music/ambience, sky, directional light.
- Additive chunk scenes: static geometry, baked lights, reflection probes.
- `ZoneChunkLoader` lists chunks to load per zone; `ZoneCuller` defines what freezes/hides. Keep gameplay CrateSpawners out of additive scenes. [wiki: SceneChunks.md]

**Verification:** enter Play Mode in the editor for layout only. The SDK ships skeleton components: `Zone`, `ZoneLink`, `ZoneItem`, `Circuit`, `Actuator`, `PlayerMarker`, and `ImpactProperties` contain little or no runtime logic, so triggers, circuits, and impact FX do not run in the Editor. Final proof is always a packed build loaded in BONELAB. See `03-runtime-systems.md`.

## 4. Create an avatar crate

1. Import FBX: Humanoid rig, `Create From This Model`, `Standard 4 Bones`, apply scale in the 3D app, T-pose with consistent bone axes. [wiki: Avatars.md]
2. Use URP/Lit materials; remove foreign scripts; apply prefab overrides before packing.
3. Add the `SLZ.VRMK.Avatar` component: at least one Body Mesh, wrist bones, eye bones or an `Eye Center Override`, then tune body/soft-body gizmos.
4. Asset Warehouse → pallet → `Add Crate` → `Avatar Crate` → assign the prefab.
5. `Generate Packed Assets` for a preview, then `Pack Pallet`.

**Verification:** avatar appears in the in-game Avatars menu and renders (not invisible/T-pose).

Deep dives: `33-avatar-modding-and-import.md` (import → crate → pack), `34-avatar-runtime-and-selection.md` (runtime/selection), `35-avatar-performance-and-case-studies.md` (performance).

## 5. Pack, install, and test a pallet

1. Select the pallet → Inspector → `Pack Pallet` → `Pack for PC` (or Quest).
2. Packing runs an Addressables content build into `BuiltPallets/<BuildTarget>/<PalletBarcode>/`. The folder contains `<barcode>.pallet.json`, `catalog_<barcode>.json`, `catalog_<barcode>.hash`, `<barcode>_monoscripts.bundle`, `<barcode>_unitybuiltinshaders.bundle`, and one subfolder per crate-type group with the `*.bundle` payloads. A File Explorer window opens on it.
3. Copy that **whole folder** into:
   - PC: `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`
   - Quest: `Android/data/com.StressLevelZero.BONELAB/files/Mods`
4. Launch BONELAB → Mods menu → Levels/Avatars/Utility Gun, depending on crate type.
5. Iterate with Developer Mode: in-game `Mods → Settings` enable Developer Mode; in Unity `Stress Level Zero → Void Tools → DevMode`; connect `ws://127.0.0.1:50152/console`; run `aw.reload` after repacking and recopying. [wiki: DeveloperMode.md]

**Verification:** the pallet loads without missing-script errors, the level/avatar/spawnable appears, and a clean profile reproduces it.

## 6. Custom gun / weapon with Extended SDK

Prerequisite: read `05-extended-sdk.md` and install Extended correctly (git package + repo zip + Backlot Standalone as needed). Base SDK cannot do this.

High-level workflow (details and exact components in `05`):
1. Create a pallet and a `SpawnableCrate` in the Extended project.
2. Build the weapon prefab from the Minimal Rifle example under `Examples/Minimal Rifle with Mag and Projectile` (or the fork's equivalent).
3. Keep the example's component set intact: `Gun`, `GunSFX`, grips, magazine/cartridge sockets, `AmmoInventory`/`AmmoGroup` data, hand poses. Dummy scripts must match the game's original namespaces/classes.
4. Assign the prefab to the crate, pack the pallet, install, and spawn via the Utility Gun.
5. Test fire/reload/eject in-game; missing references usually mean a dummy script/class didn't resolve.

**Verification:** weapon spawns, fires, consumes/refills ammo, and reloads after a game restart.

## 7. MelonLoader/BoneLib code mod

`06-code-modding-runtime.md` has the compile-verified project, full API tables, and patch shapes. Minimal loop:
1. Create a `net6.0` class library. Reference `MelonLoader\net6\{MelonLoader,0Harmony,Il2CppInterop.*}.dll`, `MelonLoader\Il2CppAssemblies\{Il2Cppmscorlib,Il2CppSLZ.Marrow,Assembly-CSharp,UnityEngine,...}.dll`, and `Mods\BoneLib.dll`. Never reference the editor SDK `SLZ.Marrow.dll`.
2. Add assembly attributes `[assembly: MelonInfo(typeof(ModMain), "Name", "1.0.0", "Author")]` and `[assembly: MelonGame("Stress Level Zero", "BONELAB")]`.
3. In `MelonMod.OnInitializeMelon`, create a BoneMenu page: `Page.Root.CreatePage("My Mod", Color.cyan)`. Harmony patches on `Il2Cpp*` types are applied automatically before `OnInitializeMelon` unless you opt out with `[assembly: HarmonyDontPatchAll]`.
4. Gate player access on `Hooking.OnLevelLoaded` / `Player.RigManager != null`; `Player.Head`, hands, and the warehouse are null before spawn/boot.
5. Spawn content with `HelperMethods.SpawnCrate(barcode, position, rotation, Vector3.one)` (never leave scale as `default(Vector3)`, which passes zero scale) or `AssetSpawner.Spawn(new Spawnable { ... })`.
6. Build with `dotnet build -c Release`; copy only your DLL (plus third-party dependencies to `UserLibs\`). Launch and read `MelonLoader\Latest.log`.

**Verification:** your initialization line appears in the log; the BoneMenu page appears in-game; the patched behavior changes; no `TypeLoadException`/`MissingMethodException`.

## 8. Look up an object by barcode (runtime)

The runtime registry is `SLZ.Marrow.Warehouse.AssetWarehouse`. The SDK exposes synchronous lookups and async asset loads; exact signatures are in `02-warehouse-crates-pallets.md` and `09-api-index/sdk-api-1.2.0.md`. Pattern:

```csharp
// Pseudo-code: verify member availability for your SDK version before use.
if (AssetWarehouse.ready &&
    AssetWarehouse.Instance.TryGetCrate(new Barcode("your.pallet.crate"), out Crate crate))
{
    UnityEngine.Object asset = await crate.LoadAssetAsync();
    // Instantiate/spawn through the game's pooling/spawn API, not raw Instantiate,
    // when the asset is a Marrow spawnable.
}
```

Do not call hollow SDK methods (`CrateSpawner.SpawnSpawnable`, etc.) from editor tooling; they only work in-game. See `AGENTS.md`.

## 9. Choose the pipeline

| You want | Pipeline | Why |
|---|---|---|
| A level using vanilla/BONELAB content | Official SDK + Backlot | Supported, stable, no custom code |
| A prop that reuses an existing BONELAB spawnable's prefab | Official SDK crate | The game supplies spawn policy/pooling |
| A new weapon, ammo item, NPC, or game-side component | Extended SDK content | Official SDK lacks the runtime types |
| A new behavior, UI, keybind, or runtime system | MelonLoader code mod | Content mods cannot ship code |
| A new item that needs custom code *and* art | Extended content + code mod | Content defines the crate; code can spawn/manipulate it |
| Multiplayer behavior | LabFusion module/code mod | Content alone does not synchronize |

**Never** try to make the official SDK spawn a custom prefab by copying game types into the project; that is what Extended exists for, and hand-rolled shims drift from the game's serialized layout.

## 10. Dev loop and iteration

1. Enable in-game Developer Mode (`Mods → Settings`) and connect the SDK DevMode window to `ws://127.0.0.1:50152/console`.
2. Pack the pallet (**Pack for PC**), then copy the generated `<barcode>` folder over the installed one.
3. Run `aw.reload` to reload pallets without restarting; `level.reload` to re-enter the current level; `repo.list` / `repo.add` for repositories. [wiki: DeveloperMode.md]
4. Keep `MelonLoader\Latest.log` open for code mods; Unity Console for packing.
5. For level iteration, keep the game in the level and use `level.reload` after repacking; for avatar iteration, switch away and back to force re-instantiation.
6. Do a full restart after changing pallet dependencies, barcodes, or Addressables group structure; reload alone will not re-resolve those.

## 11. Release checklist

- [ ] Barcodes are final and unique; pallet title/author set; version bumped.
- [ ] Every crate's main asset is assigned; no missing scripts in the packed prefabs.
- [ ] Pallet dependencies declared and tested on a clean profile.
- [ ] Packed separately for PC (`StandaloneWindows64`) and Quest if both are supported.
- [ ] Clean-install test: remove the mod folder, copy the release folder back, launch, verify level/avatar/spawnable.
- [ ] Test without optional code mods (BoneLib/LabFusion) unless they are required dependencies.
- [ ] Zip the **whole** `<Author>.<PalletName>` folder (folder structure intact) for mod.io/Thunderstore. [wiki: SharingPackedContent.md]
- [ ] Include a README with required game/SDK version, dependencies, and known issues.
- [ ] Do not ship `Library/`, `obj/`, `.git/`, or editor-only assets inside the pallet folder.

The distribution mechanics behind this checklist — repository JSON, `repositories.txt`, version/update detection, and install identity — are owned by [38-mod-distribution-and-repositories.md](38-mod-distribution-and-repositories.md) §3–§7.

## 12. Test matrix

| Surface | What it proves | Limits |
|---|---|---|
| Unity Editor, not playing | Authoring data, validation, prefab wiring | Does not run zones/circuits/impact FX |
| Unity Play Mode | Layout, camera, basic object placement | SDK components are skeletons; no real spawning/culling |
| Packed pallet, local install | Addressables/catalog/bundle correctness, runtime binding | Single machine/profile |
| Clean profile | Dependencies and install layout | Slower; do before release |
| BONELAB + LabFusion | Multiplayer sync/desync | Fusion must support the current patch |
| Quest build | Android textures/ASTC, shader/platform differences | Requires Quest pack + device |

## 13. Performance checklist

- Prefer Scene Chunks for large levels; keep gameplay spawners in the Root Persistent Scene.
- Keep ImpactProperties on real colliders only; avoid per-triangle MeshColliders where a primitive works.
- Bake lighting and reflection probes; avoid realtime lights beyond what the level needs.
- Use `PackWithDedupe` when shared assets are duplicated, but verify meshes/animations were not stripped (see `08`).
- Watch texture memory: stream settings and crunch/compression matter more on Quest.
- Avatars: fewer bones/meshes and smaller textures reduce load; test in the actual avatar menu, not just the scene.
- Code mods: avoid per-frame allocations and `GetComponent` in `Update`; cache rig/hand references on level load.

## 14. Multiplayer notes

- Content mods must be installed by every player who needs the level/avatar/spawnable; the host does not stream assets.
- Code mods are not automatically synchronized by LabFusion; a Fusion module is required for custom networked behavior. `[INFERENCE]` from Fusion's module model; verify against `06`/LabFusion docs.
- Test the mod without Fusion first; then with Fusion on a dedicated/test lobby.
- Barcodes and pallet versions must match across clients; mismatched versions can desync or fail to resolve spawnables.

## 15. Quest build notes

- Install **Android Build Support + SDK/NDK/OpenJDK** in Unity 2021.3.16f1; missing modules surface as misleading pack/Addressables errors. [wiki: ProjectSetup.md]
- Project Validation enforces Android **IL2CPP**, **ASTC** texture compression, **Vulkan** graphics API, and the SDK quality preset. Fix via the validation window before packing. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:38-147]
- Pack with **Pack for Quest**; the Addressables build target switches to Android and output lands under `BuiltPallets/Android/<barcode>/`. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:519-524]
- Install to `Internal shared storage/Android/data/com.StressLevelZero.BONELAB/files/Mods/<Author>.<Pallet>`; accept the headset's file-access prompt. [wiki: BuildPallet.md]
- Budget texture memory and shader variants aggressively: lower resolution, crunch/compression, fewer unique materials, baked lighting, and no realtime volumetrics on large levels.
- Test on-device; Editor/PC results do not predict Quest GPU cost, thermal throttling, or load times.

## Verification notes

- Editor UI steps and required components cross-checked against the official wiki pages named inline.
- Pack/install paths from `BuildPallet.md` and `MarrowSDK.RuntimeModsPath` (`Application.persistentDataPath/Mods`).
- Version-specific fixture/circuit behavior from SDK 1.2.0 `CHANGELOG.md`.
- Code pattern is labeled pseudo-code; exact API confirmation is in `02` and `09`.
