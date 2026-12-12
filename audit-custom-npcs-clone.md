# Independent audit — doc 39 (`39-custom-npcs-from-donor-ai.md`)

Auditor: `VerifierNPCClone` (read-only for the docs). Date: 2026-12-12.
Wave: `WAVES/2026-12-12-custom-npc-donor-ai/MANIFEST.md`. Target doc: 785 lines, `last_verified 2026-12-12`.
Scope: doc 39's donor catalog, inherit/preserve map, clone sequence, asset delivery, spawn paths, pooling,
legal envelope; cross-doc consistency with 18/40/05b/14/20/32.

Method: independent re-derivation, not the writer's dumps. UnityPy 1.25.4 read-only over the installed
spawnable bundles and `SLZ.BONELAB.Content.pallet.json`; `Il2CppSLZ.Marrow.dll` / `Assembly-CSharp.dll`
wrapper metadata from `_research/tmpav/Il2CppSLZ.Marrow.decompiled.cs` and `_research/acs-full`;
Marrow SDK 1.2.0 source; Extended dummies; BoneLib decompiles; NPC-toolkit files under
`marrow-research/online/npc/...`. `python _research/validate_citations.py` → exit 0, 1981 citations.
No Unity Editor, no game run, no spawn test.

## Verdict

**PASS WITH REQUIRED FIXES.** No P0. One P1 (wrong component identity in the preserve map, runtime-null
risk). The clone sequence, the type/member surface, the API signatures and 90 % of the measured donor data
are correct. Counts and three mechanism statements need correction.

| Severity | Count | IDs |
|---|---:|---|
| P0 | 0 | — |
| P1 | 1 | F1 |
| P2 | 6 | F2–F7 |
| P3 | 5 | F8–F12 |
| Cross-doc (other owners) | 3 | X1 (doc 18, P2), X2 (doc 40, P2), X3 (docs 18+40, P1) |

Post-fix recheck (same day, below): **F1–F12 all closed in doc 39; X1 and X2 closed; X3 closed in doc 18 but
still open in doc 40.** Doc 39 verdict now PASS. No new defects introduced by the fixes.

## Verification matrix (doc 39 claims re-derived)

| # | Claim in doc 39 | Independent evidence | Result |
|---|---|---|---|
| 1 | §1 donor barcodes/titles are crates in `SLZ.BONELAB.Content` | pallet JSON: all 19 barcodes present, `isa: crate-spawnable#0` (Null Body `c1534c5a-d82d-…`, Ford `c1534c5a-3fd8-…`, Crablet `…4583…`, Null Rat `…ef15…`, Omni Turret `…0df5…`, Void Turret `…290e…`, Target Rat `…TargetRat`, peasants/guard/cultist `SLZ.BONELAB.Content.Spawnable.*`) | PASS |
| 2 | Null Body / Agent / Corrupted 263 GO, 4 SMR, 2 Animator, 1 NMA, 17 muscles | bundle typetrees: exactly 263/4/2/1, `PuppetMaster.muscles.Length = 17` | PASS |
| 3 | Ford 323 GO, 24 SMR, 1 Animator, 17 muscles | 323/24/1/17; 24 `SkinnedBoneRebind`, 1 `EyeAndHeadAnimator`, 1 `FootstepSFX` | PASS |
| 4 | Peasant Null/F-A/F-B/F-C/M-A/M-B/M-C = 265 GO, 8 SMR | 265/8 for six; **Peasant Female B = 269 GO, 12 SMR** | FAIL (F4) |
| 5 | Security Guard 265/8, Early Exit Zombie 267/8, Skeleton×3 267/4/2 | exact | PASS |
| 6 | Crablet 76/1/1/9, Crablet Plus 85/1/1/9, Null Rat 31/2/2/2 no `AgentLinkControl` | exact (`AgentLinkControl` count 0 on nullrat, 1 everywhere else) | PASS |
| 7 | Omni Projector/Hazmat 233/2/3/6, Cultist 312/3/4/6 | exact | PASS |
| 8 | Omni Turret / Void Turret 43 GO, 0 SMR, 4 muscles, behaviour unresolved | Void Turret 43 ✓; **Omni Turret = 69 GO**; both carry `BehaviourOmniwheel` (turret `prefabConfig = OmniTurret_Default_1`), not an unresolved class | FAIL (F3) |
| 9 | Target Rat 63 GO, no brain, 0 muscles, `Poolee` only | no `AIBrain`, no `PuppetMaster`, 0 SMR, 63 GO | PASS |
| 10 | `AIBrain`: `behaviour`, `puppetMaster`, `dontClearBaseConfig`, `isDead`, three `Action<AIBrain>` delegates, `_wasConfigSet`, `SetBaseConfig` | decompiled `AIBrain` (line 267892 ff.): all present with those types; `behaviour : BehaviourBaseNav`, `puppetMaster : PuppetMaster`; prefab typetree serializes exactly `_poolee, behaviour, puppetMaster, dontClearBaseConfig, isDead` | PASS |
| 11 | `BehaviourBaseNav` exposes `sfx/sensors/health/prefabConfig/overrideConfig/eyeTran`; `ApplyOverrideConfig` | public properties/fields at 169204–170533; `ApplyOverrideConfig(BaseEnemyConfig)` 170791; shipped behaviour typetree has `overrideConfig`, `prefabConfig` | PASS |
| 12 | `SpawnAISettings : SpawnDecorator` with the listed fields and `OnSpawn`/`PostReactivate`/`OnDeath` | class at 271361; every listed field present; methods `OnSpawn(GameObject)`, `PostReactivate(BehaviourBaseNav)`, `OnDeath(AIBrain)` | PASS |
| 13 | `SpawnDecorator` = `_crateSpawner`, `OnSpawn`, `OnDespawn` | class 116972; those three members only | PASS |
| 14 | `SkinnedBoneRebind` = `bones`, `rebindBone`, `skinnedMeshRenderer`, `meshToRead`, `meshToWrite`, `RebindTool()` | class 184952; exactly those five fields + private `Awake`/public `RebindTool`; 4 components on the 4 Null Body LODs | PASS |
| 15 | `SubBehaviourSfx` bank names incl. `painSmall`, `impactSource` | class 175689: 16 `AudioClip[]` banks with those names, 3 loops, `pitchMultiplier`, `_mouthSource`, `impactSource`, `_loopSource` | PASS |
| 16 | §3.1/§3.2 `AssetSpawner.Register/SpawnAsync` call shape | `Register(Spawnable)`; `SpawnAsync(Spawnable, Vector3, Quaternion, Nullable<Vector3>, Transform, bool ignorePolicy, Nullable<int> groupID, Action<GameObject>×3) → UniTask<Poolee>` — the snippet's arguments match positionally and by name | PASS |
| 17 | `Spawnable { crateRef, policyData }.IsValid()`; `SpawnableCrateReference(string/barcode)` | struct `Spawnable` (249849) with both fields + `IsValid`; `SpawnableCrateReference` has `(Barcode)` and `(string)` ctors | PASS |
| 18 | `Poolee.SpawnableCrate/Barcode.ID/IsInPool/Despawn`; `Pool` maps | `Poolee` has all four; `Pool` has `_crate, _templateObject, _objects, _despawned, _spawned, Despawn(Poolee, bool)` | PASS |
| 19 | `AssetWarehouse.Instance` null until `InitAsync`, `ready` gate, `OnReady` | SDK `AssetWarehouse.cs`: `Instance` set at top of `InitAsync`, `ready = true` + `_onReady` at the end (lines 33/138/179) | PASS (with F8 wording) |
| 20 | `CrateT<T>.LoadAssetAsync` → `MainAsset.LoadAssetAsync<T>()`; `MarrowAsset` by GUID | `Crate.cs:151-178`; `MarrowAsset.cs:118` + `Addressables.LoadAssetAsync<TObject>(AssetGUID)` at 85 | PASS |
| 21 | `MonoDisc` = bundled data card, clip under `"AudioClip"` | `MonoDisc.cs`: `IsBundledDataCard() => true`, `ExportPackedAssets` uses key `"AudioClip"` | PASS |
| 22 | BoneLib `SpawnCrate`/`LoadEmbeddedAssetBundle`/`LoadPersistentAsset`/`OnWarehouseReady`/`Page.Root`/`CreateFunction`/`Player.HandsExist`/`RightHand` | `bone-HelperMethods.cs:48,66,98,120` (Register+Spawn inside; `hideFlags = 32`; `TryCast`); `Hooking.OnWarehouseReady` event; `Page.Root`, `CreateFunction(name,color,Action)`; `Player.HandsExist/RightHand` | PASS |
| 23 | `BaseEnemyConfig.ApplyFrom/ApplyTo/healthSettings/agroedSpeed/activeRange` | Extended `BaseEnemyConfig.cs`: nested `HealthSettings`, `sensorSettings`, `ApplyTo`/`ApplyFrom` at 155/159 | PASS |
| 24 | `SpawnPolicyData.mode` ∈ {GROW, REUSEOLDEST, REUSENEWEST, REUSENONE} | `SpawnPolicyData.cs` — `PolicyRule` enum with those four values, field `mode` | PASS |
| 25 | Root `MarrowEntity` `_tags/_behaviours/_originalScale/_bodies/_joints/_anchorBody`; tag `BoneTag.Being` | prefab typetree exact; `_tags` contains `_barcode._id = "SLZ.Marrow.BoneTag.Being"` | PASS |
| 26 | Null Body `FootstepSFX`, 4 LOD SMRs with `SkinnedBoneRebind`, `EyeAndHeadAnimator` on `brettEnemy@neutral` | `FootstepSFX @ NullBody/AiRig/NeutralRoot/FootstepSfx`; 4 SMR + 4 rebind; `EyeAndHeadAnimator @ brettEnemy@neutral` | PASS |
| 27 | `BehaviourPowerLegs` exposes `ik/faceAnim/handPoser`, `spawnable`, `standingIdle` | `acs-full/Il2CppPuppetMasta/BehaviourPowerLegs.cs:730,745,760,1360,1400` | PASS |
| 28 | Patch target `CrateSpawner.OnPooleeSpawn(GameObject)` exists; snippet's usings resolve `CrateSpawner` | `game-CrateSpawner.cs:600`; namespace `Il2CppSLZ.Marrow.Warehouse` (the `using` is present in §5.C) | PASS |
| 29 | Baked donor config `NullBody_3mVision_1` referenced by `BehaviourBaseNav.prefabConfig`; `dontClearBaseConfig = 0`, `overrideConfig` null on vanilla | prefab: `prefabConfig` → `BaseEnemyConfig` named `NullBody_3mVision_1`; `dontClearBaseConfig = 0` on nullbody/ford/peasantnull/crablet/nullrat/cultist/omniturret/voidturret; `overrideConfig` pathid 0 everywhere | PASS (except F5) |
| 30 | `Health` on the NPC root with `max_Health`/`healthMode` | **no `Health` MonoBehaviour in any sampled donor bundle** (0/0/0/…); root carries `VisualDamageController` (`Renderers`, `meshScaleFactor`, `hitScaleFactor`); NPC HP is the behaviour's inline `health` (`SubBehaviourHealth`) | FAIL (F1) |
| 31 | `SkinnedBoneRebind` drives the renderer "from the animated one" | the component's `bones[]` are `Physics/*` bodies (doc 40 §1.3, re-measured) → it drives the renderer from the **ragdoll**, contradicting 39's own TL;DR | FAIL (F2) |

Citations: every `[src:]` in doc 39 resolves, and the cited lines carry the claimed member
(`AIBrain.cs:89 behaviour`, `BehaviourBaseNav.cs:55 overrideConfig`, `PuppetMaster.cs:601 humanoidConfig`,
`SubBehaviourSfx.cs:10 agro`, `AssetWarehouse.cs:126 OnReady`, `AssetSpawner.cs:30 Register`,
`Crate.cs:151 CrateT`, `MarrowAsset.cs:118 LoadAssetAsync`, `MonoDisc.cs:12 AudioClip`,
`SpawnPolicyData.cs:8 PolicyRule`, `Poolee.cs:21 SpawnableCrate`, `Scannable.cs:51`, `Barcode.cs:16`,
`BaseEnemyConfig.cs:60/155`, `SpawnAISettings.cs:13`). `[local: online/npc/marrow-npc-toolkit/...]` files
exist and do contain `SetInt(brainData, "dontClearBaseConfig", 1)` and the `!= 1` validator
(`…NativeInteractionPass.cs:658,861`; `…NativeBehaviourValidation.cs:584`). `[local: _research/recipes]`
exists (`src/Recipe04_GunPatch.cs`). No PII: machine paths are placeholders (`N:\<BONELAB_INSTALL>`, `Mods/…`).

## Findings (doc 39) — exact corrections

### F1 — P1 — `Health` is not a component of the shipped NPC

Lines **39** (TL;DR), **111** (§2 Damage row), **281** (§3.3), **733** (failure table).
Measured on `nullbody`, `nullbodyagent`, `nullbodycorrupted`, `ford`, `peasantnull`, `crablet`, `nullrat`,
`cultist`, `omniturret`, `voidturret`, `targetrat`: **zero** `Health` MonoBehaviours. Null Body's six root
components are `InteractableHostManager`, `Poolee`, `AgentLinkControl`, `AIBrain`, `MarrowEntity`,
`VisualDamageController`. `SLZ.Marrow.Health` (`max_Health`, `healthMode`, `Renderers`, `SetAvatar`,
`Respawn`, `_rigManager`) is the player/avatar health component; NPC hit points are the behaviour's inline
`BehaviourBaseNav.health` (`SubBehaviourHealth`: `maxHitPoints`, `maxAppendageHp`, `aggression`,
`irritability`, `usage_*`).

Correction:
- TL;DR line 39: replace `` `Health`, `MarrowEntity`, and `Poolee` `` with
  `` `VisualDamageController`, `MarrowEntity`, and `Poolee` ``.
- §2 row: `| Damage | `VisualDamageController` on the root (`Renderers`, `meshScaleFactor`,
  `hitScaleFactor`); 17 × `VisualDamageReceiver`; hit points on the behaviour's inline `health`
  (`SubBehaviourHealth.maxHitPoints`, `aggression`) | Preserve `VisualDamageController`; re-point its
  `Renderers` at your renderers. There is **no** `Health` component to fetch — `GetComponent<Health>()`
  returns null on a donor. |`
- §3.3 and the failure table: `Health.Renderers` → `VisualDamageController.Renderers`.

### F2 — P2 — `SkinnedBoneRebind` direction is inverted

Line **259–263**: "the game's own mechanism for driving a renderer skeleton from the animated one".
The component's `bones` array points at `Physics/Root_M`, `…/skn_spine1`, `…/Hip_R/Knee_R/Ankle_R/skn_ball_R`…
— the **ragdoll**, not `brettEnemy@neutral` (doc 40 §1.3; re-measured on all 4 Null Body LODs). Doc 39's own
TL;DR (lines 43–45) and §2 Visuals row get this right, so the sentence is the outlier.
Correction: "…for driving a renderer skeleton from the **`Physics` ragdoll bodies** (the animated target rig
only drives the muscles)."

### F3 — P2 — Turret rows: wrong GO count and wrong "unresolved" behaviour

Lines **80–81**. Measured: Omni Turret = **69** GameObjects (Void Turret = 43, correct); both turrets carry
`BehaviourOmniwheel` (4 muscles, `Gun` + `GunSFX`, AIBrain). Omni Turret's `prefabConfig` is
`OmniTurret_Default_1`, i.e. the concrete class is resolvable from the same typetree the doc says it used.
Correction: Omni Turret visual column `69 GOs, 0 SMRs, 2 Animators, Gun + GunSFX`; behaviour column
`BehaviourOmniwheel` on both rows; drop "(concrete behaviour class not resolved in this scan)".

### F4 — P2 — Peasant Female B is not the same shape

Line **70**. All seven peasant bundles measured: 265 GO / 8 SMR except **Peasant Female B
(`SLZ.BONELAB.Content.Spawnable.NPCPeasantFemM`) = 269 GO / 12 SMR**. Correction: split that row or append
"(Female B: 269 GOs, 12 SMRs)".

### F5 — P2 — "Every vanilla donor examined … has `prefabConfig` populated" is false

Lines **577–579**. Measured `BehaviourBaseNav.prefabConfig` pathid: null on **Crablet** and **Null Rat**;
populated on Null Body (`NullBody_3mVision_1`), Cultist (`OmniCultist_Default`), Omni Turret
(`OmniTurret_Default_1`), Ford/Peasant Null/Void Turret (external, non-zero). `dontClearBaseConfig = 0` and
`overrideConfig = null` hold on all sampled donors.
Correction: "Every humanoid donor and the omniwheel/turret donors have it `0` with `prefabConfig`
populated …; Crablet and Null Rat ship `prefabConfig == null`, so a clone of those must create a config if
it wants overrides."

### F6 — P2 — `MarrowAsset.ReleaseAsset` is public

Lines **680–684** ("`ReleaseAsset()` is protected in the SDK; do not assume a public release").
SDK `MarrowAsset.cs`: `protected virtual bool ReleaseAsset()` at 105 **and** `public bool ReleaseAsset(bool
forced = false)` at 196. Correction: "`MarrowAsset.ReleaseAsset(bool forced = false)` is public; the
protected overload is the internal hook. Release the handle when the pallet/level unloads."

### F7 — P2 — `SpawnGroup` lives in `Il2CppSLZ.Marrow.dll`, not `Assembly-CSharp.dll`

Line **692** (`[game: Assembly-CSharp.dll → SpawnGroup]`). `SLZ.Marrow.AI.SpawnGroup` and its
`maxAlive`/`maxDead`/`totalSpawn`/`DespawnBrain`/`DespawnAllBrains` names are in `Il2CppSLZ.Marrow.dll`;
`Assembly-CSharp.dll` contains no `SLZ.Marrow.AI.SpawnGroup` and none of those four members. Correction:
swap the assembly in the citation (the member names are real).

### F8 — P3 — `TryGetCrate<T>` is not gated on `ready`

Line **140**. SDK `TryGetScannable<T>` (called by `TryGetCrate<T>`) only reads `_inventoryRegistry` /
`_oldBarcodeInventoryRegistry`; it never tests `ready`. During `LoadInitialPalletsAsync` the registry fills
before `ready = true`, so a crate can resolve while `ready == false`. Correction: "`TryGetCrate<T>` reads the
inventory registry, which is incomplete until `InitAsync` finishes; gate on `AssetWarehouse.ready` (or
`OnReady`/`Hooking.OnWarehouseReady`) rather than expecting `TryGetCrate` to fail."

### F9 — P3 — `AiRig/LiteLoco` is a component, not a child object

Line **107**. `LiteLoco` and `LocoController` are MonoBehaviours **on** `NullBody/AiRig`, not objects under
it. Correction: "`AiRig` (`LiteLoco` + `LocoController` components)".

### F10 — P3 — "a pallet does not carry arbitrary SOs" is overstated and self-contradicted

Line **357**. The next sentence already allows "a `SpawnGroup`/`NPCProfile` asset can be referenced by a
packed prefab field"; a prefab-referenced `ScriptableObject` is packed into the pallet's bundle as a
dependency. What is true is that a code mod cannot address an arbitrary SO by barcode — only `Crate` /
`DataCard` are registered in `_crateRegistry` / `_dataCardRegistry`. Correction: "pallets only expose
`Crate`/`DataCard` by barcode; an SO rides along as a dependency of the crate that references it and is
reachable only through that crate's loaded asset."

### F11 — P3 — duplicated `SpawnAISettings` field table

Lines **630–636** re-enumerate `overrideConfig, homeTransform, homeIsPost, investigateTimeout, roamArea,
overrideRoam, roamXz/roamXyz, roamSpeed, roamMode, waypointEvalMode, zone` — the manifest's non-goal says 05b
§6 owns NPC field tables (05b line 453 lists the same set, more completely). Keep the behavioural point
(decorator-only application) and link to 05b §6 for the fields.

### F12 — P3 — `Tracker` count

Line **109** lists `17 × … + Tracker`; the bundle has **18** `Tracker` components (one belongs to the root's
trigger proxy, not the 17 bodies). Cosmetic; say "17 bodies + 1 root proxy".

## Cross-doc findings (not doc 39; for the owning docs)

### X1 — doc 18 §2.2 — P2 — two contradictory muscle orders in one section

`18-npc-creation.md:71-75` still lists "`Root_M`, `Spine_M`, `Chest_M`, `Shoulder_L`, `Elbow_L`, `Wrist_L`,
`Shoulder_R`, `Elbow_R`, `Wrist_R`, `Head_M`, `Jaw_M`, `Hip_L`, …" as "this hierarchy order", then line 79
gives the correct measured order. Measured on `nullbody.bundle` (`PuppetMaster.muscles[i].name` →
`Muscle.target`):

`0 Root_M, 1 Hip_L, 2 Knee_L, 3 Ankle_L, 4 Hip_R, 5 Knee_R, 6 Ankle_R, 7 Spine_M, 8 Chest_M, 9 Head_M,
10 Shoulder_L, 11 Elbow_L, 12 Wrist_L, 13 Shoulder_R, 14 Elbow_R, 15 Wrist_R, 16 Jaw_M`.

Doc 40 §1.2 is **confirmed correct**. Doc 18's failure-table row ("no fixed role order") is already correct;
delete/replace the first list at 71–75 (and its "in this hierarchy order" lead-in) with the measured order.

### X2 — doc 40 §1.2 — P2 — `Muscle.props` are not uniform

`40-npc-model-and-audio-replacement.md:122-124` says each `Muscle.props` is authored as "`mappingWeight 1`,
`muscleWeight 1`, `muscleDamper 0.7`, `group 0`". Measured only for `Root_M`. Actual spread:
`muscleWeight` 0.75 (spine/chest), 0.5 (head), 0.3 (shoulders), 0.2 (elbows), 0.1 (wrists), 1.0 (root, jaw);
`muscleDamper` 0.7 only on `Root_M`, 1.0 elsewhere; `group` 0/5/6/1/2/3/4 by body region; `Jaw_M.mappingWeight
= 0.0` (and `Head_M`/`Shoulder_*` use `mapPosition 1`). The sentence's conclusion ("no humanoid mapping table,
edit all 17") still holds; the values do not.

### X3 — docs 18 §2.3 and 40 §1/§5.3 — P1 — same `Health` error as F1

Doc 18's root-component table and doc 40's root row both list `Health`; doc 40 §5.3 attributes
`Renderers/meshScaleFactor/hitScaleFactor` to `Health.Renderers[]` on the root. Those fields belong to
`VisualDamageController` (both types have them; only `VisualDamageController` is on the prefab). Doc 40's
"one with no serialized fields" is `Poolee`. Fix in both docs alongside F1.

## Unresolved

- `SpawnAISettings` really being applied only from `CrateSpawner`/`SpawnGroup` spawns: `SpawnDecorator` holds
  `_crateSpawner` and the hook names match, but the call site is inside a native body → still `[INFERENCE]`
  (doc labels it correctly).
- `ignorePolicy: true` skipping `_pooleeToPolicy` bookkeeping and every `SpawnPolicy` rule: field set is
  consistent with that, no readable body → `[INFERENCE]` (doc labels it).
- `AIBrain.SetBaseConfig` storage (copies into `prefabConfig`? caches only?) — no body; doc's open question
  is legitimate.
- `dontClearBaseConfig` semantics (clear vs preserve on pool reuse) — toolkit-side evidence only.
- `Poolee` recycle/initialize ordering relative to `AIBrain` reset — method names only.
- Whether a runtime-spawned `Health` is added by any game system to NPCs (not present at prefab level; not
  observed). Doc 39 must not claim it exists either way.
- Peasant Female B's extra 4 SMRs / 4 GameObjects were not inspected further (extra hair/clothing LOD
  likely); worth one line once measured, not load-bearing.

## Post-fix recheck (2026-12-12)

Docs re-read after the writers' fix pass: `39-custom-npcs-from-donor-ai.md` (now 797 lines),
`18-npc-creation.md` (463 lines), `40-npc-model-and-audio-replacement.md` (spot check for X2/X3).
`python _research/validate_citations.py` → exit 0, **1987 citations** across 52 docs (was 1981).
No Unity/game run. Read-only recheck; this file is the only file written.

| Finding | Status | Evidence in the fixed docs |
|---|---|---|
| F1 `Health` → `VisualDamageController` + inline `SubBehaviourHealth` | **PASS** | 39:39 (TL;DR), 39:111 (§2 row, includes the `GetComponent<Health>()` null warning), 39:284 (§3.3), 39:744 (failure table). No remaining claim that a donor carries `Health`. |
| F2 `SkinnedBoneRebind` direction | **PASS** | 39:264 — "driving a renderer skeleton from the **`Physics` ragdoll bodies** (the `bones[]` array holds `Physics/*` transforms; the animated target rig only drives the muscles)"; matches doc 40 §1.3 and 39's TL;DR. |
| F3 turret rows | **PASS** | 39:80 — Omni Turret 69 GOs, 2 Animators, `BehaviourOmniwheel` (`prefabConfig = OmniTurret_Default_1`); 39:81 — Void Turret `BehaviourOmniwheel`; "not resolved" wording gone. |
| F4 Peasant Female B | **PASS** | 39:70 — "(Peasant Female B — `…NPCPeasantFemM`: 269 GOs, 12 SMRs)". |
| F5 Crablet/Null Rat `prefabConfig` caveat | **PASS** | 39:585-587 — "**Crablet and Null Rat ship `prefabConfig == null`**, so a clone of those must create a config if it wants overrides." |
| F6 `MarrowAsset.ReleaseAsset` | **PASS** | 39:692-694 — "`MarrowAsset.ReleaseAsset(bool forced = false)` **is public** — the protected `ReleaseAsset()` overload is the internal hook". Matches `MarrowAsset.cs:105/196`. |
| F7 `SpawnGroup` assembly | **PASS** | 39:703 — `[game: Il2CppSLZ.Marrow.dll → SpawnGroup]`. |
| F8 `TryGetCrate` gating | **PASS** | 39:140-142 — registry-based, does not test `ready`, can resolve before `ready`; gate on `AssetWarehouse.ready`/`OnReady`/`Hooking.OnWarehouseReady`. Failure table 39:734 is consistent (no gating claim). |
| F9 `LiteLoco` component | **PASS** | 39:107 — "`AiRig` (`LiteLoco` + `LocoController` components)". |
| F10 SO wording | **PASS** | 39:361-364 — "A pallet exposes only `Crate`/`DataCard` by barcode; an SO rides along as a dependency of the crate that references it…". |
| F11 `SpawnAISettings` dedupe | **PASS (note)** | 39:639-647 — now behavioural-only framing plus "tabulated in doc 05b §6; do not duplicate them here". A parenthetical field list remains as a signpost, not a field table; acceptable. |
| F12 `Tracker` count | **PASS** | 39:109 — "`Tracker` (18 total: 17 bodies + 1 root proxy)". |
| X1 doc 18 contradictory muscle order | **PASS** | 18:71-84 — first list is now a role *set* ("the toolkit's 16 canonical roles plus the physical jaw"), no "in this hierarchy order" lead-in; §2.2 has a single measured index order `0 Root_M … 16 Jaw_M`; 18:86 restates the same. No second/conflicting ordering anywhere (`grep "legs-first"` only in explanatory sentences that match the measurement). |
| X2 doc 40 `Muscle.props` uniformity | **PASS** | 40:126-142 — "`props` is **per muscle**, not a uniform template (measured, verbatim)" + full per-index table that matches the re-measured values (Root_M damper 0.7/group 0; spine/chest weight 0.75; head 0.5/mapPosition 1; shoulders 0.3; elbows 0.2; wrists 0.1; Jaw_M `mappingWeight 0.0`). |
| X3 `Health` in doc 40 | **OPEN (doc 40 owner)** | 40:69 (root row still lists `Health`), 40:336, 40:517 (`Health.Renderers[]` on the root), 40:800 (failure table). Doc 18 is clean (18:18, 18:44, 18:93, 18:336, 18:343, 18:402-406 "`Health` (avatar/player type — not an NPC root component)"). |

No regression found in the edited regions: doc 39's §3.2 snippet still matches the wrapper signatures, the
new `VisualDamageController` row uses the measured field names (`Renderers`, `meshScaleFactor`,
`hitScaleFactor`), and doc 18's new `VisualDamageController` citation resolves to
`ext/MarrowSDKExt/.../Combat/VisualDamageController.cs:98` (`public Renderer[] Renderers;`).

Residual: doc 40 X3 only. Everything else in this audit is closed.

## Post-integration note (integrator, 2026-12-12)

X3 (doc 40 `Health` → `VisualDamageController`) is applied in doc 40 at `:69`, `:336`, `:517` and
`:801`; the recheck row above predates that edit. No other finding is open. Routing, bundle order,
counts and publication are integrator-owned and were handled after this audit was written.
