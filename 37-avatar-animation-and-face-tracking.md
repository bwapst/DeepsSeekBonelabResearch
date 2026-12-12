---
title: Avatar Animation, Eye/Head Animation, and Face Tracking
applies_to: BONELAB 1.744.58126 / Marrow SDK 1.2.0–1.2.1 (identical avatar code) / Extended 1.2.1 / LabFusion 1.14.3
confidence: high for type/member surfaces and the reference graph (decompiled metadata + SDK source); medium for runtime behavior (IL2CPP method bodies are not present in the interop assemblies); low for headset eye/face-tracking hardware (not tested)
last_verified: 2026-12-12
---

# Avatar Animation, Eye/Head Animation, and Face Tracking

This doc owns the **face** of an avatar: eye bones, jaw bone, the runtime measurement fields that the
rig builds from them, the game's `RealisticEyeMovements` eye/head animator, blendshape/viseme reality,
and what LabFusion does to a remote avatar's jaw. Body proportions, import, selection and budgets live
elsewhere — see the links in each section. Nothing here was run in Unity or BONELAB; every behavioral
claim is either source-visible or explicitly marked.

## TL;DR

- The authoring `SLZ.VRMK.Avatar` has **no** `leftEye`/`rightEye`/`jaw`/`head` Transform fields. Eyes and
  jaw come from the Animator's humanoid mapping; `eyeCenterOverride` is the escape hatch for models
  without eye bones. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:22-23] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:41]
- The **runtime** `Avatar` is much richer than the SDK component: nested `ArtTransforms` (with
  `head`/`jaw`/`leftEye`/`rightEye`), `ArtOffsets` (with `jawOffset`/`eyeLfOffset`/`eyeRtOffset`/`headOffest`),
  `PoseOffsets`, and cached `_eyeLfLocal`/`_eyeRtLocal`/`_jawLocal`/`_eyeHeight`. In the SDK those same
  nested classes are declared **empty** placeholders. [local: _research/avpre/Avatar.game.cs:2541-2565,1037-1040] [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:730-780]
- `GetNeckAndJawT` is **body math**, not face animation: it returns the normalized neck and chin heights
  used as keyframe times for the torso ellipse curves. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:305-311]
- `RealisticEyeMovements.EyeAndHeadAnimator` **is** in the shipped game (`Assembly-CSharp.dll`). Across the
  whole assembly, exactly **one type outside the `RealisticEyeMovements` package** holds a reference to
  it: `PuppetMasta.BehaviourHead`, i.e. **NPC heads**, not the player avatar. It is not auto-added to
  player or custom avatars.
  [local: _research/acs-full/Il2CppPuppetMasta/BehaviourHead.cs:68,339]
- The shipped game has **no viseme/lip-sync/ARKit/Oculus face subsystem**. NPC faces are clip/Animator-
  driven face events through `PuppetMasta.SubBehaviourFaceanim` (per-emotion clips + a mouth
  `AudioSource`); reading them as baked face `AnimationClip` playback is `[INFERENCE]` — the interop has no
  `AnimationClip` reference.
  [local: _research/SubBehaviourFaceanim.cs:107-147,624-770]
- Blendshapes on a **player** avatar are inert data: nothing in the avatar path reads or writes them.
  They are still charged for memory and mesh size — see [35-avatar-performance-and-case-studies.md](35-avatar-performance-and-case-studies.md) §4.4.
- LabFusion gives **every** rep a locally-simulated jaw (`JawFlapper`, max 40°) fed from voice amplitude;
  jaw/eye state is not in the wire payload. Eyes and head look are not animated remotely.
  [local: _research/fusion/all.cs:606-624,28251-28267,32848-32857]

## 1. Runtime facial surface on `SLZ.VRMK.Avatar`

Two different `Avatar` types are in play: the authoring component compiled from
`Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs`, and the game's runtime `Il2CppSLZ.VRMK.Avatar`. Field tables for
the whole component are in [12-avatar-and-rig-authoring.md](12-avatar-and-rig-authoring.md) §1; this
section only covers what touches the face. The general SDK-vs-runtime delta is doc 12 §1.9.

### 1.1 What the authoring component actually stores

| Member | Declaration | Meaning |
|---|---|---|
| `eyeCenterOverride` | `public Transform`, tooltip "Use this to override eyeCenter in case an avatar doesn't feature eye bones" [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:22-23] | Authoring-only substitute for the eye center; the editor uses it instead of the left-eye bone in every measurement |
| `eyeOffset` | `[Range(0f,.16f)] public float = .02f` [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:30-31] | Forward push of the runtime eye point, as a fraction of eye-center height |
| `eyeHeight` | not a field on the SDK component | Derived from the eye center at validation/runtime; see §1.3 |
| `JawEllipseX` | property over `_jawEllipseX = .044f` [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:467-477,582-585] | Half-width of the head/jaw ellipse at chin height, as a fraction of `AvatarHeight` |
| `JawEllipseZ` | property over `_jawEllipseZ = .06f` [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:272-282,606-613] | Forward chin radius |
| `JawEllipseNegZ` | property over `_jawEllipseNegZ = .06f` [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:285-295,642-645] | Backward radius at chin height |
| `ArtOffsets` | `public class ArtOffsets { }` — **empty** [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:729-732] | Serialized name reserved for the runtime payload |
| `PoseOffsets` | `public class PoseOffsets { }` — **empty** [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:734-737] | Same |
| `ArtTransforms` | `public class ArtTransforms { }` — **empty** [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:777-780] | Same |

There is no eye or jaw `Transform` field to read on the authoring component. The editor resolves the
bones through `animator.GetBoneTransform(HumanBodyBones.LeftEye)` and falls back to
`eyeCenterOverride`; the same expression appears in the gizmo drawer and in the scene GUI.
[src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:542] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:41]

The three empty nested classes matter for code: a mod that reflects into `Avatar.ArtTransforms` on the
**authoring** type gets nothing, because the fields are only declared on the runtime type. Adding fields
to the SDK placeholders would not match what the game deserializes `[INFERENCE]` from the empty body and
the runtime field list.

### 1.2 The runtime component's facial fields

The game's `Avatar` declares `ArtTransforms` as a real nested class with bone references. Registration
order (and therefore the exact member set) is visible in the interop decompile:

| Runtime member | Evidence |
|---|---|
| `ArtTransforms.hips, spine, chest, upperChest, neck, head, jaw, leftEye, rightEye` | field registrations [local: _research/avpre/Avatar.game.cs:2541-2549] |
| `ArtTransforms.leftShoulder … rightToes`, plus 30 finger bones | [local: _research/avpre/Avatar.game.cs:2550-2595] |
| `ArtOffsets.scLfOffset … buttRtOffset` (51 members), including `headOffest` (sic), `jawOffset`, `eyeLfOffset`, `eyeRtOffset` | [local: _research/avpre/Avatar.game.cs:1024-1076] |
| `PoseOffsets.pelvisOffset, spineOffset, chestOffset, neckOffset, headOffest, shoulder/arm/leg/hand offsets` | [local: _research/avpre/Avatar.game.cs:1391-1403] |

`ArtTransforms` is the art-side bone cache; `ArtOffsets`/`PoseOffsets` are per-bone deltas between the
solved rig and the art rig. That reading is `[INFERENCE]` from the member names, the `Art`/`Pose` split,
and the fact that the runtime `Avatar` computes both during `PrecomputeAvatar` (the method takes a
measured `eyeHeight`) [local: _research/avpre/Avatar.game.cs:8999]. No consumer code is visible in the
interop assemblies.

### 1.3 Cached eye/jaw measurements

The runtime `Avatar` exposes read-only vectors that other systems use instead of re-reading bones:

| Member | Kind | Evidence |
|---|---|---|
| `_eyeLfLocal`, `_eyeRtLocal`, `_jawLocal` | private backing fields (`Vector3`) | [local: _research/avpre/Avatar.game.cs:8722-8724] |
| `eyeLfLocal`, `eyeRtLocal`, `jawLocal` | public getters that call into native code | [local: _research/avpre/Avatar.game.cs:7389,7403,7417] |
| `_eyeHeight`, `_eyeHeightPercent` | private floats | [local: _research/avpre/Avatar.game.cs:8710-8712] |
| `eyeHeight`, `eyeHeightPercent` | public getters | [local: _research/avpre/Avatar.game.cs:6546,6756] |
| `eyeCenterOverride` | public field (serialized) | [local: _research/avpre/Avatar.game.cs:8592] |
| `_jawEllipseX`, `_jawEllipseZ`, `_jawEllipseNegZ` | private floats, serialized | [local: _research/avpre/Avatar.game.cs:8619,8626,8634] |

Semantics: `*Local` means "in the Animator's local frame at measure time", and `eyeHeight` is the height
of the eye center above the root floor. The SDK's gizmo code performs exactly that computation for the
editor display — `(Inverse(animator.rotation) * (eyeWorld - animator.position)).y` — and every ellipse
field is divided by that height. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:41-50]
`PrecomputeAvatar(float eyeHeight)` confirms the runtime takes the height as an input rather than
re-deriving it per frame [local: _research/avpre/Avatar.game.cs:8999]. The exact native bodies of the
getters are not in the interop assembly, so any stronger statement is `[UNVERIFIED]`.

### 1.4 `GetNeckAndJawT` is torso geometry, not jaw animation

The runtime method is public: `ValueTuple<float,float> GetNeckAndJawT(Vector3 sternumOffsetPerc, float
t1HeightPerc)` [local: _research/avpre/Avatar.game.cs:9791]; the interop token still records it as
`Private` [local: _research/avpre/Avatar.game.cs:9802]. The SDK implementation is real code, so the math
is citable:

```csharp
private (float, float) GetNeckAndJawT(Vector3 sternumOffsetPerc, float t1HeightPerc)
{
    float neckT = Mathf.Lerp(0f, -1f, -sternumOffsetPerc.y / (1f - (t1HeightPerc + sternumOffsetPerc.y)));
    neckT = Mathf.Min(neckT, -.15f);
    float jawT = Mathf.Lerp(-1f, 0f, _chinY * .6f / (1f - (t1HeightPerc + sternumOffsetPerc.y)));
    jawT = Mathf.Min(jawT, neckT - .05f);
    return (neckT, jawT);
}
```

[src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:305-311]

Both values are normalized Y positions (time keys for `AnimationCurve`, negative because they are above
the sternum origin) used when building `GenerateTorsoZCurve`, `GenerateTorsoNegZCurve` and
`GenerateTorsoXCurve`; each curve gets a keyframe at `jawT` carrying `_jawEllipse*` and one at `neckT`
carrying `_neckEllipse*`. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:284-300] "Jaw" here is the
**chin landmark height**, which is why the jaw ellipse fields feed it. It never touches the jaw bone and
never runs per frame.

### 1.5 Authoring metadata vs runtime driving

| Member | Written by | Read by | Drives face? |
|---|---|---|---|
| `eyeCenterOverride`, `eyeOffset` | author, in the prefab | Editor measurements, runtime eye point | Indirectly: sets where the game thinks your eyes are |
| Humanoid `LeftEye`/`RightEye`/`Jaw` mapping | author, in the Animator | Editor, runtime `ArtTransforms` build | Yes, as the transforms that a driver would rotate |
| `JawEllipseX/Z/NegZ` | author (handles in scene view) | Torso curve generation, collision/ellipse math | No (body shape) |
| `ArtTransforms.leftEye/rightEye/jaw/head` | runtime (`PrecomputeAvatar`) | Rig solve, eye/head animators | Yes, as the target bones |
| `ArtOffsets.*Offset`, `PoseOffsets.*` | runtime | Rig solve (art↔physics mapping) | Indirectly (bone placement) |
| `eyeLfLocal`, `eyeRtLocal`, `jawLocal`, `eyeHeight` | runtime | Measurement, camera/eye point consumers | Indirectly |

## 2. `RealisticEyeMovements.EyeAndHeadAnimator`

### 2.1 Type facts

`RealisticEyeMovements.EyeAndHeadAnimator : MonoBehaviour` lives in `Assembly-CSharp.dll` under the
original namespace `RealisticEyeMovements`; the Il2CppInterop projection is
`Il2CppRealisticEyeMovements.EyeAndHeadAnimator`, registered from
`GetIl2CppClass("Assembly-CSharp.dll", "RealisticEyeMovements", "EyeAndHeadAnimator")`. The class itself
carries no `[OriginalName]`; only the nested enums do. [local: _research/eyeanim.cs:13,2479]

The same namespace also ships `EyeAndHeadAnimatorForExport`, `LookTargetController`,
`EyeRotationLimiter`, `EyelidRotationLimiter`, `ControlData`, `DestroyNotifier` and `Utils`
[local: _research/asmcsharp-classes.txt:160-167], plus the `CritDampTweenQuaternion` struct, which
`ilspycmd -l c` omits because that listing only covers classes
[local: _research/acs-full/Il2CppRealisticEyeMovements/CritDampTweenQuaternion.cs:12,99].

Enums that define its behavior space (read straight from the stub decompile):

- `LookTarget`: `None, StraightAhead, ClearingTargetPhase1, ClearingTargetPhase2, GeneralDirection,
  LookingAroundIdly, SpecificThing, Face` [local: _research/eyeanim.cs:56-66]
- `FaceLookTarget`: `EyesCenter, LeftEye, RightEye, Mouth` [local: _research/eyeanim.cs:69-75]
- `HeadControl`: `None, Mecanim, FinalIK, Transform`; `EyeDelay`: `Simultaneous, EyesFirst, HeadFirst`;
  `HeadTweenMethod`: `SmoothDamping, CriticalDamping`; `BlinkState`: `Idle, Closing, KeepingClosed,
  Opening`; `HeadSpeed`: `Slow, Fast`. [local: _research/eyeanim.cs:15-53] The projection declares all of
  them `public` (Il2CppInterop drops the original accessibility). The Extended dummy keeps the same
  four-value `HeadControl` plus a separate `EyeDelay`, but declares `HeadControl`, `HeadTweenMethod`,
  `BlinkState`, `LookTarget` and `FaceLookTarget` `private`
  [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/RealisticEyeMovements/EyeAndHeadAnimator.cs:7-35]

### 2.2 Fields that control look target, head weight, eyelids

| Field | Type / default evidence | Effect |
|---|---|---|
| `lookTarget` | serialized `LookTarget`; the interop projection exposes a public property [local: _research/eyeanim.cs:2329-2339] | Current target mode (idle sweep vs. specific thing vs. face) |
| `faceLookTarget` | `FaceLookTarget` [local: _research/eyeanim.cs:2342-2352] | Which point of a face to aim at when `lookTarget == Face` |
| `headWeight` | `float` [local: _research/eyeanim.cs:630] | Blend of head rotation versus eye-only tracking |
| `headSpeedModifier` | `float` [local: _research/eyeanim.cs:617] | Scales head turn speed |
| `limitHeadAngle` | `float` [local: _research/eyeanim.cs:1138] | Clamp before the head turns (constants `kMaxLimitedHorizontalHeadAngle = 80f`, `kMaxLimitedVerticalHeadAngle = 40f`) [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/RealisticEyeMovements/EyeAndHeadAnimator.cs:55-58] |
| `maxEyeHorizAngle`, `maxEyeHorizAngleTowardsNose` | floats [local: _research/eyeanim.cs:1086,1099] | Eyeball yaw range |
| `nervousness` | float [local: _research/eyeanim.cs:1125] | Saccade frequency/amplitude |
| `blinkSpeed`, `eyelidsFollowEyesVertically` | floats/bools [local: _research/eyeanim.cs:886,899] | Blink timing; vertical eyelid follow |
| `useUpperEyelids`, `useLowerEyelids` | bools [local: _research/eyeanim.cs:925,938] | Which lid set this rig has |
| `areUpdatedControlledExternally` | bool [local: _research/eyeanim.cs:832] | Suppresses internal `Update` driving so an external caller can tick it |
| `animator`, `ikWeight` | refs/scalars [local: _research/eyeanim.cs:1794,1781] | Animator and IK pass weight |
| `headBoneNonMecanimXform` | `Transform` [local: _research/eyeanim.cs:643] | Head bone for `HeadControl.Transform` rigs |
| eyelid blendshape config | `ControlData.EyelidPositionBlendshape { SkinnedMeshRenderer skinnedMeshRenderer; float defaultWeight; float positionWeight; int index; string name; bool isUsedInEalierConfig; }` plus `blendshapesForBlinking / ForLookingUp / ForLookingDown` arrays [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/RealisticEyeMovements/ControlData.cs:134-172] | This is where eyelid shapes are declared by **index and name** |

Eyelid shapes are therefore **data on the component's `ControlData`**, not a hardcoded shape list. The
actual `SetBlendShapeWeight` calls are not visible (IL2CPP bodies are stripped), so the write itself is
`[INFERENCE]` from the `index`/`name`/`defaultWeight`/`positionWeight` fields plus the `UpdateEyelids`
method [local: _research/eyeanim.cs:3423]. Treat "the component writes eyelid shapes" as inferred, and
"the component knows the eyelid shape indices" as source-verified.

Public methods a caller can use: `LookAtSpecificThing(Transform, float headLatency = 0.075f)`,
`LookAtSpecificThing(Vector3, float)`, `LookAtFace(Transform, float)`,
`LookAtFace(Transform leftEye, Transform rightEye, Transform eyesCenter, float)`,
`LookAroundIdly()`, `LookAtAreaAround(Transform)`, `LookAtAreaAround(Vector3)`, `ClearLookTarget()`,
`IsLookingAtFace()`, `CanImportFromFile(string)`, `ImportFromFile(string)`, `Update1()`, `Update2()`.
[local: _research/eyeanim.cs:2931,3134,3183,3196,3211,3224,3237,3248,3390,3401] It also runs
`LateUpdate` and `OnAnimatorIK`. [local: _research/eyeanim.cs:3146,3272]

### 2.3 Who instantiates it: NPCs, not the player

Scanning every class in the interop `Assembly-CSharp.dll` (2,084 classes; the `ilspycmd -l c` listing omits
structs) for the token `EyeAndHeadAnimator` yields five files: the component itself, its export variant,
`ControlData`, `LookTargetController`, and **`Il2CppPuppetMasta/BehaviourHead.cs`**. Only the last is a
gameplay consumer; `LookTargetController` stores a reference (`eyeAndHeadAnimator` property,
[local: _research/acs-full/Il2CppRealisticEyeMovements/LookTargetController.cs:339-345]) and
`ControlData.CheckConsistency(Animator, EyeAndHeadAnimator)` takes one as a parameter
([local: _research/acs-full/Il2CppRealisticEyeMovements/ControlData.cs:2088]), but neither is attached by
the player-avatar path.

- `PuppetMasta.BehaviourHead` (the NPC head behaviour) declares
  `private EyeAndHeadAnimator _eyeBlinker;` and exposes it as a property.
  [local: _research/acs-full/Il2CppPuppetMasta/BehaviourHead.cs:68,339]
- The same behaviour owns the NPC's face: `public SubBehaviourFaceanim faceAnim;`
  [local: _research/acs-full/Il2CppPuppetMasta/BehaviourHead.cs:56,255], an `eyeTran`, `eyeColor`/`agroColor`,
  and a `ConfigurableJoint _faceJoint`. [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/BehaviourHead.cs:73,88-93]

Conclusion, with the evidence stated exactly as far as it goes:

- **NPCs: yes.** NPC heads get eye/head animation and blinking from `EyeAndHeadAnimator`, referenced by
  `BehaviourHead._eyeBlinker`, plus face clips from `SubBehaviourFaceanim`.
- **Player avatar: no automatic attachment.** No player-avatar type holds a field of that type. In
  `Assembly-CSharp.dll` the only holders are the NPC behaviour (above) and the package's own
  `LookTargetController`/`ControlData` plumbing, which the player-avatar path never attaches. In
  `Il2CppSLZ.Marrow.dll`, both the
  runtime `Avatar` field list [local: _research/avpre/Avatar.game.cs:8590-8760] and the 1,644-line
  `Il2CppSLZ.Marrow.RigManager` decompile contain **zero** references to it [local: _research/rigmanager.cs].
  The avatar-swap pipeline therefore has nowhere to put one `[INFERENCE]`.
- **Custom avatar prefabs: not added by the game.** A custom prefab is a Unity asset; the game loads it and
  binds `Avatar`, it does not `AddComponent` face animators `[INFERENCE]`. If you want eye/head animation
  on your own avatar you must attach the component in the editor, which requires the type to exist in the
  project — the Extended SDK supplies `Scripts/Assembly-CSharp/RealisticEyeMovements/*` for exactly this
  [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/RealisticEyeMovements/EyeAndHeadAnimator.cs:1-13].
  See [05-extended-sdk.md](05-extended-sdk.md) for the dummy-script mechanism.
- **SLZ's built-in avatars** may ship the component on their prefabs; that is asset data, not code, and was
  not inspected here. `[UNVERIFIED]`

## 3. Blendshapes and visemes: what the shipped game actually does

### 3.1 What the type inventory shows

The interop assemblies preserve signatures and fields but **not** method bodies, so a string search for
`SetBlendShapeWeight`/`GetBlendShapeIndex` finds nothing anywhere in `Assembly-CSharp.dll`'s decompile —
that is an artifact of IL2CPP, not evidence of absence. What the inventory *does* prove:

| Type | Shape | Relevance |
|---|---|---|
| `SLZ.Bonelab.TweenBlendshape` | fields `skin` (SkinnedMeshRenderer), `BlendTarget` (uint, the shape index), `tweenType`; methods `TweenOn(float)`, `TweenOff(float)`, `SetBlend(float currentBlend, float ratio)`, `EnableMesh()`, `DisableMesh()` [local: _research/TweenBlendshape.cs:36-73,118-166] | A scene-authored helper that ramps one shape index; PC/level content, not the avatar path |
| `SLZ.Bonelab.CloneBlendShapes` | `SourceSkinnedRnd`, `TargetSkinnedRnds[]`, `blendCount`; `Awake`/`Update`/`Reset` [local: _research/CloneBlendShapes.cs:28-58,86-108] | Copies all weights from a source mesh to targets every frame |
| `PuppetMasta.SubBehaviourFaceanim` | `faceAnimEnabled`, `mouthTran`, `_mouthSource` (AudioSource), `_animator`, clip arrays per emotion, `FaceEvent{clip, triggerIndex, animIndex}`, `_faceAnimNorm`, `_idleFace`, `_cooldownTime` [local: _research/SubBehaviourFaceanim.cs:107-147,191-514] | NPC face/voice driver |
| `RealisticEyeMovements.EyeAndHeadAnimator` | eyelid shape configs (§2.2) | Player/NPC eyelids, if present |
| `EyeAdv_AutoDilation` | name only [local: _research/asmcsharp-classes.txt:4] | Eye shader/dilation helper, unrelated to shapes |

There is **no** type named or namespaced for LipSync, Viseme, Phoneme, Oculus Lipsync, ARKit blendshapes,
or a face-tracking provider: `rg -i "viseme|lipsync|phoneme|arkit"` over the decompiled tree returns no
matches. The pattern actually used to inventory face-adjacent classes was
`viseme|lipsync|phoneme|arkit|blendshape|mouth|face`, which returns `PuppetMasta.SubBehaviourFaceanim`,
`SLZ.Bonelab.NPCFaceAudio`, and unrelated `Face` geometry types.
[local: _research/asmcsharp-classes.txt:117,1026,1314]

### 3.2 Player avatar: nothing drives shapes

- The runtime `Avatar`'s full field list contains renderer arrays (`bodyMeshes`, `headMeshes`,
  `hairMeshes`) but no blendshape name, index, or weight member [local: _research/avpre/Avatar.game.cs:8590-8760];
  the authoring component is the same [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:24-29].
- No player-side system owns a shape index: `PlayerAvatarArt` holds camera/scale state only
  [local: _research/avpre/PlayerAvatarArt.cs:12-35].

So: **the shipped game does not animate named blendshapes on the player avatar.** VRChat visemes,
expressions, and face-tracking shapes survive import as data and do nothing unless a mod or an
AnimationClip drives them. This refines [12-avatar-and-rig-authoring.md](12-avatar-and-rig-authoring.md)
§9.2 (correct as written) and §9.3 (correct that no *authoring* component is required or validated; the
correction is that the game **does** ship an eye/head animator, but only NPC head behaviour references it).

### 3.3 NPCs: clip-driven faces, not visemes

`SubBehaviourFaceanim` is a PuppetMaster sub-behaviour on NPC brains. It stores a **clip per emotion**
(`greetings`, `agros`, `unAgros`, `deaths`, `painSmalls`, `painBigs`, `attack1s`, `efforts`,
`eventLines`), each `FaceEvent` carrying an `AudioClip`, a trigger index, and an `animIndex`
[local: _research/SubBehaviourFaceanim.cs:39,54,67]. It owns an `AudioSource` for the mouth and an
`Animator` [local: _research/SubBehaviourFaceanim.cs:354,369], plus `UpdateFaceAnim()` and
`FaceSetup(int, float, FaceEvent)` [local: _research/SubBehaviourFaceanim.cs:624,635]. The consistent
reading is: play the AudioClip, then play/bake the matching face animation on the NPC's Animator
`[INFERENCE]` — i.e. shape weights come from **AnimationClip curves**, not from code that writes
weights. `NPCFaceAudio` is a spawn decorator wiring `AIBrain` + `BehaviourPowerLegs` and exposing
`TriggerGreeting(int)`/`TriggerGesture(int)` [local: _research/NPCFaceAudio.cs:1-121]; it has no shape
fields either.

For the donor-clone procedure that reuses these NPC face types, and the audio/clip replacement built on them, see [40-npc-model-and-audio-replacement.md](40-npc-model-and-audio-replacement.md) §4 and [39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md).

### 3.4 Consequence for avatar authors

- A viseme-ready avatar has no consumer: the shapes are dead weight in the bundle and in memory.
  Cost data is in [35-avatar-performance-and-case-studies.md](35-avatar-performance-and-case-studies.md) §4.4
  and the diet recipe in §5.2; do not duplicate the numbers here.
- If you want a talking avatar you must supply the driver (§5.1) and decide which shapes are the mouth.
  Nothing in the SDK, the Extended dummies, or the game maps phonemes to shape names.
- Import advice (enable Blend Shapes, legacy normals) is in
  [33-avatar-modding-and-import.md](33-avatar-modding-and-import.md) §2.8.

## 4. Authoring requirements: bones, override, and what breaks

### 4.1 What validation actually requires

`AvatarEditor.RequiredAvatarBonesExist()` walks **every** `HumanBodyBones` value, skips an optional list,
and errors on each missing bone [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:530-587]. The
optional list is: `LeftEye`, `RightEye`, `Jaw`, `UpperChest`, and the middle/little finger chains
[src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:548-570]. Everything else — including `Neck`,
`Head`, both hands, feet and toes — is mandatory.

Eye handling is a separate, softer check:

```csharp
if (animator.GetBoneTransform(HumanBodyBones.LeftEye) == null && avatar.eyeCenterOverride == null)
    EditorGUILayout.HelpBox("Avatars require Eye Bones or an Empty GameObject at the root of the Prefab to act as an Eye Center Override, which should be positioned between the eyes and near the surface of the head mesh.", MessageType.Warning);
```

[src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:542-546]

That is a **warning** in the inspector, but the scene GUI returns early — no handles, no gizmos — when the
same condition holds, and again when `requiredBonesOrRefsMissing` is set.
[src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:625-648] The runtime gizmo path has the identical
guard [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:19].

The single `requiredBonesOrRefsMissing` flag is written by three validators in sequence —
`RequiredAvatarBonesExist`, `RequiredWristBoneFieldsFilled`, `RequiredBodyMeshesFilled` — so the final
value depends on which ran last; `RequiredAvatarBonesExist` itself only runs for scene instances
(`avatar.gameObject.scene.IsValid()`), so prefab-asset editing skips it. Do not serialize assumptions
about the flag. [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:290-293,585-621]

### 4.2 Eyes

- **Precedence:** when `eyeCenterOverride` is set, the scene GUI uses it *instead of* the left-eye bone
  for the eye-center measurement, even if eye bones exist:
  `(avatar.eyeCenterOverride != null) ? avatar.eyeCenterOverride.position : animator.GetBoneTransform(LeftEye).position`.
  [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:656] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:41]
- **Placement:** the override should sit between the eyes near the face surface. That placement wording is
  the inspector HelpBox, not the field tooltip, which only says the override exists "in case an avatar
  doesn't feature eye bones" [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:542-545]
  [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:22] [wiki: Avatars.md].
- **Forward offset:** the visual eye dot is pushed by `eyeOffset * eyeCenterHeight` along the avatar's
  forward axis [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:66-67]. Too small and the game's eye point
  is inside the head; too large and it floats in front.
- **Why eye height matters beyond eyes:** every ellipse and landmark field is a fraction of
  `eyeCenterHeight` [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:656-665]. Moving the eye
  center/override rescales the whole measured body `[INFERENCE]` from that division and from
  `PrecomputeAvatar(float eyeHeight)` [local: _research/avpre/Avatar.game.cs:8999].

### 4.3 Jaw

- `Jaw` is optional and never validated [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:550].
- Missing jaw: nothing in the avatar path fails. You lose the transform that any jaw driver (yours, or
  LabFusion's `HumanBodyBones.Jaw` lookup) would rotate; Fusion's patch null-checks and silently skips
  [local: _research/fusion/all.cs:28264-28267]. So a jawless avatar simply never opens its mouth, even
  when its owner talks.
- A jaw bone is not required to have a blendshape; the two mechanisms are independent.

### 4.4 Minimum viable facial rig

1. Humanoid mapping complete except the optional list; `Neck`/`Head` present.
2. Either `LeftEye`/`RightEye` bones **or** an `eyeCenterOverride` empty at the prefab root, positioned
   between the pupils at face-surface depth.
3. `Jaw` bone if you want any mouth motion at all (§5.1, §6).
4. Optional: an eyelid setup (bones or shapes) only if you attach `EyeAndHeadAnimator` yourself.

## 5. Code recipes

§5.1 and §5.3 are **compile-shaped** stand-alone components: written against types and members verified in
this doc, not compiled here. §5.2 shows two patterns — (a) a complete component and (b) a method fragment
where the caller already holds the animator reference. Namespaces are the Il2CppInterop projections the
game actually ships. `Assembly-CSharp.dll` and `Il2CppSLZ.Marrow.dll` are referenced from
`<BONELAB_INSTALL>/MelonLoader/Il2CppAssemblies` (never copied into `UserLibs/`); BoneLib is a
`Mods/`-provided dependency. The general project setup is in
[06-code-modding-runtime.md](06-code-modding-runtime.md) and
[14-code-mod-recipes.md](14-code-mod-recipes.md).

### 5.1 Drive the jaw from an AudioSource

`Avatar.animator` is a public field [local: _research/avpre/Avatar.game.cs:8590], and the jaw bone is the
standard humanoid slot, so no internal field is needed. Amplitude comes from
`AudioSource.GetOutputData(float[], int)` (Unity API).

```csharp
using Il2CppSLZ.VRMK;         // Avatar
using UnityEngine;

public sealed class JawFromAudio : MonoBehaviour
{
    const float MaxAngle = 40f;   // matches LabFusion's JawFlapper ceiling
    const float Smoothing = 12f;

    AudioSource _src;
    Transform _jaw;
    float[] _samples = new float[256];
    float _open;

    void Start()
    {
        var avatar = GetComponentInParent<Avatar>();
        if (avatar == null || avatar.animator == null) { enabled = false; return; }
        _jaw = avatar.animator.GetBoneTransform(HumanBodyBones.Jaw);
        if (_jaw == null) { enabled = false; return; }
        _src = GetComponent<AudioSource>();
    }

    void LateUpdate()
    {
        float amp = 0f;
        if (_src != null && _src.isPlaying)
        {
            _src.GetOutputData(_samples, 0);
            for (int i = 0; i < _samples.Length; i++) amp += Mathf.Abs(_samples[i]);
            amp /= _samples.Length;
        }
        float target = Mathf.Clamp01(amp * 2f);           // same gain LabFusion uses
        _open = Mathf.Lerp(_open, target, 1f - Mathf.Exp(-Smoothing * Time.deltaTime));
        _jaw.localRotation = Quaternion.AngleAxis(_open * MaxAngle, Vector3.right);
    }
}
```

Source anchors for the constants and the bone: `JawFlapper` uses `MaxAngle = 40f`, `Clamp01(amplitude *
2f)` and `CalculateDecay(12f, deltaTime)` [local: _research/fusion/all.cs:606-624]; jaw rotation is applied
as `Quaternion.AngleAxis(angle, right)` around the bone's local X [local: _research/fusion/all.cs:28251-28253].

Caveats: writing `localRotation` after the Animator has run is mandatory (hence `LateUpdate`); the rig's
own art-output pass may overwrite it in the same frame, which is exactly why LabFusion patches
`ArtRig.ArtOutputLateUpdate` instead of using a component `[INFERENCE]` from
[local: _research/fusion/all.cs:28258-28267]. A prefab cannot ship this script — mod content is
asset-only and code mods are separate — so attach it at runtime (see doc 20,
[20-custom-runtime-components.md](20-custom-runtime-components.md)).

### 5.2 Look-at for eyes and head

Two options, depending on whether the avatar has the shipped animator.

**(a) Plain bones** — works on any avatar with eye bones, no dependency on the game component:

```csharp
using UnityEngine;

public sealed class EyeLookAt : MonoBehaviour
{
    public Transform Target;
    public float HeadWeight = 0.35f;

    Transform _head, _eyeL, _eyeR;

    void Start()
    {
        var animator = GetComponent<Animator>();
        _head = animator.GetBoneTransform(HumanBodyBones.Head);
        _eyeL = animator.GetBoneTransform(HumanBodyBones.LeftEye);
        _eyeR = animator.GetBoneTransform(HumanBodyBones.RightEye);
    }

    void LateUpdate()
    {
        if (Target == null || _head == null) return;
        Quaternion aim = Quaternion.LookRotation(Target.position - _head.position, _head.up);
        _head.rotation = Quaternion.Slerp(_head.rotation, aim, HeadWeight);
        if (_eyeL != null) _eyeL.rotation = aim;
        if (_eyeR != null) _eyeR.rotation = aim;
    }
}
```

**(b) The shipped animator**, if the prefab has one (NPC rigs always do, §2.3) — a method fragment; the
caller supplies the component and the target:

```csharp
using Il2CppRealisticEyeMovements;   // EyeAndHeadAnimator projection
using UnityEngine;

void AimShippedAnimator(EyeAndHeadAnimator eha, Transform target)
{
    // eha.areUpdatedControlledExternally -> stop its own Update pass
    if (eha == null) return;
    eha.headWeight = 0.5f;                    // 0..1 blend of head vs eyes
    eha.LookAtSpecificThing(target, 0.05f);   // headLatency seconds
    // eha.ClearLookTarget();  eha.LookAroundIdly();
}
```

Member anchors: `headWeight` [local: _research/eyeanim.cs:630], `LookAtSpecificThing(Transform, float)`
[local: _research/eyeanim.cs:3211], `ClearLookTarget` [local: _research/eyeanim.cs:2931],
`LookAroundIdly` [local: _research/eyeanim.cs:3237], `areUpdatedControlledExternally`
[local: _research/eyeanim.cs:832], `Update1`/`Update2` [local: _research/eyeanim.cs:3390,3401]. Type name
in the interop projection: `Il2CppRealisticEyeMovements.EyeAndHeadAnimator`
[local: _research/eyeanim.cs:2479].

Do not add this component to an NPC that already has one; `BehaviourHead._eyeBlinker` owns it
[local: _research/acs-full/Il2CppPuppetMasta/BehaviourHead.cs:339].

### 5.3 Drive a named blendshape

```csharp
using UnityEngine;

public sealed class ShapeDriver : MonoBehaviour
{
    public SkinnedMeshRenderer Mesh;
    public string ShapeName = "JawOpen";
    public float Weight = 60f;             // 0..100

    int _index = -1;

    void Start()
    {
        if (Mesh == null) return;
        _index = Mesh.sharedMesh.GetBlendShapeIndex(ShapeName);  // real Unity API
    }

    void Update()
    {
        if (_index >= 0) Mesh.SetBlendShapeWeight(_index, Weight);
    }
}
```

`GetBlendShapeIndex(string)` and `SetBlendShapeWeight(int, float)` are Unity engine APIs, not game
members, so there is nothing to invent. Cache the index — a per-frame string lookup is pure waste.
The game's own equivalent is `SLZ.Bonelab.TweenBlendshape`, which couples a `SkinnedMeshRenderer` to one
`BlendTarget` index and exposes `SetBlend(float currentBlend, float ratio)`, `TweenOn(float)`,
`TweenOff(float)` [local: _research/TweenBlendshape.cs:36-73,118-166]; `CloneBlendShapes` copies every
weight from one mesh to others each frame [local: _research/CloneBlendShapes.cs:28-58,86-108].
Both are scene components you can copy the pattern from, not something the avatar system calls.

## 6. Multiplayer (LabFusion 1.14.3)

LabFusion is where most players first see a remote avatar's face move. It is entirely a **jaw** feature.

### 6.1 The mechanism

`LabFusion.Voice.JawFlapper` (decompiled at [local: _research/fusion/all.cs:606-624]) is a 40° maximum,
12/s-decay smoothed scalar:

```csharp
public class JawFlapper
{
    public const float MaxAngle = 40f;
    private float _voiceLoudness;
    public float GetAngle() => _voiceLoudness * 40f;
    public void ClearJaw() => _voiceLoudness = 0f;
    public void UpdateJaw(float amplitude, float deltaTime)
    {
        float b = ManagedMathf.Clamp01(amplitude * 2f);
        _voiceLoudness = ManagedMathf.Lerp(_voiceLoudness, b, Smoothing.CalculateDecay(12f, deltaTime));
    }
}
```

[local: _research/fusion/all.cs:606-624]

Where the angle goes:

- **Local player.** `OnPlayerUpdate` calls `JawFlapper.UpdateJaw(VoiceInfo.VoiceAmplitude, deltaTime)`
  only on the owning client [local: _research/fusion/all.cs:31661-31668]. A Harmony postfix on
  `ArtRig.ArtOutputUpdate` then writes `((Rig)inRig).m_jaw.localRotation = Quaternion.AngleAxis(num,
  Vector3Extensions.right)` [local: _research/fusion/all.cs:28240-28253], and a second postfix on
  `ArtRig.ArtOutputLateUpdate` copies `artJaw.rotation` onto the Animator's `HumanBodyBones` **23** (Jaw)
  [local: _research/fusion/all.cs:28258-28267].
- **Remote players.** `RigVoiceSource.UpdateVoiceSource(distanceSqr, deltaTime)` feeds the *received*
  voice amplitude back into the same `JawFlapper.UpdateJaw` and calls `ClearJaw()` when the source is
  beyond the max microphone distance (muted) [local: _research/fusion/all.cs:32848-32857]. So the far
  client re-derives the jaw angle from audio amplitude locally.
- **Mirrors.** `MirrorPatches.WriteTransforms` copies the player rig's jaw local rotation onto the mirror
  rig's jaw, using the same index 23 [local: _research/fusion/all.cs:28868-28881].

### 6.2 What is and is not synced

- **Jaw angle is not in the payload.** `JawFlapper` holds a single local float; the rig message carries
  avatar stats and barcode (see [34-avatar-runtime-and-selection.md](34-avatar-runtime-and-selection.md)
  §8.2). Both ends compute the angle from voice amplitude, so the two jaws agree only as well as the voice
  pipeline does `[INFERENCE]` from the two call sites above.
- **Eyes and head look are not animated remotely.** No Fusion patch references `EyeAndHeadAnimator`
  (`grep` over the 90,686-line decompile returns none). Head pose arrives as rig pose, not as gaze.
  Remote eye bones keep whatever the animator/rig does.
- **NPC mouths** are unaffected by Fusion; they stay clip-driven (§3.3).

### 6.3 Practical consequences

- Any avatar with a humanoid `Jaw` bone gets Fusion's jaw flap for free; the bone only needs to exist.
  A jawless avatar is silent-mouthed on every client [local: _research/fusion/all.cs:28264-28267].
- The jaw rotation is written in **local space around X** at up to 40°; a jaw bone with a non-standard
  axis will open sideways or into the head `[INFERENCE]` from the axis choice at
  [local: _research/fusion/all.cs:28253].
- Do not write your own jaw rotation on a Fusion client without accounting for the art-output postfixes;
  they run after your component and will win.

## 7. Performance

- **Blendshape cost is memory first.** Unity keeps every channel's data on the mesh whether or not a
  weight ever changes; uploads happen only when a weight changes. Corpus sizes, per-avatar shape counts
  and the three worst offenders are measured in
  [35-avatar-performance-and-case-studies.md](35-avatar-performance-and-case-studies.md) §4.4 — that doc
  owns the numbers. The optimization counterpart is §5.2 (shape diet).
- **A face-only shape set is cheap; a full-body set is not.** Same source: 5k-vertex heads with a few
  dozen shapes versus 20k-vertex bodies with hundreds.
- **`EyeAndHeadAnimator` per-frame cost is unmeasured here.** Structurally it runs `LateUpdate` and
  `OnAnimatorIK` [local: _research/eyeanim.cs:3146,3272], keeps a pool of created target transforms
  (`createdTargetXforms`, `createdTargetXformIndex`) [local: _research/eyeanim.cs:295,297], and does
  per-eye damping plus optional micro/macro saccades and head jitter
  [local: _research/eyeanim.cs:780,793,806]. `kHeadJitterOctave` implies multi-octave noise per frame.
  `[UNVERIFIED]` — no profile was taken; do not quote a cost.
- **Weight writes:** each changed weight is a skinning upload; setting N shapes every frame is N times
  the work of setting the one that moved `[INFERENCE]` from the "upload on change" rule in doc 35.
  Gate your drivers on a threshold, and never write a weight that did not change.
- **NPC faces** are baked clips on the NPC animator; cost falls under the NPC's animator budget, not the
  avatar's. Avatar-side animator cost is doc 35 §4.6.

## 8. Failure table

| Symptom | Likely cause | Evidence / fix |
|---|---|---|
| Avatar loads but eyes are fixed forward | No eye animation exists for player avatars; only NPC heads reference `EyeAndHeadAnimator` | §2.3; attach the component yourself or drive bones (§5.2) |
| Mouth never opens in multiplayer while you talk | No humanoid `Jaw` bone, or the bone is mapped to a different slot | Fusion looks up `HumanBodyBones.Jaw` (23) and skips nulls [local: _research/fusion/all.cs:28264-28267] |
| Jaw opens sideways / clips through the head | Jaw bone local X is not the hinge axis | Fusion rotates around `right` [local: _research/fusion/all.cs:28253] |
| Inspector shows "Avatars require Eye Bones or an Empty GameObject…" | No `LeftEye` and no `eyeCenterOverride` | [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:542-546] |
| Scene view shows no avatar handles | Same missing eye source, or a required bone/mesh/wrist field failed validation | [src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:625-648] |
| Avatar's proportions are subtly wrong after adding eyes | Eye center moved → `eyeCenterHeight` changed → every ratio rescaled | §4.2, [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:41-50] |
| Viseme/expression shapes exist but nothing moves | Nothing in the game drives player-avatar shapes | §3.2, doc 35 §4.4 |
| `NullReferenceException` reading `avatar.artTransforms` in a mod | Authoring type has empty `ArtTransforms`; only the runtime type has fields | §1.1, [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:777-780] |
| Custom jaw driver is overwritten every frame | LabFusion's `ArtOutput*` postfixes run after your component | §6.3 |

## Gotchas

- **`_headEllipseZ` and `_jawEllipseZ` have separate tooltips.** `_headEllipseZ` is "Forehead Z Fwd /
  AvatarHeight" and `_jawEllipseZ` is "Jaw Z Fwd / AvatarHeight"; the properties `HeadEllipseZ` and
  `JawEllipseZ` carry no tooltip of their own.
  [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:606,610]
- **`headOffest` is misspelled** in `ArtOffsets`, `PoseOffsets` and the runtime `Avatar`; match the spelling
  exactly in any serialized binding. [local: _research/avpre/Avatar.game.cs:1037,1395]
- **`GetNeckAndJawT` is not a face API.** It computes chin/neck curve times for the torso silhouette; its
  two floats are AnimationCurve keys, negative by construction.
  [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:305-311]
- **`PuppetMasta.SubBehaviourFaceanim` is not available to avatar prefabs.** It is an NPC brain
  sub-behaviour created by the puppet; copying it onto a player avatar does nothing `[INFERENCE]` from its
  `Initiate(BehaviourBase)` contract [local: _research/SubBehaviourFaceanim.cs:589].
- **The eye animator's eyelids can be bones *or* shapes.** `ControlData` keeps separate bone limiters and
  `EyelidPositionBlendshape` configs; a rig with both will have one path selected by the component's
  control enums, not by you. [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/RealisticEyeMovements/ControlData.cs:48,76-92,134-146]
- **Bone names do not matter; humanoid slots do.** Everything facial is looked up by
  `HumanBodyBones`, so a bone literally named `jaw` that is not mapped is invisible.
  [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:19,41]

## Verification notes

Static research only — no Unity Editor and no BONELAB run. Commands used, all from the private KB:

```bat
:: SDK authoring component
rg -n "eyeCenterOverride|JawEllipse|ArtTransforms|ArtOffsets|PoseOffsets" ^
   "<SDK>/Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs"

:: editor validation
rg -n "RequiredAvatarBonesExist|optionalBones.Add|eyeCenterOverride" ^
   "<SDK>/Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs"

:: runtime type + eye animator (interop assemblies are IL2CPP stubs: fields yes, bodies no)
ilspycmd -t "Il2CppRealisticEyeMovements.EyeAndHeadAnimator" ^
   "<BONELAB_INSTALL>/MelonLoader/Il2CppAssemblies/Assembly-CSharp.dll"
ilspycmd -p -o _research\acs-full ^
   "<BONELAB_INSTALL>/MelonLoader/Il2CppAssemblies/Assembly-CSharp.dll"

:: reference graph: the only consumer in 2,084 classes
rg -l "EyeAndHeadAnimator" _research\acs-full --glob "*.cs"

:: shape/lip-sync inventory
rg -in "viseme|lipsync|phoneme|arkit|blendshape|mouth|face" _research\asmcsharp-classes.txt
```

Notes on what the tools can and cannot prove:

- The interop assemblies expose **fields, signatures and attributes**, not method bodies. Any statement
  about *what a method does* is either taken from the SDK's real source (`AvatarSoftBody.GetNeckAndJawT`)
  or from LabFusion's real decompile, otherwise marked `[INFERENCE]`.
- `rg -l "EyeAndHeadAnimator"` over the full `Assembly-CSharp` decompile returning only the five
  RealisticEyeMovements files plus `BehaviourHead.cs` is the basis for "NPCs only". The Extended SDK's
  dummy tree (1,239 types) shows the same single consumer
  [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/BehaviourHead.cs:59].
- No `SetBlendShapeWeight`/`GetBlendShapeIndex` string exists in either tree; that is expected for IL2CPP
  stubs and is *not* used as evidence of absence.
- `ilspycmd -l c` over `Il2CppSLZ.Marrow.dll` filtered for `blend|face|eye|jaw|viseme` returns only
  `SurfaceData*`, `KeyedComponents` and `ImpactProperties` internals — no facial or blendshape type lives
  on the Marrow assembly either.
- Citation validator: `python _research/validate_citations.py` (see wave report).

**Portability of the `[local:]` citations.** Every `[local: _research/...]` anchor in this doc points at
interop-decompile artifacts under the private `_research/` tree, which is not part of the published KB.
The listed `ilspycmd` commands regenerate the `Assembly-CSharp.dll` decompiles and the
`Il2CppSLZ.Marrow.dll` class listing; `_research/avpre/*`, `_research/rigmanager.cs`,
`_research/fusion/all.cs`, the per-type files and `_research/asmcsharp-classes.txt` are produced by the same
`ilspycmd -p` (project), `ilspycmd -t` (single type) and `ilspycmd -l c` (class list) runs over
`Assembly-CSharp.dll`, `Il2CppSLZ.Marrow.dll` and `LabFusion.dll`. Re-run them against a BONELAB install to
reproduce the files; line numbers are specific to a particular decompiler run, so ranges shift between runs.
The stable public surface is the decompiled type/member names, which match those assemblies. Tool versions
and rerun commands are recorded in the private `RESEARCH_REPRO.md`.

## Open questions

1. **Do SLZ's built-in avatar prefabs carry `EyeAndHeadAnimator`?** Requires a UnityPy scan of the game's
   avatar bundles for MonoBehaviour script names. Not done here. `[UNVERIFIED]`
2. **Do eyelid blendshapes get written, or only lid bones?** `ControlData` supports both; the write path is
   a native body. Test in game with a shape-only avatar and watch the weight. `[UNVERIFIED]`
3. **Is `_eyeLfLocal` ever recomputed after a swap/scale change**, or is it a one-time measurement? The
   getter is native. Affects whether runtime scale tweaks desync eye placement. `[UNVERIFIED]`
4. **What exactly does `SubBehaviourFaceanim` apply to the Animator** — a triggered clip on a face layer, or
   manual weight writes per `FaceEvent.animIndex`? Clip-playback is the `[INFERENCE]`; a per-frame profile
   or an asset inspection of an NPC prefab would settle it.
5. **Does anything outside LabFusion drive the player's jaw** (voice chat, emotes, level devices)? No
   consumer was found in the interop inventory, but `Rig.m_jaw` is a real runtime field and the search was
   name-based. `[UNVERIFIED]`
6. **Cost of the eye animator on a full player rig** — needs a profile; structural cost list is in §7.

## Cross-links

- Field tables, rig requirements, gizmos: [12-avatar-and-rig-authoring.md](12-avatar-and-rig-authoring.md) §1, §2.3.
- Import pipeline, mesh split, blendshape import settings: [33-avatar-modding-and-import.md](33-avatar-modding-and-import.md) §2.7, §2.8.
- Runtime type map, swap lifecycle, Fusion payload: [34-avatar-runtime-and-selection.md](34-avatar-runtime-and-selection.md) §1, §8.
- Measured blendshape/memory data and diets: [35-avatar-performance-and-case-studies.md](35-avatar-performance-and-case-studies.md) §4.4, §5.2.
- Code-mod project setup, BoneLib surface: [06-code-modding-runtime.md](06-code-modding-runtime.md), [14-code-mod-recipes.md](14-code-mod-recipes.md).
- Attaching runtime components to content: [20-custom-runtime-components.md](20-custom-runtime-components.md).
- Extended dummy scripts: [05-extended-sdk.md](05-extended-sdk.md).
