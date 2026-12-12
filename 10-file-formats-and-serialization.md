---
title: File formats, pallet JSON, catalogs, bundles, and serialization
applies_to: Marrow SDK 1.2.0 / SDK 1.2.1 / BONELAB 1.744.58126
confidence: high
last_verified: 2026-12-10
---

# File formats and serialization

## TL;DR

- Everything Marrow saves — pallet JSON, `.manifest`, mod-repository JSON — is the same `SLZ.Serialize` **v2 object-store envelope**: `version: 2`, `root {ref,type}`, flat `objects {"<n>": {...}}`, optional `types`.
- A reference is always `{"ref": "<object id>", "type": "<type alias>"}`. The root is just reference id `"1"`. Objects are numbered `"1".."N"` in pack order: pallet first, then crates, then data cards.
- Type aliases are fixed schema strings from `ObjectStoreMarrowExtensions.WithMarrowDefaults`: `pallet#0`, `crate-spawnable#0`, `crate-avatar#0`, `crate-level#0`, `crate-vfx#0`, `datacard-bonetag#0`, `datacard-monodisc#0`, `pallet-manifest#0`, `mod-repo#0`, etc. The `#0` is part of the alias (a schema version suffix), **not** an object index.
- Classes missing from that alias table (`SurfaceDataCard`, `EntityPose`, `Fixture`) are serialized with **numeric type ids** (`"1"`, `"2"`, `"3"`) plus a top-level `types` map carrying `fullname`. This is why 7 real objects have `isa.type == "1"`, not because the file is malformed.
- A real mod folder is `Mods/<Author>.<Pallet>/` containing `<Barcode>.pallet.json`, `catalog_<Barcode>.json`, `catalog_<Barcode>.hash`, `<Barcode>_monoscripts.bundle`, optional `<Barcode>_unitybuiltinshaders.bundle`, and Addressables group folders such as `<pallet>_spawnables_assets_spawnable/`.
- `.manifest` files live at the **root of `Mods/`**, named `<palletBarcode>.manifest`, not inside the mod folder. The game writes them on first load; the SDK packer does not.
- Catalogs are standard Unity Addressables 1.21 ContentCatalog JSON. `m_LocatorId` is always `AddressablesMainContentCatalog`; bundle internal IDs are rewritten as `PALLET_BARCODE:<barcode>:\<relative bundle path>` and resolved at runtime by `WarehousePathResolver`.
- `catalog_*.hash` is a 32-hex catalog content hash written by Addressables (`HashingMethods.Calculate(catalog bytes)`), **not** `m_BuildResultHash` and not the MD5 of the JSON file.
- Bundles are UnityFS bundles. One crate normally produces two bundles (preview mesh + spawnable), plus shared `_monoscripts` and sometimes `_unitybuiltinshaders`; levels produce a scene bundle and optional per-chunk scene bundles.
- Runtime order is: discover `*.pallet.json` → `PalletPacker.UnpackJson` → `LoadPalletAsync` → `Addressables.LoadContentCatalogAsync(catalog)` → `LoadAndUpdatePalletManifest` → `AddPallet` (crate/data-card registries) → later `MarrowAsset.LoadAssetAsync` resolves the GUID through Addressables and loads the bundle.
- Never bulk-parse every bundle: the sampled install is **19 GB**, **6,721 `.bundle` files**, largest single bundle 701 MB. Sample files; JSON catalogs alone total 11.4 MB.

## 1. On-disk layout

Observed install (read-only sample): `C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`.

| Item | Count |
|---|---:|
| Directories under `Mods/` | 88 |
| `*.manifest` at `Mods/` root | 92 |
| `*/<barcode>.pallet.json` | 83 |
| `*/catalog_*.json` | 88 |
| `*/catalog_*.hash` | 88 |
| `*.bundle` anywhere | 6,721 |
| Total size | ~19 GB |
| Pallets where `root.type == "pallet#0"` | 83 / 83 |
| Manifests with `version == 2` | 92 / 92 |

Real tree of a small avatar pallet (`Anime.Generic`), verbatim `find` result:

```
Anime.Generic/
  Anime.Generic.pallet.json
  Anime.Generic_monoscripts.bundle
  catalog_Anime.Generic.hash
  catalog_Anime.Generic.json
  generic_avatars_assets_avatar/
    001.bundle
    002.bundle
    011.bundle
    022.bundle
  generic_avatars_assets_previewmesh/
    001.bundle
    002.bundle
    011.bundle
    022.bundle
```

Real mods use `<barcode>.pallet.json`; the loader also accepts a bare `pallet.json` because `LoadPalletAsync` builds the catalog path with replacements for both forms [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1347-1349].

A larger spawnable pallet (`BaBaCorp.BaBasToybox`):

```
BaBaCorp.BaBasToybox/
  BaBaCorp.BaBasToybox.pallet.json       (137 crates, 14 data cards)
  BaBaCorp.BaBasToybox_monoscripts.bundle
  catalog_BaBaCorp.BaBasToybox.hash      (32 ASCII hex chars)
  catalog_BaBaCorp.BaBasToybox.json      (549 m_InternalIds)
  babastoybox_spawnables_assets_previewmesh/   152 *.bundle (catalog lists 137)
  babastoybox_spawnables_assets_spawnable/     152 *.bundle (catalog lists 137)
```

A multi-scene level pallet adds a nested chunks folder keyed by level title:

```
HisDarkestFear.DarksAbstractionEmporium/
  darksabstractionemporium_levels_scenes_level/abstractionemporium.bundle
  darksabstractionemporium_levels_scenes_chunkscenes/abstractionemporium/
    maze1chunk10.bundle
    maze1chunk21.bundle
    megapoolcity4.bundle
    ... 7 chunk bundles total
  darksabstractionemporium_monodiscs_assets_audioclip/*.bundle
  darksabstractionemporium_monodiscs_assets_monodisc/*.bundle
  darksabstractionemporium_spawnables_assets_previewmesh/*.bundle
  darksabstractionemporium_spawnables_assets_spawnable/*.bundle
```

Bundle files can also outnumber catalog entries: `BaBaCorp.BaBasToybox` has 152 preview and 152 spawnable `.bundle` files on disk but only 137 of each in `m_InternalIds`; the 15 extra `buildingbitssoftwood*` bundles are unreferenced and most likely stale from an older pallet build `[INFERENCE]`. The game only loads catalog-listed bundles, so stale files are dead weight, not active content. This is a third inconsistency to expect.

Two kinds of inconsistency exist in real installs and must not be treated as corruption:

- 5 directories use the **legacy schema-v1 layout**: `pallet.json` (not `<barcode>.pallet.json`) with `version: 1`, `o:N`/`t:N` refs, and `sdkVersion` `0.3.4-1649` — `asleeponduty.SleepyTech`, `Greendayle.Cygdale`, `Lolcrab.LolcrabAvatars`, `meat.doko`, `pj.BasedRaiser`. Their root-level `.manifest` is still v2 and its `palletPath` points at that legacy `pallet.json`, so the game can load them; tooling must not assume every pallet is v2. See `17-real-mod-case-studies.md` §4.9 for the parsed example.
- 4 manifests have no matching directory: the game-shipped `SLZ.BONELAB.Content`, `SLZ.BONELAB.Core`, `SLZ.Backlot`, `SLZ.Marrow`. They point at the build machine's original path, e.g. `O:/<OLD_INSTALL>/BONELAB/.../StreamingAssets/aa/StandaloneWindows64/SLZ.Marrow.pallet.json`; their pallets actually load from the game install's `StreamingAssets`, not from `Mods/`. Every one of the 88 mod directories has a matching manifest.

## 2. `SLZ.Serialize` v2 envelope

Assembly: `Plugins/Serialize/SLZ.Serialize.dll` (one public type, `SLZ.Serialize.ObjectStore`). Marrow adds the type table through `SLZ.Marrow.ObjectStoreMarrowExtensions.WithMarrowDefaults()` in `SLZ.Marrow.dll` (source in 1.2.1: `Scripts/SLZ.Marrow/SLZ.Marrow/ObjectStore+Marrow.cs`).

`ObjectStore` constants and API (decompiled `SLZ.Serialize.dll`):

| Member | Meaning |
|---|---|
| `public const int FORMAT_VERSION = 2` | Envelope version written by `TryPack`. |
| `TryPack<TStorable>(root, out JObject json)` | Writes `version:2`, `root`, then `objects`; loops up to 8 passes to flush newly referenced objects. |
| `TryCreateFromReference<TPackable>(token, out packable, factory)` | Reads `type` and `ref`; resolves type id to `System.Type`, calls `factory(type)`, registers object, then `packable.Unpack(store, ref)`. |
| `TryUnpackReference<TPackable>(token, ref packable)` | Reads only `ref`; if the object already exists, returns it; otherwise calls `packable.Unpack`. Does not need `type`. |
| `PackReference<TPackable>(value)` | Emits `{"ref": AddObject(value), "type": RegisterTypeId(value.GetType())}`. |
| `AddObject` | Increments `currentObjectId` from 0; first object is `"1"`. |
| `RegisterTypeId` | Returns a built-in alias if known; otherwise increments `currentTypeId` and returns its decimal string (`"1"`, `"2"`, …). |
| `LoadTypes(JObject types)` | Reads the optional top-level `types` map, resolving `{"type":"1","fullname":"…"}`. |

The exact v2 shape produced by `TryPack`:

```json
{
  "version": 2,
  "root": { "ref": "1", "type": "pallet#0" },
  "objects": {
    "1": { "...": "...", "isa": { "type": "pallet#0" } },
    "2": { "...": "...", "isa": { "type": "crate-level#0" } }
  }
}
```

With custom types, `TryPack` appends a fourth top-level key **after** `objects` (iteration order is insertion order):

```json
"types": {
  "1": { "type": "1", "fullname": "SLZ.Marrow.Warehouse.SurfaceDataCard, SLZ.Marrow, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null" }
}
```

Every packed object gets `isa` appended by `ObjectStore.TryPack`, after the type's own `Pack` has written its fields — so in raw files `isa` is always the last key of an object `[src: Plugins/Serialize/SLZ.Serialize.dll!SLZ.Serialize.ObjectStore.TryPack]`.

### 2.1 Type aliases

`WithMarrowDefaults()` supplies both a `WithTypeRenames` table (old assembly-qualified names → alias) and a `WithBuiltInTypes` table (`System.Type` → alias). Aliases actually defined [src: Scripts/SLZ.Marrow/SLZ.Marrow/ObjectStore+Marrow.cs:11]:

| Alias | CLR type |
|---|---|
| `crate#0` | `SLZ.Marrow.Warehouse.Crate` |
| `crate-gameobject#0` | `GameObjectCrate` |
| `crate-spawnable#0` | `SpawnableCrate` |
| `crate-avatar#0` | `AvatarCrate` |
| `crate-vfx#0` | `VFXCrate` |
| `crate-level#0` | `LevelCrate` |
| `datacard#0` | `DataCard` |
| `datacard-bonetag#0` | `BoneTag` |
| `datacard-monodisc#0` | `MonoDisc` |
| `pallet#0` | `Pallet` |
| `pallet-manifest#0` | `PalletManifest` |
| `mod-listing#0` | `Forklift.Model.ModListing` |
| `mod-repo#0` | `Forklift.Model.ModRepository` |
| `mod-target#0` | `Forklift.Model.ModTarget` |
| `mod-target-downloadable#0` | `DownloadableModTarget` |
| `mod-target-modio#0` | `ModIOModTarget` |

There is **no** alias for `SurfaceDataCard`, `EntityPose`, or `Fixture`, in either SDK 1.2.0 or 1.2.1 (verified by grepping `datacard-surfacedata`, `datacard-entitypose`, `datacard-fixture` in both packages: 0 hits). Those types therefore fall through to `RegisterTypeId`, producing numeric ids plus `types.fullname`. A hand-written `"type": "datacard-fixture#0"` will not resolve; write the numeric id + `types` map, or let the SDK packer produce it.

Alias strings are stable schema identifiers, not CLR names. `#0` is a suffix maintained by the schema; do not reinterpret or renumber it. Renaming is handled only through the `WithTypeRenames` map for old assembly-qualified names.

### 2.2 Why type ids look like `pallet#0` and why some are `"1"`

- `PackReference` calls `RegisterTypeId(value.GetType())`.
- If the type exists in `_builtinTypes`, the fixed alias is emitted (`pallet#0`, `crate-spawnable#0`, …).
- Otherwise `currentTypeId++` starts at 1 and emits `"1"`, `"2"`, … in first-registration order. `TryPack` then writes a `types` object mapping each numeric id to `AssemblyQualifiedName`.
- On load, `PalletPacker.UnpackJson` does `store.LoadTypes(obj["types"] as JObject)` before `pallet.Unpack`, so numeric ids resolve through `types.fullname` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:120].
- Consequence: numeric ids are **per-file**, not global. `"1"` means `SurfaceDataCard` in one pallet and `EntityPose` in another; always read that file's `types` map.

Real evidence, game base pallet `SLZ.Backlot.pallet.json` (from the BONELAB install, not a mod):

```json
"types": {
  "1": { "type": "1", "fullname": "SLZ.Marrow.Warehouse.SurfaceDataCard, SLZ.Marrow, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null" },
  "2": { "type": "2", "fullname": "SLZ.Marrow.Warehouse.EntityPose, SLZ.Marrow, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null" },
  "3": { "type": "3", "fullname": "SLZ.Marrow.Warehouse.Fixture, SLZ.Marrow, Version=0.0.0.0, Culture=neutral, PublicKeyToken=null" }
}
```

and its objects use `"isa": {"type": "1"}`, `"type": "2"`, `"type": "3"` respectively. This is valid, not malformed.

### 2.3 Unpack failure behavior

`PalletPacker.UnpackJson` creates a `Pallet` ScriptableObject, then calls `pallet.Unpack(store, obj["root"]["ref"])` inside `try/catch`; any exception destroys the object and returns `null` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:120-138]. `LoadPalletFromFolderAsync` then logs `AssetWarehouse: Cannot read pallet.json at <path>` and returns `false`. Causes seen in practice: unknown `isa.type` alias, `types` entry whose assembly-qualified type cannot be loaded, missing `root.ref` object, or malformed JSON.

Manifest unpacking is softer: `TryUnpackManifestJsonFromFile` returns `true` merely if the file exists; `UnpackManifestJson` parses and creates via `TryCreateFromReference(... PalletManifest.CreateManifest)` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:140-168]. A corrupt manifest yields a null manifest later, and `CleanupPalletManifests` deletes null/unregistered manifests [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:187-203].

## 3. Pallet JSON schema

Envelope: `version`, `root`, `objects`, optional `types`. Root is always `{"ref":"1","type":"pallet#0"}`. All refs point into `objects`. Field order is exactly the order in the `Pack` methods (Newtonsoft preserves insertion order), and `isa` is last.

### 3.1 `pallet#0` fields

Written by `Pallet.Pack` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:182]; read by `Unpack` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:227].

| Field | JSON type | Notes |
|---|---|---|
| `barcode` | string | `Barcode.ID`; `Author.Title` sanitized. |
| `title` | string | Display title; also assigned to Unity object `name` on unpack. |
| `description` | string | May be `""`. |
| `unlockable` | bool | All 83 sampled pallet roots `false`; 26 child crates are `true`. |
| `redacted` | bool | Hides title/description in UI. All 83 pallet roots are `false`, but 550 scannables are `true` (531 spawnable, 14 monodisc, 2 avatar, 2 level, 1 vfx). |
| `author` | string | Required by `PalletPacker.ValidatePallet`. |
| `version` | string | Free-form; real values include `0.0.0`, `1.0`, `1.5`, `3.0`. |
| `sdkVersion` | string | SDK that packed it, e.g. `1.2.0`. |
| `internal` | bool | Serialized but marked `[Tooltip("NO LONGER USED")]`; always write `false`. |
| `crates` | array of refs | Each `{ref, type}`; type is one of the crate aliases. |
| `dataCards` | array of refs | Each `{ref, type}`. |
| `tags` | string[] | Pallet-level tags; empty in all 83 sampled mod pallets. |
| `changelogs` | array | `{version,title,text}`; only 5 of 83 sampled pallets non-empty. |
| `isa` | object | `{"type":"pallet#0"}`. |

### 3.2 Base `Scannable` fields (all crates and data cards)

Written by `Scannable.Pack` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:157]; read by `Scannable.Unpack` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:167].

| Field | JSON type | Notes |
|---|---|---|
| `barcode` | string | Unique within warehouse. |
| `title` | string | Display title. |
| `description` | string | `""` allowed. |
| `unlockable` | bool | |
| `redacted` | bool | |
| `packedAssets` | array | Each entry `{title, guid}` or `{title, subAssets:[guid,…]}`. Entries with neither a guid nor subAssets are omitted by `PackJsonPackedAssets`. |
| `isa` | object | Concrete type alias or numeric id. |

`packedAssets[].guid` is a Unity asset GUID string, not a path and not an Addressables key. On unpack it becomes a `MarrowAsset` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:228-266].

### 3.3 Crate types

`Crate.Pack` adds `mainAsset` and `tags` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:100]. `GameObjectCrate.Pack` adds `colliderBounds` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:172]. `LevelCrate.Pack` adds `multiscene` and does **not** add `colliderBounds` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:173].

| Field | `crate-spawnable#0` | `crate-avatar#0` | `crate-vfx#0` | `crate-level#0` |
|---|:---:|:---:|:---:|:---:|
| barcode/title/description/unlockable/redacted | yes | yes | yes | yes |
| packedAssets | yes (`PreviewMesh`) | yes (`PreviewMesh`) | yes (`PreviewMesh`) | yes (`PersistentScenes` / `ChunkScenes` when present) |
| mainAsset | yes (prefab GUID) | yes (avatar prefab GUID) | yes (prefab GUID) | yes (scene GUID) |
| tags | yes | yes | yes | yes |
| colliderBounds | yes | yes (often zero) | yes | **no** |
| multiscene | no | no | no | yes (bool) |
| isa | `crate-spawnable#0` | `crate-avatar#0` | `crate-vfx#0` | `crate-level#0` |

Observed type counts across the 83 installed mod pallets:

| `isa.type` | Count | Notes |
|---|---:|---|
| `crate-spawnable#0` | 1,122 | every one has `packedAssets:[{"title":"PreviewMesh"}]`. |
| `crate-avatar#0` | 146 | same shape as spawnable; `colliderBounds` typically all-zero. |
| `crate-level#0` | 55 | 54 `multiscene:false`, 1 `multiscene:true`. Mod levels generally have `packedAssets: []`. |
| `crate-vfx#0` | 1 | `BaBaCorp.MidnightPenthouse.VFX.BallPitParticle`; `redacted:true`. |
| `crate#0` | 0 | base class never appears in sampled files. |
| `crate-gameobject#0` | 0 | never appears. |

Multi-scene level crates (game base only in this sample) carry `packedAssets` entries titled `PersistentScenes` and `ChunkScenes`, each with a `subAssets` array of scene GUIDs. `multiscene:true`; base-game level barcodes are GUID strings, mod level barcodes are human-readable `Author.Pallet.Level.Name`.

### 3.4 Data card types

`DataCard.Pack` adds `dataCardAsset` only when `IsBundledDataCard()` is true and a GUID exists [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCard.cs:94-107].

| Field | `datacard-bonetag#0` | `datacard-monodisc#0` | SurfaceDataCard | EntityPose | Fixture |
|---|:---:|:---:|:---:|:---:|:---:|
| base Scannable fields | yes | yes | yes | yes | yes |
| `dataCardAsset` | **no** (`IsBundledDataCard()==false`) | yes | yes | yes | yes |
| extra packedAssets | none (`packedAssets: []`) | `AudioClip` | `PhysicsMaterial`, `PhysicsMaterialStatic`, `SurfaceData` | `PosePreviewMesh` | usually none |
| extra fields | — | — | none in JSON (`PenetrationResistance`, `megaPascal` are not packed) | `spawnable` (barcode string), `colliderBounds` | none in JSON (`FixtureSpawnable`, `StaticFixturePrefab`, `Decorators` are not packed) |
| `isa.type` seen | `datacard-bonetag#0` | `datacard-monodisc#0` | numeric `"1"` + `types` | numeric `"1"`/`"2"` + `types` | numeric `"3"` + `types` (base game only) |

`SurfaceDataCard.cs`, `EntityPose.cs`, and `Fixture.cs` define inspector fields, but their `Pack` overrides only add what is listed above; the actual SurfaceData/Fixture/Pose assets travel in the bundle and are referenced by `dataCardAsset`/`packedAssets` GUIDs [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:10] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/EntityPose.cs:12] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Fixture.cs:7].

Observed data-card counts in installed mods: `datacard-monodisc#0` 91, `datacard-bonetag#0` 22, numeric `"1"` 7 (5 `SurfaceDataCard`, 2 `EntityPose`). `Fixture` count = 0 in mods. `datacard-fixture#0`, `datacard-surfacedata#0`, `datacard-entitypose#0` **never appear in any sampled file** (mod or base game); those strings are not registered aliases.

Real SurfaceDataCard object (from mod `CyberBlue.LowPolyMiscs`; `types` shown separately):

```json
{
  "barcode": "CyberBlue.LowPolyMiscs.SurfaceDataCard.PolyBlood",
  "title": "Poly Blood",
  "description": "",
  "unlockable": false,
  "redacted": false,
  "packedAssets": [
    { "title": "PhysicsMaterial", "guid": "8a12e88cefba7974bab6ced11de9ef8a" },
    { "title": "PhysicsMaterialStatic", "guid": "1716c501ac5cfff4fa890cb28e023c42" },
    { "title": "SurfaceData", "guid": "6e960a821728807438ceb2094fecf13e" }
  ],
  "dataCardAsset": "a7b6bf882af055a43a3168cf26cbdf12",
  "isa": { "type": "1" }
}
```

Same file's map: `"types": {"1":{"type":"1","fullname":"SLZ.Marrow.Warehouse.SurfaceDataCard, SLZ.Marrow, …"}}`.

Real EntityPose object (mod `triangle.Zpawns`):

```json
{
  "barcode": "triangle.Zpawns.EntityPose.Slider025",
  "title": "Slider 0.25",
  "description": "",
  "unlockable": false,
  "redacted": false,
  "packedAssets": [ { "title": "PosePreviewMesh", "guid": "" } ],
  "dataCardAsset": "c4e01892fac960f42bfc48ea53bb9ff1",
  "spawnable": "SLZ.Backlot.Spawnable.Slider",
  "colliderBounds": {
    "center": { "x": 0.0, "y": 0.0827219, "z": -0.05 },
    "extents": { "x": 0.08506835, "y": 0.07142197, "z": 0.0360128 }
  },
  "isa": { "type": "1" }
}
```

Note the packed asset with `"guid": ""`: `PackJsonPackedAssets` emits the title and then skips the guid property when the asset GUID is empty, but the entry can still be present from an older pack; on unpack, entries without guid/subAssets are ignored.

### 3.5 Minimal pallet shape (abridged)

A v2 pallet with one level crate and no data cards has this shape. Identifiers are
placeholders; do not copy a real mod's metadata into a published file.

```json
{
  "version": 2,
  "root": { "ref": "1", "type": "pallet#0" },
  "objects": {
    "1": {
      "barcode": "<Author>.<Pallet>",
      "title": "<Pallet Title>",
      "description": "",
      "unlockable": false,
      "redacted": false,
      "author": "<Author>",
      "version": "0.0.0",
      "sdkVersion": "1.2.0",
      "internal": false,
      "crates": [ { "ref": "2", "type": "crate-level#0" } ],
      "dataCards": [],
      "tags": [],
      "changelogs": [],
      "isa": { "type": "pallet#0" }
    },
    "2": {
      "barcode": "<Author>.<Pallet>.Level.<LevelTitle>",
      "title": "<Level Title>",
      "description": "",
      "unlockable": false,
      "redacted": false,
      "packedAssets": [],
      "mainAsset": "<scene GUID>",
      "tags": [],
      "multiscene": false,
      "isa": { "type": "crate-level#0" }
    }
  }
}
```
## 4. `.manifest` schema

`PalletManifest` is not a ScriptableObject and not a Unity asset; it is a plain `IPackable` written as v2 JSON. Path is always `Path.Combine(MarrowSDK.RuntimeModsPath, $"{pallet.Barcode}.manifest")`, i.e. the **root** of `Mods/`, never the pallet folder [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:70-86].

`PalletManifest.Pack` fields [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:123-137]:

| Field | JSON type | Meaning |
|---|---|---|
| `palletBarcode` | string | Matches pallet's `barcode`; used as the manifest key/filename. |
| `palletPath` | string | Absolute path to `<barcode>.pallet.json` as loaded. Mixed `/` and `\` on Windows. |
| `catalogPath` | string | Absolute path to `catalog_<name>.json`, normalized to `/`. |
| `version` | string | Copied from pallet `version` at load. Real values include `0.0.0`, `1.0`, `1.5`. |
| `installedDate` | string | Unix epoch **milliseconds**, decimal string. |
| `updateDate` | string | Unix epoch milliseconds; field name is `updateDate`, not `updatedDate`. |
| `modListing` | ref (optional) | Present only when installed through Forklift with a `ModListing`. Absent in all 92 sampled manifests. |
| `active` | bool | All sampled `true`. |
| `isa` | object | `{"type":"pallet-manifest#0"}`. |

Manifest shape (placeholders; the real file contains absolute paths):

```json
{
  "version": 2,
  "root": { "ref": "1", "type": "pallet-manifest#0" },
  "objects": {
    "1": {
      "palletBarcode": "<Author>.<Pallet>",
      "palletPath": "<Mods>/<Author>.<Pallet>/<Author>.<Pallet>.pallet.json",
      "catalogPath": "<Mods>/<Author>.<Pallet>/catalog_<Author>.<Pallet>.json",
      "version": "<pallet version>",
      "installedDate": "<epoch ms>",
      "updateDate": "<epoch ms>",
      "active": true,
      "isa": { "type": "pallet-manifest#0" }
    }
  }
}
```

Observed across all 92 manifests:

- One key set only: `palletBarcode,palletPath,catalogPath,version,installedDate,updateDate,active,isa`.
- All `version:2`, all `active:true`, all `installedDate == updateDate`.
- `installedDate` range `1795805121061`–`1795805126116` = `2026-11-27T18:45:21.061Z`–`2026-11-27T18:45:26.116Z`. All 92 files were regenerated within ~5 seconds (file mtimes 2026-11-28 local), evidence that the game rewrites manifests on load rather than preserving install time forever.
- 88 use mixed separators (`C:/…/BONELAB\Mods\…`); the four `SLZ.*` manifests use all-forward paths to `O:/<OLD_INSTALL>/…` and do not point into this install.
- Filename always equals `<palletBarcode>.manifest` (0 mismatches).

### 4.1 What writes it

Not the packer. The runtime warehouse writes it after a successful catalog load:

1. `LoadPalletFromFolderAsync` reads the pallet JSON.
2. `LoadPalletAsync` computes `catalogPath = palletPath.Replace($"{barcode}.pallet.json", $"catalog_{catalogName}.json")` and loads the catalog.
3. On success, `LoadAndUpdatePalletManifest(pallet, modListing, palletPath, catalogPath, catalogLocator)` fills barcode/path/catalog/version and then calls `PalletPacker.PackManifestIntoJson` + `UpdatePalletManifest` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1437-1539].
4. `SetInstalledDateToNow()` is used only when there is no existing manifest; otherwise `InstalledDate` is preserved from the previous manifest [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1448-1476] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:71-81].
5. `CachePalletManifest` stores it in `palletManifests` keyed by barcode [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1541-1544].

`LoadEditorPallet` also calls `LoadAndUpdatePalletManifest(pallet, null, string.Empty, string.Empty)` before `AddPallet`, so editor initialization can write a skeleton manifest for a project pallet with empty `palletPath`/`catalogPath` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:727-741]. Loading a built mod folder fills the real paths through the same method.

### 4.2 Path separator mix explained

`MarrowSDK.RuntimeModsPath` is `Path.Combine(Application.persistentDataPath, "MODS")`; on Windows `Application.persistentDataPath` returns forward slashes, while `Path.Combine` inserts `\` [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:78-92]. Later `LoadPalletAsync` runs `WarehousePathResolver.EnsureValidPath(ref catalogPath)`, which replaces all `\` with `/` before storing `catalogPath` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:41-47] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1347-1349]. Hence the observed `palletPath` mix and clean `catalogPath`.

Do not "fix" separators by hand: the runtime compares strings (`newJson.Equals(loadedPalletManifestJson, StringComparison.InvariantCulture)`) and will simply rewrite the manifest if it differs.

### 4.3 Manifest cleanup and base-game manifests

- `CleanupPalletManifests` enumerates every `*.manifest` under `RuntimeModsPath` and deletes any whose barcode is not currently in `palletManifests` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:187-203]. A manifest whose pallet failed to load is therefore deleted on the next cleanup.
- The four `SLZ.*` manifests are shipped/leftover with the build machine's absolute paths (`O:/<OLD_INSTALL>/...`). Their dirs do not exist under `Mods/`. They are not evidence of a broken install; base content is loaded from the game's `StreamingAssets/aa/StandaloneWindows64` and has its own `MarrowGame.json` + `catalog_BONELAB.json`.
- Deleting a manifest is safe (the game recreates it on next successful load) but deleting it while the pallet is loaded loses `installedDate`.

## 5. Catalog schema

`catalog_<barcode>.json` is an Addressables `ContentCatalogData` serialization. SDK declares `com.unity.addressables: 1.21.12` [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\package.json]; the local project resolves `1.21.19` [local: Packages/packages-lock.json]. Format observed is compatible with both.

### 5.1 Top-level keys

All 88 sampled catalogs use the same 13 keys. 83 also contain `m_BuildResultHash`; 5 legacy v1 catalogs omit it (`asleeponduty.SleepyTech`, `Greendayle.Cygdale`, `Lolcrab.LolcrabAvatars`, `meat.doko`, `pj.BasedRaiser`).

| Key | Type | Meaning / observed value |
|---|---|---|
| `m_LocatorId` | string | Always `"AddressablesMainContentCatalog"` in all 88. |
| `m_BuildResultHash` | string | 32-hex build hash; differs from `.hash`. |
| `m_InstanceProviderData` | object | `m_Id`/`m_ObjectType`/`m_Data` for `InstanceProvider`. |
| `m_SceneProviderData` | object | Same shape for `SceneProvider`. |
| `m_ResourceProviderData` | array | Provider descriptors; observed `AssetBundleProvider`, `BundledAssetProvider`, duplicate `BundledAssetProvider`. |
| `m_ProviderIds` | string[] | Observed exactly `BundledAssetProvider`, `AssetBundleProvider`. |
| `m_InternalIds` | string[] | Asset source paths plus rewritten bundle IDs (see 5.2). |
| `m_KeyDataString` | base64 string | Addressables serialized key table (GUIDs, bundle names, numeric tokens). |
| `m_BucketDataString` | base64 string | Serialized key→entry buckets. |
| `m_EntryDataString` | base64 string | Serialized location entries (provider index, dependency index, internal-id index, …). |
| `m_ExtraDataString` | base64 string | Serialized provider options; readable fragments include `AssetBundleRequestOptions`. |
| `m_resourceTypes` | array | `{m_AssemblyName,m_ClassName}` for `Mesh`, `GameObject`, `IAssetBundleResource`. |
| `m_InternalIdPrefixes` | array | Always `[]` in all 88. |

There is no top-level dependency array in this catalog format. Dependencies between asset locations and bundle locations are encoded in `m_EntryDataString`/`m_BucketDataString` and resolved by Addressables; `m_ProviderIds` selects the two providers used for asset and bundle requests.

Trimmed real projection (`BaBaCorp.BaBasToybox`):

```json
{
  "m_LocatorId": "AddressablesMainContentCatalog",
  "m_BuildResultHash": "fd57cf5d9dda711c49a4703c50f71a33",
  "m_ProviderIds": [
    "UnityEngine.ResourceManagement.ResourceProviders.BundledAssetProvider",
    "UnityEngine.ResourceManagement.ResourceProviders.AssetBundleProvider"
  ],
  "m_InternalIdPrefixes": [],
  "m_InternalIds": [
    "Assets/_MarrowAssets/PackedAssets/BaBaCorp.BaBasToybox/PreviewMesh/Apple PreviewMesh.mesh",
    "PALLET_BARCODE:BaBaCorp.BaBasToybox:\\babastoybox_spawnables_assets_spawnable/apple.bundle"
  ]
}
```

Catalog sizes: 11.4 MB total, max 2.2 MB, min 5 KB. `m_InternalIds` total 13,419 across 88 catalogs; one pallet had 2,647. This is why `jq` is preferable to loading catalogs into an editor.

### 5.2 Internal IDs → groups and bundles

`m_InternalIds` contains two families in every mod catalog:

1. **Asset source paths** — the Unity project path at build time, e.g. `Assets/_MarrowAssets/PackedAssets/<Pallet>/PreviewMesh/<Title> PreviewMesh.mesh`, or `Assets/00TestChamber.unity`. These identify the addressable asset entries.
2. **Bundle IDs** — `PALLET_BARCODE:<palletBarcode>:\<groupFolder>/<bundleFile>.bundle`. The leading `\` is real. Examples:
   - `PALLET_BARCODE:BaBaCorp.BaBasToybox:\babastoybox_spawnables_assets_spawnable/apple.bundle`
   - `PALLET_BARCODE:BaBaCorp.BaBasToybox:\babastoybox_spawnables_assets_previewmesh/apple.bundle`

The prefix comes from the SDK's Addressables profile: the `[PalletLoadPath]` value is literally `PALLET_BARCODE:[PalletBarcode]:` [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\Editor\AA\Presets\AddressableAssetSettings.preset:294]. At runtime `WarehousePathResolver.ResolvePath` intercepts every `IAssetBundleResource` location:

- if internal id starts with `PALLET_BARCODE:`, split on `:`, take barcode and relative path, strip the leading `\`, look up the `PalletManifest` for the barcode, and replace the root with `Path.GetDirectoryName(manifest.CatalogPath)` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:79-95];
- if it starts with `RuntimeModsPath`, compute the path relative to `Mods/`, take the first segment as barcode, drop it, and root at the manifest's catalog directory [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:65-78];
- normalize `\`→`/` and cache the result by original internal id [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:98-105].

That is the complete mapping rule: `<mod folder>/<groupFolder>/<bundleFile>.bundle`. The folder/file names in `m_InternalIds` must match disk exactly, including lowercase.

`m_KeyDataString` is opaque serialized Addressables data, but a base64-decode reveals strings. For `BaBaCorp.BaBasToybox`:

- 686 key tokens: 274 32-hex GUIDs, 275 bundle filenames with build-time hash (e.g. `babastoybox_spawnables_assets_previewmesh/apple_cedf16b54a5ced370014a359a569d82c.bundle`), 137 decimal integers.
- Crate barcodes are **not** keys. Marrow loads assets by GUID: `MarrowAsset.LoadAssetAsync` calls `Addressables.LoadAssetAsync<TObject>(AssetGUID)` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:85]. Barcodes are resolved in the warehouse registry first, then the crate's `mainAsset` GUID is used.
- The hashed bundle names in key data are build-time names; the on-disk bundles and `m_InternalIds` are hash-stripped (`apple.bundle`). Do not try to find the hashed filename on disk.

### 5.3 `catalog_*.hash`

- Exactly 32 ASCII lowercase hex characters in all 88 files (no newline counted; file is 32 bytes).
- Not equal to `m_BuildResultHash`:
  - `Alrauna.AlraPack`: hash file `5b4499acc4460ffcbf62bd5ab71b7b55`, build hash `e46df77954d4fcc2f86f92d3caa82f69`, MD5(json) `3abbc8487a0d9fb25dafeef388b1efb4`.
  - `AirsoftDestroyer.PortalLab`: hash file `8180bde5728be45182f927ebd6741559`, build hash `d5efb4a5e2e8694c4bc9839889cffe55`.
- Addressables writes `<catalog>.hash` with `HashingMethods.Calculate(catalog bytes).ToString()` when building a remote/versioned catalog [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.unity.addressables@1.21.19\Editor\Build\DataBuilders\BuildScriptPackedMode.cs:389-394, 637-660]. Runtime pairs `<catalog>.json` with `<catalog>.hash` for update checks [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.unity.addressables@1.21.19\Runtime\AddressablesImpl.cs:462-465].
- The SDK itself never reads `.hash` (grep over `Scripts/SLZ.Marrow` and `Scripts/SLZ.Marrow.Editor` for `.hash` returns only unrelated hashing code). Addressables adds `<catalog>.hash` as an **optional** dependency with `IgnoreFailures = true` when `LoadContentCatalogAsync` is called [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.unity.addressables@1.21.19\Runtime\AddressablesImpl.cs:480-500, 517-527], so a missing hash is tolerated locally but a present, stale hash is used for update checks. Preserve it with the catalog; editing it only breaks update detection.

## 6. Bundle layout

### 6.1 Naming

Addressables builds one bundle per addressable "bundle name". Marrow groups by pallet and crate type:

- Group name: `"{MarrowSDK.SanitizeID(pallet.Title)}_{Crate.GetCrateName(scannableType)}s"` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:199].
- `SanitizeID` keeps only `[a-zA-Z0-9.]` [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:280-288]; `SanitizeName` removes invalid filename chars plus `[`, `]`, `-` [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:266-277].
- Addressables lowercases the group name, prepends `groupName + "_"` to the bundle name, and applies hash naming [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.unity.addressables@1.21.19\Editor\Build\DataBuilders\BuildScriptPackedMode.cs:1546-1555]. `BundleNamingStyle.NoHash` strips the temporary hash for the final file [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.unity.addressables@1.21.19\Editor\Build\DataBuilders\BuildScriptPackedMode.cs:1476-1477, 1494-1509].

Observed on disk, with `pallet.Title = "BaBa's Toybox"` and `CrateName = "Spawnable"`:

```
group:        BaBasToybox_Spawnables       (SanitizeID removes apostrophe/space)
folder:       babastoybox_spawnables_assets_previewmesh
folder:       babastoybox_spawnables_assets_spawnable
file:         apple.bundle                  (from crate title "Apple", lowercased)
```

General folder pattern for a normal pallet group:

```
<sanitized-pallet-title-lower>_<cratekind-lower>s_assets_<asset-type-lower>
```

The second pattern is the **dedupe group**. `DeduperTool` creates/renames an Addressables group to `Deduped` (`DEDUPE_GROUP_NAME = "Deduped"`) [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/DeduperTool.cs:15] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/DeduperTool.cs:56], so its bundles land under `deduped_assets_<asset-type>`, not under the pallet title. Empirically, of 368 group folders in the install: **229** are `<title>_<kind>s_*`, **137** are `deduped_assets_*`, and 2 are custom (`deduped_meshs1_assets_meshs`, `selective_dedupe_assets_assets` in `Rexmeck.WeaponPackLT`). Big packs such as `CyberBlue.LowPolyMiscs` and `Atlas.96.CounterStrike2PoolDay` are almost entirely deduped groups.

Observed asset-type suffixes include `spawnable`, `previewmesh`, `avatar`, `level`, `chunkscenes`, `audioclip`, `monodisc`, `surfacedata`, `surfacedatacard`, `fixture`, `entitypose`, `posepreviewmesh`, `physicsmaterial`, `physicsmaterialstatic`, `texture2d`, `material`, `mesh`, `shader`, `gameobject`, `handpose`, `animatorcontroller`, `animationclip`, `projectiledata`, `cartridgedata`, `magazinedata`, `spawndata`, `vfx`.

Root-level shared bundles use the exact barcode:

- `<Barcode>_monoscripts.bundle` — `MonoScript` assets for injected mod code.
- `<Barcode>_unitybuiltinshaders.bundle` — built-in shader copies when the pallet uses them. One real install has a hashed variant: `7c43ef2e8ddfead67061512a4ee9054d_unitybuiltinshaders_fe81090e0127fa834adb7e080d75b3a8.bundle`, so do not hard-code the exact name; glob `*unitybuiltinshaders*`.

### 6.2 UnityFS header

All sampled bundles are UnityFS. First 64 bytes of `babastoybox_spawnables_assets_spawnable/apple.bundle` (5,567,674 bytes):

```
00000000: 556e 697479 4653 0000 0000 0835 2e78 2e78  UnityFS.....5.x.x
00000010: 7800 3230 3231 2e33 2e31 3666 3100 0000  x.2021.3.16f1...
00000020: 0000 0054 f4ba 0000 015c 0000 02cf 0000  ...T.....\......
00000030: 0243 0000 0000 0000 0000 0000 0000 0000  .C..............
```

- Signature: `55 6e 69 74 79 46 53 00` = `UnityFS\0`.
- Next four bytes `00 00 00 08`; then `5.x.x`; then `2021.3.16f1`.
- A signature scan of 6,612 group bundles found **0 non-UnityFS** files; root `_monoscripts`/`_unitybuiltinshaders` also start `UnityFS`.

### 6.3 Typical contents

Inspected read-only with UnityPy (type counts from `env.objects`):

| Bundle | Size | Contents (type: count) |
|---|---:|---|
| spawnable `apple.bundle` | 5.6 MB | MonoBehaviour 16, GameObject 10, Transform 10, Texture2D 4, AudioClip 4, BoxCollider 3, MeshRenderer 2, SphereCollider 2, Mesh 2, MeshFilter 2, Rigidbody 1, Material 1, Shader 1, LODGroup 1 |
| previewmesh `apple.bundle` | 4.8 KB | AssetBundle 1, Mesh 1 |
| `Alrauna.AlraPack_monoscripts.bundle` | 3.7 KB | MonoScript 40, AssetBundle 1 |
| `AirsoftDestroyer.PortalLab_unitybuiltinshaders.bundle` | 51 KB | Shader 2, AssetBundle 1 |
| level `testchamber_00.bundle` | 37.7 MB | GameObject 777, Transform 777, MonoBehaviour 542, MeshRenderer 214, MeshFilter 214, Light 200, MeshCollider 169, Mesh 157, Material 148, Texture2D 99, Animation 61, BoxCollider 57 |
| avatar `001.bundle` | 58.6 MB | Transform 1,517, GameObject 1,517, Mesh 14, SkinnedMeshRenderer 14, Material 12, Texture2D 11, MonoBehaviour 4, AudioClip 3 |
| chunk `maze1chunk10.bundle` | 27.6 MB | Texture2D 79, BoxCollider 34, GameObject 32, Transform 32, MonoBehaviour 13, MeshRenderer 10, MeshFilter 10, Mesh 9 |

Spawnable bundles contain the whole prefab hierarchy (colliders, rigidbody, LODGroup, effects) — not just a mesh. The sampled preview bundle contains exactly one `Mesh` object and nothing else, which is why a spawnable and its preview are separate bundles.

### 6.4 Why scenes and meshes split

- Addressables bundle granularity is driven by the group/bundle name. Marrow creates one group per crate type, and Addressables further splits bundles by asset type label (`assets_previewmesh`, `assets_spawnable`, `assets_audioclip`, …). Shared assets (materials, textures, shaders) are deduplicated into their own bundles (`deduped_assets_*` in bigger packs), so multiple crates reference one bundle instead of copying it.
- Level scenes are their own bundle because scenes must be loaded as scenes, not as assets. Multi-scene levels put persistent scenes in `*_levels_scenes_level/<level>.bundle` and each addressable scene chunk in `*_levels_scenes_chunkscenes/<level>/<chunk>.bundle`; the pallet's `packedAssets` lists their GUIDs under `PersistentScenes`/`ChunkScenes`.
- Consequence: deleting one preview bundle breaks only the preview for that crate; deleting the spawnable bundle breaks spawning that crate. Deleting `_monoscripts` breaks all injected MonoBehaviours in the pallet, even if art bundles are intact.

## 7. Runtime load order

### 7.1 Game path

The game's `Il2CppSLZ.Marrow.dll` has the same `AssetWarehouse` shape but compiled for build (method names from the IL2CPP assembly):

- `AssetWarehouse.InitAsync()` → `LoadInitialPalletsAsync()` → `LoadInitialPalletsAsync_Build()` (the SDK source's `#else` branch is empty; the game implementation is in the binary).
- Build path uses `LoadPalletsFromModsFolderAsync()`, `LoadInternalGamePallets()`, `LoadMarrowGame()`, `LoadGamePallets()` [game: Il2CppSLZ.Marrow.dll!AssetWarehouse].
- Mod folder path uses `LoadPalletsFromFolderAsync(path)` — `Directory.GetFiles(path, "*pallet.json", SearchOption.AllDirectories)` — then per file `LoadPalletFromFolderAsync` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1305-1332].
- `LoadPalletFromFolderAsync` → `PalletPacker.UnpackJsonFromFile` → `LoadPalletAsync`.
- `LoadPalletAsync` computes `catalog_<barcode>.json` (or `catalog_<customCatalog>.json` for game pallets), checks existence, then:
  - first load: `Addressables.LoadContentCatalogAsync(catalogPath, true)`;
  - already-loaded catalog: `Addressables.CheckForCatalogUpdates` / `UpdateCatalogs`;
  - on success: `LoadAndUpdatePalletManifest`, optionally `LoadPalletDataCards`, then `AddPallet` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1341-1434].
- `AddPallet` registers the pallet, every crate (`AddCrate`), and every data card (`AddDataCard`) into barcode-keyed dictionaries [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:746-772].
- Later, spawn/load uses `MarrowAsset.LoadAssetAsync` → `Addressables.LoadAssetAsync(AssetGUID)`; Addressables maps the GUID to its bundle location, `WarehousePathResolver` rewrites `PALLET_BARCODE:`/`RuntimeModsPath` internal ids to real files under the pallet folder, and the bundle is loaded [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:85] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:53-105].

Minimal sequence:

```
manifest discovery (Mods/*.manifest, optional)
  -> pallet JSON discovery (Mods/**/*pallet.json)
  -> PalletPacker.UnpackJson(pallet.json)
  -> LoadPalletAsync(pallet, palletPath)
     -> catalog_<barcode>.json exists?
     -> Addressables.LoadContentCatalogAsync
     -> LoadAndUpdatePalletManifest (writes Mods/<barcode>.manifest)
     -> LoadPalletDataCards
     -> AddPallet / AddCrate / AddDataCard
  -> crate lookup by barcode
  -> MarrowAsset.AssetGUID -> Addressables -> WarehousePathResolver -> bundle load
```

Manifests are **not** required for discovery; `LoadPalletsFromFolderAsync` scans pallet JSON directly. Manifests are the path-resolution cache used by `TryGetPalletManifest`, and are rewritten after each successful load. `CleanupPalletManifests` deletes stale ones at startup [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:187-203].

### 7.2 Editor path

In the editor (`UNITY_EDITOR`), `LoadInitialPalletsAsync` calls `LoadInitialPalletsAsync_Editor`, which:

- loads configured built games via `EditorLoadBuiltMarrowGames` when Addressables data exists and `SDKProjectPreferences.LoadMarrowGames` is true;
- loads project pallets via `AssetDatabase` (`LoadPalletsFromAssetDatabase`), creating `Pallet`/`Crate` ScriptableObjects directly, no catalog for the project's own pallet;
- resolves pallet dependencies by reading `*.manifest` files (`LoadPalletEditorDependencies`) purely to find other built pallets' paths [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:299-320] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1152-1190].

Editor loading therefore proves serialization round-trips (`PalletPacker.UnpackJson` → `Pallet`), while the game additionally proves Addressables catalog/bundle resolution. A pallet can load fine in the editor and fail in game if its catalog is missing, its bundle names are wrong, or `PALLET_BARCODE:` paths do not match the folder.

### 7.3 Failure modes

| Symptom | Cause | Evidence |
|---|---|---|
| Pallet absent from menu; log `Cannot read pallet.json` | JSON parse exception, unknown `isa.type`, or `types.fullname` type not loadable | `UnpackJson` catch returns null [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:120-138] |
| Pallet JSON loads but crate spawn fails | Missing/invalid catalog; `LoadPalletAsync` returns false when `File.Exists(catalogPath)` is false | [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1353-1426] |
| Catalog loads, assets 404 | `PALLET_BARCODE:` path or bundle filename does not match disk; case-sensitive on Quest | `WarehousePathResolver` string replace + relative path [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/WarehousePathResolver.cs:79-95] |
| Data card loads as null | `dataCardAsset` GUID missing from bundle/catalog; `LoadPalletDataCards` catches and nulls it | [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1551-1590] |
| Manifest keeps disappearing | Pallet failed to load, so `CleanupPalletManifests` deletes it | [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:187-203] |
| Works on PC, fails on Quest | Windows path separators or case in `PALLET_BARCODE:`; Quest is Android and path checks are case-sensitive | `[INFERENCE]` from path handling + Android target defines |

## 8. Mod repository JSON

A repository is also a v2 object store. Root type is `mod-repo#0`; mods and targets are nested references. No repository JSON exists in the sampled local install (`Mods/` has no `repositories.txt`; the file lives one level up at `LocalLow/Stress Level Zero/BONELAB/repositories.txt` per wiki).

Field definitions from SDK `Forklift.Model`:

`ModRepository` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModRepository.cs:13]:

| Field | Type | Notes |
|---|---|---|
| `title` | string | Repository display name. |
| `description` | string | |
| `mods` | array of refs | Each ref points to a `mod-listing#0` object. |

`ModListing` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModListing.cs:14]:

| Field | Type | Notes |
|---|---|---|
| `barcode` | string | Pallet barcode, used for install identity. |
| `title` | string | |
| `description` | string | |
| `author` | string | |
| `version` | string | Defaults to `0.0.1` in the class. |
| `thumbnailUrl` | string | |
| `targets` | object | Map `platform-id` → ref to a `mod-target-*` object. Platform ids documented as `pc` and `oculus-quest` [wiki: ModRepositories.md]. |

`DownloadableModTarget` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/DownloadableModTarget.cs:9]:

| Field | Type | Notes |
|---|---|---|
| `thumbnailOverride` | string | Base `ModTarget` field; may be null. |
| `url` | string | Direct download of the packed pallet folder/zip. |

`ModIOModTarget` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModIOModTarget.cs:9]:

| Field | Type | Notes |
|---|---|---|
| `thumbnailOverride` | string | |
| `gameId` | long | mod.io game id. |
| `modId` | long | mod.io mod id. |
| `modfileId` | long | mod.io file id. |

Constructed v2 example (shape verified against `Pack` methods; not a file from this install):

```json
{
  "version": 2,
  "root": { "ref": "1", "type": "mod-repo#0" },
  "objects": {
    "1": {
      "title": "Example Repo",
      "description": "Example repository",
      "mods": [ { "ref": "2", "type": "mod-listing#0" } ],
      "isa": { "type": "mod-repo#0" }
    },
    "2": {
      "barcode": "Author.Pallet",
      "title": "Example Pallet",
      "description": "",
      "author": "Author",
      "version": "1.0.0",
      "thumbnailUrl": "https://example.com/thumb.png",
      "targets": {
        "pc": { "ref": "3", "type": "mod-target-downloadable#0" },
        "oculus-quest": { "ref": "4", "type": "mod-target-downloadable#0" }
      },
      "isa": { "type": "mod-listing#0" }
    },
    "3": {
      "thumbnailOverride": null,
      "url": "https://example.com/Author.Pallet_pc.zip",
      "isa": { "type": "mod-target-downloadable#0" }
    },
    "4": {
      "thumbnailOverride": null,
      "url": "https://example.com/Author.Pallet_quest.zip",
      "isa": { "type": "mod-target-downloadable#0" }
    }
  }
}
```

Historical caveat: the community generator `laundmo/bonelab-mod-repo` emitted **v1** (`"version": 1`) with `t:1`/`o:1` refs and extra fields (`sdkVersion`, `tags`, `manifestUrl`). That is a different envelope generation. Current SDK `ObjectStore` writes v2 and aliases as above; do not copy v1 refs into modern files.

`repositories.txt` behavior [wiki: ModRepositories.md]:

- PC: `%appdata%\..\LocalLow\Stress Level Zero\BONELAB\repositories.txt`.
- Quest: `Internal shared storage\Android\data\com.StressLevelZero.BONELAB\files\repositories.txt`.
- One URL per line. Loaded at startup and via the developer-mode WebSocket console (`repo.add <url>`).
- The game-side workflow class is `SLZ.Marrow.Forklift.ModRepositoryWorkflow` with coroutine state `_repositoriesTxt` [game: Il2CppSLZ.Marrow.dll!ModRepositoryWorkflow].
- Platform selection uses `ModTargetResolver.TrySelectModTarget<T>` with a configurable preference order (`_targetPreferenceOrder`); the repository supplies the platform keys (`pc`, `oculus-quest`) [game: Il2CppSLZ.Marrow.dll!ModTargetResolver].

For the distribution lifecycle around this JSON — repository discovery, target selection, download/install, update detection and versioning — see [38-mod-distribution-and-repositories.md](38-mod-distribution-and-repositories.md) §3–§10. This section owns only the on-disk shape.

## 9. Inspection recipes

All commands are read-only. Run from `Mods/` unless noted. On Windows use Git Bash or adapt paths.

### 9.1 Count every scannable type across installed mods

```bash
cd "/c/Users/$USER/AppData/LocalLow/Stress Level Zero/BONELAB/Mods"
for f in */*.pallet.json; do
  jq -r '.objects[] | (.isa.type|tostring)' "$f"
done | sort | uniq -c | sort -rn
```

Expected sample count: `1122 crate-spawnable#0`, `146 crate-avatar#0`, `91 datacard-monodisc#0`, `83 pallet#0`, `55 crate-level#0`, `22 datacard-bonetag#0`, `1 crate-vfx#0`, `7 1`. The `7 1` split is `5 SurfaceDataCard` + `2 EntityPose`, only visible via `types`.

### 9.2 Per-pallet summary (barcode, crate counts, types)

```bash
for f in */*.pallet.json; do
  jq -r '
    .objects["1"] as $p |
    [$p.barcode, ($p.crates|length), ($p.dataCards|length),
     ([.objects[]|select(.isa.type=="crate-spawnable#0")]|length),
     ([.objects[]|select(.isa.type=="crate-avatar#0")]|length),
     ([.objects[]|select(.isa.type=="crate-level#0")]|length)]
    | @tsv' "$f"
done | sort -t$'\t' -k2,2nr | head -20
```

### 9.3 Field-set discovery (which keys occur per type)

```bash
for f in */*.pallet.json; do
  jq -r '.objects[] | [(.isa.type|tostring), (keys_unsorted|join(","))] | @tsv' "$f"
done | sort | uniq -c | sort -rn
```

This produced the key sets in §3 and catches schema drift after a game/SDK update.

### 9.4 Dump one pallet with references resolved

```bash
f=BaBaCorp.BaBasToybox/BaBaCorp.BaBasToybox.pallet.json
jq '.objects["1"] | {barcode,title,version,crates:(.crates|length),dataCards:(.dataCards|length)}' "$f"
jq '.objects as $o | .objects["1"].crates[] | $o[.ref] | {barcode,title,type:.isa.type,mainAsset}' "$f" | head -40
```

### 9.5 Validate manifest paths and identities (Python)

```python
import glob, json, os, sys
bad = 0
for mf in glob.glob("*.manifest"):
    d = json.load(open(mf, encoding="utf-8"))
    o = d["objects"][d["root"]["ref"]]
    expected = o["palletBarcode"] + ".manifest"
    if os.path.basename(mf) != expected:
        print("NAME", mf, o["palletBarcode"]); bad += 1
    for key in ("palletPath", "catalogPath"):
        p = o[key].replace("\\", "/")
        if p.startswith("C:/") and not os.path.exists(p):
            print("MISSING", mf, key, p); bad += 1
print("checked", len(glob.glob("*.manifest")), "bad", bad)
```

Do not be alarmed by the four `SLZ.*` manifests failing the path check; their paths intentionally point at the build machine.

### 9.6 Catalog internal IDs and bundle prefixes

```bash
jq -r '.m_InternalIds[] | select(startswith("PALLET_BARCODE:"))' \
  BaBaCorp.BaBasToybox/catalog_BaBaCorp.BaBasToybox.json | head
jq -r '[.m_InternalIds[]|select(startswith("PALLET_BARCODE:"))]|length' \
  BaBaCorp.BaBasToybox/catalog_BaBaCorp.BaBasToybox.json
jq -r '[.m_InternalIds[]|select(startswith("Assets/"))]|length' \
  BaBaCorp.BaBasToybox/catalog_BaBaCorp.BaBasToybox.json
```

2× bundle IDs and N asset IDs is normal (preview + spawnable). `m_InternalIdPrefixes` is always `[]`, so no prefix stripping beyond `PALLET_BARCODE:`.

### 9.7 Decode catalog key data (strings only)

```python
import base64, json, re
d = json.load(open("BaBaCorp.BaBasToybox/catalog_BaBaCorp.BaBasToybox.json"))
b = base64.b64decode(d["m_KeyDataString"])
for s in re.findall(rb"[ -~]{4,}", b)[:30]:
    print(s.decode())
```

Expect GUIDs and hashed bundle names; crate barcodes will not appear.

### 9.8 Inspect a bundle without loading Unity

```bash
xxd -l 64 baobab.bundle        # replace with real path
head -c 7 file.bundle; echo    # must print UnityFS
strings -n 8 file.bundle | head -30
```

Optional UnityPy object listing (read-only; install `pip install UnityPy`):

```python
import UnityPy
from collections import Counter
env = UnityPy.load("path/to/apple.bundle")
print(Counter(o.type.name for o in env.objects))
```

### 9.9 Performance warning

- 6,721 bundles, 19 GB; `find . -name '*.bundle' -exec strings …` will take minutes and thrash disk.
- Catalogs total 11.4 MB but `m_ExtraDataString` can be megabytes per file; `jq` handles it, editors may not.
- Pallet JSON max 199 KB in sample, so pallets are safe to parse in bulk (1.3 MB total).
- Sample one mod of each shape rather than scanning all: one spawnable, one avatar, one level, one VFX, one surface-data pallet.

## Gotchas

1. **Numeric type ids are file-local.** `"1"` is not always `SurfaceDataCard`; read `types`. Base-game `SLZ.Backlot` maps 1/2/3 to SurfaceDataCard/EntityPose/Fixture.
2. **`types` is written after `objects`.** A JSON reader that stops after `objects` and ignores `types` will fail to resolve any custom data card.
3. **`datacard-fixture#0` etc. are not valid aliases.** They are not in `WithMarrowDefaults` (verified in 1.2.0 and 1.2.1). Use numeric ids + `fullname`.
4. **`packedAssets[].guid` is a Unity GUID, not a path or Addressables address.** Resolution goes through Addressables catalog keyed by GUID.
5. **`catalogPath` is normalized; `palletPath` is not.** Do not compare them with a naive string equality expecting the same separator style.
6. **Manifests are runtime output, not package input.** A packed mod zip typically ships without one; the game creates it on first load. Editing it by hand is overwritten when the JSON differs.
7. **`CleanupPalletManifests` deletes manifests whose pallet is not loaded.** A transient load failure can remove the manifest; the pallet still loads from JSON next time, and the manifest is recreated.
8. **`m_BuildResultHash` ≠ `.hash`.** Five old catalogs omit `m_BuildResultHash` entirely; do not validate its presence as a schema requirement.
9. **Catalog key data contains hash-suffixed bundle names that do not exist on disk.** Match bundles via `m_InternalIds` and the folder tree, not via `m_KeyDataString`.
10. **Bundle filenames are case-sensitive on Quest.** `PALLET_BARCODE:` paths must match exact lowercased folder/file names.
11. **`internal` is obsolete.** Preserve it as `false`; do not use it for access control.
12. **`SurfaceDataCard` inspector values** (`PenetrationResistance`, `megaPascal`) and `Fixture` references are not in pallet JSON; they live in the bundled data-card asset. Editing JSON cannot change them.
13. **`EntityPose` has `spawnable` and `colliderBounds` in JSON**, unlike other data cards; its `colliderBounds` is packed by its own override.

## Verification notes

Commands run on 2026-12-10, all read-only against the installed game/mod folder and local SDK 1.2.0/1.2.1:

- `jq 'keys'` and `jq '.root'` on all 83 `*/*.pallet.json`: envelope keys exactly `objects,root,version`; all roots `pallet#0`.
- `for f in */*.pallet.json; do jq -r '.objects[]|(.isa.type|tostring)' "$f"; done | sort | uniq -c`: counts 1122/146/91/83/55/22/1/7 as reported.
- Key-set grouping with `jq -r '.objects[] | [(.isa.type|tostring),(keys_unsorted|join(","))]|@tsv'`: produced the per-type tables in §3; confirmed 4 pallets carry `types`.
- `jq '.types'` on `CyberBlue.LowPolyMiscs`, `doge15567.AmmoCan`, `triangle.Zpawns`, and base `SLZ.Backlot.pallet.json`: numeric id → `fullname` mapping; base maps 1/2/3 = SurfaceDataCard/EntityPose/Fixture.
- `grep -c datacard-surfacedata|datacard-fixture|datacard-entitypose` on SDK 1.2.1 source `ObjectStore+Marrow.cs`, plus `ilspycmd` of the 1.2.0 `SLZ.Marrow.ObjectStoreMarrowExtensions`: 0 occurrences each; only `datacard-bonetag#0` and `datacard-monodisc#0` exist.
- `jq` over all `*.manifest`: 92 files, one key set, all version 2, all active true, 92/92 installedDate==updateDate, epoch min 1795805121061 / max 1795805126116; 88 mixed separators, 4 all-forward `O:/<OLD_INSTALL>/...`; 0 filename/barcode mismatches.
- Python `glob` reconciliation: 88 dirs, 83 schema-v2 `*.pallet.json` + 5 schema-v1 `pallet.json`, 92 manifests; 0 dirs without a manifest, 4 `SLZ.*` manifests without a dir.
- `jq 'keys'` on all 88 `catalog_*.json`: one 13-key set except 5 catalogs missing `m_BuildResultHash`; all `m_LocatorId=AddressablesMainContentCatalog`, all `m_InternalIdPrefixes=[]`; 13,419 total internal ids.
- `catalog_*.hash`: all 88 are 32 lowercase hex chars; comparison against `md5sum catalog.json` and `m_BuildResultHash` showed all three differ.
- Bundle signature scan: Python read first 7 bytes of 6,612 `*/*/*.bundle` files: 0 non-`UnityFS`.
- UnityPy object listings for one spawnable, one previewmesh, one monoscripts, one builtin shaders, one level, one avatar, one chunk bundle (versions installed via pip; read-only loads).
- Decompiled `SLZ.Serialize.ObjectStore` with `ilspycmd` (method bodies for `TryPack`, `TryCreateFromReference`, `PackReference`, `RegisterTypeId`, `MakeTypeInfo`, `LoadTypes`).
- Decompiled `SLZ.Marrow.ObjectStoreMarrowExtensions` and `PalletPacker`, `PalletManifest`, `Pallet`, `Scannable`, `Crate`, `DataCard`, `LevelCrate`, `GameObjectCrate`, `WarehousePathResolver`, `AssetWarehouse` from `SLZ.Marrow.dll` / package source.
- IL2CPP method-name inventory of `Il2CppSLZ.Marrow.dll!AssetWarehouse`: confirmed `LoadInitialPalletsAsync_Build`, `LoadPalletsFromModsFolderAsync`, `LoadInternalGamePallets`, `LoadPalletAsync`.
- Wiki pages read: `BuildPallet.md`, `SharingPackedContent.md`, `ModRepositories.md`.

## Open questions

- The exact Addressables bundle-naming mode used by the SDK preset (`Pack Together By Label` vs a custom build layout) was not read from the preset; the folder suffixes (`assets_previewmesh`, `assets_spawnable`) are observed, and group + lowercasing is confirmed by code. Marked `[INFERENCE]` where the split into folder/file is described.
- Why five legacy schema-v1 pallets (`pallet.json`, SDK 0.3.4 era) remain installed is unknown; their v2 manifests point at them and the game can load them, but the SDK's current packer only emits v2 `<barcode>.pallet.json`.
- The game-side catalog loader is native code, so whether it enforces the `.hash` contents for local mod catalogs could not be observed directly; Addressables treats the hash as an optional dependency and uses it for update checks, and the SDK never reads it. Behavior for a deliberately corrupted hash remains `[UNVERIFIED]`.
