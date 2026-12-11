---
title: Avatar and rig authoring
applies_to: Marrow SDK 1.2.0 / 1.2.1 (identical avatar code), BONELAB 1.744.58126, Extended 1.2.1
confidence: high (field/type facts), medium (runtime behavior inferred from IL2CPP stubs)
last_verified: 2026-12-12
---

# Avatar and Rig Authoring

## TL;DR

- A BONELAB avatar is a **Prefab** (Humanoid `Animator` + `SLZ.VRMK.Avatar`) wrapped in an **`AvatarCrate`** (`crate-avatar#0` in pallet JSON).
- `SLZ.VRMK.Avatar` in the SDK is a **data bag**: serialized fields plus `GuessLimbAxis` and body-geometry math (`AvatarSoftBody`). Almost everything gameplay-visible is added by the game's `Il2CppSLZ.VRMK.Avatar`.
- Only `wristLf`/`wristRt` bone **fields** are required by the script; every other Humanoid bone except an explicit optional list is required by the **editor validator** (and by the wiki: "All other bones are required even if they are listed as optional in Unity"). [wiki: Avatars.md]
- Eye position is mandatory: Eye bones **or** `eyeCenterOverride`. All body measurements are **fractions of eye height**, not of mesh size.
- Ellipse values (`_chestEllipseX`, `_waistEllipseZ`, `_hipsEllipseNegZ`, …) are ratios of eye height. They drive the scene-view body gizmos and the runtime's generated body/limb meshes.
- `AudioVarianceData` holds only `audioClips`; the game picks a random clip per event. The SDK `Avatar` exposes 10 slots, the runtime exposes 19 (the same 10 plus impacts, spawn, agro, unAgro).
- Hand poses are `HandPose` ScriptableObjects (script GUID `c8dee6e90fb12c2b7cf1301d97ee90d8` in Extended); a `Grip` stores one `handPose`, and `HandPoseAnimator` applies it. `HandPose2` is a newer variant with per-axis pose arrays.
- `AvatarCrate` is empty (`class AvatarCrate : SpawnableCrate`). Its serialized state is `GameObjectCrate`'s: `_mainAsset`, `_previewMesh`, `_customQuality`, `_previewMeshQuality`, `_maxLODLevel`, `_colliderBounds`.
- Avatar scale is the prefab root's transform scale combined with eye height measured at runtime `[INFERENCE]`; real mods ship one prefab/crate per size (e.g. "1.0 Scale", "1.25 Scale").
- Editor red dot at `position + rotation*(-1,1,0)` means: no Animator, no eye bone/override, missing required bone/ref, or missing wrist field. It is drawn only while the Avatar is selected.

## Deep dives

- `33-avatar-modding-and-import.md` — Blender/VRM/VRoid/FBX import, Unity/VRMK setup, materials, `AvatarCrate` packing, pack/test loop, import traps.
- `34-avatar-runtime-and-selection.md` — `RigManager` lifecycle, selection/save APIs, gameplay props, LabFusion avatar sync, runtime recipes.
- `35-avatar-performance-and-case-studies.md` — installed-avatar corpus metrics, PC/Quest budgets, optimization recipes, case studies, release checklist.

## 1. Type model

### 1.1 Assembly / file layout (1.2.0 and 1.2.1 — files byte-identical)

| Piece | Path | Kind |
|---|---|---|
| `SLZ.VRMK.Avatar` (fields, `GuessLimbAxis`, `Reset`) | `Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs` | runtime assembly, compiled |
| `Avatar` body math (`SoftEllipse`, `SoftBulge`, curves) | `Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs` | runtime assembly, compiled |
| `Avatar` scene gizmos (`OnDrawGizmosSelected`) | `Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs` | runtime assembly, compiled |
| `AvatarEditor` (custom inspector + scene handles + validation) | `Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs` | editor-only |
| `SLZ.Marrow.Warehouse.AvatarCrate` | `Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AvatarCrate.cs` | runtime assembly |
| `SLZ.Data.AudioVarianceData` | `Scripts/SLZ.Marrow/SLZ.Data/AudioVarianceData.cs` | runtime assembly |
| Game `Il2CppSLZ.VRMK.Avatar` | `Il2CppSLZ.Marrow.dll` (decompiled) | game runtime, adds stats/measurements/19 audio slots |

`Avatar` is declared `[AddComponentMenu("MarrowSDK/Avatar")]`, `[HelpURL("…/wiki/Avatars")]`, `partial` across the three files. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:12-17]

The game runtime type declares the same nested classes (`Constants`, `ArtOffsets`, `PoseOffsets`, `HandSchematic`, `ArtTransforms`, `SoftBulge`, `SoftEllipse`) plus a compiler-generated `__c`; it does **not** re-declare the editor. [game: Il2CppSLZ.Marrow.dll] (`Il2CppSLZ.VRMK.Avatar`)

### 1.2 Serialized fields — references and meshes

All are public (Unity serializes public fields) unless noted.

| Field | Type | Default | Tooltip / inspector label |
|---|---|---|---|
| `animator` | `Animator` | — | "Avatar Animator" — "Required Animator for the Avatar" (editor label) |
| `requiredBonesOrRefsMissing` | `bool` | `false` | `[HideInInspector]`; set by the editor, read by gizmos; not an authoring field |
| `eyeCenterOverride` | `Transform` | — | "Use this to override eyeCenter in case an avatar doesn't feature eye bones" |
| `bodyMeshes` | `SkinnedMeshRenderer[]` | — | "Required field for all meshes that are not seperate head or hair meshes" |
| `headMeshes` | `SkinnedMeshRenderer[]` | — | "Optional field for models with seperate head mesh(es)" |
| `hairMeshes` | `SkinnedMeshRenderer[]` | — | "Optional field for all meshes related to the hair" |
| `eyeOffset` | `float` (`[Range(0f,.16f)]`) | `.02f` | "Z Offset for the eyes, use this to push the face mesh out of the way of the players view" |

[src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:19-31] [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:335]

`Reset()` auto-fills: `animator = GetComponent<Animator>()`; `wristLf/wristRt` from `HumanBodyBones.LeftHand/RightHand`; `bodyMeshes` = all child `SkinnedMeshRenderer`s whose name does **not** contain "head" (ordinal, case-insensitive) when at least one exists. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:835-857]

### 1.3 Serialized fields — Y landmarks and torso ellipses

Every value is `[SerializeField]` on a private/protected backing field and surfaced through a PascalCase property (`WaistY`, `ChestEllipseZ`, …). Ranges are `[Range]` attributes in the source.

| Backing field | Property | Type | Range | Default | Tooltip (verbatim) |
|---|---|---|---|---|---|
| `_headTop` | `HeadTop` | float | `.02`–`.2` | `.068` | "Crown of head Y from EyeHeight / eyeHeight. Default is .068" |
| `_chinY` | `ChinY` | float | `.02`–`.2` | `.068` | — |
| `_underbustY` | `UnderbustY` | float | `Constants.UnderbustYMin/Max` (.3–.4) | `.35` | — |
| `_waistY` | `WaistY` | float | `.5`–`.7` | `.62` | — |
| `_highHipY` | `HighHipsY` | float | `.75`–`.85` | `.81` | — |
| `_crotchBottom` | `CrotchBottom` | float | `.02`–`.2` | `.04` | "Bottom of crotch from hipCenter / eyeHeight. Default is .04" |
| `_headEllipseX` | `ForeheadEllipseX` | float | `.02`–`.2` | `.044` | "Forehead Width on X / AvatarHeight. Default is .044" |
| `_jawEllipseX` | `JawEllipseX` | float | `.02`–`.2` | `.044` | "Jaw Width on X / AvatarHeight. Default is .044" |
| `_neckEllipseX` | `NeckEllipseX` | float | `.018`–`.08` | `.035` | "Neck Width on X / AvatarHeight. Default is .04" |
| `_chestEllipseX` | `ChestEllipseX` | float | `.04`–`.24` | `.1` | "Chest Width on X / AvatarHeight. Default is .1" |
| `_waistEllipseX` | `WaistEllipseX` | float | `.04`–`.24` | `.091` | "Waist Width on X / AvatarHeight. Default is .09" |
| `_highHipsEllipseX` | `HighHipsEllipseX` | float | `.04`–`.24` | `.091` | "High Hips Width on X / AvatarHeight. Default is .09" |
| `_hipsEllipseX` | `HipsEllipseX` | float | `.04`–`.24` | `.091` | "Hips Width on X / AvatarHeight. Default is .09" |
| `_headEllipseZ` | `ForeheadEllipseZ` | float | `.02`–`.2` | `.06` | "Forehead Z Fwd / AvatarHeight. Default is .06" |
| `_jawEllipseZ` | `JawEllipseZ` | float | `.02`–`.2` | `.06` | "Jaw Z Fwd / AvatarHeight. Default is .06" |
| `_neckEllipseZ` | `NeckEllipseZ` | float | `.018`–`.08` | `.04` | "Neck Z / AvatarHeight. Default is .04" |
| `_sternumEllipseZ` | `SternumEllipseZ` | float | `.01`–`.24` | `.052` | "Sternum Z / AvatarHeight. Default is .068" |
| `_chestEllipseZ` | `ChestEllipseZ` | float | `.01`–`.24` | `.076` | "Chest Width on Z / AvatarHeight. Default is .068" |
| `_waistEllipseZ` | `WaistEllipseZ` | float | `.01`–`.24` | `.075` | "Waist Width on Z / AvatarHeight. Default is .068" |
| `_highHipsEllipseZ` | `HighHipsEllipseZ` | float | `.01`–`.24` | `.07` | "High Hips Width on Z / AvatarHeight. Default is .068" |
| `_hipsEllipseZ` | `HipsEllipseZ` | float | `.01`–`.24` | `.07` | "Hips Width on Z / AvatarHeight. Default is .068" |
| `_headEllipseNegZ` | `ForeheadEllipseNegZ` | float | `.02`–`.2` | `.06` | "Forehead Z Neg / AvatarHeight. Default is .06" |
| `_jawEllipseNegZ` | `JawEllipseNegZ` | float | `.02`–`.2` | `.06` | "Jaw Z Neg / AvatarHeight. Default is .06" |
| `_neckEllipseNegZ` | `NeckEllipseNegZ` | float | `.018`–`.08` | `.03` | "Neck Z / AvatarHeight. Default is .03" |
| `_sternumEllipseNegZ` | `SternumEllipseNegZ` | float | `.01`–`.22` | `.052` | "Sternum Neg Z / AvatarHeight. Default is .068" |
| `_chestEllipseNegZ` | `ChestEllipseNegZ` | float | `.01`–`.22` | `.07` | "Chest Width on Neg Z / AvatarHeight. Default is .068" |
| `_waistEllipseNegZ` | `WaistEllipseNegZ` | float | `.01`–`.22` | `.06` | "Waist Width on Neg Z / AvatarHeight. Default is .06" |
| `_highHipsEllipseNegZ` | `HighHipsEllipseNegZ` | float | `.01`–`.22` | `.07` | "High Hips Width on Neg Z / AvatarHeight. Default is .07" |
| `_hipsEllipseNegZ` | `HipsEllipseNegZ` | float | `.01`–`.22` | `.08` | "Hips Width on Neg Z / AvatarHeight. Default is .068" |

[src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:559-669]

Gotcha: several tooltips still quote an older default (`.068`) that no longer matches the field default (`.052` / `.076` / `.075` / `.07` / `.08`). Trust the default column, not the tooltip. Note also the **X values have no NegZ counterpart** — the model assumes bilateral symmetry on X; only Z is split front/back.

`Constants` (nested `public class`): `UnderbustYMin 0.3`, `UnderbustYMax 0.4`, `UnderbustYDefault 0.35`, `WaistYMin 0.5`, `WaistYMax 0.7`, `WaistYDefault 0.62`, `HighHipYMin 0.75`, `HighHipYMax 0.85`, `HighHipYDefault 0.81`, `CrotchBottomMin 0.02`, `CrotchBottomMax 0.2`, `CrotchBottomDefault 0.04`. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:713-727]

### 1.4 Serialized fields — limb ellipses (8 × `SoftEllipse`)

| Fields | Default |
|---|---|
| `_thighUpperEllipse`, `_kneeEllipse`, `_calfEllipse`, `_ankleEllipse` | `new SoftEllipse(.03f, 0f, .03f, 0f)` each |
| `_upperarmEllipse`, `_elbowEllipse`, `_forearmEllipse`, `_wristEllipse` | `new SoftEllipse(.03f, 0f, .03f, 0f)` each |

[src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:671-685]

`SoftEllipse` (nested `public struct`): `Constants.RadiusMin .01`, `RadiusMax .1`, `RadiusDefault .03`, `BiasMin -1`, `BiasMax 1`, `BiasDefault 0`; fields `XRadius`, `XBias`, `ZRadius`, `ZBias`, each `[Range]`-constrained; ctor `SoftEllipse(xRadius = .03f, xBias = 0f, zRadius = .03f, zBias = 0f)`. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:12-40]

### 1.5 Serialized fields — soft bulges (6 × `SoftBulge`)

`bulgeBreast`, `bulgeUpperBack`, `bulgeAbdomen`, `bulgeLowerBack`, `bulgeGroin`, `bulgeButt` (public fields, default-constructed → `SoftBulge()` defaults). [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:686-691]

`SoftBulge` fields and defaults from its parameterless ctor:

| Field | Range | Default |
|---|---|---|
| `apexX` | 0–90 | `26` |
| `apexY` | .01–.99 | `.5` |
| `apexZ` | 0–.08 | `0` |
| `upperY` | 0–1 | `1` |
| `lowerY` | 0–1 | `1` |
| `innerX` | 0–80 | `26` |
| `outerX` | 0–80 | `32` |
| `roundUpperInner` | 0–1 | `.1` |
| `roundUpperOuter` | 0–1 | `0` |
| `roundLowerInner` | 0–1 | `.9` |
| `roundLowerOuter` | 0–1 | `.4` |
| `swellUpper` | 0–.5 | `.1` |
| `swellLower` | 0–.5 | `.2` |
| `swellInner` | 0–.5 | `.2` |
| `swellOuter` | 0–.5 | `.1` |
| `rigidity` | 0–1 | `.5` |
| `primaryRt`, `secondaryLf` | — | `Transform` hooks (runtime/gizmo anchors) |

[src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:42-170] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:171-195]

`ComputeBulge(yPerc, sin, bulgeYTop, bulgeYBot, onBack)` returns a local offset using `apexY` to place the apex between the two Y bounds, `apexX`/`innerX`/`outerX` as angular extents on the torso ring, the `round*` terms as easing, `swell*` as radial additions, and `apexZ` as the base protrusion. `rigidity` splits the result between hard torso and soft displacement in `GetSoftTorso`. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:78-160] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:212-244]

### 1.6 Serialized fields — audio + surface

| Field | Type |
|---|---|
| `footstepsWalk`, `footstepsJog`, `highFallOntoFeet` | `AudioVarianceData` |
| `smallEffort`, `bigEffort` | `AudioVarianceData` |
| `smallPain`, `bigPain` | `AudioVarianceData` |
| `dying`, `dead`, `recovery` | `AudioVarianceData` |
| `surfaceDataCard` | `DataCardReference<SurfaceDataCard>` (inspector label "SurfaceDataCard", tooltip "Data for the surface/physical material of the avatar") |

[src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:692-702] [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:366]

### 1.7 Nested types

| Type | Contents | Notes |
|---|---|---|
| `Constants` | 12 float consts (see 1.3) | used by `[Range]` |
| `SoftEllipse` | struct, 4 floats + 6 consts | limb cross-sections |
| `SoftBulge` | class, 16 floats + 2 Transforms | torso bulges |
| `HandSchematic` | struct: `Vector3 thumb1/index1/middle1/ring1/pinky1`; `float thumb2/thumb3/index2/index3/middle2/middle3/ring2/ring3/pinky2/pinky3`; 15-arg ctor | SDK declares it but only the runtime uses it (`handSchematicLf/Rt`; the defaults are `Avatar.HandSchematic.DefaultLf/DefaultRt`) [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:740-776] |
| `ArtOffsets`, `PoseOffsets`, `ArtTransforms` | empty classes | placeholders; serialized as empty objects in prefabs [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:730-738] [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:778-780] |

### 1.8 Editor-only vs runtime-only members

| Member | Where | Meaning |
|---|---|---|
| `RequiredAvatarBonesExist()` | `AvatarEditor.cs` | Enumerates every `HumanBodyBones` except optional list; writes `requiredBonesOrRefsMissing` |
| `RequiredWristBoneFieldsFilled()` | `AvatarEditor.cs` | Requires `wristLf`/`wristRt` |
| `RequiredBodyMeshesFilled()` | `AvatarEditor.cs` | Requires ≥1 non-null `bodyMeshes[0]` |
| `_hardTorsoHandles` / `_softTorsoHandles` | `AvatarEditor.cs` (public/private fields) | Scene-view handle toggles ("Edit Body" / "Edit Soft Body") |
| `OnDrawGizmosSelected()` | `AvatarGizmos.cs` | Runtime-assembly gizmos; drawn only when selected |
| `Reset()` | `Avatar.cs` | Component reset auto-fill |
| `PrecomputeAvatar()`, `PrecomputeAvatar(float eyeHeight)` | game runtime | Builds measurement caches |
| `RefreshBodyMeasurements()`, `RefreshBodyMeasurements(Avatar calibrationAvatar)` | game runtime | Recompute from a calibration avatar |
| `SetPlayerInseam(float inseem, float height)`, `SetPlayerWingspan(float wingspan, float height)` | game runtime | Calibration overrides |
| `ComputeMass(float normalizeTo82 = 0.5f)`, `ComputeBaseStats()` | game runtime | Fill `_mass*`, `_strength*`, `_agility`, `_speed`, `_vitality`, `_intelligence`, `_strengthGrip` |
| `OnWriteTransforms`, `OnRefreshBodyMeasurements` (`Action`) | game runtime | Hooks for `AvatarExtension` |
| `GenerateTorsoMesh`, `GenerateChestMesh`, `GeneratePelvisMesh`, `GenerateSkullMesh`, `GenerateSpineMesh`, `GenerateSpineLowMesh`, `GenerateArmUpperMesh`, `GenerateArmLowerMesh`, `GenerateLegUpperMesh`, `GenerateLegLowerMesh`, `GenerateBreastMesh`, `GenerateButtMesh` | game runtime | Public mesh generators consuming the ellipse/bulge data |
| `GetSoftTorso`, `GetSoftTorsoInMetersUsingBulge`, `GetSoftUpperArm/Leg`, `GetSoftLowerArm/Leg`, `GetTorsoEllipseInMeters`, `GetHandBounds`, `GetBreastRoot`, `SetTorsoFromCircumferences`, `TempCopyHands(Avatar)` | game runtime | Deformers/queries used by the player rig |

[src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:530-614] [game: Il2CppSLZ.Marrow.dll] (`Il2CppSLZ.VRMK.Avatar` method table)

### 1.9 SDK-vs-runtime field delta (the game Avatar is much richer)

Runtime adds, beyond the SDK fields listed above:

- **Stats** (all serialized floats in the game type): `_massHead`, `_massChest`, `_massPelvis`, `_massArm`, `_massLeg`, `_massTotal`, `_strengthUpper`, `_strengthLower`, `_intelligence`, `_agility`, `_speed`, `_vitality`, `_strengthGrip`.
- **Extra audio slots**: `torsoImpactSoft`, `torsoImpactHard`, `limbImpactSoft`, `limbImpactHard`, `headImpactSoft`, `headImpactHard`, `spawn`, `agro`, `unAgro`.
- **Derived measurements** (dozens): `_armLength`, `_armUpperLength`, `_armLowerLength`, `_carpalLength`, `_clavicleLength`, `_legUpperLength`, `_legLowerLength`, `_footLength`, `_armPercent`, `_shoulderToPalmPercent`, `_palmOffsetLength`, `_skullHeight`, `_chestHeight`, `_pelvisHeight`, `_height`, `_eyeHeight`, `_heightPercent`, `_eyeHeightPercent`, `_c1HeightPercent`, `_t1HeightPercent`, `_sacrumHeightPercent`, `_chestToShoulderPerc`, `_cervicalRom`, `_thoracicRom`, `_lumbarRom`, `_clavicularRom`, `_skullCameraLocal`, `_eyeLfLocal`, `_eyeRtLocal`, `_jawLocal`, `_palmLfLocalPerc`, `_palmRtLocalPerc`, spine segment percentages.
- **`surfaceData`** (runtime `SurfaceData`) alongside the serialized `surfaceDataCard`.
- **`_handSchematicLf`/`_handSchematicRt`** protected properties (get + protected set), `Avatar.HandSchematic.DefaultLf`/`DefaultRt` statics, and static default bulges on `Avatar.SoftBulge` (`DefaultBreastFemale`, `DefaultBreastMale`, `DefaultAbdomen`, `DefaultGroinMale`).
- **`hasUpperChest`**, `handSize`, `handSizeMult`, `tippyToeExtension`, `toeHeight`, `hipPelvisOffset`, `sternumOffset`, `palm*PosOffset`.

Consequence for authoring: values typed into the SDK inspector are the *only* inputs; the game derives height, mass, strength, collision volumes and velocity limits from them. There is no way in-editor to see the derived stats beyond the gizmos. [game: Il2CppSLZ.Marrow.dll] (SDK field list as cited above)

## 2. Rig requirements

### 2.1 Humanoid mapping (required)

Model import Rig tab: Animation Type **Humanoid**, Avatar Definition **Create From This Model**, Skin Weights **Standard 4 Bones**, keep **Strip Bones** on. If auto-mapping fails, Configure manually. [wiki: Avatars.md] (§Importing a Model)

The Avatar component needs an `Animator` whose `avatar` is humanoid; the editor and gizmos read everything through `animator.GetBoneTransform(...)`. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:530-537] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:52-68]

### 2.2 Required vs optional bones — exact validator logic

`RequiredAvatarBonesExist()` builds `optionalBones` then iterates **all** `HumanBodyBones` values, skipping `LastBone`, and reports every bone with `GetBoneTransform == null`.

Optional (never reported):

- `LeftEye`, `RightEye`, `Jaw`, `UpperChest`
- `LeftMiddleProximal/Intermediate/Distal`, `RightMiddle…` (3 + 3)
- `LeftLittleProximal/Intermediate/Distal`, `RightLittle…` (3 + 3)

Everything else must exist. In practice that means **required**: Hips, Spine, Chest, Neck, Head, Left/Right Shoulder, Left/Right UpperArm, Left/Right LowerArm, Left/Right Hand, Left/Right UpperLeg, Left/Right LowerLeg, Left/Right Foot, Left/Right Toes, and **Thumb, Index and Ring** proximal/intermediate/distal on both hands. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:547-600]

Note: Middle and Little fingers are optional only for the *bone-presence* check; hand poses still animate `middle*`/`pinky*` joints, so a rig without them will have static middle/little fingers. `[INFERENCE]` from `HandPose.PoseData` field names.

### 2.3 Eyes, eye height, and why everything is a ratio

- Eye presence check in the editor: `animator.GetBoneTransform(HumanBodyBones.LeftEye) == null && eyeCenterOverride == null` → warning HelpBox (not an error). The gizmo path treats the same condition as fatal and draws the red dot. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:542-545] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:18-24]
- Eye point: with both eye bones, `eyeWorld` is the midpoint of `LeftEye`/`RightEye`; `eyeCenterOverride.position` supplies the height and is the eye source only when eye bones are absent. With both an override and eye bones, the gizmo projects the override onto each eye's forward axis; it is a tuning shortcut, not the actual eye point.
- `eyeCenterHeight = (Inverse(animator.rotation) * (eyeWorld - animator.position)).y` — i.e. **height of the eye above the Animator root, in root space**; when an override is set, its position is used for this height calculation.
- Every ellipse, `_headTop`, `_chinY`, `_crotchBottom` is multiplied by this number. `_headTop` is "Crown of head Y from EyeHeight / eyeHeight", `_crotchBottom` is "Bottom of crotch from hipCenter / eyeHeight".

[src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:40-50] [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:656-657]

Implication: a body authored 10% too large in the FBX is not automatically corrected by ratios; ratios describe the *shape*, eye height sets the *scale*. `[INFERENCE]` consistent with runtime `PrecomputeAvatar(float eyeHeight)`.

### 2.4 Wrist fields

`wristLf`/`wristRt` are the only bone fields the script requires; use the Hand bone when no dedicated wrist exists ("Required Wrist Bone, use hand if no wrist bone"). Missing either produces an Error HelpBox and blocks scene handles entirely (`OnSceneGUI` returns). [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:602-612] [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:644-648]

Optional Marrow bones (foldout "Marrow Bones"): `neck2` ("Optional Neck 2 Bone"), `scapulaLf/scapulaRt` ("Optional Chest Scapula Bone"), `carpalLf/carpalRt` ("Optional Wrist Carpal Bone"). Twist foldout: `twistUpperArmLf/Rt`, `twistForearmLf/Rt`, `twistUpperThighLf/Rt` ("Optional … Twist Bone"). [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:375-401]

### 2.5 T-pose, axis consistency, scale

- Model must be in **T-pose**; A-pose "will likely encounter problems". Bones must be within ~45° of a proper T-pose, otherwise limbs can appear sideways in-game.
- Hand/finger local axes must be consistent with the arm bones (if +Z points down the arm, fingers' +Z also points down; if +Y runs shoulder→fingertip, fingers' +Y also points to tips). Inconsistent axes are the documented cause of mangled fingers in-game.
- Thumb is the exception (flexed/rotated away) but should still follow the same general orientation.
- Do scaling in the 3D app; leave Unity scale at `(1,1,1)`. Unity tolerates **small** scale changes **only on the prefab root**; large changes cause unexpected behavior.
- Blender FBX export: `Apply Scaling = FBX All`, disable `Add Leaf Bones`.

[wiki: Avatars.md] (§Preparing a Model for Import / Troubleshooting Tip)

### 2.6 Extra bones

Extra non-humanoid bones are allowed and are not validated; they simply ride the hierarchy. Heavy rat's-nest hands ("extra bones between the hand and thumb, multiple … connections between wrist/hand and fingers") are called out as a reason to re-rig. [wiki: Avatars.md]

`Strip Bones` should stay enabled "except in rare cases" — disabling it keeps extra bones but inflates the skeleton. [wiki: Avatars.md] (§The Rig Tab)

## 3. Body and soft-body tuning

### 3.1 What the values mean geometrically

- Y landmarks (`UnderbustY`, `WaistY`, `HighHipsY`, `CrotchBottom`) are fractions between **sternum** (midpoint of Left/Right UpperArm) and **hips** (midpoint of Left/Right UpperLeg). `CrotchBottom` extends below hips.
- X ellipse values are horizontal half-widths (in eye-height units) at head/jaw/neck/chest/waist/high-hips/hips.
- Z (`EllipseZ`) is forward half-depth; `NegZ` is backward half-depth. Asymmetry is expressed by Z ≠ NegZ (belly vs back, bust vs shoulder blades).
- Limb `SoftEllipse` values are radii (`.01`–`.1`, default `.03`) with bias `-1…1` shifting the ellipse within the limb.

[src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:75-110] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:149-190] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:12-40]

### 3.2 Gizmo color map (what the editor draws)

| Color | Meaning |
|---|---|
| red sphere | validation failure (Animator / eyes / required bones/refs / wrists) |
| green line | head-top line at `eyeCenterHeight*(1+_headTop)` |
| green spheres | eye points pushed forward by `eyeOffset * eyeCenterHeight` (radius `.005 * eyeCenterHeight`) |
| magenta | spine Y chain: sternum → underbust → waist → high hips → hips |
| white | torso +Z (front), −Z (back), and limb rings |
| cyan | torso X half (left side), mirrored to right |
| `(.667,1,1)` / `(.333,1,1)` | 30° front/side facets of the torso rings |
| red→green→blue gradient | `SoftBulge.rigidity` (red = 0 soft, green = .5, blue = 1 rigid) on bulge shells |

[src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:14-36] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:45-67] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:123-130] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:149-190] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:737-774]

### 3.3 Authoring workflow

1. Fill Animator, meshes, eye override, wrists → red dot disappears.
2. Toggle **Edit Body** (icon `d_AvatarMask On Icon`) in the inspector header; drag the dot handles in Scene view so the white/cyan/magenta wireframe hugs the mesh. This directly writes the `_…Ellipse` fields.
3. Toggle **Edit Soft Body** (`d_AvatarMask Icon`); handles edit `bulgeBreast`/`bulgeButt` only — the inspector exposes just those two (`Breast Soft Body`, `Butt Soft Body`) even though abdomen/upper-back/lower-back/groin exist. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:300-316] [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:494-500]
4. Adjust **Eye Offset** until the green eye dot sits just in front of the face surface (avoids seeing the inside of the head). [wiki: Avatars.md] (§Fine-Tuning)

### 3.4 Gameplay/collision impact (inferred)

The runtime generates body, limb, head and pelvis meshes from these values and computes mass and stats from them; the gizmos exist to keep those generated volumes inside the visible mesh, which is why the docs say misfit gizmos cause clipping. `[INFERENCE]` from `GenerateTorsoMesh/GenerateLimbMesh/ComputeMass` existing on the game `Avatar` and the editor help text "Getting these gizmos to closely fit the model will avoid visual clipping issues in-game." [wiki: Avatars.md] [game: Il2CppSLZ.Marrow.dll]

## 4. Audio

### 4.1 `AudioVarianceData`

```csharp
[CreateAssetMenu(fileName = "AudioVarianceData", menuName = "MarrowSDK/Audio Variance Data", order = 2)]
public class AudioVarianceData : ScriptableObject
{
    public AudioClip[] audioClips;
}
```

That is the entire SDK type; the game runtime `Il2CppSLZ.Data.AudioVarianceData` is identical (one field `audioClips`). There is no pitch/volume/weight field. [src: Scripts/SLZ.Marrow/SLZ.Data/AudioVarianceData.cs:7-11] [game: Il2CppSLZ.Marrow.dll] (`Il2CppSLZ.Data.AudioVarianceData`)

### 4.2 Slots

SDK `Avatar` (10): `footstepsWalk`, `footstepsJog`, `highFallOntoFeet`, `smallEffort`, `bigEffort`, `smallPain`, `bigPain`, `dying`, `dead`, `recovery`. Inspector exposes 9 of them, with these labels:

| Inspector label | Field | Tooltip |
|---|---|---|
| Footstep Walk | `footstepsWalk` | "Light walking Sound, falls back to a default step sound if empty" |
| Footstep Jog | `footstepsJog` | "Fast Sprinting Sound, falls back to a default step sound if empty" |
| High Fall On Feet | `highFallOntoFeet` | "Landing on your feet from a high distance" |
| Jump Effort | `bigEffort` | "Jumping Up Sound" |
| Small Pain | `smallPain` | "Pain Sound from Small Damage" |
| Big Pain | `bigPain` | "Pain Sound from Large Damage" |
| Dying | `dying` | "Sound played when dying" |
| Dead | `dead` | "Sound played when fully dead" |
| Recovery | `recovery` | "Sound played when recovering from dying" |

`smallEffort` exists but has **no inspector row** (only `bigEffort` is drawn). [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:692-701] [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:346-360]

Runtime additionally reads: `torsoImpactSoft`, `torsoImpactHard`, `limbImpactSoft`, `limbImpactHard`, `headImpactSoft`, `headImpactHard`, `spawn`, `agro`, `unAgro`. These cannot be authored from the SDK inspector; a mod that needs them must set them from code on the instantiated `Avatar` (or via a prefab YAML edit). [game: Il2CppSLZ.Marrow.dll]

### 4.3 Variant selection

The wiki states the intended behavior: adding more than one clip "will add variants to the sounds that weil be randomly played whenever the sound event is triggered". `[INFERENCE]` the implementation picks uniformly from `audioClips` (no weights exist in the type). Empty slots fall back to default step sounds for footsteps (per tooltip) and to no sound for one-shots. [wiki: Avatars.md] (§Adding Custom Sounds)

### 4.4 Asset creation and import advice

- Create via `Assets → Create → MarrowSDK → Audio Variance Data` or right-click in Project. One asset per event; put clips in `audioClips`.
- Supported formats per wiki: `.wav`, `.ogg`, `.mp3`.
- Import settings are not specified by the SDK. Recommended `[INFERENCE]`: mono, short clips, `Decompress On Load` for footsteps/pain, `Load In Background` off; avoid streaming for sub-second SFX. Keep clips under a few hundred KB each for Quest pallet size.

## 5. Hand poses

### 5.1 What a pose asset is

Two ScriptableObject types exist:

| Type | Namespace / file | Create menu | Shape |
|---|---|---|---|
| `HandPose` | `SLZ.Marrow` in the MarrowSDKExt package (`Scripts/SLZ.Marrow/SLZ/Marrow/HandPose.cs`); the repo-zip copy is `SLZ.Marrow.Data` (`SDK Extras/Assembly-CSharp/SLZ/Marrow/Data/HandPose.cs`); runtime is `Il2CppSLZ.Marrow.HandPose` | `StressLevelZero/HandPose` | `primaryAxis`, `secondaryAxis`, `wristOffset`, `swingRotationLimit`, `twistRotationLimit`, `PoseDataGroup[] poseData`, `leftOffsetRotation`, `rightOffsetRotation` |
| `HandPose2` | `SLZ.Data` — `Scripts/Assembly-CSharp/SLZ/Data/HandPose2.cs` | `StressLevelZero/HandPose2` | same plus `PoseDataGroup.neutral`, `pitchPositive/Negative`, `rollPositive/Negative`, `yawPositive/Negative`; static `leftArtToRigSpace`/`rightArtToRigSpace` |

`HandPose.PoseDataGroup` = `{ float radius; PoseData[] poseArray; }`. `HandPose.PoseData` = `nativePry` (Vector3), per-finger base rotations `thumb1/index1/middle1/ring1/pinky1` (Quaternion), per-joint curl floats `thumb2/thumb3/index2/index3/middle2/middle3/ring2/ring3/pinky2/pinky3`, plus `leftHandle`, `invLeftHandle`, `rightHandle`, `invRightHandle`, `leftArtHandle`, `rightArtHandle` (SimpleTransform). `HandPose2.PoseData` adds `float angle` and `inv*ArtHandle`. [local: marrow-research\extended\Marrow-ExtendedSDK\SDK Extras\Assembly-CSharp\SLZ\Marrow\Data\HandPose.cs:8-90; Marrow-ExtendedSDK-MAINTAINED\Scripts\Assembly-CSharp\SLZ\Data\HandPose2.cs:8-100]

### 5.2 Shipped pose set (`Data/HandPose`)

- 24 `.asset` files in `Marrow-ExtendedSDK-MAINTAINED/Data/HandPose` (the original repo's `SDK Extras/HandPoses` has 30, including `ballHandPose`, `GravityGun`, `ToolGunGrip`, `GlockMag`, `ClipboardGrip-Zeroed`, `CylinderGripSmallNoRotate`).
- Radius groups are in metres, e.g. `BoxCornerGrip` = `0.02135, 0.03734, 0.1213, 1`; `BarrelGrip` = `0.01894094, 0.07801862`; `Glock`/`M16`/`RifleMag` = single group at radius `0`.
- Each group holds 13 `poseArray` entries (one per grip rotation), e.g. `AngleForeGrip.asset` has `radius: 0` with 13 poses.
- `PinchGrip.asset` is **empty** (0 groups, 0 poses) in the maintained set — do not use it as a reference. [local: marrow-research\extended\Marrow-ExtendedSDK-MAINTAINED\Data\HandPose\*.asset]

Meta caveat: these assets carry `assetBundleName: <hash>.bundle` (residual from the ripped bundle) and script GUID `c8dee6e90fb12c2b7cf1301d97ee90d8`. Clear `assetBundleName` when reusing them in a new pallet, or the packer may tuck the asset into an unexpected bundle. [local: …\Data\HandPose\AngleForeGrip.asset.meta]

### 5.3 How poses are referenced

- `Grip` (weapon/interactable component) has `public HandPose handPose;` and APIs `SetHandPose(Hand, HandPose)`, `RemoveHandPose(Hand)`, `GetHandPose(Hand)`. [local: …\Marrow-ExtendedSDK\SDK Extras\Assembly-CSharp\SLZ\Interaction\Grip.cs:45,242-250]
- `HandPoseAnimator` (on a hand) holds `defaultHandPose`, `radius` `[0,2]`, `pitch/roll/yaw` `[-90,90]`, handedness, and the art transforms `hand2Art`, `thumb1..3`, `index1..3`, `middle1..3`, `ring1..3`, `pinky1..3` that receive the pose. [local: MarrowSDKExt\Scripts\SLZ.Marrow\SLZ\Marrow\HandPoseAnimator.cs:10-90]
- `HandPoseViewer` (authoring/debug component) can load `handPoseToLoadFrom`, edit at `radiusGroupId` `[0,5]` / `poseId` `[0,18]`, view at `radius` `[0,2]` + `pitch/roll/yaw`, and save into `handPoseToSaveTo`; it references a `Grip` and `HandPoseAnimator`. [local: …\SLZ\Data\HandPoseViewer.cs:13-45]
- NPCs use `SubBehaviourHandPose.SetHandPose(HandPose, int handIndex, float blendTime = 0.25f, thumb/index/middle/ring/pinky = 1)`. [local: …\PuppetMasta\SubBehaviourHandPose.cs:109]
- Avatars do **not** own hand poses. The avatar supplies hand geometry/bone lengths (`HandSchematic`, `handSize`), and the hand-side `HandPoseAnimator` applies the pose scaled to that hand. `[INFERENCE]` from field sets; no `HandPose` field exists on `Avatar`.

`HandPose2AnimationManager` is an **empty MonoBehaviour** in the dummy scripts (stripped body) — do not depend on it in-editor. [local: …\SLZ\Utilities\HandPose2AnimationManager.cs]

### 5.4 Adding a custom pose

1. Ensure the Extended scripts defining `HandPose` (or `HandPose2`) are present and compile — the create menu is `StressLevelZero/HandPose` (`New Hand Pose`) or `StressLevelZero/HandPose2` (`NewHandPose2`).
2. Create the asset, set `primaryAxis`/`secondaryAxis`/`wristOffset`, `swingRotationLimit`, `twistRotationLimit`.
3. Add one `poseData` group per grip radius (metres). Author the 13 pose entries — easiest via `HandPoseViewer` in Edit mode on a rigged hand with a `Grip`.
4. Assign it to the `Grip.handPose` of the weapon/interactable, or `HandPoseAnimator.defaultHandPose` for a static hand pose.
5. If shipping it, the asset must be inside the packed pallet (directly referenced by a crate prefab, or included via pallet asset references) — otherwise the in-game bundle has a null reference. `[INFERENCE]` from standard bundle dependency packing.

### 5.5 Naming / GUID caveats

- Asset names are used as the human-facing pose name only; no code parses them. Convention in the shipped set: `<Item><GripVariant>` (`Glock`, `GlockMagPalmed`, `M16ForwardHandMag`, `CylinderGripLarge`).
- The script GUID must match the `HandPose` class in the project. MarrowSDKExt ships `HandPose.cs.meta` with `guid: c8dee6e90fb12c2b7cf1301d97ee90d8` — matching the shipped assets. The repo zip's `SDK Extras/.../HandPose.cs.meta` uses `62218a798d312bd4f9be31a108a43b5b`, which **does not** match those assets: dropping the repo zip in without the git package yields "missing script" on every pose. Pick one source of the script, not both.
- Duplicating a `HandPose` asset keeps the script GUID (fine) but Unity generates a fresh asset GUID; re-assign references after duplication.

## 6. Avatar crate

### 6.1 Type chain and serialized fields

`AvatarCrate : SpawnableCrate : GameObjectCrate : CrateT<GameObject>`. `AvatarCrate` adds nothing:

```csharp
public class AvatarCrate : SpawnableCrate { }   // entire AvatarCrate.cs (9 lines)
```

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AvatarCrate.cs:7-9]

Inherited serialized fields (all `[SerializeField]`, exposed as properties):

| Field | Type | Default | Property |
|---|---|---|---|
| `_mainAsset` | `MarrowGameObject` (formerly serialized as `_assetReference`) | — | `MainAsset` / `MainGameObject` |
| `_previewMesh` | `MarrowAssetT<Mesh>` | empty | `PreviewMesh` |
| `_customQuality` | `bool` | `false` | `CustomQuality` |
| `_previewMeshQuality` | `float` `[Range(0,1)]` | `0.5` | `PreviewMeshQuality` |
| `_maxLODLevel` | `int` `[Range(0,5)]` | `0` | `MaxLODLevel` |
| `_colliderBounds` | `Bounds` | zero | `ColliderBounds` |

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:21-62]

Plus `Crate`'s `_tags` (`List<string>`), `_boneTags` (`TagList`), and every `Scannable` field (`_title`, `_description`, `_barcode`, …). `Crate.Pack` writes `mainAsset` (GUID string) and `tags` (array). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:100-105] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:43-65]

Packed assets: `GameObjectCrate.ExportPackedAssets()` emits one `PackedAsset("PreviewMesh", …)`; `GeneratePackedAssets()` calls `GenerateColliderBounds()` + `GeneratePreviewMesh()`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:63-90]

### 6.2 JSON form (`crate-avatar#0`)

The `#0` suffix comes from `ObjectStore` type renames: `SLZ.Marrow.Warehouse.AvatarCrate → "crate-avatar#0"`. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ObjectStore+Marrow.cs:11]

Trimmed real crate from `Allie.AllieShinano` (installed mod):

```json
{
  "barcode": "Allie.AllieShinano.Avatar.AllieShinano",
  "title": "Allie Shinano",
  "description": "1.0 Scale",
  "unlockable": false, "redacted": false,
  "packedAssets": [ { "title": "PreviewMesh", "guid": "8710a41bcc6a8284fbe71616713d09d3" } ],
  "mainAsset": "cc7c2507889f2ad4185c33ec23ad01a9",
  "tags": [],
  "colliderBounds": { "center": {"x":0,"y":0,"z":0}, "extents": {"x":0,"y":0,"z":0} },
  "isa": { "type": "crate-avatar#0" }
}
```

Notes from the real data: `mainAsset` is a bare GUID string (the avatar prefab), `PreviewMesh` is a generated mesh GUID, `customQuality`/`previewMeshQuality`/`maxLODLevel` are **never written to pallet JSON** (`Crate.Pack` writes only `mainAsset`/`tags`; `GameObjectCrate.Pack` writes only `colliderBounds`), and `colliderBounds` is zero on every installed avatar crate inspected (avatars are not colliders). [local: C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods\Allie.AllieShinano\Allie.AllieShinano.pallet.json]

The containing pallet object lists crates as `{"ref":"2","type":"crate-avatar#0"}` and `Crate.GetCrateName` yields `"Avatar"`, so barcode paths look like `<PalletBarcode>.Avatar.<Title>`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:74-88] [local: same pallet json]

### 6.3 Creating and packing (SDK 1.2.0/1.2.1)

1. Open **Stress Level Zero → Void Tools → Asset Warehouse**; select your Pallet.
2. In the pallet inspector click **Avatar Crate** (`CrateWizard` with `crateType = AVATAR_CRATE`). [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:180-184]
3. Wizard fields: `barcode`, `pallet`, `crateTitle`, `assetReference`. The reference must be exactly the `GameObject` asset type (a prefab); anything else errors "Asset Reference must be a GameObject!". `crateTitle` is pre-filled from the asset name via `ObjectNames.NicifyVariableName`, and the barcode regenerates as `<PalletBarcode>.Avatar.<Title>` whenever pallet/title/type/asset changes. The wizard also rejects over-long barcodes (`Barcode.MAX_SIZE`) and barcodes already present in the warehouse. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:31-90] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:193-280]
4. The crate asset is created next to the pallet as `<Title>.ac.asset` (`GetAssetExtension` takes the capitals of `AvatarCrate` → `ac`). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:287-308]
5. Select the crate in the Asset Warehouse → **Generate Packed Assets** to build the preview mesh. [wiki: Avatars.md] (§Creating an Avatar Crate)
6. **Pack Pallet** (or `Pack (<Pallet Name>)`); the packer writes a folder + `.manifest` + `.pallet.json` + `catalog_*.json` + bundles.
7. Copy the folder into `…\Stress Level Zero\BONELAB\Mods` (PC) or `…\Android\data\com.StressLevelZero.BONELAB\files\Mods` (Quest). [wiki: Avatars.md] (§7)

### 6.4 In-game menu

`Il2CppSLZ.UI.AvatarsPanelView` drives the avatar menu: fields `avatarCrates`, `avatarGroupDictionary`, `avatarFlatDictionary`, `selectedTag`, `avatarFavorites` (`AvatarCrateReference[]`), `avatarSelection`, `totalAvatars`, `numberOfPages/currentPage`, `previewAvatar`, `cachedPreviews`, `isBodyMall`, plus defaults `defaultFavoriteAvatarsBarcodes`, `defaultPeasantBarcodes`. It sorts with `Comparison<AvatarCrate>` and groups by tag, so **crate tags become menu categories**. [game: Assembly-CSharp.dll] (`Il2CppSLZ.UI.AvatarsPanelView`)

Selection path: menu → `RigManager.SwapAvatarCrate(Barcode barcode, bool cache = false, Action<bool> callback = null)` returning `UniTask<bool>`, or `RigManager.SwapAvatar(Avatar newAvatar)`; `RigManager._avatarCrate` is an `AvatarCrateReference`. [game: Il2CppSLZ.Marrow.dll] (`Il2CppSLZ.Marrow.RigManager`)

Pseudo-code (types are real; `GetRigManager()` is your loader's accessor):

```csharp
var barcode = new Il2CppSLZ.Marrow.Warehouse.Barcode("Author.Pallet.Avatar.Name");
GetRigManager().SwapAvatarCrate(barcode, cache: true, callback: null).Forget();
```

### 6.5 Real mod observations

- Multiple sizes are shipped as **separate prefabs and crates**, documented in the description: `1.0 Scale`, `1.25 Scale`, plus a deathmatch variant "Now with LOD's!". [local: Allie.AllieShinano pallet json]
- 154 `AvatarCrate` objects across 88 installed mod folders (41 of them ship avatars); 146 crates in 36 folders is the schema-v2 slice (83 `*.pallet.json`), while five schema-v1 `pallet.json` mods add 8. Several mods (e.g. `CheburKot.Nekomata`) also ship `Nekomata` and `Nekomata (big size)`.
- No inspected avatar crate sets `customQuality`/`previewMeshQuality`/`maxLODLevel`, and none has non-zero `colliderBounds`.

## 7. End-to-end recipe

### 7.1 FBX → prefab

1. Export from Blender: T-pose, applied scale, `Apply Scaling = FBX All`, no leaf bones. [wiki: Avatars.md]
2. Import into a dedicated folder. Model tab: `Convert Units`, `Blend Shapes`, `Weld Vertices`, `Legacy Blend Shape Normals` on; others off. If size is wrong, toggle `Convert Units`. [wiki: Avatars.md] (§The Model Tab)
3. Rig tab: **Humanoid**, **Create From This Model**, **Standard 4 Bones**, **Strip Bones** on. Verify all required bones in Configure. [wiki: Avatars.md] (§The Rig Tab)
4. Materials tab: `Use External Materials (Legacy)` → Fix NormalMap → set `Material Creation Mode = None` → re-assign materials. Final shader must be **Universal Render Pipeline/Lit** (Built-in/uncompatible shaders render the avatar invisible in-game). [wiki: Avatars.md] (§The Materials Tab)
5. Delete leftover scripts from purchased/ripped models. [wiki: Avatars.md]
6. Drag FBX into scene, reset Transform to `(0,0,0)`, drag back to Project as a **Prefab Variant**, open the prefab for editing. From here on **edit the prefab**, or Apply Overrides every time — crate packs the asset in the Project, not the scene object. [wiki: Avatars.md] (§Turning the FBX into a Prefab / Always Apply Prefab Overrides)

### 7.2 Avatar component

1. Add `Avatar` (`AddComponentMenu "MarrowSDK/Avatar"`) to the prefab root.
2. `animator` → the model's Animator.
3. `bodyMeshes` → every skinned mesh except head/hair; `headMeshes`/`hairMeshes` if split.
4. If no eye bones: add an empty child at the face, between the eyes, near the surface → `eyeCenterOverride`.
5. Set `wristLf`/`wristRt` (Hand bone is acceptable).
6. Optional: `neck2`, scapulae, carpals, twist bones.
7. Verify no red dot; drag body handles to fit; set `eyeOffset`; assign sounds and `surfaceDataCard`.

### 7.3 Crate → install → test

1. Pallet → **Avatar Crate**; set title, barcode, prefab reference.
2. **Generate Packed Assets** (preview mesh), then **Pack Pallet**.
3. Copy the generated folder to `Mods`.
4. Launch, load any map other than the main menu, hold **B/Y** → **Avatars**, pick the avatar. [wiki: Avatars.md] (§7)

### 7.4 Checklist

- [ ] Prefab root scale `(1,1,1)`; no negative scale.
- [ ] Animator is Humanoid, `avatar` non-null, all required bones mapped.
- [ ] `bodyMeshes[0]` non-null; head/hair meshes separated only if they exist.
- [ ] Eyes: bones or `eyeCenterOverride`; green dot just outside the face.
- [ ] `wristLf`/`wristRt` set.
- [ ] No red dot in Scene view.
- [ ] All materials URP/Lit; no pink shaders.
- [ ] Audio clips mono/short; `AudioVarianceData` assets inside the pallet folder.
- [ ] Crate `mainAsset` is the prefab; barcode `<Pallet>.Avatar.<Title>` unique.
- [ ] PreviewMesh generated after the final mesh changes.
- [ ] Packed folder copied whole (manifest + catalog + bundles).

## 8. Failure signatures

| Symptom | Likely cause | Fix |
|---|---|---|
| Red dot at upper-left of avatar | No `Animator`; no LeftEye and no `eyeCenterOverride`; `requiredBonesOrRefsMissing` (missing required bone, empty `bodyMeshes[0]`, missing wrist field) | Read the Error/Warning HelpBoxes at the top of the Avatar inspector — they name the missing bones/fields |
| Avatar preview appears in the menu but is invisible/never activates in-game | Shader not URP-compatible (common for VRChat/VRoid/SFM imports) | Set every material to `Universal Render Pipeline/Lit` [wiki: Avatars.md] |
| Avatar entirely invisible, no menu entry | Crate `mainAsset` points at a non-prefab, prefab has no `Avatar`, or the mod failed to load | Check loader log; re-create the crate with the prefab as reference |
| Avatar in T-pose in-game | `Animator.avatar` null / rig not Humanoid / bones not mapped, so the game cannot drive the skeleton | Fix Rig tab, re-import; ensure `animator` field set |
| Fingers mangled ("meat grinder") | Hand/finger local axes inconsistent with arm axes | Fix bone orientations in Blender before export [wiki: Avatars.md] |
| Limbs appear sideways | A-pose or bones rotated >45° from T-pose | Re-pose to T-pose [wiki: Avatars.md] |
| Eyes inside the head / face clipping the camera | `eyeOffset` too small or eye override too deep | Raise `eyeOffset`; move `eyeCenterOverride` to the face surface |
| Avatar giant/tiny | Prefab root scale changed, or FBX units wrong | Reset root scale to 1; fix `Convert Units`/FBX scale; ship separate prefabs per size (as real mods do) |
| Mesh clips through itself in-game | Body gizmos not fit to mesh | Drag body handles until wireframe hugs the silhouette [wiki: Avatars.md] |
| "Missing (Mono Script)" on the prefab / pose assets | Extended components or `HandPose` script absent, or wrong GUID source | Install the correct Extended package; keep only one `HandPose.cs` GUID |
| Pain/step sounds silent | `AudioVarianceData` empty or clips not packed | Add clips; regenerate packed assets; repack |
| Old model still shows after mesh edit | PreviewMesh/packed assets stale | **Generate Packed Assets** again before packing |
| `Asset Reference must be a GameObject!` in crate wizard | Referenced a scene object or sub-asset | Reference the prefab asset in the Project window |

[src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:530-614] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:10-36] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:195-235] [wiki: Avatars.md]

## 9. Advanced

### 9.1 Multiple meshes (body / head / hair)

Up to three renderer arrays. Only `bodyMeshes` is required; `headMeshes` and `hairMeshes` exist so the game can treat them differently (culling/eye/head handling) `[INFERENCE]` from the tooltips and array separation. `Reset()` puts every skinned mesh that does not have "head" in its name into `bodyMeshes`, so a manual pass is needed if your head mesh is named e.g. `Face`. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:25-29] [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:845-857]

### 9.2 Blendshapes

The import step enables `Blend Shapes`, but neither the SDK `Avatar` nor the runtime `Avatar` references blendshape APIs or named shapes (grep found no `blendShape`/`GetBlendShapeIndex` in the avatar sources). Blendshapes are preserved on the mesh but nothing in the avatar system animates them; they only respond if your own code/animator drives them. `[INFERENCE]` from absence of references.

### 9.3 Eye tracking

No eye-tracking component is required or validated. The eye bones (`LeftEye`/`RightEye`) are read for position; the runtime measurement `_eyeLfLocal`, `_eyeRtLocal`, `_skullCameraLocal` suggests the game derives view/camera points from them. Keep eye bones inside the head mesh and roughly level with the pupils. `[INFERENCE]` from field names + gizmo math. [game: Il2CppSLZ.Marrow.dll] For the NPC-only `EyeAndHeadAnimator`, the runtime eye/jaw fields, and the no-viseme inventory, see [37-avatar-animation-and-face-tracking.md](37-avatar-animation-and-face-tracking.md) §2.3/§3.

### 9.4 Clothing / extra bones

With `Strip Bones` enabled (the recommended import setting), Unity removes bones that no skinned renderer uses; extra bones that actually deform the mesh survive. Disable it only if you need a weightless helper bone. Twist bones and scapulae/carpals are optional fields that improve deformation. Clothing that is skinned to the same skeleton works; rigid clothing parented to bones also works but does not deform. `[INFERENCE]` from the optional-bone field list and Unity humanoid semantics.

### 9.5 Performance and Quest

- Bone count: no documented cap. The validator only requires the standard humanoid set; extra twist/carpal/scapula bones are additive skinning cost.
- Mesh count: three arrays (`bodyMeshes` can hold several). Real avatars ship LODs on the prefab (Allie deathmatch variant: "Now with LOD's!"), which implies regular Unity LODGroup support inside the prefab. [local: Allie pallet json]
- `PreviewMeshQuality` (`_previewMeshQuality`, 0…1, default 0.5) and `MaxLODLevel` (0…5, default 0) control the generated preview mesh, not the in-game avatar. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:47-58]
- Quest: the packer offers "Pack for Quest" and mods install to `Android/data/com.StressLevelZero.BONELAB/files/Mods`. No avatar-specific Quest limits (bone counts, texture sizes, shader restrictions) are documented in the wiki; treat Quest budgets as project-specific. `[UNVERIFIED]` — checked `Avatars.md`, `BuildPallet.md`, `Docs/Avatars.md`.

## Gotchas

- `AvatarScript.md` on the wiki is stale: it lists "Head Offset" and "Neck Radius" as required settings — those fields no longer exist (replaced by `_headTop` and `_neckEllipseX/Z`). Use the field tables in §1.
- `AvatarEditor` declares and assigns `hipsEllipseNegZProp` but never draws it, so the custom inspector omits **Hips Neg Z** entirely; the default inspector binds the real `_hipsEllipseNegZ` correctly, so there is no data corruption. (`AvatarCrateEditor` has no such mapping.) [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:85,176-177]
- `requiredBonesOrRefsMissing` is recalculated by whichever validation runs last; `RequiredBodyMeshesFilled()` and `RequiredWristBoneFieldsFilled()` can overwrite the bone result. Do not serialize assumptions about it.
- Scene handles are disabled whenever the Animator, eye source, wrist fields, or `requiredBonesOrRefsMissing` are invalid — a "missing gizmos" report is usually a validation failure, not a rendering bug. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:625-648]
- The Avatar inspector only exposes `bulgeBreast` and `bulgeButt`; other bulges must be edited in the default inspector (`Show the Default Inspector` toggle) or via YAML.
- Ellipse tooltips disagree with actual defaults (§1.3). Copy the default column.
- `SoftEllipse` X/Z radii are clamped to `.01…0.1` by `[Range(Constants.RadiusMin, Constants.RadiusMax)]`; the default `.03` is intentionally small, and values near the max produce balloon limbs.
- Hand pose assets from the Extended repos carry a stale `assetBundleName` in their `.meta`; clear it before packing your own pallet.
- Poses reference a script GUID, not a class name. Mixing the repo zip's `HandPose.cs` (`62218a…`) with the shipped assets (`c8dee6…`) breaks all poses.
- `Avatar` has no runtime `Awake` in the SDK; all measurement code lives in the game assembly. An SDK-only test harness cannot validate an avatar.
- Multiple avatar sizes must be separate crates, not one crate with a scale slider — the shipped examples do exactly that.

## Verification notes

- `grep -n` over `Avatar.cs`, `AvatarSoftBody.cs`, `AvatarGizmos.cs`, `AvatarEditor.cs`, `GameObjectCrate.cs`, `Crate.cs`, `Scannable.cs`, `CrateWizard.cs`, `PalletEditor.cs`, `ObjectStore+Marrow.cs`, `AudioVarianceData.cs` — confirmed every field name, type, `[Range]`, default, tooltip, validation branch, and editor label quoted here.
- `diff -q` against `packages/sdk-1.2.1/.../Avatar.cs`, `AvatarSoftBody.cs`, `AvatarGizmos.cs`, `AvatarEditor.cs`, `AvatarCrate.cs`, `GameObjectCrate.cs`, `AudioVarianceData.cs` — identical, so the doc applies to 1.2.0 and 1.2.1.
- `ilspycmd -t Il2CppSLZ.VRMK.Avatar Il2CppSLZ.Marrow.dll` — confirmed the runtime field superset, `PrecomputeAvatar`, `RefreshBodyMeasurements`, `ComputeMass`, `ComputeBaseStats`, mesh generators, `OnWriteTransforms`/`OnRefreshBodyMeasurements`, and that `SoftEllipse`/`SoftBulge` match the SDK.
- `ilspycmd -t Il2CppSLZ.Data.AudioVarianceData` — confirmed the runtime type has only `audioClips`.
- `ilspycmd -t Il2CppSLZ.Marrow.RigManager` — read `SwapAvatarCrate(Barcode, bool cache = false, Action<bool> callback = null)` and `_avatarCrate`.
- `ilspycmd -t Il2CppSLZ.UI.AvatarsPanelView` — confirmed menus fields (`avatarCrates`, tag grouping, paging, preview).
- `jq` over all 88 installed mod folders — extracted 154 `AvatarCrate` objects (146 in the 83 v2 pallets, 8 in five v1 pallets); inspected `Allie.AllieShinano` (three scale variants) and `CheburKot.Nekomata` (two sizes); confirmed zero collider bounds and never-serialized quality fields.
- `python` scan of `Data/HandPose/*.asset` — counted radius groups, poses, and empty `PinchGrip`; read `HandPose.cs`/`HandPose2.cs`/`HandPoseAnimator.cs`/`HandPoseViewer.cs`/`Grip.cs`/`SubBehaviourHandPose.cs` from the Extended repos; compared `HandPose.cs.meta` GUIDs between MarrowSDKExt and the repo zip.
- Read `wiki/Avatars.md`, `wiki/AvatarScript.md`, `wiki/BoneTags.md`, `Docs/Avatars.md`.
- Did not run Unity, did not modify any mod or project file.

## Open questions

- What exact bone-axis transform the game applies to `HandSchematic`-derived hands (the game body is native; only the field names and statics `DefaultLf`/`DefaultRt` are visible in the interop assembly).
- Whether avatar crates are filtered by tag in the menu for grouping (field names strongly suggest yes) and whether `BoneTags` on a crate is used at all by the avatar menu.
- Whether `smallEffort` and the nine runtime-only audio slots are reachable from authored content on Quest builds; the SDK inspector exposes neither.
- Whether the game rebuilds collider meshes per avatar or only uses the generated meshes for deformation, and what `_colliderBounds` means for a non-collider avatar crate (all inspected crates are zero).
