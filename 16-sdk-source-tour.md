---
title: SDK source tour and compile model
applies_to: Marrow SDK 1.2.0 / 1.2.1, Backlot 1.2.0, Extended 1.2.1
confidence: high
last_verified: 2026-12-10
---

# SDK source tour and compile model

A map for agents who need to read or modify SDK-side code. If you only need an API signature, use `09-api-index/sdk-api-1.2.0.md`. If you need behavior, read the files listed here.

## 1. Assemblies and package layout

The SDK package ships source, not prebuilt runtime code, and Unity compiles it into assemblies:

| Assembly (asmdef) | Source root | Purpose | Editor-only? |
|---|---|---|---|
| `SLZ.Marrow` | `Scripts/SLZ.Marrow/SLZ.Marrow.asmdef` | Authoring facsimiles of Marrow runtime types, warehouse model, zones/circuits, avatar/VRMK types | No (some `#if UNITY_EDITOR` members) |
| `SLZ.Marrow.Editor` | `Scripts/SLZ.Marrow.Editor/SLZ.Marrow.Editor.asmdef` | Asset Warehouse UI, inspectors, wizards, validation, Addressables packing | Yes |
| `UltEvents` / `UltEvents.Editor` | `Scripts/UltEvents*` | Event/listener library used by zones, fixtures, spawners | Runtime + editor |
| `UniTask*` | `Scripts/UniTask*` | async primitives (`UniTask`, `UniTask<T>`) used across the API | Runtime |
| `SLZ.Serialize` | `Plugins/Serialize/SLZ.Serialize.dll` | JSON object graph serializer used by pallets/manifests | Runtime (DLL) |
| `com.stresslevelzero.static-batching` | external package | static batching support dependency | Runtime |

The package's runtime assembly is named `SLZ.Marrow.dll` — the same simple name as the game's runtime assembly. This is intentional: serialized content references types by original assembly/namespace/class, and the game binds them. See §4.

Package dependencies (1.2.0/1.2.1): Addressables 1.21.12, Mathematics 1.2.6, Newtonsoft JSON 3.0.2, URP/Core `8148.x`, ScriptableBuildPipeline 1.21.5, Splines 1.0.1, SubsystemRegistration, XR Management/Oculus/MockHMD (see `package.json`).

## 2. Namespace map (where to look)

| Namespace | Files (1.2.0) | Contains |
|---|---:|---|
| `SLZ.Marrow.Warehouse` | 33 | `Scannable`, `Crate`, `DataCard`, `Pallet`, `Barcode`, `MarrowAsset`, `AssetWarehouse`, `CrateSpawner`, references, manifests, packing |
| `SLZ.Marrow.Zones` | 18 | `Zone`, `ZoneLink`, `ZoneItem`, events, culling, chunk loading, ambience/music, aggro, spawn force/decorator |
| `SLZ.Marrow.Circuits` | 17 | `Circuit`, `Actuator`, sockets/decorators, nodes, event/material actuators |
| `SLZ.Marrow.Utilities` | 12 | gizmos, `SerializableDictionary`, `SerializableType`, math/transform helpers |
| `SLZ.Marrow` (root) | 5 | `MarrowSDK` constants/paths, `MarrowSettings`, `ImpactProperties`, `MarrowEntityPoseDecorator`, `ObjectStore+Marrow` |
| `SLZ.Marrow.Interaction` | 4 | `MarrowEntity`, `MarrowBody`, `MarrowLayers`, pose |
| `SLZ.Marrow.Forklift.Model` | 5 | mod repository/listing/target models |
| `SLZ.Marrow.SceneStreaming` | 1 | `PlayerMarker` |
| `SLZ.VRMK` | 3 | `Avatar`, soft body, gizmos |
| `SLZ.Marrow.Combat` | 1 | `IAttackReceiver` |
| `SLZ.Marrow.Data` | 1 | `AudioReverbData` |
| `SLZ.Data` | 1 | `AudioVarianceData` |
| `SLZ` | 1 | `EnumFlags` |
| `SLZ.MarrowEditor` | 2 | editor-only helpers compiled into runtime assembly |
| `SLZ.Marrow.Editor/...` | 78 | editor assembly (windows, inspectors, Addressables, validation) |

Full per-file index: `09-api-index/source-map.md`. Type/member index: `09-api-index/sdk-api-1.2.0.md`.

## 3. Compile guards and editor boundaries

- `#if UNITY_EDITOR` appears in both assemblies. Runtime code must not reference `UnityEditor`.
- Editor assembly types are not available in player builds; do not reference `SLZ.MarrowEditor*` from runtime components.
- Some runtime types expose editor-only members: `LevelCrate.AssetType`, `MarrowAsset.EditorAsset`, `CrateQuery.Barcode`, `Zone.Reset`, `PlayerMarker`'s entire body, `ImpactProperties` editor fields. Their behavior differs between editor and player.
- `MarrowSDK` constants are compile-time (`SDK_VERSION = "1.2.0"` locally, `"1.2.1"` in the 1.2.1 package). `SDKPreferences.json` lives under `Library/MarrowSDK/`; project preferences are editor-only.
- `MARROW_ASSET_REFCOUNT` is referenced in `#if` blocks but never defined in 1.2.0/1.2.1, so refcounted unload code compiles out. `MarrowAsset.UnloadAsset(false)` is a no-op; forced unload is required.

## 4. The facade pattern (most important)

The SDK is a **compile-time facade** over the game's runtime types:

1. The package defines classes such as `SLZ.Marrow.Warehouse.CrateSpawner` in an assembly named `SLZ.Marrow`.
2. Methods whose implementation lives in the game are hollow: they log `Hollowed Method: ...` and throw `NotImplementedException`. Examples: `CrateSpawner.SpawnSpawnable`/`SetSpawnable`, `SpawnForce.ApplyForce`, `MarrowSettings.ImportPackedAssets`/`ExportPackedAssets`/`Pack`/`GeneratePackedAssets` (`Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64`, `Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:71`).
3. The game ships its own `SLZ.Marrow.dll` with the real implementations. In interop assemblies, game types are `Il2Cpp`-prefixed but carry `[OriginalName("SLZ.Marrow.dll", "", "<Original.Type>")]`.
4. When a packed prefab/scene is loaded, Unity resolves the serialized script reference to the game's type by original assembly/namespace/class. The SDK's code is not shipped in the pallet and does not run.

Consequences for agents:

- Do not “implement” a hollow method and expect the game to use it. You would only change editor behavior.
- Do not rename/move a type or serialized field in a dummy/facade; it breaks binding.
- Do not add runtime logic to SDK components. Put behavior in a code mod or in a custom component whose serialized layout matches a game type.
- To check what the game actually exposes, decompile the interop type:
  `ilspycmd -t Il2CppSLZ.Marrow.Warehouse.CrateSpawner <Il2CppSLZ.Marrow.dll>`.

## 5. Lifecycle

### Editor

1. `AssetWarehouse` `[InitializeOnLoadMethod]` bootstraps when not entering play mode; creates the singleton and calls `InitAsyncLoadOnProjectOpen`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:257]
2. Pallets are discovered with `AssetDatabase.FindAssets("t:Pallet")`, filtered to SDK/package/`_MarrowAssets` locations. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1113]
3. External game pallets load from `SDKProjectPreferences.MarrowGameInstallPaths`; `WarehousePathResolver` rewrites Addressables internal IDs for pallet content. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1195] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:19]
4. Project validation runs ~1 s after domain reload and silently applies fixes. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowProjectValidation.cs:48-60]

### Runtime (game-owned)

1. `MarrowSDK.PrecachePaths` computes `RuntimeModsPath` = `persistentDataPath/Mods`, cache path, settings path. [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:71]
2. The game's `AssetWarehouse` implementation loads internal game pallets, then mods-folder pallets via manifests/catalogs. The SDK's player-build `LoadInitialPalletsAsync` body is empty; the game supplies the real methods. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:288] [game: Il2CppSLZ.Marrow.dll]
3. `WarehousePathResolver` maps `PALLET_BARCODE:`/mods paths to the owning catalog directory. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:79]
4. Crate assets load through Addressables by GUID; `CrateSpawner` delegates to the game's pool/spawn policy.

## 6. Key files by task

| I need to… | Read |
|---|---|
| Understand barcodes/references | `Warehouse/Barcode.cs`, `Scannable.cs`, `ScannableReference.cs`, `CrateReference.cs` |
| Add/lookup a crate at runtime | `Warehouse/AssetWarehouse.cs`, `Crate.cs`, `MarrowAsset.cs` |
| Change spawning behavior | `Warehouse/CrateSpawner.cs`, `CrateQuery.cs` (SDK), game `CrateSpawner`/`AssetSpawner`/`SpawnPolicy` |
| Author a level | `Zones/*`, `SceneStreaming/PlayerMarker.cs`, `Warehouse/LevelCrate.cs`, editor `Zones` inspectors |
| Wire fixtures/circuits | `Circuits/*`, wiki `Fixtures.md` |
| Add surfaces/impact FX | `ImpactProperties.cs`, `Warehouse/SurfaceDataCard.cs`, editor `SurfaceDataPainterOverlay.cs` |
| Create an avatar | `SLZ.VRMK/Avatar.cs`, `AvatarSoftBody.cs`, editor `AvatarEditor.cs` |
| Pack a pallet | `PalletPacker.cs`, editor `PalletPackerEditor.cs`, `AddressablesManager.cs`, `MarrowContentBuildScript.cs` |
| Change validation | `MarrowProjectValidation.cs`, `MarrowGenericValidationRules.cs`, `MarrowSDKExternalValidationRules.cs` |
| Understand serialized files | `Pallet.cs`, `PalletManifest.cs`, `PackedAsset.cs` + `10-file-formats-and-serialization.md` |

## 7. Adding a feature without breaking binding

| Goal | Safe approach |
|---|---|
| New editor tool/window | Add under an Editor folder/assembly; do not change runtime types |
| New runtime behavior | Code mod (Harmony/BoneLib), or a custom MonoBehaviour that the game does not need to know about |
| New content type | Not possible in base SDK; Extended adds game-side types. Do not invent `Crate` subclasses unless you also control runtime resolution |
| Extra serialized data on an existing prefab | Use an existing game component's fields; adding a new MonoBehaviour unknown to the game leaves a missing script at runtime |
| Custom spawnable | Extended SDK or code mod; base SDK marks it unsupported |

## 8. 1.2.1 source delta

- `MarrowSDK.SDK_VERSION` → `1.2.1`; pallets are stamped with the SDK version at pack time.
- `AWSpawnerEditorWin.cs` and `AWSpawnerOverlayToolbar.cs` removed (menu items 10 → 9; related inspector hook removed).
- `AssetWarehouse` reload uses `palletManifest.PalletPath`; catalog path derivation guards on a file literally named `pallet.json`.
- `LevelCrate.CURSED_SCENE_GUID` changes (`99c9720a…` → `9fc0d401…`) — the changelog's SampleScene GUID reroll fix.
- UltEvents upgraded to v3 (32 → 56 public types). No `SLZ.*` public member signature changes detected.
- Clean 1.2.1 source has 441 `.cs` files vs 410 in 1.2.0 (mostly vendored UltEvents).

## Verification notes

- File counts from `find … -name '*.cs' | wc -l` and per-directory `find | sed | uniq -c`.
- Hollow methods from `grep -rn "Hollowed Method"` (7 hits in 1.2.0).
- Lifecycle line numbers from the cited 1.2.0 files; 1.2.1 delta from `diff -rq` against the clean extraction.
- Facade behavior confirmed with `ilspycmd -t Il2CppSLZ.Marrow.Warehouse.CrateSpawner` (real `SpawnSpawnable` body, `[OriginalName]` attributes).

## Open questions

- Exact game-side initialization order between `MarrowGame`, `AssetWarehouse`, and scene streaming is not fully visible from interop stubs; see `11-game-runtime-internals.md`.
