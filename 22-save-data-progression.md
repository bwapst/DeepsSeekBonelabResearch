---
title: Save data, saveables, and progression
applies_to: BONELAB 1.744.58126 (save v16 / settings v2) / Marrow SDK 1.2.0-1.2.1 / Extended 1.2.1
confidence: high
last_verified: 2026-12-11
---

# Save data, saveables, and progression

## TL;DR

- BONELAB stores **settings** in `settings.json` and **save slots** in `Saves\save_yyyyMMdd.HHmmss.save.json` under `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB` — not under the game install. [local: AppData/LocalLow/Stress Level Zero/BONELAB/settings.json]
- The save envelope is plain JSON, but `progression` and `unlocks` are **opaque Base64 blobs** (block-aligned, high entropy, deterministic). Do not parse or hand-edit them. [local: Saves/save_<timestamp>.save.json]
- Current constants: `SaveConstants.SavegameVersion = 16`, `SettingsConstants.SettingsVersion = 2`; both match a real save and settings file. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/SaveConstants.cs:5]
- The runtime API is `SLZ.Bonelab.SaveData.DataManager` (static): `Instance`, `Settings`, `ActiveSave`, `TrySaveSettings()`, `TryLoadActiveSave(SaveFlags)`, `TrySaveActiveSave(SaveFlags)`, `TryAutosaveAndSetActive(Save, SaveFlags)`. [game: Assembly-CSharp.dll]
- The generic plumbing lives in `SLZ.Marrow.SaveData.MarrowDataManager<…>`; `DataManager` is a sealed concrete subclass. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/MarrowDataManager.cs:7]
- Per-level progress lives in `PlayerProgression.LevelState` — `Dictionary<string, Dictionary<string, object>>` keyed by level key, then by value key. Use `ProgressionHelper` / `ProgressionExtensions`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/IProgression.cs:6]
- `Saveable` is **not in the official SDK** (1.2.0/1.2.1). It exists only in the game (`SLZ.Bonelab.Saveable` and `SLZ.Marrow.Saveable`) and as an Extended dummy component. Content mods therefore cannot rely on Saveable registration.
- `Saveable.UniqueId` / `BakedObjectPath` / `HashAlgorithm` / `LastBaked` have **private setters**; there is no public registration or baking API. You cannot create a working saveable identity from script or from a plain prefab. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Saveable.cs:8]
- For custom persistent state, use `LevelState` with namespaced keys, or write your own JSON beside the game's files — never rewrite the game's `progression`/`unlocks` strings.
- Back up `Saves\` and `settings.json` before any test; the game creates a new file per save and keeps old ones, so rollback is usually just repointing `active_save_game`.

## 1. Who owns what (assembly / namespace map)

| Layer | Type | Assembly | Role |
|---|---|---|---|
| Runtime generic | `SLZ.Marrow.SaveData.MarrowDataManager<…>` | `Il2CppSLZ.Marrow.dll` | File I/O, path resolution, JSON, backup/temp, save rotation |
| Runtime generic | `SLZ.Marrow.SaveData.ISave<…>`, `ISettings`, `IPlayerSettings`, `IProgression`, `IUnlocks`, `IGraphicsSettings`, `IDebugSettings`, `ISpectatorSettings`, `IFixFieldsIfNeeded`, `SaveConverter<…>`, `SaveFlags` | `Il2CppSLZ.Marrow.dll` | Contracts used by the manager and converters |
| Runtime concrete | `SLZ.Bonelab.SaveData.DataManager`, `Save`, `Settings`, `PlayerSettings`, `PlayerProgression`, `PlayerUnlocks`, `DebugSettings`, `GraphicsSettings`, `SpectatorSettings`, `AmmoInventory`, `InventorySaveFilter`, `Replacement` | `Assembly-CSharp.dll` | BONELAB's own implementation and schema |
| Runtime level flow | `SLZ.Bonelab.BonelabGameControl`, `BonelabInternalGameControl`, `ZoneCheckpoint`, `ResumePoint`, `Saveable`, `RegisteredSaveableInfo`, `IndependentSaver`, `SpawnableSaver`, `DontSave` | `Assembly-CSharp.dll` | Campaign scene save/resume, checkpoint capture |
| Runtime Marrow | `SLZ.Marrow.Saveable`, `SLZ.Marrow.RegisteredSaveableInfo`, `SLZ.Marrow.SaveFeatures`, `SLZ.Marrow.IResumePoint`, `SLZ.Marrow.MarrowLevelManager<…>`, `SLZ.Marrow.Zones.ZoneLoadLevel` | `Il2CppSLZ.Marrow.dll` | Generic Marrow-level saveable/level API |
| Authoring dummy | same `SLZ.Marrow.*` names as above | Extended package `SLZ.Marrow.dll` | Editor facsimiles so prefabs can serialize the types |

Two independent `Saveable`/`RegisteredSaveableInfo` pairs exist. `SLZ.Bonelab.RegisteredSaveableInfo` holds a `SLZ.Bonelab.Saveable` and is used by `BonelabGameControl.RegisteredSaveables`; `SLZ.Marrow.RegisteredSaveableInfo` holds `SLZ.Marrow.Saveable` and swaps the constructor argument order (`saveable, uniqueId` vs `uniqueId, saveable`). [game: Assembly-CSharp.dll; game: Il2CppSLZ.Marrow.dll]

The official SDK package has **no** `Saveable`, `SaveData`, `MarrowDataManager`, or progression types (search result; see Verification notes). Only Extended supplies authoring dummies. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.asmdef]

## 2. Real files on disk (build 1.744.58126)

### 2.1 Locations

| Path | Contents |
|---|---|
| `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\settings.json` | Active save name, graphics/debug/spectator settings |
| `...\settings.backup.json` | Previous settings copy |
| `...\settings.temp.json` | Scratch file used while writing settings |
| `...\settings_mods.json` | Referenced by game metadata; not present on this machine `[UNVERIFIED]` |
| `...\Saves\save_<yyyyMMdd.HHmmss>.save.json` | One file per save (40 KB in the samples) |
| `...\Saves\slot_0.save.json` | Older/legacy fixed-slot save, same envelope |
| `...\Saves\BL_ArenaPlayer_01.json` | Arena profile, separate schema (`Arena_DataManager.ArenaSavePath`) |

Filenames are generated with the `yyyyMMdd.HHmmss` format; every save writes a new file instead of overwriting. many timestamped saves (plus `slot_0`) were present after repeated level transitions, and `active_save_game` pointed at the newest. [local: Saves/; game: global-metadata.dat (`save_`, `save_*.save.json`, `settings.backup.json`, `settings.temp.json`, `yyyyMMdd.HHmmss`)]

### 2.2 Save envelope

```json
{
  "version": 16,
  "modified": "<timestamp>",
  "name": null,
  "player_settings": { "...": "29 keys, see 2.4" },
  "unlocks": "<base64 ciphertext>",
  "progression": "<base64 ciphertext>"
}
```

| Key | C# member | Type | Notes |
|---|---|---|---|
| `version` | `Version` | int | 16 in this build; `SaveConstants.SavegameVersion` |
| `modified` | `Modified` | string | UTC-ish timestamp |
| `name` | `Name` | string/null | Concrete `Save` only; absent from `ISave<…>` |
| `player_settings` | `PlayerSettings` | object | See 2.4 |
| `unlocks` | `SerializedUnlocks` | string | Opaque ciphertext (Base64) |
| `progression` | `SerializedProgression` | string | Opaque ciphertext (Base64) |

`Unlocks` and `Progression` are `[JsonIgnore]`; only their serialized strings are stored. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/Save.cs:79]

The blobs decode to lengths that are exact multiples of 16 bytes (lengths observed on a sampled save), entropy ≈ 7.98 bits/byte, and both strings are byte-identical across files whose `player_settings` differ. This is consistent with deterministic symmetric encryption with a static key/IV; no key material was found in managed metadata. `[INFERENCE]` Treat them as encrypted. [local: Saves/save_<timestamp>.save.json]

### 2.3 settings.json

```json
{
  "version": 2,
  "modified": "<timestamp>",
  "active_save_game": "save_<timestamp>.save.json",
  "debug_settings": { "developer_mode": false },
  "graphics_settings": { "graphics_quality": "Custom", "…": "…" },
  "spectator_settings": { "eye_output": "Right", "…": "…" }
}
```

| Key | Type | Notes |
|---|---|---|
| `version` | int | 2; `SettingsConstants.SettingsVersion` |
| `modified` | string | Present in file and concrete `Settings`, absent from `ISettings` |
| `active_save_game` | string | **Filename only**, relative to `Saves\` |
| `debug_settings` | object | `developer_mode` (bool) |
| `graphics_settings` | object | See below |
| `spectator_settings` | `eye_output`, `spectator_camera_mode`, `resolution_x`, `resolution_y` | EyeTarget / SpectatorCameraMode enums serialized as strings |

Graphics keys (19 in the live file): `graphics_quality` (string enum `GraphicsQuality`), `adaptive_resolution` (bool), `texture_resolution`, `msaa`, `render_scale`, `shadow_cascade`, `LOD_Bias` (ints), `smaa`, `hbao`, `ssr`, `shadows`, `bloom`, `volumetrics` (string enums `SettingLevel`), `FoveatedRenderingMode`, `FoveatedPreset` (string enums), `FoveatedOuterRadius`, `FoveatedInnerRatio`, `FoveatedSamplingAnisotropy` (ints), `EnableFoveatedRenderingMenu` (bool). [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/GraphicsSettings.cs:9]

Enums: `GraphicsQuality { Custom=-1, Performance=0, Low=1, Medium=2, High=3, Ultra=4 }`, `SettingLevel { Disabled=-1, Low=0, Medium=1, High=2, Ultra=3 }`, `FoveatedPresets { Custom=-1, Disabled=0, Wide=1, Medium=2, Narrow=3 }`, `FoveatedRenderingMode { RDM=0, VRS=1 }`, `EyeTarget { Left=0, Right=1, Center=2 }`, `SpectatorCameraMode { Passthrough=0, Fisheye=1, Void=2 }` — all `sbyte` with `StringEnumConverter`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/SettingLevel.cs:7]

### 2.4 player_settings (current concrete schema)

| JSON type | Keys |
|---|---|
| bool | `inventory_hud_enabled`, `tooltips_enabled`, `right_handed`, `standing`, `belt_location_right`, `body_log_location_right` |
| int | `locomotion_curve`, `locomotion_direction`, `locomotion_snap_degrees_per_frame`, `measurement_presets` (`BodyVitals.MeasurementState`) |
| float | `haptics`, `locomotion_degrees_per_snap`, `player_height`, `chest_circumference`, `underbust_circumference`, `waist_circumference`, `hips_circumference`, `wingspan_length`, `inseam_length`, `offset_sitting`, `offset_floor`, `volume_global`, `volume_music`, `volume_sfx` |
| string | `modified`, `fallback_avatar`, `current_avatar` (barcodes) |
| List<string> | `favorite_avatars`, `favorite_spawnables` (barcodes) |

Verified on the live save; the same 29 `[JsonProperty]` names are in the Labworks dump. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/PlayerSettings.cs:10] [local: Saves/save_<timestamp>.save.json]

`IPlayerSettings` is an older/partial subset: it lacks `inventory_hud_enabled`, `tooltips_enabled`, `measurement_presets`, `body_log_location_right`, `fallback_avatar`, `current_avatar`, `favorite_avatars`, `favorite_spawnables`. Do not use the interface as a schema; use the concrete `PlayerSettings` / real JSON. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/IPlayerSettings.cs:5]

### 2.5 Version drift already observable at v16

- A June-2024 save still says `version: 16` but `player_settings` contains `snap_enabled` and `virtual_crouching_enabled`; the current build's `PlayerSettings` has neither. Extra keys load harmlessly (Newtonsoft ignores unknown members) and disappear on the next save. [local: Saves/slot_0.save.json]
- Older settings schema had a `mod_settings` object (`max_connections`, `max_per_host`, `timeout`); current `Settings` has no such property and the live file omits it. [src: ext/Marrow-ExtendedSDK/SDK Extras/Assembly-CSharp/SLZ/Data/SaveData/ModSettings.cs:17]
- Namespace changed from `SLZ.Data.SaveData` (older dumps) to `SLZ.Bonelab.SaveData` (current concrete types); Extended's authoring dummy uses `SLZ.Marrow.SaveData`. Type-name matching across these is not interchangeable.
- `FixFieldsIfNeeded()` exists on `Save`, `Settings`, `PlayerSettings`, `PlayerProgression`, `DebugSettings`, `GraphicsSettings`, `SpectatorSettings`, but **not** on `PlayerUnlocks`. It is the migration hook; calling it does not fix a corrupt ciphertext. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/Save.cs:7]

## 3. Save/settings model API

### 3.1 `Save` / `ISave<TPlayerSettings,TProgression,TUnlocks>`

| Member | Type | Notes |
|---|---|---|
| `Version` | int | `[JsonProperty("version")]` |
| `Modified` | string | `[JsonProperty("modified")]` |
| `Name` | string | Concrete only; `[JsonProperty("name")]` |
| `PlayerSettings` | `PlayerSettings` | `[JsonProperty("player_settings")]` |
| `Unlocks` | `PlayerUnlocks` | `[JsonIgnore]`, live object |
| `SerializedUnlocks` | string | `[JsonProperty("unlocks")]` |
| `Progression` | `PlayerProgression` | `[JsonIgnore]`, live object |
| `SerializedProgression` | string | `[JsonProperty("progression")]` |
| `FixFieldsIfNeeded()` | void | Migration/defaults |

`ISave` constrains all three generics to `class, new()` and requires `I*` implementations; `SaveConverter<TSave,…>` is the custom Newtonsoft converter that applies `SaveFlags`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/ISave.cs:5] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/SaveConverter.cs:6]

### 3.2 `PlayerProgression` / `IProgression`

| JSON key | Member | Type |
|---|---|---|
| `beat_game` | `BeatGame` | bool |
| `has_body_log` | `HasBodyLog` | bool |
| `body_log_enabled` | `BodyLogEnabled` | bool |
| `current_campaign_level` | `CurrentCampaignLevel` | string (barcode) |
| `current_level` | `CurrentLevel` | string (barcode) |
| `menu_resume` | `MenuResume` | int (hub spawn index) |
| `level_state` | `LevelState` | `Dictionary<string, Dictionary<string, object>>` |

Only `LevelState` is on `IProgression`. `LevelState` is the only supported per-level extension point: outer key is the level key, inner keys are arbitrary value keys. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/IProgression.cs:9]

### 3.3 `PlayerUnlocks` / `IUnlocks`

| Member | Signature | Notes |
|---|---|---|
| `Unlocks` | `Dictionary<string,int>` | private, `[JsonProperty("unlocks")]`; key is barcode string |
| `UnlockCountForBarcode` | `int (Barcode)` | 0 if unknown |
| `IncrementUnlockForBarcode` | `int (Barcode)` | returns new count |
| `ClearUnlockForBarcode` | `bool (Barcode)` | removes entry |

Counts are used for ammo/collectible-style unlocks; incrementing an unknown barcode is allowed `[INFERENCE]`. [game: Assembly-CSharp.dll]

### 3.4 `Settings` / `ISettings`, debug/graphics/spectator

`Settings` = `version`, `modified`, `active_save_game`, `debug_settings`, `graphics_settings`, `spectator_settings`. `ISettings` lacks `modified`. `DebugSettings` = `developer_mode` + `[JsonExtensionData] AdditionalData` (round-trips unknown debug keys). `IGraphicsSettings` / `ISpectatorSettings` match the keys in 2.3. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/ISettings.cs:5] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/IDebugSettings.cs:7]

## 4. `MarrowDataManager` and `DataManager`

### 4.1 Generic base

```csharp
public abstract class MarrowDataManager<TDataManager, TSave, TSettings,
    TPlayerSettings, TProgression, TUnlocks>
```

Static paths are public: `SettingsPath`, `SettingsBackupPath`, `SettingsTempPath`, `SavePath`. In practice they resolve to §2.1: `SavePath` = `Saves` directory, `SettingsPath` = `settings.json`. `[INFERENCE]` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/MarrowDataManager.cs:20]

| Member | Accessibility | Behavior |
|---|---|---|
| `_instance` | protected internal static | Singleton storage |
| `SettingsVersion`, `SaveVersion` | protected readonly | Passed to ctor |
| `_settings`, `_activeSave` | protected / protected internal | Live objects |
| `LastWriteTime` | protected internal DateTime | Timestamp of last write |
| `TrySaveSettings()` | public | Writes `settings.json` (with backup/temp) |
| `TryLoadActiveSave(SaveFlags)` | public | Reads `active_save_game` |
| `TrySaveActiveSave(SaveFlags)` | public | Writes a **new** timestamped save |
| `TryAutosaveAndSetActive(TSave, SaveFlags)` | public | Save + pointer update |
| `TryWriteSettings(ref TSettings)` | protected static | Raw writer |
| `TryAutosaveAndSetActive(…, out string)` | protected internal | Returns filename |
| `TryWriteSave(TSave, string, SaveFlags)` | protected | Raw writer |
| `DoesSaveFileExist(string)` | protected | Existence check |
| `TryReadSave(ref TSave, string, SaveFlags = Progression)` | protected | Raw reader |
| `_cleanupOldestSaves()` | private | Prunes old files (threshold not visible) |
| `_generateSaveFilename()` | private static | `save_yyyyMMdd.HHmmss.save.json` |
| `TryParseDate(string, out DateTime)` | public static | Parses the timestamp portion |

`SaveFlags` is `[Flags]`: `DefaultAndPlayerSettingsAndUnlocks = 0`, `Progression = 2`, `Complete = 2`. Zero means "everything except progression"; passing `Progression`/`Complete` includes progression `[INFERENCE]`. `Complete` is an alias, not a distinct bit. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/SaveFlags.cs:6]

### 4.2 Concrete BONELAB `DataManager`

```csharp
public sealed class DataManager : MarrowDataManager<DataManager, Save, Settings,
    PlayerSettings, PlayerProgression, PlayerUnlocks>
```

Game-side API (all `new static` where applicable): `Instance`, `Settings`, `ActiveSave`, `TrySaveSettings()`, `TryLoadActiveSave(SaveFlags)`, `TrySaveActiveSave(SaveFlags)`, `TryAutosaveAndSetActive(Save, SaveFlags)`, plus the obfuscated `MSAFAIGE()` / `_MSAFAIGE()` helpers (purpose unresolved). Events that existed in older builds (`GameSaving`, `GameSaved`, `GameLoading`, `GameLoaded`) are **not** part of the current `DataManager` surface. [game: Assembly-CSharp.dll] [src: ext/Marrow-ExtendedSDK/SDK Extras/Assembly-CSharp/SLZ/Data/DataManager.cs:166]

Observed call flow `[INFERENCE]` from the API shape and file timestamps: boot reads `settings.json` → `TryLoadActiveSave(Progression)` → level loads → `BonelabGameControl.Start` resumes progress → level transitions/quit call `TrySaveActiveSave(Complete)` (or `FinalizeThenJumpToLevelAtIndex`), which writes a new `save_*` file and updates `active_save_game`.

## 5. Progression helpers

### 5.1 `ProgressionExtensions` (completion/progress)

Constants (verified literals in metadata): `PROGRESS = "SLZ.Marrow.progress"`, `COMPLETED = "SLZ.Marrow.completed"`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/ProgressionExtensions.cs:5] [game: global-metadata.dat]

| Method | Returns | Meaning |
|---|---|---|
| `TrySetLevelCompleted(this IProgression, string levelKey, bool)` | bool | Writes `completed` |
| `SetCompleted(this IProgression, string levelKey, bool)` | void | Same, no failure signal |
| `TrySetLevelProgress(this IProgression, string levelKey, int)` | bool | Writes `progress` |
| `TryGetLevelCompleted(this IProgression, string, out bool)` | bool | Read |
| `IsCompleted(this IProgression, string)` | bool | Convenience |
| `TryGetLevelProgress(this IProgression, string, out int)` | bool | Read |

The two reserved inner keys are ordinary `object` values inside `LevelState[levelKey]`; `progress` is an int and `completed` a bool. Do not write other values to these keys.

### 5.2 `ProgressionHelper` (arbitrary level values)

| Method | Notes |
|---|---|
| `TrySetLevelValue(this IProgression, string levelKey, string valueKey, object value)` | Creates the inner dictionary if needed `[INFERENCE]` |
| `TryGetLevelValue(this IProgression, string, string, out object)` | Raw value |
| `TryGetLevelValue(..., out bool / out int / out float / out double)` | Typed conversions |
| `TryDeleteLevelValue(..., Confirmation1)` | Requires `ThisIsRiskyAndIKnowWhatImDoing` |
| `TryDeleteLevelValue(..., out object finalValue, Confirmation1)` | Same, returns deleted value |
| `TryDeleteAllLevelData(..., Confirmation1, Confirmation2)` | Requires `ThisIsRiskyAndIKnowWhatImDoing` **and** `ImNotConfusingThisWithSaveableData` |
| `TryDeleteSaveableLevelData(..., Confirmation1)` | Requires `Confirm` |

Guard strings in metadata: “Deleting level data must be done deliberately…”, “Deleting level progress must be done deliberately…”, “Deleting level saveable data must be done deliberately. Please call this method with "Confirm".” These are intentional friction, not bugs. [game: global-metadata.dat] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveData/ProgressionHelper.cs:5]

Value type caveat: Newtonsoft deserializes `object` numbers as `long`/`double` and bools as `bool`; `TryGetLevelValue(out int)` may fail if the stored token was written as a float. Store ints as ints and read with the matching overload. `[INFERENCE]` from the `object` dictionary type.

### 5.3 `BonelabProgressionHelper` (campaign inventory/ammo)

Static class in `SLZ.Bonelab`, extension methods on `PlayerProgression`. Public static string properties (names found in metadata): `INITIAL_INVENTORY`, `IN_PROGRESS_INVENTORY`, `FINAL_INVENTORY_DEPRECATED`, `FINAL_AMMO_DELTA`, `IN_PROGRESS_AMMO`. `Level` enum: `Descent`, `LongRun`, `Ascent`, `Outro`, `None`. [game: Assembly-CSharp.dll] [game: global-metadata.dat]

| Method | Purpose |
|---|---|
| `CalculateStartingAmmo(this PlayerProgression, params string[] priorLevels)` | Aggregate ammo from prior levels |
| `CalculateFinalAmmoDelta(...)` / `UpdateFinalAmmoDelta(progression, levelKey, ...)` | Ammo delta bookkeeping |
| `GatherAmmoDeltas(progression)` | `Dictionary<string, Dictionary<string,int>>` |
| `GatherInventory(out JObject slotBarcodes)` | Inventory slots as JSON |
| `RestoreInventory(progression, levelKey, freshLoad, leftHand, rightHand, itemFilter, priorLevels)` | Rebuild hands/slots |
| `SaveInProgressAmmoCount(progression, levelKey)` / `RestoreAmmoCounts(...)` | Ammo persistence |
| `PushInventoryInto(progression, params string[] intoLevelKeys)` | Copy inventory forward |
| `SaveInventoryInProgress(progression, levelKey)` / `SaveInventoryFinal_Deprecated(...)` | Inventory persistence |
| `DeletePartialProgressForKey(p, levelKey, Confirmation1)` | Guarded delete |
| `DeletePartialProgressForLevelsExcept(p, Level)` | Cleanup non-campaign levels |

Inventory JSON is handled as `JObject` (`inventoryJson`, `priorInventory`); `Saveable.Data` is the per-object payload used by these flows `[INFERENCE]`. [game: Assembly-CSharp.dll]

## 6. `Saveable` / `RegisteredSaveableInfo`

### 6.1 `Saveable` (MonoBehaviour)

| Member | Type | Setter | Notes |
|---|---|---|---|
| `BakedObjectPath` | string | private | Scene path captured at bake |
| `HashAlgorithm` | string | private | Algorithm name used for the id |
| `UniqueId` | string | private | Stable id in the save |
| `LastBaked` | string | private | Bake timestamp |
| `Data` | string | **public** | Per-object payload; JSON in inventory flows `[INFERENCE]` |
| `CopyFrom(Saveable)` | void | — | Clone another saveable's state |
| `Unbake(bool thisIsRiskyAndIKnowWhatImDoing = false)` | void | — | Clears baked identity; the guard parameter implies refusal without `true` `[INFERENCE]` |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Saveable.cs:6]

The private setters and lack of any registration method mean a mod cannot mint a `UniqueId`; only the game's bake path (or `CopyFrom` from an already-baked instance) produces a usable identity. No public bake API exists in SDK 1.2.x or Extended 1.2.1.

### 6.2 `RegisteredSaveableInfo`

| Variant | Fields | Constructor |
|---|---|---|
| `SLZ.Marrow.RegisteredSaveableInfo` | `Saveable Saveable` (private set), `string UniqueId` (private set) | `(Saveable saveable, string uniqueId)` |
| `SLZ.Bonelab.RegisteredSaveableInfo` | private `_saveable` + `_uniqueId` fields; properties `Saveable`, `UniqueId` | `(string uniqueId, Saveable saveable)` |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/RegisteredSaveableInfo.cs:7] [game: Assembly-CSharp.dll]

### 6.3 Registration helpers

| Type | Members | Role |
|---|---|---|
| `IndependentSaver` | `string LevelKey` (public get/set), `Saveable Saveable` (public get/set), `UpdateSave()` | Attaches an out-of-band saveable to a level key; call `UpdateSave()` after mutating `Data` |
| `SpawnableSaver` | `CrateSpawner AssignedSpawner`, `BonelabGameControl GameControl`, `SpawnerItemType ItemType`, `Saveable Saveable`, `Object ItemComponent`; `Awake()`, `ShouldSpawn()`, `OnSpawned(...)`, `OnAmmoCrateLootSpawned(...)`, `OnAmmoBoxCollected()`, `UpdateSave()` | Persists spawner/ammo-box/pickup state; enum `UNKNOWN, AMMO_CRATE, AMMO_BOX, PICKUP` |
| `DontSave` | `Awake()` only | Marker to exclude an object from save capture `[INFERENCE]` |
| `SaveableObject` | empty `ScriptableObject` | Legacy marker, no fields |

[game: Assembly-CSharp.dll] [src: ext/Marrow-ExtendedSDK/SDK Extras/Assembly-CSharp/SLZ/Bonelab/PlacerSaver.cs:9]

### 6.4 Which `Saveable` does the game actually consume?

`BonelabGameControl.RegisteredSaveables` is a `List<RegisteredSaveableInfo>` resolved in namespace `SLZ.Bonelab`, so it is the **Bonelab** pair (`SLZ.Bonelab.Saveable`). `SLZ.Marrow.Saveable` exists in the Marrow assembly and matches the Extended dummy, but the BONELAB campaign control does not expose a list of that type. Treat cross-namespace registration as unsupported unless you verify it in-game; a `SLZ.Marrow.Saveable` component may be inert on a `BonelabGameControl` level. [game: Assembly-CSharp.dll] `[INFERENCE]` from type resolution and field names.

A raw string scan of all 6,721 installed mod `.bundle` files found no `Saveable` / `BakedObjectPath` strings. Bundle payloads are compressed, so this is weak evidence rather than proof; no field-proven content-mod workflow exists. [local: AppData/LocalLow/Stress Level Zero/BONELAB/Mods]

## 7. Level flow, checkpoints, resume

### 7.1 `MarrowLevelManager<…>` (generic, game runtime)

| Member | Notes |
|---|---|
| `LevelKey` | “Name of the level in the save data” |
| `CompleteOnLoad` | Mark complete after load |
| `SaveFeatures` | `Completion=1`, `PartialProgress=2`, `Inventory=4`, `Everything=7` |
| `LevelLoadBufferTime` | Delay before actually loading |
| `FadeoutVFXOverride` | Optional fade crate |
| `LevelJumpList` | Candidate next levels |
| `ProgressionPoint` | `TResumePoint[]` (checkpoints) |
| `Progress`, `IsResuming` | Current index / resume flag |
| `ShouldResumeProgressForThisLoad` | static bool |
| `ThisLoadShouldResumeProgress()` | static setter for the next load |
| `Awake()`, `Start()` | lifecycle |
| `TeleportToProgress()` | Apply the resume point |
| `SetCompleted()`, `SetProgress(int)`, `JustSave()` | Save operations |
| `JustJumpToLevelAtIndex(int)` | Level switch |
| `JustJumpToLevelWithBarcode(Barcode)` | protected switch by crate |
| `PerformJump(...)` | protected virtual loader |
| `ResumeProgress()`, `OnProgressionRestore()`, `OnProgressionSave()` | abstract hooks |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/MarrowLevelManager.cs:9] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SaveFeatures.cs:7]

`IResumePoint` is minimal: `Transform SpawnLocation`, `UnityEvent OnReachedResumePoint`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/IResumePoint.cs:6]

### 7.2 BONELAB concrete controls

`BonelabGameControl : MonoBehaviour` mirrors the generic manager: `LevelKey`, `CompleteOnLoad`, `SaveFeatures`, `FadeoutVFXOverride`, `LevelJumpList`, `PriorLevels`, `NextLevel`, `ProgressionPoint` (`List<ResumePoint>`), `RegisteredSaveables`, `InventorySaveFilter`, `Progress`, `IsResuming`; `TeleportToProgress()`, `ResumeProgress()`, `SetCompleted()`, `SetProgress(int)`, `FinalizeAmmo()`, `FinalizeInventory()`, `JustSave()`, `JustJumpToLevelAtIndex(int)`, `FinalizeThenJumpToLevelAtIndex(int)`, static `HubLevel`. [game: Assembly-CSharp.dll]

`BonelabInternalGameControl : BonelabGameControl` adds campaign plumbing: `NextCampaignLevel`, `Unlocks` (`List<GenericCrateReference>`), `LevelLoadBufferTime`, `Dictionary<string,int> storyLevelBarcodeKeyPair`, `SetHubSpawnLocation(int)`, `JustJumpToLevel(LevelCrateReference)`, `LevelComplete()`, `LevelCompleteWithDelayAsync(TimeSpan)`, `DoLevelComplete()`. [game: Assembly-CSharp.dll]

`BonelabInternalGameControl.storyLevelBarcodeKeyPair` maps story level barcodes to integer progress slots `[INFERENCE]`; `SetHubSpawnLocation(int)` writes the hub resume index used by `PlayerProgression.MenuResume` `[INFERENCE]`. `LevelComplete()` is the campaign "finish level" path: it records completion and unlocks, then loads `NextCampaignLevel` `[INFERENCE]` from names and field types.

### 7.3 `ResumePoint` (checkpoint payload)

| Field | Type | Use |
|---|---|---|
| `spawnLocation` | `Transform` | Player teleport target |
| `leftHandItem` | `Transform` | Item to place in left hand on resume |
| `rightHandItem` | `Transform` | Item to place in right hand |
| `checkpoint` | `ZoneCheckpoint` | Trigger that owns this point |
| `disableObjects` | `GameObject[]` | Objects disabled when this point is applied |
| `enableObjects` | `GameObject[]` | Objects enabled when this point is applied |
| `OnReachedResumePoint` | `UnityEvent` | Fired after teleport |

[game: Assembly-CSharp.dll]

### 7.4 `ZoneCheckpoint`

`ZoneCheckpoint : ZoneLinkItem`, with `bool onlySetOnce`, `bool setOnEnter`, `bool setOnExit`, `bool _hasSetOnce`; public `SetCheckpoint()` and overrides `OnPrimaryEnter(MarrowEntity)` / `OnPrimaryExit(MarrowEntity)`. A non-public `Set(RigManager)` runs the capture. `onlySetOnce` guards re-triggering; `setOnEnter` / `setOnExit` choose which side of the zone fires. [game: Assembly-CSharp.dll]

Typical scene wiring: a `ZoneCheckpoint` sits at the checkpoint trigger, `BonelabGameControl.ProgressionPoint[i].checkpoint` references it, and `ProgressionPoint[i].spawnLocation` points at the teleport target. On enter, the control stores `Progress = i` and persists it; on resume it indexes the same array. `[INFERENCE]` from field layout and method names.

### 7.5 `ZoneLoadLevel`

`SLZ.Marrow.Zones.ZoneLoadLevel : ZoneItem` has `LevelCrateReference level`, `LevelCrateReference loadScreenLevelOverride`, `UnityAction OnLevelSwitch`, and `OnEnter(MarrowEntity)` which performs the switch. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLoadLevel.cs:9] [game: Il2CppSLZ.Marrow.dll]

### 7.6 Stale scripts in Extended "SDK Extras"

`ActivateCheckpoints` (`LevelCrateReference NextCampaignLevel`, `UseCheckpoints()`) and `DescentZoneProgression` (`SaveIndication`, `ResumePoint[]`, `UpdateProgress(int)`) exist in Extended's SDK Extras dumps, but neither type name nor `SaveIndication` appears anywhere in the current game metadata or assembly type lists. They are from an older build (or another title) and will not bind in BONELAB 1.744. Do not add them to a level. [src: ext/Marrow-ExtendedSDK/SDK Extras/Assembly-CSharp/ActivateCheckpoints.cs:4] [game: global-metadata.dat]

### 7.7 Save/load sequence (composite)

1. Boot: `DataManager` loads `settings.json`, then `TryLoadActiveSave(SaveFlags.Progression)`.
2. Scene start: the level's game control (`BonelabGameControl` / `BonelabInternalGameControl`) runs `LevelKeyFixupFunc` to normalize `LevelKey`, then `Start()` calls `ResumeProgress()` when the save's `CurrentLevel` matches and `IsResuming` is true. `[INFERENCE]`
3. Resume: `TeleportToProgress()` moves the rig to `ProgressionPoint[Progress].spawnLocation`, applies `enableObjects` / `disableObjects`, and fires `OnReachedResumePoint`.
4. Play: `ZoneCheckpoint.SetCheckpoint()` updates `Progress`; `SetProgress(int)` writes it to `LevelState` (progress key).
5. Level end: `LevelComplete()` / `SetCompleted()` writes `completed` and unlocks; `FinalizeAmmo()` + `FinalizeInventory()` write ammo/inventory keys.
6. Transition/quit: `JustSave()` (or `FinalizeThenJumpToLevelAtIndex`) calls `TrySaveActiveSave(Complete)`, which writes a new `save_*.save.json` and repoints `active_save_game`.
7. Next level: `PerformJump` / `ZoneLoadLevel` loads the crate; the process repeats.

`MarrowGame` (static) is boot plumbing only: `playerLoop`, `xr`, `assetWarehouse`, `marrowSettings`, `RegisterOnReadyAction(Action)`, `Initialize(string appId)`, `IsInitialized`. It must finish before barcode-based level/saveable references resolve, but it never reads or writes save files. `NPC_Tracker` is runtime spawn/cull bookkeeping (`crateSpawners`, `registrationDelay`, `npcDataList`; `NPC_Tracker_Data` with `NPC_State { ALIVE, DEAD, DESPAWNED }`, `ALIVE_State { AWAKE, FROZEN, HIBERNATED }`), not part of the save schema. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Utilities/MarrowGame.cs:86] [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/NPC_Tracker.cs:10]

## 8. Custom saveable / persistence patterns

### 8.1 Choose the mechanism

| Need | Use | Risk |
|---|---|---|
| Per-level flag/int/string, multiplayer-visible | `ProgressionHelper` on `PlayerProgression.LevelState` | Low; game-owned format, helper handles serialization |
| “Level completed” semantics | `ProgressionExtensions.SetCompleted` / `SetProgress` | Low; writes reserved keys |
| Mod-global data (settings, caches, unlocks for your mod) | Own JSON under `Application.persistentDataPath` | Low; isolated from game saves |
| State of a specific placed object | Game `Saveable` + `IndependentSaver` **if baked** | High; no public identity/registration |
| Edit game save files on disk | Whole-file backup/restore only | High; encrypted blobs |

Never write custom data into `progression` / `unlocks` directly. They are encrypted strings; any mutation invalidates the file.

### 8.2 Recipe: mod-owned JSON (recommended)

`Application.persistentDataPath` is `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB` in this install. Create a subfolder per mod, as LabFusion does with `Fusion/`. [local: AppData/LocalLow/Stress Level Zero/BONELAB/Fusion/point_shop.dat]

```csharp
using System;
using System.IO;
using MelonLoader;
using Newtonsoft.Json;
using UnityEngine;

public sealed class ModState
{
    public int Version = 1;
    public bool Unlocked;
    public int Progress;
}

public static class ModSave
{
    private static string Dir => Path.Combine(Application.persistentDataPath, "MyMod");
    private static string Main => Path.Combine(Dir, "state.json");

    public static ModState Load()
    {
        try
        {
            if (!File.Exists(Main)) return new ModState();
            return JsonConvert.DeserializeObject<ModState>(File.ReadAllText(Main)) ?? new ModState();
        }
        catch (Exception e)
        {
            MelonLogger.Warning($"MyMod state read failed: {e.Message}");
            return new ModState();            // corrupt file: fall back, keep the old file
        }
    }

    public static void Save(ModState state)
    {
        Directory.CreateDirectory(Dir);
        string tmp = Main + ".tmp";
        File.WriteAllText(tmp, JsonConvert.SerializeObject(state, Formatting.Indented));
        if (File.Exists(Main)) File.Replace(tmp, Main, Main + ".bak");
        else File.Move(tmp, Main);
    }
}
```

`File.Replace` is atomic on NTFS and leaves `state.json.bak`; `File.Move` is used only on first write. Call `Save` on level transition, menu exit, or application quit, not per frame. Reference the managed `Newtonsoft.Json` (or use `System.Text.Json`, as LabFusion does); do not bind to the game's `Il2CppNewtonsoft.Json` for your own file I/O.

### 8.3 Recipe: per-level state through the game

Use a level key that you control (pallet + level, not a display name) and a value key namespaced to your mod. Reserved keys to avoid: `SLZ.Marrow.progress`, `SLZ.Marrow.completed`, `INITIAL_INVENTORY`, `IN_PROGRESS_INVENTORY`, `FINAL_INVENTORY_DEPRECATED`, `FINAL_AMMO_DELTA`, `IN_PROGRESS_AMMO`.

```csharp
using Il2CppSLZ.Bonelab.SaveData;
using Il2CppSLZ.Marrow.SaveData;

public static class LevelFlags
{
    private const string LevelKey = "MyPallet.MyLevel";   // stable, author-controlled
    private const string ValueKey = "MyMod.flags.v1";     // namespaced + versioned

    public static bool TryRead(out string json)
    {
        json = null;
        var p = DataManager.ActiveSave?.Progression;
        if (p == null) return false;
        if (!p.TryGetLevelValue(LevelKey, ValueKey, out object raw) || raw == null) return false;
        json = raw.ToString();
        return true;
    }

    public static bool Write(string json)
    {
        var p = DataManager.ActiveSave?.Progression;
        if (p == null) return false;
        if (!p.TrySetLevelValue(LevelKey, ValueKey, json)) return false;
        return DataManager.TrySaveActiveSave(SaveFlags.Complete);
    }
}
```

`TrySetLevelValue` is an extension from `ProgressionHelper`; `SaveFlags` is `Il2CppSLZ.Marrow.SaveData.SaveFlags`. Saving writes a new timestamped file each time, so debounce writes.

### 8.4 Recipe: read campaign progress

```csharp
using Il2CppSLZ.Bonelab.SaveData;
using Il2CppSLZ.Marrow.SaveData;

var save = DataManager.ActiveSave;                 // null before load / after quit
var prog = save?.Progression;                     // PlayerProgression
if (prog != null)
{
    bool done = prog.IsCompleted("MyPallet.MyLevel");
    int p = 0;
    prog.TryGetLevelProgress("MyPallet.MyLevel", out p);
}
```

Use `DataManager.ActiveSave` at call time; `DataManager.Settings` for graphics/debug fields, and `DataManager.Instance` for the singleton. Do not cache `ActiveSave` across level loads; BONELAB replaces the object.

### 8.5 Content-prefab `Saveable` (limited)

Extended 1.2.1 supplies `SLZ.Marrow.Saveable` and `SLZ.Marrow.RegisteredSaveableInfo`, plus `IndependentSaver` and `SpawnableSaver` in the game dumps. A prefab can carry them, but:

- `UniqueId`, `BakedObjectPath`, `HashAlgorithm`, and `LastBaked` have private setters; only the game's bake/registration path or `CopyFrom` can populate them.
- `BonelabGameControl.RegisteredSaveables` is typed against the **Bonelab** pair, while Extended's dummy is the **Marrow** pair. A Marrow `Saveable` on a campaign level is likely ignored.
- No content mod in the 6,721 installed bundles shows a `Saveable` in a raw string scan; treat this as unproven, not impossible.

If you still try it: add `Saveable` and `IndependentSaver` to the prefab, assign `IndependentSaver.Saveable`, set `Saveable.Data` (public setter) from a companion component, call `IndependentSaver.UpdateSave()`, and verify in `MelonLoader\Latest.log` that the object is registered. Treat failure as expected, not a bug to patch around.

## 9. Safety, backup, recovery

### 9.1 Rules

| Do | Don't |
|---|---|
| Back up `Saves\` and `settings.json` before testing | Hand-edit `progression` / `unlocks` |
| Use helper APIs for `LevelState` | Assume `version: 16` means the schema is stable |
| Keep custom keys namespaced/versioned | Reuse `SLZ.Marrow.*` or `*_INVENTORY` keys |
| Write mod data under `persistentDataPath\YourMod` | Write into the game install directory |
| Save on transitions/quit | Call `TrySaveActiveSave` every frame (file explosion) |
| Verify JSON with `jq` / `ConvertFrom-Json` | Change `active_save_game` while the game is running |
| Restore whole files | “Repair” encrypted blobs |

### 9.2 Backup (PowerShell, game closed)

```powershell
$root  = Join-Path $env:USERPROFILE 'AppData\LocalLow\Stress Level Zero\BONELAB'
$stamp = Get-Date -Format 'yyyyMMdd.HHmmss'
Copy-Item (Join-Path $root 'Saves') (Join-Path $root "Saves.bak.$stamp") -Recurse
Copy-Item (Join-Path $root 'settings.json') (Join-Path $root "settings.bak.$stamp.json")
Get-ChildItem (Join-Path $root 'Saves') -Filter '*.save.json' |
    Sort-Object LastWriteTime -Descending | Select-Object -First 5 Name, Length, LastWriteTime
```

### 9.3 Recovery

1. Quit BONELAB completely; confirm no `BONELAB` process remains.
2. Copy the current broken file aside (never delete the only copy).
3. Pick the newest earlier `save_*.save.json` that parses. Validate the envelope with `jq . file` (PowerShell: `Get-Content file -Raw | ConvertFrom-Json`). The blobs are opaque, so validation only proves JSON structure.
4. Restore by either:
   - overwriting the broken file with the chosen file (keeps `active_save_game` unchanged), or
   - copying the chosen file to `Saves\restore.save.json` and setting `settings.json` → `active_save_game` to `restore.save.json` while the game is closed. `[INFERENCE]` the loader accepts any existing filename in that field.
5. If `settings.json` itself is broken: copy `settings.backup.json` over it. Delete `settings.temp.json` only after `settings.json` parses.
6. Start the game and check the newest file in `Saves\`; the game writes a fresh timestamped file on the next save.

Do not attempt to decrypt/re-encrypt `progression` unless you have recovered the exact algorithm and key; a wrong key silently produces a load failure or a reset.

### 9.4 Test loop

1. Enable `debug_settings.developer_mode` (edit while closed, or use the in-game debug menu).
2. Make a backup (9.2) and note the active filename.
3. Load a level; set one value through your mod; trigger a save (`SetProgress`, `JustSave`, or a level transition).
4. Quit; inspect the newest `save_*.save.json` with `jq` — envelope and `player_settings` should be valid; `progression` should still be Base64.
5. Reload the level and confirm the value; then restore the backup to prove rollback works.
6. For code mods, log `DataManager.ActiveSave != null`, the level key, and the helper return values; check `MelonLoader\Latest.log` for exceptions.

## 10. Gotchas

| Symptom / assumption | Reality |
|---|---|
| “Save is in the game folder” | PC saves are under `%LocalLow%\Stress Level Zero\BONELAB`; Quest uses the Android persistent data path |
| “`active_save_game` is a path” | It is a filename relative to `Saves\` |
| “Saving overwrites one file” | Each save creates `save_yyyyMMdd.HHmmss.save.json`; old files remain (25 timestamped + `slot_0` observed) |
| “`version: 16` guarantees schema” | Fields changed while version stayed 16 (`snap_enabled` removed, `mod_settings` removed) |
| “Progression is JSON I can patch” | It is an opaque Base64 ciphertext; edit only via APIs |
| “`Saveable` is in the SDK” | Not in SDK 1.2.0/1.2.1; only game types + Extended dummies |
| “Any `Saveable` registers” | Bonelab vs Marrow pairs are separate; `UniqueId` has a private setter |
| “`ActivateCheckpoints` works” | Type absent from current game metadata |
| “`DataManager` raises save events” | Current class exposes no `GameSaving`/`GameSaved` events |
| “`TryGetLevelValue(out int)` always works” | Values are `object`; a float-backed token can fail an int read |

## Verification notes

- `rg -n "Saveable|MarrowDataManager|IProgression|SaveData"` over SDK 1.2.0 `Scripts/` → no save-system types; confirms the official SDK cannot author saveables. [src: Scripts/]
- `ilspycmd -l c` + `-t` on `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Assembly-CSharp.dll` and `Il2CppSLZ.Marrow.dll` for `DataManager`, `Save`, `Settings`, `PlayerSettings`, `PlayerProgression`, `PlayerUnlocks`, `Saveable`, `RegisteredSaveableInfo`, `IndependentSaver`, `SpawnableSaver`, `ZoneCheckpoint`, `ResumePoint`, `BonelabGameControl`, `BonelabInternalGameControl`, `MarrowLevelManager`, `MarrowDataManager`, `SaveConverter`, `ProgressionHelper`, `ProgressionExtensions`, `BonelabProgressionHelper`, `GraphicsManager`, `GraphicsSettings`, `Arena_DataManager`. Confirmed signatures, fields, namespaces.
- Parsed the real save and settings with `jq`; keys, types, and the 29-key `player_settings` schema come from `[local: Saves/save_<timestamp>.save.json]` and `[local: settings.json]`. No file was modified.
- Base64-decoded `progression` (10,928 bytes) and `unlocks` (17,056 bytes): both multiples of 16, entropy ≈ 7.98 bits/byte, byte-identical across files whose `player_settings` differ (same progression content), indicating deterministic encryption; no managed key material found.
- Read game metadata strings (`global-metadata.dat`) for filenames, `yyyyMMdd.HHmmss`, `save_*.save.json`, `settings.backup.json`, `settings.temp.json`, `settings_mods.json`, reserved keys, guard messages, and the absence of `ActivateCheckpoints` / `DescentZoneProgression` / `SaveIndication`.
- Scanned 6,721 installed mod `.bundle` files with `rg -a` for `Saveable`, `BakedObjectPath`, `RegisteredSaveableInfo` → no hits. Read-only; Mods untouched.
- Checked LabFusion's `DataSaver`/`PersistentData` and real `Fusion\point_shop.dat` for the mod-owned-file pattern.
- No Unity Editor, game launch, or save write was performed.

## Open questions

- Exact cipher/mode/key for `progression` and `unlocks`; no key or Aes/Rijndael call site could be tied to the save path from managed metadata.
- `_cleanupOldestSaves()` threshold and whether it runs on every save, on boot, or only above a file count; 26 files were retained on this install.
- Whether any current system consumes `SLZ.Marrow.Saveable` (as opposed to `SLZ.Bonelab.Saveable`), and whether registration is automatic at scene bake/load.
- Unity-serialized field names for `Saveable` (backing fields vs `[field: SerializeField]`); the IL2CPP dump exposes only the five properties and their backing fields.
- Current role of `settings_mods.json`; the file was absent, though its name and an old `ModSettings` schema exist.
