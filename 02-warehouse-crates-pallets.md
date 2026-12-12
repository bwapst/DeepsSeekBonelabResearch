---
title: Marrow Warehouse — Pallets, Crates, DataCards, lookup and loading
applies_to: Marrow SDK 1.2.0 (source) / 1.2.1 (diff notes) / BONELAB 1.744.58126 (game assembly notes)
confidence: high
last_verified: 2026-12-10
---

# Marrow Warehouse: authoring model and runtime lookup

## TL;DR

- Everything scannable derives from `Scannable : ScriptableObject`; `Crate`, `DataCard`, and `Pallet` are the three branches. `SpawnableCrate` is an **empty** subclass of `GameObjectCrate`; `AvatarCrate`/`VFXCrate` are empty subclasses of `SpawnableCrate`. `LevelCrate` derives from `Crate` directly. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:47] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SpawnableCrate.cs:7] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:17]
- Objects are identified by a dotted **Barcode** string; generated barcodes contain only `[a-zA-Z0-9.]` and are at most 120 chars. Barcodes come from authored text, not GUIDs. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:44] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:280]
- Serialized reference types (`CrateReference`, `SpawnableCrateReference`, `DataCardReference`, `PalletReference`, …) store only a **barcode** and resolve through `AssetWarehouse.Instance`; they return `null`/`false` while `AssetWarehouse.ready == false`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/ScannableReference.cs:14] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateReference.cs:53]
- `AssetWarehouse` is a plain C# singleton (`Instance`, static `ready`), not a component. Use `AssetWarehouse.OnReady(...)` before any lookup during startup. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:32] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:126]
- `MarrowAsset` loads through **Addressables using the asset GUID as the address**; `.Asset` is `null` until a load completes. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:85] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:29]
- Unloading is opt-in: `UnloadAsset()`/`ReleaseAsset()` do nothing unless `forced: true`, because `MARROW_ASSET_REFCOUNT` is never defined in 1.2.0. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:180] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:56]
- In the **editor**, pallets are discovered with `AssetDatabase.FindAssets("t:Pallet")`; in a **player build** the SDK's `LoadInitialPalletsAsync` body is empty — the shipping game supplies its own pallet loading (`AssetWarehouse+_LoadInitialPalletsAsync_Build` exists only in the game assembly). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1113] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:288] [game: Il2CppSLZ.Marrow.dll]
- `CrateSpawner.SpawnSpawnable()` and `SetSpawnable()` are **hollow in the SDK**: they log `Hollowed Method:` and throw `NotImplementedException`; spawning is implemented by the game assembly. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:70]
- The 1.2.0 changelog's `Known Issues: Custom Spawnables unsupported` matches the official docs. Authoring a `SpawnableCrate` asset is possible; the missing pieces are a spawn-policy (`SpawnPolicyData` does not exist anywhere in the SDK) and an SDK-side spawn implementation. [src: CHANGELOG.md:26] [wiki: Spawnables.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SpawnableCrate.cs:7]
- Registry latest is **1.2.1**; the Warehouse directory differs from 1.2.0 only in `AssetWarehouse.cs` (two path fixes) and `LevelCrate.cs` (the "cursed scene GUID" constant changed). [web: https://registry.stresslevelzero.com/com.stresslevelzero.marrow.sdk] [local: packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse]

## Type hierarchy

`Pallet` is itself a `Scannable` (partial class) and owns lists of `Crate` and `DataCard`.

| Type | Base | Notes |
|---|---|---|
| `Scannable` (abstract) | `ScriptableObject` | Barcode/Title/Description/Unlockable/Redacted + packed-asset API. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:47] |
| `Pallet` (partial) | `Scannable` | Author, Version, SDKVersion, `List<Crate> Crates`, `List<DataCard> DataCards`, `List<PalletReference> PalletDependencies`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:14] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:80] |
| `RuntimePallet` | `Pallet` | Adds `catalog`, `catalogOperationHandle`, `catalogPath`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/RuntimePallet.cs:9] |
| `Crate` (abstract) | `Scannable`, `ICrate` | `MainAsset`, `AssetType`, `List<string> Tags`, `TagList BoneTags`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:18] |
| `CrateT<T>` (abstract) | `Crate` | Typed `LoadAssetAsync()` returning `UniTask<T>`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:151] |
| `GameObjectCrate` | `CrateT<GameObject>` | Main asset is `MarrowGameObject`; preview mesh, collider bounds. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:19] |
| `SpawnableCrate` | `GameObjectCrate` | Empty body. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SpawnableCrate.cs:7] |
| `AvatarCrate` | `SpawnableCrate` | Empty body. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AvatarCrate.cs:7] |
| `VFXCrate` | `SpawnableCrate` | Empty body. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/VFXCrate.cs:7] |
| `LevelCrate` | `Crate` | Main asset is `MarrowScene`; MultiScene + persistent/chunk/editor scene lists. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:17] |
| `DataCard` (abstract) | `Scannable` | `MarrowAssetT<DataCard> DataCardAsset`; `IsBundledDataCard()`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCard.cs:14] |
| `BoneTag` | `DataCard` | `IsBundledDataCard() => false`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/BoneTag.cs:7] |
| `MonoDisc` | `DataCard` | `MarrowAssetT<AudioClip> AudioClip`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MonoDisc.cs:8] |
| `SurfaceDataCard` | `DataCard` | PenetrationResistance, megaPascal, dynamic + static `PhysicMaterial`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:10] |
| `Fixture` | `DataCard` | `SpawnableCrateReference FixtureSpawnable`, static prefab, `List<MarrowMonoScript> Decorators`; editor extension `.fxt`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Fixture.cs:7] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Fixture.cs:15] |
| `EntityPose` | `DataCard` | `MarrowEntityPose PoseData`, spawnable ref, preview mesh, bounds. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/EntityPose.cs:12] |

`Crate.AssetType` defaults to `typeof(Object)`; `CrateT<T>` overrides it with `typeof(T)`. `LevelCrate.AssetType` is `SceneAsset` only inside `#if UNITY_EDITOR`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:22] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:153] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:91]

## Barcode format and generation

- Shape: parts joined by `"."`; every part passes `MarrowSDK.SanitizeID`, which removes **everything except** `[a-zA-Z0-9.]`. Spaces, `_`, `-`, unicode are stripped. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:74] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:280]
- `Barcode.separator` is a mutable static; `Barcode.EMPTY` is the literal `"null.empty.barcode"`; the legacy empty barcode is `"00000000-0000-0000-0000-000000000000"`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:44] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:45]
- `MAX_SIZE = 120`; `IsValidSize(null)` is false, but a null/empty *string* counts as size-valid because only length is checked — size-valid ≠ valid. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:47] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:95]
- `IsValid` is false for `null`, empty, `EMPTY`, and the legacy zero GUID. A `Barcode` also has implicit `bool` conversion to `IsValid`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:120] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:300]
- Composition rules:
  - Pallet: `Author` + `Title` with `.` removed. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:156]
  - Crate: `Pallet.Barcode.ID` + `GetCrateName(type)` (type name minus the literal `"Crate"`) + `Title` with `.` removed. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:85] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:74]
  - DataCard: `Pallet.Barcode.ID` + concrete type name + `Title` with `.` removed. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCard.cs:46]
- `Scannable.GenerateBarcode(force)` creates a fresh `Barcode` only if the current one is null/invalid, then calls the abstract `GenerateBarcodeInternal(force)`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:128]
- `Barcode.GenerateID(force, parts)` only writes when the barcode is invalid **or** `force == true`; otherwise it keeps the existing ID. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:159]
- `Pallet.GenerateBarcodeInternal` force-regenerates **all crates** in the pallet (`crate.GenerateBarcode(true)`), so regenerating a pallet barcode rewrites every crate barcode. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:156]
- In the editor, `OnAfterDeserialize` replaces an invalid barcode ID with `EMPTY` and rebuilds the cached hash. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:280]
- Equality/hash use `ID` (or a process-local `ShortCode` when `Barcode.useShortCode` is enabled). Do not persist short codes. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:12] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:199]

## Asset model

### MarrowAsset

- Holds one GUID string (`AssetGUID`), serialized field formerly `m_AssetGUID`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:19]
- `Asset` returns the Addressables handle result or `null` if the handle is invalid — it does **not** load on demand. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:29]
- `LoadAssetAsync<TObject>()` reuses an in-flight/completed handle; otherwise calls `Addressables.LoadAssetAsync<TObject>(AssetGUID)`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:85] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:118]
- `LoadAsset<TObject>(Action<TObject>)` invokes immediately if done, otherwise `ContinueWith(...).Forget()`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:147]
- `LoadSceneAsync(...)` is available on the base class and uses `Addressables.LoadSceneAsync(AssetGUID, …)`; `MarrowScene` (the `LevelCrate` main-asset type) inherits it. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:93] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:162]
- Editor-only: `EditorAsset` resolves by `AssetDatabase.GUIDToAssetPath` and `SetEditorAsset` writes the GUID back. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:274] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:291]
- Subclasses: `MarrowAssetT<T>`, `MarrowGameObject`, `MarrowMesh`, `MarrowTexture`, `MarrowTexture2D`, `MarrowScene`, `MarrowMonoScript`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:325] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:393] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:434]
- Hollow member: `LoadTask` getter returns `default` and its setter is empty. Do not use it. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:58]

### PackedAsset

`PackedAsset` is a serializable struct: `title`, `marrowAsset`, `List<PackedSubAsset> subAssets`, `assetType` (plus a private `assetFieldName`). `PackedSubAsset` is `subTitle` + `subAsset`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PackedAsset.cs:9] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PackedAsset.cs:41]

- `Scannable.PackedAssets` is the working list; `ExportPackedAssets()` clears and returns it, and each concrete type appends its own assets. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:151]
- `GameObjectCrate` appends `PreviewMesh`; `LevelCrate` appends `PersistentScenes` and `ChunkScenes` as sub-asset lists; `MonoDisc` appends `AudioClip`; `SurfaceDataCard` appends both physics materials; `EntityPose` appends `PosePreviewMesh`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:74] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:157] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MonoDisc.cs:29] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:43] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/EntityPose.cs:45]
- The **main** asset is not in `PackedAssets`; `Crate.Pack` writes it separately as `mainAsset` (GUID). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:103]
- `ImportPackedAssets(Dictionary<string,PackedAsset>)` replaces the list with dictionary values; subclasses add typed fields by key. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:142]

### Pallet and manifests

- `Pallet.PALLET_JSON_FILENAME == "pallet.json"`; editor context menus include "Save Json to File", "Sort Contents", "Fix Names". [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:155] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:363] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:373] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:395]
- `Pallet.Pack` writes barcode/title/description/unlockable/redacted/author/version/sdkVersion/internal, crate+datacard **references**, tags, changelogs. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:182]
- `Pallet.Unpack` recreates crates/datacards through the serializer (`Crate.CreateCrate(type, null, "", new MarrowAsset(), false)` / `DataCard.CreateDataCard(type, null, "", false)`), then assigns `Pallet = this`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:227]
- `PalletDependencies` is a `List<PalletReference>`; editor-only dependency loading skips references whose ID contains `SLZ.BONELAB`, and resolves the rest from manifests found under `MarrowSDK.RuntimeModsPath`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:174] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1178]
- `PalletManifest` (sealed) stores `PalletBarcode`, `PalletPath`, `CatalogPath`, `Version`, `InstalledDate`, `UpdatedDate`, `ModListing`, `Pallet`, `Catalog`, `ManifestPath`, `Active`. Extension is `.manifest`; default path is `{RuntimeModsPath}/{barcode}.manifest`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:13] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:70] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:83]
- `RuntimePallet` is just `Pallet` + catalog fields; the warehouse manifest holds the `IResourceLocator` separately. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/RuntimePallet.cs:9]
- Shipping and install/update lifecycle (Forklift repositories, `repositories.txt`, manifest regeneration) is owned by [38-mod-distribution-and-repositories.md](38-mod-distribution-and-repositories.md) §4–§7; this section is the field/format model.

## Reference types and serialized resolution

All references derive from `ScannableReference`, which stores a serialized `Barcode _barcode` (initialized to the empty barcode). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/ScannableReference.cs:11]

| Reference | Target type | Lookup call |
|---|---|---|
| `ScannableReference` | `Scannable` | `TryGetScannable(out Scannable)` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/ScannableReference.cs:57] |
| `ScannableReference<T>` | `T : Scannable` | `TryGetScannable(out T)` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/ScannableReference.cs:111] |
| `CrateReference` | `Crate` | `TryGetCrate(out Crate)` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateReference.cs:53] |
| `CrateReferenceT<T>` / `GenericCrateReference` | `T : Crate` | `TryGetCrate(out T)` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateReference.cs:95] |
| `SpawnableCrateReference` | `SpawnableCrate` | via `CrateReferenceT<T>` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateReference.cs:141] |
| `GameObjectCrateReference`, `AvatarCrateReference`, `LevelCrateReference`, `VFXCrateReference` | respective crate | via `CrateReferenceT<T>` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateReference.cs:125] |
| `DataCardReference` / `DataCardReference<T>` | `DataCard` / `T` | `TryGetDataCard` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCardReference.cs:34] |
| `BoneTagReference`, `MonoDiscReference` | `BoneTag`, `MonoDisc` | inherits `DataCardReference<T>` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCardReference.cs:90] |
| `PalletReference` | `Pallet` | `TryGetPallet` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletReference.cs:34] |

Resolution facts:

- Every reference `TryGet*` first checks the static `AssetWarehouse.ready`; if false it returns `false` with a `null` out value. There is no queueing. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateReference.cs:56]
- Reference identity is barcode identity (`Barcode.Equals` compares `ID`, or short code when enabled). Renaming a pallet/crate invalidates every serialized reference to it. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:199]
- Unity serializes the nested `Barcode._id` string, not a scene object pointer, so references survive asset moves but not barcode regeneration. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:15] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/ScannableReference.cs:14]
- `MarrowAsset`, by contrast, stores a GUID/Addressables address — moving the asset is safe, deleting it breaks loads. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:24]

## AssetWarehouse lifecycle

- `public class AssetWarehouse` with `public static AssetWarehouse Instance`, `public static bool ready`, `Initializing`, `InitialLoaded`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:30] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:33]
- `public AssetWarehouse(bool autoInit = true)` calls `InitAsync().Forget()` when `autoInit`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:210]
- `public async UniTask InitAsync()` is guarded by a private `initialized` flag; on success it sets `Instance = this`, loads initial pallets, sets `ready = true`, drains `_onReady`, then `initialized = true`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:137]
- `public static void OnReady(Action callbackWhenReady)` invokes immediately if `ready`, otherwise appends to a static delegate list. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:126]
- Editor bootstrap: `[InitializeOnLoadMethod] EditorInitialize` installs a player-loop helper, calls `WarehousePathResolver.Setup()`, and creates `new AssetWarehouse(false)` then `InitAsyncLoadOnProjectOpen()` **only when not entering play mode**. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:257]
- `WarehousePathResolver.Setup()` assigns `Addressables.InternalIdTransformFunc = ResolvePath`; it rewrites `RuntimeModsPath`-prefixed and `PALLET_BARCODE:` internal IDs to the owning pallet's catalog directory. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:19] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:79]
- `Clear()` unloads all pallets, clears every registry and static events, resets `ready`/`initialized`, and resets metrics. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:220]

### Signatures — 15 most-used APIs

| # | Signature (exact) | Source | Behavior |
|---|---|---|---|
| 1 | `public static void OnReady(Action callbackWhenReady)` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:126 | Immediate if ready; else deferred until init drains. |
| 2 | `public async UniTask InitAsync()` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:137 | Runs only while `initialized == false`; sets `ready` at the end. |
| 3 | `public bool TryGetScannable<T>(Barcode barcode, out T scannableT) where T : Scannable` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:402 | Generic lookup behind all crate/card/pallet getters; falls back to dead `_oldBarcodeInventoryRegistry`. Non-generic overload at :390. |
| 4 | `public bool TryGetCrate<T>(Barcode barcode, out T crateT) where T : Crate` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:352 | Thin wrapper over #3. |
| 5 | `public bool TryGetPallet(Barcode barcode, out Pallet pallet)` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:328 | Thin wrapper over #3. |
| 6 | `public bool TryGetDataCard(Barcode barcode, out DataCard dataCard)` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:365 | Thin wrapper over #3. |
| 7 | `public bool HasScannable<T>(Barcode barcode) where T : Scannable` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:424 | `TryGetScannable<T>(...)` with discard. |
| 8 | `public List<Crate> GetCrates()` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:974 | Allocates a new list each call. |
| 9 | `public List<T> GetCrates<T>(ICrateFilter<T> crateFilter = null) where T : Crate` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1055 | **Keeps** items where `Filter` returns true. |
| 10 | `public List<Pallet> GetPallets()` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:946 | Returns `palletManifest.Pallet` for each cached manifest. |
| 11 | `public List<DataCard> GetDataCards()` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1006 | Allocates a new list each call. |
| 12 | `public bool UnloadCrateAsset(Crate crate, bool forcedUnload = false)` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:473 | Always force-unloads packed assets; only `MainAsset` honors `forcedUnload`. |
| 13 | `public void UnloadPallet(Pallet pallet)` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:854 | Unloads contents, registries, manifest, Addressables locator. |
| 14 | `public new async UniTask<T> LoadAssetAsync()` (`CrateT<T>`) | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:161 | Wraps `MainAsset.LoadAssetAsync<T>()`; logs and rethrows on failure. |
| 15 | `public async UniTask<TObject> LoadAssetAsync<TObject>(CancellationToken cancellationToken = default) where TObject : Object` | Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:118 | Addressables load, handle-cached. |

Related `Has*` helpers (all forward to `TryGetScannable`): `HasScannable<T>` :424, `HasScannable` :430, `HasCrate<T>` :435, `HasCrate` :441, `HasDataCard<T>` :446, `HasDataCard` :452, `HasPallet` :457 — all in `Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:435] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:457]

### Enumeration and filtering

- `GetPallets(ref List<Pallet>)` and `GetCrates(in List<Crate>)` / `GetDataCards(in List<DataCard>)` overloads clear and refill caller-provided lists without allocating a new list. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:957] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:988] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1020]
- `FilterCrates<T>(ref List<T>, ICrateFilter<T>)` has **inverted** semantics relative to `GetCrates<T>`: it calls `RemoveAt(i)` when `crateFilter.Filter(...)` is **true**. `AssetWarehouseExtensions.Filter<T>` forwards to it. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1041] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1630]
- `HideLevelCrateFilter.Filter` returns `!crate.Redacted`, i.e. it is an "is visible" predicate, so `GetCrates(new HideLevelCrateFilter())` returns visible levels while `FilterCrates` with the same predicate deletes them. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1033]
- `ICrateFilter<in T>` is contravariant and only declares `bool Filter(T crate)`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateFilter.cs:7]
- `AllTags` is accumulated from every added crate's `Tags`, sorted on insertion. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:923]

### Unload semantics

- `UnloadCrate(crate)`: unloads assets (forced), removes inventory + crate registry entries, decrements metrics, removes editor lookup entries, destroys runtime-created ScriptableObjects. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:642]
- `UnloadCrateAsset(crate, forcedUnload)` calls `UnloadAsset(true)` on every packed asset and every sub-asset, then `crate.MainAsset.UnloadAsset(forcedUnload)`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:473]
- `MarrowAsset.UnloadAsset(false)` is a **no-op** (the refcount branch compiles out); only `forced: true` releases the Addressables handle. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:180]
- `UnloadPallet(pallet)` unloads every crate and datacard, removes the pallet from both registries, decrements metrics, removes the manifest and (if loaded) `Addressables.RemoveResourceLocator`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:854]
- `UnloadAllPallets()` iterates `GetPallets()` and calls `UnloadPallet` on each non-null entry. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:884]
- `ReloadPallet(barcode)` unloads then reloads from the pallet's folder path; 1.2.0 derives that path from `Path.GetDirectoryName(CatalogPath)`, 1.2.1 uses `PalletPath`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:836] [local: packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:841]

### Editor vs runtime

| Concern | Editor (`UNITY_EDITOR`) | Player build |
|---|---|---|
| Initial discovery | `AssetDatabase.FindAssets("t:Pallet")`, filtered to SDK package, `Packages/`, or `_MarrowAssets/_Pallets`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1113] | `LoadInitialPalletsAsync` has an **empty `#else`**; only `InitialLoaded = true`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:288] |
| Pallet loading | `LoadEditorPallet` (unpack from asset / manifest), plus built-game loading from `SDKProjectPreferences.MarrowGameInstallPaths`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:727] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1195] | `LoadPalletFromFolderAsync` / `LoadGamePallets` / `LoadPalletAsync`; game assembly adds `LoadPalletsFromModsFolderAsync` and `LoadInternalGamePallets`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1261] [game: Il2CppSLZ.Marrow.dll] |
| Addressables | Optional init if `Assets/AddressableAssetsData` exists; deletes stale `settings.json` first. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:166] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:170] | Catalogs loaded per pallet with `Addressables.LoadContentCatalogAsync`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1395] |
| DataCards | `LoadPalletDataCards` instantiates bundled datacards while playing (`Object.Instantiate`) so edits do not mutate assets. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1551] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1570] | The whole method body is inside `#if UNITY_EDITOR`, so it is a no-op in builds; runtime DataCard loading is game-owned `[INFERENCE]`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1554] |
| Registries | Extra `EditorObjectCrateLookup`, `EditorObjectGuidCrateLookup`, `WorkingPallets`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:92] | Not present. |

Runtime pallet loading requires a catalog file next to the pallet JSON: `catalog_{pallet.Barcode.ID}.json` (or `catalog_{customCatalog}.json`); if `File.Exists(catalogPath)` is false, `LoadPalletAsync` logs `Cannot load catalog` and returns false. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1348] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1353] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1426]

## Spawning path: CrateSpawner, CrateQuery, SpawnableCrate

- `CrateSpawner` fields: `SpawnableCrateReference spawnableCrateReference`, `CrateQuery crateQuery`, `bool useQuery`, `bool manualMode`, `OnSpawnEvent onSpawnEvent` (`UltEvent<CrateSpawner, GameObject>`). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:24] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:26] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:28] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:153]
- Editor workflow: drag a Spawnable crate from the Asset Warehouse into the scene (creates a `CrateSpawner`), or `GameObject → MarrowSDK → Crate Spawner`; a spawner belongs under the Zone that activates it. [wiki: Spawnables.md]
- Zone-triggered vs manual: by default the spawner activates when its associated Zone is triggered; with `manualMode` it does **not**, and something must call `SpawnSpawnable()` (Zone Event, button, UltEvent). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:29] [wiki: Spawnables.md]
- `GetCrateReference()` returns `null` unless `AssetWarehouse.ready`; with `useQuery` it returns `new SpawnableCrateReference(crateQuery.Barcode)`, otherwise the serialized reference. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:44]
- `CrateQuery` is a `CrateReference` with `tagFilter` / `titleFilter`; `RunQuery()` picks a **random** matching crate when multiple match. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateQuery.cs:42]
- `CrateQuery`'s `Barcode` **override is editor-only** (`#if UNITY_EDITOR`); the query result is stored in a private `tempBarcode`, not the serialized base `_barcode`. In a player build the reference therefore reads the serialized base barcode. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateQuery.cs:19] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateQuery.cs:63] `[INFERENCE]` Prefer a direct `SpawnableCrateReference` for runtime spawners unless you verify query behavior in-game.
- `SpawnableCrate` has no members of its own; all spawning policy lives outside the SDK. `CrateSpawner.SpawnSpawnable()`/`SetSpawnable()` are hollow. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SpawnableCrate.cs:7] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64]
- The game assembly's `CrateSpawner` additionally exposes `SpawnPolicyData policyData`, `Func<bool> shouldSpawn`, `UniTask<Poolee> SpawnSpawnableAsync(bool isHidden = false)`, and a `CrateSpawnerGrid` class; the SDK type exposes none of these. [game: Il2CppSLZ.Marrow.dll]
- The SDK inspector hides a `policyData` property when the serialized field is absent, which is exactly the SDK case. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateSpawnerEditor.cs:154]
- `LevelCrate.MultiScene` enables streaming; spawners in additive chunks are activated/deactivated with the chunk, while spawners in the persistent root stay alive and their spawns are frozen instead of despawned. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:45] [wiki: SceneChunks.md]

## Authoring workflow

| Step | UI | Code / data | Reference |
|---|---|---|---|
| 1. Create pallet | Asset Warehouse → `Create Pallet+`, fill title+author | `Pallet.CreatePallet(title, author, generateBarcode: true)` | [wiki: PalletsAndCrates.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:323] |
| 2. Add assets | Save pallet asset; place crates/cards beside it | `Crate.CreateCrate(type, pallet, title, marrowAsset)`; `DataCard.CreateDataCard(type, pallet, title)` | [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:126] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCard.cs:122] |
| 3. Crates | Pallet inspector buttons `Create Level Crate` / `Create Crate` (window enum: `SPAWNABLE_CRATE`, `LEVEL_CRATE`, `AVATAR_CRATE`, `VFX_CRATE`); avatars need a humanoid rig and prefab setup per the avatar guide | Creates ScriptableObject, saves asset, adds to `pallet.Crates`, refreshes warehouse | [wiki: Avatars.md] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CreateCrateEditorWindow.cs:15] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CreateCrateEditorWindow.cs:111] |
| 4. Barcodes | Crate inspector context menu `Generate Barcode`, or pallet regeneration | `GenerateBarcode(force)`; pallet regeneration force-rewrites all crate barcodes | [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:274] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:156] |
| 5. DataCards | Pallet inspector card buttons; `BoneTags`/`MonoDiscs`/`Fixtures`/`SurfaceDataCards` docs | `DataCard.CreateDataCard<T>`; `BoneTag.IsBundledDataCard() == false` | [wiki: BoneTags.md] [wiki: MonoDiscs.md] [wiki: Fixtures.md] [wiki: SurfaceDataCards.md] |
| 6. Levels / chunks | `LevelCrate` inspector: Main Scene, Multi Scene toggle, persistent/chunk/editor scene lists | `MainScene`, `MultiScene`, `PersistentScenes`, `ChunkScenes`, `EditorScenes` | [wiki: Levels.md] [wiki: SceneChunks.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:38] |
| 7. Validate | Packing aborts when `PackIntoJson` gets an invalid pallet | `PalletPacker.ValidatePallet(pallet)` logs warnings for null/empty title, author, or barcode | [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:13] |
| 8. Pack | Pallet inspector `Pack Pallet` → `Pack for PC` / `Pack for Quest`; output folder `[Author].[PalletName]` | `PalletPacker.PackIntoJson` / `PackAndSaveToJson`; manifests via `PackManifestIntoJson` | [wiki: BuildPallet.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:65] |
| 9. Install/share | Copy folder to BONELAB `Mods`; zip the whole folder for mod.io | Runtime mods root is `Application.persistentDataPath/Mods` | [wiki: BuildPallet.md] [wiki: SharingPackedContent.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:78] |

Ordering constraints:

- Generate the **pallet** barcode before creating crates/datacards, because their barcodes embed `Pallet.Barcode.ID`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:156] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:85]
- Save the pallet asset before `FixNames`/`SortCrates`, since those use `AssetDatabase.GetAssetPath`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:395]
- `Crate.CreateCrate` only accepts the exact types `SpawnableCrate`, `LevelCrate`, `AvatarCrate`, `VFXCrate`; any other type (including `GameObjectCrate` or a custom subclass) returns `null`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:129]
- `DataCard.CreateDataCard` accepts any subclass of `DataCard`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCard.cs:122]
- `Pallet.Crates` is a plain serialized list; adding to it does **not** assign `Pallet` on the crate. `Crate.CreateCrate` sets it, but hand-built/deserialized crates need `crate.Pallet = pallet` (warehouse `AddPallet` also fills nulls). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:80] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:746]

## Known issue: “Custom Spawnables unsupported” (1.2.0; docs unchanged on main)

Evidence, in order of strength:

1. Official docs state verbatim: “Creating Custom Spawnables is not currently supported.” [wiki: Spawnables.md] [docs: Docs/Spawnables.md]
2. The 1.2.0, 1.1.0 and 0.6.0 changelog sections all list `Custom Spawnables unsupported`; 1.2.1's changelog does not repeat a Known Issues section, but the docs page above is unchanged. [src: CHANGELOG.md:26] [src: CHANGELOG.md:51] [src: CHANGELOG.md:98]
3. The SDK contains **no spawn policy type at all**. `SpawnPolicyData` and `SLZ.Marrow.Data.Spawnable` exist only in the game assembly; `SpawnableCrate` in the SDK is an empty subclass. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SpawnableCrate.cs:7] [game: Il2CppSLZ.Marrow.dll]
4. The SDK's `CrateSpawner` has no `policyData` field (the inspector explicitly hides that slot when absent), while the game's `CrateSpawner` does have `SpawnPolicyData policyData` and implements `SpawnSpawnableAsync`. [game: Il2CppSLZ.Marrow.dll] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateSpawnerEditor.cs:154]
5. `CrateSpawner.SpawnSpawnable()` and `SetSpawnable()` are hollow and throw; nothing in the SDK can actually spawn a crate. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64]

Precise reading:

| Doable with base SDK | Not doable / unsupported |
|---|---|
| Create a `SpawnableCrate` asset in a pallet (the editor exposes the type and `CreateCrate` accepts it). [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CreateCrateEditorWindow.cs:15] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:129] | Make that new prefab behave as a first-class BONELAB spawnable (Utility Gun, spawn policy, pooling) through the SDK alone. |
| Reference and spawn **existing** spawnables (BONELAB Content pallet or already-installed mods) from a `CrateSpawner` in a custom level. [wiki: Spawnables.md] | Rely on `SpawnSpawnable()` in editor/play mode — it throws. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64] |
| Package a crate whose `MainAsset` is a prefab; the pallet JSON records its GUID and the Addressables build is responsible for bundling it. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:103] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:65] | Author `SpawnPolicyData`, `shouldSpawn`, or the game's `SpawnSpawnableAsync` path from SDK code — those types/members are not in the SDK. [game: Il2CppSLZ.Marrow.dll] |

Do not overclaim: `Docs/BuildPallet.md` says a packed mod containing “a `Spawnable` custom item” will show up in the Utility Gun menus, and community spawnable guides exist. That indicates the game *may* consume a packed custom spawnable, but official support status in 1.2.0 is explicitly “unsupported”, and no SDK-side spawn implementation or policy authoring exists. Treat working custom spawnables as game-version-dependent and `[UNVERIFIED]` for 1.744.58126. [docs: Docs/BuildPallet.md]

## Recipes

All three are **not compile-tested** (no Unity run in this environment); every member used is verified against 1.2.0 source cited above.

### 1. Lookup by barcode, startup-safe

```csharp
using SLZ.Marrow.Warehouse;
using UnityEngine;

public static class MarrowLookup
{
    public static void LogCrate(string barcodeId)
    {
        AssetWarehouse.OnReady(() =>
        {
            var barcode = new Barcode(barcodeId);
            if (!Barcode.IsValid(barcode))
            {
                Debug.LogWarning($"Invalid barcode: {barcodeId}");
                return;
            }

            if (AssetWarehouse.Instance.TryGetCrate<SpawnableCrate>(barcode, out var crate))
                Debug.Log($"{crate.Title} / pallet {crate.Pallet?.Title}");
            else
                Debug.LogWarning($"No SpawnableCrate for {barcodeId}");
        });
    }
}
```

`OnReady` fires immediately when the warehouse is already up, so this is safe from `Awake`, `Start`, or an editor script. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:126] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:352]

### 2. Load a spawnable's prefab and instantiate it

```csharp
using Cysharp.Threading.Tasks;
using SLZ.Marrow.Warehouse;
using UnityEngine;

public static class MarrowLoad
{
    // Returns null instead of throwing when the crate/asset is missing.
    public static async UniTask<GameObject> LoadPrefab(Barcode barcode)
    {
        if (!AssetWarehouse.ready ||
            !AssetWarehouse.Instance.TryGetCrate<SpawnableCrate>(barcode, out var crate))
            return null;

        // CrateT<GameObject>.LoadAssetAsync() -> UniTask<GameObject>
        var prefab = await crate.LoadAssetAsync();
        return prefab;
    }

    public static async UniTask<GameObject> LoadAndInstantiate(Barcode barcode, Vector3 pos, Quaternion rot)
    {
        var prefab = await LoadPrefab(barcode);
        return prefab == null ? null : Object.Instantiate(prefab, pos, rot);
    }
}
```

`LoadAssetAsync` uses Addressables and caches the handle; `Object.Instantiate` here bypasses the game's `Poolee`/spawn-policy pipeline, so use it for previews/tools, not as a substitute for a `CrateSpawner`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:118] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:161]

### 3. Editor: create a pallet + crate and validate/pack

```csharp
#if UNITY_EDITOR
using SLZ.Marrow.Warehouse;
using UnityEditor;
using UnityEngine;

public static class MarrowAuthoring
{
    public static void CreateSpawnableCrate(Pallet pallet, string title, string prefabPath, string folder)
    {
        var guid = AssetDatabase.AssetPathToGUID(prefabPath);
        var crate = Crate.CreateCrate(typeof(SpawnableCrate), pallet, title, new MarrowAsset(guid));
        if (crate == null) { Debug.LogError("Unsupported crate type"); return; }

        AssetDatabase.CreateAsset(crate, $"{folder}/{crate.GetAssetFilename()}");
        pallet.Crates.Add(crate);
        crate.GenerateBarcode(true);        // ensure it embeds the pallet barcode
        EditorUtility.SetDirty(pallet);
        AssetDatabase.SaveAssets();
    }

    public static bool ValidateAndPack(Pallet pallet, string jsonPath)
    {
        if (!PalletPacker.ValidatePallet(pallet)) return false;
        PalletPacker.PackAndSaveToJson(pallet, jsonPath);
        return true;
    }
}
#endif
```

`ValidatePallet` checks null pallet, null barcode, empty title, empty author, and barcode validity; note it dereferences `pallet.Barcode` right after the null check, so it will `NullReferenceException` if you pass `null`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:13] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:22]

## Gotchas

- `GetPallets()` returns `palletManifest.Pallet`, which is only non-null after `LoadAndUpdatePalletManifest` has run for that pallet; a manifest deserialized without a bound pallet contributes a `null` entry. `GetPalletManifests()` is the safer list when you only need metadata. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:946] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1541]
- `_oldBarcodeInventoryRegistry` is declared, cleared, and read by `TryGetScannable<T>`, but **nothing ever adds to it** in 1.2.0 — the fallback is dead code. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:47] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:412]
- `FilterCrates<T>` removes items for which the filter returns **true**, opposite of `GetCrates<T>(filter)`. Use `GetCrates<T>` for inclusion filtering. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1041] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1055]
- `Crate.CreateCrate` silently returns `null` for any type other than the four built-ins; it does not throw or log. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:129]
- `Pallet.GenerateBarcodeInternal` force-regenerates every crate barcode; calling "Generate Barcode" on a finished pallet can invalidate saved `CrateReference`s in scenes/prefabs. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:156]
- `Barcode.EMPTY` is `"null.empty.barcode"`, not an empty string; `new Barcode("")` is invalid but `Barcode.EmptyBarcode()` compares equal to every other empty barcode. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:45] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:120]
- `Scannable._barcode` has no field initializer, so a freshly `ScriptableObject.CreateInstance`'d crate/card has a **null** `Barcode` until `GenerateBarcode()` runs; `AssetWarehouse.AddScannable` rejects it with `Cannot add item ... invalid barcode`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:50] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:809]
- `Scannable.GeneratePackedAssets(bool)` is an empty virtual method in the base; `DataCard`/`GameObjectCrate` override it, but a bare custom `Scannable` subclass gets a no-op. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:269]
- `MarrowAsset.LoadTask` is hollow (`default`), and `MarrowAsset.UnloadAsset(false)` never releases. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:58] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:180]
- `CrateSpawner` requires `AssetWarehouse.ready`; `GetCrateReference()` returns `null` before init, which also makes the editor gizmo/name updater skip. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:44]
- `ScannableReference` resolution performs a static `ready` check on every access; caching the resolved crate during scene load before `OnReady` will cache `null`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/ScannableReference.cs:43]
- 1.2.0 `ReloadPallet` derives the folder from the **catalog** path; 1.2.1 uses `PalletPath`. If reloads fail in 1.2.0, upgrade or pass the folder yourself. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:836] [local: packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:841]
- 1.2.0's catalog-path replacement naively replaces `pallet.json` anywhere in the path; 1.2.1 restricts it to a file literally named `pallet.json`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1348] [local: packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1347]
- `LevelCrate`'s `CURSED_SCENE_GUID` validation only exists in the editor; the constant differs between 1.2.0 and 1.2.1. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:65] [local: packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:63]

## Verification notes

- `ls` + `wc -l` on `Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse` confirmed 33 `.cs` files and their sizes; `Scannable.cs`, `Barcode.cs`, `Crate.cs`, `DataCard.cs`, `Pallet.cs`, `MarrowAsset.cs` and `AssetWarehouse.cs` (1637 lines, read via overlapping 200–400-line ranges plus targeted `sed`), `PalletManifest.cs`, `PalletPacker.cs`, `PackedAsset.cs`, `RuntimePallet.cs`, `CrateSpawner.cs`, `CrateQuery.cs`, `CrateReference.cs`, `ScannableReference.cs`, `DataCardReference.cs`, `PalletReference.cs`, `GameObjectCrate.cs`, `LevelCrate.cs`, `AvatarCrate.cs`, `SpawnableCrate.cs`, `VFXCrate.cs`, `BoneTag.cs`, `MonoDisc.cs`, `SurfaceDataCard.cs`, `Fixture.cs`, `EntityPose.cs`, `CrateFilter.cs`, `TagList.cs`, `TagQuery.cs`, `MarrowQuery.cs`, `WarehousePathResolver.cs`, `AssetWarehouseMetrics.cs` were read.
- `grep -n` for every cited symbol produced the line numbers in this document; no signature was written from memory.
- `diff -rq` between 1.2.0 and 1.2.1 Warehouse directories reported only `AssetWarehouse.cs` and `LevelCrate.cs`; `diff -u` showed exactly the path fixes and the cursed-GUID constant. `grep SDK_VERSION` confirmed `1.2.1` in the downloaded package.
- `grep -rn "MARROW_ASSET_REFCOUNT"` found only `#if` directives, never a definition — hence the unload no-op claim.
- `grep -rn "_oldBarcodeInventoryRegistry"` found declaration, `Clear()`, and one read, but no write — hence the dead-fallback claim.
- `curl https://registry.stresslevelzero.com/com.stresslevelzero.marrow.sdk` returned 1.2.1 as the current package version (2026-12-10).
- `ilspycmd -l c Il2CppSLZ.Marrow.dll` and `-t` on `CrateSpawner`, `CrateQuery`, `SpawnableCrate`, `GameObjectCrate`, and `SLZ.Marrow.Data.Spawnable` confirmed the game-only `policyData`/`SpawnSpawnableAsync`/`Poolee` surface and the absence of a `Barcode` override on the runtime `CrateQuery`.
- `grep -rn "SpawnPolicyData"` over the whole SDK returned no hits, supporting the “no spawn policy in base SDK” statement.
- Wiki pages `PalletsAndCrates.md`, `Spawnables.md`, `Levels.md`, `BuildPallet.md`, `SharingPackedContent.md`, `SceneChunks.md`, `MonoDiscs.md`, `BoneTags.md`, `SurfaceDataCards.md`, `Fixtures.md`, `Avatars.md` were read from the local wiki clone.

## Open questions

- Does BONELAB 1.744.58126 actually spawn a **new** custom `SpawnableCrate` prefab loaded from a packed mod? The game-side spawn code is native (IL2CPP bodies are interop stubs), docs contradict the changelog, and the answer likely depends on the prefab having the game's expected `Poolee`/policy wiring. Marked `[UNVERIFIED]`.
- `CrateQuery` at runtime: whether the game's `CrateSpawner` reads `tempBarcode` via its own implementation or also ends up with the empty base barcode could not be established from the stripped IL2CPP bodies.
