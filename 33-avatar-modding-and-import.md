---
title: Avatar modding and import pipeline
applies_to: Marrow SDK 1.2.0 / 1.2.1, BONELAB 1.744.58126, Extended 1.2.1, Unity 2021.3.16f1
confidence: high (SDK/editor behavior, measured installed avatars), medium (runtime scale/stat effects, native behavior)
last_verified: 2026-12-11
---

# Avatar Modding and Import Pipeline

## TL;DR

- A shippable player avatar is a **prefab** with a humanoid `Animator` + `SLZ.VRMK.Avatar`, wrapped in an **`AvatarCrate`** (`crate-avatar#0`). The mesh/rig/import work is 90% of the job; the crate is a thin wrapper. [12-avatar-and-rig-authoring.md]
- Reuse or scale an avatar only when you own the source and the rig already passes the humanoid/bone-axis checks. Otherwise author a new prefab from the FBX; do not patch a broken rig in Unity.
- **Player avatar** = `AvatarCrate`, hot-swapped by `RigManager`, saved in `player_settings.current_avatar`. **NPC avatar** = `SpawnableCrate` + native NPC/PuppetMaster hierarchy; it is not selected from the avatar menu and is not an `AvatarCrate`. [18-npc-creation.md]
- The official import path is Unity **2021.3.16f1** + **3D (Built-in Render Pipeline) Core** template + Marrow SDK/Backlot; content materials must still be **URP/Lit** because the SDK installs SLZ's URP fork. [wiki: ProjectSetup.md] [wiki: Avatars.md]
- FBX import is rigid: **T-pose**, uniform scale, `Apply Scaling = FBX All`, no leaf bones; Rig tab **Humanoid / Create From This Model / Standard 4 Bones / Strip Bones**. A-pose and inconsistent hand axes are the two classic “meat grinder” causes. [wiki: Avatars.md]
- Eye source is mandatory in practice: Left/Right eye bones **or** an `eyeCenterOverride` transform. Eye height is measured in world/root space, so it sets scale-derived body measurements, not just the camera point. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:40-50]
- The editor red dot is a validation failure, not a render bug. Exact HelpBox text names the cause: no Animator, missing eyes, missing required bones, missing wrist fields, or empty `bodyMeshes`. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:530-614]
- **Preview lies about materials and scale.** The crate preview is a generated, combined mesh rendered with `MarrowSDK.VoidMaterial`; it has no textures/shaders and the root scale cancels out of the bake. Judge only in game. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CratePreview.cs:259-265] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:26-39]
- `AvatarCrate` has no avatar-specific fields; `mainAsset` is the prefab GUID, packed assets contain one `PreviewMesh`, and `colliderBounds` is zero on essentially all shipped avatars because avatars carry no colliders. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AvatarCrate.cs:7-9] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:21-75]
- If the avatar looks right in Unity but invisible/pink in game, suspect a non-URP shader before anything else. If peers see a different avatar, suspect a missing barcode/mod and LabFusion's calibration fallback. [wiki: Avatars.md] [game: LabFusion.dll › LabFusion.Entities.RigAvatarSetter]

## 1. Decision matrix

### 1.1 Reuse/scale an existing avatar vs author a new one

| Situation | Recommended route | Why / evidence |
|---|---|---|
| You already ship a working avatar and want a second size | **Duplicate the prefab, change root scale uniformly, create a second crate** | Real mods do exactly this: Allie ships 1.0/1.25 non-DM variants with the same 1-SMR/114-Transform shape; Nekomata’s two sizes both have 3 SMRs/221 Transforms. Root scale is serialized in the prefab and replicated by LabFusion. [local: `<MODS>/Allie.AllieShinano/*_avatars_assets_avatar`] [local: `<MODS>/CheburKot.Nekomata/*_avatars_assets_avatar`] [game: LabFusion.dll › LabFusion.Data.SerializedAvatarStats] |
| You own the model and only need a different texture/material variant | Duplicate the prefab + crate; keep one skeleton and rig | No rig re-validation; only material/texture work. |
| Source is a VRChat/VRoid/SFM model with a non-Mecanim rig, extra helper bones, or A-pose | **Author a new prefab** from a cleaned FBX | Re-rigging in Unity is not supported by the importer; bone axes must be fixed in Blender. [wiki: Avatars.md] |
| Source has a broken hand rig (“rats-nest” between wrist and fingers) | Re-rig hand or whole model, then new prefab | The wiki explicitly calls this out; hand poses assume human-ish proportions. [wiki: Avatars.md] |
| You do not own redistribution rights to the mesh/textures | **Do not pack it** | No technical fix; installed mods are read-only and third-party assets are not copied by this KB. |
| You only need a static NPC/character prop | New **SpawnableCrate**, not an AvatarCrate | NPCs are spawned content, not player avatars. [18-npc-creation.md] |
| You need per-frame secondary motion, custom stats, or a menu to switch avatars | Content + **code mod** | Blend shapes/spring bones are not driven by the avatar system; `RigManager`/BoneMenu/LabFusion are runtime APIs. [14-code-mod-recipes.md] [25-labfusion-multiplayer.md] |

Measured corpus: the first bundle of each of 41 installed avatar directories contained 1–28 `SkinnedMeshRenderer`s and 49–1517 `Transform`s; root scales ranged from `0.0855` to `1.5`. The wide scale range is a warning: some are intentional size variants, some are unit fixes. [local: `<MODS>/*_avatars_assets_avatar`, UnityPy scan, 2026-12-11]

### 1.2 Player avatar vs NPC avatar

| Dimension | Player avatar | NPC avatar |
|---|---|---|
| Warehouse type | `AvatarCrate : SpawnableCrate` (`crate-avatar#0`) | `SpawnableCrate` (`crate-spawnable#0`) or native NPC crate |
| Required component | `SLZ.VRMK.Avatar` + humanoid `Animator` | Unity `Animator` + humanoid `Avatar`; native NPC/`PuppetMaster`/behaviour components |
| Selection | In-game **Avatars** panel / `RigManager.SwapAvatarCrate` | Spawn menu/gun, encounter, level script |
| Persistence | `player_settings.current_avatar` / `fallback_avatar` barcodes [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/PlayerSettings.cs:360-390] | Level/spawn state, not the avatar slot |
| Scale | Prefab root scale + eye height; LabFusion replicates `localScale` | NPC prefab scale; physics bodies are separate |
| Reuses a player Avatar prefab? | N/A | Often yes as the visual source (NPC toolkit/manual Extended), but generated NPC content is not an AvatarCrate. [18-npc-creation.md] |
| `SLZ.VRMK.NpcAvatar` | Not used | **Extended-only authoring dummy** in original/PATCH-2 forks; absent from the game class list and from MAINTAINED. Do not depend on it. |

The shipped **Null Body** NPC bundle contains 263 GameObjects, 149 MonoBehaviours, 2 Animators, 1 Unity `Avatar` asset, 4 SkinnedMeshRenderers, 17 Rigidbodies and 17 ConfigurableJoints; a typetree scan found **no serialized `SLZ.VRMK.Avatar` component** (no `bodyMeshes`/`wristLf` fields). NPC visuals and the player Avatar component are different contracts. [local: `<BONELAB_INSTALL>/.../bonelabcontent_spawnables_assets_spawnable/nullbody.bundle`] [18-npc-creation.md] §2

`SLZ.VRMK.NpcAvatar` (Extended original/PATCH-2) serializes `_avatar`, 18 `Rigidbody` fields, 18 main `ConfigurableJoint` fields plus 3 support joints, mesh/capsule/box colliders and cylinder grips, with methods `SetAvatar`, `ApplyRotationOffsetsToRig`, `SetJoints`, `SetColliders`, `SetMass`, `SetStrength`, `CloneHierarchyAndRebind`. It is useful as a map of what an NPC physics rig needs, not as a runtime component you can assume. [src: ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/SLZ/VRMK/NpcAvatar.cs:6-203]

### 1.3 PC vs Quest

| Constraint | PC | Quest | What to do at import time |
|---|---|---|---|
| Build target | `StandaloneWindows64` | `Android` | Pack separately; bundles are platform-specific. |
| Graphics API | DX11 | Vulkan | Do not use a shader with no Vulkan path. |
| Texture compression | BC/DXT default | **ASTC** | Set Android platform override to ASTC; the SDK validation expects format id 3. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:79-84] |
| Normal maps | default | **XYZ** | Set Android normal-map encoding to XYZ. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:51-56] |
| Scripting | IL2CPP | IL2CPP | Validation checks the selected build target group. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:66-71] |
| Texture memory | looser | tight | Lower max size / use ASTC 6×6 or 8×8 for non-hero textures; measured budgets are in [35-avatar-performance-and-case-studies.md]. [23-quest-build-performance.md] |
| Install path | `%LocalLow%\Stress Level Zero\BONELAB\Mods` | `Android/data/com.StressLevelZero.BONELAB/files/Mods` | Copy the built pallet folder whole. [wiki: Avatars.md] |

A Windows pallet is not a Quest pallet. The pallet inspector has separate **Pack for PC** and **Pack for Quest** buttons; each runs a different Addressables build. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:316-324]

### 1.4 When a code mod is needed

| Need | Content-only? | Why |
|---|---|---|
| Static avatar appearance, rig, materials, sounds | Yes | `AvatarCrate` + prefab is enough. |
| Avatar selection from the built-in menu | Yes | `AvatarsPanelView` lists avatar crates; tags group them. [game: Assembly-CSharp.dll › Il2CppSLZ.UI.AvatarsPanelView] |
| Changing strength/speed/mass beyond body measurements | No | Runtime computes stats from the Avatar; a code mod must alter them or the measurement inputs. |
| Driving blend shapes/visemes/face tracking | No | No avatar-system blendshape driver was found; your code/Animator must drive them. [12-avatar-and-rig-authoring.md] |
| VRM spring bones / PhysBone-style hair or tails | No | VRM spring bones and VRChat PhysBones are not BONELAB components; replace with rigidbody chains, joints, or code. [web: https://creators.vrchat.com/avatars/avatar-dynamics/physbones] |
| Custom avatar menu / hotkey / avatar gun | No | Use BoneMenu/BoneLib and `RigManager.SwapAvatarCrate`. [14-code-mod-recipes.md] |
| Multiplayer custom avatar data or ownership | No | LabFusion syncs barcode + `SerializedAvatarStats`; custom fields need a sync extender. [25-labfusion-multiplayer.md] |

## 2. Source asset preparation

### 2.1 What each source format gives you

| Source | What arrives | What must be rebuilt |
|---|---|---|
| **FBX** (Blender/Maya/Max) | Mesh, skeleton, skin weights, blend shapes, materials/textures if embedded | Humanoid mapping, material conversion, prefab/crate |
| **VRM / VRoid** | glTF 2.0 humanoid, MToon materials, expressions, look-at, spring bones | A Unity Humanoid `Avatar` mapping suitable for Mecanim; URP/Lit materials; spring-bone replacement; remove VRM components/scripts |
| **VRChat avatar project** | Unity humanoid prefab, VRChat SDK components, PhysBones, FX Animator, expressions menu, custom toon shaders | Strip SDK components/controllers, convert shaders, rebuild secondary motion/toggles, remove visemes |
| **SFM / Source-engine model** | Often `.mdl`/`.smd`/`.dmx` with Valve biped, non-Mecanim axes, VMT/VTF materials, props `[INFERENCE]` from the wiki’s SFM note and Source-engine conventions | Full re-rig/retarget to a Unity humanoid in Blender; texture conversion; remove weapon/attachment bones |
| **MMD/CM3D2** | Often huge bone counts, IK bones, physics bones, toon materials `[INFERENCE]` from measured CM3D2-derived avatars | Strip non-deforming bones, re-rig hands/eyes, convert materials |

VRM is an extension of glTF 2.0 with humanoid, expression, look-at, spring-bone and MToon sections; UniVRM is the reference Unity implementation. [web: https://vrm.dev/en/vrm1/] [web: https://github.com/vrm-c/UniVRM]

**UniVRM version trap:** the current UniVRM README states latest releases require Unity **2022.3 LTS or later**; for Unity 2021.3 use an older release from its compatibility table. Do not install the latest UniVRM into the 2021.3.16f1 authoring project and expect it to resolve. [web: https://github.com/vrm-c/UniVRM]

### 2.2 Units and scale

- Unity is metric: 1 unit = 1 m. Compare the imported model against a 1 m cube, not against the scene camera.
- Do the scaling in Blender/Maya and apply object transforms before export. The wiki asks for the avatar and all sub-objects at `(1,1,1)` in Unity, with only **small** root-scale changes tolerated. [wiki: Avatars.md]
- Blender FBX export: `Apply Scaling = FBX All`, `Add Leaf Bones` **off**. [wiki: Avatars.md]
- Unity Model tab: **Convert Units** on initially. If the model is the wrong size, toggle Convert Units and compare again; the wiki treats this as the unit fix, not root scale. [wiki: Avatars.md]
- Real mods still use large root scales (`0.0855`, `1.15`, `1.25`, `1.5`) as a size/unit patch. It works visually and LabFusion replicates `localScale`, but it is a deliberate prefab choice, not a substitute for a clean export. Keep it **uniform and positive**; non-uniform or negative scale is not supported by the rig/measurement code. `[INFERENCE]` from the world-space eye-height calculation and the corpus.

### 2.3 T-pose and bone axes

The model must be in **T-pose**. A-pose models “will likely encounter problems”; limbs more than ~45° from a proper T-pose can appear sideways in game. [wiki: Avatars.md]

Hand/finger local axes must match the arm axes:

- If the arm’s `+Z` points down the arm, fingers’ `+Z` must also point down.
- If the arm’s `+Y` runs shoulder→fingertip, fingers’ `+Y` must point to the tips.
- The thumb is allowed to be flexed/rotated away, but its overall orientation must still follow the hand.
- Inconsistent axes are the documented cause of “meat grinder” fingers that look fine in Blender/Unity but explode in game. [wiki: Avatars.md]

Fix axes in Blender before export; Unity’s Humanoid importer does not repair local bone orientations. Use **Pose Mode → Object Data Properties → Axes / Octahedral** to inspect. [wiki: Avatars.md]

### 2.4 Armature hierarchy, root motion, and prefab layout

- Unity Humanoid’s root bone is **Hips**, not the Armature object. The Armature can be a child of the prefab root; `Animator.GetBoneTransform(...)` resolves the mapped transforms. [web: https://docs.unity3d.com/2021.3/Documentation/Manual/ConfiguringtheAvatar.html]
- Measured player-avatar layout: prefab root carries `Animator` + `SLZ.VRMK.Avatar`; an `Armature` child holds the skeleton; SkinnedMeshRenderers are usually siblings under the root (`Body`, `Face`, `Hair`, clothing), not children of the Armature. In 39/41 sampled first bundles the Avatar and Animator were on the same GameObject; 2 used a wrapper with the Avatar on a child. [local: `<MODS>/*_avatars_assets_avatar`, UnityPy scan]
- Keep one `Animator` on the avatar prefab. The sampled avatars have no AnimatorController in 35/41 cases; the 6 exceptions carry mostly VRChat FX-layer controllers (`FXbunny`, `FxKylTracksuit`, `Yawl_FXLayer`, plus `Cyber Fixed1`/`Body`). BONELAB does not need those controllers; remove them unless you intentionally ported an FX layer and verified it. `[INFERENCE]` from the null-controller majority and the absence of gameplay use.
- `m_ApplyRootMotion` is `true` on most shipped avatars even with a null controller; with no controller/clips it is inert. Do not author locomotion clips expecting BONELAB to play them. `[INFERENCE]`
- Do not add a `Rigidbody`/`CharacterController` to the avatar root. The player rig supplies physics; avatar prefabs are visual/measurement content.

### 2.5 Bones, extra bones, twist bones, naming

- Humanoid mapping needs the standard set. The editor validator’s optional set is: `LeftEye`, `RightEye`, `Jaw`, `UpperChest`, and the **Middle** and **Little** finger chains on both hands. Everything else in `HumanBodyBones` is required, including Thumb, Index and Ring chains. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:547-600]
- Middle/Little being “optional” only means the editor will not block you; hand poses still address `middle*`/`pinky*`, so a rig without them has static middle/little fingers. `[INFERENCE]` from the hand-pose field names; see [12-avatar-and-rig-authoring.md].
- Extra non-humanoid bones are allowed. They ride the hierarchy and are not validated.
- **Strip Bones** should stay enabled “except in rare cases”; it removes bones no skinned renderer uses. Disable it only when you need a weightless helper bone that must survive. [wiki: Avatars.md]
- Optional Marrow bones improve deformation: `neck2`, `scapulaLf/Rt`, `carpalLf/Rt`, `twistUpperArmLf/Rt`, `twistForearmLf/Rt`, `twistUpperThighLf/Rt`. They are optional fields on `Avatar`, not Humanoid requirements. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:375-401]
- Naming does not matter once mapped manually, but auto-mapping is name-based. Keep unique, conventional names (`Hips`, `Spine`, `Chest`, `Neck`, `Head`, `LeftUpperArm`, …). Duplicate names or a second Armature confuse auto-map and `GetBoneTransform`. `[INFERENCE]` from Unity Humanoid behavior.

### 2.6 Humanoid mapping

Model importer → **Rig**:

- Animation Type: **Humanoid**
- Avatar Definition: **Create From This Model**
- Skin Weights: **Standard 4 Bones**
- Strip Bones: **on**
- If auto-map fails, **Configure** and map manually. [wiki: Avatars.md]

After mapping, inspect the Avatar’s **Muscle & Settings** only if the model twists at runtime. A valid mapping is necessary but not sufficient: T-pose/axes still have to be right.

### 2.7 Eyes: bones vs `eyeCenterOverride`

- Preferred: map `LeftEye`/`RightEye` in Humanoid. They supply the eye center and eye height.
- If the model has no eye bones: add an empty child at the prefab root named e.g. `EyeCenterOverride`, position it between the eyes near the **face surface**, and assign it to `eyeCenterOverride`. [wiki: Avatars.md]
- The editor treats “no LeftEye and no override” as a **warning** in the inspector but a **fatal red dot** in the Scene gizmo; scene handles are disabled. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:542-545] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:18-24]
- `eyeOffset` (range `0…0.16`, default `.02`) pushes the runtime eye point forward by `eyeOffset * eyeCenterHeight`. Increase it until the green dot is just outside the face; too small = seeing the inside of the head. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:30-31] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:52-56]
- Eye height is `(Inverse(animator.rotation) * (eyeWorld - animator.position)).y`, i.e. world-space height in the Animator’s rotated frame. Root scale therefore changes measured eye height and every ellipse/landmark that is expressed as a fraction of it. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:40-50]

### 2.8 Mesh split, blend shapes, clothing, LODs, colliders

**Mesh split.** `Avatar` has three arrays: `bodyMeshes` (required), `headMeshes` (optional), `hairMeshes` (optional). They exist so the game can treat head/hair differently. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:25-29]

Measured example: 14 SkinnedMeshRenderers split as 11 body + 1 head + 2 hair. `Reset()` auto-fills `bodyMeshes` with every child SMR whose name does **not** contain `head` (case-insensitive), so a mesh named `Face` lands in `bodyMeshes`; assign it to `headMeshes` manually if that is your intent. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:845-857] [local: `<MODS>/Anime.Generic/.../001.bundle`]

**Blend shapes.** Enable `Blend Shapes` and `Legacy Blend Shape Normals` on import. The avatar system does not reference or drive named blend shapes; they are preserved on the mesh but only move if your Animator/code drives them. VRChat visemes/expressions/face tracking will not work out of the box. [wiki: Avatars.md] [12-avatar-and-rig-authoring.md] [web: https://creators.vrchat.com/avatars/face-tracking/] Because the player avatar has no automatic face driver, eyes/blinks need an editor-added `EyeAndHeadAnimator` and speech-linked jaw motion comes only from LabFusion — see [37-avatar-animation-and-face-tracking.md](37-avatar-animation-and-face-tracking.md) §2.3/§3/§6.

**Clothing / rigid attachments.**

- Skinned clothing on the same skeleton is best: it deforms with the body and is just another SMR.
- Rigid clothing parented to a bone moves but does not deform. Keep it out of `bodyMeshes` if it has no SkinnedMeshRenderer.
- Do not add colliders/Rigidbodies to a player avatar. The crate’s generated bounds only collect non-trigger child colliders; with none, `colliderBounds` serializes as zero, which is normal for avatars. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:97-121]
- Transparent hair/clothing needs a URP/Lit transparent or alpha-clip setup; LitMAS Standard is opaque-only. [24-shaders-materials-urp.md]

**LODs.** Standard Unity `LODGroup` works. The crate preview strips to `MaxLODLevel` (`0…5`, default `0`), i.e. it renders LOD0 unless you raise it. In-game LOD behavior is whatever the prefab’s LODGroup says; `MaxLODLevel` is a preview-only field. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:47-58] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:39]

Only 3 of 41 sampled first bundles contained an `LODGroup`; LODs are optional, not a validation requirement. [local: `<MODS>/*_avatars_assets_avatar`, UnityPy scan]

## 3. Unity project and import

### 3.1 Project prerequisites

- Unity **2021.3.16f1**, **3D (Built-in Render Pipeline) Core** template. Do not create a URP template project; the SDK installs its own SLZ URP fork and the wiki warns that the Universal SRP causes errors. [wiki: ProjectSetup.md]
- SLZ scoped registry `https://registry.stresslevelzero.com`; scopes `com.stresslevelzero`, `com.unity.render-pipelines`, `com.unity.shadergraph`; install **Marrow SDK** and **Marrow Backlot** from My Registries. [wiki: ProjectSetup.md]
- Android Build Support + SDK/NDK/OpenJDK and Windows Build Support (IL2CPP) are needed for dual-platform packing. [wiki: ProjectSetup.md]
- Open the Asset Warehouse from `Stress Level Zero → Void Tools → Asset Warehouse (<version>)`; create/select a Pallet. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AssetWarehouseWindow.cs:765]

### 3.2 FBX importer settings

Put each avatar FBX in its own folder: the materials step extracts textures/materials beside it. [wiki: Avatars.md]

**Model tab**

- Scale Factor: leave alone unless you have a specific, understood need.
- Enable: `Convert Units`, `Blend Shapes`, `Weld Vertices`, `Legacy Blend Shape Normals`.
- Disable: visibility, cameras, lights, animation, preserve hierarchy, and the rest.
- If the size is wrong, toggle `Convert Units` and compare to a 1 m cube. [wiki: Avatars.md]

**Animation tab**

The wiki shows the intended tab as an image. For an avatar, clips are not used by BONELAB; the practical requirement is that you do not rely on imported animation. If the importer brings a clip, it is harmless but useless. `[INFERENCE]` from the runtime driving bones directly and the absence of a controller on most avatars.

**Rig tab**

- Animation Type: **Humanoid**
- Avatar Definition: **Create From This Model**
- Skin Weights: **Standard 4 Bones**
- Strip Bones: **on**
- Auto-map or **Configure** manually. [wiki: Avatars.md]

**Materials tab**

1. If materials are embedded and invisible, temporarily choose **Use External Materials (Legacy)** to extract textures/materials. [wiki: Avatars.md]
2. If Unity prompts to fix the normal map, click **Fix Now**.
3. Set **Material Creation Mode = None**.
4. Reassign your own URP/Lit materials to each renderer.
5. Delete unused textures/materials.
6. Remove leftover scripts from VRChat/VRoid/SFM imports. [wiki: Avatars.md]

### 3.3 Prefab layout

1. Drag the FBX into the scene, reset the root Transform to `(0,0,0)`.
2. Drag it back to the Project window and choose **Prefab Variant**.
3. Open the prefab and edit **the prefab**, not the scene instance. If you edit the instance, **Apply Overrides** before packing; the crate references the Project asset, not the scene object. [wiki: Avatars.md]
4. Root should carry `Animator` + `SLZ.VRMK.Avatar`; child `Armature` holds bones; SMRs are children/siblings as imported.
5. Remove any `AnimatorController` inherited from VRChat unless intentionally ported; remove `VRCAvatarDescriptor`, `PipelineManager`, `VRCPhysBone`/`VRCPhysBoneCollider`, `VRCContactSender`/`VRCContactReceiver`, VRC constraints and expression assets.
6. Do not flatten the Armature or reparent SMRs away from the root; `Animator.GetBoneTransform` and the SMR root bone references must stay valid. `[INFERENCE]` from Unity skinning semantics.

### 3.4 Avatar component

Add `Avatar` (`AddComponentMenu "MarrowSDK/Avatar"`) to the prefab root. Minimum setup:

| Field | Set to |
|---|---|
| `animator` | The model’s humanoid `Animator` |
| `bodyMeshes` | Every SMR that is not head/hair; at least one non-null element |
| `headMeshes` | Separate face/head SMRs, if any |
| `hairMeshes` | Hair SMRs, if any |
| `eyeCenterOverride` | Empty transform at the face **only if** no eye bones |
| `eyeOffset` | Start `.02`, raise until the green eye dot clears the face |
| `wristLf` / `wristRt` | Wrist or Hand bones |
| Optional fields | `neck2`, scapulae, carpals, twist bones |
| Sounds / `surfaceDataCard` | Optional but part of a complete avatar |

The full field/range/default tables are in [12-avatar-and-rig-authoring.md] §1; do not re-type them here.

`Reset()` auto-fills `animator`, wrists from Hand bones, and `bodyMeshes` from child SMRs excluding names containing `head`. Treat that as a convenience, then correct the arrays manually. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:835-857]

### 3.5 Materials and shaders

The only safe default for new avatar content is **`Universal Render Pipeline/Lit (PBR Workflow)`**. It is documented for avatars and works on PC/Quest. [wiki: Avatars.md]

| Need | Shader | Notes |
|---|---|---|
| Generic avatar/skin/clothing | `Universal Render Pipeline/Lit (PBR Workflow)` | Base map, normal, metallic/smoothness, emission, alpha clip/transparent |
| Hit/deform effects on a skinned character | `SLZ/LitMAS/LitMAS Posespace` | Adds `_HitRamp`, `_HitColor`, `_NumberOfHits`; the shader file has no `only_renderers`/`exclude_renderers` restriction, but test the platform build. [local: URP/Shaders/LitMAS/LitMAS_Posespace.shader:1-18,55] |
| Toon/anime look from VRM | Usually rebuild as URP/Lit, or use a shipped SLZ toon shader intentionally | MToon is a VRM/Built-in shader, not a URP shader; its shade texture has no URP/Lit equivalent. [web: https://vrm.dev/en/univrm/shaders/] |
| Hide a mesh/slot | `Hidden/Nothin` | Used on hidden avatar slots. [24-shaders-materials-urp.md] |

Why avatars go invisible: a non-URP/custom shader can still render a preview above the Body Mall, then be invisible or fail to activate in game. Set every material to URP/Lit and rebuild. [wiki: Avatars.md]

**VRM/VRoid conversion.** MToon is one of VRM’s supported Unity shaders; its look is not physically based. For BONELAB, remap `_MainTex` → `_BaseMap`, normal → `_BumpMap`, emission → `_EmissionMap`, and rebuild transparency/cutout. The toon shade ramp is lost unless you bake it into the base texture or accept a different look. `[INFERENCE]` from MToon/URP semantics and the wiki’s URP requirement.

**VRChat conversion.** VRChat shaders (Poiyomi, lilToon, Mochie, etc.) are typically Built-in/custom and generally do not compile as URP/Lit. `[INFERENCE]` from the shaders commonly used by VRChat avatars and the wiki’s URP warning. Convert each material to URP/Lit or a deliberately chosen SLZ shader; delete unused shader keywords and materials. [wiki: Avatars.md] [24-shaders-materials-urp.md]

### 3.6 Texture import and compression

| Slot | Texture Type | sRGB | Notes |
|---|---|---|---|
| Base/albedo | Default | **on** | Alpha only if using transparency |
| Normal | **Normal map** | **off** | Click **Fix Now** if Unity prompts |
| Metallic/smoothness (MAS) | Default | **off** | R metallic, G AO, B detail mask, A smoothness in SLZ Lit/LitMAS |
| Emission | Default | **on** | HDR color drives intensity |
| Detail | Default | **off** | R albedo×2, AG normal, B smoothness |
| Occlusion | Default | **off** | SLZ Lit fork does not use `_OcclusionMap`; pack AO into MAS G |

Channel packing is documented in [24-shaders-materials-urp.md] §9.2; the table above is the import-side checklist. [local: URP/Shaders/LitInput.hlsl:96-116]

Recommended starting points `[INFERENCE]` from the measured corpus and Quest memory math:

- Body/face: max size **2048**, mipmaps on, ASTC 6×6 on Quest.
- Hair/clothing: **1024**, ASTC 6×6 or 8×8.
- Small accessories/eyes: **512**, ASTC 8×8.
- PC: BC7/BC5 where available; DXT5 fallback. Do not use Crunch for normal maps.
- Disable **Read/Write** unless a code mod truly needs CPU pixel access. The packer force-disables `isReadable` on every pack anyway (except under `Packages/`). [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamTool.cs:288-295] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowContentBuildScript.cs:139]
- Use per-platform overrides for Android (ASTC) and Standalone (BC); do not rely on the project default alone. [web: https://docs.unity3d.com/2021.3/Documentation/Manual/class-TextureImporterOverride.html]

### 3.7 Editor checks before packing

1. **Project validation**: `Stress Level Zero → Void Tools → Validate Marrow Project Settings`. It checks Addressables, Linear color, XYZ normal maps, High lightmap encoding, IL2CPP, .NET 4.6, ASTC, DX11/Vulkan and Marrow layers. [src: Scripts/SLZ.Marrow.Editor/MarrowProjectValidationWindow.cs:22] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:45-85]
2. **Avatar inspector**: no red HelpBox; no red dot in Scene; all required bones; wrists; body meshes; eye source. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:530-614]
3. **Prefab overrides**: open the prefab or Apply Overrides; the crate packs the Project prefab. [wiki: Avatars.md]
4. **Materials**: every slot URP/Lit or a deliberately supported SLZ shader; no magenta/`Hidden/InternalErrorShader`.
5. **Textures**: normal maps marked Normal, sRGB off; Android ASTC; no Read/Write dependency.
6. **Hierarchy**: one Animator, humanoid Avatar non-null, no VRChat/VRM scripts, no colliders/Rigidbodies.
7. **Scale**: uniform, positive; intentional root scale documented in the crate description.
8. **Preview**: run **Generate Packed Assets** once to see the silhouette; remember it is untextured and scale-neutral.

## 4. AvatarCrate

### 4.1 Create the crate

1. Select the Pallet in the Asset Warehouse.
2. In the Pallet inspector, click **Avatar Crate**. This opens the legacy `CrateWizard` with `crateType = AVATAR_CRATE`. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:176-184]
3. Wizard fields: `barcode`, `pallet`, `crateTitle`, `assetReference`. `assetReference` must be the **prefab asset** (type `GameObject`), not a scene object or sub-asset. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:238-280]
4. If you select the prefab first and open the wizard, it detects `SLZ.VRMK.Avatar` on the selected GameObject and pre-selects `AVATAR_CRATE`; otherwise it defaults to a spawnable. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:58-75]
5. The crate asset is created next to the pallet as `<TitleNoDots>.ac.asset` (`AvatarCrate` → capitals `AC` → `ac`). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:280-308]
6. Barcode is generated as `<PalletBarcode>.Avatar.<TitleNoDots>`; dots in the title are stripped. Max barcode length is 120. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:69-72] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:47]

Exact wizard errors you may see: `Missing Pallet!`, `Missing Asset Reference!`, `Invalid Asset Reference!`, `Asset Reference must be a GameObject!`, `Missing Title!`, `Barcode too long! Max length is 120`, `Crate already exists with that Barcode!`. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:205-281]

### 4.2 Fields that matter for an avatar crate

`AvatarCrate` is empty (`class AvatarCrate : SpawnableCrate`), so all serialized state is inherited from `GameObjectCrate`/`Crate`:

| Field | Default | Effect |
|---|---|---|
| `_mainAsset` / `MainAsset` | — | Prefab GUID; the avatar prefab |
| `_previewMesh` | empty | Generated preview mesh |
| `_customQuality` | `false` | Enables custom preview simplification |
| `_previewMeshQuality` | `.5` (`0…1`) | Preview-only simplification quality; drawn only when `_customQuality` is true |
| `_maxLODLevel` | `0` (`0…5`) | Preview-only LOD cap |
| `_colliderBounds` | zero | Generated from non-trigger child colliders |
| `_tags` | empty | Menu grouping/categories |
| `_boneTags` | empty | Bone-tag data; a null/empty entry shows a crate error |

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:21-62] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:43-51] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/GameObjectCrateEditor.cs:43-62]

`CustomQuality`, `PreviewMeshQuality` and `MaxLODLevel` affect only the **generated preview mesh**, not the in-game avatar. They are safe to leave at defaults. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:128-138]

### 4.3 What “Generate Packed Assets” actually does

`GameObjectCrate.GeneratePackedAssets()`:

1. Calls base packed-asset generation.
2. `GenerateColliderBounds()` — instantiates the prefab, collects every **non-trigger** `Collider` in children, encapsulates their bounds, subtracts the instantiated root position. Avatars with no colliders get a zero `Bounds`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:92-121]
3. `GeneratePreviewMesh()` — calls `MeshCroncher.CronchMesh(prefab, MaxLODLevel, PreviewMeshQuality, CustomQuality)`, writes `<SanitizedTitle> PreviewMesh.mesh` under `Assets/_MarrowAssets/PackedAssets/<PalletBarcode>/PreviewMesh/`, and assigns it to `_previewMesh`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:128-160]
4. Saves and refreshes assets.

`AvatarCrate.ExportPackedAssets()` adds exactly one `PackedAsset("PreviewMesh", ...)`; there are no avatar-specific packed assets. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:64-75]

**Preview mesh semantics that bite:**

- Skinned meshes are **baked in their current pose** (`SkinnedMeshRenderer.BakeMesh`) then combined. If the prefab is saved in a crouch/pose, the preview crouches. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:84-95]
- The combine matrix uses the prefab root’s TRS and its inverse, so root scale cancels; a 1.0 and 1.5 scale variant produce the same-size preview mesh. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:26-39]
- The preview is simplified (`quality` default `.5`) unless `CustomQuality` overrides it. Small details can vanish. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:132-136]
- `mesh too big` in the Console means `CombineMeshes` threw (UInt32 index format still has limits / bad combine data); the preview may be null or incomplete. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:131-135]

You do **not** have to click the button before packing: `PalletPackerEditor.GeneratePackedAssets(pallet)` calls `ExportPackedAssets()` + `GeneratePackedAssets(false)` for every crate before the Addressables build. The button is for previewing/iterating. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:100-120]

### 4.4 Pack and install

1. Select the Pallet → **Pack Pallet** → **Pack for PC** or **Pack for Quest**. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:285-324]
2. Packing first runs project validation. If it fails, the validation window opens and packing returns false; fix the red rules before retrying. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:24-31]
3. Output is under `BuiltPallets/<BuildTarget>/<PalletBarcode>/`; copy the whole folder (pallet JSON, catalogs, bundles; a `.manifest` may be added by the game/installer) into the game’s `Mods` folder. [04-editor-build-backlot.md]
4. PC: `%LocalLow%\Stress Level Zero\BONELAB\Mods\<PalletBarcode>`. Quest: `Android/data/com.StressLevelZero.BONELAB/files/Mods/<PalletBarcode>`. [wiki: Avatars.md]
5. The editor’s install path logs `Copied <PalletBarcode> pallet to <path>` on success; `Failed to Copy ...` or `Mod folder missing at: ...` means the source/destination is wrong. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ModBuilder.cs:81-94]

## 5. Test loop and failure signatures

### 5.1 Editor preflight (30 seconds)

- No red HelpBox in the Avatar inspector.
- No red dot in Scene with the Avatar selected.
- `bodyMeshes[0] != null`; head/hair arrays contain only actual head/hair SMRs.
- Eye green dot just outside the face.
- Every material slot has a valid shader (no `Hidden/InternalErrorShader`).
- Prefab root scale uniform, positive; Animator humanoid Avatar non-null.
- Crate `mainAsset` points at the prefab; barcode unique; description states the scale variant.

### 5.2 In-game selection

1. Launch BONELAB and load a level **other than the main menu**; the avatar menu is not available there. [wiki: Avatars.md]
2. Hold **B** or **Y**, select **Avatars**, choose the crate. [wiki: Avatars.md]
3. The swap runs through `RigManager.SwapAvatarCrate(Barcode, cache, callback)` returning `UniTask<bool>`; a false result means the crate/prefab failed and the game may keep or fall back to the previous avatar. [game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.Marrow.RigManager]
4. To test the prefab in isolation, spawn it as a regular GameObject (spawn gun/spawner) and inspect the mesh/skeleton; then use the avatar menu to test the `RigManager` swap, physics/measurements and hand integration.
5. Re-select the avatar after a code change: the game caches avatars (`_avatarCache`); a stale prefab can survive until level reload/restart. `[INFERENCE]` from `_avatarCache` and `cache` parameter.

Code-mod smoke test:

```csharp
var barcode = new Il2CppSLZ.Marrow.Warehouse.Barcode("Author.Pallet.Avatar.Name");
RigManager rm = /* your BoneLib/RigManager accessor */;
System.Action<bool> callback = ok => MelonLoader.MelonLogger.Msg($"avatar swap: {ok}");
rm.SwapAvatarCrate(barcode, cache: false, callback: callback).Forget();
```

Types are real game types; the accessor is yours. `.Forget()` needs `using Cysharp.Threading.Tasks;`. The callback parameter is `Il2CppSystem.Action<bool>`; bind a `System.Action<bool>` first. `SwapAvatarCrate` is async and the callback runs later. [game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.Marrow.RigManager]

### 5.3 Preview vs in-game

The preview is **not** a material preview. `CratePreview` builds a primitive cube, assigns `MarrowSDK.VoidMaterial`, and uses the generated mesh; it never renders the avatar’s materials/textures. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CratePreview.cs:259-265]

Therefore:

- A correct preview + invisible avatar in game = shader/material problem, not mesh/crate.
- A correct preview + wrong colors = texture/material import problem.
- A correct preview + wrong size = root scale; preview cancels it.
- A correct preview + wrong pose = prefab saved in a pose, or rig/Animator mapping wrong; preview bakes current pose.
- A stale preview after a mesh edit = regenerate packed assets (or just pack, which regenerates).

### 5.4 Scale variants

Measured examples: Allie has 1.0 and 1.25 non-DM crates with the same 1-SMR/114-Transform shape; the DM variant has 15 SMRs and an LODGroup. Nekomata’s 1.074 and 1.174 variants both have 3 SMRs/221 Transforms. The size difference is the prefab root scale. [local: `<MODS>/Allie.AllieShinano/Allie.AllieShinano.pallet.json`] [local: `<MODS>/CheburKot.Nekomata/CheburKot.Nekomata.pallet.json`]

Test each variant for:

- Eye height/scale: does the camera sit at the right height? (Eye height is measured in world/root space, so root scale should carry through.)
- Hands: do grips/hand poses still line up? Hand size is derived from the rig, not the root scale alone. `[INFERENCE]`
- Physics: do feet reach the floor, or does the capsule float/sink? The player rig adjusts to the avatar’s measurements; verify in game.
- Multiplayer: remote peers apply `SerializedAvatarStats.localScale`; a scale variant must be a distinct crate/barcode, not a runtime-only tweak. [game: LabFusion.dll › LabFusion.Data.SerializedAvatarStats]

### 5.5 Multiplayer visibility

LabFusion’s `RigAvatarSetter` sends a `PlayerRepAvatarData` containing a 420-byte `SerializedAvatarStats` block plus the avatar **barcode**. On the remote side:

- If the `AvatarCrate` is present, it swaps to that barcode and applies the sender’s `localScale`.
- If absent and the client setting `DownloadAvatars` is enabled, it requests/installs the mod, then swaps.
- If absent and downloading is disabled/fails, it swaps the **calibration avatar** and scales it by `stats.height / CalibrationAvatarHeight`. That is why a peer may see a default body instead of your avatar. [game: LabFusion.dll › LabFusion.Entities.RigAvatarSetter] [game: LabFusion.dll › LabFusion.Network.PlayerRepAvatarData]

Practical test: both peers install the same pallet folder; confirm the barcode in the crate and in the remote log; then test PC↔Quest (platform-specific bundles mean the Quest peer needs the Quest build).

### 5.6 Failure signatures

| Symptom / exact message | Cause | Fix |
|---|---|---|
| `The Avatar must have an Animator.` | `Avatar.animator` null | Assign the model’s Animator. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:535] |
| `Avatars require the following missing bones:` + list | Humanoid mapping missing required bones | Configure the rig; Thumb/Index/Ring and body bones are required. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:578] |
| `Complete the Wrist Lf and Wrist Rt fields below. ...` | `wristLf`/`wristRt` null | Assign wrist or Hand bones. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:602-612] |
| `At a minimum, add at least one element to the Body Meshes list ...` | `bodyMeshes` empty or `[0]` null | Add at least one body SMR. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:610-624] |
| `Avatars require Eye Bones or an Empty GameObject ... Eye Center Override ...` | No LeftEye and no override | Add eye bones or an override at the face. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:544] |
| Red dot in Scene, no handles | Any of the above validation failures | Read the inspector HelpBox; handles are disabled until valid. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:625-648] |
| `Asset Reference must be a GameObject!` | Crate wizard pointed at a non-prefab/scene object | Reference the prefab asset in the Project window. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:226] |
| `Crate already exists with that Barcode!` | Duplicate barcode | Change title/pallet; barcodes are unique warehouse-wide. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:281] |
| `Barcode too long! Max length is 120` | Long title/pallet | Shorten the title. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:47] |
| `A BoneTag on this Crate is null or empty.` | `_boneTags` null/empty entry | Clear or assign valid bone tags. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateEditor.cs:154] |
| `mesh too big` in Console | Preview `CombineMeshes` failed | Reduce mesh count/size; check for broken submeshes; preview may be missing. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:131-135] |
| Preview OK, avatar invisible/pink in game | Non-URP/custom shader | Set all materials to `Universal Render Pipeline/Lit (PBR Workflow)`. [wiki: Avatars.md] |
| Avatar in T-pose in game | Animator Avatar null / not Humanoid / Avatar field empty | Fix Rig tab and `Avatar.animator`; reimport. |
| Fingers mangled (“meat grinder”) | Hand/finger local axes inconsistent with arm | Fix bone axes in Blender before export; re-import. [wiki: Avatars.md] |
| Limbs sideways | A-pose or bones >45° from T-pose | Re-pose to T-pose in Blender. [wiki: Avatars.md] |
| Eyes inside head / face clipping | `eyeOffset` too small or override too deep | Raise `eyeOffset`; move override to face surface. |
| Avatar giant/tiny | Wrong FBX units or unintended root scale | Fix Convert Units or set a deliberate uniform root scale; ship a separate crate per size. [wiki: Avatars.md] |
| Blend shapes never move | Nothing drives them | Add Animator/code; avatar system has no blendshape driver. [12-avatar-and-rig-authoring.md] |
| Two peers see different avatars | Missing barcode/mod on one peer; LabFusion fallback | Install same pallet; check `DownloadAvatars`; verify barcode. [game: LabFusion.dll › LabFusion.Entities.RigAvatarSetter] |
| `Missing (Mono Script)` on prefab/components | Extended/VRM/VRChat script GUID not in project | Install the matching package/fork or remove the component; do not mix official SDK + Extended. [05-extended-sdk.md] |
| `SLZ Shaders Not Found` | `Assets/SLZShaders` missing in Extended project | `Stress Level Zero → URP Additional Asset Manager` → **Install Bonelab Shaders**. [local: URP/ModResources/URPModSetupUI.cs:14-30] |
| `Android Texture Compression Format must be ASTC` never clears | SDK `FixRule` calls the getter, exception is caught | Set Android texture compression to ASTC manually. [23-quest-build-performance.md] |
| `Failed to Copy ... pallet to ...` | Bad source/destination path or locked file | Check BuiltPallets output and Mods path. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ModBuilder.cs:86] |

## 6. Recipes

### 6.1 Recipe A — VRM/VRoid to BONELAB avatar

1. **Export** the VRM from VRoid Studio. Keep the source project; you will need clean hair/clothing textures.
2. **Unity check**: install a UniVRM release compatible with Unity 2021.3 (not the latest 2022.3-only release), import the VRM into a scratch project, and inspect the humanoid mapping, expression list and spring bones. [web: https://github.com/vrm-c/UniVRM]
3. **Round-trip through Blender** (recommended): import the VRM with the VRM add-on, apply transforms, verify T-pose and hand axes, remove VRM-only bones/components, export FBX with `Apply Scaling = FBX All` and no leaf bones. [wiki: Avatars.md]
4. **Unity import**: FBX → Humanoid / Create From This Model / Standard 4 Bones / Strip Bones. Map eyes if present; otherwise plan an `eyeCenterOverride`. [wiki: Avatars.md]
5. **Materials**: replace MToon with URP/Lit; `_MainTex`→`_BaseMap`, normal→`_BumpMap`, emission→`_EmissionMap`; rebuild alpha clip/transparent for hair. Delete MToon/VRM shaders and unused textures.
6. **Prefab**: root Animator + `Avatar`; split body/head/hair SMRs; wrists; eye override; eye offset; sounds optional.
7. **Spring bones**: replace with a rigidbody/joint chain or code; VRM spring bones are not simulated. [web: https://vrm.dev/en/vrm1/]
8. **Crate**: AvatarCrate → prefab → barcode `<Pallet>.Avatar.<Title>`; Generate Packed Assets; Pack for PC/Quest; test in game.

Checklist:

- [ ] T-pose, uniform scale, no VRM/spring components left
- [ ] Humanoid mapping complete; eye source valid
- [ ] Every material URP/Lit or intentional SLZ shader
- [ ] Hair alpha mode correct; no magenta
- [ ] Body/head/hair arrays split
- [ ] Crate barcode unique; preview generated
- [ ] In-game camera height and hands correct

### 6.2 Recipe B — Blender custom humanoid to avatar

1. Build/retarget the character to a Unity-style humanoid in Blender. Apply all object transforms (`Ctrl+A` → All Transforms) and keep unit scale 1.0.
2. Pose to T-pose. Check hand/finger axes with the armature axes overlay; make them consistent with the arms. [wiki: Avatars.md]
3. Ensure required bones: Hips, Spine, Chest, Neck, Head, Shoulders, Upper/Lower Arms, Hands, Upper/Lower Legs, Feet, Toes, Thumb/Index/Ring chains. Middle/Little optional but recommended. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:547-600]
4. Weight-paint; test in Pose Mode. Look for odd scales/rotations on bones. [wiki: Avatars.md]
5. Export FBX: `Apply Scaling = FBX All`, `Add Leaf Bones` off.
6. Unity: Humanoid import; Configure if auto-map fails; Model tab Convert Units/Blend Shapes/Weld/Legacy normals.
7. Materials: URP/Lit; assign base/normal/MAS/emission; texture import as §3.6.
8. Prefab: Animator + `Avatar`; body/head/hair; wrists; eyes/override; eye offset; optional sounds.
9. Crate, pack, test. If scale is off, fix the FBX units first, not the prefab root.

Checklist:

- [ ] Applied scale/rotation; armature at origin
- [ ] T-pose; axes consistent; no negative scale
- [ ] All required bones mapped
- [ ] Body mesh(es) assigned; head/hair split correctly
- [ ] URP/Lit materials; no Built-in Standard
- [ ] Crate + preview + in-game swap

### 6.3 Recipe C — Quest-optimized avatar

1. Start from a working PC avatar; duplicate the prefab and crates so you can compare.
2. Reduce mesh count: merge clothing/accessory SMRs that share a material; delete hidden geometry; keep body/head/hair splits only where needed.
3. Reduce materials: atlas textures; aim for a small number of URP/Lit materials; avoid unique shader variants.
4. Textures: 2048 body/face, 1024 hair/clothing, 512 small; ASTC 6×6/8×8; mipmaps on; Read/Write off. Compare against the measured per-avatar budgets in [35-avatar-performance-and-case-studies.md]. [23-quest-build-performance.md]
5. Shaders: URP/Lit or a Vulkan-capable SLZ shader; test the exact material in a Quest build, not just the Editor.
6. LODGroup if the avatar is high-poly; note only 3/41 sampled PC avatars had one, so it is optional but useful.
7. Rig: remove non-deforming helper bones; keep required humanoid bones; consider fewer twist bones.
8. Pack **Pack for Quest**; validation must pass (ASTC, Vulkan, IL2CPP, .NET 4.6). [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:45-85]
9. Install to the Android path and test on device: camera height, hands, material correctness, framerate, memory.
10. Keep a separate PC crate/bundle; do not assume the PC bundle works on Quest.

Checklist:

- [ ] ASTC + Vulkan + IL2CPP validation green
- [ ] Texture sizes/format within budget
- [ ] No DX11-only shader path
- [ ] Mesh/material count reduced
- [ ] On-device test passed
- [ ] Quest pallet installed under `Android/data/.../files/Mods`

### 6.4 Recipe D — multi-size avatar family

1. Finish one validated avatar prefab and crate.
2. Duplicate the prefab for each size; change **root scale uniformly** (e.g. 1.0, 1.15, 1.25). Do not scale individual bones/meshes.
3. Duplicate the crate; give each a distinct title/barcode and put the scale in the description (`1.0 Scale`, `1.25 Scale`), matching real mods. [local: Allie/Nekomata pallets]
4. Regenerate packed assets for each crate; remember the preview will look the same size because root scale cancels in the mesh bake.
5. Test eye height, hands, feet/floor, and gameplay stats for each size. Eye height is measured in world/root space, so root scale should change the derived measurements; verify rather than assume. `[INFERENCE]`
6. Pack once; all crates ship in one pallet folder. Test multiplayer: each size is a distinct barcode and LabFusion applies the sender’s `localScale`.
7. If shipping Quest, consider dropping redundant sizes to save bundle size; each avatar crate carries its own avatar bundle.

Checklist:

- [ ] Same source avatar, different uniform root scale (LOD/DM variants may legitimately differ)
- [ ] Distinct titles/barcodes/descriptions
- [ ] Preview regenerated per crate
- [ ] Eye height/hands/feet tested per size
- [ ] Multiplayer scale replication tested

### 6.5 Recipe E — convert a VRChat avatar

1. **Legal/source**: use a model you are allowed to redistribute. Do not rip a paid avatar from a bundle.
2. Open the VRChat Unity project (or import the source FBX). Remove `VRC Avatar Descriptor`, `PipelineManager`, `PhysBone`/`PhysBoneCollider`, contact sender/receiver, VRC constraints, expressions menu/parameters, OSC components and any VRChat-only scripts. [wiki: Avatars.md]
3. Remove the FX AnimatorController and expression layers unless you deliberately port a specific toggle; BONELAB does not use VRChat’s expression menu. `[INFERENCE]`
4. Convert materials from Poiyomi/lilToon/MToon/custom to URP/Lit; remap base/normal/MAS/emission; rebuild cutout/transparency. [wiki: Avatars.md]
5. Replace PhysBones (hair, tail, ears, clothing) with rigidbody/joint chains, a code mod, or omit them. VRChat PhysBones are not BONELAB components. [web: https://creators.vrchat.com/avatars/avatar-dynamics/physbones]
6. Check the humanoid rig: T-pose, scale, eye bones, hand axes. VRChat models are often already Humanoid but may have A-pose or extra bones.
7. Delete viseme blendshapes/face-tracking setups or leave them undriven; BONELAB has no VRChat face-tracking/expression driver. [web: https://creators.vrchat.com/avatars/face-tracking/]
8. Add `Avatar`, body/head/hair arrays, wrists, eye override/offset; create the crate; pack; test in game.

Checklist:

- [ ] No VRChat SDK/PhysBone/expression components
- [ ] No FX AnimatorController unless intentionally ported
- [ ] All materials URP/Lit/SLZ-supported
- [ ] Secondary motion replaced or intentionally omitted
- [ ] Humanoid/T-pose/eyes/hands valid
- [ ] In-game appearance and multiplayer tested

## 7. Import traps

- **Preview is untextured and scale-neutral.** Do not use it to judge shader, texture, transparency, emission, or size. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CratePreview.cs:259-265] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:26-39]
- **Preview bakes the current pose.** A prefab saved in a crouch previews crouched; an A-pose prefab previews A-pose. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:84-95]
- **A-pose is not “close enough.”** Limbs >45° from T-pose can appear sideways; fix in Blender. [wiki: Avatars.md]
- **Hand axes are the “meat grinder” cause.** Unity cannot repair them; fix in Blender. [wiki: Avatars.md]
- **Root scale is a real scale control, not always a bug.** Real mods use 0.0855–5.103 (Mamehinata GIANT 5.103; first-bundle sample max 1.5). Keep it uniform/positive and document intentional sizes; fix unintended unit errors with Convert Units/export scale. `[INFERENCE]` from the corpus + `SerializedAvatarStats.localScale`.
- **Eye clipping is an offset problem.** Move `eyeCenterOverride` to the face surface and raise `eyeOffset`; do not move the eye bones into the mesh. [wiki: Avatars.md]
- **Giant/tiny after import** usually means FBX units/Convert Units, not the crate. Compare to a 1 m cube. [wiki: Avatars.md]
- **Missing bones** are reported by name in the HelpBox; map them, do not ignore the red dot. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:578]
- **Blend shapes are dead weight unless driven.** The avatar system does not animate them; VRChat visemes/expressions will not carry over. [12-avatar-and-rig-authoring.md]
- **Colliders/bounds**: avatars normally have zero `colliderBounds`; do not add colliders just to make the bounds non-zero. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:97-121]
- **Stale preview/cache**: regenerate packed assets after mesh changes; the game also caches avatars. `[INFERENCE]` from `_avatarCache` and `GeneratePackedAssets`.
- **VRChat FX controllers**: 6/41 sampled avatars still had a non-null controller (e.g. `FXbunny`). Remove them unless intentionally ported; they are not needed for BONELAB. `[INFERENCE]`
- **Extended script GUIDs**: `HandPose` is `c8dee6e9…` in the package but `62218a79…` in the repo zip; mixing them makes every pose a missing script. [local: MarrowSDKExt/.../HandPose.cs.meta:2] [local: Marrow-ExtendedSDK/.../HandPose.cs.meta:2] [12-avatar-and-rig-authoring.md]
- **Official SDK + Extended together** duplicate every dummy type; remove the official SDK before adding Extended. [05-extended-sdk.md]
- **Quest ASTC validation fix is broken** (calls the getter); set ASTC manually. [23-quest-build-performance.md]
- **Texture Read/Write is stripped at pack time**, even for prevented textures; code that reads pixels will break after packing. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamTool.cs:288-295]

## Gotchas

- `AvatarCrate` is literally empty; if you are looking for avatar-specific crate fields, they do not exist. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AvatarCrate.cs:7-9]
- `AvatarCrateEditor` labels the asset field **Avatar Prefab**, but the type check is still `GameObject`. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AvatarCrateEditor.cs:10-18]
- `Preview Mesh Options` only appears in the GameObjectCrate inspector; `PreviewMeshQuality` is only drawn when `CustomQuality` is true. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/GameObjectCrateEditor.cs:43-58]
- `colliderBounds` is generated from non-trigger child colliders in a temporary instantiated prefab, then the root position is subtracted. Zero is normal for avatars. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:97-121]
- `_previewMeshQuality` is `[Range(0,1)]` default `.5`; `_maxLODLevel` is `[Range(0,5)]` default `0`. They do not affect gameplay. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:47-58]
- `Reset()` puts every SMR whose name does not contain “head” into `bodyMeshes`; a `Face`/`Hair` naming convention can surprise you. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:845-857]
- `requiredBonesOrRefsMissing` is overwritten by whichever validation pass runs last (`RequiredAvatarBonesExist`, `RequiredWristBoneFieldsFilled`, `RequiredBodyMeshesFilled`). Do not serialize assumptions about it. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:530-624]
- The eyes condition is a **warning** in the inspector but a **fatal red dot** in the Scene gizmo; absence of gizmos usually means validation failed, not a rendering bug. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:542-545] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:18-24]
- The crate asset filename is `<TitleNoDots>.ac.asset`, not `<Title>.asset`; the extension is the capital letters of `AvatarCrate`, lowercased. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:287-305]
- Barcode generation strips dots from the title and appends to `<Pallet>.Avatar`; plan the title before creating the crate. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:69-72]
- `Pack Pallet` runs project validation first; if it opens the validation window and does nothing, that is the gate, not a pack crash. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:24-31]
- The editor’s install copy logs `Copied <barcode> pallet to <path>`; a silent failure usually means you are looking at the wrong `Mods` folder (install-folder vs persistentDataPath). [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ModBuilder.cs:81] [04-editor-build-backlot.md]
- `Avatar` has no runtime `Awake` in the SDK; all measurement/stat code is in the game assembly. An SDK-only test harness cannot validate an avatar. [12-avatar-and-rig-authoring.md]
- Multiple sizes must be **separate crates**, not one crate with a slider; real mods ship separate crates per size. [local: Allie/Nekomata pallets]

## Verification notes

- Read and grepped SDK 1.2.0 sources: `Avatar.cs`, `AvatarGizmos.cs`, `AvatarEditor.cs`, `AvatarCrate.cs`, `GameObjectCrate.cs`, `GameObjectCrateEditor.cs`, `AvatarCrateEditor.cs`, `Crate.cs`, `Scannable.cs`, `Barcode.cs`, `CrateWizard.cs`, `CratePreview.cs`, `PalletEditor.cs`, `PalletPackerEditor.cs`, `MeshCroncher.cs`, `ModBuilder.cs`, `MarrowGenericValidationRules.cs`, `MarrowProjectValidationWindow.cs`, `TextureStreamTool.cs`, `MarrowContentBuildScript.cs`, `AddressablesManager.cs`, `AssetWarehouseWindow.cs`, `CrateEditor.cs`. Confirmed every editor message, menu path, field name/default, and generated-asset path cited here.
- `diff -q` against the 1.2.1 tree for the avatar/crate/editor files cited: identical, so the claims apply to 1.2.0 and 1.2.1. [12-avatar-and-rig-authoring.md] already established this for the avatar types; crate/editor files were checked the same way.
- `ilspycmd -t Il2CppSLZ.VRMK.Avatar` and `-t Il2CppSLZ.Marrow.RigManager` on `Il2CppSLZ.Marrow.dll` — confirmed the runtime Avatar measurement members and `SwapAvatarCrate(Barcode, bool cache, Action<bool>)`.
- `ilspycmd` on `LabFusion.dll` 1.14.3 — read `LabFusion.Entities.RigAvatarSetter`, `LabFusion.Network.PlayerRepAvatarData`, and `LabFusion.Data.SerializedAvatarStats`; confirmed barcode + 420-byte stats, `DownloadAvatars` install request, calibration-avatar fallback, and `localScale` application.
- UnityPy 1.25.4 read-only scans over 41 installed `*_avatars_assets_avatar` bundle directories under `<MODS>`: measured SMR counts (1–28), Transform counts (49–1517), root scales (0.0855–5.103; first-bundle sample max 1.5), 39/41 Animator+Avatar same GameObject, 6/41 non-null AnimatorController, 3/41 LODGroup; inspected `Anime.Generic/001.bundle` in detail (11 body + 1 head + 2 hair, root `(1.3,1.3,1.3)`, `SLZ/SLZ Unlit` materials, null controller); inspected Allie (1.0/1.25) and Nekomata (1.074/1.174) scale variants.
- UnityPy read-only scan of the shipped `nullbody.bundle`: 263 GameObjects, 149 MonoBehaviours, 2 Animators, 1 Unity Avatar, 4 SMRs, 17 Rigidbodies, 17 ConfigurableJoints; no serialized `SLZ.VRMK.Avatar` fields in MonoBehaviour typetrees.
- `jq` over `Allie.AllieShinano.pallet.json` and `CheburKot.Nekomata.pallet.json` — confirmed crate titles/descriptions/scales.
- Read `wiki/Avatars.md` (all 245 lines), `wiki/ProjectSetup.md`, `Docs/Avatars.md`, `12-avatar-and-rig-authoring.md`, `18-npc-creation.md`, `23-quest-build-performance.md`, `24-shaders-materials-urp.md`, `04-editor-build-backlot.md`, and `05-extended-sdk.md` for cross-checks.
- Read Extended `NpcAvatar.cs` from PATCH-2 and original; confirmed it is absent from MAINTAINED and from the game assembly class list.
- External: UniVRM README (Unity 2022.3 for latest; older release for 2021.3), VRM 1.0 and UniVRM material pages, VRChat PhysBones/face-tracking pages, Unity 2021.3 Texture Importer docs.
- Did **not** run the Unity Editor, pack a pallet, launch BONELAB, or modify any project/mod/asset. All runtime/native behavior claims are source-inspection or marked `[INFERENCE]`/`[UNVERIFIED]`.

## Open questions

- Exact `Avatar.PrecomputeAvatar` math is native and not decompilable with `ilspycmd`; whether a root-scale change scales every derived stat exactly as expected is `[UNVERIFIED]` (the gizmo eye-height math is world-space, so it should).
- Whether the game uses `_colliderBounds` for avatar menu framing or only generic crate preview; no avatar-specific reader was found.
- Whether in-game player avatars honor `LODGroup` identically to props, and at what distance; not runtime-tested.
- Whether a Quest peer can receive a PC avatar barcode and fall back cleanly when the Quest pallet exists but the avatar is PC-only; LabFusion downloads by barcode, not platform. `[UNVERIFIED]`
- Whether `SLZ.VRMK.NpcAvatar` maps to a hidden/native NPC component under a different name; it is absent from both game assemblies' class lists and from MAINTAINED, so it is treated as an Extended authoring helper only.
