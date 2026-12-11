---
title: Quest/Android build pipeline, packing and performance
applies_to: Marrow SDK 1.2.0 / 1.2.1, Backlot 1.2.0, Extended 1.2.1, SLZ URP 8148.0.7-4, BONELAB 1.744.58126
confidence: high for SDK/URP/build facts; medium for device budgets (no headset measurements performed)
last_verified: 2026-12-11
---

# Quest/Android build pipeline, packing and performance

Path convention: `[local: .../X]` expands from `C:\Users\<USER>\Bonerlabs\Library\PackageCache` when `X` starts with a package name, and from the stated root otherwise.

This doc is the Quest axis of `04-editor-build-backlot.md`. It covers the Android player settings the SDK validates, what `Pack for Quest` actually does, the output/install layout, the rendering settings the SLZ URP fork applies on Android, and a profiling/budget checklist. Facts marked `[INFERENCE]` are derived; no headset benchmark was run for this doc.

## TL;DR

- Official toolchain is Unity `2021.3.16f1` with **Android Build Support + Android SDK & NDK Tools + OpenJDK** and **Windows Build Support (IL2CPP)** installed in Unity Hub `[wiki: ProjectSetup.md]`. Missing modules fail later with `Switching to Android:AndroidPlayer is disabled` `[local: marrow-research/extended/Marrow-ExtendedSDK-MAINTAINED/README.md:100-106]`.
- The SDK enforces ASTC (Android default texture format), Vulkan-only on Android, IL2CPP for the **selected** build target group, .NET 4.6 for both platforms, Linear color, XYZ normal maps, High lightmap encoding, Marrow layers, and URP quality presets `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:38-144]` `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSDKExternalValidationRules.cs:51-83]`.
- It does **not** enforce ARM64/ARMv7, Android min/target SDK, XR loader enablement, per-texture compression overrides, shader variant stripping, or managed stripping. Those are manual checks.
- `Pack for Quest` is a **validation + temporary target switch + Addressables build + switch back**, not an APK build. It writes pallet bundles to `BuiltPallets/Android/<barcode>/` `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:493-535]` `[local: Bonerlabs/Assets/AddressableAssetsData/AddressableAssetSettings.asset:78]`.
- Validation runs **before** the target switch, so Android-specific rules (IL2CPP, Vulkan, Quest quality preset) are evaluated against whatever target is currently active. Switch to Android first, then pack `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:512-524]`.
- The SDK's ASTC "Fix" invokes the reflected **getter** with two arguments instead of `SetDefaultTextureCompressionFormat`; the fix throws and is caught, so validation keeps failing `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:79-85]`. Set ASTC manually.
- Quest rendering preset: **HDR off, MSAA 1x, render scale 1.0, main-light shadows off, additional-light shadows off, 3 additional lights per object, shadow distance 10, SRP batcher on, dynamic batching on, no renderer features, no post-process data** `[local: .../com.unity.render-pipelines.universal@8148.0.7-4/Presets/QualitySettings/PipelineAsset - Quest.asset:27-59]` `[local: .../ForwardRenderer - Quest.asset:18-21]`.
- Android defaults to quality level 4 `Quest Performance` with a **512 MB** texture-streaming budget; a level 5 `Quest 3` profile uses **1280 MB** `[local: .../Presets/QualitySettings_Quest.preset:648-752,804-908,1120-1124]`.
- Meta's app memory limits are **4.4 GiB PSS** on Quest 2/Pro and **5.75 GiB PSS** on Quest 3/3S `[web: https://developers.meta.com/horizon/documentation/spatial-sdk/po-memory-ram]`. Minimum VR frame rate is 72 FPS = **13.9 ms/frame** `[web: https://developers.meta.com/horizon/documentation/native/android/po-perf-opt-mobile]`.
- Real PC pallet content is very bundle-fragmented: one installed weapon pack has **1324** `.bundle` files; all 88 installed mods total 19.53 GB / 6721 bundles, p95 bundle = 6.4 MB, p99 = 46.7 MB, max = 701.5 MB decimal (669 MiB). Quest builds are rebuilt per target, not converted `[local: AppData/LocalLow/Stress Level Zero/BONELAB/Mods]`.

## 1. Platform matrix and pinned versions

| Component | PC | Quest/Android | Source |
|---|---|---|---|
| Player target | `StandaloneWindows64` | `Android` | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:316-324]` |
| Graphics API | D3D11 only | Vulkan only | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:85-93]` |
| Scripting backend | IL2CPP | IL2CPP | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:66-71]` |
| API compatibility | .NET 4.6 | .NET 4.6 | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:72-78]` |
| Texture default | BC/DXT (Unity default) | ASTC (format id 3) | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:79-84]` |
| Color space | Linear | Linear | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:45-50]` |
| Normal maps | — | XYZ | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:51-56]` |
| Lightmaps | High | High | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:57-65]` |
| URP | SLZ fork `8148.0.7-4` | same fork | `[src: package.json]` |
| XR plugin | Oculus 4.0.0 / XR Management 4.2.1 | same | `[src: package.json]` |

The SDK package declares `com.unity.render-pipelines.universal: 8148.0.7-4`, `com.unity.xr.oculus: 4.0.0`, `com.unity.xr.management: 4.2.1`, Addressables `1.21.12`, and SLZ static batching `1.0.1` `[src: package.json]`. The URP package describes itself as `SLZ's modified URP` `[local: .../com.unity.render-pipelines.universal@8148.0.7-4/package.json:2-3]`. Do not "upgrade" it to stock URP 12.x.

What the local 2022.3 project shows (not a template for a supported Quest project, but useful evidence of unchecked settings):

- `AndroidTargetArchitectures: 1` — ARMv7 only, i.e. 32-bit; the SDK never touches this `[local: Bonerlabs/ProjectSettings/ProjectSettings.asset:260]`.
- `scriptingBackend` contains only `Standalone: 1`; Android has no IL2CPP override `[local: Bonerlabs/ProjectSettings/ProjectSettings.asset:747-748]`.
- `m_BuildTargetDefaultTextureCompressionFormat` Android is `3` (ASTC), but `m_BuildTargetGraphicsAPIs`/quality settings are not proof that a Quest preset was applied `[local: Bonerlabs/ProjectSettings/ProjectSettings.asset:484-486]`.

`[INFERENCE]` A project can therefore pass the editor's icon "ready" state and still be 32-bit, Mono-on-Android, and using the wrong quality preset, because the SDK validator checks only the eleven rules in §2.

## 2. Validation rules that govern Quest builds

`MarrowProjectValidation` runs all rules after every domain reload and silently runs each failing rule's `FixRule` about 1 s after load `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowProjectValidation.cs:31-60]`. `Pack for Quest` separately calls `ValidateProject()` and aborts to the validation window on any failure `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:512-516]`.

### 2.1 Generic rules

| Rule message | Scope | Enforced value | Fix | Quest gotcha |
|---|---|---|---|---|
| `Addressables must be initialized` | Project | Settings object + `AddressableAssetSettings.asset` exist | recreate Addressables settings | destructive to custom groups `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:38-45]` |
| `Color space must be Linear` | Project | `PlayerSettings.colorSpace == Linear` | set Linear | wrong color/GI if skipped `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:45-50]` |
| `Normal Map Encoding must be XYZ` | Android | `GetNormalMapEncoding(Android) == XYZ` | set Android XYZ | tangent-space mismatch on Quest `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:51-56]` |
| `Lightmap Encoding Quality must be set to High` | Standalone **and** Android | both = High (reflected API) | set both | only checks encoding, not lightmap memory `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:57-65]` |
| `Scripting Backend must be IL2CPP` | **selected** target group | `GetScriptingBackend(selectedBuildTargetGroup) == IL2CPP` | set selected group | does not prove Android is IL2CPP when PC is selected `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:66-71]` |
| `API Compatibility Level must be NET 4.6` | Standalone + Android | both = `.NET_4_6` | set both | — `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:72-78]` |
| `Android Texture Compression Format must be ASTC` | Android default | reflected `GetDefaultTextureCompressionFormat(Android) == 3` | **bug: calls the getter** | fix fails; set manually `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:79-85]` |
| `Graphics API must be DX11 for Windows, Vulkan for Android` | Both | exactly one API per target; D3D11 / Vulkan | set both arrays | disables GLES fallback `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:85-93]` |
| `Layers must be setup properly for Marrow` | Project | every `MarrowLayers` index equals its enum name | rewrite `TagManager.asset` | overwrites custom layer names `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:94-144]` |
| `Quality Settings incorrect` | **active** target only | current `QualitySettings` equals PC or Quest preset | `PlatformQualitySetter.OverrideQualitySettings(target)` | PC-active validation never checks the Quest preset `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSDKExternalValidationRules.cs:51-77]` |
| `SLZ Shaders Not Found` | Project | `Assets/SLZShaders` exists | extract from URP package | missing folder = pink SLZ materials `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSDKExternalValidationRules.cs:77-83]` |

The ASTC fix bug is exact: `FixRule` calls `getDefaultTextureCompressionFormatMethod.Invoke(null, new object[] { BuildTargetGroup.Android, 3 })`; the field `setDefaultTextureCompressionFormatMethod` exists but is only assigned, never used `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:26] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:79-85] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:154-156]`. `FixIssues` catches the resulting exception and logs it `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowProjectValidation.cs:113-135]`, so the rule remains red.

### 2.2 Rules that do not exist (manual Quest checklist)

There is no SDK rule for any of these:

- `AndroidTargetArchitectures` / ARM64 (`[INFERENCE]` from the complete rule list above).
- Android minimum/target SDK level (`AndroidMinSdkVersion: 22` in the local project `[local: Bonerlabs/ProjectSettings/ProjectSettings.asset:171-172]`).
- Oculus XR loader enabled (package present but loader can be off).
- Per-texture Android compression overrides (`ASTC 4x4` vs `6x6`, or a forced ETC2/DXT override).
- Texture streaming enablement or Read/Write state (the packer mutates these; §6).
- Shader variant stripping (`m_StripUnusedVariants`) and Always Included Shaders.
- Managed stripping level, IL2CPP code generation, or development-build flags.

## 3. `Pack for Quest`: exact flow

Button: `Pack for Quest` → `PackPalletWithValidation(pallet, BuildTargetGroup.Android, BuildTarget.Android, dedupe)` `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:322-324]`.

```
PackPalletWithValidation
  ├─ load SDKProjectPreferences; if LoadMarrowGames: turn off + reload warehouse
  ├─ MarrowProjectValidation.ValidateProject()          # runs under CURRENT target
  │    └─ fail -> show validation window, return
  ├─ save currentTargetGroup/currentTarget
  ├─ if activeTarget != Android: SwitchActiveBuildTarget(Android, Android)
  ├─ PalletPackerEditor.PackPallet(..., checkValidation:false)
  │    ├─ SetupAASettingsForPallet
  │    │    ClearGroups; ApplyPresetAASettings; FixDefaultGroup
  │    │    OverridePlayerVersion = <barcode>
  │    │    BuildRemoteCatalog = true
  │    │    ShaderBundleNaming/CustomNaming = <barcode>
  │    │    MonoScriptBundleNaming/CustomNaming = <barcode>
  │    ├─ PreparePallet: GeneratePackedAssets, SDKVersion bump, LevelCrate.ValidateSceneGUID
  │    ├─ per-crate-type Addressables groups
  │    └─ PackPalletContent -> MarrowContentBuildScript
  │         ├─ TextureStreamTool.ApplyTextureStreamingToAllTextures()
  │         ├─ base Addressables BuildPlayerContent (active target = Android)
  │         └─ delete Library/.../catalog.json
  └─ SwitchActiveBuildTarget(original target)           # skipped if an exception escapes
```

Citations: preferences/validation/switch `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:493-535]`; AA settings `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AddressablesManager.cs:140-204]`; texture-stream call `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowContentBuildScript.cs:130-142]`; group creation `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:197-223]`.

### 3.1 Output layout

The profile value is `[PalletBuildPath]/[UnityEditor.EditorUserBuildSettings.activeBuildTarget]/[PalletBarcode]` `[local: Bonerlabs/Assets/AddressableAssetsData/AddressableAssetSettings.asset:60,78,108]`, and `PalletBuildPath` resolves to `BuiltPallets` `[src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:37]`. Therefore:

```
BuiltPallets/
├── StandaloneWindows64/
│   └── Author.PalletBarcode/          # PC, D3D11, BC/DXT
└── Android/
    └── Author.PalletBarcode/          # Quest, Vulkan, ASTC
        ├── Author.PalletBarcode.pallet.json
        ├── catalog_Author.PalletBarcode.json
        ├── catalog_Author.PalletBarcode.hash
        ├── Author.PalletBarcode_monoscripts.bundle
        ├── Author.PalletBarcode_unitybuiltinshaders.bundle
        ├── <sanitized group dir>/        # e.g. portallab_levels_scenes_level
        │   └── <sanitized asset>.bundle
        ├── <sanitized group dir>/        # e.g. portallab_spawnables_assets_spawnable
        └── <sanitized group dir>/
```

Verified against a real PC install: `AirsoftDestroyer.PortalLab` contains exactly `*.pallet.json`, `catalog_*.json`, `catalog_*.hash`, `*_monoscripts.bundle`, `*_unitybuiltinshaders.bundle`, plus `portallab_levels_scenes_level/`, `portallab_spawnables_assets_previewmesh/`, `portallab_spawnables_assets_spawnable/` `[local: AppData/LocalLow/Stress Level Zero/BONELAB/Mods/AirsoftDestroyer.PortalLab]`.

`<barcode>.pallet.json` is written by `PalletPacker.PackAndSaveToJson` from the `Pallets` group's `PalletGroupSchema` `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowContentBuildScript.cs:93-115]`.

### 3.2 What changes between the PC and Android folders

| Aspect | PC | Quest/Android | Evidence |
|---|---|---|---|
| Build target token | `StandaloneWindows64` | `Android` | profile line above |
| Shader bytecode | D3D11/DXBC | Vulkan/SPIR-V | Unity target compilation; URP asset |
| Default texture format | BC/DXT | ASTC | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:79-84]` |
| Texture import result | PC platform override | Android platform override | Unity importer semantics `[web: https://docs.unity.com/en-us/engine/6000.6/manual/materials-and-shaders/textures/textures-getting-started/texture-compression-formats/texture-choose-format-by-platform]` |
| `_unitybuiltinshaders.bundle` | D3D11 variants | Vulkan variants | target-dependent |
| Catalog JSON schema | identical (`m_LocatorId`, `m_InternalIds`, key/bucket/entry blobs) | identical | sampled real PC catalog `[local: .../catalog_AirsoftDestroyer.PortalLab.json]` |
| Bundle names | `<group>/<asset>.bundle` | same relative naming | real mod folder |
| Bundle compression | LZ4HC blocks (`UnityFS` flag 0x243) | same Addressables schema `m_Compression: 1` (LZ4) | `[local: .../AirsoftDestroyer.PortalLab/portallab_levels_scenes_level/testchamber_15.bundle]`; `[src: Editor/AA/Presets/DefaultLocalGroupBundledAssetGroupSchema.preset:37-38]` |
| Install UI | `Install Pallet` only when active target is `StandaloneWindows64` | no install button; copy manually | `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:336-360]` |

The `.pallet.json` itself has no platform field: the sampled file starts with `barcode`, `title`, `author`, `version`, `sdkVersion`, `crates` `[local: .../AirsoftDestroyer.PortalLab.pallet.json]`. Platform specificity lives entirely in the catalog + bundles.

`[UNVERIFIED]` Whether an Android catalog built on Windows stores bundle paths with `\` or `/` in `m_InternalIds`; the sampled PC catalog uses `PALLET_BARCODE:<barcode>:\<relative>/<bundle>` (backslashes). The game's Android path uses a `UnityWebRequest`-based unpack (`PalletPacker+<UnpackJsonFromFileAndroid>`) `[game: Il2CppSLZ.Marrow.dll: Il2CppSLZ.Marrow.Warehouse.PalletPacker]`, so it likely normalizes, but this was not tested.

### 3.3 Installing on a Quest

There is no `Install Pallet` button for Android (condition is `activeBuildTarget == StandaloneWindows64` `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:344-353]`). Copy the generated `<barcode>` folder into the game's persistent data path:

```
This PC\Quest 3\Internal shared storage\Android\data\com.StressLevelZero.BONELAB\files\Mods\<barcode>\
```

The wiki gives the same path for Quest 2 as `This PC\Quest 2\Internal shared storage\Android\data\com.StressLevelZero.BONELAB\files\Mods` `[wiki: BuildPallet.md]`. With adb:

```bat
adb push BuiltPallets\Android\Author.PalletBarcode /sdcard/Android/data/com.StressLevelZero.BONELAB/files/Mods/
adb shell am force-stop com.StressLevelZero.BONELAB
adb shell monkey -p com.StressLevelZero.BONELAB 1
```

`Application.persistentDataPath` is the root the SDK uses; `MarrowSDK.RuntimeModsPath = persistentDataPath/Mods` `[src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:71-90]`. Do **not** copy pallets into the install-folder `Mods` on PC or a MelonLoader `Mods` folder on Quest; those are different pipelines.

## 4. Quest rendering configuration (SLZ URP fork)

The Quest preset is a `Preset` applied to `ProjectSettings/QualitySettings.asset` by `SLZ.URPModResources.PlatformQualitySetter.OverrideQualitySettings(BuildTarget.Android)` (the preset path itself is read via reflection) `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSDKExternalValidationRules.cs:51-77]`. The preset paths are `Packages/com.unity.render-pipelines.universal/Presets/QualitySettings_Quest.preset` and `..._PC.preset` `[local: .../URP@8148.0.7-4/ModResources/PlatformQualitySetter.cs:15-31]`.

### 4.1 Actual values in the Quest assets

`PipelineAsset - Quest.asset` (the URP asset the Quest quality level points at):

| Setting | Value | Meaning |
|---|---|---|
| `m_SupportsHDR` | `0` | no HDR render target |
| `m_MSAA` | `1` | 1x (off) |
| `m_RenderScale` | `1` | native per-eye resolution |
| `m_MainLightShadowsSupported` | `0` | no main-light shadow map |
| `m_AdditionalLightsRenderingMode` | `2` | per-pixel additional lights |
| `m_AdditionalLightsPerObjectLimit` | `3` | max 3 per object |
| `m_AdditionalLightShadowsSupported` | `0` | no additional-light shadows |
| `m_ShadowDistance` | `10` | only relevant if shadows are re-enabled |
| `m_UseSRPBatcher` | `1` | SRP batcher on |
| `m_SupportsDynamicBatching` | `1` | dynamic batching on |
| `m_ShaderVariantLogLevel` | `2` | log variants at build |
| `m_ColorGradingLutSize` | `32` | small LUT |

`[local: .../Presets/QualitySettings/PipelineAsset - Quest.asset:27-72]`

`ForwardRenderer - Quest.asset`:

- `m_RendererFeatures: []` — no renderer features (the PC renderer has one) `[local: .../ForwardRenderer - Quest.asset:18]` vs `[local: .../ForwardRenderer - PC.asset:18-20]`.
- `postProcessData: {fileID: 0}` — no post-process data asset. `[INFERENCE]` URP post-processing (bloom, tonemap, color grading, vignette, DoF) is therefore not active under this renderer; verify in the actual level before relying on post FX on Quest. `[local: .../ForwardRenderer - Quest.asset:21]`.
- `m_DepthPrimingMode: 0`, `m_RenderingMode: 0` (Forward), `m_UseNativeRenderPass: 0` `[local: .../ForwardRenderer - Quest.asset:20,64-65]`.

Quest quality level 4 (`Quest Performance`):

| Setting | Value |
|---|---|
| skin weights | `4` bones |
| anti-aliasing | `0` |
| vSync | `0` |
| texture streaming budget | `512` MB |
| max mip reduction | `5` |
| streaming renderers/frame | `512` |
| async upload buffer | `32` MB |
| particle raycast budget | `512` |
| realtime reflection probes | `0` |
| LOD bias | `1` |

`[local: .../Presets/QualitySettings_Quest.preset:648-776]`

Android's per-platform default quality is index **4**; a level **5 `Quest 3`** profile exists with a **1280 MB** streaming budget `[local: .../QualitySettings_Quest.preset:804-908,1120-1124]`. The preset's `m_CurrentQuality: 5` is the serialized current level in the shared asset, not Android's per-platform default `[local: .../QualitySettings_Quest.preset:16-18]`.

### 4.2 Lighting and volumetrics budget

- Quest has **no shadow maps** in the default preset. A level that "needs" shadows must either use baked lighting or accept that the Quest build will look different; re-enabling shadows costs a depth pass + sampling and is not the SDK default.
- Real-time reflection probes are off (`realtimeReflectionProbes: 0`), so rely on baked reflection probes.
- `VolumetricRendering` is a **MonoBehaviour**, not a renderer feature `[local: .../Runtime/Volumetrics/VolumetricRendering.cs:52]`. It allocates:
  - Froxel A + B: `128×128×64` RGBA16F = **8 MiB each** (16 MiB).
  - Stereo integration buffer: `256×128×64` RGBA16F = **16 MiB**.
  - Four clipmap 3D textures: `128³` RGBA16F = **16 MiB each** (64 MiB).
  - Total ≈ **96 MiB VRAM** before blur buffers (Gaussian blur adds two more froxel-sized buffers) `[local: .../Runtime/Volumetrics/VolumetricRendering.cs:583-607,814-833]`.
- The source even comments `//Ugh... extra android buffer mess` above the second froxel buffer, confirming Android needs the extra buffer `[local: .../Runtime/Volumetrics/VolumetricRendering.cs:596-600]`.
- If a scene has no volumetric volumes, the component disables itself and logs `No Volumetric volumes in <scene>. Disabling froxel rendering.` — empty volumetrics cost nothing `[local: .../Runtime/Volumetrics/VolumetricRendering.cs:477-486]`.
- Per-platform settings exist at runtime: `VolumetricPlatformSwitch.VolumetricSettingsAndroid/PC` (`VolumetricData`) and `GraphicsManager.QuestVolumetricRenderingSettings/PCVolumetricRenderingSettings` `[local: marrow-research/extended/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/SLZ/Bonelab/VolumetricPlatformSwitch.cs:7-13]` `[local: .../SaveData/GraphicsManager.cs:29-32]`. Lower `FroxelWidth/Height/DepthResolution` and `ClipMapResolution` on Android via the Android data asset.
- `Volumetrics` volume defaults: `FogViewDistance 50`, `MaxRenderDistance 50`, mip fog near/far, `GlobalStaticLightMultiplier 1` `[local: .../Runtime/Overrides/Volumetrics.cs:29-53]`. Long fog distances/froxel ranges are fill and compute cost.

### 4.3 Sky, shaders and variants

- Unity's default skybox is intentionally disabled in BONELAB; the replacement is the `BonelabSky` prefab (single huge triangle, `SLZ/Sky With Fog` shader) `[local: .../SLZShaders~/BonelabSky/README.txt]`.
- `Sky_Far.shader` has `#pragma exclude_renderers gles` `[local: .../BonelabSky/shaders/Sky_Far.shader:28]`. Vulkan is fine; a GLES fallback would not compile the sky shader. This is one concrete "black sky" path.
- The prefab must not have Occluder/Occludee Static enabled, and must use the included `Sky_Mesh`; the shader expects that mesh `[local: .../BonelabSky/README.txt]`.
- The shader folder is copied into `Assets/SLZShaders` by `SLZ.URPModResources.ExtractAssets.ExtractShaders(true)`; the validator only checks `Directory.Exists("Assets/SLZShaders")` `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSDKExternalValidationRules.cs:77-83]` `[local: .../ModResources/ExtractAssets.cs:15-52]`. If materials reference SLZ shaders without this folder, they render pink.
- URP variant stripping is **on** in the local project: `m_StripUnusedVariants: 1` `[local: Bonerlabs/Assets/UniversalRenderPipelineGlobalSettings.asset:26]`. URP's preprocessor reads this flag and strips variants for disabled features `[local: .../URP@8148.0.7-4/Editor/ShaderPreprocessor.cs:359,513,637]`.
- Practical consequence: a shader variant that depends on a feature disabled in the URP asset (e.g. a keyword you only enable at runtime) can be stripped from a Quest build. Keep the feature enabled in the asset, put the shader in Always Included Shaders, or add a ShaderVariantCollection/prewarm path.
- The game has a Quest-specific shader prewarm mechanism: `ShaderPrewarmOnStart` serializes `shaderPrewarmQuest`, `variantCollectionQuest`, `shaderPrewarmPC`, `variantCollectionPC` and runs a warmup pass `[local: .../ShaderPrewarmOnStart.cs:76-82]`. Related runtime native check: `SLZQuestNative.IsVkPSOCacheValid()` `[game: Assembly-CSharp.dll: SLZ.Bonelab.SLZQuestNative]`. `[INFERENCE]` first launch after install/update pays Vulkan pipeline-cache compilation; subsequent launches are faster.

## 5. Static batching, LODs, materials and draw calls

- SLZ ships a custom static-batching package (`com.stresslevelzero.static-batching 1.0.1`) that reimplements Unity static batching. At build it collects `MeshRenderer`s with `StaticEditorFlags.BatchingStatic`, skips `UInt32` index meshes unless `allow32bitIdx`, sorts renderers spatially, and generates combined meshes per build target `[local: .../static-batching@1.0.1/editor/ReplaceStaticBatching.cs:18-97]`. Mark level geometry **Batching Static**; unmarked renderers stay individual draw calls.
- It has per-platform settings (`SBSettingsSO.platformOverrideSettings`) keyed by build target `[local: .../static-batching@1.0.1/editor/SBSettingsSO.cs:10-92]`, so PC and Quest can use different combination thresholds.
- Static batching does not help skinned meshes, particles, or dynamically spawned props. Those dominate BONELAB scenes.
- SRP batcher is on (`m_UseSRPBatcher: 1`) `[local: .../PipelineAsset - Quest.asset:58]`. SRP batcher batches by shader variant; many unique materials on the same shader are cheap, but each unique shader/variant breaks the batch. Do not call `renderer.material` at runtime (clones a material and a variant).
- LOD bias is `1`, max LOD level `0` `[local: .../QualitySettings_Quest.preset:736-740]`. Authored `LODGroup`s therefore switch at normal distances. The SDK includes UnityMeshSimplifier and `MeshCroncher`, but `MeshCroncher` is used for **crate preview meshes**, not runtime LODs `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:134-136]`.
- The Quest renderer has **no renderer features**, so any PC-only feature (screen-space AO, decals, custom passes) is absent on Quest `[local: .../ForwardRenderer - Quest.asset:18]`. `[INFERENCE]` design levels so they do not depend on those effects for readability.
- Expected draw-call guidance (not an SLZ-published number; `[INFERENCE]` from Quest preset + common VR practice): keep opaque+transparent batches per eye in the low hundreds, prefer a small shader set, and treat >500 batches as a red flag. Measure with the Unity Profiler (`Batches`, `SetPass Calls`) and Frame Debugger, not by eyeballing.

## 6. Textures, streaming, mipmaps, compression and bundles

### 6.1 What the packer does to textures

`MarrowContentBuildScript.BuildDataImplementation` calls `TextureStreamTool.ApplyTextureStreamingToAllTextures()` **on every pack** `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowContentBuildScript.cs:139]`. For each `TextureImporter` it:

| Condition | Action |
|---|---|
| Type is `Sprite` | streaming disabled |
| Path contains `/Editor/` or `/Resources/` | streaming disabled |
| Path starts with `Packages` and `forcePackages == false` | streaming state left as-is, marked `Package` |
| `mipmapEnabled == false` | streaming disabled |
| GUID is in `TextureStreamSettings.textureStreamingPreventionGuids` | streaming disabled, `prevented` |
| `isReadable == true` and not a package | **sets `isReadable = false`** |
| Otherwise | enables `streamingMipmaps` |

`[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamTool.cs:234-350]`

Two sharp edges:

1. **Read/Write is force-disabled at pack time**, even for textures explicitly "prevented" from streaming `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamTool.cs:288-295]`. Content that calls `GetPixels`, `EncodeToPNG`, or reads a texture on the CPU will break after packing. Only textures under `Packages/` are exempt from the `isReadable` strip; `Resources`/`Editor` folders merely disable mip streaming, so a runtime-read texture there is still stripped and must stay out of pallets.
2. Assets under `Packages/` are skipped unless `forcePackages` is used `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamTool.cs:267-273]`. The sampled Backlot textures already set `streamingMipmaps: 1`, so this is usually harmless `[local: .../com.stresslevelzero.marrow.backlot@1.2.0/Assets/Circuits/Textures/bigButton_albedo.png.meta:26]`, but third-party package textures may be fully resident.

`TextureStreamSettings` lives at `Assets/_MarrowAssets/Settings/TextureStreamSettings.asset` and has a `Stress Level Zero/Void Tools/Texture Stream Settings` window for analyze/apply/prevent `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamSettings.cs:12-45]` `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamSettingsEditor.cs:10-64]`.

### 6.2 Texture memory math for Quest

ASTC is 8 bits/pixel at 4x4, 3.56 bits/pixel at 6x6, 2 bits/pixel at 8x8, down to 0.89 bits/pixel at 12x12 `[web: https://docs.unity.com/en-us/engine/6000.6/manual/materials-and-shaders/textures/textures-getting-started/texture-compression-formats/texture-choose-format-by-platform]`.

| Texture | ASTC 4x4 | ASTC 6x6 | ASTC 8x8 |
|---|---|---|---|
| 1024×1024 | 1 MiB | ~0.44 MiB | ~0.25 MiB |
| 2048×2048 | 4 MiB | ~1.78 MiB | ~1 MiB |
| 4096×4096 | 16 MiB | ~7.1 MiB | ~4 MiB |

Add ~33% for the full mip chain. Streaming with a 512 MB budget does not cap *total* texture memory; it caps the streamed mip pool and evicts to the budget. Textures that cannot stream (sprites, `Resources`, no mipmaps) are always resident.

### 6.3 Bundle compression and fragmentation (measured on PC installs)

- Addressables schema `m_Compression: 1` (LZ4) `[src: Editor/AA/Presets/DefaultLocalGroupBundledAssetGroupSchema.preset:37-38]`. The `Packed Pallet Assets` template used for pallet groups sets `m_BundleMode: 1` (PackSeparately, one bundle per addressable asset), unlike the `Default Local Group` schema which is `0` (PackTogether) `[src: Editor/AA/AssetGroupTemplates/Packed Pallet Assets.asset:17,40]` `[src: Editor/AA/Presets/DefaultLocalGroupBundledAssetGroupSchema.preset:115-118]`. This is why installed pallets contain hundreds/thousands of small bundles.
- Sampled real bundles use the `UnityFS` header with `2021.3.16f1` and flags `0x243` (LZ4HC blocks); e.g. the 54 MB PortalLab level bundle `[local: .../portallab_levels_scenes_level/testchamber_15.bundle]`.
- Fragment counts are high because of `PackSeparately`: `CyberBlue.LowPolyWeaponPack` = **1324** bundles, `CyberBlue.FodderFirearms` = **829**, `Rexmeck.WeaponPackLT` = **745**, `OskSir.HalfLifePack` = **588** `[local: AppData/LocalLow/Stress Level Zero/BONELAB/Mods]`.
- Size distribution (all 6721 installed PC bundles): total **19.53 GB**, median **0.02 MB**, p90 **3.09 MB**, p95 **6.41 MB**, p99 **46.69 MB**, max **701.5 MB decimal / 669 MiB** (a level scene bundle) `[local: .../Mods]`.
- Levels are the size outliers: `AtmosphericHouse` day/night 669/637 MiB (≈701/668 MB decimal), `CounterStrike2PoolDay` 656 MiB, `Caverntown` 629 MiB, `MidnightPenthouse` 491 MiB `[local: .../Mods]`. Sampled avatars are 15–20 MB per bundle; weapon packs are many small bundles.
- `[INFERENCE]` Quest bundles are rebuilt from source with ASTC and SPIR-V, so their sizes are not a fixed ratio of the PC numbers. Measure `BuiltPallets/Android` directly; do not estimate Quest download size from a PC pack.

### 6.4 Reducing Quest I/O and load time

- Fewer, larger bundles reduce file-open and catalog overhead; the SDK's per-asset `PackSeparately` default fights this. Do not edit the Addressables templates casually, but do avoid thousands of tiny addressable assets in one pallet.
- Keep level bundles under a few hundred MB where possible; the largest installed PC level bundles are 400–670 MB and are the slowest loads `[INFERENCE]`.
- Prefer one material/shader family per prop; texture atlases reduce both material count and bundle count.
- Every bundle must be read from Android shared storage (`/sdcard/...`, not APK-internal `StreamingAssets`), which is slower than PC SSD `[INFERENCE]`.

## 7. Runtime performance: budgets, profiling, pooling

### 7.1 Documented limits

| Metric | Value | Source |
|---|---|---|
| Minimum VR frame rate | 72 FPS | `[web: https://developers.meta.com/horizon/documentation/native/android/po-perf-opt-mobile]` |
| 72 FPS budget | 13.9 ms/frame | same |
| 90 FPS budget | 11.1 ms/frame | same |
| 120 FPS budget | 8.3 ms/frame | same |
| Quest 2 / Pro app memory (PSS) | 4.4 GiB | `[web: https://developers.meta.com/horizon/documentation/spatial-sdk/po-memory-ram]` |
| Quest 3 / 3S app memory (PSS) | 5.75 GiB | same |
| Quest 3 RAM | 8 GB | `[web: https://developers.meta.com/horizon/resources/compare-devices/]` |
| Quest 3 per-eye display | 2064×2208 | same |
| Quest 3S per-eye display | 1832×1920 | same |
| Default Android texture-streaming budget | 512 MB | `[local: .../QualitySettings_Quest.preset:752]` |
| Quest 3 texture-streaming budget | 1280 MB | `[local: .../QualitySettings_Quest.preset:908]` |

At render scale 1.0, Quest 3 renders ~4.56 Mpx per eye and ~9.1 Mpx total; at 72 Hz that is ~656 Mpx/s before overdraw `[INFERENCE]` from the display resolution. This is why HDR, MSAA, shadows and post-processing are off in the Quest preset.

### 7.2 Expected budgets (rules of thumb, not SLZ docs)

Marked `[INFERENCE]`; use them as review thresholds, not pass/fail gates:

| Metric | Comfortable | Investigate | Hard limit |
|---|---|---|---|
| Draw calls (batches) per eye | < 150 | 150–350 | > 500 |
| Triangles per eye | < 150k | 150k–300k | > 500k |
| Active rigidbodies | < 50 | 50–150 | > 200 |
| Active NPCs | < 8 | 8–15 | > 20 |
| Bones per skinned vertex | 4 | — | > 4 (needs extra skinning) |
| Unique material variants in view | < 30 | 30–60 | > 100 |
| Pallet download size | < 100 MB | 100–500 MB | > 1 GB |

Reasons: Quest preset has 3 additional lights/object and no shadows; each shadow-casting light or post effect invalidates the preset assumptions. Skinned meshes cannot be static-batched; each NPC adds animator, physics, and skinning cost.

### 7.3 Profiling workflow

1. **Build a development player** with `Development Build` + `Autoconnect Profiler`; connect the Quest over USB with adb authorized. Unity's Profiler attaches to the Android player `[web: https://docs.unity.com/en-us/engine/6000.7/manual/platform-specific/android/developing/testing-and-debugging/profile-on-an-android-device]`.
2. **CPU vs GPU**: Meta's workflow says disable the render camera to test CPU-bound, lower render scale to 0.01 to test fragment-bound, and use RenderDoc Meta Fork for GPU captures `[web: https://developers.meta.com/horizon/documentation/native/android/po-perf-opt-mobile]`.
3. **Frame time**: read `CPU Main Thread`, `CPU Render Thread`, `GPU` in the Profiler; compare to 13.9 ms. Do not trust Editor play mode numbers.
4. **Logs**:
   ```bat
   adb logcat -s Unity:V
   adb logcat -s lowmemorykiller
   ```
   `lowmemorykiller` hits mean the app exceeded the Meta PSS limit `[web: https://developers.meta.com/horizon/documentation/spatial-sdk/po-memory-ram]`.
5. **Memory**:
   ```bat
   adb shell dumpsys meminfo com.StressLevelZero.BONELAB
   ```
   Compare `TOTAL PSS` to 4.4/5.75 GiB. `TextureStreamingSummary` in-game exposes `HighestDesiredTextureMemory`, budget and thresholds `[game: Il2CppSLZ.Marrow.dll: TextureStreamingSummary]`.
6. **Thermals**: `adb shell dumpsys thermalservice` and OVR Metrics Tool's thermal status. Sustained clocks drop after minutes; a 30-second capture is not a thermal test `[web: https://developers.meta.com/horizon/documentation/native/android/ts-ovrmetricstool]`.
7. **GPU**: OVR Metrics Tool HUD (GPU time, CPU cores, vertices, fill) and RenderDoc Meta Fork for a capture `[web: https://developers.meta.com/horizon/documentation/native/android/ts-ovrmetricstool]`.
8. **Draw calls**: Profiler `Rendering` module (`Batches`, `SetPass Calls`) and Frame Debugger; compare Quest vs PC by switching the active target and re-packing, not by trusting the Editor.

Runtime knobs that already exist in the game (from Extended dummy signatures): `GraphicsManager.SetTexStreamingMemory(float)`, `SetRenderscale(int)`, `SetFoveatedSettings()`, `SetMainLightShadows(bool)`, `SetMSAAVariables(int)`, `SetAdditionalLights(bool,int)`, `SetLODBias(...)` `[local: .../SaveData/GraphicsManager.cs:97-206]`. These are game-side; content mods should not call them unless the code-mod path is intended.

### 7.4 Pooling and spawn cost

- Runtime pooling exists in `SLZ.Marrow.Pool`: `Pool`, `Poolee`, `IPoolable`, `AssetSpawner`, `SpawnEvents`, `SpawnPolicy`, `VFXSpawnPolicy` `[game: Il2CppSLZ.Marrow.dll: SLZ.Marrow.Pool]`.
- `AssetSpawner` has `InstantiateForWarmupAsync`; `PoolWarmupProfile` is a `ScriptableObject` with `warmupGroups` of `{ SpawnableCrateReference spawnableCrateReference; int warmupCount; }` `[game: Assembly-CSharp.dll: SLZ.Bonelab.PoolWarmupProfile]`. Use a warmup profile for NPC/prop pools that appear in the first minute; this moves instantiation cost into the loading screen.
- `CrateSpawner.manualMode` prevents zone-triggered auto-spawn and requires an explicit `SpawnSpawnable()` call `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:26-32]`. Use it for staged encounters instead of spawning a whole arena at level load.
- Freeze culled content: `ZoneCuller` + `SceneChunk` freeze spawned entities and hide static geometry when a chunk streams out, freeing physics/AI/render cost `[wiki: ZoneCuller.md]` `[wiki: SceneChunks.md]`.
- `PhysicsManager` defaults in the project: fixed timestep `0.02` (50 Hz), `AutoSyncTransforms: 0`, `ReuseCollisionCallbacks: 1` `[local: Bonerlabs/ProjectSettings/TimeManager.asset:6]` `[local: Bonerlabs/ProjectSettings/DynamicsManager.asset:22-23]`. Every active rigidbody is simulated 50×/s regardless of render rate; reducing active bodies is more effective than reducing frame rate.

## 8. Quest-specific failure table

| Symptom | Likely cause | Check / fix |
|---|---|---|
| Console: `Switching to Android:AndroidPlayer is disabled` | Android Build Support module not installed in the Unity Hub editor | Install `Android Build Support` + SDK/NDK + OpenJDK `[local: .../Marrow-ExtendedSDK-MAINTAINED/README.md:100-106]` `[wiki: ProjectSetup.md]` |
| `Pack for Quest` "succeeds" but no `BuiltPallets/Android` folder | `SwitchActiveBuildTarget` returned false; build ran under the old target | Check `EditorUserBuildSettings.activeBuildTarget` after pack; check the Console for the module error `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:521-526]` |
| Validation window appears when packing Quest | Any of the 11 rules failed, possibly a PC-target rule | Switch active target to Android, run `Validate Marrow Project Settings`, Fix All, then pack `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:512-524]` |
| `Android Texture Compression Format must be ASTC` never turns green after "Fix" | SDK `FixRule` calls the getter; exception is caught | Set `Player Settings > Android > Texture Compression = ASTC` manually `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:79-85]` |
| Build is 32-bit / `lib/armeabi-v7a` only | `AndroidTargetArchitectures` left at ARMv7; SDK does not check it | `Player Settings > Android > Configuration > Target Architectures`: enable **ARM64** `[web: https://docs.unity.com/en-us/engine/6000.3/script-reference/unityeditor/androidarchitecture]` |
| Android build uses Mono despite the IL2CPP rule passing | Validation ran on PC target before the switch | Select Android in Build Settings, set Scripting Backend = IL2CPP, re-open the project, then pack `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:66-71]` |
| Pink materials on Quest only | Missing `Assets/SLZShaders`; or stock URP instead of SLZ fork; or shader variant stripped/unsupported | Run `SLZ Shaders Not Found` fix; confirm URP `8148.0.7-4`; check the material's shader and build variant log `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSDKExternalValidationRules.cs:77-83]` |
| Black sky | No `BonelabSky` prefab; sky mesh marked Occluder/Occludee Static; GLES fallback for `SLZ/Sky With Fog` | Add `BonelabSky` prefab; clear static flags; keep Vulkan-only `[local: .../BonelabSky/README.txt]` `[local: .../Sky_Far.shader:28]` |
| Everything too bright/dark or normal maps wrong | Color space or Android normal-map encoding | Linear color space; Android normal maps = XYZ `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:45-56]` |
| Out-of-memory / `lowmemorykiller` | PSS over 4.4/5.75 GiB; high-res non-streamed textures; large level bundles | Lower texture sizes/streaming budget, remove `Resources` textures, split level `[web: https://developers.meta.com/horizon/documentation/spatial-sdk/po-memory-ram]` |
| Long first launch / hitches on first view | Vulkan PSO compilation; cold pools; many tiny bundles | Expect cold-cache cost; use `PoolWarmupProfile`; reduce bundle count `[game: Assembly-CSharp.dll: SLZ.Bonelab.SLZQuestNative]` |
| Level looks flat / missing AO/decals on Quest | Quest renderer has no renderer features or post-process data | Do not rely on PC-only effects; bake lighting/AO into textures `[local: .../ForwardRenderer - Quest.asset:18-21]` |
| Massive frame time with volumetrics | 96+ MiB of froxel/clipmap RTs + compute passes | Use Android `VolumetricData` with lower resolutions; remove empty/unused volumetrics `[local: .../VolumetricRendering.cs:583-607,814-833]` |
| Mod not visible in game after copy | Copied to install-folder `Mods`, or wrong Android data path | Copy to `/sdcard/Android/data/com.StressLevelZero.BONELAB/files/Mods/<barcode>` `[wiki: BuildPallet.md]` |
| `Could not find a part of the path` / `catalog.json` error | Compilation errors prevent Addressables build; or Android module missing | Fix Console compilation errors first; check module install `[local: .../Marrow-ExtendedSDK-MAINTAINED/README.md:96-106]` |

## 9. Quest pre-flight checklist

### Project / player

- [ ] Unity `2021.3.16f1`, 3D (Built-in) Core template, Marrow SDK + Backlot (or Extended, not both) `[wiki: ProjectSetup.md]`.
- [ ] Android Build Support + SDK/NDK/OpenJDK + Windows IL2CPP modules installed.
- [ ] Active target = Android; Scripting Backend = IL2CPP; API Compatibility = .NET 4.6.
- [ ] Target Architectures includes ARM64 (ideally ARM64 only for Quest 2/3).
- [ ] Graphics APIs = Vulkan only; Color Space = Linear; normal maps = XYZ; lightmap encoding = High.
- [ ] Texture Compression = ASTC (verify manually; the SDK fix is broken).
- [ ] Oculus XR loader enabled in XR Plug-in Management.
- [ ] `Assets/SLZShaders` exists; validation window all green.
- [ ] Quality Settings equal the Quest preset (switch to Android first, then validate).

### Assets

- [ ] Every material uses URP/Lit or an SLZ/URP-compatible shader; no Built-in Standard.
- [ ] No `renderer.material` cloning in runtime scripts; use `sharedMaterial`.
- [ ] Static level geometry marked **Batching Static**; no runtime movement on those objects.
- [ ] Textures: mipmaps on for 3D, max size appropriate (1024/2048), ASTC block size chosen (4x4 hero, 6x6/8x8 props), no forced ETC2/DXT Android overrides.
- [ ] No runtime CPU texture reads (`GetPixels`, `EncodeToPNG`) on pallet textures; the packer disables Read/Write.
- [ ] No essential content only in `Resources` (always resident; packer skips it).
- [ ] Meshes: LODGroups authored, no >65k vertex meshes without 32-bit indices, no extreme bone counts (4 weights/vertex in Quest preset).
- [ ] Sky: `BonelabSky` prefab in scene, not marked static occluder.
- [ ] Volumetrics: one `VolumetricRendering` per scene, Android `VolumetricData` with reduced resolutions, no unused volumes.
- [ ] Lighting: baked GI where possible; no reliance on realtime shadows/reflection probes on Quest.
- [ ] Audio: compressed (Vorbis) for long clips; force-to-mono for 3D if appropriate.

### Pack / install / verify

- [ ] Switch active target to Android before pressing `Pack for Quest`.
- [ ] Confirm `BuiltPallets/Android/<barcode>/` exists and contains `.pallet.json`, catalog, `.hash`, `_monoscripts`, `_unitybuiltinshaders`, group folders.
- [ ] Confirm catalog hash changed vs the PC build (it should; bundles differ).
- [ ] Copy to `/sdcard/Android/data/com.StressLevelZero.BONELAB/files/Mods/<barcode>` (not the install folder).
- [ ] Launch, check `adb logcat -s Unity:V` for shader/material/Addressables errors.
- [ ] Check `dumpsys meminfo` PSS after loading the level and after 5 minutes.
- [ ] Check `dumpsys thermalservice` and OVR Metrics frame time after 5–10 minutes, not just at spawn.
- [ ] Re-test on PC only after re-packing for PC; never ship the Android folder to PC or vice versa.

## 10. Recipes

**Validate specifically for Android (editor):**

```csharp
using UnityEditor;
using SLZ.MarrowEditor;

EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.Android, BuildTarget.Android);
bool ok = MarrowProjectValidation.ValidateProject();
var issues = new List<MarrowProjectValidation.MarrowValidationRule>();
MarrowProjectValidation.GetIssues(issues);
foreach (var issue in issues) UnityEngine.Debug.Log(issue.message);
```

`SwitchActiveBuildTarget` is synchronous only in the sense that it returns after the target switch completes; the Addressables build then runs under Android `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:521-526]`.

**Force the Quest URP preset (equivalent to the validator's fix):**

```csharp
SLZ.URPModResources.PlatformQualitySetter.OverrideQualitySettings(BuildTarget.Android);
```

`OverrideQualitySettings` applies `QualitySettings_Quest.preset` to `ProjectSettings/QualitySettings.asset` `[local: .../ModResources/PlatformQualitySetter.cs:18-31]`.

**Patch a texture so it survives the packer's Read/Write strip:**

```csharp
// Only textures under Packages/ keep isReadable; Resources/ and Editor/ only disable
// mip streaming. Keep runtime-read textures out of pallets. Adding the GUID to
// TextureStreamSettings only prevents streaming; isReadable is still cleared.
```

`[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamTool.cs:288-295]`

**Inspect bundle compression / target:**

```bat
:: First 32 bytes show UnityFS, Unity version and archive flags
powershell -c "$b=[IO.File]::ReadAllBytes('testchamber_15.bundle'); $b[0..31] | ForEach-Object { $_.ToString('X2') }"
```

Sampled output for a PC bundle: `55 6E 69 74 79 46 53 ... 32 30 32 31 2E 33 2E 31 36 66 31 ...` with flags `0x243` (LZ4HC) `[local: .../testchamber_15.bundle]`.

## Verification notes

- Read SDK 1.2.0 sources: `MarrowGenericValidationRules.cs`, `MarrowSDKExternalValidationRules.cs`, `MarrowProjectValidation.cs`, `PalletEditor.cs`, `AddressablesManager.cs`, `MarrowContentBuildScript.cs`, `TextureStreamTool.cs`, `TextureStreamSettings.cs`, `PalletPackerEditor.cs`, `MarrowSDK.cs`.
- `diff -q` of the Quest-relevant editor files against the 1.2.1 tree: `MarrowGenericValidationRules.cs`, `MarrowSDKExternalValidationRules.cs`, `MarrowContentBuildScript.cs`, `TextureStreamTool.cs`, `TextureStreamSettings.cs`, `AddressablesManager.cs`, `PalletEditor.cs`, `ModBuilder.cs`, `MarrowProjectValidation.cs` are byte-identical between 1.2.0 and 1.2.1.
- Read SLZ URP fork `8148.0.7-4`: `Presets/QualitySettings/PipelineAsset - Quest.asset`, `ForwardRenderer - Quest.asset`, `QualitySettings_Quest.preset`, `ModResources/PlatformQualitySetter.cs`, `ExtractAssets.cs`, `BonelabSky/README.txt`, `Sky_Far.shader`, `Runtime/Volumetrics/VolumetricRendering.cs`, `Runtime/Data/VolumetricData.cs`, `Runtime/Overrides/Volumetrics.cs`, `Editor/ShaderPreprocessor.cs`.
- Read installed Backlot texture importer (streaming on) and local `ProjectSettings.asset`, `QualitySettings.asset`, `GraphicsSettings.asset`, `ProjectSettings/TimeManager.asset`, `DynamicsManager.asset`.
- Decompiled game interop with `ilspycmd`: `SLZ.Marrow.Warehouse.PalletPacker`, `SLZ.Marrow.Pool.*`, `TextureStreamingSummary`, `SLZ.Bonelab.PoolWarmupProfile`, `SLZ.Bonelab.PlatformDiscriminator`, `QuestObjSwitcher`, `PlatformMaterial`, `PlatformDescrimationDecorator`, `VolumetricPlatformSwitch`, `SLZQuestNative`, `HeadsetDetection`.
- Inspected all 6721 `.bundle` files under `AppData/LocalLow/Stress Level Zero/BONELAB/Mods`: total 19.53 GB; size percentiles and per-mod counts as reported; parsed `UnityFS` headers for Unity version and archive flags (6592 files with `2021.3.16f1`, flags `0x243`).
- Inspected real catalogs/manifests/pallet JSON from `AirsoftDestroyer.PortalLab` and the generated folder layout.
- External facts: Meta memory limits and frame budgets, Unity Android architecture enum, ASTC platform guidance, Unity Android profiling page, OVR Metrics Tool page.
- No Unity build, Android deploy, or headset benchmark was run for this doc.

## Open questions

- Do Android catalogs built on Windows encode `m_InternalIds` bundle paths with `/` or `\`? The PC sample uses backslashes; the Android loader path was not exercised.
- Which single renderer feature the PC `ForwardRenderer - PC.asset` has (Quest has none); resolving it requires loading the referenced renderer-feature asset.
- Actual `BuiltPallets/Android` bundle sizes and load times: no Quest pallet was built or installed here.
- Whether ARMv7-built content bundles load correctly on the ARM64 retail game. Bundles are CPU-arch-neutral, but this was not tested; matching ARM64 is the safe choice.
- Whether `TextureStreamTool`'s `isReadable = false` affects textures that the game itself marks readable at runtime (e.g. avatar textures); only editor-time importers were inspected.
- Whether the `QualitySettings_Quest.preset` `m_CurrentQuality: 5` is overridden by the game at startup; the preset's per-platform default says Android=4.
