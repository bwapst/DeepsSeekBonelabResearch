# Audit — `37-avatar-animation-and-face-tracking.md` (+ doc 36 P3 fixes)

Audited 2026-12-12; post-fix recheck same day (see `## Post-fix recheck`). Read-only: no audited doc was edited. Sources re-derived from the SDK 1.2.0/1.2.1
trees, the IL2CPP interop decompiles under `_research/`, the Extended dummy tree, and the LabFusion
1.14.3 decompile. No Unity Editor and no BONELAB run.

## Verdict

**Original audit: 1 P0, 0 P1, 4 P2, 19 P3. Post-fix recheck (2026-12-12): 0 P0, 0 P1, 0 P2, 2 P3 open.**

The document's central face claims survive independent re-derivation: the SDK `Avatar` has no eye/jaw/head
Transform fields; `ArtTransforms`/`ArtOffsets`/`PoseOffsets` are empty in the SDK and populated at runtime;
`PuppetMasta.BehaviourHead` is the only NPC/gameplay consumer of `RealisticEyeMovements.EyeAndHeadAnimator`;
player-side `Avatar`/`RigManager` contain zero references to it; no viseme/lip-sync/ARKit type exists in the
interop inventory; `SubBehaviourFaceanim` is clip + mouth `AudioSource`; the Fusion jaw path (40°, ×2 gain,
12/s decay) and both owner/remote call sites are correct; and the editor's eye-bone/override requirement and
soft-warning/fatal-gizmo split are correct.

The original P0 was a publication blocker: the Verification notes carried the real Windows profile path and
the drive-specific game path; both are redacted in the current doc. The four P2s were the overstated
reference-graph claim, the `UserLibs` setup instruction, the `ArtOffsets` member count, and the invented
`JawEllipseZ` tooltip gotcha; all are fixed. The fifth original P2 (the `HeadControl` enum surface) was
withdrawn after reviewer challenge — my first pass misread concatenated `sed` output — and reclassified as
P3-19; it is also fixed. See the correction note under "P2-1 (withdrawn)".

Doc 36's three audited P3 fixes and the follow-up §4 Patch 5 citation are applied; no dates, build IDs, or
SDK pairings changed.

| Severity | Original | After recheck | Notes |
|---|---:|---:|---|
| P0 | 1 | 0 | PII redacted |
| P1 | 0 | 0 | — |
| P2 | 4 | 0 | all fixed |
| P3 | 19 | 2 open | P3-15/P3-16 integrator; P3-11 closed |

## Verification matrix

Results below are the **original audit**. Current status is in `## Post-fix recheck`.

| # | Claim (doc line) | Evidence re-derived | Result |
|---:|---|---|---|
| 1 | SDK `Avatar` has no eye/jaw/head Transform fields; `eyeCenterOverride` is the substitute (22–23, 30–31) | `Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:23` field, `:31` `eyeOffset`; no eye/jaw Transform fields | pass |
| 2 | SDK `ArtOffsets`/`PoseOffsets`/`ArtTransforms` are empty nested classes (729–780) | `Avatar.cs:730`, `:735`, `:778` — empty bodies | pass |
| 3 | Runtime `ArtTransforms` bone set (2541–2565) | `_research/avpre/Avatar.game.cs:2541-2549` (hips…rightEye), `:2550-2565` (shoulders…toes), `:2566-2595` (30 fingers); 55 fields total | pass (finger citation gap, P3-3) |
| 4 | Runtime `ArtOffsets` has **56** members (80) | Static ctor fields 1024–1075 = **51** (`scLfOffset`…`buttRtOffset`) | original fail — P2-4 (fixed) |
| 5 | Runtime `PoseOffsets` member list (1391–1403) | `Avatar.game.cs:1391-1409` = 19 fields, pelvis…footRt; `headOffest` at 1395 | pass |
| 6 | `headOffest` misspelling in `ArtOffsets`, `PoseOffsets`, runtime `Avatar` (1037, 1395) | `Avatar.game.cs:1037`, `:1395`; also `Avatar.cs` has no such field | pass |
| 7 | Cached eye/jaw fields and getters (8589–8760, 7389/7403/7417, 6546/6756) | `_eyeLfLocal`/`_eyeRtLocal`/`_jawLocal` registrations `:8722-8724`; `_eyeHeight`/`_eyeHeightPercent` `:8710,8712`; getters `:7389,7403,7417,6546,6756` | pass |
| 8 | Runtime `eyeCenterOverride` serialized at 8592; `animator` at 8590 | `Avatar.game.cs:8590,8592` registrations | pass |
| 9 | `GetNeckAndJawT` is torso-curve math, not jaw animation; exact body (305–311) | SDK body matches verbatim; used by `GenerateTorso*Curve` (`AvatarSoftBody.cs:284-313`) | pass |
| 10 | Runtime `GetNeckAndJawT` is `public` at 9791 but token records `Private` at 9802 | `Avatar.game.cs:9791,9802` | pass |
| 11 | `PrecomputeAvatar(float eyeHeight)` at 8999 | `Avatar.game.cs:8999` | pass |
| 12 | `EyeAndHeadAnimator` is in `Assembly-CSharp.dll`, namespace `RealisticEyeMovements` (13, 2479) | `_research/eyeanim.cs:13`, static ctor `:2479` `GetIl2CppClass("Assembly-CSharp.dll","RealisticEyeMovements",...)` | pass (attribute wording P3-17) |
| 13 | `LookTarget` / `FaceLookTarget` values (56–75) | `eyeanim.cs:56-66`, `:69-75` | pass |
| 14 | Enum surface: `HeadControl` = `None, Mecanim, FinalIK, Transform`; other projection enums (165–167) | Clean read `_research/eyeanim.cs:15-22` = 4-value `HeadControl`; `HeadTweenMethod` 24–29; `BlinkState` 31–38; `HeadSpeed` 40–45; `EyeDelay` 47–53; `LookTarget` 55–66; `FaceLookTarget` 68–75; all `public`. Extended dummy has the same 4-value `HeadControl` but marks them `private`. | pass (original "private"+dummy citation was a P3 citation defect, now fixed — P3-19) |
| 15 | Field anchors: `headWeight` 630, `headSpeedModifier` 617, `limitHeadAngle` 1138, 80°/40° constants, `maxEye*` 1086/1099, `nervousness` 1125, blink 886/899, eyelids 925/938, `areUpdatedControlledExternally` 832, `animator`/`ikWeight` 1794/1781, `headBoneNonMecanimXform` 643 | All declarations at the cited lines; constants `ext/.../EyeAndHeadAnimator.cs:55-58` = 80f/40f | pass |
| 16 | Public method anchors (2931, 3146, 3183, 3196, 3211, 3224, 3237, 3248, 3390, 3401) | All match; `OnAnimatorIK` is at 3272, not covered by 3146 | pass (citation gap P3-2) |
| 17 | Only `BehaviourHead` consumes the animator; player avatars get none (28, 203–230) | `rg -l` over `acs-full` yields 5 files: component, export variant, `ControlData`, `LookTargetController`, `BehaviourHead`; `Avatar.game.cs` and `rigmanager.cs` have zero matches | original overstatement — P2-2 (fixed) |
| 18 | `BehaviourHead._eyeBlinker` at 68/339 and `faceAnim` at 56/255 (209–211) | `acs-full/Il2CppPuppetMasta/BehaviourHead.cs:68,339,56,255` | pass |
| 19 | `LookTargetController` / `ControlData` are not gameplay consumers | `LookTargetController.cs:339-345` holds `EyeAndHeadAnimator`; `ControlData.cs:2088` takes it as a parameter | **fail only for "one type" wording — P2-2** |
| 20 | Player avatar shapes inert; no shape member on `Avatar`; `PlayerAvatarArt` camera/scale only (8590–8760; `PlayerAvatarArt.cs:12-35`) | `rg -i "blend" Avatar.game.cs` → none; `PlayerAvatarArt.cs` fields are camera/scale only | pass |
| 21 | No viseme/lipsync/phoneme/ARKit type; no `SetBlendShapeWeight`/`GetBlendShapeIndex` string | `rg -il "viseme|lipsync|phoneme|arkit"` over `acs-full` and the Extended tree → none; `rg -l "SetBlendShapeWeight|GetBlendShapeIndex"` → none | pass (query wording P3-5) |
| 22 | `TweenBlendshape`, `CloneBlendShapes`, `NPCFaceAudio`, `SubBehaviourFaceanim` surfaces (244–246; §3.3) | `TweenBlendshape.cs:36-73,118-166`; `CloneBlendShapes.cs:28-58,86-108`; `NPCFaceAudio.cs:22-24,84,96`; `SubBehaviourFaceanim.cs:39,54,67,107-147,354,369,501,624,635` | pass |
| 23 | Editor optional bones = eyes, jaw, upper chest, middle/little chains (548–570) | `AvatarEditor.cs:548-563`; loop 564+ | pass |
| 24 | Eye warning is a warning; scene GUI + runtime gizmo return early (542–546, 625–648, `AvatarGizmos.cs:19`) | `AvatarEditor.cs:542-545`, `:633-648`; `AvatarGizmos.cs:19` | pass |
| 25 | Override replaces the left eye for the eye-center measurement even when eye bones exist (656) | `AvatarEditor.cs:656` | pass |
| 26 | `eyeOffset * eyeCenterHeight` forward push (`AvatarGizmos.cs:66-67`) | `AvatarGizmos.cs:54-55,60,66-67` | pass |
| 27 | `JawFlapper`: 40°, `Clamp01(amp*2)`, `CalculateDecay(12f, dt)` (606–624) | `fusion/all.cs:606-624` | pass |
| 28 | Owner path `OnPlayerUpdate` → `VoiceInfo.VoiceAmplitude` (31661–31668) | `fusion/all.cs:31661-31668`; `VoiceInfo` at `:703`, `VoiceAmplitude` at `:735` | pass |
| 29 | `ArtOutputUpdate` postfix writes `m_jaw.localRotation` around `right` (28240–28253); `ArtOutputLateUpdate` copies `artJaw.rotation` to bone 23 (28258–28267) | `fusion/all.cs:28240-28254`, `:28258-28267` | pass |
| 30 | Remote path `RigVoiceSource.UpdateVoiceSource` feeds `JawFlapper` (32848–32857) | `fusion/all.cs:32848-32857` | pass |
| 31 | Mirrors copy jaw local rotation using index 23 (28875–28878) | `fusion/all.cs:28868` (`MirrorPatches.WriteTransforms`), `:28875,28878,28881` (copy is at 28881) | pass (range gap P3-13) |
| 32 | No Fusion reference to `EyeAndHeadAnimator` | `rg "EyeAndHeadAnimator" fusion/all.cs` → none | pass |
| 33 | SDK 1.2.0 and 1.2.1 avatar code identical | SHA-256 of both `Avatar.cs` = `61fa907d…` | pass |
| 34 | Doc 36 F1 applied: press framing separated, Road to VR cited | `36:85,101,107,206` | pass |
| 35 | Doc 36 F2 applied: Patch 1/2 build IDs 9764158 / 9979078 + links; Patch 4 left unknown | `36:38-39,210,225` | pass |
| 36 | Doc 36 F3 applied: §5 column renamed, † marks, split sources, narrowed caveat | `36:144,147-148,151,154` | pass |
| 37 | Doc 36 dates/build IDs/SDK pairings unchanged from the audit baseline | All 13 dated facts match `audit-game-history.md` | pass |
| 38 | Doc 37 reconciles doc 12 §9.2/§9.3 and doc 33's no-driver framing without editing them | `37:§3.2` references both; no contradiction with `12:535-541` or `33:76,161` | pass (backlinks P3-15) |
| 39 | Every `[src:]` resolves | `python _research/validate_citations.py` → 1,839 checked, exit 0 | pass |
| 40 | Every `[local:]` resolves to a real file and in-range lines | 84/84 at first pass; 89/89 in the current doc resolve to existing files with in-range lines | pass (portability P3-11) |
| 41 | No PII / private machine paths | Verification notes contained a real `C:\Users\<USER>\...` profile path and `N:\<BONELAB_INSTALL>\...` game path | original fail — P0 (fixed) |
| 42 | No broken links / stale doc names / TODO | All link targets exist; `14-code-recipes.md` label is stale but the target is correct; no TODO | pass (P3-8) |

## Findings

### P0-1 — Real username, profile path, and drive-specific game path in the Verification notes

**Doc:** `37-avatar-animation-and-face-tracking.md:637,641,645,647` (inside `## Verification notes`, 630–650).

**Evidence.** Lines 637 and 641 read
`"C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\Scripts\..."`;
lines 645 and 647 read
`"N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Assembly-CSharp.dll"`. HANDOFF §7 classifies Windows
usernames/profile paths and drive-specific game paths as personal/machine-identifying; §6.2 classifies a
PII leak as P0 and a publication blocker. The doc is not yet in the published clone, so this is a
pre-publication leak, not a history rewrite.

**Exact correction.** Replace the four path literals with the project placeholders used by docs 33–35:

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
```

Run the privacy pass again after the edit; `publish.py` sanitization is not proof.

**Recheck:** fixed. The current doc has no username/profile/install path; the Verification notes use
`<SDK>` and `<BONELAB_INSTALL>` at `37:665-674`. A regex sweep for the Windows username token, `C:\Users`, `N:\`,
`%USERPROFILE%`, emails, and Steam IDs returns no matches.

### P2-1 (withdrawn; reclassified P3-19) — original claim was based on a misread

**Correction (2026-12-12, after reviewer challenge).** The original finding claimed the shipped projection
declared a six-value `HeadControl` and an `EyeDelay` at `eyeanim.cs:48-53`. That was wrong: my first pass
printed two `sed` ranges (`1,20p` and `50,80p`) back-to-back, and the six values that looked like one enum
were `HeadControl` (lines 15–22) followed by the `EyeDelay` values (47–53). A clean
`nl -ba _research/eyeanim.cs | sed -n '1,80p'` gives:

- `HeadControl` = `None, Mecanim, FinalIK, Transform` — `:15-22`
- `HeadTweenMethod` = `SmoothDamping, CriticalDamping` — `:24-29`
- `BlinkState` = `Idle, Closing, KeepingClosed, Opening` — `:31-38`
- `HeadSpeed` = `Slow, Fast` — `:40-45`
- `EyeDelay` = `Simultaneous, EyesFirst, HeadFirst` — `:47-53`
- `LookTarget` / `FaceLookTarget` — `:55-66`, `:68-75`

The doc's enum **values** were correct. The real defect was only that it labelled the projection enums
"private" (the projection declares every one of them `public`) and cited the Extended dummy for the surface
rather than the shipped projection. That is a P3 citation/visibility issue, reclassified as P3-19; the
current doc fixes it at `37:172-177`. No P2 remains for this claim. The rest of the audit is unchanged.

### P2-2 — "Exactly one game type holds a reference" is false; the NPC-only conclusion is still correct

**Doc:** `37:28` (TL;DR), `37:203-205` (§2.3).

**Evidence.** `rg -l "EyeAndHeadAnimator"` over `_research/acs-full` returns five files, as the doc says.
But two of them hold real references:
`acs-full/Il2CppRealisticEyeMovements/LookTargetController.cs:339-345` exposes
`public EyeAndHeadAnimator eyeAndHeadAnimator`; `acs-full/Il2CppRealisticEyeMovements/ControlData.cs:2088`
declares `CheckConsistency(Animator, EyeAndHeadAnimator)`. The doc itself lists both files two sentences
earlier, so "exactly one game type holds a reference" contradicts its own inventory. The load-bearing
player-side claim remains true: `Avatar.game.cs` and `rigmanager.cs` have zero matches, and `BehaviourHead`
is the only consumer outside the RealisticEyeMovements package.

**Exact correction.** At `:28` change "exactly **one** game type holds a reference to it" to
"exactly **one type outside the `RealisticEyeMovements` package** holds a reference to it". At `:205`
change "Only the last is a consumer" to "Only the last is a gameplay consumer; `LookTargetController` stores
a reference and `ControlData.CheckConsistency` takes one as a parameter, but neither is attached by the
player-avatar path." Keep the "player avatar: no automatic attachment" conclusion.

### P2-3 — Mod references are pointed at `UserLibs`, contradicting doc 06

**Doc:** `37:355-359` (§5 intro).

**Evidence.** The doc says a mod references "`Assembly-CSharp.dll`, `Il2CppSLZ.Marrow.dll` and BoneLib from
`UserLibs/`". Doc 06 (`06-code-modding-runtime.md:120`) says: "Never place `MelonLoader.dll`, `0Harmony.dll`,
or `Il2Cpp*.dll` there: they are already provided by the loader", and `:43` says MelonLoader registers
`MelonLoader\Il2CppAssemblies` as the assembly search directory. `Assembly-CSharp.dll` and
`Il2CppSLZ.Marrow.dll` are IL2CPP assemblies, not UserLibs dependencies. Following doc 37 would create
duplicate/stale interop assemblies in the loader's UserLibs scan.

**Exact correction.** Replace the sentence with:

```markdown
`Assembly-CSharp.dll` and `Il2CppSLZ.Marrow.dll` are referenced from
`<BONELAB_INSTALL>/MelonLoader/Il2CppAssemblies` (never copied into `UserLibs/`); BoneLib is a
`Mods/`-provided dependency. The general project setup is in [06-code-modding-runtime.md](06-code-modding-runtime.md)
and [14-code-mod-recipes.md](14-code-mod-recipes.md).
```

### P2-4 — `ArtOffsets` member count is 51, not 56

**Doc:** `37:80` (§1.2 table).

**Evidence.** The `ArtOffsets` static constructor registers exactly 51 fields from `scLfOffset` through
`buttRtOffset` (`_research/avpre/Avatar.game.cs:1024-1075`; the method token is at `:1076`). Counted names:
4 scapula/acromion + 2 palm positions + hip/spine/chest/upperChest/neck/head/jaw/eyeLf/eyeRt (9) +
5 per arm ×2 (10) + 4 per leg ×2 (8) + 7 per hand ×2 (14) + 4 breast/butt = 51. There is no base class or
second partial declaration adding five more.

**Exact correction.** Change "(56 members)" to "(51 members)".

### P2-5 — The `JawEllipseZ` tooltip "gotcha" is invented; the cited lines disprove it

**Doc:** `37:612-614` (Gotchas).

**Evidence.** `Avatar.cs:606` is the tooltip for `_headEllipseZ`: `"Forehead Z Fwd / AvatarHeight. Default
is .06"`. `Avatar.cs:610` is the tooltip for `_jawEllipseZ`: `"Jaw Z Fwd / AvatarHeight. Default is .06"`.
`Avatar.cs:582` is `"Jaw Width on X / AvatarHeight"` for `_jawEllipseX`. The `JawEllipseZ` property itself
(`Avatar.cs:272-283`) has no tooltip attribute. So `JawEllipseZ`'s tooltip does **not** say "Forehead Z Fwd";
the forehead text belongs to `_headEllipseZ`, and there is no inherited-copy mismatch to warn about.

**Exact correction.** Delete the gotcha, or replace it with the true statement:

```markdown
- **`_headEllipseZ` and `_jawEllipseZ` have separate tooltips.** `_headEllipseZ` is "Forehead Z Fwd /
  AvatarHeight" and `_jawEllipseZ` is "Jaw Z Fwd / AvatarHeight"; the properties `HeadEllipseZ` and
  `JawEllipseZ` carry no tooltip of their own. [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:606,610]
```

### P3 findings

**P3-1 — `CritDampTweenQuaternion` is not in the cited class list.** `37:158` cites
`_research/asmcsharp-classes.txt:160-167`, which ends at `Il2CppRealisticEyeMovements.Utils`; the type is a
struct and `ilspycmd -l c` omits structs. Evidence it ships:
`acs-full/Il2CppRealisticEyeMovements/CritDampTweenQuaternion.cs:12,99`. Correction: cite that file, not the
class list.

**P3-2 — `OnAnimatorIK` is not covered by the cited line.** `37:199` cites `eyeanim.cs:3146` for "LateUpdate
and OnAnimatorIK"; 3146 is `LateUpdate`, `OnAnimatorIK` is `:3272`. Correction: `[local: _research/eyeanim.cs:3146,3272]`.

**P3-3 — 30 finger bones are outside the cited range.** `37:79` cites `Avatar.game.cs:2550-2565` for
"leftShoulder … rightToes, plus 30 finger bones"; fingers are registered at `:2566-2595`. Correction:
`:2550-2595` (or cite the finger range separately).

**P3-4 — `lookTarget` is described as "private serialized" but the interop member is public.** `37:173`
cites `eyeanim.cs:2329-2339`, which is `public unsafe LookTarget lookTarget`. The Extended dummy field is
private (`ext/...:335`). Correction: say "serialized `LookTarget`; the interop projection exposes a public
property" or drop "private".

**P3-5 — The viseme grep in the prose is not the grep that was run.** `37:249-250` says grepping the type
list for `viseme|lipsync|phoneme|arkit` returns `SubBehaviourFaceanim`, `NPCFaceAudio`, and `Face` geometry
types. That pattern matches none of them (it has no `face`/`mouth` token); the Verification notes use
`viseme|lipsync|phoneme|arkit|blendshape|mouth|face`. Correction: state the actual pattern, and keep the
separate, correct statement that no viseme/lipsync/phoneme/ARKit type exists.

**P3-6 — "The three booleans" is one flag, and the last-wins rule is conditional.** `37:316-318` says three
booleans are written by three validators. There is one field, `requiredBonesOrRefsMissing`, written by three
validators (`AvatarEditor.cs:585,589,599,603,612,617,621`); `RequiredAvatarBonesExist` is only called when
`avatar.gameObject.scene.IsValid()` (`:290-293`), so prefab-asset editing skips it. Correction: "the single
`requiredBonesOrRefsMissing` flag is written by three validators in sequence (and `RequiredAvatarBonesExist`
only runs for scene instances), so the final value depends on which validator ran last."

**P3-7 — Placement is not in the `Avatar.cs:22` tooltip.** `37:326` says "tooltip text and the wiki wording
carry the same instruction" and cites `Avatar.cs:22`; that tooltip only says the override exists "in case an
avatar doesn't feature eye bones". The placement text ("between the eyes and near the surface of the head
mesh") is the inspector HelpBox at `AvatarEditor.cs:544`. Correction: cite `AvatarEditor.cs:542-545` for the
placement wording, keep the wiki citation if the wiki repeats it.

**P3-8 — Stale `14-code-recipes.md` label.** `37:359,694` display `[14-code-recipes.md]`; the target is
correct (`14-code-mod-recipes.md`). Correction: use the real filename as the label.

**P3-9 — "All three are compile-shaped" overstates §5.2(b).** `37:355` says all three recipes are
compile-shaped, but §5.2(b) (`:458-466`) is a fragment with an undeclared `target`, and the `HelpBox` quote
at `:302-307` breaks a string literal across lines. None is a compilable unit as shown. Correction: label
§5.2(b) "fragment" and pass an explicit `Transform target`, or complete the method; keep "compile-shaped"
for §5.1/§5.3 only.

**P3-10 — TL;DR states the face-clip mechanism without the `[INFERENCE]` used in §3.3.** `37:31` says NPC
faces "are driven by baked face **AnimationClips**"; the evidence is `FaceEvent` holding an `AudioClip`,
`triggerIndex`, and `animIndex` plus an `Animator`, and §3.3 (`:265-270`) correctly marks the clip-playback
reading `[INFERENCE]`. The interop has no `AnimationClip` reference. Correction: add `[INFERENCE]` at
`:31` or say "clip/Animator-driven face events".

**P3-11 — All 84 `[local:]` anchors at first pass (89 in the current doc) point into unpublished `_research/`.** The published clone contains no
`_research/` directory (checked `DeepsSeekBonelabResearch`), and docs 33–35 use `<MODS>`/`<BONELAB_INSTALL>`
or `[game: ...]` instead. The citations are real locally and resolve in range, but a public reader cannot
follow them. Correction: either add regeneration commands for every artifact to `RESEARCH_REPRO.md` and cite
that procedure, or replace the decompile anchors with `[game: Assembly-CSharp.dll › Type.member]` /
`[game: Il2CppSLZ.Marrow.dll › Type.member]` citations. (Not a factual error; the local evidence is real.)

**P3-12 — "2,084 types" is the `ilspycmd -l c` class count, not all types.** `37:203` and `:649` call it
types; `_research/asmcsharp-classes.txt` has 2,084 class lines and omits structs (e.g.
`CritDampTweenQuaternion`). Correction: "2,084 classes (plus structs not in the class list)".

**P3-13 — Mirror patch citation stops before the assignment.** `37:551-552` cites `fusion/all.cs:28875-28878`
for the mirror jaw copy; the actual assignment `boneTransform2.localRotation = boneTransform.localRotation`
is at `:28881`. Correction: `:28868-28881` or `:28875-28881`.

**P3-14 — Doc 36 §4 Patch 5 still lacks the Patch 5 announcement citation for game-only items.**
`36:113-125` lists GridWalls/Grid Mats/GlowMats and the RigManager move (and Mod.io Connect/Avatar Surface
Data) but the subsection's only source is the SDK 1.1.0 release tag. The F3 fix added the Patch 5/6 links
to §5, not here. Correction: append
`[web: https://changelog.gg/games/bonelab-1592190/updates/2024-07-18-patch-5-1a94]` to the Patch 5
subsection (or mark the two game/Backlot bullets † as in §5).

**P3-15 — No backlink from doc 12 §9.3 or doc 33 to doc 37.** `12:539-541` is titled "Eye tracking" and
says no component is required/validated; `33:76,161` says there is no blendshape/face driver. Both remain
correct, and `37:§3.2` reconciles them, but a reader who lands on 12 or 33 will not find the NPC
`EyeAndHeadAnimator` correction. Correction (integrator): add "For the NPC-only `EyeAndHeadAnimator` and the
no-viseme inventory, see [37-avatar-animation-and-face-tracking.md] §2.3/§3." to 12 §9.3 and 33 §2.8/§5.
Do not edit 12/33 content otherwise.

**P3-16 — Doc 37 is not routed.** It appears in `RESEARCH_BACKLOG.yml:11` but not in `README.md`,
`ENTRYPOINT.md`, `AGENTS.md`, or `FAQ.md`, and the bundle `ORDER`/publish list was not checked in.
Correction (integrator): add the route, bundle order entry, and status counts as part of publication.

**P3-17 — The class does not carry `[OriginalName]`.** `37:155` says the projection "carries
`[OriginalName("Assembly-CSharp.dll", "", "EyeAndHeadAnimator")]`"; `eyeanim.cs:13` has no attribute on the
class, and the assembly/namespace triple is in the static constructor `:2479`
(`GetIl2CppClass("Assembly-CSharp.dll","RealisticEyeMovements","EyeAndHeadAnimator")`). Nested enums do carry
`[OriginalName]`. Correction: say the projection is registered from that triple at `:2479`, or move the
attribute claim to the nested enums.

**P3-18 — Fusion `ClearJaw` fires on distance/mute, not "when the source stops".** `37:548` says
`UpdateVoiceSource` calls `ClearJaw()` "when the source stops". `fusion/all.cs:32848-32856` computes
`flag = distanceSqr > MaxMicrophoneDistance * MaxMicrophoneDistance * 1.2f`, mutes the source, and clears the
jaw only in that branch. Correction: "when the source is beyond the max microphone distance (muted)".

**P3-19 (reclassified from withdrawn P2-1) — the projection enums were labelled "private" and cited from
the Extended dummy.** Original doc `37:165-167` said "private `HeadControl` … [src: ext/…:7-35]". The
projection declares `HeadControl`, `HeadTweenMethod`, `BlinkState`, `HeadSpeed`, `EyeDelay`, `LookTarget`
and `FaceLookTarget` **`public`** (`_research/eyeanim.cs:15-75`); the dummy does keep them private
(`ext/…/EyeAndHeadAnimator.cs:9-52`). The values themselves were correct. Correction: cite the projection
for the surface and note that Il2CppInterop drops the original accessibility. Fixed in the current doc at
`37:172-177`.

## Post-fix recheck (2026-12-12)

Re-read the current `37-avatar-animation-and-face-tracking.md` (731 lines) and doc 36 after the fixer's
edits. No doc was modified for this recheck. All statuses below are against the current files.

| Finding | Status | Evidence in current doc |
|---|---|---|
| P0-1 PII | **pass** | No Windows username, profile path (`C:\Users\<USER>`), drive-specific game path (`N:\<BONELAB_INSTALL>`), `%USERPROFILE%`, email, or Steam ID in 37. Verification notes use `<SDK>` / `<BONELAB_INSTALL>` at `:665-674`. |
| P2-1 | **withdrawn** | Reclassified P3-19; see correction note. |
| P2-2 one consumer | **pass** | `:28` now "one type outside the `RealisticEyeMovements` package"; `:207-235` names `LookTargetController`/`ControlData` and keeps the "player path never attaches" conclusion. |
| P2-3 `UserLibs` | **pass** | `:378-384` references the assemblies from `<BONELAB_INSTALL>/MelonLoader/Il2CppAssemblies` and says "never copied into `UserLibs/`". |
| P2-4 `ArtOffsets` count | **pass** | `:83` now "(51 members)", citation `:1024-1076`. Matches the 51 static-ctor fields. |
| P2-5 `JawEllipseZ` gotcha | **pass** | `:634-641` now correctly separates `_headEllipseZ` ("Forehead Z Fwd") from `_jawEllipseZ` ("Jaw Z Fwd") with `Avatar.cs:606,610`. |
| P3-1 CritDamp citation | **pass** | `:163-165` splits the class list from the `CritDampTweenQuaternion.cs:12,99` struct citation. |
| P3-2 OnAnimatorIK | **pass** | `:210` cites `eyeanim.cs:3146,3272`. |
| P3-3 finger range | **pass** | `:82` cites `2550-2595`. |
| P3-4 `lookTarget` visibility | **pass** | `:187` says "serialized `LookTarget`; the interop projection exposes a public property". |
| P3-5 viseme grep wording | **pass** | `:267-269` separates the no-match `viseme\|lipsync\|phoneme\|arkit` query from the actual inventory pattern. |
| P3-6 "three booleans" | **pass** | `:335-339` says "single `requiredBonesOrRefsMissing` flag", notes the scene-instance condition. |
| P3-7 placement citation | **pass** | `:347-350` attributes the placement wording to the HelpBox (`AvatarEditor.cs:542-545`) and the "in case…" text to `Avatar.cs:22`. |
| P3-8 stale `14-code-recipes` label | **pass** | Labels at `:385,729` are now `14-code-mod-recipes.md`; target resolves. |
| P3-9 compile-shaped claim | **pass** | `:378-381` limits "compile-shaped" to §5.1/§5.3 and calls §5.2(b) a method fragment. |
| P3-10 TL;DR inference | **pass** | `:34` marks the baked-`AnimationClip` reading `[INFERENCE]`. |
| P3-11 `_research` portability | **pass (closed)** | `:699-708` now names the actual `ilspycmd -p`/`-t`/`-l c` runs over `Assembly-CSharp.dll`, `Il2CppSLZ.Marrow.dll` and `LabFusion.dll`, lists the artifacts they reproduce, marks line ranges decompiler-run-specific, and points to `RESEARCH_REPRO.md` for versions/reruns. The earlier overclaim is gone. |
| P3-12 2,084 types | **pass** | `:214` says "2,084 classes; the `ilspycmd -l c` listing omits structs"; `:676` "2,084 classes". |
| P3-13 mirror range | **pass** | `:578` cites `fusion/all.cs:28868-28881`. |
| P3-14 doc 36 Patch 5 | **pass** | `36:118-125` now cites the Patch 5 changelog link on GridWalls, Avatar Surface Data, Mod.io Connect, and RigManager. |
| P3-15 12/33 backlinks | **fail** | `rg "37-avatar" 12-… 33-…` → no matches. Integrator must add the cross-links; no doc-37 change needed. |
| P3-16 routing | **fail** | 37 appears only in `RESEARCH_BACKLOG.yml:11`; still absent from `README.md`, `ENTRYPOINT.md`, `AGENTS.md`, `FAQ.md` (and bundle order not checked in). Integrator action. |
| P3-17 `[OriginalName]` | **pass** | `:159` says the class carries none and only the nested enums do, citing `eyeanim.cs:13,2479`. |
| P3-18 `ClearJaw` trigger | **pass** | `:574-575` says "beyond the max microphone distance (muted)". |
| P3-19 enum visibility | **pass** | `:172-177` lists the correct four-value `HeadControl` and other enums, says the projection declares them public, and separates the Extended dummy's private declarations. |

No P0/P1/P2 remains. P3-11 is closed; the two open items are the integrator P3s (P3-15 backlinks,
P3-16 routing). Doc 37 is content-ready for integration once those are applied or explicitly accepted.

## Doc 36 P3 recheck

| Audit finding | Applied? | Evidence in current doc |
|---|---|---|
| F1 — Patch 4 press-only claims | **yes** | `36:85` limits summaries to official/SDK facts and labels press items; `:101` uses the official "18 months" phrase; `:107` labels Quest 3 work "Press-reported … not stated in the official notes" with the Road to VR link; `:206` attributes "first major update" to press and cites Road to VR. |
| F2 — Patch 1/2 build IDs | **yes** | `:38` `9764158` + SteamDB link; `:39` `9979078` + SteamDB link; `:210` limits the "sparse" statement to Patch 4; `:225` keeps Patch 4 `[UNVERIFIED]`. |
| F3 — §5 provenance | **yes** | `:144` column renamed "SDK + paired-update highlights († = game/Backlot source, not in the SDK release body)"; `:147` `GridWalls†`, `RigManager move†`; `:148` `Plug&Socket pass†`, `VFX changes†`; `:151` split SDK vs game/Backlot sources with Patch 5/6 links; `:154` narrows the pairing claim to 1.1.0 explicit / 0.6.0 and 1.2.0 date-only. |

No date, build ID, or SDK pairing changed: launch 2022-09-29; P1 2022-10-20 / 9764158; P2 2022-11-21 /
9979078; P3 beta 2023-02-22 / 10606174; P4 2024-06-07; P5 2024-07-18 / 13970975; P6 2024-08-27 / 15443078;
hotfix 2024-10-31 / 16240753; live 1.744.58126; SDK 0.6.0 / 1.1.0 / 1.2.0 / 1.2.1 dates unchanged.
Follow-up P3-14 (Patch 5 subsection citation) is also fixed: `36:118-125` now cites the Patch 5 announcement on the game/Backlot bullets. No residual from F1/F2/F3.

## Cross-doc reconciliation

- `12:535-537` (§9.2): no SDK/runtime blendshape driver — consistent with `37:§3.2`.
- `12:539-541` (§9.3): no required/validated eye-tracking component — true for the player avatar; 37 §2.3
  adds the NPC animator. No contradiction. Missing backlink = P3-15.
- `33:76,161`: no avatar-system shape/viseme driver; VRChat visemes will not work — consistent.
- `34:107-110,124`: `eyeHeight`/`PrecomputeAvatar` surface — consistent.
- `35:304-320,388-392`: blendshape memory/diet — 37 links rather than duplicating; consistent.

## Unresolved / `[UNVERIFIED]`

- Whether SLZ's built-in avatar **prefabs** carry `EyeAndHeadAnimator` (asset data, requires a UnityPy
  MonoBehaviour scan). 37 marks it `[UNVERIFIED]`; not resolved here.
- Eyelid **blendshape** write path: `ControlData` declares index/name/weights, but the native body is
  stripped. 37's `[INFERENCE]` is appropriate.
- Whether `SubBehaviourFaceanim` plays a clip or writes weights per `FaceEvent.animIndex`; no body.
- Whether `_eyeLfLocal` is recomputed after a scale/swap.
- Eye-animator per-frame cost (no profile).
- Patch 4 public build ID (still unknown; doc 36 is correct to leave it).
- Doc 37 is still unpublished (absent from the clone). The P0 redaction is done; remaining
  publication actions are P3-15 (backlinks) and P3-16 (routing/bundle).

## Method notes

- Re-ran `python _research/validate_citations.py`: 1,839 citations across 49 docs, exit 0 (includes the 44
  `[src:]`/`[wiki:]` citations in doc 37).
- Checked all local citations in doc 37 for file existence and line range: 84/84 at first pass;
  89/89 in the current post-fix doc.
- Counted `ArtOffsets`/`ArtTransforms`/`PoseOffsets` fields by parsing the static constructors in
  `_research/avpre/Avatar.game.cs` (51 / 55 / 19).
- Re-ran the consumer scan: `rg -l "EyeAndHeadAnimator" _research/acs-full` → 5 files; zero matches in
  `Avatar.game.cs`, `rigmanager.cs`, and `fusion/all.cs`.
- Re-ran the absence scan: `rg -il "viseme|lipsync|phoneme|arkit"` over `_research/acs-full` and the
  Extended tree → none; `rg -l "SetBlendShapeWeight|GetBlendShapeIndex"` → none (expected for IL2CPP stubs,
  not used as evidence of absence by itself).
- SHA-256 compared `Avatar.cs` in SDK 1.2.0 and 1.2.1: identical.
- No Unity Editor, no BONELAB launch, no audited doc edited.
