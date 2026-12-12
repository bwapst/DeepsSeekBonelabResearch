# Audit — `40-npc-model-and-audio-replacement.md` (wave 2026-12-12-custom-npc-donor-ai)

Independent verification, 2026-12-12. Read-only: the audited doc was not edited. No Unity Editor, no
BONELAB run, no audio playback.

Sources re-derived from scratch (not from the writer's `_research/*_mb.json` dumps, though the writer's
dumps were read afterwards only to explain a count discrepancy):

- Shipped bundles `nullbody.bundle`, `ford.bundle`, `nullbodyagent.bundle` under
  `<BONELAB_INSTALL>\BONELAB_Steam_Windows64_Data\StreamingAssets\aa\StandaloneWindows64\bonelabcontent_spawnables_assets_spawnable\`,
  UnityPy **1.25.4**, typetrees only (no `read()` asset extraction, install untouched).
- IL2CPP interop decompiles: `_research/tmpav/Il2CppSLZ.Marrow.decompiled.cs`,
  `_research/acs-full/Il2CppPuppetMasta/{BehaviourPowerLegs,BehaviourHead}.cs`,
  `_research/acs-full/Il2CppSLZ.Bonelab/NPCFaceAudio.cs`, `_research/NPCFaceAudio.cs`.
- Extended dummy/facsimile tree `<USER>\marrow-research\extended` (`MarrowSDKExt`,
  `Marrow-ExtendedSDK-MAINTAINED`, `Marrow-ExtendedSDK-PATCH-2`).
- Cross-docs 18, 37, 39, 05b §6, 32 §2.1/§6.2; wave manifest; `_research/validate_citations.py`.

## Verdict

**0 P0, 0 P1, 7 P2 (5 in doc 40, 2 for doc 18's owner), 12 P3.**

The doc's spine survives: the three-hierarchy model (target rig / `Physics` ragdoll / render rig), the
measured 17-muscle **array order** and per-muscle target bones, `targetRoot` pointing at
`brettEnemy@neutral`, `humanoidConfig = null`, 4 Null-Body LODs with 83/66/64/64 `SkinnedMeshRenderer`
bones aligned to a `SkinnedBoneRebind.bones` array of physics bodies, the two-Animator split
(local avatar + external controller vs. no controller), the one-AudioSource inventory
(`AiRig/BehaviourPowerLegs/ImpactSrc`, spatialize off, 1–500 m, logarithmic), the `SubBehaviourSfx`
16+3 clip fields with `private [SerializeField] float pitchMultiplier`, the nine private face banks,
`faceAnimEnabled` false/false/true for Null Body / Agent / Ford, `NPCFaceAudio` absent from all three
prefabs, and the 149-MonoBehaviour / 263-Transform / 118-typetree-entry counts.

The P2s are all "over-generalised from Null Body" errors plus two doc-18 contradictions. The doc's own
`[INFERENCE]`/`[UNVERIFIED]` discipline is good: every place it reasons past the typetree it says so.

| Severity | Count | Where |
|---|---:|---|
| P0 | 0 | — |
| P1 | 0 | — |
| P2 | 5 | doc 40 §1.2, §2.2, §6.3, §7.2, §7.2–7.4 |
| P2 (cross-doc) | 2 | doc 18 §2.2 + TL;DR — owner is doc 18, not this doc |
| P3 | 12 | see below |

**Post-fix recheck, second pass (2026-12-12): 0 P0, 0 P1, 0 P2, 1 P3 open (non-blocking).** All 7
original P2, all 12 P3, and the new **P2-8** are applied and verified. The one open P3 is a wording hedge
on the `Poolee` identification (see P3-13). `python _research/validate_citations.py` → exit 0, **1987**
citations / 52 docs.

## Post-fix recheck

Read-only re-verification of the applied edits against the same typetrees; no doc was edited.

| Finding | Applied? | Evidence in current text |
|---|---|---|
| P2-1 per-muscle `props` | **pass** | §1.2 now carries the full 17-row `props` table; every row (groups 0/1/2/3/4/5/6, `muscleWeight` 1.0→0.75/0.5/0.3/0.2/0.1, dampers 0.7/1.0, `mapPosition` 0/1, `ignoredMuscleIndexs` 4,5 / 4,5,6 / 5,6 / 0, `Jaw_M.mappingWeight 0.0`) matches the typetree verbatim; retarget advice is "copy each donor `Muscle.props` verbatim" and explicitly warns the jaw is unmapped. |
| P2-2 Ford shapes | **pass** | §1.5 row "Blendshapes: 43 on face LOD0, 0 on the other 23 renderers"; §2.2 constraint row retitled "No blendshape dependency **on Null Body / Null Body Agent**" with the Ford caveat and `[INFERENCE]` on the driver; §1.3's "no-blendshape body" sentence stays inside the Null Body materials paragraph. |
| P2-3 Ford `rebindBone` | **pass** | §1.5 row with `rebindBone[75]/[76]` → `Head_M/skn_headTop/skn_eye_L|R`; §7.2 inline comment; open question rewritten to "set on Ford's eye bones only". |
| P2-4 two `_mouthSource` fields | **pass** | §6.1 cites both facsimiles (`SubBehaviourSfx.cs:48-55`, `SubBehaviourFaceanim.cs:61-63`); §6.3 "**both** … declare a private `_mouthSource`", ownership `[UNVERIFIED]`, doc 37 §3.1 attribution noted; §6.5 table repeats `[UNVERIFIED]`. |
| P2-5 snippet usings | **pass** | §7 preamble promises per-block usings; §7.2 has `UnityEngine` + PuppetMasta; §7.3 has `UnityEngine` + interop arrays + AI/PuppetMasta; §7.4 has `UnityEngine` + `Il2CppPuppetMasta` + `Il2CppSLZ.Bonelab`. `legs.sfx` still resolves via `BehaviourBase.sfx`; `eyeTran` via `BehaviourBaseNav`. |
| P2-6 doc-18 muscle order | **pass** | 18 §2.2 now states the array is asset data, prints the measured `0 Root_M … 16 Jaw_M` order, notes `Physics` has `Root_M` as its only child, and interprets "legs-first" as indices 1–6; the old wrong list and the "Legs-first muscle order" fix-row are gone. |
| P2-7 doc-18 Animator wording | **pass** | 18 TL;DR: "the humanoid Animator drives the animated *target rig* … the visible skin is rebound from the `Physics` ragdoll bodies by `SkinnedBoneRebind`, so the mesh follows physics, not the Animator"; diagram now labels `char_voidNullmen (Animator with no controller)` and puts the `LODGroup` on the target rig. |
| P3-1 … P3-12 | **all pass** | legs 1–6 wording (§1.2); `bones[0]` authored-root note (§1.3); four IK solvers (§1.4); `LODFadeMode.None` + fadeTransitionWidth 0 (§5.1); 114-serialized/118-entry and 18/22 + 13/17 convention (§4.2, §7.4); `rootBone` as a parameter plus both shipped patterns (§2.2 table, §7.1, §8); all eight citation ranges corrected and re-checked against the files (`SubBehaviourSfx.cs:7-53/48-55/65-135`, `SubBehaviourFaceanim.cs:30-59/11-28/96-154`, `FootstepSFX.cs:9-21`, `EyeAndHeadAnimator.cs:1-15`); doc-37 duplication removed (4 fields + pointer); `NPCFaceAudio` now `[game: Assembly-CSharp.dll → NPCFaceAudio]`; native-private vs interop-public wording in §2.2/§7.2; doc-18 diagram/label; TL;DR rebind mechanism marked `[INFERENCE]`. The new `LookTargetController.cs:17-49` citation was checked: it contains `pointsOfInterest` … `keepTargetEvenWhenLost`. |

### P2-8 (was open; **closed** on recheck) — doc 40 called the root damage component `Health`; it is `VisualDamageController`
Not in my first pass — I verified the field set (`Renderers`, `meshScaleFactor`, `hitScaleFactor`) and
accepted the writer's class name. Doc 18's fix proved the class question matters.

- Measured: the root GameObject of **all three** donor prefabs carries exactly **one** 7-key MonoBehaviour
  with `Renderers` (len 4), `meshScaleFactor`, `hitScaleFactor` — the exact public field list of
  `SLZ.Marrow.Combat.VisualDamageController`
  (`ext/MarrowSDKExt/.../Combat/VisualDamageController.cs:96-102`). No MonoBehaviour in any of the three
  bundles has `max_Health`, `curr_Health`, or `healthMode`; there is **no** `Health` component on the
  root (a `Health` would carry the health/stun fields, not 3).
- Doc 40 locations to fix: **69** (§1 table lists `Health` among the 6 root MBs — replace with
  `VisualDamageController`, and the row role "AI/health/entity root" → "AI/damage/entity root"),
  **336** (§2.3 `Health.Renderers[]`), **517** (§5.3 "`Health.Renderers[]` on the root is what the damage
  system flashes"), **800** (failure row "`Health.Renderers[]`/culling disagree").
- Exact correction: `VisualDamageController.Renderers[]`, same advice (re-point it at your renderers).
  Optionally say once: "NPC hit points are the behaviour's `SubBehaviourHealth`, not a root `Health`
  (doc 18 §2.3)" so the two docs agree.
- **Recheck: closed.** All four sites now read `VisualDamageController` (:69 root row, :336 key table,
  :517 materials note, :801 failure row); :69/:517 also add "NPC HP is the behaviour's inline
  `SubBehaviourHealth`, not a root `Health`". No `Health`-shaped component remains claimed anywhere in
  doc 40.

### P3-13 (new, open, non-blocking) — the sixth root MonoBehaviour is *identified* as `Poolee`, not proven
:69 now names all six root MBs and replaces the old safe hedge ("+ one with no serialized fields") with
`Poolee`. The typetree supports it (that MB has zero serialized keys, and `Poolee`'s state is runtime-only
— `_cache`/`_isInPool`/`_poolables`/delegates, `_research/poolee.cs:17-33`), and doc 39 already asserts
`Poolee` on the root, but the class name cannot be resolved from the bundle alone: its `m_Script` is an
external PPtr (`1:-…`) and the bundle exposes no MonoScript/externals table, so GUID→
class resolution would need the Addressables catalog or the dependency bundle (not done). Suggest
`Poolee` `[INFERENCE]`, or restore "one with no serialized fields (the Poolee, `[INFERENCE]`)".

## Verification matrix

Everything below was re-measured, not accepted from the writer.

| # | Claim (doc line) | Re-derived evidence | Result |
|---:|---|---|---|
| 1 | Null Body totals: 263 GOs/Transforms, 149 MB, 2 Animators, 1 Avatar, 1 LODGroup, 1 AudioSource, 4 SMR, 1 MeshFilter/MeshRenderer (72–78) | UnityPy type counter on `nullbody.bundle` → identical set | pass |
| 2 | Root has 6 MBs: `InteractableHostManager`, `AgentLinkControl`, `AIBrain`, `MarrowEntity`, `Health` + one field-less (71) | root GO component list = Transform + exactly those 6 MBs; the 6th typetree has only the 4 base keys | pass |
| 3 | `Muscle.target` set = target-rig bones; `targetRoot = brettEnemy@neutral`; `humanoidConfig = null` (81–118) | indices 0–16 → `ROOTSHJnt`, `l_Leg_*`, `r_Leg_*`, `Spine_01/02`, `Spine_Top`, `Neck_01/Neck_Top`, `*_Arm_Clavicle/Shoulder/Elbow_Curve/Hand_1`, `Head_JawSHJnt`; all 17 under `NullBody/brettEnemy@neutral`; `humanoidConfig.m_PathID = 0` | pass |
| 4 | Muscle array order table, 17 rows (96–118) | exact match, row for row | **pass** (this is the doc-18 contradiction; see P2-6) |
| 5 | Every `Muscle.props` is "mappingWeight 1, muscleWeight 1, muscleDamper 0.7, group 0" (124) | only `Root_M` matches; 16 of 17 differ (groups 0–6, muscleWeight 1.0→0.1, damper 0.7/1.0, `mapPosition` 0/1, non-empty `ignoredMuscleIndexs`; `Jaw_M` `mappingWeight = 0.0`) | **fail — P2-1** |
| 6 | Both Animators' identity: target rig = local avatar + external controller `m_FileID 73`, rootMotion false, culling 0; render rig = external avatar `m_FileID 8`, controller none, rootMotion true, culling 1 (83–90) | typetrees match exactly (`73:…`, `0:0`) | pass |
| 7 | `char_voidNullmen` SMR `m_RootBone` already `brettEnemy@neutral/SHJntGrp/MAINSHJnt` (89) | all four LODs: `m_RootBone` = that transform | pass |
| 8 | SMR bones 83/66/64/64, rebind bones 83/66/64/64, `rebindBone` true = 0, meshes null (139–147) | exact (per-LOD), Null Body only | pass |
| 9 | SMR `m_Bones` point at authored `char_voidNullmen/SHJntGrp/...`; component `bones` point at physics bodies (152–156) | SMR bones 100 % under `char_voidNullmen/SHJntGrp`; component bones 82/83 physics on LOD0, 100 % on LOD1–3; **LOD0 bone[0] is `char_voidNullmen/SHJntGrp/MAINSHJnt`** | pass, with P3-2 |
| 10 | "all-false, null meshes" as the vanilla `SkinnedBoneRebind` shape; open question "all-false/null on every vanilla LOD" (712, 767) | Null Body: true. Ford: `brett_face` LOD0 has `rebindBone[75]=rebindBone[76]=true` → `Physics/.../Head_M/skn_headTop/skn_eye_L|R`; 23 other Ford renderers all false | **fail — P2-3** |
| 11 | One material per LOD on Null Body, external `m_FileID 7`; meshes external `m_FileID 8` (163–164) | one material slot, `(7, …)`; meshes `m_FileID 8` | pass |
| 12 | Avatar: 24 humanoid bones incl. both eyes, no jaw, 139 skeleton nodes, arm/leg stretch 0.05 (167–180) | exact list, `LeftEye←l_Eye_01SHJnt`, `RightEye←r_Eye_01SHJnt`, no jaw entry, 139 nodes, 0.05/0.05 | pass |
| 13 | FinalIK-family solvers on `r_Leg_HipSHJnt` + the two `_Arm_ShoulderSHJnt` joints (180–182) | **four** components: `l_Leg_HipSHJnt`, `r_Leg_HipSHJnt`, `l_Arm_ShoulderSHJnt`, `r_Arm_ShoulderSHJnt`; fields `fixTransforms`/`animator`/`solver` | pass, undercount — P3-3 |
| 14 | Ford layout: renderers under `brettEnemy@neutral/geoGrp`, authored skin skeleton `brettEnemy@neutral/Brett@neutral_LODs/SHJntGrp`, 6 meshes × 4 LODs, 87 bones, physics `m_RootBone` (`Root_M`/`Head_M`/`R_Hand_2`/`L_Hand_2`), LOD 0.60/0.40/0.15/0.00526, controller in-bundle, `faceAnimEnabled=true` (186–206) | 24 SMRs (6 per LOD), all 87 bones, root bones as stated, thresholds exact, `m_Controller` `0:…`, faceAnimEnabled 1 | pass |
| 15 | Ford's meshes are "body, face, hairCap, hairCards, l_hand, r_hand" (191) | object names `brett_body|face|hairCap|hairCards|l_hand|r_hand` | pass |
| 16 | Vanilla NPC bodies have 0 blendshapes / no blendshape dependency (271) | Null Body 0 on all four; **Ford `brett_face` LOD0 = 43 shapes** | **fail — P2-2** |
| 17 | `Muscle` field list incl. `marrowJoint`/`marrowBody`, `props`, `parentIndexes` (216) | facsimile `Muscle.cs:77-116` matches; note asset stores `parentIndexes`/`childIndexes` empty on all 17 | pass |
| 18 | Eye animator on target rig, 22 typetree fields; look-target 17; `eyeTran` = `Physics/…/Head_M/EyeTran`; `mouthTran` = `Physics/…/Head_M/Jaw_M` (357–370) | both components present on `brettEnemy@neutral` with 22/17 keys; `eyeTran` and `mouthTran` paths exact | pass (count convention — P3-5) |
| 19 | `SubBehaviourFaceanim` shape/banks/API; `FaceEvent{clip,triggerIndex,animIndex}`; `TriggerIndex` 0–5; banks 9/0/3/3/7/6/3/0/0 identical on all three donors (392–418) | typetree of faceAnim = exactly those 11 keys; `greetings[0] = {clip 34:…, triggerIndex 0, animIndex 0}`; counts identical on nullbody/ford/nullbodyagent | pass |
| 20 | `faceAnimEnabled` false/nullbody+agent, true/ford; banks private `[SerializeField]`; `SetEventLines` the only public bank setter (416, 437–439) | flag values as stated; facsimile `SubBehaviourFaceanim.cs:34-59` all nine banks `[SerializeField] private`; only `SetEventLines(FaceEvent[])` writes a bank | pass |
| 21 | `NPCFaceAudio : SpawnDecorator`, `aiBrain`, `powerLegBehaviour`, `TriggerGreeting(int=-1)`, `TriggerGesture(int)`, `OnSpawn(GameObject)`; not on any of the three prefabs (424–429) | interop `Il2CppSLZ.Bonelab.NPCFaceAudio : SpawnDecorator` with those members; 0/149 MBs in nullbody carry `aiBrain`/`powerLegBehaviour` | pass |
| 22 | Exactly one AudioSource in each donor prefab, path `AiRig/BehaviourPowerLegs/ImpactSrc`, no mixer group, null clip, spatialize off, min 1 / max 500, rolloff 0, priority 128 (466–482) | identical on all three bundles | pass |
| 23 | `SubBehaviourSfx`: 16 banks + 3 loops + `pitchMultiplier` + `impactSource`; measured bank counts incl. Ford all-zero voice (489–524) | 21 keys exactly; counts (3,1,1,1,1,3,3,0,0,0,3,4,0,4,3,3) and Ford (…,0,0,0,0,4,4,3,3); `pitchMultiplier 1.0` ×3; loops null | pass |
| 24 | Behaviour object carries `sfx`, `faceAnim`, `eyeTran`, `locoState` in one typetree (119 keys worth) (717–721) | typetree has all four; 118 entries total (114 excluding the 4 MB base keys) | pass on names; see P3-5 for "114 fields" |
| 25 | `FootstepSFX` on `AiRig/NeutralRoot/FootstepSfx`, walk/run concrete + overrides + `volumeMult`, no serialized `outputMixer` (507, 547–551) | 9 keys: `walkConcrete`, `runConcrete`, `walkOverride`, `runOverride`, `volumeMult` + 4 base; no `outputMixer` key | pass |
| 26 | A root damage component with `Renderers[]` + `meshScaleFactor` + `hitScaleFactor`; `AgentLinkControl` 54 entries / 50 beyond base; `headRB`/`leftHandRB`/…/`allRBs`/`*Joint` names (303, 287) | the 7-key root MB is 4 base + those three fields, `Renderers` len 4; AgentLinkControl = 54 keys, 50 non-base, all quoted names present | pass on the field set — **class is `VisualDamageController`, not `Health`; see P2-8** |
| 27 | `SkinnedBoneRebind` = 5 serialized fields + `Awake()`/`RebindTool()` (148–150) | interop: 5 field infos, exactly `NativeMethodInfoPtr_Awake_Private_Void_0` / `RebindTool_Private_Void_0` | pass (**but** interop wrappers are public — P3-10) |
| 28 | LODGroup on `…/Spine_02SHJnt`, thresholds 0.30/0.03/0.003/0.0003, fade 0, size 1.7775, loc ≈ (0.00003, 0.8586, 0.0221) (444–451) | exact for Null Body; Ford's group is `…/Spine_02SHJnt` too | pass (fade label — P3-4) |
| 29 | `SingleBehaviour` code blocks are compile-shaped, not compiled (§7) | §7.1 has all usings; §7.2/§7.3 are fragments missing `UnityEngine`; §7.4 has no usings | **fail — P2-5** |
| 30 | `[src:]` citations resolve | `python _research/validate_citations.py` → exit 0, 1981 citations / 52 docs, doc 40 included | pass (ranges — P3-7) |

## Findings

### P2-1 — §1.2: the per-muscle `props` are heterogeneous, not a uniform template
**Doc 40:124** — "each `Muscle.props` is authored explicitly (`mappingWeight 1`, `muscleWeight 1`,
`muscleDamper 0.7`, `group 0`)." That is true of `Root_M` only. Measured (nullbody, verbatim):

| # | muscle | group | mappingWeight | muscleWeight | muscleDamper | mapPosition | ignoredMuscleIndexs |
|---:|---|---:|---:|---:|---:|---:|---|
| 0 | Root_M | 0 | 1.0 | 1.0 | 0.7 | 0 | — |
| 1 | Hip_L | 5 | 1.0 | 1.0 | 1.0 | 0 | 4,5 |
| 2 | Knee_L | 5 | 1.0 | 1.0 | 1.0 | 0 | 4,5,6 |
| 3 | Ankle_L | 6 | 1.0 | 1.0 | 1.0 | 0 | 5,6 |
| 4-6 | Hip_R/Knee_R/Ankle_R | 5/5/6 | 1.0 | 1.0 | 1.0 | 0 | — |
| 7 | Spine_M | 1 | 1.0 | 0.75 | 1.0 | 0 | — |
| 8 | Chest_M | 1 | 1.0 | 0.75 | 1.0 | 0 | 0 |
| 9 | Head_M | 2 | 1.0 | 0.5 | 1.0 | 1 | — |
| 10/13 | Shoulder_L/R | 3 | 1.0 | 0.3 | 1.0 | 1 | — |
| 11/14 | Elbow_L/R | 3 | 1.0 | 0.2 | 1.0 | 0 | — |
| 12/15 | Wrist_L/R | 4 | 1.0 | 0.1 | 1.0 | 0 | — |
| 16 | Jaw_M | 2 | **0.0** | 1.0 | 1.0 | 0 | — |

Why it matters: the doc's next sentence tells a retargeter to "edit all 17 entries" — a reader who
copies one `props` template destroys the leg/arm/head weight gradient, and `Jaw_M.mappingWeight = 0.0`
means the jaw is *unmapped* in vanilla: any "the jaw follows `Head_JawSHJnt`" expectation is wrong until
that weight is raised. `mapPosition` is 1 on `Head_M` and both shoulders, `ignoredMuscleIndexs` is
non-empty on four muscles (IK/internal-collision grouping), and the `group` values (0,1,2,3,4,5,6) look
humanoid-derived, so "authored explicitly, no humanoid table" should be softened to "the mapping is
baked into `props`; the table itself is gone".

**Exact correction:** replace the parenthetical with "`props` is **per muscle** (only `Root_M` is
`group 0 / weight 1 / damper 0.7`): groups 0–6, `muscleWeight` 1.0→0.1 from root to wrist,
`muscleDamper` 0.7–1.0, `mapPosition` 0/1, `ignoredMuscleIndexs` set on Hip/Knee/Ankle_L and Chest, and
`Jaw_M.mappingWeight = 0.0` (unmapped in vanilla). Copy each donor `Muscle.props` verbatim instead of
synthesising them, and raise `Jaw_M.props.mappingWeight` only if you want jaw tracking."

### P2-2 — §2.2: "vanilla bodies have 0 shapes" is false for Ford
**Doc 40:271** (constraint table, "No blendshape dependency | Vanilla bodies have 0 shapes; nothing in the
NPC path writes weights | doc 37 §3.1"). Measured: Null Body and Null Body Agent really have 0
`m_BlendShapeWeights` on all LODs, but **Ford's `brett_face` LOD0 SkinnedMeshRenderer has 43 blendshape
weights** (the other Ford LODs and all other Ford parts have 0). Doc 37 §3.1 is about the *player*
avatar and does not prove the NPC face path writes weights; doc 37's own table lists
`PuppetMasta.SubBehaviourFaceanim` as the "NPC face/voice driver" with `_animator`/`_faceAnimNorm`, i.e.
a mechanism that could drive shapes through clips.

**Exact correction:** scope the row to the Null-Body-family donor and add the Ford caveat: "Null Body /
Null Body Agent bodies have 0 shapes; Ford's LOD0 face mesh has 43. Keep Ford's face mesh (or reproduce
its shape names) if you want its facial animation; a shape-less replacement face loses it. `[INFERENCE]`
for the exact driver." Optionally note it in §1.5's Ford column so the layout table and the constraint
table agree.

### P2-3 — §7.2 + Open questions: `rebindBone` is used by shipped content, not an editor-only leftover
**Doc 40:712** ("all false, as in vanilla") and **doc 40:767** ("All-false/ null on every vanilla LOD
suggests they are editor-time options"). Null Body is all-false; **Ford is not**: its LOD0 `brett_face`
`SkinnedBoneRebind` sets `rebindBone[75]` and `[76]` true, and those indices map to
`Physics/.../Head_M/skn_headTop/skn_eye_L` and `.../skn_eye_R` (the other 23 Ford renderers are
all-false). So the flag has a real shipped use — rebinding the two eye bones — and the "editor-time
option" guess in the open question is wrong.

**Exact correction:** in §7.2 change the comment to "mirror Null Body's values (all false); Ford's face
renderer ships two `true` entries (eye bones), so do not assume the array is ignored." In §1.5 add a
`rebindBone` row (Null Body 0/0/0/0; Ford 2 on face LOD0, 0 elsewhere). Replace the open-question bullet
with: "`rebindBone` is set on Ford's eye bones only; what `RebindTool()` does differently for a `true`
entry (orientation? bind-pose override?) is still opaque." This keeps the doc's honest `[UNVERIFIED]`
without contradicting its own data.

### P2-4 — §6.3: two classes declare a private mouth `AudioSource`; ownership is not established
**Doc 40:555** — "**Voice/mouth** — `SubBehaviourSfx` owns its own `_mouthSource` … and a `_loopSource`."
`SubBehaviourSfx` does declare `_mouthSource` (`SubBehaviourSfx.cs:51`) and `_loopSource` (`:55`), but
`SubBehaviourFaceanim` declares its **own** `private AudioSource _mouthSource` plus `private Animator
_animator` (`SubBehaviourFaceanim.cs:61-63`), and doc 37 §3.1's type table attributes `_mouthSource` to
`SubBehaviourFaceanim`. Since the face banks are `AudioClip`s and `FaceSetup(int, float, FaceEvent)`
exists on the faceanim class, the actor that plays face lines is at least as likely to be faceanim. The
doc's §6.5 table then builds a "three layers" story on the single-owner assumption.

**Exact correction:** "Both `SubBehaviourSfx` and `SubBehaviourFaceanim` declare a private
`_mouthSource` (facsimile `SubBehaviourSfx.cs:51`, `SubBehaviourFaceanim.cs:61`); neither is serialized,
so which source plays barks vs face lines is not visible in metadata (`[UNVERIFIED]`). Practically, do
not assume a single voice source: retarget `mouthTran`/`faceAnimEnabled`, replace both banks, and test."
Cross-check with doc 37 §3.1 so the two docs agree.

### P2-5 — §7.2–§7.4: the three snippets do not compile as pasted (missing `using` directives)
§7.1 is complete (`UnityEngine`, MelonLoader, Il2Cpp interop arrays, AI, PuppetMasta). §7.2 (line 655)
has only `using Il2CppSLZ.Marrow.PuppetMasta;` but its body uses `GameObject`, `SkinnedMeshRenderer`,
`Transform` → needs `using UnityEngine;`. §7.3 (line 676) uses `GameObject` and `AudioClip` and omits
`using UnityEngine;`. §7.4 (line 701) has **no** using directives at all and uses `Transform`,
`BehaviourPowerLegs` (`Il2CppPuppetMasta`), and `Il2CppSLZ.Bonelab.NPCFaceAudio`. Every member
name in all four blocks was checked against the interop and is real (`sfx` resolves via
`SLZ.Marrow.PuppetMasta.BehaviourBase.sfx`, `eyeTran`/`locoState` via `BehaviourBaseNav`,
`faceAnim` via `PuppetMasta.BehaviourPowerLegs:745`), so this is a packaging defect, not an invented API.

**Exact correction:** add `using UnityEngine;` to §7.2 and §7.3, and to §7.4 add `using UnityEngine;`,
`using Il2CppPuppetMasta;`, `using Il2CppSLZ.Bonelab;` (drop the fully-qualified type if you add the
namespace). Alternatively state once at the top of §7 that the fragments assume §7.1's using block.

### P2-6 (doc 18 owner) — §2.2 muscle order list is wrong; §8 repeats the wrong mental model
`18-npc-creation.md:69-73` lists the 17 `Muscle` entries "in this hierarchy order" as
`Root_M, Spine_M, Chest_M, Shoulder_L, Elbow_L, Wrist_L, Shoulder_R, Elbow_R, Wrist_R, Head_M, Jaw_M,
Hip_L, Knee_L, Ankle_L, Hip_R, Knee_R, Ankle_R`. The shipped `PuppetMaster.muscles` array is (measured,
nullbody, index → name):

`0 Root_M, 1 Hip_L, 2 Knee_L, 3 Ankle_L, 4 Hip_R, 5 Knee_R, 6 Ankle_R, 7 Spine_M, 8 Chest_M,
9 Head_M, 10 Shoulder_L, 11 Elbow_L, 12 Wrist_L, 13 Shoulder_R, 14 Elbow_R, 15 Wrist_R, 16 Jaw_M`

Ford and Null Body Agent ship the same order. The `Physics` *hierarchy* is also not flat: `Physics` has
one child, `Root_M`, and the bodies branch under it (`Root_M/Spine_M/Chest_M/Head_M`, `Root_M/Hip_L/…`),
so "hierarchy order" was never the array order. The toolkit line doc 18 cites does say the native array
is "its own explicit legs-first order" (`…/Documentation~/architecture.md:80-82`) — that part is right;
only the enumeration is wrong. Doc 40 §1.2 measured the same array, so 18 and 40 currently contradict
each other on a fact a retargeter acts on. Doc 18 §8 ("Legs-first muscle order") should also point at
"copy the array, never re-sort it".

**Exact correction:** replace the §2.2 list with the measured order above, drop "in this hierarchy
order", and add: "order is asset data — copy `muscles[]` with its `target` references; the toolkit's
'legs-first' wording means legs follow the root, not that legs are index 0."

### P2-7 (doc 18 owner) — TL;DR "humanoid Animator for visuals" contradicts the measured render chain
`18-npc-creation.md:22` says the vanilla prefab "uses a humanoid Animator for visuals". The visible
`char_voidNullmen` hierarchy has an Animator with **no controller** (`m_Controller` pathID 0) and its
`SkinnedMeshRenderer`s' bones sit on an authored `SHJntGrp` that nothing animates; the skin is rebound to
the `Physics` bodies by `SkinnedBoneRebind` (bones arrays = physics transforms). So the Animator drives
the *target rig*, and the target rig drives the ragdoll; it does not drive the visible mesh.

**Exact correction:** "the humanoid Animator drives the animated target rig; the visible skin is rebound
from the ragdoll bodies (`SkinnedBoneRebind`), so the mesh follows physics, not the Animator." This is the
single most useful correction doc 18 can take from this wave.

### P3 findings (non-blocking)

1. **"Not a legs-first convention" is the wrong phrasing** (doc 40:119). The measured order *is*
   legs-before-spine (`1–6` legs, `7–8` spine, `10–15` arms) and the toolkit calls that legs-first. The
   table is right; the sentence is not. Replace with: "The array is Root → legs (L,R) → spine/chest/head
   → arms (L,R) → jaw; legs are indices 1–6 (not 0–5). Treat the order as asset data and never synthesise
   it." Then the doc-18 finding above and this sentence agree.
2. **§1.3 "the component's `bones` array points at physics bodies… (Measured)"** (doc 40:152-156): true
   for 82/83 on LOD0 and 100 % on LOD1–3, but LOD0 `bones[0]` is
   `char_voidNullmen/SHJntGrp/MAINSHJnt` (authored root), not a physics body. Say "all but the first
   entry" / "the root entry is the authored skeleton root".
3. **§1.4 solver count** (doc 40:180-182): four solvers, not three — add `l_Leg_HipSHJnt` alongside
   `r_Leg_HipSHJnt`.
4. **§5.1 `m_FadeMode 0` labelled "(percentage)"** (doc 40:450): `LODFadeMode.None = 0`; the percentage
   is `screenRelativeHeight`. Write "`m_FadeMode 0` (None — hard switches; every `fadeTransitionWidth`
   is 0)".
5. **Mixed field-count convention** (doc 40:361, 366, 719): the behaviour's **118** typetree entries
   minus the 4 MonoBehaviour base keys = **114 serialized fields** (the "114" is right under that
   convention), but "22 serialized fields" for `EyeAndHeadAnimator` and "17" for the look target *include*
   the 4 base keys, i.e. 18 and 13 real fields. Either state "typetree entries (includes the 4 base
   keys)" or change to 18/13 and keep 114.
6. **`rootBone` guidance contradicts itself** (§2.2 table says root at the puppet's common ancestor
   `…/MAINSHJnt`; §7.1 code does `smr.rootBone = bones[0]`, which under the doc's own map is a physics
   body). Both patterns exist in shipped content (Null Body = target-rig `MAINSHJnt`, Ford = physics
   `Root_M`/hand bone). Pick one and say the other is the Ford variant.
7. **Citation ranges drift inside otherwise-correct files** (validator only checks that the file and range
   resolve, not that the cited member is inside the range):
   - `SubBehaviourSfx.cs:45-52` → `_mouthSource` is 51 and `_loopSource` is **55** (outside); use `48-55`.
   - `SubBehaviourSfx.cs:56-123` → methods run 65–135 (`StopLoopSource` at 133, `AttackLand1` at 129);
     use `65-135`.
   - `SubBehaviourSfx.cs:6-53` → class opens at 8; use `7-53`.
   - `SubBehaviourFaceanim.cs:36-46` → the nine banks are `34-59`; use `30-59`.
   - `SubBehaviourFaceanim.cs:104-152` → `SetCooldown` is 96, `SetEventLines` ends 154; use `96-154`.
   - `FootstepSFX.cs:9-19` → `private AudioSource source` is 21; use `9-21`.
   - `EyeAndHeadAnimator.cs:1-13` → class/enum run to 15; use `1-15`.
   - `SubBehaviourFaceanim.cs:112-118` and `_research/NPCFaceAudio.cs:84-99` are cited for the
     "-1 = pick random" convention; the ranges only prove the default value, not the random pick. Keep
     them but add `[INFERENCE]` on the semantics.
8. **§4.2 duplicates doc 37 §2** (doc 40:360-370): 16 eye-animator field names plus 8 look-target names
   repeat 37's field table, against the manifest's "no duplicate of 37". Trim to the fields a reskin
   needs (`headBoneNonMecanimXform`, `controlData`, `areUpdatedControlledExternally`,
   `limitHeadAngle`) and defer the rest.
9. **`[local: _research/...]` cites an unpublished tree** (doc 40:426, 601). `_research/` is private and
   not published, so a reader cannot resolve it; the file is a decompile of
   `Assembly-CSharp.dll → SLZ.Bonelab.NPCFaceAudio`. Prefer `[game: Assembly-CSharp.dll → NPCFaceAudio]`
   (doc 37 uses the same `[local: _research/…]` style, so this is a consistency call, not a privacy
   leak — no PII was found in doc 40).
10. **§2.2/§7.2 "Awake() is private"** (doc 40:277, 658): the *native* methods are private (interop token
    names `Awake_Private_Void_0`, `RebindTool_Private_Void_0`), but the interop wrappers are
    `public unsafe void Awake()/RebindTool()`, so a mod **can** call `rebind.RebindTool()` after
    assigning fields. The "keep the GameObject inactive so Awake runs after your writes" recipe is still
    the safest, but "so fields must be set before the component wakes" is not the only option. Add
    "`RebindTool()` is callable through the interop wrapper if you need a manual re-run (`[UNVERIFIED]`
    whether it is idempotent)".
11. **doc 18 §2.1 diagram (advisory, owner 18)**: `char_voidNullmen` is labelled as carrying the
    `LODGroup` and `Physics` is drawn as a flat child list. Measured: the single `LODGroup` is on
    `brettEnemy@neutral/SHJntGrp/…/Spine_02SHJnt`, and `Physics` has one child `Root_M` with the bodies
    branching beneath it. Fix when 18 is next touched; doc 40 already states both correctly.
12. **§1.3 TL;DR asserts the rebind mechanism as fact** ("the component rebinds the
    `SkinnedMeshRenderer` at `Awake()`"). The typetree proves the fields and `Awake`/`RebindTool`
    exist, and the no-controller Animator proves nothing else can pose the authored skeleton, so the
    inference is sound — but it is still an inference from names + absence. Mark it `[INFERENCE]` in the
    TL;DR (it is already hedged in §1.3 and the open questions), or say "the only mechanism in the asset
    that can bind that skin to the bodies is this component".

## Cross-doc consistency

- **39 vs 40:** consistent on every overlapping fact re-checked — 17 muscles, 4 Null-Body LODs with
  `SkinnedBoneRebind`, 24 Ford SMRs (6 × 4 LODs) which matches 39's "24 SMRs" row, `targetRoot =
  brettEnemy@neutral`, one `ImpactSrc` AudioSource, inline `sfx`/`faceAnim` (+ `sensors`/`health` are
  properties on `SLZ.Marrow.PuppetMasta.BehaviourBase`, verified), `Jaw_M` as the 17th muscle, Ford as
  the multi-part exception. 39 defers the body/audio map to 40 and 40 defers clone/legal/asset delivery
  to 39; no duplicated deep dive.
- **18 vs 40:** two real contradictions, both doc-18-side errors (P2-6 muscle order, P2-7 Animator
  drives visuals). Doc 18's `[local:]` toolkit citation for "legs-first" is genuine
  (`architecture.md:80-82`).
- **37 vs 40:** one contradiction (P2-4, mouth-source ownership). 40's other 37 references (§4.2 type
  facts, §6.1 face banks) are consistent.
- **05b §6 vs 40:** no conflict; 05b's 17-body statement and 40's 17-muscle measurement agree. 05b §6
  still says the hierarchy is "inferred from field types" (05b:551) — now superseded by 40's measurement,
  worth a one-line pointer when 05b is next edited (not required).
- **No duplication of 18/05b:** 40's §1.2 uses PuppetMaster values as retarget constraints and explicitly
  defers field semantics to 18 §6.3; §5.3/§6.3 defer materials and the mixer graph to 24/32.

## Citation / PII checks

- `python _research/validate_citations.py` → **exit 0**, "1981 citations across 52 docs", doc 40
  included; every `[game:]` names a present DLL. The validator checks file+line *existence* only; the
  range defects are P3-7 above.
- `[local:]` in doc 40: two `_research/NPCFaceAudio.cs` references (P3-9). No drive letters, no
  `<USER>`, no usernames, emails, IDs, save paths, or full asset dumps in doc 40. Doc 40 uses
  `<BONELAB_INSTALL>` in the verification notes, which is the correct convention.

## Reproduction (independent, ~30 s)

Read-only; run from the KB or the published clone. Substitute `<BONELAB_INSTALL>` with the install
root (HANDOFF §4 discovery). Reproduces every corrected number:

```python
import UnityPy
base = (r"<BONELAB_INSTALL>\BONELAB_Steam_Windows64_Data\StreamingAssets\aa\"
        r"StandaloneWindows64\bonelabcontent_spawnables_assets_spawnable\")
for name in ("nullbody", "ford", "nullbodyagent"):
    env = UnityPy.load(base + name + ".bundle")
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        try: d = o.read_typetree()
        except Exception: continue
        if isinstance(d, dict) and "muscles" in d:                 # P2-1 / P2-6
            print(name, [(m["name"], m["props"]["group"], m["props"]["mappingWeight"],
                          m["props"]["muscleWeight"], m["props"]["muscleDamper"]) for m in d["muscles"]])
        if isinstance(d, dict) and "rebindBone" in d:              # P2-3
            if sum(d["rebindBone"]): print(name, "rebind true", [i for i, v in enumerate(d["rebindBone"]) if v])
    for o in env.objects:
        if o.type.name == "SkinnedMeshRenderer":                   # P2-2
            d = o.read_typetree()
            if d.get("m_BlendShapeWeights"): print(name, "shapes", len(d["m_BlendShapeWeights"]))
```

Expected: the 17-row props table (P2-1); one `ford rebind true [75, 76]` line and no Null Body line
(P2-3); one `ford shapes 43` line (P2-2). For P2-6, print `[m["name"] for m in d["muscles"]]` — the
array order is Root, legs L, legs R, spine, chest, head, arms L, arms R, jaw on all three bundles.

## Doc 39 spot-check (only what doc 40 depends on; full pass = `audit-custom-npcs-clone.md`)

Re-measured because 40's donor-agnostic claims rest on 39's catalog table:

- Ford row "323 GOs, 24 SMRs, 1 Animator": **confirmed** (323 GameObjects/Transforms, 24 SMRs,
  1 Animator, 1 NavMeshAgent, 1 AudioSource).
- Peasant Null and Security Guard rows "265 GOs, 8 SMRs, 1 Animator": **confirmed** (both bundles
  265/8/1, plus 1 NavMeshAgent and 1 AudioSource each).
- Null Body / Null Body Agent / Ford "17 muscle bodies": **confirmed**; the array order is identical on
  all three.
- `SpawnAISettings : SpawnDecorator` — confirmed (`Il2CppSLZ.Marrow.decompiled.cs:271361`).
  `AIBrain.SetBaseConfig(BaseEnemyConfig)` — confirmed (`:268418`).
  `BehaviourBaseNav.ApplyOverrideConfig(BaseEnemyConfig)` — confirmed (`:170791`).
  `BehaviourBaseNav.prefabConfig` / `.overrideConfig` — confirmed (`:169204`, `:169219`).
- Doc 39's "17 muscle bodies", "target rig is `brettEnemy@neutral`" and "one `ImpactSrc` AudioSource"
  statements match 40 and the bundles. No 39↔40 numeric conflict found.

I did not re-audit doc 39's barcodes, spawn path code, asset-delivery APIs, pooling, or legal section;
those belong to the other verifier's report.

## Unresolved / not verifiable statically

- `SkinnedBoneRebind.Awake()`/`RebindTool()` bodies: what `rebindBone=true` changes, whether
  `RebindTool()` is idempotent, and `Awake` vs `PuppetMaster` ordering. Doc 40 flags these; still
  `[UNVERIFIED]` and correctly left as open questions (amended per P2-3).
- Which class plays voice vs face lines (`_mouthSource` on both), and which mixer group the runtime
  assigns. `[UNVERIFIED]`; P2-4 fixes the claim, not the behaviour.
- Whether `AnimatorOverrideController` over the donor controller preserves animation events (needs an
  in-game test). No action.
- Whether the `group`/`muscleWeight` gradient in `props` is what the IL2CPP solver actually consumes;
  the fields are measured, their runtime effect is not. `[INFERENCE]` as the doc already states.
- No in-game spawn, reskin, LOD or audio test was performed; nothing in this audit should be read as
  runtime verification.

## Next

1. Fixer (doc 40 owner): everything is closed — P2-1…P2-5, P2-8, P3-1…P3-12. Optional: mark the
   `Poolee` name `[INFERENCE]` at :69 (P3-13); no other action.
2. Doc 18 owner: P2-6, P2-7 and P3-11 are verified applied; nothing further.
3. Integrator: **doc 40 has no unresolved P0/P1/P2** — publication-clean as of this recheck.

## Post-integration note (integrator, 2026-12-12)

P2-8 (`Health` → `VisualDamageController`) is applied in doc 40 at `:69`, `:336`, `:517` and `:801`,
so the published doc 40 has no open P0/P1/P2. The "Next" section above predates that edit; no other
finding is open. Routing, bundle order, counts and publication are integrator-owned and were handled
after this audit was written. Asset PPtr fileIDs are elided as `…`; they are bundle-local asset
references, not account identifiers.
