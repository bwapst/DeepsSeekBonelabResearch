---
title: Editor tooling, validation, Addressables, pallet build and Backlot
applies_to: Marrow SDK 1.2.0 / 1.2.1 (clean source trees) / Backlot 1.2.0 / Extended 1.2.1 / BONELAB 1.744.58126
confidence: high (1.2.0 and 1.2.1 both verified against intact source trees)
last_verified: 2026-12-10
---

# Editor tooling, validation, Addressables, pallet build and Backlot

## TL;DR

- All editor code lives in asmdef `SLZ.Marrow.Editor`; only **10** `[MenuItem]` commands exist under the `Stress Level Zero/` top-level menu (plus `GameObject/MarrowSDK/*` creators). "Create Pallet", "Create Crate", "Pack Pallet", "Install Pallet" are **buttons inside inspectors/windows**, not menu items.
- Project validation is automatic: after every domain reload `MarrowProjectValidation` re-checks all rules ~1 s after load and **silently applies fixes** [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowProjectValidation.cs:48-60]. Rules come from two `[InitializeOnLoad]` classes.
- Pallet packing = `AddressablesManager.SetupAASettingsForPallet` → `PreparePallet` (build Addressables groups from crates) → `MarrowContentBuildScript` (Addressables `BuildPlayerContent`) → `BuiltPallets/<BuildTarget>/<barcode>/`.
- Output folder contains `<barcode>.pallet.json`, `catalog_<barcode>.json`, `catalog_<barcode>.hash`, `<barcode>_monoscripts.bundle`, `<barcode>_unitybuiltinshaders.bundle`, plus one subfolder per Addressables group holding `*.bundle` files (verified against a real installed mod).
- The SDK **never writes** `*.manifest`; that file is produced by the game/installer. Runtime reads `*.pallet.json` and `catalog_<name>.json`.
- Shipping pallets go to `Application.persistentDataPath/Mods` (= `C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`), **not** the install-folder `Mods` (which holds MelonLoader DLLs).
- Backlot 1.2.0 is **art only**: circuit static bases, 3 fixture meshes, 16 FBX, 288 grid prefabs, 45 materials, textures. No scenes, no prefabs with scripts other than `ImpactProperties`.
- Fixtures (button/switch/lever/slider/airlock) are DataCards delivered as *content* (barcodes `SLZ.Backlot.*`); Backlot ships the geometry those fixtures pin.
- 1.2.1 removes the AW Spawner window/overlay, upgrades UltEvents to v3, fixes `assetwarehouse.load/reload` and the SampleScene GUID; the rest of the build pipeline is byte-identical to 1.2.0 (`CHANGELOG.md:7-25`, verified by diff).

## 1. Menu and window entry points (SDK 1.2.0)

*Second column = `<file>:<line>`; editor files are under `Scripts/SLZ.Marrow.Editor/`, runtime files under `Scripts/SLZ.Marrow/`.*

| Menu path | Code | What it does |
|---|---|---|
| `Stress Level Zero/Void Tools/Asset Warehouse (1.2.0)` | `AssetWarehouseWindow.cs:765` | Main inventory window. Also opened by the toolbar icon [src: Scripts/SLZ.Marrow.Editor/AWToolbarButton.cs:63]. Hosts "Create Pallet", filters, author/tag pickers, reload. |
| `Stress Level Zero/Void Tools/Validate Marrow Project Settings` | `MarrowProjectValidationWindow.cs:22` | Lists failing rules with per-rule "Fix" and "Fix All". |
| `Stress Level Zero/Void Tools/DevMode` | `SLZ.Marrow/DevModeWindow.cs:15` | WebSocket console client (default `ws://127.0.0.1:50152/console`), sends `level.reload`, `assetwarehouse.reload <barcode>`, free-form commands. Requires in-game Mods → Settings → Developer Mode. [(wiki: DeveloperMode.md)] |
| `Stress Level Zero/Void Tools/Open Built Pallet Folder` | `AddressablesManager.cs:366` | Opens `BuiltPallets/<target>/<selected pallet barcode>`. |
| `Stress Level Zero/Void Tools/Texture Stream Settings` | `TextureStreamSettings.cs:37` | Editor window for the texture-streaming settings asset used at pack time. |
| `Stress Level Zero/Void Tools/AW Spawner Window` | `AWSpawnerEditorWin.cs:21` | **1.2.0 only**; removed in 1.2.1 (file absent there). Spawner-prefab generator UI. |
| `Stress Level Zero/LevelTools/Level Utilities (EXPERIMENTAL)` | `LevelUtilitiesEditorWin.cs:29` | Generates reflection probes, light probes and volumetrics from Zones / geometry / selection; also remove probes inside geometry. |
| `Stress Level Zero/LevelTools/Impact Properties Utilities` | `ImpactPropUtilsNewEditorWindow.cs:52` | Audits prefabs/selection for missing SurfaceDataCards / ImpactProperties and bulk-applies them. |
| `Stress Level Zero/MarrowSDK Documentation` | `SLZ.Marrow/SDKDocsEditorWin.cs:18` | In-editor docs browser (UXML + images under `Editor/SDKDocumentation`), search, links to wiki, buttons that open AW / create pallet [src: Scripts/SLZ.Marrow.Editor/SLZ.Marrow/SDKDocsEditorWin.cs:414]. |
| `Stress Level Zero/MarrowSDK Getting Started` | `SDKWelcomeEditorWin.cs:20` | First-run wizard: shows SDK version, locates BONELAB, opens AW. Auto-shows when the warehouse has zero working pallets [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/SDKWelcomeEditorWin.cs:31-45]. |

Non-menu windows / overlays:

- **Create Pallet** — `CreatePalletEditorWindow.ShowCreatePalletWindowEditor()` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CreatePalletEditorWindow.cs:19], invoked from AW [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AssetWarehouseWindow.cs:251]. Legacy duplicate: `PalletWizard` (`ScriptableWizard`). Creates `Pallet.CreatePallet(title, author)` asset at `Assets/_MarrowAssets/_Pallets/<barcode>/<file>` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletWizard.cs:27-42].
- **Create Crate** — `CreateCrateEditorWindow` (`CrateType`: SPAWNABLE/LEVEL/AVATAR/VFX, `CreateCrateEditorWindow.cs:14-31`). Legacy `CrateWizard` still reachable from `PalletEditor.cs:182` and self-describes as "OLD LEGACY WINDOW" [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:33].
- **Create Level Crate** — `CreateLevelCrateEditorWindow.ShowCreateLevelCrateWindowEditor()` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CreateLevelCrateEditorWindow.cs:35], from `PalletEditor.cs:170`.
- **Pallet Inspector** — `PalletEditor.cs`. Header buttons: New Crate (`:138`), Level Crate (`:170`), Avatar Crate (`:180`), New DataCard (`:201`), Pack Pallet (`:285`).
- **Crate Inspector** — `CrateEditor.cs` + per-type editors (`SpawnableCrateEditor`, `GameObjectCrateEditor`, `LevelCrateEditor`, `AvatarCrateEditor`).
- **Surface Painter** — SceneView overlay `SurfaceDataPainterOverlay` (`displayName: "Surface Painter"`), paints SurfaceDataCards onto colliders, has brush list + "missing ImpactProperties" audit.
- **Game Install Directory** — `GameInstallDirectoryEditorWindow` (title "Game Installation Locator"), opened from the welcome window or when a dependency needs BONELAB [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:401]. Probes Oculus + 3 Steam paths [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/GameInstallDirectoryEditorWindow.cs:209-214] and can scan all fixed drives. Result is saved to `Library/SDKPreferences.json` [src: Scripts/SLZ.Marrow/SLZ.MarrowEditor/SDKProjectPreferences.cs:20].
- **Import Pallet** — `ImportPalletWindow.LoadPalletFromFolder()`: file picker starting at `MarrowSDK.RuntimeModsPath`, unpacks and loads into the warehouse.

## 2. Validation subsystem

Two classes register rules into a static list; the window and the packer both consume it.

```csharp
[Serializable] public class MarrowValidationRule {
    public int order = 10; public string message;
    public Func<bool> Validate; public Action FixRule; public string fixMessage; }
```
`[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowProjectValidation.cs:14-21]`

Execution model:

| Hook | Behavior |
|---|---|
| `static MarrowProjectValidation()` | Subscribes `EditorApplication.update` to a one-shot waiter. |
| `WaitToDoInitialLoad` | Fires `InitialLoadValidate()` once, ~1 s after load (`:32-46`). |
| `InitialLoadValidate` | `if (!ValidateProject()) { GetIssues(); FixIssues(); }` — **auto-fix on load** (`:48-60`). |
| `ValidateProject()` | AND of every rule; exceptions logged, treated invalid (`:67-85`). |
| `GetIssues()` | Collects failing rules, sorts by `order` (`:87-111`). |
| `FixIssues()` | Runs `FixRule` for each with a progress bar (`:113-135`). |
| Packer | `PackPallet(pallet, …, checkValidation: true)` aborts and shows the window if invalid [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:25-31]. `PackPalletWithValidationAsync` waits for the window to close (`:39-75`). |

### 2.1 `MarrowGenericValidationRules` (all apply to the *project*, not the pallet)

`[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:38-147]`

| `message` | Condition enforced | Fix |
|---|---|---|
| Addressables must be initialized | `AddressableAssetSettingsDefaultObject.Settings != null` **and** `Assets/AddressableAssetsData/AddressableAssetSettings.asset` exists (`:38`) | `CreateAASettings(true)` + `ApplyPresetAASettings()` |
| Color space must be Linear | `PlayerSettings.colorSpace == Linear` (`:45`) | set Linear |
| Normal Map Encoding must be XYZ | Android normal-map encoding = XYZ (`:51`) | set XYZ |
| Lightmap Encoding Quality must be set to High | Standalone **and** Android = High (reflection on non-public `GetLightmapEncodingQualityForPlatformGroup`) (`:57`) | set both |
| Scripting Backend must be IL2CPP | selected build target group backend = IL2CPP (`:66`) | switch to IL2CPP |
| API Compatibility Level must be NET 4.6 | Standalone + Android = `.NET_4_6` (`:72`) | set both |
| Android Texture Compression Format must be ASTC | reflected `GetDefaultTextureCompressionFormat(Android) == 3` (`:79`) | set 3 |
| Graphics API must be DX11 for Windows, Vulkan for Android | exactly one API per target, non-default (`:85`) | set both |
| Layers must be setup properly for Marrow | `LayerMask.LayerToName(i)` equals the name of every `MarrowLayers` enum value (`:94`) | rewrites `ProjectSettings/TagManager.asset` layers and saves |

### 2.2 `MarrowSDKExternalValidationRules`

`[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSDKExternalValidationRules.cs:49-85]`

| `message` | Condition | Fix |
|---|---|---|
| Quality Settings incorrect | `QualitySettings.GetQualitySettings()` `DataEquals` the PC or Quest quality `Preset` (paths reflected from `SLZ.URPModResources.PlatformQualitySetter`) (`:51-66`) | `PlatformQualitySetter.OverrideQualitySettings(<target>)` |
| SLZ Shaders Not Found | `Directory.Exists("Assets/SLZShaders")` (`:77`) | reflectively calls `SLZ.URPModResources.ExtractAssets.ExtractShaders(true)` |

`MarrowValidationRules.cs` is an empty `#if false` stub — ignore it; it registers nothing.

Failure-handling: open the window (Fix All) or accept the silent auto-fix. Layer fix rewrites the tag manager, so a project with deliberate custom layers above index 8 will be modified.

## 3. Addressables layout, groups and schemas

`AddressablesManager` constants: `ProfilePalletID = "Pallet"`, `ProfileGamePalletID = "Game Pallet"`, settings asset name `AddressableAssetSettings` under `Assets/AddressableAssetsData` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AddressablesManager.cs:38-40].

Profile variables (from the SDK preset applied to every project). `[local: Bonerlabs/Assets/AddressableAssetsData/AddressableAssetSettings.asset:58-95]`

| Variable | Value | Resolves to |
|---|---|---|
| `PalletBuildPath` | `[SLZ.Marrow.MarrowSDK.BUILT_PALLETS_NAME]` | `BuiltPallets` (project root) |
| `Pallet.BuildPath` | `[PalletBuildPath]/[activeBuildTarget]/[PalletBarcode]` | `BuiltPallets/StandaloneWindows64/AUTHOR.PALLET` |
| `PalletLoadPath` | `PALLET_BARCODE:[PalletBarcode]:` | runtime token, not a disk path |
| `Pallet.LoadPath` | `[PalletLoadPath]` | same |
| `GameBuildPath` | `[Addressables.BuildPath]/[BuildTarget]` | `Library/com.unity.addressables/aa/<target>` |
| `Game Pallet.BuildPath` | `[GameBuildPath]` | same |
| `Game Pallet.LoadPath` | `[PalletLoadPath]` | same |

`ProfileValueForPallet` replaces `~PALLETBARCODE~` with `pallet.Barcode.ID` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AddressablesManager.cs:337-345]; `BUILT_PALLETS_NAME` and `RUNTIME_MODS_DIRECTORY_NAME="Mods"` are in `MarrowSDK.cs:33-37`.

Group topology:

| Group / template | Schemas | Purpose |
|---|---|---|
| `Pallets` (template `Pallets.asset`) | `PalletGroupSchema` only | Holds the `Pallet` asset(s); data-only, no bundles ([src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowContentBuildScript.cs:85-90] — no bundling schemas means json-only). `PalletGroupSchema.Pallet` is what identifies the pallet being built. |
| `<SanitizedTitle>_<CrateKind>s` (template `Packed Pallet Assets`) | `BundledAssetGroupSchema` + `ContentUpdateGroupSchema` + `PalletGroupSchema` | Created per scannable **type** by `SetupPalletGroup` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:197-223]. Custom build path = pallet build path, custom load path = pallet load path. |
| `Deduped` | created on demand | Created by `DeduperTool.Dedupe` when the `PackWithDedupe` pref is on [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/DeduperTool.cs:16,23]. |
| Default group | `BundledAssetGroupSchema` (GUID forced to `e4a20b55993a1fb40b1596966b14c9ae`) | `FixDefaultGroup` deletes/re-adds the schema, rewrites the `.meta` GUID text and applies a preset [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AddressablesManager.cs:243-280]. |

`PalletGroupSchema` is `[DisplayName("Pallet Settings")]` with two serialized refs: `Pallet` and `MarrowGame` (`UnityEditor.AddressableAssets.Settings.GroupSchemas/PalletGroupSchema.cs:12-40`). Exactly one must be set for a build: `MarrowGame` ⇒ game-content build, `Pallet` ⇒ user-pallet build [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowContentBuildScript.cs:44-83].

Settings creation: `CreateAASettings(true)` deletes `Assets/AddressableAssetsData` (folder + meta), creates a fresh settings object, removes Default & PlayerData groups, deletes data-builder/group/template folders, then re-applies the SDK preset [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AddressablesManager.cs:110-137]. **Destructive**: any custom group or profile edits are lost.

## 4. End-to-end pallet build

```
Pallet Inspector "Pack Pallet" -> "Pack for PC"/"Pack for Quest"
  PalletEditor.PackPalletWithValidation        (PalletEditor.cs:493)
    |  validates project; toggles SDKProjectPreferences.LoadMarrowGames off;
    |  EditorUserBuildSettings.SwitchActiveBuildTarget(target)  (PalletEditor.cs:521-524)
    v
  PalletPackerEditor.PackPallet                (PalletPackerEditor.cs:25)
    |
    +-- MarrowProjectValidation.ValidateProject  (abort + window on failure)
    +-- PreparePallet(pallet, generatePackedAssets:true, dedupe)
    |     SetupAASettingsForPallet  -> ClearGroups, preset, OverridePlayerVersion=barcode,
    |                                  BuildRemoteCatalog=true, custom shader/monoscript names,
    |                                  ensure "Pallets" group, custom build/load paths
    |     palletSchema.Pallet = pallet
    |     GeneratePackedAssets: pallet/crates/datacards ExportPackedAssets + GeneratePackedAssets
    |     PreparePalletInternal: SDKVersion bump, LevelCrate.ValidateSceneGUID,
    |                            add pallet to "Pallets", create per-crate-type groups,
    |                            add crate assets + packed assets by address
    |     [dedupe] DeduperTool.Dedupe(buildPath, loadPath, stripOptions)
    +-- PackPalletContent  -> temporarily set ActivePlayerDataBuilderIndex to
    |                         MarrowContentBuildScript, BuildPlayerContent(out result)
    v
  MarrowContentBuildScript.BuildDataImplementation   (MarrowContentBuildScript.cs:123)
     InitCachedBuildValues, ClearCachedData (deletes content build dir),
     collect pallets, GenerateBuildLayout=true,
     TextureStreamTool.ApplyTextureStreamingToAllTextures()
     -> base BuildDataImplementation -> ProcessGroupSchema per group
        PalletGroupSchema-only groups: write "<barcode>.pallet.json" (ProcessPalletDataSchema:93-115)
        bundled groups: normal Addressables bundle build
     -> DoBuild: base, then File.Delete(Library/.../catalog.json)  (:144-152)
```

Details that matter:

- `PreparePalletInternal` silently rewrites `pallet.SDKVersion` to `MarrowSDK.SDK_VERSION` and saves the asset [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:141-147].
- `LevelCrate.ValidateSceneGUID()` is called per level crate (`:150-156`); this is the call whose 1.2.1 fix relates to the SampleScene GUID changelog entry.
- Addresses are `SanitizeName`d and slash-joined: `"<CrateKind>/<Title>"` and `"<CrateKind>/<Title>/<packedSubTitle>"` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:275-290].
- Empty per-type groups whose name contains the barcode are removed (`:175-188`), so renaming/deleting crates cleans up groups.
- `PackPalletContent` restores the previous data-builder index afterwards (`:302-306`).
- The active builder in a fresh project is `MarrowContentBuildMode.asset` (index 4 of the six builders) `[local: Bonerlabs/Assets/AddressableAssetsData/AddressableAssetSettings.asset:167-175]`.

### 4.1 Output artifact layout

User pallet, PC target (paths project-relative):

```
BuiltPallets/
└── StandaloneWindows64/
    └── Author.PalletBarcode/
        ├── Author.PalletBarcode.pallet.json          # packed Pallet (crates, datacards, deps)
        ├── catalog_Author.PalletBarcode.json
        ├── catalog_Author.PalletBarcode.hash
        ├── Author.PalletBarcode_monoscripts.bundle
        ├── Author.PalletBarcode_unitybuiltinshaders.bundle
        └── <sanitizedTitle>_<crateKind>s/            # one dir per Addressables group
            └── <sanitizedAddress>.bundle
```
Verified against a real mod folder: `.../Mods/AirsoftDestroyer.PortalLab/` contains exactly `*.pallet.json`, `catalog_*.json`, `catalog_*.hash`, `*_monoscripts.bundle`, `*_unitybuiltinshaders.bundle`, and `portallab_levels_scenes_level/*.bundle` `[local: C:/Users/<USER>/AppData/LocalLow/Stress Level Zero/BONELAB/Mods]`.

Game-content build (`PalletGroupSchema.MarrowGame` set) instead writes to `Library/com.unity.addressables/aa/<BuildTarget>`, and the shipped game keeps that tree plus `MarrowGame.json` under `StreamingAssets/aa/<BuildTarget>` (the editor loader scans for exactly that shape, [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1204-1232]).

`MarrowGame.json` is serialized `MarrowSettings` (`gameTitle`, `gamePallets`, `standalonePallets`, player/being tags) read by `MarrowSettings.Unpack` [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:87-110]; unpack helper is `PalletPacker.TryUnpackMarrowGameJsonFromFile` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:203]. **The SDK cannot write it**: `MarrowSettings.Pack` / `ExportPackedAssets` are hollow stubs that log `Hollowed Method:` and throw `NotImplementedException` [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:75-85], so a MarrowGame.json can only come from SLZ-internal build tooling.

### 4.2 Install and runtime discovery

- `ModBuilder.InstallMod(builtFolder, gameModsFolder)` copies the folder recursively to `<Mods>/<barcode>` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ModBuilder.cs:54-97].
- Target folder: `GamePathDictionary` derives the game root as *grandparent of `Application.persistentDataPath`* + `Stress Level Zero/BONELAB`, then appends `Mods` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ModBuilder.cs:29-46]. In the editor that yields `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`.
- `Install Pallet` appears in the inspector only when the built folder exists and the active target is `StandaloneWindows64` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:336-360].
- Runtime discovery: `MarrowSDK.RuntimeModsPath` = `persistentDataPath/Mods` [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:71-90]. Pallets are located via `*.manifest` files, and the manifest's `palletPath`/`catalogPath` are used; catalog files are expected as `catalog_<name>.json` next to the pallet json (`AssetWarehouse.cs:191-205, 1327-1352`; `PalletManifest.cs:70-86`).
- The SDK's non-editor `LoadInitialPalletsAsync` body is empty; the shipped game supplies `LoadInitialPalletsAsync_Build`, `LoadPalletsFromModsFolderAsync`, `LoadInternalGamePallets`, `LoadGamePallets` `[game: Il2CppSLZ.Marrow.dll -t Il2CppSLZ.Marrow.Warehouse.AssetWarehouse]`.
- `.manifest` is never written by the SDK (no `manifest` string in `Scripts/SLZ.Marrow.Editor`); real manifests are JSON v2 objects with `palletBarcode`, `palletPath`, `catalogPath`, `version`, dates, `active` (`[local: .../Mods/Alrauna.AlraunasAvatarsLite.manifest]`).
- Distribution past the editor install — Forklift repositories, `repositories.txt`, downloads and update detection — is owned by [38-mod-distribution-and-repositories.md](38-mod-distribution-and-repositories.md) §4–§6.

## 5. Backlot 1.2.0

Package `com.stresslevelzero.marrow.backlot@1.2.0`, dependency `com.stresslevelzero.marrow.sdk: 1.2.0` (`package.json`). Registry has **no 1.2.1**; latest published is 1.2.0 [web: https://registry.stresslevelzero.com/com.stresslevelzero.marrow.backlot].

Contents (369 non-meta files, all under `Assets/`):

| Path | Count / names |
|---|---|
| `Assets/Circuits/Meshes/` | `buttonTowerShort.FBX`, `model_onOffleverBox.fbx`, `model_sliderSwitch.fbx` |
| `Assets/Circuits/Prefabs/Static Base/` | `frame_button_1x_static`, `frame_button_1_5x_static`, `frame_button_2x_static`, `frame_button_3x_static`, `frame_slider_static`, `frame_switch_static` (6 prefabs; each has a `SpawnPoint_*` child, mesh collider, `ImpactProperties` with `SLZ.Backlot.SurfaceDataCard.MetalPure`) |
| `Assets/Circuits/Materials/` | `mat_bigButton.mat`, `mat_sliderLever.mat` |
| `Assets/Circuits/Textures/` | `bigButton_{albedo,MAS,normal}.png`, `sliderLever_{albedo,MAS,normal}.png` |
| `Assets/CommonAssets/Textures/` | `SmoothConcrete_MAS_matte.png`, `SmoothConcrete_MAS_satin.png`, `SmoothConcrete_normal.tga`, `DetailMaps/`, `Proto/` |
| `Assets/Grid/Meshes/` | 16 FBX: `ModularGrid_{bases,curves,curves_extra,panels,pillars,planes,planes_goofy,planes_large,ramps,ramps_faces,ramp_corners,rooms,stairs}.fbx`, `concave_tube_45.fbx` |
| `Assets/Grid/Prefabs/` | 288 prefabs: `Grid_Bases` 8, `Grid_Corners` 21 (incl. `Extra/`), `Grid_Panels` 6, `Grid_Pillars` 5, `Grid_Ramps` 65, `Grid_Rooms` 1, `Grid_Walls` 176 |
| `Assets/Grid/Materials/GridColors/` + `GridGlowing/` | 43 `.mat` (`mat_grid_Grey_*`, `mat_grid_{Blue,Red,Orange,Teal_dark,…}`) |

Facts an agent must not get wrong:

- Backlot 1.2.0 ships **no scenes** and **no fixture logic**. The changelog line "Backlot Fixtures: Buttons, Switch, Lever, Slider, Airlock Door" (`CHANGELOG.md`, 1.2.0 section) refers to the fixture **DataCards** shipped as content, whose barcodes are `SLZ.Backlot.*` (evidence: prefabs reference `SLZ.Backlot.SurfaceDataCard.MetalPure` / `.Concrete`). The prefabs here are the cosmetic "static base" and are destructible-free art.
- Grid prefabs carry `BoxCollider`/`MeshCollider` and `ImpactProperties` with `SLZ.Backlot.SurfaceDataCard.Concrete` (424 references project-wide).
- `Fixture` is a `DataCard` subclass with `FixtureSpawnable` (SpawnableCrateReference), `StaticFixturePrefab` (MarrowAssetT<GameObject>) and `Decorators` (`List<MarrowMonoScript>`), asset extension `fxt` (`Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Fixture.cs:7-40`).
- Standalone Backlot (git URL, package version also 1.2.0) has **identical** asset folders; it exists for the Extended SDK, which cannot use the SLZ Backlot package [local: `marrow-research/extended/Marrow-ExtendedSDK-MAINTAINED/README.md:43`].

### 5.1 Level authoring flow with Backlot

1. Pallet inspector → **Level Crate** [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:170]. `CreateLevelCrateEditorWindow` validates title/pallet and barcode uniqueness, then:
   - index 0 ⇒ instantiate `Editor/Assets/Scene Template/Default Marrow SceneTemplate.scenetemplate` into `Assets/_MarrowAssets/Levels/<Title>.unity` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CreateLevelCrateEditorWindow.cs:90-104],
   - otherwise use the user-picked scene.
2. The template scene (`Editor/Assets/Scene Template/Marrow Template Scene.unity`) contains `Zone A`, `ZONES`, `Ground`, `Player Marker`, `Lighting`, `Directional Light`, `Light Probe Group`, `Reflection Probe`, `Volumetric`, `PostProcessing`. The template pipeline renames cloned dependencies to the scene name [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSceneTemplatePipeline.cs:14-46].
3. Build the level out of `Assets/Grid/Prefabs/**` (modular kit) + fixture static bases from `Assets/Circuits/Prefabs/Static Base/`.
4. Add fixtures by dragging the fixture DataCard from the Asset Warehouse into the scene (drag-drop also creates CrateSpawners) [(wiki: Fixtures.md)].
5. Split large levels with `SceneChunk` + the "Scene Chunks" SceneView overlay; a `LevelCrate` supports a root scene plus `Additional Persistent Scenes`, `Chunk Scenes` and `Editor Scenes` when `_multiScene` is on [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/LevelCrateEditor.cs:21-64].
6. Lighting: Level Utilities generates reflection/light probes and volumetrics; Surface Painter/Impact Properties Utilities apply `SurfaceDataCard`s.
7. Pack from the pallet inspector and install.

## 6. Version notes (1.2.1 / Extended)

- 1.2.1 changelog: UltEvents 3 upgrade + field access/helper/data-holder additions; fixes for UltEvents security, `assetwarehouse.load` / `assetwarehouse.reload` console commands, and the SampleScene GUID "not allowing it to reroll" (`CHANGELOG.md:7-25`).
- Re-verified against a clean 1.2.1 extraction (441 `.cs` files). Diffs that touch this slice:
  - `AWSpawnerEditorWin.cs` and `AWSpawnerOverlayToolbar.cs` are **deleted**, so the `Stress Level Zero/` menu has 9 items in 1.2.1 (was 10). The SDKDocs buttons that opened them are removed, and `CrateSpawnerEditor.cs` loses the block that auto-revealed the AW spawner overlay (1.2.0 `:330-349`).
  - `SLZ.Utilities/CrateDragHandler.cs` and `FixtureDragHandler.cs`: only leftover `Debug.Log("Case N")` / `Debug.Log("Fixture Case N")` lines removed — drag-drop behaviour is byte-identical otherwise.
  - `AssetWarehouse.cs`: manifest reload now passes `palletManifest.PalletPath` instead of the catalog's directory (`:840-842`), and catalog-path derivation is guarded — the blind `Replace("pallet.json", …)` became `if (Path.GetFileName(catalogPath) == "pallet.json")` + `Path.Combine` (`:1348`).
  - `LevelCrate.cs:63`: `CURSED_SCENE_GUID` changed `99c9720ab356a0642a771bea13969a05` → `9fc0d4010bbf28b4594072e72b8655ab`. `ValidateSceneGUID()` rewrites the `.meta` GUID of a level whose main scene carries that GUID and re-points `MainScene`, so 1.2.0 was rerolling the wrong scene GUID (the changelog's SampleScene fix).
  - `MarrowSDK.cs:24`: `SDK_VERSION` `"1.2.0"` → `"1.2.1"` (also changes the AW window title suffix and the version stamped into pallets on pack).
  - **Unchanged** (byte-identical): `AddressablesManager`, `MarrowContentBuildScript`, `PalletPackerEditor`, `PalletEditor`, `PalletGroupSchema`, `MarrowProjectValidation`, `MarrowGenericValidationRules`, `MarrowSDKExternalValidationRules`, `MarrowValidationRules` (still an empty `#if false` stub), `ModBuilder`, `DeduperTool`, `GameInstallDirectoryEditorWindow`, `CreateLevelCrateEditorWindow`, `CreatePalletEditorWindow`, `CrateWizard`, `PalletWizard`, `TextureStreamTool`, `LevelUtilitiesEditorWin`, `ImpactPropUtilsNewEditorWindow`, `LevelCrateEditor`, `MarrowSettings` (hollow `Pack`/`ExportPackedAssets` still present), `Pallet`, `PalletPacker`, `PalletManifest`.
- So the build/validation/Addressables pipeline described in §1–§4 is identical in 1.2.1; only the AW Spawner tools and the two `AssetWarehouse`/`LevelCrate` bug fixes differ.
- Extended SDK (`com.stresslevelzero.marrow.sdk.extended` 1.2.1, `MarrowSDKExt/package.json`) contains its own copy of the SDK scripts (`MarrowSDK.SDK_VERSION = "1.2.1"`) and must **not** be installed alongside the SLZ SDK/Backlot packages; Backlot content must come from the standalone Backlot git package [local: `marrow-research/extended/Marrow-ExtendedSDK-MAINTAINED/README.md:43`].

## 7. Recipes

**Pack a pallet from script (editor):**
```csharp
using SLZ.Marrow.Warehouse;
using SLZ.MarrowEditor;

// pallet must be in the "Pallets" group after this call
bool ok = PalletPackerEditor.PackPallet(pallet, out var result, dedupe: false);
if (!ok) { /* validation failed, window was shown */ }
else if (!string.IsNullOrEmpty(result.Error)) { /* Addressables build error */ }
```
`[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:25-37]`

**Find build output for a pallet:**
```csharp
string dir = AddressablesManager.EvaluateProfileValueBuildPathForPallet(
    pallet, AddressablesManager.ProfilePalletID);   // BuiltPallets/<target>/<barcode>
```

**Force a clean Addressables setup (destroys Asset/AddressableAssetsData):**
```csharp
AddressablesManager.CreateAASettings(force: true);
```

**Validate without opening the window:**
```csharp
bool valid = MarrowProjectValidation.ValidateProject();
var issues = new List<MarrowProjectValidation.MarrowValidationRule>();
MarrowProjectValidation.GetIssues(issues);
```

## 8. Failure modes

| Symptom | Cause | Fix |
|---|---|---|
| Pack button does nothing / validation window opens | Any of the 11 rules failing | "Fix All"; note IL2CPP + API level changes may need an editor restart |
| `MarrowContentBuildScript: FAILED, missing Pallets group` | Addressables never initialized, or groups cleared | Validate window → "Initialize Addressables" |
| `missing Pallets group schema` | "Pallets" group lost its `PalletGroupSchema` | Recreate via preset (validate fix) or add schema manually |
| `missing PalletGroupSchema MarrowGame or Pallet reference` | Neither field set on the Pallets group schema | Assign the pallet in the schema inspector |
| Built folder exists but contains an empty/0-byte `<barcode>.pallet.json` | `PalletPacker.ValidatePallet` failed (null barcode / empty Title or Author) | Fix pallet fields; re-pack |
| Mod loads but crates are missing in game | Crate has no resolvable `MainAsset.EditorAsset`; nothing added to a group | Assign the crate's main asset, re-pack, check `<group>/` folders |
| In-game model missing after enabling dedupe | `StripOptions.Models` strips all `.fbx/.obj`; `PartialAnimations` strips `@`-variants | Disable `PackWithDedupe` or use `StripOptions.None` |
| Level loads to the wrong/empty scene after upgrading | Level crate scene GUID stale (SampleScene GUID bug) | Open the LevelCrate, re-assign the scene; 1.2.1 addresses the GUID reroll |
| Pallet not visible in game after copying | Copied to the install-folder `Mods` (MelonLoader dir) instead of `persistentDataPath/Mods` | Copy to `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods\<barcode>` |
| `Cannot read pallet.json at …` at runtime | Manifest points to a missing/renamed `.pallet.json` | Ensure `<barcode>.pallet.json` sits next to `catalog_<barcode>.json`; reload warehouse |
| Catalog load fails / content unloads | Mismatch between `catalog_<contentName>.json` name and `OverridePlayerVersion`, or stale `catalog.json` in the build dir | Rebuild (build deletes `catalog.json`); don't hand-rename catalogs |
| Packing silently changed project settings | `InitialLoadValidate` auto-fix on domain reload | Expected; review layers/playersettings after first import |
| `Pallet Pack Error` dialog with exception text | Addressables build threw (bad group, unwritable path, failed target switch) | Read the console stack trace; fix the reported cause; re-pack |
| Game-content build with `MarrowGame` schema never emits `MarrowGame.json` | `MarrowSettings.Pack`/`ExportPackedAssets` are hollow in 1.2.0 (throw) | This path is for SLZ-internal game builds; the SDK can load such a build but cannot produce one |

## 9. Gotchas

- `AddressablesManager.CreateAASettings(force:true)` deletes the whole `AddressableAssetsData` folder; never call it casually from tooling.
- `FixDefaultGroup` rewrites a `.meta` file's GUID with a regex and re-imports it [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AddressablesManager.cs:262-276]. If the default group's bundled schema was customised, the delete/re-add silently drops it.
- `MarrowContentBuildScript.ClearCachedData` deletes the entire pallet output directory at the start of every build — do not point `Pallet.BuildPath` at a shared folder.
- The "Pallets" group must contain the `Pallet` asset as an Addressables entry; `ProcessPalletDataSchema` only writes json for entries whose `MainAssetType == typeof(Pallet)` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowContentBuildScript.cs:97-111].
- `TextureStreamTool.ApplyTextureStreamingToAllTextures()` mutates texture importers during the build [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowContentBuildScript.cs:137] — texture settings will show as changed after packing.
- Packing switches the active build target for real (and switches back), which can trigger a full reimport [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:519-536].
- `SDKProjectPreferences.LoadMarrowGames` is toggled off during packing and restored afterwards; a crash mid-pack leaves it off in `Library/SDKPreferences.json`.
- Backlot contains no fixture DataCards; referencing `SLZ.Backlot.*` barcodes in code only resolves when the corresponding pallet is loaded in the warehouse.

## Verification notes

- `sed`/`grep -n` over `Scripts/SLZ.Marrow.Editor/**` and `Scripts/SLZ.Marrow/**` (SDK 1.2.0): confirmed every menu path, rule message/condition, profile constant, method line and output-file name cited above.
- `diff -rq` + per-file `diff` of 1.2.0 vs the re-extracted clean `marrow-research/packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk` (441 `.cs` files): confirmed 1.2.1 deletes `AWSpawnerEditorWin.cs`/`AWSpawnerOverlayToolbar.cs`, drops the AW-spawner overlay hook from `CrateSpawnerEditor`/`SDKDocsEditorWin`, removes stray debug logs from the two drag handlers, changes the `AssetWarehouse` catalog/reload paths and the `LevelCrate.CURSED_SCENE_GUID` constant, bumps `SDK_VERSION`, and leaves every build/validation file byte-identical.
- `curl https://registry.stresslevelzero.com/com.stresslevelzero.marrow.backlot` and `.../marrow.sdk`: confirmed Backlot latest = 1.2.0 and SDK latest = 1.2.1.
- Inspected `N:\<BONELAB_INSTALL>` and `%LOCALAPPDATA%Low\Stress Level Zero\BONELAB\Mods`: confirmed the two distinct `Mods` folders, real mod layout (`*.pallet.json`, `catalog_*.json/.hash`, `*_monoscripts.bundle`, `*_unitybuiltinshaders.bundle`, per-group bundle dirs) and manifest JSON fields.
- `ilspycmd -t Il2CppSLZ.Marrow.Warehouse.AssetWarehouse Il2CppSLZ.Marrow.dll`: confirmed the game implements `LoadInitialPalletsAsync_Build`, `LoadPalletsFromModsFolderAsync`, `LoadInternalGamePallets`, `LoadGamePallets`, which the SDK leaves empty outside the editor.
- Enumerated Backlot 1.2.0 (`find`, `grep`): confirmed 288 grid prefabs, 45 materials, 16 FBX, 6 circuit static bases, and `SLZ.Backlot.SurfaceDataCard.{Concrete,MetalPure}` references; confirmed no scenes/scripts beyond `ImpactProperties`.
- Read wiki `BuildPallet.md`, `DeveloperMode.md`, `Fixtures.md` for the user-facing pack/install/DevMode flows.

## Open questions

- Whether BONELAB itself writes `*.manifest` when a pallet folder is dropped in `Mods` (IL2CPP method bodies are not decompilable with `ilspycmd`); manifests may be produced by the mod installer/BoneLib instead. [UNVERIFIED]
- Why `LevelCrate.CURSED_SCENE_GUID` points at that particular GUID (and what created scenes with it — likely the SDK's bundled SampleScene template) is not documented anywhere in the package; only the constant itself is verifiable.
