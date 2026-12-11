---
title: Shaders, Materials, and the SLZ URP Runtime
applies_to: Marrow SDK 1.2.0 / 1.2.1, Marrow Backlot 1.2.0, SLZ URP 8148.0.7-4, BONELAB 1.744.58126
confidence: high
last_verified: 2026-12-11
---

# Shaders, Materials, and the SLZ URP Runtime

## TL;DR

- The Unity project template is **3D (Built-in) Core**, but the SDK installs **SLZ's fork of URP** (`com.unity.render-pipelines.universal 8148.0.7-4`) and selects SLZ URP assets per quality level. "Built-in" describes only the template. [wiki: ProjectSetup.md] [local: SDK/package.json:13-14]
- Author every content material with **`Universal Render Pipeline/Lit (PBR Workflow)`**. The shader is *not* named `Universal Render Pipeline/Lit`; `Shader.Find("Universal Render Pipeline/Lit")` returns null. [local: URP/Shaders/Lit.shader:1]
- The shipped lit workhorse for SLZ's own content is **`SLZ/LitMAS/LitMAS Standard`** (641 of 1057 game materials, ~61%), not URP/Lit (61, ~6%). LitMAS uses a packed **MAS** map: **R=metallic, G=occlusion, B=smoothness**. [local: GAME/deduped_assets_material] [local: URP/Shaders/LitMAS/LitMASInclude/Forward.hlsl:279-281]
- The SLZ URP Lit shader is a stripped PBR Lit: **no specular workflow, no parallax, no separate occlusion map**; detail maps are packed into one texture. [local: URP/Shaders/Lit.shader:18-32] [local: URP/Shaders/LitInput.hlsl:220-245]
- `_NORMALMAP` and `_EMISSION` are **shader-feature keywords**, not unconditional code. The URP GUI enables them from `_BumpMap` and the emission GI flags; a script-created material starts with no keywords, so call `EnableKeyword("_NORMALMAP")` after assigning `_BumpMap` and `EnableKeyword("_EMISSION")` after assigning `_EmissionColor`/`_EmissionMap`. [local: URP/Shaders/Lit.shader:110,118] [local: URP/Editor/ShaderGUI/BaseShaderGUI.cs:535-541]
- `Assets/SLZShaders/` is an **extracted copy of 15 shaders + the BonelabSky prefab** from the URP package. It is optional for URP/Lit and LitMAS (those live in the package and resolve by GUID), but required for shaders such as `SLZ/Fluorescence`, `SLZ/Laser`, `SLZ/Simple Geo Skybox`. [local: URP/ModResources/ExtractAssets.cs:18-31]
- Unity's default skybox is **disabled in BONELAB** because it conflicts with fog/volumetrics. Use the `BonelabSky` prefab (`SLZ/Sky With Fog`) or a giant-mesh `SLZ/Simple Geo Skybox`, not the scene skybox slot. [local: URP/ModResources/SLZShaders~/BonelabSky/README.txt]
- Runtime bullet/blunt decals are **procedural mesh decals** driven by `SLZ/Decal Lit Parallax` / `SLZ/Decal Lit splatter` materials spawned from game-side `SurfaceData`, not by Unity's URP Decal Projector. [game: Il2CppSLZ.Marrow.dll] [local: URP/Presets/QualitySettings/ForwardRenderer - PC.asset:18-20]

**Path keys used in citations**

| Key | Absolute root |
|---|---|
| `SDK/` | `C:/Users/<USER>/Bonerlabs/Library/PackageCache/com.stresslevelzero.marrow.sdk@1.2.0/` |
| `BL/` | `C:/Users/<USER>/Bonerlabs/Library/PackageCache/com.stresslevelzero.marrow.backlot@1.2.0/` |
| `URP/` | `C:/Users/<USER>/Bonerlabs/Library/PackageCache/com.unity.render-pipelines.universal@8148.0.7-4/` |
| `GAME/` | `N:/<BONELAB_INSTALL>/BONELAB_Steam_Windows64_Data/StreamingAssets/aa/StandaloneWindows64/` |
| `DATA/` | `N:/<BONELAB_INSTALL>/BONELAB_Steam_Windows64_Data/` |
| `Extended/` | `C:/Users/<USER>/marrow-research/extended/MarrowSDKExt/` |

## 1. Why a "Built-in" project renders with URP

The template choice and the runtime pipeline are unrelated. The SDK package depends on SLZ's URP fork and core packages from the SLZ registry, and the project's QualitySettings are overwritten with presets that bind SLZ URP assets. [local: SDK/package.json:13-14] [local: URP/ModResources/PlatformQualitySetter.cs:15-18]

| Package | Version in SDK 1.2.0 | Role |
|---|---|---|
| `com.unity.render-pipelines.universal` | `8148.0.7-4` ("SLZ's modified URP") | Runtime SRP, Lit/LitMAS/unlit/decal shaders, volumetrics |
| `com.unity.render-pipelines.core` | `8148.0.3-1` | SRP core |
| `com.unity.shadergraph` | `8148.12.1-8` (resolved) | ShaderGraph import for SLZ graphs |
| `com.stresslevelzero.static-batching` | `1.0.1` | SLZ static batching |
| `com.unity.addressables` | `1.21.12` | Content bundles |

[local: SDK/package.json:8-14]

`ProjectSettings/GraphicsSettings.asset` has `m_CustomRenderPipeline: {fileID: 0}`; the pipeline is assigned **per quality level** via `customRenderPipeline` GUIDs. Local project has 7 levels: `PC Low`, `PC Mid`, `PC High`, `PC Custom`, `Quest Performance`, `Quest 3`, `Quest Custom`; current level is `PC High`. [local: Bonerlabs/ProjectSettings/GraphicsSettings.asset:39] [local: Bonerlabs/ProjectSettings/QualitySettings.asset:7,10,61,112,163,214,265,316]

Pipeline assets in the URP package:

| Quality | Pipeline asset | Renderer |
|---|---|---|
| PC Low | `PipelineAsset - PC 0 Low` | `ForwardRendererPC - POTATO` (no features) |
| PC Mid | `PipelineAsset - PC 1 Medium` | `ForwardRenderer - PC` |
| PC High | `PipelineAsset - PC 3 High` | `ForwardRenderer - PC` |
| PC Custom | `PipelineAsset - PC 3 High` | `ForwardRenderer - PC` |
| Quest Performance | `PipelineAsset - Quest` | `ForwardRenderer - Quest` |
| Quest 3 | `PipelineAsset - Quest 3` | (Quest renderer) |

[local: URP/Presets/QualitySettings/PipelineAsset - PC 3 High.asset:13,19] [local: URP/Presets/QualitySettings/PipelineAsset - Quest.asset:13]

| Setting | PC High | Quest | Effect on materials |
|---|---|---|---|
| HDR | 1 | 0 | HDR emission colors clamp on Quest |
| Render scale | 1.1 | 1.0 | — |
| Main shadowmap | 4096 | 256 | Contact shadows vanish earlier |
| Additional lights/object | 8 | 3 | LitMAS/URP Lit vertex/fragment light count |
| Shadow distance | 100 | 10 | — |
| SSR | enabled | disabled | `_SSROff`/`_NO_SSR` on Quest is moot |
| SRP Batcher | 1 | 1 | Keep materials SRP-batcher compatible |

[local: URP/Presets/QualitySettings/PipelineAsset - PC 3 High.asset:27-74] [local: URP/Presets/QualitySettings/PipelineAsset - Quest.asset:27-74]

Renderer features: `ForwardRenderer - PC` has one feature, `ScreenSpaceAmbientOcclusion`, and it is **inactive** (`m_Active: 0`). `ForwardRenderer - Quest` has no renderer features and `postProcessData: {fileID: 0}`. Do not assume URP Decal/SSAO features are active in the shipped pipeline. [local: URP/Presets/QualitySettings/ForwardRenderer - PC.asset:18-20,81-83] [local: URP/Presets/QualitySettings/ForwardRenderer - Quest.asset:18-22]

Do **not** create a "3D (URP)" project: the wiki warns that the Universal 3D template causes errors, while the Built-in 3D template plus SLZ packages is the supported path. [wiki: ProjectSetup.md]

## 2. Where shaders and materials actually live

### 2.1 The URP fork (authoritative runtime shaders)

`URP/package.json` says `"description": "SLZ's modified URP"`, `"version": "8148.0.7-4"`, repo `https://github.com/StressLevelZero/Custom-URP.git`. [local: URP/package.json:3-4,24-25]

Core shader names in `URP/Shaders/`:

| Shader | File | Notes |
|---|---|---|
| `Universal Render Pipeline/Lit (PBR Workflow)` | `Lit.shader` | The material shader to use for content |
| `Universal Render Pipeline/Complex Lit` | `ComplexLit.shader` | Forward-only clear-coat superset |
| `Universal Render Pipeline/Simple Lit (Specular Workflow)` | `SimpleLit.shader` | Low-end, specular workflow |
| `Universal Render Pipeline/Baked Lit` | `BakedLit.shader` | Lightmapped, no realtime lighting |
| `Universal Render Pipeline/Unlit` | `Unlit.shader` | Unlit |
| `SLZ/SLZ Unlit` | `SLZUnlit.shader` | SLZ unlit with blend/cull/ZWrite toggles |
| `SLZ/LitMAS/...` | `Shaders/LitMAS/*.shader` | SLZ's own lit family, 7 shaders |

[local: URP/Shaders/Lit.shader:1] [local: URP/Shaders/SLZUnlit.shader:1]

The LitMAS family (folder `URP/Shaders/LitMAS/`):

| Shader | File | Intended use |
|---|---|---|
| `SLZ/LitMAS/LitMAS Standard` | `LitMAS.shader` | Default opaque prop/weapon/environment material |
| `SLZ/LitMAS/LitMAS Triplanar` | `LitMAS_Triplanar.shader` | No-UV geometry; `_Expensive`, `_UVScaler`, `_RotateUVs` |
| `SLZ/LitMAS/LitMAS Posespace` | `LitMAS_Posespace.shader` | Skinned characters; hit ramps, BRDF, posespace impacts |
| `SLZ/LitMAS/LitMAS Vertex Color AO` | `LitMAS_VertexColorAO.shader` | Vertex-color AO |
| `SLZ/LitMAS/LitMAS Whiteboard` | `LitMAS_Whiteboard.shader` | Pen-map overlay |
| `SLZ/LitMAS/LitMAS AudioLink` | `LitMAS_AudioLink.shader` | AudioLink-driven emission |
| `Hidden/SLZ/LitMAS/LitMAS Hair` | `LitMAS_hair.shader` | Hair |

[local: URP/Shaders/LitMAS/LitMAS.shader:2] and sibling `.shader` first lines.

The URP fork also ships the **extractable mod shaders** in `URP/ModResources/SLZShaders~/` (a hidden `~` folder Unity ignores until copied). `ExtractAssets.ExtractShaders` copies it to `Assets/SLZShaders/`, using `.GUIDList.txt` to nuke old files. [local: URP/ModResources/ExtractAssets.cs:18-31]

| Shader name | File in `SLZShaders~` |
|---|---|
| `SLZ/Fluorescence` | `Fluorescence.shader` |
| `SLZ/ForceField` | `ForceField.shader` |
| `SLZ/Mod2x` | `Mod2x.shader` |
| `SLZ/Nullman` | `NullShader.shader` |
| `SLZ/Hologram Depth fade` | `OpaqueHologram.shader` |
| `SLZ/ParallaxCubeMap` | `ParallaxCubeMap.shader` |
| `SLZ/Laser` | `SLZ-Laser.shader` |
| `SLZ/Anime` | `SLZAnime.shader` |
| `SLZ/Scanline` | `Scanline.shader` |
| `SLZ/Simple Geo Skybox` | `SimpleSkybox.shader` |
| `Baked Shadergraphs/TMP_SDF-URP Lit` | `TMP_SDF-URP Lit Baked.shader` |
| `SLZ/Motion Vector Lit` | `VR_MotionVectorLit.shader` |
| `SLZ/Motion Vector Opaque` | `VR_MotionVectorOpaque.shader` |
| `SLZ/Particle/Motion Vector Billboard Correct Shadows` | `VR_particleMotionVector_nonAmp.shader` |
| `SLZ/Sky With Fog` | `BonelabSky/shaders/Sky_Far.shader` |

[local: URP/ModResources/SLZShaders~/ (directory listing); shader declaration line 1 of each file]

Extraction UI: menu **`Stress Level Zero/URP Additional Asset Manager`** with buttons *Reset Graphics Settings*, *Install Bonelab Shaders*, *Install Amplify Extensions*. Extended additionally validates `Assets/SLZShaders` existence ("SLZ Shaders Not Found") and quality settings correctness. [local: URP/ModResources/URPModSetupUI.cs:14,29-30] [local: Extended/Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSDKExternalValidationRules.cs:71-80]

### 2.2 SDK package (3 ShaderGraphs, template materials)

The SDK ships 3 editor ShaderGraphs (Unlit Collider + transparent, Void Glow), their 4 materials, and a template skybox:

| Asset | Path | Purpose |
|---|---|---|
| `Marrow Template Skybox` | `SDK/Editor/Assets/Scene Template/Marrow Template Skybox.mat` | `Skybox/Procedural` material; `_Exposure 1.3`, `_SunSize 0.01` |

[local: SDK/Editor/Assets/Shaders/ (listing)] [local: SDK/Editor/Assets/Materials/Collider Mat.mat] [local: SDK/Editor/Assets/Scene Template/Marrow Template Skybox.mat:24,64-75]

### 2.3 Backlot (materials only — no shader files)

Backlot `Assets/` has only `Circuits`, `CommonAssets`, `Grid`. It contains **45 materials**: 44 use `SLZ/LitMAS/LitMAS Standard` (GUID `e2bc12…`, the package LitMAS shader), and `mat_grid_Grey_67_L_tri.mat` uses `SLZ/LitMAS/LitMAS Triplanar` (GUID `1bb61d…`). All 45 resolve because the shaders live in the URP package, not because Backlot ships them. [local: BL/Assets/Grid/Materials/**, BL/Assets/Circuits/Materials/*.mat]

| Group | Materials | Textures |
|---|---|---|
| Grid colors | 18 (17 Standard + 1 Triplanar) `mat_grid_*` | `grid_albedo`, `grid_normal`, `grid_MAS`, `grid_alpha` |
| Grid glowing | 25 `mat_grid_GLOW_*`, `mat_GLOW_*` | `grid_glow_albedo`, `grid_glow_normal`, `grid_glow_MAS`, `grid_glow_alpha` |
| Circuits | `mat_bigButton`, `mat_sliderLever` | circuit normal maps |
| Shared detail | — | `CommonAssets/Textures/DetailMaps/*.tif`, `SmoothConcrete_MAS_matte/satin.png` |

[local: BL/Assets/Grid/Materials/GridColors] [local: BL/Assets/Grid/Materials/GridGlowing/Textures] [local: BL/Assets/CommonAssets/Textures]

Grid materials are the practical reference for the **MAS** convention: `_MetallicGlossMap` points at `*_MAS.png`; `_DetailMap` at a detail texture; `_BumpMap` at `*_normal`. Glow materials enable `_EMISSION_ON` and use HDR `_EmissionColor`, e.g. `mat_grid_GLOW_Blue` has `_EmissionColor (0.0187, 0.7917, 1.7815)`, `_EmissionFalloff 0.4`, `_BakedMutiplier 4.5`. [local: BL/Assets/Grid/Materials/GridGlowing/mat_grid_GLOW_Blue.mat:25-27,66,77-81]

Backlot materials carry many legacy-serialized properties not declared by the current LitMAS shader (`_PackingMode`, `_SpecularMode`, `_EmissiveMode`, `_AmbientOcclusion`, `_Parallax`, `_DetailMode`). They are ignored by the shader; do not copy them as if they were LitMAS features. Verify against `LitMAS.shader`'s property block. [local: BL/Assets/Grid/Materials/GridColors/mat_grid_Blue.mat:66-115] [local: URP/Shaders/LitMAS/LitMAS.shader:4-33] [INFERENCE: unused serialized properties are harmless but misleading]

### 2.4 The game build (what actually ships)

| Store | Count | Contents |
|---|---|---|
| `GAME/deduped_assets_shader` (addressables group of bundles) | 139 shaders, 90 `SLZ/*` | All runtime shaders, including LitMAS, decals, sky, VFX |
| `GAME/deduped_assets_material` | 1057 materials | All content materials, deduped |
| `GAME/BONELAB_unitybuiltinshaders.bundle` | 34 shaders | Built-in fallbacks: `Standard`, `Sprites/Default`, `UI/Default`, `Skybox/Procedural`, `Skybox/Cubemap`, Legacy particles |
| `DATA/globalgamemanagers.assets` | 39 shaders | URP passes, `Hidden/SLZ_NVAPI_VRS/*`, `SLZ/Icon Billboard` |
| `DATA/sharedassets0.assets` | 4 shaders | `SLZ/LitMAS/LitMAS Standard`, `Skybox/Procedural`, TMP SDF |

[local: GAME/deduped_assets_shader] [local: GAME/deduped_assets_material] [local: GAME/BONELAB_unitybuiltinshaders.bundle] [local: DATA/globalgamemanagers.assets]

Shader use across all 1057 game materials (top 12):

| Shader | Materials | % |
|---|---|---|
| `SLZ/LitMAS/LitMAS Standard` | 641 | 60.6% |
| `Universal Render Pipeline/Lit (PBR Workflow)` | 61 | 5.8% |
| `SLZ/Mod2x` | 46 | 4.4% |
| `SLZ/LitMAS/LitMAS Triplanar` | 34 | 3.2% |
| `Lux URP/Human/Skin (…POSESPACE IMPACTS)` | 18 | 1.7% |
| `SLZ/Additive HDR` | 15 | 1.4% |
| `SLZ/LitMAS/LitMAS Vertex Color AO` | 11 | 1.0% |
| `URP/Particles/Lit (Particles)` | 10 | 0.9% |
| `SLZ/LitMAS/LitMAS Posespace` | 10 | 0.9% |
| `SLZ/Hologram Depth fade` | 9 | 0.9% |
| `SLZ/Decal Lit Parallax` | 8 | 0.8% |
| `SLZ/Additive Hologram with Depth` | 8 | 0.8% |

[local: GAME/deduped_assets_material — UnityPy enumeration of Material objects and shader PPtrs]

Per-category samples: avatars use `LitMAS Posespace` (17/35), `URP/Unlit` (4), `Lux URP/Human/Hair` (2), `LitMAS Standard` (2), `SLZ/Anime` (2), `URP/Lit` (2), `EyeAdvanced_LOD0_URP` (2), `Lux URP/Human/Skin` (2), `Hidden/Nothin` (1). Weapons/spawnables use `LitMAS Standard` (118/257), `SLZ/Mod2x` (44), `URP/Lit` (28). [local: GAME/bonelabcontent_avatars_assets_avatar, GAME/bonelabcontent_spawnables_assets_spawnable]

## 3. Shader families and intended use

| Family | Shader names | Use | Key properties / gotchas |
|---|---|---|---|
| Opaque PBR | `SLZ/LitMAS/LitMAS Standard`, `URP/Lit (PBR Workflow)`, `Complex Lit` | Props, weapons, environment | LitMAS opaque only; URP/Lit supports transparency |
| Skinned/character | `LitMAS Posespace`, `LitMAS Vertex Color AO`, `Lux URP/Human/Skin`, `Lux URP/Human/Hair`, `Lux URP/Human/Hair Blend`, `EyeAdvanced_LOD0_URP`, `SLZ/Anime`, `LitSubsurfaceParallax` | Avatars/NPCs | Posespace has `_HitRamp`, `_HitColor`, `_NumberOfHits`, `_BRDFMAP` |
| Transparent | `SLZ/Lit MAS Transparent`, `SLZ/Glass SLZ`, `SLZ/Translucent`, `SLZ/Translucent Vertex Blendshape`, `URP/Lit` transparent mode | Glass, visors, jelly | Blend state is per-material |
| Additive/VFX | `SLZ/Additive HDR`, `SLZ/AdditiveFalloff`, `SLZ/AdditiveVolumetricHDR`, `SLZ/AdditivePanningVolumetricHDR`, `SLZ/AdditiveWithDistortion`, `SLZ/Mod2x`, `SLZ/Fluorescence`, `SLZ/Laser`, `SLZ/LightningBolt`, `SLZ/ForceField`, `SLZ/ParticleStar`, `SLZ/SmokePoof`, `Shader Graphs/SLZAlphaParticle` | Particles, beams, force fields, glow | Mostly `Queue=Transparent`; additive needs HDR color |
| Decals | `SLZ/Decal Lit Parallax`, `SLZ/Decal Lit splatter`, `URP/Decal.shadergraph` (unused feature) | Bullet/blunt/blood decals, grime | Mesh decals spawned by game; shader uses height/normal |
| Sky/portal/parallax | `SLZ/Sky With Fog`, `SLZ/Simple Geo Skybox`, `…Distortion`, `SLZ/Simple Skybox Fresnel`, `SLZ/SkyGradient`, `SLZ/Skybox/SLZ Cubemap`, `SLZ/ParallaxCubeMap`, `SLZ/ParallaxCubemapDepthFade`, `SLZ/Infinite Parallax*`, `SLZ/PortalHallway`, `SLZ/PortalStencil`, `SLZ/Cube Projection` | Sky boxes, fake rooms, portals | Sky With Fog needs single-triangle mesh |
| Utility | `SLZ/Nullman`, `Hidden/Nothin`, `Hidden/DUMMY_SHADER`, `Hidden/Occlusion Culling Mesh`, `SLZ/Highlighter` | Hide meshes, occlusion proxy, highlight | `Nullman` still renders wire/refraction; `Hidden/Nothin` is used on hidden avatar slots |

[local: GAME/deduped_assets_shader — shader name enumeration] [local: URP/ModResources/SLZShaders~/]

## 4. `SLZ/LitMAS/LitMAS Standard` in detail

Property block (opaque, `Queue=Geometry`, `RenderType=Opaque`):

| Property | Type | Meaning |
|---|---|---|
| `_BaseMap` | 2D | Albedo, `[MainTexture]`, `_BaseMap_ST` tiling |
| `_BaseColor` | Color | Tint multiplied into albedo |
| `_Normals` | Toggle | 0 = ignore `_BumpMap`; 1 = tangent-space normals |
| `_BumpMap` | Normal 2D | Normal map |
| `_MetallicGlossMap` | 2D "MAS" | **R metallic, G AO, B smoothness** |
| `_Emission` | Toggle | Enables emission contribution |
| `_EmissionMap` / `_EmissionColor` | 2D / HDR | Emission |
| `_EmissionFalloff` / `_BakedMutiplier` | Float | Emission falloff and baked multiplier |
| `_Details` (`_DETAILS_ON`) | Toggle | Detail map on/off |
| `_DetailMap` | 2D | Packed: **R albedo×2, AG normal RG, B smoothness×2** |
| `_SSROff` (`_NO_SSR`) | Toggle | Disable SSR |
| `_Surface`, `_BlendSrc`, `_BlendDst`, `_ZWrite`, `_Cull` | Hidden | Set by the LitMAS material GUI |

[local: URP/Shaders/LitMAS/LitMAS.shader:4-33] [local: URP/Shaders/LitMAS/LitMASInclude/Forward.hlsl:279-281,306-307,353]

Important behavior verified in HLSL:

- MAS `G` is sampled as AO (`half ao = mas.g`), but the shader later uses `ao` in the lighting path; the SLZ URP/Lit path ignores a separate occlusion map entirely. [local: URP/Shaders/LitMAS/LitMASInclude/Forward.hlsl:279-281]
- Normal-map **B channel is added to smoothness** when normals are enabled: `geoSmooth = normalMap.b; smoothness = saturate(smoothness + geoSmooth - 1.0)`. A normal map with an unusual B channel (or an sRGB-imported normal) changes gloss. [local: URP/Shaders/LitMAS/LitMASInclude/Forward.hlsl:306-307]
- Details multiply smoothness by `2 * detailMap.b`; detail albedo is **overlay-blended** via `OverlayBlendDetail(detailMap.r, albedo.rgb)`. The `detailMap.rrr * 2` / detail-mask path belongs to URP/Lit, not LitMAS. [local: URP/Shaders/LitMAS/LitMASInclude/Forward.hlsl:163-174,353]
- LitMAS Standard is **opaque-only**: its subshader queue is `Geometry`, and there is no `clip()`/alpha test in the include. `_AlphaCutoff` exists in some sister shaders but is not used here. Use `SLZ/Lit MAS Transparent` or URP/Lit for cutout/transparent. [local: URP/Shaders/LitMAS/LitMAS.shader:32] [local: URP/Shaders/LitMAS/LitMASInclude/Forward.hlsl — no `clip()` anywhere in `LitMAS/`]

Surface presets used by the LitMAS material GUI (`SurfaceTypeField`):

| Surface type | `_Surface` | `_BlendSrc` / `_BlendDst` | `_ZWrite` | Render queue |
|---|---|---|---|---|
| Opaque | 0 | One / Zero | 1 | 2000 |
| Transparent (premultiplied) | 1 | One / OneMinusSrcAlpha | 0 | 3000 |
| Fade (straight alpha) | 2 | SrcAlpha / OneMinusSrcAlpha | 0 | 3000 |

[local: URP/Editor/ShaderGUI/UIClasses/SurfaceTypeField.cs:27-42]

## 5. `Universal Render Pipeline/Lit (PBR Workflow)` in this fork

This is stock URP 12 Lit with features deleted for performance/Quest. The differences that break naive Built-in → URP migrations:

| Difference | Evidence |
|---|---|
| Shader name has `(PBR Workflow)` suffix | `[local: URP/Shaders/Lit.shader:1]` |
| Specular workflow deleted; Metallic only | `[local: URP/Shaders/Lit.shader:2-3,18]` |
| Parallax removed ("too heavy for quest") | `[local: URP/Shaders/Lit.shader:28-29]` |
| Separate occlusion map removed; AO packed with metallic | `[local: URP/Shaders/Lit.shader:32]` [local: URP/Shaders/LitInput.hlsl:120-137] |
| Detail uses one packed `_DetailMap`, not `_DetailAlbedoMap`/`_DetailNormalMap` | `[local: URP/Shaders/Lit.shader:38-43]` |
| `_NORMALMAP` is a shader-feature keyword; enable it explicitly for script-created materials | `[local: URP/Shaders/Lit.shader:110]` |
| `_EMISSION` is a shader-feature keyword; enable it explicitly for script-created materials | `[local: URP/Shaders/Lit.shader:118]` |
| Uses `_VOLUMETRICS_ENABLED` multi_compile | `[local: URP/Shaders/Lit.shader:129]` |

**URP/Lit packing** (this fork):

| Map | Channels |
|---|---|
| `_MetallicGlossMap` | R metallic, G occlusion, B detail mask, A smoothness |
| `_DetailMap` | R albedo×2, AG normal RG, B smoothness (same packing as LitMAS) |
| `_BumpMap` | tangent-space normal |
| `_EmissionMap` | emission, multiplied by HDR `_EmissionColor` |

[local: URP/Shaders/LitInput.hlsl:96-116,226-245,281]

`SampleOcclusion()` is dead code in this fork, but the packed AO is **not** ignored: `_MetallicGlossMap.g` is assigned to `SurfaceData.occlusion` (`LitInput.hlsl:268`) and consumed by `CreateAmbientOcclusionFactor` (`Lighting.hlsl:321`). Keep G as AO; bake extra AO into lightmaps/vertex color only if needed beyond the packed path.

Transparency on URP/Lit is material-state driven. Set `_Surface`, `_SrcBlend`, `_DstBlend`, `_ZWrite`, the `_SURFACE_TYPE_TRANSPARENT` keyword, and the render queue; editing `_Surface` alone in a script does not change blending. [local: URP/Shaders/Lit.shader:50-56,99-101]

## 6. Decals and impact surface data

The game's decals are **mesh decals**, not URP Decal Projectors:

- `Il2CppSLZ.VFX.DecalProjector : SpawnEvents` has `decalMaterial`, `DecalVertex`/`DecalProjectionMethod` and `SetVariablesAndCreate(SurfaceData.MaterialLevel, Collider, Color)` — it builds a decal mesh over the hit collider. [game: Il2CppSLZ.Marrow.dll — Il2CppSLZ.VFX.DecalProjector]
- `Il2CppSLZ.Data.SurfaceData` is a `ScriptableObject` holding `impactEffectSpawnable`, `bulletDecalSpawnable`, `BulletDecal[]`, `BluntDecal[]`, `ParicleColorTint`, plus penetration/flammability values. Each `MaterialLevel` is `{ material, size, atlasData, useVertexColor }`. [game: Il2CppSLZ.Marrow.dll — Il2CppSLZ.Data.SurfaceData]
- `Il2CppSLZ.Marrow.Warehouse.SurfaceDataCard` links to the visual data through `MarrowAssetT<SurfaceData> _surfaceData` (game-only field). The official SDK's `SurfaceDataCard` exposes only `PenetrationResistance`, `megaPascal`, `PhysicsMaterial`, `PhysicsMaterialStatic`. [game: Il2CppSLZ.Marrow.dll — SurfaceDataCard] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:9-20]
- Extended SDK supplies the missing authoring types `SLZ.Data.SurfaceData` and `SLZ.Data.DecalAtlasData`, and adds `_surfaceData` to `SurfaceDataCard`. [local: Extended/Scripts/SLZ.Marrow/SLZ/Data/SurfaceData.cs:9-45] [local: Extended/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:25-26]

Decal shader properties:

| Shader | Properties | Use |
|---|---|---|
| `SLZ/Decal Lit Parallax` | `_BaseMap`, `_NormalMap`, `_MetallicSmoothness`, `_Height`, `_HeightOffset`, `_CullMode`, `_AlphaCutoff` | Bullet holes, cracks |
| `SLZ/Decal Lit splatter` | `_BaseMap`, `_NormalMap`, `_NormalScale`, `_Smoothness`, `_Metallic`, `_HeightOffset`, `_Subsurface`, `_UnderRoughness`, `_UpperRoughness` | Blood/grime splatter |

[local: GAME/deduped_assets_shader — `SLZ/Decal Lit Parallax` and `…splatter` property enumeration]

Reference decal material (`BulletDecal_concrete_A`): `_Surface=1`, `_SrcBlend=5` (SrcAlpha), `_DstBlend=10` (OneMinusSrcAlpha), `_ZWrite=0`, `_OffsetFactor=-2`, `_HeightOffset=0.369`, `_NormalScale=1`, textures `_BaseMap`, `_NormalMap`, `_MetallicSmoothness`, `_Height`. [local: GAME/deduped_assets_material — material `BulletDecal_concrete_A`]

URP's `DecalRendererFeature`/`DecalProjector` exist in the fork (`URP/Runtime/Decal/`, `URP/Runtime/RendererFeatures/DecalRendererFeature.cs`), and `Shaders/Decal.shadergraph` has a `MAOSAlpha` output, but the shipped PC forward renderer lists only SSAO and Quest lists no features. BONELAB's decal visuals come from mesh decals, not the URP decal feature. [local: URP/Runtime/Decal/DecalProjector.cs:24] [local: URP/Shaders/Decal.shadergraph:382,428] [INFERENCE: shipped renderers do not enable DecalRendererFeature]

## 7. Sky

BONELAB disables Unity's default sky rendering: "Unity's default sky rendering is turned off due to it being incompatible with the fog and volumetric systems we use." The replacement is a prefab with a giant single-triangle mesh and `SLZ/Sky With Fog`. [local: URP/ModResources/SLZShaders~/BonelabSky/README.txt]

| Asset | Path | Notes |
|---|---|---|
| `Sky_Prefab` | `Assets/SLZShaders/BonelabSky/prefabs/Sky_Prefab.prefab` | 65×65×65 km mesh; occlusion disabled; use as-is |
| `Sky_Mesh` | `…/meshes/Sky_Mesh.asset` | Must be used with `SLZ/Sky With Fog`; shader expects the single-triangle mesh |
| `Sky_Example` | `…/materials/Sky_Example.mat` | Example material |
| `SLZ/Sky With Fog` | `SLZShaders~/BonelabSky/shaders/Sky_Far.shader` | Cube `_SkyTex`, HDR `_SkyColor`, `_FogDist`; `Cull Off`, `ZWrite Off`, `Queue=AlphaTest+51` |
| `SLZ/Simple Geo Skybox` | `SLZShaders~/SimpleSkybox.shader` | Cube `_BaseMap`, `Queue=Geometry`; giant-mesh sky or skybox material |
| `SLZ/Skybox/SLZ Cubemap` | game shader | `_Tex`, `_SkyColor`, `_Rotation`, `_UseFog`, `_FogDist` |

[local: URP/ModResources/SLZShaders~/BonelabSky/README.txt] [local: URP/ModResources/SLZShaders~/BonelabSky/shaders/Sky_Far.shader:1-35] [local: GAME/deduped_assets_shader]

The SDK's default scene template uses `Skybox/Procedural` (`Marrow Template Skybox.mat`), but that is an authoring-time scene setting; do not rely on it for the runtime sky. [local: SDK/Editor/Assets/Scene Template/Marrow Template Skybox.mat:24]

Black sky checklist: (1) no `BonelabSky` prefab or giant sky mesh in the level; (2) sky material on a normal quad/backdrop instead of the single-triangle mesh; (3) `SLZ/Sky With Fog` used with a non-single-triangle mesh (UV/vertexID contract broken); (4) volume/fog settings hiding the sky (`FogViewDistance`, `FogBaseHeight`). [local: URP/ModResources/SLZShaders~/BonelabSky/README.txt] [local: URP/Runtime/Overrides/Volumetrics.cs:37-47]

## 8. Lighting, probes, volumetrics, and post-processing

The `Marrow Template Scene` ships:

| Object | Serialized values |
|---|---|
| `Directional Light` | Directional, `m_Color (1, 0.9569, 0.8392)`, intensity 1, soft shadows (type 2), baked |
| `ReflectionProbe` | Box 11×11×11 at y=2.5, resolution 128, HDR 1, box projection 0, blend 1, dynamic objects off |
| `Volumetric` (`BakedVolumetricArea`) | `TexelDensity 5`, `BoxScale (10,5,10)`, corner `(-5,0,-5)` |
| `PostProcessing` (global Volume) | Profile `Marrow Template PostProcessing Profile`, weight 1, priority 0; profile contains **only** the `Volumetrics` override |
| Render/Lighting settings | Ambient mode 0 (skybox), reflection bounces 5/intensity 1; baked GI + baked lightmaps, realtime GI off, lightmap max 2048, bake resolution 16, padding 2, compression 3, AO on |

[local: SDK/Editor/Assets/Scene Template/Marrow Template Scene.unity:296-330,354-380,464,1143-1163,27-40,938-939] [local: SDK/Editor/Assets/Scene Template/Marrow Template PostProcessing Profile.asset:1-25]

Volumetrics is an SLZ URP feature, not a Unity package:

- `UnityEngine.Rendering.Universal.Volumetrics : VolumeComponent`, menu `Atmospherics/Volumetrics`. Fields: `mipFogNear`, `mipFogFar`, `mipFogMaxMip`, `SkyTexture`, `FogViewDistance`, `FogBaseHeight`, `FogMaxHeight`, `MaxRenderDistance`, `GlobalStaticLightMultiplier`, `VolumetricAlbedo`, `isNullSky`. [local: URP/Runtime/Overrides/Volumetrics.cs:10-52]
- `BakedVolumetricArea` (menu `GameObject/Light/Baked Volumetric Area`) bakes a `Texture3D`; `TexelDensity` is clamped so the largest axis is ≤4096; components register with `VolumetricRegisters`. [local: URP/Runtime/Volumetrics/BakedVolumetricArea.cs:10-20,55-64,197-205]
- Baking UI: menu `Stress Level Zero/Volumetric Baking`; `Bake Volumetrics`/`Bake DXR`. [local: URP/Editor/VolumetricBakingWindow.cs:25,155-166]
- Lights opt into volumetrics through the custom `UniversalAdditionalLightData.useVolumetric` and `m_VolumetricDimmer` fields (template directional light: `useVolumetric: 1`, dimmer 1). [local: SDK/Editor/Assets/Scene Template/Marrow Template Scene.unity:938-939]
- The shader keyword is `_VOLUMETRICS_ENABLED`; SLZ Lit, Unlit, and Sky With Fog all multi_compile it. [local: URP/Runtime/Volumetrics/VolumetricRendering.cs:272-274] [local: URP/Shaders/Lit.shader:129]

Post-processing on Quest: the Quest forward renderer has `postProcessData: {fileID: 0}` and no features, while PC has post-process data and an inactive SSAO feature. Assume post effects authored as Volume overrides may not render on Quest; test on device. [local: URP/Presets/QualitySettings/ForwardRenderer - Quest.asset:22] [local: URP/Presets/QualitySettings/ForwardRenderer - PC.asset:22]

Reflection/light-probe rules: the template probe is baked with box projection **off**; keep it off unless all receiving meshes are inside a box. Lightmaps must be encoded High (validation enforces this) and the template uses `Marrow LightmapParameters.giparams` with 2048 max atlas. [local: SDK/Editor/Assets/Scene Template/Marrow Template Scene.unity:302-330] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:57-66]

Audio reverb is a separate system (`deduped_assets_audioreverbdata`, `AudioMixerController`); it has no effect on material/shader authoring. [local: GAME/deduped_assets_audioreverbdata]

## 9. Material authoring rules

### 9.1 Pick the shader

| Content | Shader to use | Why |
|---|---|---|
| Generic prop/weapon/environment (new content) | `Universal Render Pipeline/Lit (PBR Workflow)` | Supported, documented, works on PC/Quest; wiki mandates it for avatars |
| Skinned character with hit effects | `SLZ/LitMAS/LitMAS Posespace` | Hit ramps/BRDF/posespace impacts |
| URP transparent/cutout | `URP/Lit (PBR Workflow)` with blend state | LitMAS Standard cannot clip/transparent |
| Emissive additive FX | `SLZ/Additive HDR`, `SLZ/Mod2x`, `SLZ/Fluorescence` | HDR/additive conventions |
| Hide a mesh/slot | `Hidden/Nothin` (avatar slots), `SLZ/Nullman` | No visible surface |

[wiki: Avatars.md] [local: URP/Shaders/Lit.shader:1] [local: URP/Shaders/LitMAS/LitMAS.shader:2]

Never leave a material on Built-in `Standard` or an unsupported custom shader. The wiki documents avatars that preview correctly but are invisible in-game when materials use non-URP shaders; the fix is to set every material's shader to `Universal Render Pipeline/Lit (PBR Workflow)`. [wiki: Avatars.md]

### 9.2 Texture packing

| Slot (URP/Lit) | Channels | Import settings |
|---|---|---|
| `_BaseMap` | RGB albedo, A opacity | sRGB on; alpha if transparent |
| `_BumpMap` | Tangent-space normal | Texture Type **Normal map**, sRGB off, "Fix Now" if prompted |
| `_MetallicGlossMap` | R metallic, G AO, B detail mask, A smoothness | Linear, no sRGB |
| `_DetailMap` | R detail albedo×2, AG detail normal, B detail smoothness | Linear |
| `_EmissionMap` | Emission RGB | sRGB on; HDR color drives intensity |
| `_OcclusionMap` | Not used by this fork | Do not rely on it |

[local: URP/Shaders/LitInput.hlsl:96-116,226-245,281] [wiki: Avatars.md]

For LitMAS, the same packing applies except the metallic map is called **MAS** and its G channel is AO; `_DetailMap` uses the same R/AG/B packing. [local: URP/Shaders/LitMAS/LitMAS.shader:9-15] [local: URP/Shaders/LitMAS/LitMASInclude/Forward.hlsl:279-281]

Normal-map encoding: Android must use **XYZ** encoding (validation fixes `PlayerSettings.GetNormalMapEncoding(Android)` to `XYZ`). The local project serializes `m_Encoding: 0` for Android and lightmap encoding quality `2` (High) for Android/Standalone; ASTC format `3`. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:51-56] [local: Bonerlabs/ProjectSettings/ProjectSettings.asset:477-481,459-468,485-487]

### 9.3 Transparency and cutout (URP/Lit)

| Mode | Values |
|---|---|
| Opaque | `_Surface=0`, `_SrcBlend=1`, `_DstBlend=0`, `_ZWrite=1`, queue 2000 |
| Alpha clip | `_AlphaClip=1`, `_Cutoff=0.5`, keyword `_ALPHATEST_ON`, queue 2450 |
| Transparent (straight alpha) | `_Surface=1`, `_SrcBlend=5` (SrcAlpha), `_DstBlend=10` (OneMinusSrcAlpha), `_ZWrite=0`, keyword `_SURFACE_TYPE_TRANSPARENT`, queue 3000 |
| Premultiplied | `_SrcBlend=1` (One), `_DstBlend=10`, plus `_ALPHAPREMULTIPLY_ON` |

[local: URP/Shaders/Lit.shader:50-56,99-101] [local: GAME/deduped_assets_material — `BulletDecal_concrete_A` and `Decor3`]

### 9.4 Emission

`_EMISSION` is a `shader_feature_local_fragment` keyword in SLZ Lit; `new Material(shader)` does not enable it. For glow, call `EnableKeyword("_EMISSION")`, set `_EmissionColor` above 1 (e.g. `(4,4,4)` as on `mat_dog_clean`) and supply `_EmissionMap`. For LitMAS, also enable `_Emission` and raise `_BakedMutiplier`/`_EmissionFalloff` (grid glow uses 4.5 and 0.4). [local: URP/Shaders/Lit.shader:118] [local: GAME/bonelabcontent_avatars_assets_avatar — `mat_dog_clean`] [local: BL/Assets/Grid/Materials/GridGlowing/mat_grid_GLOW_Blue.mat:66-81]

### 9.5 Batching and instancing

- The pipeline uses the **SRP Batcher** (`m_UseSRPBatcher: 1` on PC and Quest). Keep materials SRP-batcher compatible: one `UnityPerMaterial` CBUFFER, no per-material `MaterialPropertyBlock` when batching matters. [local: URP/Presets/QualitySettings/PipelineAsset - PC 3 High.asset:58] [local: URP/Presets/QualitySettings/PipelineAsset - Quest.asset:58]
- URP/Lit compiles `multi_compile_instancing`; LitMAS does not. Use GPU instancing for repeated URP/Lit props, and SRP batching/static batching for LitMAS props. [local: URP/Shaders/Lit.shader:143] [local: URP/Shaders/LitMAS/LitMASInclude/Forward.hlsl:128]

### 9.6 Renderer material slots

Material-switch components address materials by **index**:

- SDK `MaterialSwitchActuator` has `_renderers` (`Renderer[]`), `_materialIndex` (`int[]`), `_offMat`, `_onMat`; `Reset()` fills index 0. Arrays are parallel: each renderer has one index. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/MaterialSwitchActuator.cs:12-22,46-61]
- The wiki documents the same: "If a Renderer has multiple materials, the Material Index list allows specific materials to be targeted for switching based on their material index." [wiki: Fixtures.md]
- If a renderer's `sharedMaterials.Length` shrinks, an index that was valid becomes out of range; the switch silently targets nothing or throws. Keep slot order stable when authoring LODs/variants. [INFERENCE from index-based lookup; no guard in the SDK class]

## 10. Quest vs PC, variants, and stripping

| Constraint | PC | Quest | Evidence |
|---|---|---|---|
| Graphics API | DX11 | Vulkan | validation rule; local ProjectSettings lists Vulkan for Android |
| Texture compression | default | ASTC | validation rule; `m_Format: 3` |
| Normal map encoding | default | XYZ | validation rule; `m_Encoding: 0` |
| Lightmap encoding | High | High | validation rule; `m_EncodingQuality: 2` |
| LitMAS path | DX11 subshader (`#pragma exclude_renderers vulkan`) | Vulkan subshader (`#pragma only_renderers vulkan`, target 5.0) | `LitMAS.shader:47,166-192` |
| HDR | on | off | pipeline assets |
| MSAA | 4 | 1 | pipeline assets |
| SSR | on | off | pipeline assets |

[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:79-99] [local: Bonerlabs/ProjectSettings/ProjectSettings.asset:427-430,477-481,485-487] [local: URP/Shaders/LitMAS/LitMAS.shader:47,166-192]

Shader variant stripping:

- URP logs all shader variants at `m_ShaderVariantLogLevel: 2` (`All Shaders`) on both pipeline assets; use the build log to see what was compiled/stripped. [local: URP/Presets/QualitySettings/PipelineAsset - PC 3 High.asset:72] [local: URP/Runtime/Data/UniversalRenderPipelineAsset.cs:83-90]
- A shader referenced only by `Shader.Find`/runtime-created material can be stripped from the player. Reference every runtime shader from a material/prefab included in the pallet, or add it to Always Included Shaders.
- Content pallets are built per platform (the installed addressables group is `StandaloneWindows64`). A Windows-built pallet is not a Quest pallet; shaders/variants/textures are platform-specific. [local: GAME/] [INFERENCE: per-platform addressables layout]

## 11. Failure table

| Symptom | Likely cause | Fix | Evidence |
|---|---|---|---|
| Mesh is bright magenta/pink | Shader missing or failed to compile for the current pipeline/platform | Use `URP/Lit (PBR Workflow)` or a shipped SLZ shader; check the exact shader name; rebuild for the target platform | LitMAS Triplanar falls back to `Hidden/InternalErrorShader` [local: URP/Shaders/LitMAS/LitMAS_Triplanar.shader:311]; URP has `Hidden/Universal Render Pipeline/FallbackError` |
| Avatar previews at Body Mall but is invisible in game | Custom/non-URP shader on avatar materials | Set every material to `Universal Render Pipeline/Lit (PBR Workflow)` | [wiki: Avatars.md] |
| Sky is black | No BonelabSky/sky mesh; default Unity sky disabled | Add `Assets/SLZShaders/BonelabSky/prefabs/Sky_Prefab.prefab`; use `SLZ/Sky With Fog` + `Sky_Mesh` | [local: URP/ModResources/SLZShaders~/BonelabSky/README.txt] |
| Everything is too glossy after adding a normal map | LitMAS adds `normalMap.b - 1` to smoothness | Author normal maps with standard B (Z≈1); reduce `_MetallicGlossMap` B/smoothness | [local: URP/Shaders/LitMAS/LitMASInclude/Forward.hlsl:306-307] |
| LitMAS Standard won't cut out | LitMAS Standard is opaque-only; no clip | Use `URP/Lit` or `SLZ/Lit MAS Transparent` | [local: URP/Shaders/LitMAS/LitMAS.shader:32] |
| Project reports "SLZ Shaders Not Found" | `Assets/SLZShaders` missing (Extended validation) | Menu `Stress Level Zero/URP Additional Asset Manager` → *Install Bonelab Shaders* | [local: Extended/Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowSDKExternalValidationRules.cs:75-80] |
| Material switcher switches wrong slot | `_materialIndex` points at a different slot after material array edit | Reassign `_materialIndex` per renderer; keep slot order stable | [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/MaterialSwitchActuator.cs:12-22] |
| Decal not visible | Decal material not spawned by SurfaceData; quad culled/queue opaque | Use game decal materials with `_ZWrite=0`, queue 3000, negative offset; drive via SurfaceData | [local: GAME/deduped_assets_material — `BulletDecal_concrete_A`] |

## Recipes

### R1 — Create a correct URP/Lit material from script

```csharp
using UnityEngine;
using UnityEngine.Rendering;

static Material MakeUrpLit(Texture2D albedo, Texture2D normal, Texture2D mas, Texture2D emission = null)
{
    var sh = Shader.Find("Universal Render Pipeline/Lit (PBR Workflow)");
    if (sh == null) throw new System.Exception("SLZ URP Lit shader not installed");
    var m = new Material(sh) { name = "MAT_NewProp" };

    m.SetTexture("_BaseMap", albedo);
    m.SetColor("_BaseColor", Color.white);

    m.SetTexture("_BumpMap", normal);
    m.SetFloat("_BumpScale", 1f);
    m.EnableKeyword("_NORMALMAP"); // shader feature; required for script-created material

    m.SetTexture("_MetallicGlossMap", mas); // R metallic, G AO, B detail mask, A smoothness
    m.EnableKeyword("_METALLICSPECGLOSSMAP");
    m.SetFloat("_Metallic", 1f);    // multiplier when no map; ignored with map
    m.SetFloat("_Smoothness", 1f);  // multiplies map alpha

    if (emission != null) {
        m.SetTexture("_EmissionMap", emission);
        m.SetColor("_EmissionColor", Color.white * 2f);
        m.EnableKeyword("_EMISSION");
    }
    return m;
}
```

[local: URP/Shaders/Lit.shader:1,8-16,34-43,110,118-119]

### R2 — Make a URP/Lit material transparent or alpha-clipped

```csharp
static void SetTransparent(Material m)
{
    m.SetFloat("_Surface", 1f);
    m.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
    m.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
    m.SetFloat("_ZWrite", 0f);
    m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
    m.renderQueue = (int)RenderQueue.Transparent;
}

static void SetAlphaClip(Material m, float cutoff = 0.5f)
{
    m.SetFloat("_AlphaClip", 1f);
    m.SetFloat("_Cutoff", cutoff);
    m.EnableKeyword("_ALPHATEST_ON");
    m.renderQueue = (int)RenderQueue.AlphaTest;
}
```

[local: URP/Shaders/Lit.shader:50-56,99-101] [local: GAME/deduped_assets_material — `Decor3` uses `_AlphaClip 1`, `_Cutoff 0.587`]

### R3 — Convert a Built-in Standard material in place

| Built-in Standard | URP/Lit (this fork) |
|---|---|
| `_MainTex` / `_Color` | `_BaseMap` / `_BaseColor` |
| `_Glossiness` | `_Smoothness` |
| `_MetallicGlossMap` (`_METALLICGLOSSMAP`) | `_MetallicGlossMap` (`_METALLICSPECGLOSSMAP`) |
| `_Mode` 0/1/2/3 | `_Surface` / `_AlphaClip` / blend state |
| `_ALPHABLEND_ON` | `_SURFACE_TYPE_TRANSPARENT` |
| `_DetailAlbedoMap`, `_DetailNormalMap`, `_OcclusionMap` | `_DetailMap`; AO in MAS G |

```csharp
#if UNITY_EDITOR
using UnityEditor; using UnityEngine;

static void ConvertStandardToUrp(Material m)
{
    if (m.shader == null || m.shader.name != "Standard") return;
    var baseMap = m.GetTexture("_MainTex"); var baseCol = m.GetColor("_Color");
    var bump = m.GetTexture("_BumpMap"); var metal = m.GetTexture("_MetallicGlossMap");
    var emisMap = m.GetTexture("_EmissionMap"); var emisCol = m.GetColor("_EmissionColor");
    float smooth = m.GetFloat("_Glossiness"), mode = m.GetFloat("_Mode");

    m.shader = Shader.Find("Universal Render Pipeline/Lit (PBR Workflow)");
    m.SetTexture("_BaseMap", baseMap); m.SetColor("_BaseColor", baseCol);
    m.SetTexture("_BumpMap", bump); m.SetTexture("_MetallicGlossMap", metal);
    m.SetFloat("_Smoothness", smooth);
    m.SetTexture("_EmissionMap", emisMap); m.SetColor("_EmissionColor", emisCol);
    if (bump) m.EnableKeyword("_NORMALMAP");
    if (metal) m.EnableKeyword("_METALLICSPECGLOSSMAP");
    if (mode >= 1f) { m.SetFloat("_AlphaClip", 1f); m.SetFloat("_Cutoff", .5f); m.EnableKeyword("_ALPHATEST_ON"); }
    if (mode >= 2f) { m.SetFloat("_Surface",1f); m.SetFloat("_SrcBlend",5f); m.SetFloat("_DstBlend",10f); m.SetFloat("_ZWrite",0f); m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT"); m.renderQueue=3000; if (mode >= 3f) m.EnableKeyword("_ALPHAPREMULTIPLY_ON"); }
    EditorUtility.SetDirty(m);
}
#endif
```

Then delete any `_DetailAlbedoMap`/`_DetailNormalMap`/`_OcclusionMap` assignments: this fork uses `_DetailMap` and packs AO in the metallic map. [local: URP/Shaders/Lit.shader:32,38-43] [local: URP/Shaders/LitInput.hlsl:226-245,281] [INFERENCE: `_Mode` semantic mapping from Built-in Standard]

### R4 — Wire a `MaterialSwitchActuator` (private fields)

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;
using SLZ.Marrow.Circuits;

static void WireMaterialSwitch(GameObject go, Renderer[] renderers, int[] indices,
                               Material off, Material on, float low = 0.05f, float high = 0.95f)
{
    var act = go.GetComponent<MaterialSwitchActuator>() ?? go.AddComponent<MaterialSwitchActuator>();
    var so = new SerializedObject(act);

    var r = so.FindProperty("_renderers");
    r.arraySize = renderers.Length;
    for (int i = 0; i < renderers.Length; i++) r.GetArrayElementAtIndex(i).objectReferenceValue = renderers[i];

    var idx = so.FindProperty("_materialIndex");
    idx.arraySize = indices.Length;
    for (int i = 0; i < indices.Length; i++) idx.GetArrayElementAtIndex(i).intValue = indices[i];

    so.FindProperty("_offMat").objectReferenceValue = off;
    so.FindProperty("_onMat").objectReferenceValue = on;
    so.FindProperty("lowThreshold").floatValue = low;
    so.FindProperty("highThreshold").floatValue = high;
    so.ApplyModifiedPropertiesWithoutUndo();
    EditorUtility.SetDirty(act);
}
#endif
```

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/MaterialSwitchActuator.cs:10-30]

### R5 — Sky and volumetrics setup

1. Copy/instantiate `Assets/SLZShaders/BonelabSky/prefabs/Sky_Prefab.prefab` into the level. Do not enable Occluder/Occludee Static on it. [local: URP/ModResources/SLZShaders~/BonelabSky/README.txt]
2. Add `GameObject/Light/Baked Volumetric Area`, position/scale it to the play space; keep `TexelDensity` around 5 for large areas. [local: URP/Runtime/Volumetrics/BakedVolumetricArea.cs:197-205]
3. Bake with `Stress Level Zero/Volumetric Baking`; assign the resulting `Texture3D` to `bakedTexture`. [local: URP/Editor/VolumetricBakingWindow.cs:25,155-166]
4. Add a global Volume with the `Atmospherics/Volumetrics` override; set `FogViewDistance`, `FogBaseHeight`, `FogMaxHeight`, and optionally `SkyTexture`. [local: URP/Runtime/Overrides/Volumetrics.cs:10-52]

### R6 — Add a decal material by hand (static grime)

Use `SLZ/Decal Lit Parallax` with `_BaseMap`, `_NormalMap`, `_MetallicSmoothness`, `_Height`; set `_Surface=1`, `_SrcBlend=5`, `_DstBlend=10`, `_ZWrite=0`, `_OffsetFactor=-2`, renderQueue 3000, `_HeightOffset≈0.37`. For gameplay bullet/blunt decals, do not place quads: let `ImpactProperties`/`SurfaceData` spawn them. [local: GAME/deduped_assets_material — `BulletDecal_concrete_A`] [game: Il2CppSLZ.Marrow.dll — SurfaceData/DecalProjector]

## Gotchas

- `_MainTex`/`_Color`/`_Glossiness` still exist as hidden/obsolete properties in the fork; setting them does not replace `_BaseMap`/`_BaseColor`/`_Smoothness` for all passes. Use the URP names.
- LitMAS Standard's material GUI sets blend/render queue; editing YAML by hand without `_BlendSrc/_BlendDst/_ZWrite` produces opaque draws. [local: URP/Editor/ShaderGUI/UIClasses/SurfaceTypeField.cs:95-96]

## Verification notes

- Enumerated shader/material objects with UnityPy 1.25.4 over the BONELAB addressables: `deduped_assets_shader` (139 unique shader names, 90 `SLZ/*`), `deduped_assets_material` (1057 Material objects, shader distribution table), avatar bundle group (35 materials), spawnables group (257 materials). Built-in bundle (34 shaders) and `globalgamemanagers.assets` (39) enumerated separately.
- Read `URP/package.json` (SLZ fork `8148.0.7-4`), `URP/Shaders/Lit.shader`, `LitInput.hlsl`, all 7 `Shaders/LitMAS/*.shader`, `LitMASInclude/Forward.hlsl`, `ModResources/ExtractAssets.cs`, `URPModSetupUI.cs`, `PlatformQualitySetter.cs`, `SurfaceTypeField.cs`, `Volumetrics.cs`, `BakedVolumetricArea.cs`, `VolumetricBakingWindow.cs`, quality presets/pipeline assets, and all four forward renderer assets.
- Read SDK `package.json`, `Editor/Assets/Shaders` (3 ShaderGraphs), `Editor/Assets/Materials` (4), `Editor/Assets/Scene Template` (scene, skybox, post profile, lighting), `MarrowGenericValidationRules.cs`, `SurfaceDataCard.cs`, `MaterialSwitchActuator.cs`; Backlot grid/circuit materials and textures.
- Decompiled `Il2CppSLZ.Marrow.dll` types `Il2CppSLZ.Data.SurfaceData`, `Il2CppSLZ.VFX.DecalProjector`, `Il2CppSLZ.Marrow.Warehouse.SurfaceDataCard`, `Il2CppSLZ.Marrow.Circuits.MaterialSwitchActuator` with ilspycmd 11.2.0.
- Did not enter Play Mode, open Unity, or modify the project; no visual claims are asserted beyond shader/renderer state read from assets.

## Open questions

- Does BONELAB's shipped runtime use the PC or Quest `ForwardRenderer` settings exactly as serialized in the URP package, or does the game override them at startup? The package assets are the only local evidence; no runtime dump was inspected.
