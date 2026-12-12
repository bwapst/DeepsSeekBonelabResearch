---
title: NPC creation — spawning, authoring, ragdolls, encounters
applies_to: BONELAB 1.744.58126 (Patch 6) / Marrow SDK 1.2.0 / Extended Marrow SDK 1.2.1 / Marrow NPC Toolkit 0.5.0-preview.1
confidence: high (vanilla hierarchy, type/field names), medium (manual authoring behavior)
last_verified: 2026-12-12
---

# NPC creation

BONELAB NPCs are not a single component. A working NPC is a humanoid rig, a PuppetMaster ragdoll, a navigation behaviour, a health/damage model, an AI brain, pooling/entity plumbing, and spawn/encounter data. This guide separates three practical routes and documents the exact type/field contracts behind them.

**Evidence basis:** the vanilla `NullBody` prefab was read out of the shipped bundle `bonelabcontent_spawnables_assets_spawnable/nullbody.bundle` with UnityPy 1.25.4 (read-only); field names come from the Extended dummy schemas and game interop assemblies; the toolkit workflow comes from `marrow-npc-toolkit` 0.5.0-preview.1 documentation.

## TL;DR

- **Safest route:** spawn an existing BONELAB NPC (Null Body, Ford, Crablet, …) with a `CrateSpawner` + `SpawnAISettings`. No custom prefab, no ragdoll authoring.
- **Custom humanoid route with support:** `marrow-npc-toolkit` (unofficial, official SDK 1.2.0, Patch 6 provider). It generates the native prefab from a Marrow Avatar, but requires private behaviour/locomotion/controller/pose/grip/material inputs you must supply, and is an experimental preview.
- **Manual route:** Extended SDK (MAINTAINED zip + `MarrowSDKExt` package). Build a `PuppetMaster` physics rig, `PuppetMasta.BehaviourPowerLegs`, `AIBrain`, `VisualDamageController`, `MarrowEntity`, `InteractableHostManager`, and `AgentLinkControl` yourself. Full control, highest risk; not runtime-proven in this KB. (NPC hit points are the behaviour's `SubBehaviourHealth`; `SLZ.Marrow.Health` is the avatar/player component and is **not** on a vanilla NPC root.)
- **Core wiring:** root `AIBrain.behaviour` → the `BehaviourPowerLegs` object; `AIBrain.puppetMaster` → the `Physics` object's `PuppetMaster`; `PuppetMaster.targetRoot` → the animated rig; `PuppetMaster.muscles` → 17 muscle bodies (16 humanoid + jaw).
- **Two `PuppetMasta` families exist.** `SLZ.Marrow.PuppetMasta.*` (game `SLZ.Marrow.dll`, in the Extended package) and `PuppetMasta.*` (game `Assembly-CSharp.dll`, in the MAINTAINED zip). The concrete `BehaviourPowerLegs` is the **`PuppetMasta.*`** (no `SLZ.Marrow.`) family. Mixing them produces missing scripts/type errors.
- **Official SDK alone cannot do this.** `Known Issues: Custom Spawnables unsupported` still applies to 1.2.1. Use Extended or the toolkit provider.
- **Animation is the hard part.** The humanoid Animator drives the animated *target rig* (a separate head/gaze Animator runs alongside); the visible skin is rebound from the `Physics` ragdoll bodies by `SkinnedBoneRebind`, so the mesh follows physics, not the Animator. `BehaviourPowerLegs` exposes dozens of animation events/states. There is no public schema for a from-scratch animation controller; clone a vanilla NPC controller or use the toolkit.

## 1. Choose a route

| Goal | Route | Risk |
|---|---|---|
| Place enemies in a custom level | Spawn existing NPC barcodes | Low |
| Change AI/health/damage behavior of an existing NPC | Code mod / Harmony | Medium |
| New humanoid character with native-style AI | `marrow-npc-toolkit` | Medium-high (preview, private inputs) |
| Full manual control over prefab/rig | Extended manual authoring | High (no official support, untested) |
| New non-humanoid/custom puppet | Manual + game behaviour class | Very high |

Do not start manual authoring unless you have already spawned a vanilla NPC and understand its hierarchy. The toolkit route is preferred for custom humanoids.

## 2. Vanilla reference: what a BONELAB NPC actually contains

Read from `N:\<BONELAB_INSTALL>\BONELAB_Steam_Windows64_Data\StreamingAssets\aa\StandaloneWindows64\bonelabcontent_spawnables_assets_spawnable\nullbody.bundle` (`Null Body`). Counts: 263 GameObjects/Transforms, 149 MonoBehaviours, 17 Rigidbodies + 17 ConfigurableJoints, 17 CapsuleColliders + 18 BoxColliders + 2 SphereColliders, 1 NavMeshAgent, 2 Animators, 1 Avatar, 4 SkinnedMeshRenderers.

### 2.1 Condensed hierarchy

```
NullBody (root)
├─ VisualDamageController    (hit renderers, damage visuals)
├─ AIBrain                   (behaviour + puppetMaster refs)
├─ InteractableHostManager   (hosts/grabbedHosts)
├─ AgentLinkControl          (navAgent, links, rigidbody/joint arrays)
├─ MarrowEntity              (tags/behaviours/bodies/joints/anchor)
├─ [Poolee/SpawnEvents plumbing]
├─ AiRig                     (LiteLoco + LocoController components)
│  ├─ BehaviourPowerLegs     (the concrete nav/combat behaviour)
│  ├─ NeutralRoot / Foot_L_neutral / Foot_R_neutral / Foot_L / Foot_R
│  ├─ Pelvis / Hip_L / Hip_R / Hand_L / Hand_R
│  └─ Tether
├─ Physics                   (PuppetMaster on this object)
│  └─ Root_M                 (the only direct child; the bodies branch beneath it)
│     ├─ Spine_M → Chest_M → Head_M → Jaw_M
│     ├─ Shoulder_L/R, Elbow_L/R, Wrist_L/R
│     ├─ Hip_L/R, Knee_L/R, Ankle_L/R
│     └─ per body: Rigidbody, collider, ConfigurableJoint, ImpactProperties,
│                  Muscle, MuscleCollisionBroadcaster, Grip, InteractableHost,
│                  MarrowBody/MarrowJoint, Tracker child
├─ brettEnemy@neutral        (Animator; animated target rig + head/gaze behaviour)
└─ char_voidNullmen          (Animator with no controller; SkinnedMeshRenderers = visible skin)
```

Evidence: `[local: N:\<BONELAB_INSTALL>\...\nullbody.bundle]` (UnityPy type-tree dump). The same shape appears in `ford.bundle` and `nullbodyagent.bundle` (17 bodies/joints, 2 Animators, 1 NavMeshAgent). The single `LODGroup` is on the target rig (`brettEnemy@neutral/SHJntGrp/…/Spine_02SHJnt`), not on `char_voidNullmen`.

**See also:** `39-custom-npcs-from-donor-ai.md` (donor catalog, inherit/preserve map, runtime clone sequence, spawn paths, legal envelope) and `40-npc-model-and-audio-replacement.md` (three-hierarchy model, per-muscle target table, LOD/rebind and audio inventory). This doc owns the type/field contracts and the authoring routes.

### 2.2 The 17 muscle bodies

`NullBody` uses 17 `Muscle` entries: the toolkit's 16 canonical roles plus the physical jaw —

`Root_M` (hips/root), `Spine_M`, `Chest_M`, `Head_M`, `Jaw_M`, `Shoulder_L`/`Elbow_L`/`Wrist_L`, `Shoulder_R`/`Elbow_R`/`Wrist_R`, `Hip_L`/`Knee_L`/`Ankle_L`, `Hip_R`/`Knee_R`/`Ankle_R`.

The toolkit's canonical 16-role anatomy is the same set minus `Jaw_M`; the optional 17th is the physical jaw.

`PuppetMaster.muscles` is an **explicit serialized array**, so its order is asset data, not a role convention, and it is *not* bone-hierarchy order. Measured on the shipped donor bundle (index → `Muscle.name`):

```
0 Root_M, 1 Hip_L, 2 Knee_L, 3 Ankle_L, 4 Hip_R, 5 Knee_R, 6 Ankle_R, 7 Spine_M, 8 Chest_M,
9 Head_M, 10 Shoulder_L, 11 Elbow_L, 12 Wrist_L, 13 Shoulder_R, 14 Elbow_R, 15 Wrist_R, 16 Jaw_M
```

The `Physics` hierarchy is different: `Root_M` is the only child of `Physics`, and the bodies branch under it (`Root_M/Spine_M/Chest_M/Head_M`, `Root_M/Hip_L/…`). Copy the donor's `muscles[]` with its `target` references instead of re-sorting; the toolkit's "legs-first" wording means the legs follow the root (indices 1–6), not that legs are index 0. `[local: N:\<BONELAB_INSTALL>\...\nullbody.bundle]` (UnityPy type-tree dump); measured index/target table: `40-npc-model-and-audio-replacement.md` §1.2.

### 2.3 Root component roles

| Component | Evidence | Role |
|---|---|---|
| `AIBrain` | `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/AIBrain.cs:89-93]` | Holds `behaviour` and `puppetMaster`; drives mental state/death/resurrect; extends `SpawnEvents`. |
| `VisualDamageController` | `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Combat/VisualDamageController.cs:98-102]`; shipped prefab | Damage visuals on the root: `Renderer[] Renderers`, `meshScaleFactor`, `hitScaleFactor`. Preserve it and re-point `Renderers` at your meshes. There is **no** `Health` component on a donor root (`GetComponent<Health>()` returns null); NPC hit points are the behaviour's `health` sub-behaviour (`SubBehaviourHealth.maxHitPoints`, `aggression` — §6.4). |
| `InteractableHostManager` | game `SLZ.Marrow.InteractableHostManager` | Manages the NPC's grabbable hosts (`hosts`, `grabbedHosts`). |
| `AgentLinkControl` | `[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/SLZ/Bonelab/AgentLinkControl.cs:1295-1321]` | NavMeshAgent + link traversal (climb/zip/jump) + rigidbody/joint arrays for the agent. |
| `MarrowEntity` | game `SLZ.Marrow.Interaction.MarrowEntity` | Culling/pooling/entity pose; fields `_tags`, `_behaviours`, `_bodies`, `_joints`, `_anchorBody`, `_poolee`. |
| `BehaviourPowerLegs` | `[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/BehaviourPowerLegs.cs:179-324]` | Concrete behaviour: resting/roam/investigate/agro/engaged, IK/face/hand-pose sub-behaviours, melee/throw. |
| `PuppetMaster` | `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/PuppetMaster.cs:601-659]` | Ragdoll solver: target root, muscles, state/mode, muscle weights/spring/damper. |

### 2.4 Two PuppetMaster namespaces — do not mix

| Family | Assembly | Examples | Where it comes from |
|---|---|---|---|
| `SLZ.Marrow.PuppetMasta.*` | `SLZ.Marrow.dll` | `PuppetMaster`, `Muscle`, `BaseEnemyConfig`, `SubBehaviourHealth/Sensors/Sfx`, `BehaviourBaseNav`, `BehaviourPuppet` | `MarrowSDKExt` package (`Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta`) |
| `PuppetMasta.*` (no `SLZ.Marrow.`) | `Assembly-CSharp.dll` | `BehaviourPowerLegs`, `BehaviourGrabbableBaseNav`, `BehaviourAnimatedStagger`, `BehaviourFall`, `SubBehaviourIk/Faceanim/HandPose/Balancer` | MAINTAINED/Labworks zip (`Scripts/Assembly-CSharp/PuppetMasta`) |

`AIBrain.behaviour` is typed `SLZ.Marrow.PuppetMasta.BehaviourBaseNav`. `PuppetMasta.BehaviourPowerLegs` derives through `BehaviourGrabbableBaseNav` → that base, so it satisfies the field. The reverse is not true: `SLZ.Marrow.PuppetMasta.BehaviourBaseNav` has no concrete power-legs implementation.

## 3. NPC data assets

### 3.1 `BaseEnemyConfig` (ScriptableObject)

`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BaseEnemyConfig.cs:60-153]`

| Field | Type | Purpose |
|---|---|---|
| `defaultSavePath` | `string` | Where a generated config is saved. |
| `puppetState` | `PuppetMaster.State` | `Alive`/`Dead`/`Frozen`. |
| `restingRange` | `float` | Rest detection radius. |
| `freezeWhileResting` | `bool` | Freeze ragdoll while resting. |
| `homeIsPost` | `bool` | Home transform is a post. |
| `activeRange` | `float` | Activation radius. |
| `roamSpeed` | `float` | Roam movement speed. |
| `roamRange` / `roamRange3D` | `Vector2` / `Vector3` | Roam area. |
| `roamAngSpeed`, `roamFrequency`, `roamWanders` | float/float/bool | Roam behavior. |
| `investigateRange` | `float` | Investigate radius. |
| `breakAgroTargetDistance` / `breakAgroHomeDistance` | `float` | Agro break conditions. |
| `agroedSpeed` / `agroedAngSpeed` | `float` | Chase speeds. |
| `meleeAttackMask` | `LayerMask` | Melee hit mask. |
| `enableThrowAttack`, `throwMaxRange`, `throwMinRange`, `throwCooldown`, `throwVelocity` | bool/floats | Throw attack. |
| `gunRange`, `gunCooldown`, `accuracy`, `reloadTime`, `clipSize`, `burstSize`, `desiredGunDistance` | floats/ints | Gun combat. |
| `baseColor`, `agroColor`, `fwdThresh`, `forcePath` | colors/float/bool | UI/path. |
| `sensorSettings` | `SensorSettings` | Vision mask/FOV. |
| `healthSettings` | `HealthSettings` | HP, appendage HP, stun, impact thresholds, aggression/irritability/placability/vengefulness. |
| `restingUsage` / `roamUsage` / `investigateUsage` / `engagedUsage` / `agroedUsage` | `SubBehaviourHealth.UsageSettings` | Per-state limb usage. |
| `locoState` | `BehaviourBaseNav.LocoState` | Standing/Walking/Fallen/GetUp/Jumping/InAir/Grappling. |
| `ApplyTo(BehaviourBaseNav)` / `ApplyFrom(BehaviourBaseNav)` | methods | Copy config onto/from a behaviour. |

`SensorSettings`: `blockVisionRaycast` (`LayerMask`), `visionFov` (`float`). `HealthSettings`: `maxHitPoints`, `maxAppendageHp`, `stunRecovery`, `maxStunSeconds`, `minHeadImpact`, `minSpineImpact`, `minLimbImpact`, `aggression`, `irritability`, `placability`, `vengefulness`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BaseEnemyConfig.cs:10-50]

### 3.2 `NPCProfile` / `EncounterProfile`

```csharp
[CreateAssetMenu(menuName = "StressLevelZero / NPC_Profile")]
public class NPCProfile : ScriptableObject {
    public Spawnable spawnable;          // crate ref + spawn policy
    public BaseEnemyConfig baseConfig;
}
[CreateAssetMenu(menuName = "StressLevelZero / EncounterProfile")]
public class EncounterProfile : ScriptableObject {
    public List<NPCProfile> npcProfileList;
}
```

`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/NPCProfile.cs:8-12]` `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/EncounterProfile.cs:7-9]`

`Spawnable` is the game struct that pairs `SpawnableCrateReference crateRef` with `SpawnPolicyData policyData`; an `NPCProfile` therefore points at a **packed spawnable crate**, not a bare prefab.

### 3.3 Spawn/encounter components

| Component | Key fields | Role |
|---|---|---|
| `SpawnAISettings : SpawnDecorator` | `overrideConfig`, `homeTransform`, `homeIsPost`, `investigateTimeout`, `roamArea`, `overrideRoam`, `roamXz/3D`, `roamSpeed`, `roamMode`, `waypointEvalMode`, `roamSpline`, `objectPoints`, `zone` | Per-spawn AI/roam override applied when a `CrateSpawner` spawns. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/SpawnAISettings.cs:10-56] |
| `SpawnGroup` | `encounterProfile`, `maxAlive`, `maxDead`, `totalSpawn`, `initialGroupDelay`, `spawnInterval`, `despawnInterval`, `spawners[]`, `hostileGroup`, `mentalMode` (NONE/INVESTIGATE/AGRO), `investigateTimeout` | One wave/group of NPCs driven by an `Encounter`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/SpawnGroup.cs:164-241] |
| `Encounter : ZoneLinkItem` | `spawnOrder` (PARALLEL/SERIES), `spawnGroups[]`, `encounterMusic`, `volume`, `loop`, `fadeIn/fadeOut`, `OnComplete` | Zone-triggered encounter controller. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/Encounter.cs:91-117] |
| `EncounterMonitor` | `encounter`, `maxConcurrent`, counts, `NPC_Display_Data` maps | UI/progress tracking for an encounter. |
| `RoamArea` | `roamScale`, `roamScale3D`, `uniformScale` | Defines roam extents. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/RoamArea.cs:5-19] |
| `NPC_Tracker` | `crateSpawners[]`, `registrationDelay`, `spawnedGoList`, `npcDataList` | Scene-level manager that tracks spawned NPCs. [game: Assembly-CSharp.dll] |

## 4. Route A — spawn an existing BONELAB NPC

This is the only route that does not require custom prefab authorship.

1. Create/select a level and an empty GameObject under the Zone that should activate it.
2. Add `CrateSpawner` (`GameObject → MarrowSDK → Crate Spawner`).
3. Assign a vanilla NPC crate. Real barcodes from the shipped BONELAB Content pallet:
   - Null Body — `c1534c5a-d82d-4f65-89fd-a4954e756c6c`
   - Null Body Agent — `c1534c5a-0e54-4d5b-bdb8-31754e756c6c`
   - Null Body Corrupted — `c1534c5a-2775-4009-9447-22d94e756c6c`
   - Ford — `c1534c5a-3fd8-4d50-9eaf-0695466f7264`
   - Crablet — `c1534c5a-4583-48b5-ac3f-eb9543726162`
   - Crablet Plus — `c1534c5a-af28-46cb-84c1-012343726162`
   - Null Rat — `c1534c5a-ef15-44c0-88ae-aebc4e756c6c`
   - Peasant Null — `SLZ.BONELAB.Content.Spawnable.NPCPeasantNull`
   
   Source: `[local: N:\<BONELAB_INSTALL>\...\StreamingAssets\aa\StandaloneWindows64\SLZ.BONELAB.Content.pallet.json]`.
4. Add `SpawnAISettings` to the spawner (or its spawned entity) to override config/home/roam; or add `SpawnAgro` for a simple aggro-on-enter trigger.
5. Parent the spawner under the linked Zone; leave `manualMode` off if the zone should spawn it, or on + Zone Event `SpawnSpawnable()` for manual control.
6. Ensure the area has a baked **NavMesh**; NPCs use `NavMeshAgent`.
7. Pack and test. Do not expect Editor Play mode to run the AI.

**When to stop here:** if you only need enemies in a level, this is the correct route. Copying the vanilla prefab and editing it is tempting but redistributing game content is not permitted and the prefab has deep dependencies on game assets.

## 5. Route B — `marrow-npc-toolkit` (custom humanoid NPC)

Unofficial guided toolkit that turns a Marrow Avatar into a Patch 6 native-style NPC. It is the most complete public workflow, but it is a **preview**, supports only the official SDK 1.2.0, and does not ship the private game behaviour/locomotion/controller/pose/grip/material inputs.

### 5.1 Requirements and install

- Unity **2021.3.16f1**, Android Build Support for Quest, Windows Build Support for PC.
- Official **Marrow SDK 1.2.0**. The maintained Extended SDK is **not supported** by the 0.5.0-preview.1 provider; do not install both.
- A legally usable humanoid character with SkinnedMeshRenderers.
- Install the core package, then the matching Patch 6 provider, both pinned to the same tag:
  `https://github.com/Vergil333/marrow-npc-toolkit.git?path=/Packages/com.vergil333.marrow-npc-toolkit#v0.5.0-preview.1`
  `https://github.com/Vergil333/marrow-npc-toolkit.git?path=/Packages/com.vergil333.marrow-npc-toolkit.patch6#v0.5.0-preview.1`
- Open `Project Settings → Marrow NPC Toolkit → Patch 6 Behaviour`, click **Install Patch 6 Project Declarations**. This copies eight declaration-only scripts into `Assets/MarrowNpcToolkit/Patch6Declarations/AssemblyCSharp` so their assembly identity is `Assembly-CSharp` (required for serialization binding).
- Assign the project-local behaviour, locomotion, controller, pose, grip, and material inputs you are lawfully allowed to use. The repository deliberately supplies none.
- Open `Tools → Marrow NPC Toolkit`.

Full steps: `[local: online/npc/marrow-npc-toolkit/Documentation/INSTALLATION.md]`, `[local: .../Packages/com.vergil333.marrow-npc-toolkit/Documentation~/getting-started.md]`.

### 5.2 Workflow

1. **Import Avatar** — choose an `AvatarCrate`, an existing Marrow Avatar prefab, or a raw FBX. For raw FBX, configure as Unity Humanoid and create a Marrow Avatar prefab. Done when Step 1 says Ready.
2. **Define NPC** — creates six assets: Avatar Source Profile, NPC Definition, Anatomy Profile (16 roles + optional jaw), Movement Profile, Build Profile, Audio Profile. The source Avatar is not modified. Audio starts Off; Small Pain/Big Pain/Death require clips if enabled; walk/run footsteps must be supplied together.
3. **Align Physics** —
   - 3A automatic fit creates 16 kinematic bodies (+ optional jaw) from the Avatar's body fit and bone lengths.
   - 3B review each body over the Avatar (cyan rig, blue auto-fit, green reviewed, orange selected); mirror left/right where applicable; save.
   - 3C generate a **Physics Preview** prefab with `AnimationRoot` + `Physics` hierarchies. It does **not** contain PuppetMaster/AI/health/pooling yet.
   - 3D recalculate movement from the Avatar (leg lengths, eye/body/sole/hip measurements, gait/navigation multipliers).
4. **Check NPC Readiness** — read-only doctor: physics ready, review status, native provider capability (AI/movement, pooling, grips, gaze, jaw, audio, secondary motion). Missing provider capability cannot be fixed by collider tweaks.
5. **Build & Test** —
   - 5A generate the native NPC prefab + durable build receipt (two-pass save/reload validation).
   - 5B create/update the GUID-bound Pallet + SpawnableCrate (barcodes stable).
   - 5C pack the whole pallet for Quest/Android or Windows; the toolkit restores the starting platform.
   - Cold-test spawn, movement, damage, knockdown/recovery, death, pooling, grabs, gaze, jaw, audio in BONELAB.

### 5.3 What the generated prefab is

The generated prefab intentionally contains **no** NPC Toolkit component and no reference to authoring profiles. It is content bound to BONELAB runtime types. The provider adds native components and serialized references; the toolkit validates a semantic fingerprint across two builds. Never hand-edit the generated prefab if you intend to rebuild; change the profiles and regenerate.

### 5.4 Known limitations (0.5.0-preview.1)

- Only **Eve** completed the live runtime matrix; general humanoid support is not proven.
- **Hostile pursuit is not reliable**; do not advertise it as a complete enemy NPC solution.
- Gaze may initialize looking left or acquire the player late.
- Windows output is structurally packed but has not completed a clean Windows BONELAB runtime test.
- Physical jaw and breast secondary motion require valid source mappings.
- The provider is **Patch 6-specific**; it refuses unknown schemas after a game/SDK update. It does not support the maintained Extended SDK.
- `marrow-npc-toolkit` is **not** an official SLZ product and is not included in this KB.

## 6. Route C — manual Extended NPC

Only attempt this after Route A works and you have inspected a vanilla NPC. Manual authoring is not officially supported, and the exact runtime behavior below is `[INFERENCE]` from the vanilla hierarchy and type contracts; it was not spawned in this KB. For the alternative — cloning a shipped donor's `AIBrain`/behaviour at runtime instead of authoring — see `39-custom-npcs-from-donor-ai.md`; to replace a donor's model/audio, see `40-npc-model-and-audio-replacement.md`.

### 6.1 Project setup

- Unity **2021.3.16f1**, 3D Built-in Core template.
- Extended stack: `MarrowSDKExt` git package (1.2.1) + `Marrow-ExtendedSDK-MAINTAINED` zip in `Assets/`; no official SDK/Backlot; Backlot Standalone only if needed. See `05-extended-sdk.md`.
- Required classes and where they come from:

| Class | Source |
|---|---|
| `AIBrain`, `VisualDamageController`, `MarrowEntity`, `InteractableHostManager`, `PuppetMaster`, `Muscle`, `BaseEnemyConfig`, `SubBehaviourHealth/Sensors/Sfx`, `BehaviourBaseNav`, `SpawnAISettings`, `SpawnGroup`, `Encounter`, `NPCProfile`, `EncounterProfile` | `MarrowSDKExt` package |
| `PuppetMasta.BehaviourPowerLegs`, `BehaviourGrabbableBaseNav`, `SubBehaviourIk`, `SubBehaviourFaceanim`, `SubBehaviourHandPose`, `SubBehaviourBalancer` | MAINTAINED zip (`Assembly-CSharp`) |
| `AgentLinkControl`, `NPC_Tracker`, `NPC_Data`/`Arena_NPC_Data` (optional) | MAINTAINED zip / game Assembly-CSharp |

### 6.2 Source character

Use a Marrow Avatar prefab (humanoid rig, body/head/hair meshes, wrists/eyes). The avatar does not need to be packed yet, but its bone names/axes must be stable. The visuals and the physics bodies are separate hierarchies; do not put colliders on the visible skinned mesh. Avatar authoring/runtime deep dives: `33-avatar-modding-and-import.md`, `34-avatar-runtime-and-selection.md`, `35-avatar-performance-and-case-studies.md`.

### 6.3 Build the physics rig

Create a `Physics` child under the NPC root. For each of the 16 canonical roles (plus optional `Jaw_M`), create a body object with:

- `Rigidbody` (mass ~0.3–3 kg depending on body part)
- `CapsuleCollider` (or `BoxCollider` for jaw/hand/foot where appropriate)
- `ConfigurableJoint` connecting to the parent body
- `Muscle` (`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/Muscle.cs:77-116]`): `name`, `target` (animated bone), `props`, `state`, `parentIndexes`, `childIndexes`, `broadcaster`, `jointBreakBroadcaster`, `marrowJoint`, `marrowBody`
- `MuscleCollisionBroadcaster`, `JointBreakBroadcaster`, `MarrowBody`, `MarrowJoint`
- `ImpactProperties` (surface data card, decal type, megaPascal modifier)
- `Grip`/`InteractableHost` on limbs/hands for grabbing
- A `Tracker[...]` child with `MarrowEntity`/collider on the vanilla prefab; reproduce if you need tracking/culling

`PuppetMaster` goes on the `Physics` object and owns the array:

| Field | Type | Notes |
|---|---|---|
| `humanoidConfig` | `PuppetMasterHumanoidConfig` | Optional shared muscle mapping; can be null if muscles are explicit. |
| `targetRoot` | `Transform` | The animated rig root (the source of target poses). |
| `state` | `PuppetMaster.State` | `Alive` / `Dead` / `Frozen`. |
| `stateSettings` | `StateSettings` | Kill duration, dead muscle weight/damper, freeze velocity, limits/collisions on kill. |
| `mode` | `PuppetMaster.Mode` | `Active` / `Disabled`. |
| `blendTime` | `float` | Active↔Disabled blend. |
| `solverIterationCount` | `int` | Per-muscle Rigidbody solver iterations. |
| `mappingWeight`, `muscleWeight`, `muscleSpring`, `muscleDamper` | `float` | Pose mapping and joint drive. |
| `updateJointAnchors` | `bool` | Accurate anchors for bones between muscles; more expensive. |
| `angularLimits`, `internalCollisions` | `bool` | Joint limits / muscle self-collision. |
| `muscles` | `Muscle[]` | 17 entries; explicit serialized order — copy the donor array (see §2.2). |
| `cullAnimators`, `cullableAnimators`, `solvers` | arrays | Culling/solver plumbing. |

`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/PuppetMaster.cs:601-659]`

Set `targetRoot` to the animated hierarchy, and every muscle's `target` to the corresponding animated bone. If `humanoidConfig` is used, `PuppetMasterHumanoidConfig.muscles[]` maps `HumanBodyBones` + `Muscle.Props`; otherwise configure each `Muscle.props` manually.

### 6.4 Add the behaviour

Add `PuppetMasta.BehaviourPowerLegs` to an `AiRig` object (a child of the root, sibling of `Physics`). It derives:

`BehaviourPowerLegs : BehaviourGrabbableBaseNav : SLZ.Marrow.PuppetMasta.BehaviourBaseNav : BehaviourBase`

Key fields:

| Field | Type | Purpose |
|---|---|---|
| `puppetMaster` | `PuppetMaster` | Ragdoll owner. |
| `ik` | `SubBehaviourIk` | Foot/arm IK targets. |
| `faceAnim` | `SubBehaviourFaceanim` | Face animation/audio. |
| `handPoser` | `SubBehaviourHandPose` | Open/Fist/Pistol hand poses + refs. |
| `scaleFactor` | `float` | Animation/scale correction. |
| `combatProficiency`, `agroState` | `CombatType` flags | WildPunch/FistFight. |
| `meleeRange`, `desiredMeleeDistance`, `meleeCooldown` | `float` | Melee. |
| `spawnable`, `throwSpeed`, `throwGap` | `Spawnable`/floats | Throw attack. |
| `standingIdle` | `EnemyPoseData` | Standing pose. |
| `engagedMode`, `desiredDistance`, `followPlayer` | enum/floats | Engaged behavior (Mirror/Follow/Stay/Hide). |
| `overrideConfig` / inherited `prefabConfig` | `BaseEnemyConfig` | AI/health/movement config. |

`[src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/BehaviourPowerLegs.cs:179-324]`

Base `BehaviourBaseNav` fields (roam/agro) include `restingRange`, `activeRange`, `roamSpeed`, `roamRange`, `roamWander`, `roamMode` (`ZONE/ZONE3D/WAYPOINTS/LEGACY`), `waypointEvalMode` (`LINEAR/PING_PONG/RANDOM/RANDOM_MIN_TIME`), `investigateRange`, `breakAgroTargetDistance`, `meleeAttackMask`, `enableThrowAttack`, etc. `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BehaviourBaseNav.cs:55-127]`

Add the sub-behaviours on the same/child objects and assign them to the behaviour's fields — `BehaviourBaseNav` holds `sensors`, `sfx` and `health`; `BehaviourPowerLegs` adds `ik`, `faceAnim` and `handPoser`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BehaviourBaseNav.cs:199-203]

- `SubBehaviourHealth` — `maxHitPoints`, `maxAppendageHp`, `stunRecovery`, `maxStunSeconds`, `minHeadImpact`, `minSpineImpact`, `minLimbImpact`, `isOrganic`, `bluntMult`, `stabMult`, `pierceMult`, `muscles`, `aggression`, `irritability`, `placability`, `vengefulness`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourHealth.cs:43-121]
- `SubBehaviourSensors` — `blockVisionRaycast`, `visionFov`, `forceSensorsFeet/Hands/Body`, `target`, `selfTrp`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourSensors.cs:23-45]
- `SubBehaviourSfx` — `agro`, `unAgro`, `painSmall`, `painBig`, `death`, `jumpCharge`, `jump`, `small/medium/largeEffort`, `attack1/2`, impact clips, loops, `impactSource`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourSfx.cs:10-53]
- `SubBehaviourFaceanim` — `faceAnimEnabled`, `mouthTran`, face event clips/indices. [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourFaceanim.cs:30-32]
- `SubBehaviourHandPose` — `OpenHand`, `Fist`, `Pistol`, `PistolOffhand`, `leftHandRefs`, `rightHandRefs`. [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourHandPose.cs:55-63]
- `SubBehaviourIk` — `footIkOn`, `footIkSolvers`, `armIkSolvers`, `lfHandTarget`, `rtHandTarget`, humanoid constraint refs. [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourIk.cs:12-37]

### 6.5 Wire the root

| Component | Wiring |
|---|---|
| `AIBrain` | `behaviour` = the `BehaviourPowerLegs`; `puppetMaster` = the `PuppetMaster`; `dontClearBaseConfig` = false unless you want to preserve a runtime config. |
| `VisualDamageController` | `Renderers[]` = your hit renderers, `meshScaleFactor`/`hitScaleFactor`. Vanilla ships no `Health` component here; hit points come from the behaviour's `health` (`SubBehaviourHealth.maxHitPoints` / `BaseEnemyConfig.healthSettings`). |
| `InteractableHostManager` | Collect the NPC `InteractableHost`s and grabbed hosts. |
| `MarrowEntity` | Tags, behaviours, bodies, joints, anchor body, Poolee. Needed for culling/pooling. |
| `AgentLinkControl` | `navAgent`, `brain`, `triggerProxy`, `baseBehaviour` (the behaviour), `legBehaviour` (the `BehaviourPowerLegs`), `_puppet`, rigidbody/joint arrays. Optional only if you use a simpler nav path; vanilla NPCs include it. |
| `NavMeshAgent` | On the `AiRig` or root; radius/height/speed from the character. |
| `Poolee`/`SpawnEvents` | Pooling/spawn callbacks; `AIBrain` extends `SpawnEvents`. |

Observed vanilla root components: `VisualDamageController`, `AIBrain`, `InteractableHostManager`, `AgentLinkControl`, `MarrowEntity`, plus transform/poolee plumbing. `AIBrain` references `BehaviourPowerLegs` and `PuppetMaster`; `PuppetMaster` is on the `Physics` child. `[local: N:\...\nullbody.bundle]`

### 6.6 Create the config assets

1. Create a `BaseEnemyConfig` asset and fill health/sensor/roam/agro values. It is a `ScriptableObject`; `overrideConfig` on `BehaviourPowerLegs` or `SpawnAISettings` can point at it.
2. Create an `NPCProfile` (`Create → StressLevelZero → NPC_Profile`). Set `spawnable` to a `Spawnable` referencing the NPC's `SpawnableCrate`, and `baseConfig` to the config.
3. Optional: create an `EncounterProfile` and add NPCProfiles to its list for wave encounters.

### 6.7 Spawn and encounter wiring

**Simple placed NPC:**

```
Zone (trigger)
└─ CrateSpawner (SpawnableCrate = your NPC crate)
   └─ SpawnAISettings (overrideConfig, homeTransform, roamArea, roamMode)
```

**Wave encounter:**

```
Zone + Encounter (spawnOrder, spawnGroups, music)
├─ SpawnGroup A (encounterProfile, maxAlive, maxDead, totalSpawn, spawnInterval)
│  └─ spawners[] = CrateSpawners
└─ SpawnGroup B ...
```

`Encounter` is a `ZoneLinkItem`; it reacts to the zone it is attached to. `SpawnGroup.spawners` are `CrateSpawner[]`; `SpawnGroup.encounterProfile` selects which `NPCProfile`s are used. `EncounterMonitor` can track counts/UI. `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/SpawnGroup.cs:164-241]` `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/Encounter.cs:91-117]`

**Roam:** add `RoamArea` (scale) and set `SpawnAISettings.roamArea`/`overrideRoam` or `BehaviourBaseNav.roamArea`. Use a baked NavMesh; roam modes `ZONE/ZONE3D/WAYPOINTS/LEGACY` need the matching scene data.

### 6.8 Crate and pallet

- Create a `SpawnableCrate` whose main asset is the NPC prefab.
- Set `SpawnPolicyData` appropriate for NPCs (pool size, max alive). The exact policy values are game-side; clone a vanilla NPC crate's policy if possible.
- Pack the pallet, install to `%LocalLow%\...\BONELAB\Mods`, and test with a `CrateSpawner`.

### 6.9 Test checklist

- Spawns at all (no missing scripts, no null refs in `Player.log`).
- Stands on the NavMesh; does not fall through or explode.
- Idle/roam/investigate/agro transitions occur.
- Takes damage, staggers, dies, ragdolls, and recovers.
- Can be grabbed/held; hands/grips work.
- Pooling: despawn/respawn twice without duplicate bodies.
- Save/load and scene reload.
- Quest and PC builds separately.

## 7. Field reference (quick)

### 7.1 `AIBrain`

| Field | Type |
|---|---|
| `behaviour` | `SLZ.Marrow.PuppetMasta.BehaviourBaseNav` |
| `puppetMaster` | `PuppetMaster` |
| `dontClearBaseConfig` | `bool` |
| `isDead` | `bool` (hidden) |

### 7.2 `Health` (avatar/player type — not an NPC root component)

`healthMode`, `max_Health`, `curr_Health`, `alive`, `stunActive`, `deathIsImminent`, `Renderers[]`, `meshScaleFactor`, `hitScaleFactor`; methods `TAKEDAMAGE`, `Death`, `Respawn`, `SetFullHealth`, `SetUsage`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Health.cs:108-193]

On an NPC the same roles are split: damage visuals live on `VisualDamageController.Renderers` (§2.3) and hit points on the behaviour's `SubBehaviourHealth` (§6.4). Do not attach `Health` to an NPC clone expecting donor behaviour — no sampled donor prefab carries it.

### 7.3 `AgentLinkControl`

`totalMass`, `jointForceMult`, `navAgent`, `brain`, `triggerProxy`, `baseBehaviour`, `legBehaviour`, `_puppet`, rigidbody/joint arrays, link/zip state. [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/SLZ/Bonelab/AgentLinkControl.cs:1295-1321]

### 7.4 `SpawnAISettings` / `SpawnGroup` / `Encounter`

See §3.3. Notable defaults: `SpawnAISettings.roamSpeed` tooltip says LegBehaviours 1.35, Omni 2.5, Crablet 1. `SpawnGroup.mentalMode` is `NONE/INVESTIGATE/AGRO`; `Encounter.spawnOrder` is `PARALLEL/SERIES`.

### 7.5 `PuppetMaster` enums

`State { Alive, Dead, Frozen }`, `Mode { Active, Disabled }`; `StateSettings` has `killDuration`, `deadMuscleWeight`, `deadMuscleDamper`, `maxFreezeSqrVelocity`, `enableAngularLimitsOnKill`, `enableInternalCollisionsOnKill`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/PuppetMaster.cs:777-835]

## 8. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| NPC T-poses, no AI | Missing `BehaviourPowerLegs`/`AIBrain` wiring, or no Animator | Assign `AIBrain.behaviour`/`puppetMaster`; use a humanoid Animator + controller. |
| NPC falls through the floor | No colliders/rigidbodies on physics bodies, or no NavMesh | Build the 17-body rig; bake NavMesh; check layer collisions. |
| Ragdoll explodes on spawn | Muscle order/targets wrong, joints misconfigured | Copy the donor's `muscles` array order (no fixed role order; see §2.2); match each `Muscle.target` to its animated bone; lower muscle spring/weight. |
| `Missing (Mono Script)` on NPC components | Wrong fork/GUID; stale example; official+Extended mixed | Use MAINTAINED zip + matching package; rebuild components from `SLZ.Marrow.*`/`PuppetMasta.*` types. |
| `The namespace ... already contains a definition` | Official SDK and Extended installed together, or two zips | Remove one SDK/zip. |
| NPC never moves | No `NavMeshAgent`, no NavMesh, or `BehaviourBaseNav` disabled | Add agent, bake NavMesh, check `MentalState`/ranges. |
| NPC does not chase the player | Hostile pursuit is unreliable in the toolkit preview; config/agro distances wrong | Verify `mentalMode=AGRO`, `breakAgro...` distances, `agroedSpeed`; test vanilla NPC first. |
| NPC ignores spawner | Spawner not under an active Zone / manual mode without event | Parent under Zone or call `SpawnSpawnable()` from a Zone Event. |
| Pooling duplicates bodies / stale NPC | Despawn not going through `AssetSpawner`/`Poolee` | Spawn/despawn via the game pool; test twice. |
| Toolkit preflight fails after update | Patch contract changed; provider refuses unknown schema | Use the matching provider patch; do not force it. |
| Toolkit says no provider capability | Private inputs missing (behaviour/locomotion/controller/pose/grip/material) | Assign lawful project-local inputs; check the provider settings page. |
| Windows pack works but game fails | Toolkit preview has no clean Windows runtime proof | Test on Windows; fall back to Quest-verified output. |
| NPC invisible but spawns | Visual Animator/SkinnedMeshRenderer not under the generated `AnimationRoot` | Keep the source Avatar hierarchy; do not flatten it. |

## 9. Compatibility and legal

| Route | SDK | Game | Status |
|---|---|---|---|
| Spawn vanilla NPC | Official 1.2.x | Patch 6 | Supported |
| Toolkit 0.5.0-preview.1 | Official 1.2.0 | Patch 6 exact | Experimental; Eve-only runtime proof; hostile pursuit unreliable |
| Manual Extended | Extended 1.2.1 + MAINTAINED zip | Patch 6-era | Community, untested in this KB |
| Code mod behavior | MelonLoader/BoneLib | 1.744.58126 | Community |

- Do not redistribute BONELAB prefabs, animations, audio, textures, or the toolkit's private provider inputs. The toolkit is MIT but explicitly excludes game assets.
- The official SDK's custom-spawnable gap is the reason all custom NPC routes are community-only. A future SDK/game patch can invalidate dummy schemas and generated prefabs.

## Verification notes

- Read `nullbody.bundle`, `ford.bundle`, `nullbodyagent.bundle` with UnityPy 1.25.4: component counts and hierarchy; found `AIBrain` root, `BehaviourPowerLegs` under `AiRig`, `PuppetMaster` under `Physics`, 17 muscles, `AgentLinkControl`, `VisualDamageController`, `MarrowEntity`, `InteractableHostManager` (no `Health` component on any donor root).
- Read Extended dummies for `AIBrain`, `PuppetMaster`, `Muscle`, `BaseEnemyConfig`, `SubBehaviourHealth/Sensors/Sfx`, `BehaviourBaseNav`, `BehaviourPowerLegs`, `AgentLinkControl`, `SpawnAISettings`, `SpawnGroup`, `Encounter`, `NPCProfile`, `EncounterProfile`, `RoamArea`; every cited line was checked by the KB citation validator.
- Read `marrow-npc-toolkit` README, INSTALLATION, COMPATIBILITY, KNOWN_ISSUES, architecture, getting-started, pallet-packing, spawnable-crate-preparation.
- Vanilla barcodes read from `SLZ.BONELAB.Content.pallet.json`.
- No Unity Editor, no BONELAB spawn test, no toolkit run. Manual runtime claims are `[INFERENCE]`.

## Open questions

- What exact Animator Controller states/parameters does `BehaviourPowerLegs` require? The vanilla controller is game content; the toolkit provider is the only public route that generates a compatible prefab.
- Is `AgentLinkControl` mandatory for simple ground NPCs, or only for link/climb traversal? Vanilla includes it; no minimal test was run.
- Which `SpawnPolicyData` values do vanilla NPC crates use? The packed pallet exposes the crate but not the policy asset contents.
- Does the current game load a manually built NPC prefab from a pallet without game-side validation? Only a runtime test can settle this.
