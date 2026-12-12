---
title: NPC model and audio replacement — skeleton, muscles, Animator, voice
applies_to: BONELAB 1.744.58126 (Patch 6) / Marrow SDK 1.2.0 / Extended 1.2.1 / PCVR only
confidence: high for the shipped-asset structure and type/member surfaces (bundle typetrees + decompiled metadata); medium for what the IL2CPP method bodies do with those fields; low/`[UNVERIFIED]` for anything requiring an in-game run
last_verified: 2026-12-12
---

# NPC model and audio replacement

This doc owns the **body contract** of a cloned BONELAB NPC: which skeletons exist, what the 17 muscles
actually point at, how the visible mesh is bound to the ragdoll, what the Animator/Avatar must supply,
how jaw/eyes/face events are wired, and every audio field you can retarget. Donor selection, the clone
sequence, spawn/registration, asset loading and the legal envelope are owned by
[39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md); the vanilla hierarchy and the three
authoring routes are [18-npc-creation.md](18-npc-creation.md); the audio graph, mixer groups and VFX are
[32-audio-and-vfx.md](32-audio-and-vfx.md); player-avatar faces, visemes and `EyeAndHeadAnimator` type
facts are [37-avatar-animation-and-face-tracking.md](37-avatar-animation-and-face-tracking.md).

**Evidence basis.** Everything marked "measured" was read out of the shipped spawnable bundles
(`nullbody`, `ford`, `nullbodyagent`) with UnityPy 1.25.4 (read-only): GameObject/Transform trees,
component typetrees, `Avatar` human description, `Animator` references. Type names and members come from
the IL2CPP interop assemblies; no Unity Editor, game run, or device run was performed, so every statement
about *when* code runs is `[INFERENCE]` or `[UNVERIFIED]`.

## TL;DR

- A vanilla NPC is **three hierarchies**, not one: the animated **target rig** (`brettEnemy@neutral`,
  38 bones, humanoid Animator **with** a controller), the **physics rig** (`Physics`, 17 bodies), and the
  **render rig** (`char_voidNullmen`, 4 LOD `SkinnedMeshRenderer`s on a separate 84-node skeleton whose
  Animator has **no controller**). Measured on `nullbody.bundle`.
- `PuppetMaster.targetRoot` points at the **target rig**, and all 17 `Muscle.target` Transforms are bones
  of that rig — not of the visible mesh. Measured.
- The visible mesh does **not** follow the Animator. Each LOD renderer carries a
  `SLZ.Marrow.PuppetMasta.SkinnedBoneRebind` whose `bones` array is the **physics** hierarchy; the only
  mechanism in the asset that can bind that skin to the bodies is this component. `[INFERENCE]` that it
  does so at `Awake()` (the typetree proves the fields and the `Awake`/`RebindTool` methods, not their
  bodies). That is why the visuals track the ragdoll and why the donor's animation clips are **not**
  needed for body deformation. [game: Il2CppSLZ.Marrow.dll —
  SLZ.Marrow.PuppetMasta.SkinnedBoneRebind]
- Therefore the cheap, low-risk reskin is **visual-only**: keep both donor rigs and the controller, swap
  the meshes/materials, and supply your own bone→donor-body map. Skeleton replacement (retargeting to your
  own bone names) is a different, much larger job — 17 muscle targets, `targetRoot`, IK references,
  `eyeTran`, `mouthTran`, joint/RB arrays.
- Voice is **not** an `AudioSource` on the prefab. It is a serialized `SubBehaviourSfx` **instance inside
  the AI behaviour**: 16 `AudioClip[]` banks + 3 single loop clips + `pitchMultiplier` + one
  `AudioSource impactSource`. The whole prefab contains exactly **one** `AudioSource`
  (`AiRig/BehaviourPowerLegs/ImpactSrc`). Measured.
- Face/voice events live in a serialized `SubBehaviourFaceanim` on the same behaviour:
  `faceAnimEnabled`, `mouthTran`, and 9 clip banks of `FaceEvent{clip, triggerIndex, animIndex}`.
  `Null Body` ships `faceAnimEnabled = false`; `Ford` ships `true`. Measured.
- `NPCFaceAudio : SpawnDecorator` is the public entry point for "say hello / gesture": `aiBrain`,
  `powerLegBehaviour`, `TriggerGreeting(int greet = -1)`, `TriggerGesture(int gest)`, `OnSpawn(GameObject)`.
- Half the fields you want to replace are `private [SerializeField]` (`pitchMultiplier`, the face-event
  banks). Public-field assignment works for the `SubBehaviourSfx` banks; everything else needs an
  `Il2CppFieldInfo` lookup or a Harmony patch. Plan for that up front.
- Donor controller, clips, meshes and materials are asset references, mostly into **other** bundles
  (material `m_FileID 7`, mesh `m_FileID 8`, controller `m_FileID 73` in `nullbody`); `Ford`'s controller
  is in-bundle (`m_FileID 0`). Either way you did not author them and may not ship them; a runtime clone
  keeps them by never copying them.

## 1. Measured structure of a vanilla NPC

Counts are for `bonelabcontent_spawnables_assets_spawnable\nullbody.bundle`
(`<BONELAB_INSTALL>\BONELAB_Steam_Windows64_Data\StreamingAssets\aa\StandaloneWindows64\...`) unless
stated.

| Object | Type count | Role |
|---|---|---|
| `NullBody` (root) | 6 MonoBehaviours: `InteractableHostManager`, `AgentLinkControl`, `AIBrain`, `MarrowEntity`, `VisualDamageController`, `Poolee` (`[INFERENCE]` from zero serialized keys; identity not GUID-resolved) | AI/damage/pooling root; NPC HP is the behaviour's inline `SubBehaviourHealth`, not a root `Health` |
| `NullBody/Physics` | 17 `Rigidbody`, 17 `ConfigurableJoint`, 17 `CapsuleCollider` + 18 `BoxCollider` + 2 `SphereCollider`, 1 `PuppetMaster` | ragdoll |
| `NullBody/AiRig` | behaviour + loco controller + `ImpactSrc` `AudioSource` | AI brain host |
| `NullBody/brettEnemy@neutral` | 38 bones, 1 `Animator`, 1 `Avatar` (`brettEnemy@neutralAvatar`), 1 `LODGroup` | animated target rig |
| `NullBody/char_voidNullmen` | `Animator` (no controller), 84-node `SHJntGrp` skeleton, 4 `SkinnedMeshRenderer`s | render rig |

Totals for the file: 263 GameObjects/Transforms, 149 MonoBehaviours, 2 Animators, 1 Avatar, 1 LODGroup,
1 AudioSource, 4 SkinnedMeshRenderers, 1 MeshFilter/MeshRenderer pair (`AiRig/Loco/Tether`).
The three donors do **not** share one layout: root names differ (`NullBody`, `NullBody_RooftopAgent`,
`NPC_Ford_BWOrig`) and `Ford` parents its renderers under the animated rig with six meshes per LOD
(§1.5). **Never hardcode a root name or a render-node name**; reach both through `AIBrain`,
`PuppetMaster` and the `SkinnedMeshRenderer` list.

### 1.1 The two Animators are not interchangeable

| Animator | `m_Avatar` | `m_Controller` | `m_ApplyRootMotion` | `m_CullingMode` |
|---|---|---|---|---|
| `brettEnemy@neutral` | local `brettEnemy@neutralAvatar` | external (`m_FileID 73`) | `false` | `0` (AlwaysAnimate) |
| `char_voidNullmen` | external (`m_FileID 8`) | **none** (`m_PathID 0`) | `true` | `1` (CullUpdateTransforms) |

Measured typetrees. The visible rig therefore has an Avatar but no controller: nothing animates it
directly. Its skinning is redirected to the physical bodies at runtime by `SkinnedBoneRebind` (§1.3), and
its `m_RootBone` is *already* `brettEnemy@neutral/SHJntGrp/MAINSHJnt` in the asset — evidence that the
authored bind skeleton and the live skeleton were deliberately kept separate.

### 1.2 The 17 muscles, in shipped array order

`PuppetMaster` sits on `NullBody/Physics` and owns a 17-entry `muscles` array. Measured index → name →
`Muscle.target` bone (`target` is a `Transform` reference; names below are the verbatim bone names):

| # | `muscles[i].name` | `Muscle.target` |
|---:|---|---|
| 0 | `Root_M` | `brettEnemy@neutral/.../ROOTSHJnt` |
| 1 | `Hip_L` | `.../ROOTSHJnt/l_Leg_HipSHJnt` |
| 2 | `Knee_L` | `.../l_Leg_HipSHJnt/l_Leg_KneeSHJnt` |
| 3 | `Ankle_L` | `.../l_Leg_KneeSHJnt/l_Leg_AnkleSHJnt` |
| 4 | `Hip_R` | `.../ROOTSHJnt/r_Leg_HipSHJnt` |
| 5 | `Knee_R` | `.../r_Leg_HipSHJnt/r_Leg_KneeSHJnt` |
| 6 | `Ankle_R` | `.../r_Leg_KneeSHJnt/r_Leg_AnkleSHJnt` |
| 7 | `Spine_M` | `.../Spine_01SHJnt/Spine_02SHJnt` |
| 8 | `Chest_M` | `.../Spine_02SHJnt/Spine_TopSHJnt` |
| 9 | `Head_M` | `.../Spine_TopSHJnt/Neck_01SHJnt/Neck_TopSHJnt` |
| 10 | `Shoulder_L` | `.../Spine_TopSHJnt/l_Arm_ClavicleSHJnt/l_Arm_ShoulderSHJnt` |
| 11 | `Elbow_L` | `.../l_Arm_ShoulderSHJnt/l_Arm_Elbow_CurveSHJnt` |
| 12 | `Wrist_L` | `.../l_Arm_Elbow_CurveSHJnt/l_Hand_1SHJnt` |
| 13 | `Shoulder_R` | `.../Spine_TopSHJnt/r_Arm_ClavicleSHJnt/r_Arm_ShoulderSHJnt` |
| 14 | `Elbow_R` | `.../r_Arm_ShoulderSHJnt/r_Arm_Elbow_CurveSHJnt` |
| 15 | `Wrist_R` | `.../r_Arm_Elbow_CurveSHJnt/r_Hand_1SHJnt` |
| 16 | `Jaw_M` | `.../Neck_TopSHJnt/Head_JawSHJnt` |

Two corrections to assumptions elsewhere:

- The array is Root → legs (L,R) → spine/chest/head → arms (L,R) → jaw; legs are indices 1–6 (not 0–5).
  That *is* legs-before-spine, which is what the toolkit means by "legs-first" — it does not mean legs
  start at index 0. `Muscle` entries are resolved by `target` reference and index, so treat the order as
  **asset data**; copy `muscles[]` with its `target` references and never synthesise or re-sort it.
- `humanoidConfig` is `null` on this prefab, i.e. the donor does **not** use
  `PuppetMasterHumanoidConfig`; the humanoid mapping is baked into each muscle's `props` and the table
  itself is gone.

`props` is **per muscle**, not a uniform template (measured, verbatim):

| # | muscle | `group` | `mappingWeight` | `muscleWeight` | `muscleDamper` | `mapPosition` | `ignoredMuscleIndexs` |
|---:|---|---:|---:|---:|---:|---:|---|
| 0 | `Root_M` | 0 | 1.0 | 1.0 | 0.7 | 0 | — |
| 1 | `Hip_L` | 5 | 1.0 | 1.0 | 1.0 | 0 | 4,5 |
| 2 | `Knee_L` | 5 | 1.0 | 1.0 | 1.0 | 0 | 4,5,6 |
| 3 | `Ankle_L` | 6 | 1.0 | 1.0 | 1.0 | 0 | 5,6 |
| 4 | `Hip_R` | 5 | 1.0 | 1.0 | 1.0 | 0 | — |
| 5 | `Knee_R` | 5 | 1.0 | 1.0 | 1.0 | 0 | — |
| 6 | `Ankle_R` | 6 | 1.0 | 1.0 | 1.0 | 0 | — |
| 7 | `Spine_M` | 1 | 1.0 | 0.75 | 1.0 | 0 | — |
| 8 | `Chest_M` | 1 | 1.0 | 0.75 | 1.0 | 0 | 0 |
| 9 | `Head_M` | 2 | 1.0 | 0.5 | 1.0 | 1 | — |
| 10 | `Shoulder_L` | 3 | 1.0 | 0.3 | 1.0 | 1 | — |
| 11 | `Elbow_L` | 3 | 1.0 | 0.2 | 1.0 | 0 | — |
| 12 | `Wrist_L` | 4 | 1.0 | 0.1 | 1.0 | 0 | — |
| 13 | `Shoulder_R` | 3 | 1.0 | 0.3 | 1.0 | 1 | — |
| 14 | `Elbow_R` | 3 | 1.0 | 0.2 | 1.0 | 0 | — |
| 15 | `Wrist_R` | 4 | 1.0 | 0.1 | 1.0 | 0 | — |
| 16 | `Jaw_M` | 2 | **0.0** | 1.0 | 1.0 | 0 | — |

  Only `Root_M` is `group 0 / weight 1 / damper 0.7`. Copy each donor `Muscle.props` verbatim instead of
  synthesising them: a single template destroys the leg/arm/head weight gradient, and
  `Jaw_M.mappingWeight = 0.0` means the jaw is **unmapped** in vanilla — any "the jaw follows
  `Head_JawSHJnt`" expectation is wrong until you raise that weight. The `group` values (0–6) and the
  `ignoredMuscleIndexs` sets look humanoid-derived (IK/internal-collision grouping) `[INFERENCE]`; there
  is no humanoid table to swap, so a retarget edits these 17 entries.

`PuppetMaster` serialized values on `Null Body` (measured): `state = 0` (`Alive`), `mode = 0` (`Active`),
`blendTime 0.1`, `mappingWeight 0.0`, `muscleWeight 1.0`, `muscleSpring 5.0e6`,
`muscleDamper 1.0e5`, `solverIterationCount 6`, `updateJointAnchors true`, `angularLimits true`,
`internalCollisions false`, `cullAnimators true`, `cullableAnimators []`, `solvers []`,
`visualizeTargetAnimation false`, `visualizeTargetPose false`,
`stateSettings { killDuration 0.75, deadMuscleWeight 0.01, deadMuscleDamper 400, maxFreezeSqrVelocity 0.2,
enableAngularLimitsOnKill true, enableInternalCollisionsOnKill true }`. Field semantics are in
[18-npc-creation.md](18-npc-creation.md) §6.3; this doc only uses them as retarget constraints.

### 1.3 The render chain: 4 LODs + `SkinnedBoneRebind`

`char_voidNullmen/voidNullmen_mesh_all` holds `voidNullmen_mesh_LOD0…LOD3`; each is a
`SkinnedMeshRenderer` **plus** a `SkinnedBoneRebind` MonoBehaviour. Measured:

| Renderer | SMR `m_Bones` | `SkinnedBoneRebind.bones` | `rebindBone` (true count) | `m_UpdateWhenOffscreen` | blendshapes |
|---|---:|---:|---:|---|---:|
| `voidNullmen_mesh_LOD0` | 83 | 83 | 0 | `false` | 0 |
| `voidNullmen_mesh_LOD1` | 66 | 66 | 0 | `false` | 0 |
| `voidNullmen_mesh_LOD2` | 64 | 64 | 0 | `false` | 0 |
| `voidNullmen_mesh_LOD3` | 64 | 64 | 0 | `false` | 0 |

The component (`SLZ.Marrow.PuppetMasta.SkinnedBoneRebind`, `SLZ.Marrow.dll`) exposes exactly five
serialized fields — `Transform[] bones`, `bool[] rebindBone`, `SkinnedMeshRenderer skinnedMeshRenderer`,
`Mesh meshToRead`, `Mesh meshToWrite` — and two methods whose native bodies are private, `Awake()` and
`RebindTool()` (the Il2CppInterop wrappers are `public unsafe`, §7.2).
[game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.PuppetMasta.SkinnedBoneRebind]

- In the asset, the SMR's own bone array points at the **authored** skeleton
  (`char_voidNullmen/SHJntGrp/MAINSHJnt/...`), while the component's `bones` array points at **physics
  bodies** (`Physics/Root_M`, `Physics/Root_M/skn_spine1`, `Physics/Root_M/Spine_M`,
  `Physics/Root_M/Hip_R/Knee_R/Ankle_R/skn_ball_R`, …). Measured; all but the first entry on LOD0 — the
  root entry (`bones[0]`) is the authored skeleton root `char_voidNullmen/SHJntGrp/MAINSHJnt`, not a
  physics body. The same holds for 82/83 on LOD0 and 100 % on LOD1–3.
- `rebindBone` is a `bool[]` parallel to `bones`, all `false` on all four LODs of `Null Body`, and
  `meshToRead`/`meshToWrite` are null. Ford is the exception: its face LOD0 renderer ships two `true`
  entries (the eye bones, §1.5). How `rebindBone` and the mesh pair are interpreted is inside the
  opaque IL2CPP bodies → `[UNVERIFIED]`. What is not in doubt is that the arrays are index-aligned pairs.
- Consequence: the visible skin deforms from the **ragdoll**, and the animated target rig only drives the
  muscles. This is why an NPC reskin does not need the donor's body clips. `[INFERENCE]` for the exact
  ordering (Awake vs. PuppetMaster init), which matters if you add your own component (§2.2).

Materials: all four LODs share **one** material reference (`m_Materials[0]`, `m_FileID 7` = external),
and all four meshes are external (`m_Mesh.m_FileID 8`). One-material, four-LOD, no-blendshape body.

### 1.4 The donor avatar is humanoid, with eyes mapped

`brettEnemy@neutralAvatar.m_HumanDescription` (measured, 139 skeleton nodes) maps 24 humanoid bones,
including both eyes — and **no** jaw, because `Jaw` is not a `HumanBodyBones` value:

`Hips←ROOTSHJnt`, `Spine←Spine_01SHJnt`, `Chest←Spine_02SHJnt`, `UpperChest←Spine_TopSHJnt`,
`Neck←Neck_01SHJnt`, `Head←Neck_TopSHJnt`, `LeftEye←l_Eye_01SHJnt`, `RightEye←r_Eye_01SHJnt`,
`Left/RightShoulder←l/r_Arm_ClavicleSHJnt`, `Left/RightUpperArm←…_Arm_ShoulderSHJnt`,
`Left/RightLowerArm←…_Arm_Elbow_CurveSHJnt`, `Left/RightHand←…_Hand_1SHJnt`,
`Left/RightUpperLeg←…_Leg_HipSHJnt`, `Left/RightLowerLeg←…_Leg_KneeSHJnt`,
`Left/RightFoot←…_Leg_AnkleSHJnt`, `Left/RightToes←…_Leg_BallSHJnt`.
`m_ArmStretch = m_LegStretch = 0.05`. The jaw hinge is a plain bone, `Head_JawSHJnt`.

The target rig also carries FinalIK-family solver components on four joints (serialized fields
`fixTransforms`, `animator`, `solver`): `…/l_Leg_HipSHJnt`, `…/r_Leg_HipSHJnt`,
`…/l_Arm_ShoulderSHJnt`, `…/r_Arm_ShoulderSHJnt`.
The Extended package ships facsimiles under `Scripts/RootMotion/FinalIK/` for this reason — see
[05-extended-sdk.md](05-extended-sdk.md).

### 1.5 Donor layouts differ — measure yours before writing a rebind

Two vanilla layouts exist among the three donors sampled. Both end in the same place (skin bound to
physics bodies through `SkinnedBoneRebind`), but the objects you touch are different:

| | `Null Body` / `Null Body Agent` | `Ford` |
|---|---|---|
| Render container | separate `char_voidNullmen` object | under the animated rig, `brettEnemy@neutral/geoGrp/...` |
| Authored skin skeleton | `char_voidNullmen/SHJntGrp` (84 nodes) | `brettEnemy@neutral/Brett@neutral_LODs/SHJntGrp` |
| Meshes | 4 (`voidNullmen_mesh_LOD0…3`), 1 renderer per LOD | 6 (body, face, hairCap, hairCards, l_hand, r_hand), 6 renderers per LOD |
| SMR `m_Bones` | 83 / 66 / 64 / 64 | 87 on every renderer |
| SMR `m_RootBone` | `brettEnemy@neutral/SHJntGrp/MAINSHJnt` (target rig) | a **physics** body: `Physics/Root_M`, `…/Head_M`, `…/R_Hand_2`, `…/L_Hand_2` |
| `SkinnedBoneRebind.bones` | 83 / 66 / 64 / 64 | 87 on every renderer |
| `SkinnedBoneRebind.rebindBone` (true count) | 0 / 0 / 0 / 0 | 2 on face LOD0 (`rebindBone[75]`/`[76]` → `…/Head_M/skn_headTop/skn_eye_L`/`skn_eye_R`), 0 elsewhere |
| Blendshapes | 0 on all LODs | 43 on face LOD0, 0 on the other 23 renderers |
| LOD thresholds | 0.30 / 0.03 / 0.003 / 0.0003 | 0.60 / 0.40 / 0.15 / 0.00526 |
| Controller ref | external (`m_FileID 73`) | in-bundle (`m_FileID 0`) |
| `faceAnimEnabled` | `false` | `true` |

Measured. Practical consequences:

- **Do not assume one mesh per LOD.** Ford splits the character into body/face/hair/hands; a reskin that
  replaces "the" mesh must replace or hide all six, or you get a hairless face floating over your model.
- **Do not assume the skin skeleton is a sibling object.** On Ford it lives inside the animated rig, and
  destroying render objects carelessly can take solver bones with it.
- **Do not assume the controller is external.** Ford's is in the bundle, so the "it is in another bundle"
  argument does not generalise; the redistribution argument (you did not author it, you may not ship it)
  does.
- Multi-material characters exist: Ford's per-LOD renderer count implies more than one material slot;
  count `sharedMaterials` on the donor you target instead of assuming one (§5).
- **Do not assume a shape-less face.** Ford's face mesh has 43 blendshapes on LOD0; a replacement face
  without them loses its facial animation (§2.2).

## 2. `Muscle.target` / `targetRoot` constraints

### 2.1 What the puppet reads

At runtime `PuppetMaster` drives each `Rigidbody` towards its `Muscle.target` pose, weighted by
`Muscle.props` and the global `mappingWeight`/`muscleWeight`/spring/damper. `Muscle` serializes
`name`, `target`, `props`, `state`, `parentIndexes`, `childIndexes`, `broadcaster`,
`jointBreakBroadcaster`, `marrowJoint`, `marrowBody`
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/Muscle.cs:77-116]. Three hard rules
follow directly from the field shapes:

1. **Every `Muscle.target` must be a live `Transform` that moves each frame**, and the set must be
   kinematically consistent (parent chain order matters for pose mapping). In vanilla those are the
   Animator-driven bones of the target rig. `[INFERENCE]` for the ordering constraint itself; the
   reference type and the measured target set are certain.
2. **`targetRoot` is only a convenience root** (`PuppetMaster` also serializes `marrowEntity`,
   `_poolee`, `solvers`, `cullableAnimators`). Measured on `Null Body`: `targetRoot =
   brettEnemy@neutral`, i.e. the **animated** hierarchy, not `char_voidNullmen`. If you reparent or
   destroy that object the puppet has no target pose and the body collapses to whatever
   `mappingWeight`/`state` produce.
3. **Bone *names* are irrelevant; Transform *identity* is the contract.** Nothing in `PuppetMaster` or
   `Muscle` resolves by name, so a custom skeleton can serve as the target rig as long as you assign the
   17 references (and the rig keeps a humanoid-ish pose).

### 2.2 Route A — visual-only rebind (recommended)

Keep the donor prefab's `Physics` and `brettEnemy@neutral` hierarchies and its Animator/controller
untouched; replace only what the render rig draws. This is the route that inherits AI, ragdoll, IK,
grabbing, damage and pooling with zero changes to behaviour code.

Procedure (each step is a runtime edit on the spawned instance):

1. Resolve the instance root from `AIBrain`/`PuppetMaster`, never from a hardcoded name, and enumerate
   the donor `SkinnedMeshRenderer`s instead of assuming one per LOD (§1.5).
2. Collect the donor physics body Transforms once (`Physics/Root_M`, `…/Spine_M`, `…/Chest_M`,
   `…/Head_M`, `…/Jaw_M`, `…/Shoulder_L…Wrist_R`, `…/Hip_L…Ankle_R`) plus the `skn_*` helper Transforms
   that the 83-bone array uses for toes/balls/fingers.
3. Build a map from **your** mesh's bone order to those Transforms (by name, by index table, or by
   matching humanoid roles). Your mesh does not need 83 bones; it needs one entry per bone your
   `SkinnedMeshRenderer` skins to.
4. Instantiate your mesh objects under the donor root (or reparent the donor `voidNullmen_mesh_*`
   objects' renderers), assign `SkinnedMeshRenderer.sharedMesh`, `sharedMaterials`, `bones`, `rootBone`,
   then re-enable.
5. Rebuild the `LODGroup` renderer lists (§5), or disable the donor `LODGroup` and use your own LOD
   management.
6. Leave `char_voidNullmen`'s Animator in place (it has no controller, so it is inert) or destroy the
   donor render objects outright — but keep whatever the `SkinnedBoneRebind` components are parented to
   consistent with your new renderers.

Constraints that actually break this route:

| Constraint | Why | Evidence |
|---|---|---|
| Bind pose must match the physics rest pose | The render skeleton is skinned to bodies whose rest transforms are the puppet's default pose | `SkinnedBoneRebind.bones` = physics bodies, measured |
| Bone arrays are index-aligned with the mesh | Unity skinning is index-based; a shifted array twists the mesh | SMR `m_Bones` vs component `bones`, measured |
| `rootBone` must be one ancestor above every bone in the array | Bounds/culling and some skinning paths use it; two shipped patterns exist — Null Body uses the target-rig `…/MAINSHJnt`, Ford uses physics bodies (`Root_M`, hand bones) | `m_RootBone` measured, §1.5 |
| Mesh must be **skinned**, not a static child | Nothing copies ragdoll transforms into arbitrary children | §1.3 |
| No blendshape dependency on Null Body / Null Body Agent | These two bodies have 0 shapes and nothing in their NPC path writes weights. **Ford is different**: its face LOD0 has 43 shapes, so keep Ford's face mesh (or reproduce its shape names) if you want facial animation. `[INFERENCE]` for the exact driver — doc 37 §3.1 is about the player avatar (`SubBehaviourFaceanim` is its listed NPC face driver, with `_animator`/`_faceAnimNorm`) | doc 37 §3.1; §1.5 |
| Donor `LODGroup` keeps stale renderer refs if you destroy renderers | Unity logs/updates against missing renderers | LODGroup measured refs |

If you want the vanilla mechanism instead of assigning `bones` yourself, add
`SkinnedBoneRebind` and let its `Awake()` do the work. The *native* `Awake()`/`RebindTool()` methods are
private, but the interop wrappers are public, so a mod **can** call `rebind.RebindTool()` after assigning
the fields (`[UNVERIFIED]` whether it is idempotent). The safest recipe is still to keep the GameObject
inactive until the fields are set, so `Awake()` runs once with your arrays. See §7.2.

### 2.3 Route B — skeleton replacement

Use this only when your model's hierarchy cannot be rebound to the donor bodies (different topology, extra
limbs, radically different proportions). Every one of these references must be repointed, or the NPC will
spawn but behave wrong:

| Reference | Where | Failure if missed |
|---|---|---|
| `PuppetMaster.targetRoot` + 17 `Muscle.target` | `Physics`, `Muscle[]` | Ragdoll explodes/slides; no pose mapping |
| `Muscle.marrowJoint` / `marrowBody` | `Muscle[]` | Entity culling/pooling cannot track bodies [INFERENCE] |
| `PuppetMaster.marrowEntity`, `_poolee` | `Physics` | Pool/entity bookkeeping breaks on despawn |
| `AIBrain.behaviour.puppetMaster` | AiRig behaviour | Behaviour drives the wrong puppet |
| `AgentLinkControl` RB/joint arrays (`headRB`, `leftHandRB`, … , `allRBs`, `*Joint`) | root | Climb/zip/proxy physics wrong |
| IK solvers (`fixTransforms`/`animator`/`solver`), `SubBehaviourIk.lfHandTarget`/`rtHandTarget` | target rig | Hands/feet snap to donor positions |
| `BehaviourPowerLegs.faceAnim.mouthTran`, `.eyeTran` | behaviour | Mouth/eye audio and gaze at the wrong point |
| `SubBehaviourHandPose.leftHandRefs`/`rightHandRefs`, `Grip`/`InteractableHost` | physics bodies | Grabbing and hand poses break |
| `VisualDamageController.Renderers[]` | root | Damage visuals/hit feedback on invisible renderers |
| `SkinnedBoneRebind.bones` per LOD | renderers | Visuals follow nothing |
| Humanoid `Avatar` (if your rig is humanoid) | Animator | Foot IK/retarget garbage |

Two additional traps specific to this route:

- The donor controller's humanoid clips are retargeted by Unity through the Avatar; a non-humanoid
  replacement rig makes every body clip invalid.
- `AgentLinkControl` stores raw `Rigidbody`/`ConfigurableJoint` references (54 typetree entries, 50 of them beyond the four base fields, measured).
  Replacing bodies without updating them leaves dangling references to the old ragdoll
  `[INFERENCE]` (bodies are destroyed → null refs at the first climb/zip).

## 3. Animator, avatar and clips

### 3.1 What the donor supplies

- One humanoid `Avatar` (24 mapped bones, §1.4) and one controller on `brettEnemy@neutral`. The
  controller is what drives idle/roam/agro poses, punches, jumps and the face-bone channels.
- `BehaviourBase`-family behaviours expect `Animator` parameters/state names and animation events. The
  vanilla controller is game content: an external reference in `nullbody` (`m_FileID 73`) and
  `nullbodyagent` (`m_FileID 6`), in-bundle in `ford` (`m_FileID 0`). Measured.
- `cullAnimators = true` on `PuppetMaster` and `cullableAnimators = []` (measured): vanilla relies on
  the puppet's own animator culling rather than an explicit list.

### 3.2 What a code-mod clone may and may not do

| Thing | Runtime clone | Why |
|---|---|---|
| Keep the donor Animator + controller, untouched | allowed | you never copy the asset; the game loads it |
| Read `Animator.runtimeAnimatorController` | allowed | `[INFERENCE]`: a read of a game object reference |
| Re-serialize / ship the donor controller in your own bundle | **not allowed** | redistribution of game content; see [39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md) §legal |
| Assign **your own** controller to the donor rig | allowed, risky | your controller must implement the states/parameters/events the behaviour expects; the public schema does not exist (doc 18 §Open questions) |
| Add your own clips via `AnimatorOverrideController` on top of the donor controller | allowed, usually the least invasive | preserves the state machine, swaps clips; does **not** help if your mesh lacks the donor bone names `[INFERENCE]` |
| Replace clips on the embedded face banks | partly allowed | public `SetEventLines` only; other banks are private `[SerializeField]` (§4.3) |

### 3.3 Swapping the controller at runtime

Two practical shapes, both `[UNVERIFIED]` for behaviour compatibility:

1. **Override clips, keep the graph.** Build an `AnimatorOverrideController` whose
   `runtimeAnimatorController` is the donor controller and whose clip pairs map donor clips → your clips.
   The state machine, parameters and events stay identical, so `BehaviourPowerLegs`/`BehaviourHead`
   continue to work. This is the only swap that does not risk missing animation events.
2. **Full replacement.** Assign `animator.runtimeAnimatorController = myController`. There is no public
   schema for the states/parameters/events the behaviour needs (doc 18 §Open questions), so this is
   trial-and-error and will usually break combat/gaze.

Because the visible mesh is skinned to the ragdoll (§1.3), a controller swap only affects **body pose
targets**, never the skin directly. If your mesh is driven by bones with donor names it will follow; if
not, it will not.

## 4. Jaw, eyes and face

### 4.1 Jaw is a physical body, and the face system's mouth point

- `Jaw_M` is a real body in `Physics` (own `Rigidbody`/joint/`Muscle`) and the 17th muscle; its target is
  `Head_JawSHJnt` (§1.2).
- `SubBehaviourFaceanim.mouthTran` points at that physical `Head_M/Jaw_M` on `Null Body` (full path
  measured), and is non-null on `Ford` and `Null Body Agent` (measured). So the "mouth" is a ragdoll body,
  not a mesh bone. A custom
  model's jaw bone must therefore either (a) be rebound to `Jaw_M`, or (b) have `mouthTran` repointed.
- `eyeTran` on the AI behaviour points at `Physics/…/Head_M/EyeTran` (measured), i.e. a point on the head
  body, not an eye bone.

### 4.2 Eyes and head look

- `RealisticEyeMovements.EyeAndHeadAnimator` is attached to the **target rig** object
  `brettEnemy@neutral` (18 serialized fields; 22 typetree entries incl. the four MonoBehaviour base keys
  — measured). For a reskin the fields that matter are `headBoneNonMecanimXform`, `controlData`,
  `areUpdatedControlledExternally` and `limitHeadAngle`; the full field list and the eyelid/blink fields
  are [37-avatar-animation-and-face-tracking.md](37-avatar-animation-and-face-tracking.md) §2.
- It is driven by a look-target component on the same rig (13 serialized fields; 17 typetree entries,
  measured) whose fields include `pointsOfInterest`, `lookAtPlayerRatio`, `noticePlayerDistance`,
  `personalSpaceDistance` and `keepTargetEvenWhenLost`
  [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/RealisticEyeMovements/LookTargetController.cs:17-49].
- **Consequence for a reskin:** the eyes that get animated are the donor rig's `l_Eye_01SHJnt` /
  `r_Eye_01SHJnt`, which are invisible. Your model's eye bones are children of your head, which follows
  whatever bone you rebound to `Head_M`. If your head bone is `Head_M`'s child, your eyes will inherit
  head motion but nothing rotates them. Options:
  1. Parent your eye bones into your head bone and add your own small look driver reading the same
     player target `[INFERENCE]`.
  2. Rebind your head mesh bone to a donor bone that the eye animator rotates (it rotates eyes, not the
     head body) — not sufficient on its own for eye motion.
  3. Attach `EyeAndHeadAnimator` to your rig and configure eye transforms — it is present in the game
     assembly and in the Extended facsimiles
     [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/RealisticEyeMovements/EyeAndHeadAnimator.cs:1-15],
     but the serialized configuration it needs (`controlData`, eye transforms) is donor-specific
     `[UNVERIFIED]`.

### 4.3 Face-event banks and `NPCFaceAudio`

`SubBehaviourFaceanim` is a `[Serializable]` class embedded in the AI behaviour
(`BehaviourPowerLegs.faceAnim`, also declared on `BehaviourHead`
[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/BehaviourPowerLegs.cs:182]
[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/BehaviourHead.cs:47]). Its
serialized shape — identical to the shipped assets — is `faceAnimEnabled` (`bool`), `mouthTran`
(`Transform`), and nine `FaceEvent[]` banks: `greetings`, `agros`, `unAgros`, `deaths`, `painSmalls`,
`painBigs`, `attack1s`, `efforts`, `eventLines`
[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourFaceanim.cs:30-59].
Each `FaceEvent` is `{ AudioClip clip; TriggerIndex triggerIndex; int animIndex; }` with
`TriggerIndex { Greeting=0, UnAgro=1, PainSmall=2, PainBig=3, Death=4, EventLine=5 }`
[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourFaceanim.cs:11-28].

Measured bank contents (Null Body / Ford / Null Body Agent are identical):

| Bank | Count | Meaning |
|---|---:|---|
| `greetings` | 9 | greeting lines (indexed by `TriggerGreeting(int)`) |
| `agros` | 0 | aggro barks |
| `unAgros` | 3 | de-aggro lines |
| `deaths` | 3 | death lines |
| `painSmalls` | 7 | light damage |
| `painBigs` | 6 | heavy damage |
| `attack1s` | 3 | attack vocalisations |
| `efforts` | 0 | effort grunts |
| `eventLines` | 0 | free-form lines, settable at runtime via `SetEventLines` |

`faceAnimEnabled`: `false` on `Null Body` and `Null Body Agent`, **`true` on `Ford`** (measured). So the
Null Body "greeting" bank is authored but inert; a clone that flips `faceAnimEnabled` to `true` on a
Null-Body donor gets speech without any new assets `[INFERENCE]` (the flag gates `UpdateFaceAnim`).

Public API on the class (all bodies of the methods are hollow in the facsimile, so behaviour is
`[INFERENCE]`): `Greeting(int i = -1)`, `Agro(int i = -1)`, `UnAgro(int i = -1)`, `JumpCharge()`,
`Jump(float jumpCharge)`, `Pain(float magnitude)`, `Death(int i = -1)`, `Attack1(int i = -1, float odds = 1f)`,
`EventLine(int i = -1)`, `EventLine(FaceEvent faceEvent, float volume = 1f)`,
`SetEventLines(FaceEvent[] fEvents)`, `SetCooldown(float time)`, `Reset()`, `UpdateFaceAnim()`
[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourFaceanim.cs:96-154].

`NPCFaceAudio` is the *spawn-time* front door for greeting/gesture: `SpawnDecorator` with
`AIBrain aiBrain`, `BehaviourPowerLegs powerLegBehaviour`, `OnSpawn(GameObject)`,
`TriggerGreeting(int greet = -1)`, `TriggerGesture(int gest)`
[game: Assembly-CSharp.dll → NPCFaceAudio]. It is not on the NPC prefab (measured: no such component
in any of the three bundles), so it is a decorator a content author or a mod attaches through the spawn
path — see [20-custom-runtime-components.md](20-custom-runtime-components.md) and
[39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md).

**Replacement reality check.** `faceAnimEnabled` and `mouthTran` are public; the nine banks are
`private [SerializeField]`, so an interop mod cannot assign them as ordinary fields. Only `eventLines` has
a public setter (`SetEventLines`). Replacing `greetings`/`painSmalls`/… requires an `Il2CppFieldInfo`
lookup on the instance or a Harmony patch on the bank selection `[UNVERIFIED]`.

## 5. Materials and LODs

### 5.1 Vanilla numbers

One `LODGroup`, on the target rig at `brettEnemy@neutral/…/Spine_02SHJnt` — the group lives on the
**animated** hierarchy even when the meshes do not (§1.5). `Null Body` (measured):

| LOD | `screenRelativeHeight` | `fadeTransitionWidth` | Renderers |
|---:|---:|---:|---:|
| 0 | 0.30 | 0 | 1 (`LOD0`) |
| 1 | 0.03 | 0 | 1 (`LOD1`) |
| 2 | 0.003 | 0 | 1 (`LOD2`) |
| 3 | 0.0003 | 0 | 1 (`LOD3`) |

`m_LocalReferencePoint ≈ (0.00003, 0.8586, 0.0221)`, `m_Size 1.7775`, `m_FadeMode 0`
(`LODFadeMode.None` — hard switches; every `fadeTransitionWidth` is 0; the percentage is
`screenRelativeHeight`),
`m_AnimateCrossFading false`, `m_LastLODIsBillboard false`. All four LODs share one material.

`Ford` (measured) is the multi-part case: thresholds `0.60 / 0.40 / 0.15 / 0.00526`, and **six** renderers
per LOD (body, face, hairCap, hairCards, l_hand, r_hand). A reskin must handle every renderer in the entry
it keeps, or hide the ones it does not want.

### 5.2 Replacing at runtime

- If you keep the donor `LODGroup`, you must `SetLODs(...)` with your renderers; otherwise the group
  keeps pointing at renderers you replaced or destroyed, and it will cull the wrong thing.
- If you add renderers without registering them, nothing culls them — they draw at full LOD always.
- The LODGroup lives on the **target rig**, not on the render object, so reparenting your mesh does not
  move it. Either move the group or build your own.
- Screen-relative thresholds are fractions of screen height: 0.30 ≈ the character fills 30 % of the
  viewport. For a much smaller/larger character, rescale (§5.1 `m_Size`) or the LOD pops.
- Physics/collision do **not** depend on the renderers (bodies carry their own colliders), so a
  LOD/material mistake is cosmetic — a mesh/bone mistake is not.

### 5.3 Materials

- Donor material is a single external reference on `Null Body` (multi-part on `Ford`, §1.5); you cannot
  ship it. Your own materials must be URP/Lit
  compatible with the game's pipeline (see [24-shaders-materials-urp.md](24-shaders-materials-urp.md)).
- `VisualDamageController.Renderers[]` on the root is what the damage system flashes; measured serialized fields are
  `Renderers`, `meshScaleFactor`, `hitScaleFactor` only. NPC hit points live in the behaviour's inline
  `SubBehaviourHealth`, not a root `Health`. If you swap renderers, update `Renderers[]` or damage feedback
  targets the old (possibly destroyed) renderers.

## 6. Audio map

### 6.1 Measured inventory

The entire `nullbody` prefab contains **one** `AudioSource`:

| Field | Value |
|---|---|
| Path | `NullBody/AiRig/BehaviourPowerLegs/ImpactSrc` |
| `OutputAudioMixerGroup` | null |
| `m_audioClip` | null |
| `m_PlayOnAwake` | false |
| `m_Volume` / `m_Pitch` | 1.0 / 1.0 |
| `Spatialize` | **false** |
| `MinDistance` / `MaxDistance` | 1.0 / 500 |
| `rolloffMode` | 0 (Logarithmic) |
| `Priority` | 128 |

The same single `…/AiRig/BehaviourPowerLegs/ImpactSrc` source is the only `AudioSource` on `ford` and
`nullbodyagent` too (measured). It is referenced by `SubBehaviourSfx.impactSource` (§6.2). There is **no**
mouth `AudioSource`, no voice
`AudioSource`, and no footstep `AudioSource` in the prefab: those are created/owned by the behaviours at
runtime (`SubBehaviourSfx._mouthSource`/`_loopSource` and `SubBehaviourFaceanim._mouthSource` are plain
private fields, absent from the serialized typetree
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourSfx.cs:48-55]
[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourFaceanim.cs:61-63]).

Other audio-bearing components on the prefab (all measured):

| Component | Serialized fields | Role |
|---|---|---|
| `SubBehaviourSfx sfx` (embedded in the AI behaviour) | 16 clip banks + 3 loop clips + `pitchMultiplier` + `impactSource` | all NPC voice/impact audio |
| `SubBehaviourFaceanim faceAnim` (embedded) | `faceAnimEnabled`, `mouthTran`, 9 `FaceEvent[]` banks | face lines / lips (clip-driven) |
| `SLZ.SFX.FootstepSFX` on `AiRig/NeutralRoot/FootstepSfx` | `walkConcrete`, `runConcrete` (`AudioClip[]`), `walkOverride`, `runOverride` (`AudioVarianceData`), `volumeMult` | footstep bank + overrides |
| `NPCFaceAudio` (not on the prefab) | `aiBrain`, `powerLegBehaviour` | greeting/gesture trigger |

The `FootstepSFX` facsimile also declares `outputMixer` and a private `source`
[src: ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/SLZ/SFX/FootstepSFX.cs:9-21], but the
shipped `Null Body` component does **not** serialize an `outputMixer` — so the group is applied by the
runtime implementation, not by the prefab `[INFERENCE]`.

### 6.2 `SubBehaviourSfx` — exact clip fields and API

`[Serializable]`, namespace `SLZ.Marrow.PuppetMasta`, embedded in the behaviour
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourSfx.cs:7-53]:

| Group | Fields |
|---|---|
| `AudioClip[]` banks (16) | `agro`, `unAgro`, `painSmall`, `painBig`, `death`, `jumpCharge`, `jump`, `smallEffort`, `mediumEffort`, `largeEffort`, `attack1`, `attackLand1`, `attack2`, `impactHead`, `impactSpine`, `impactLimb` |
| `AudioClip` loops (3) | `dotLoop1`, `agroMovementLoop`, `movementLoop` |
| scalars | `private float pitchMultiplier` (`[SerializeField]`), `public AudioSource impactSource` |
| runtime-only (not serialized) | `_mouthSource`, `_loopSource`, `_impactCooldownTime`, `_lastImpactImpulse`, `_mapMovement`, `_mapDotLoop` |

Measured bank contents (`Null Body` / `Null Body Agent`; `Ford` in parentheses):

| Bank | count | | Bank | count |
|---|---:|---|---|---:|
| `agro` | 3 (0) | | `attack1` | 3 (0) |
| `unAgro` | 1 (0) | | `attackLand1` | 4 (4) |
| `painSmall` | 1 (0) | | `attack2` | 0 |
| `painBig` | 1 (0) | | `impactHead` | 4 (4) |
| `death` | 1 (0) | | `impactSpine` | 3 (3) |
| `jumpCharge` | 3 (0) | | `impactLimb` | 3 (3) |
| `jump` | 3 (0) | | `small/medium/largeEffort` | 0 |

`pitchMultiplier = 1.0` on all three donors; loops all null. Ford has **no** voice banks — his lines are
face clips (§4.3), which is a useful reminder that "NPC voice" is split across two systems.

Engine-called methods (bodies hollow in the facsimile → behaviour `[INFERENCE]`): `Agro()`, `UnAgro()`,
`JumpCharge()`, `Jump(float jumpCharge)`, `Pain(float magnitude)`, `Death()`, `SmallEffort()`,
`Attack1()`, `Attack2()`, `AttackLand1()`, `BlockImpactsFor(float time)`,
`Impact(MuscleCollision m, float impulse)`, `AttenuateAgroLoop(float, float)`,
`AttenuateMovementLoop(float, float)`, `AttenuateDot1Loop(float, float, float)`, `StopLoopSource()`,
`Initiate(BehaviourBase)`, `Respawn()`
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourSfx.cs:65-135].

### 6.3 Routing: what plays where

- **Voice/mouth** — **both** `SubBehaviourSfx` and `SubBehaviourFaceanim` declare a private
  `_mouthSource` (facsimile `SubBehaviourSfx.cs:51`, `SubBehaviourFaceanim.cs:61`); `SubBehaviourSfx`
  additionally has a private `_loopSource`. Neither is serialized, so which source plays barks vs face
  lines is not visible in metadata (`[UNVERIFIED]`), and doc 37 §3.1 attributes `_mouthSource` to the
  faceanim class. Practically, do not assume a single voice source: retarget `mouthTran`/`faceAnimEnabled`,
  replace both banks, and test. You also cannot author their mixer group or 3D settings on the prefab; the
  behaviour sets them. The `npcVocals` static group on `Audio3dManager` is the documented destination for
  NPC vocals ([32-audio-and-vfx.md](32-audio-and-vfx.md) §2.1, §6.2) — assigning it is the game's job, not
  the prefab's `[INFERENCE]`.
- **Impacts** — `SubBehaviourSfx.Impact(MuscleCollision, float)` plays through `impactSource`, which is a
  real scene `AudioSource` at `AiRig/BehaviourPowerLegs/ImpactSrc`. Measured settings: **spatialize off**,
  min 1 m, max 500 m, logarithmic rolloff, no mixer group override. Because it is serialized, a mod can
  retune it (`outputAudioMixerGroup`, `minDistance`, `spatialBlend`) per instance.
- **Footsteps** — `FootstepSFX` on `AiRig/NeutralRoot/FootstepSfx` with concrete bank + `AudioVarianceData`
  overrides. Its private `source` is created at runtime.
- **Ambience/music/zone** — not on NPCs; see [32-audio-and-vfx.md](32-audio-and-vfx.md) §4.

### 6.4 Runtime clip replacement

The `SubBehaviourSfx` banks are **public fields on a serializable class instance**, so replacement is a
plain assignment (no reflection) as long as the instance is reachable. That instance is per-behaviour,
i.e. per spawned prefab instance — pooled NPCs therefore keep your clips after the first assignment and
you should re-apply on spawn to be safe.

Order of preference:

1. **Swap banks on the spawned instance** — cheapest, no asset work, keeps every trigger/animation path.
2. **Fix up the mouth source placement** if your model's mouth is elsewhere: repoint
   `faceAnim.mouthTran` (public) and/or the behaviour's `eyeTran` (public where declared).
3. **Adjust `pitchMultiplier`** (private `[SerializeField]`) for body-size variety — needs field lookup.
4. **Replace face banks** (`greetings`, `painSmalls`, …) — private `[SerializeField]`; needs field lookup
   or Harmony. `SetEventLines` is the only public bank setter.
5. **Replace the whole `sfx`/`faceAnim` instance** — legal at the interop level (assign the field), and it
   removes any dependency on donor clip references, but you must fill every bank you rely on.

Clip-bearing `AudioClip` objects you assign must be real clips loaded into the game (AssetBundle /
embedded resource), not `null` — a null entry in a bank is what makes some barks silent. Asset delivery
is [39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md) §asset loading.

### 6.5 Voice, barks, greeting, gesture — the timeline

A clone's spoken behaviour is three cooperating behaviours (which of the two `_mouthSource` fields
actually plays voice is `[UNVERIFIED]`, §6.3):

| Behaviour | Trigger source (inferred) | Your control |
|---|---|---|
| `SubBehaviourSfx` | AI state changes (agro/unagro/jump/pain/death/throw) from the behaviour | replace clip banks, `pitchMultiplier` |
| `SubBehaviourFaceanim` | same state changes plus explicit `Greeting`/`EventLine`, gated by `faceAnimEnabled` | flip `faceAnimEnabled`, replace banks, `SetEventLines` |
| `NPCFaceAudio` | `OnSpawn` + external calls `TriggerGreeting(int)` / `TriggerGesture(int)` | where the "hello" line comes from; index into `greetings` |

`TriggerGreeting(int greet = -1)` and `TriggerGesture(int gest)` take an index with a default sentinel,
which is the same `-1 = pick random` convention the faceanim API uses
[game: Assembly-CSharp.dll → NPCFaceAudio]
[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourFaceanim.cs:112-118].
That `-1` means random is `[INFERENCE]`: the cited ranges prove the default value, not the pick logic.
If your model must "talk on spawn", the safe shape is: assign your `greetings` content, ensure
`faceAnimEnabled` is true, then call `Greeting()`/`TriggerGreeting()` yourself from a spawn hook rather
than relying on the decorator existing.

## 7. Compile-shaped code

All snippets are **compile-shaped, not compiled**: they are written against the interop type names and
serialized field names documented above, and they have not been built or run. Member access to
`private [SerializeField]` fields is deliberately avoided or flagged. Each block repeats the `using`
directives it needs, so any block can be pasted on its own.

### 7.1 Visual-only rebind on a spawned NPC

```csharp
// COMPILE-SHAPED — PCVR, MelonLoader + Il2CppInterop. Not compiled, not run.
using System.Collections.Generic;
using Il2CppInterop.Runtime.InteropTypes.Arrays;
using MelonLoader;
using UnityEngine;
using Il2CppSLZ.Marrow.AI;            // AIBrain
using Il2CppSLZ.Marrow.PuppetMasta;   // PuppetMaster

// name -> donor physics transform, built once per donor kind
static Dictionary<string, Transform> CollectBodies(GameObject npc)
{
    var map = new Dictionary<string, Transform>();
    var physics = npc.transform.Find("Physics");        // measured vanilla path
    if (physics == null) return map;
    foreach (var t in physics.GetComponentsInChildren<Transform>(true))
        map[t.name] = t;                                 // Root_M, Spine_M, skn_spine1, ...
    return map;
}

// our mesh bone names are OUR choice; map them to donor bodies
static void Rebind(GameObject npc, SkinnedMeshRenderer smr, string[] bodyNames, Transform rootBone)
{
    var bodies = CollectBodies(npc);
    var bones = new Transform[bodyNames.Length];
    for (int i = 0; i < bodyNames.Length; i++)
    {
        if (!bodies.TryGetValue(bodyNames[i], out var b))
        {
            MelonLogger.Warning($"rebind: missing donor body '{bodyNames[i]}'");
            return;                                     // never assign a partial array
        }
        bones[i] = b;
    }
    smr.bones = new Il2CppReferenceArray<Transform>(bones);
    smr.rootBone = rootBone;   // Null Body: target-rig .../MAINSHJnt; Ford: a physics body (Root_M)
    // mesh must be pre-skinned against this exact bone order
}
```

### 7.2 Using the vanilla `SkinnedBoneRebind` component

```csharp
// COMPILE-SHAPED — same caveats. The native Awake() is private; set the fields before it runs.
using UnityEngine;
using Il2CppSLZ.Marrow.PuppetMasta;   // SkinnedBoneRebind lives in SLZ.Marrow.dll

static void AddVanillaRebind(GameObject host, SkinnedMeshRenderer smr, Transform[] bodies)
{
    bool wasActive = host.activeSelf;
    host.SetActive(false);                                 // defer Awake()
    var rebind = host.AddComponent<SkinnedBoneRebind>();
    rebind.skinnedMeshRenderer = smr;
    rebind.bones = new Il2CppReferenceArray<Transform>(bodies);
    rebind.rebindBone = new Il2CppStructArray<bool>(bodies.Length);   // mirror Null Body: all false
    // Ford's face renderer ships rebindBone[75]/[76] = true (eye bones), so do not assume it is ignored
    host.SetActive(wasActive);                             // Awake() -> RebindTool()
}
```

`rebindBone`/`meshToRead`/`meshToWrite` semantics are inside opaque IL2CPP bodies — mirror the vanilla
values (all `false`, null meshes) and verify visually `[UNVERIFIED]`. `RebindTool()` is callable through
the public interop wrapper if you need a manual re-run after assigning fields (`[UNVERIFIED]` whether it
is idempotent).

### 7.3 Voice bank replacement

```csharp
// COMPILE-SHAPED. sfx is a serialized *instance* on the AI behaviour; banks are public fields.
using UnityEngine;
using Il2CppInterop.Runtime.InteropTypes.Arrays;
using Il2CppSLZ.Marrow.AI;
using Il2CppSLZ.Marrow.PuppetMasta;      // SubBehaviourSfx
using Il2CppPuppetMasta;                 // BehaviourPowerLegs (Assembly-CSharp)

static void ReplaceVoice(GameObject npc, AudioClip[] agro, AudioClip[] painSmall, AudioClip[] death)
{
    var brain = npc.GetComponentInChildren<AIBrain>();
    var legs  = brain != null ? brain.behaviour.TryCast<BehaviourPowerLegs>() : null;
    if (legs == null) return;

    var sfx = legs.sfx;                                  // serialized SubBehaviourSfx instance
    if (agro      != null) sfx.agro      = new Il2CppReferenceArray<AudioClip>(agro);
    if (painSmall != null) sfx.painSmall = new Il2CppReferenceArray<AudioClip>(painSmall);
    if (death     != null) sfx.death     = new Il2CppReferenceArray<AudioClip>(death);
    // sfx.pitchMultiplier is private [SerializeField] -> Il2CppFieldInfo lookup, not a field assignment
}
```

Re-apply on every spawn for pooled NPCs. If the behaviour type does not expose `sfx` publicly in the
build you target, resolve it with `Il2CppFieldInfo` on the concrete behaviour type `[UNVERIFIED]`.

### 7.4 Eye/mouth retarget and greeting

```csharp
// COMPILE-SHAPED. eyeTran / faceAnim.all fields shown are public in the facsimile.
using UnityEngine;
using Il2CppPuppetMasta;            // BehaviourPowerLegs (Assembly-CSharp)
using Il2CppSLZ.Bonelab;            // NPCFaceAudio

static void RetargetFace(BehaviourPowerLegs legs, Transform eyePoint, Transform mouthPoint)
{
    if (eyePoint   != null) legs.eyeTran = eyePoint;      // vanilla: Physics/.../Head_M/EyeTran
    if (mouthPoint != null) legs.faceAnim.mouthTran = mouthPoint;   // vanilla: Head_M/Jaw_M
    legs.faceAnim.faceAnimEnabled = true;                 // Null Body ships false
}

static void SayHello(NPCFaceAudio decorator, int greetIndex = -1)
{
    decorator.TriggerGreeting(greetIndex);                // -1 = sentinel, behaviour picks
}
```

Declared-on-which-class caveat: the shipped behaviour object at `AiRig/BehaviourPowerLegs` serializes
`sfx`, `faceAnim`, `eyeTran`, `locoState` **together** (114 serialized fields; 118 typetree entries
including the four MonoBehaviour base keys — measured), while the Extended
facsimiles split those names between `PuppetMasta.BehaviourPowerLegs` (`faceAnim`,
`BehaviourPowerLegs.cs:182`) and `PuppetMasta.BehaviourHead` (`sfx` `:45`, `faceAnim` `:47`, `locoState` `:83`, `eyeTran` `:93`). Trust the shipped typetree over the facsimile when the compiler disagrees.

## 8. Failure table

| Symptom after a reskin | Cause | Fix |
|---|---|---|
| Mesh is inside-out / collapsed to a point | Bone array not aligned with the mesh's bindposes | Rebuild `bones` in the mesh's own order; set `rootBone` to one ancestor above every bone |
| Mesh stays in T-pose while the ragdoll moves | Renderer not rebound at all (donor component destroyed with the old objects) | Assign `bones`/`rootBone` yourself or add `SkinnedBoneRebind` per §7.2 |
| Character stretches when the ragdoll settles | Bind pose ≠ physics rest pose, or `rootBone` above the puppet | Align the model to the vanilla rest pose; root the skin at the puppet's common ancestor (Ford's variant roots at physics bodies) |
| Eyes never move | Donor eye bones are on the invisible rig | Drive your own eye bones / attach `EyeAndHeadAnimator` |
| Jaw clips through the face | `faceAnim.mouthTran` still points at the donor `Jaw_M` which no longer matches your jaw | Repoint `mouthTran`, or skin your jaw bone to `Jaw_M` |
| Voice silent after swapping clips | `sfx` banks replaced on the prefab, not on the spawned instance; or null entries in the bank | Assign on the instance, fill every bank you rely on |
| Bank swap has no effect on barks | You edited the wrong instance (pooled prefab re-despawned) | Re-apply in the spawn hook; `SpawnDecorator.OnSpawn` is the vanilla counterpart |
| Face lines never play | `faceAnimEnabled` false (Null Body / Null Body Agent default) | Set it true, or call `Greeting`/`EventLine` explicitly |
| Greeting still silent with `faceAnimEnabled` true | `greetings` bank empty in your replacement, or `NPCFaceAudio` absent | Provide clips; call `faceAnim.Greeting(i)` directly |
| LODs pop or vanish | `LODGroup` still references the destroyed donor renderers | `SetLODs` with your renderers, or disable the donor group |
| Character invisible but present | Renderers parented outside the active hierarchy, or `VisualDamageController.Renderers[]`/culling disagree | Keep render objects under the NPC root; update `VisualDamageController.Renderers[]` |
| Whole ragdoll explodes after retarget | `Muscle.target` set to a bone that is a child of the muscle body (feedback loop) | Targets must live on the animation rig, never under `Physics` |
| Ragdoll frozen in air | `targetRoot`/muscle targets destroyed → no target pose | Keep the target rig alive; verify `PuppetMaster.targetRoot` is non-null |
| Hands snap to empty space | IK targets (`SubBehaviourIk.lfHandTarget`/`rtHandTarget`) still reference donor bones | Repoint or disable arm IK |
| Climb/zip throws null refs | `AgentLinkControl` RB/joint arrays reference replaced bodies | Update the arrays or keep the donor bodies |
| Physics works, no sound at all | You replaced the behaviour and lost `impactSource` | Assign `sfx.impactSource` to a live `AudioSource` (vanilla: `…/ImpactSrc`) |
| Impacts audible from the wrong place | `impactSource` left on the donor rig point | Move the `ImpactSrc` object under your head/chest body |

## Verification notes

- Measured with UnityPy 1.25.4 on `nullbody.bundle`, `ford.bundle`, `nullbodyagent.bundle` from
  `<BONELAB_INSTALL>\BONELAB_Steam_Windows64_Data\StreamingAssets\aa\StandaloneWindows64\bonelabcontent_spawnables_assets_spawnable\`:
  object type counts, full Transform trees, `Animator`/`Avatar`/`LODGroup`/`SkinnedMeshRenderer`/`AudioSource`
  typetrees, MonoBehaviour typetrees (149 on Null Body), `PuppetMaster.muscles[17]` targets resolved to
  bone paths, `SkinnedBoneRebind` fields per LOD, `SubBehaviourSfx`/`SubBehaviourFaceanim` serialized
  contents on all three donors.
- Type surfaces read from `Il2CppSLZ.Marrow.dll` (`SkinnedBoneRebind` fields and its private
  `Awake`/`RebindTool`), `Assembly-CSharp.dll` (`NPCFaceAudio`, `BehaviourHead`, `BehaviourPowerLegs`,
  `EyeAndHeadAnimator`), and the Extended facsimiles under
  `ext/MarrowSDKExt/.../PuppetMasta/SubBehaviourSfx.cs`,
  `ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourFaceanim.cs`,
  `.../BehaviourHead.cs`, `.../BehaviourPowerLegs.cs`,
  `ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/SLZ/SFX/FootstepSFX.cs`.
- Every `[src:]` line was resolved by `_research/validate_citations.py`.
- No Unity Editor run, no BONELAB spawn, no audio playback test. Behavioural claims are `[INFERENCE]`;
  anything depending on a private method body is `[UNVERIFIED]`.

## Open questions

- `rebindBone` is set on Ford's eye bones only; what `RebindTool()` does differently for a `true`
  entry (orientation? bind-pose override?) — and what `meshToRead`/`meshToWrite` do — is still opaque.
  It is not an editor-time-only option: shipped content uses it.
- Does `Awake()` run before or after `PuppetMaster` binds muscles? Determines whether a mod-added rebind
  sees final body transforms.
- Which mixer group does the runtime assign to `_mouthSource`? Not serialized, not visible in metadata.
- Is `BehaviourPowerLegs` in this build the class that declares `sfx`/`eyeTran`, or does the shipped
  behaviour derive from a head behaviour? The 114-field typetree does not match either facsimile exactly.
- Does `AnimatorOverrideController` over the donor controller actually preserve behaviour animation
  events? Needs an in-game test.
- Does a swapped mesh need `m_UpdateWhenOffscreen = false` and `cullingMode` matching the donor to avoid
  disappearing at the screen edge? Donor uses `false`; untested for custom meshes.

## Cross-links

- Donor catalog, clone sequence, asset delivery, spawn/registration, pooling, legal: [39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md)
- Vanilla hierarchy, three authoring routes, field tables: [18-npc-creation.md](18-npc-creation.md)
- NPC field tables in Extended authoring: [05b-extended-weapon-authoring.md](05b-extended-weapon-authoring.md) §6
- Injecting components / pallet binding of injected types: [20-custom-runtime-components.md](20-custom-runtime-components.md)
- Audio graph, mixer groups, `Audio3dManager`, VFX: [32-audio-and-vfx.md](32-audio-and-vfx.md)
- Avatar face/eye/jaw surface, visemes, `EyeAndHeadAnimator`: [37-avatar-animation-and-face-tracking.md](37-avatar-animation-and-face-tracking.md)
- Spawn recipes (`HelperMethods.SpawnCrate`, `AssetSpawner.Spawn`): [14-code-mod-recipes.md](14-code-mod-recipes.md)
- Materials/URP constraints: [24-shaders-materials-urp.md](24-shaders-materials-urp.md)
