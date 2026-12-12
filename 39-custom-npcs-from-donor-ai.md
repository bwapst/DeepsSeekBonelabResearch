---
title: Custom NPCs from a donor NPC's AI — runtime clone, reskin, spawn, and pooling
applies_to: BONELAB 1.744.58126 (Patch 6) / Marrow SDK 1.2.0–1.2.1 / Extended Marrow SDK 1.2.1 / BoneLib 3.1.4
confidence: high for type/member names, donor barcodes, prefab composition and bundle contents; medium for the runtime clone sequence (IL2CPP method bodies are not readable in the interop assemblies); low for in-game behavior (nothing was spawned or run)
last_verified: 2026-12-12
---

# Custom NPCs from a donor NPC's AI

This doc owns the **runtime donor-clone pipeline**: which vanilla NPC to use as the AI/ragdoll donor, what
the clone inherits, how a code mod spawns and reskins it while preserving behaviour, how custom model and
audio assets reach the mod, how the result is spawned and pooled, what AI configuration can be overridden,
and what may not be shipped.

It does **not** own the three NPC authoring routes or the vanilla hierarchy (doc
[`18-npc-creation.md`](18-npc-creation.md)), the `PuppetMaster`/`AIBrain` field tables (doc
[`05b-extended-weapon-authoring.md`](05b-extended-weapon-authoring.md) §6), the code/content boundary and
class injection (doc [`20-custom-runtime-components.md`](20-custom-runtime-components.md)), spawn recipes
(doc [`14-code-mod-recipes.md`](14-code-mod-recipes.md)), the bone/muscle/Animator contract and the exact
mesh/audio replacement procedure (doc [`40-npc-model-and-audio-replacement.md`](40-npc-model-and-audio-replacement.md)),
avatar face/eye behavior (doc [`37-avatar-animation-and-face-tracking.md`](37-avatar-animation-and-face-tracking.md)),
or the audio data-card model (doc [`32-audio-and-vfx.md`](32-audio-and-vfx.md)). Link, don't duplicate.

**Evidence basis.** Barcodes and titles were read from the shipped content pallet JSON. Prefab composition
(GameObjects, `SkinnedMeshRenderer` counts, `Animator`/`NavMeshAgent` counts, component class names, muscle
counts, config objects) was read from the shipped spawnable bundles with UnityPy 1.25.4 (read-only). Type
and member surfaces come from the Extended dummies and the game interop assemblies. **No Unity Editor run
and no BONELAB spawn test were performed for this doc**; every behavioral statement below is either
source-visible metadata or explicitly marked `[INFERENCE]`.

## TL;DR

- **Clone the donor by spawning it, not by copying the prefab.** The vanilla prefab is not in your project,
  its assets are not in your catalog, and it cannot be redistributed. Spawning the installed crate always
  yields the current, fully wired NPC. [local: `nullbody.bundle`] [local: `SLZ.BONELAB.Content.pallet.json`]
- **The donor gives you a complete NPC:** `AIBrain` + `PuppetMasta.BehaviourPowerLegs` (or
  `BehaviourCrablet`/`BehaviourOmniwheel`), a `PuppetMaster` ragdoll with 2–17 muscle bodies, the
  `LiteLoco`/`AgentLinkControl` navigation stack, the inline `sensors`/`health`/`sfx`/`ik`/`faceAnim`/
  `handPoser` sub-behaviours, `VisualDamageController`, `MarrowEntity`, and `Poolee`. Reskinning touches
  the visual hierarchy and the clip fields, nothing else. [local: `nullbody.bundle`] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BehaviourBaseNav.cs:55-59]
- **Preserve the physics branch and the animated target root.** `PuppetMaster.targetRoot` points at the
  donor's animated skeleton (`brettEnemy@neutral` on Null Body); every `Muscle.target` reads from it.
  Reparenting or disabling it produces a T-pose or an exploding ragdoll. The visible skin is a separate
  render chain bound to the **`Physics` ragdoll bodies**, and that is what you replace. [local: `nullbody.bundle`]
- **Four registration routes:** direct `AssetSpawner` spawn; a BoneLib/BoneMenu button; a
  `CrateSpawner`-placed donor plus a detour/patch that reskins on spawn; or a custom pallet prefab carrying
  an injected component that spawns the donor for you. Each is a different ownership/persistence contract.
- **Custom assets reach the mod three ways:** an embedded `AssetBundle` in the DLL, a loose `AssetBundle`
  next to the DLL, or a packed pallet asset loaded through `MarrowAsset`/`MonoDisc`. Only the last one gives
  you the warehouse/catalog/unload path.
- **AI overrides:** `SpawnAISettings.overrideConfig` only runs through a `CrateSpawner` decorator; a
  direct-spawn clone must call `AIBrain.SetBaseConfig` or `BehaviourBaseNav.ApplyOverrideConfig`.
  `AIBrain.dontClearBaseConfig` controls whether the baked prefab config survives pool reuse. A partial
  `BaseEnemyConfig` (zeroed `UsageSettings`/`healthSettings`) disables muscles on reactivation.
- **Ship your model, materials, and clips — never the donor's.** Donor prefabs, controllers, clips, textures,
  and the config asset are Stress Level Zero content; a pallet that embeds them is redistribution.

## 1. Donor catalog

All barcodes and titles below are crate entries in the shipped `SLZ.BONELAB.Content` pallet, and the
bone/muscle/behaviour columns come from the matching bundle in
`.../StreamingAssets/aa/StandaloneWindows64/bonelabcontent_spawnables_assets_spawnable/`.

| Donor | Barcode | Behaviour class | Muscle bodies | Visual/rig footprint | Good for |
|---|---|---|---:|---|---|
| Null Body | `c1534c5a-d82d-4f65-89fd-a4954e756c6c` | `PuppetMasta.BehaviourPowerLegs` | 17 | 263 GOs, 4 LOD SMRs, 2 Animators, 1 NavMeshAgent, `EyeAndHeadAnimator`, `FootstepSFX` | Baseline humanoid; the canonical reference prefab |
| Null Body Agent | `c1534c5a-0e54-4d5b-bdb8-31754e756c6c` | `BehaviourPowerLegs` | 17 | Same shape as Null Body | Same AI/rig; alternate skin |
| Null Body Corrupted | `c1534c5a-2775-4009-9447-22d94e756c6c` | `BehaviourPowerLegs` | 17 | Same shape as Null Body | Same AI/rig; corrupted skin/fx |
| Ford | `c1534c5a-3fd8-4d50-9eaf-0695466f7264` | `BehaviourPowerLegs` | 17 | 323 GOs, 24 SMRs (face/hair/hands), 1 Animator, `EyeAndHeadAnimator` | Humanoid with the most complete face/hand art |
| Peasant Null / Female A–C / Male A–C | `SLZ.BONELAB.Content.Spawnable.NPCPeasantNull` / `…NPCPeasantFemL/M/S` / `…NPCPeasantMaleL/M/S` | `BehaviourPowerLegs` | 17 | 265 GOs, 8 SMRs, 1 Animator, `EyeAndHeadAnimator` (Peasant Female B — `…NPCPeasantFemM`: 269 GOs, 12 SMRs) | Humanoid with alternate proportions |
| Security Guard | `SLZ.BONELAB.Content.Spawnable.NPCSecurityGuard` | `BehaviourPowerLegs` | 17 | 265 GOs, 8 SMRs, 1 Animator | Humanoid with a uniform silhouette |
| Early Exit Zombie | `c1534c5a-2ab7-46fe-b0d6-7495466f7264` | `BehaviourPowerLegs` | 17 | 267 GOs, 8 SMRs, 1 Animator | Humanoid, horror skin |
| Skeleton / Steel / Fire Mage | `c1534c5a-de57-4aa0-9021-5832536b656c` / `c1534c5a-a750-44ca-9730-b487536b656c` / `c1534c5a-bd53-469d-97f1-165e4e504353` | `BehaviourPowerLegs` | 17 | 267 GOs, 4 SMRs, 2 Animators | Humanoid, non-flesh silhouette |
| Crablet | `c1534c5a-4583-48b5-ac3f-eb9543726162` | `SLZ.Bonelab.BehaviourCrablet` | 9 | 76 GOs, 1 SMR, 1 Animator | Low, non-humanoid crawler |
| Crablet Plus | `c1534c5a-af28-46cb-84c1-012343726162` | `BehaviourCrablet` | 9 | 85 GOs, 1 SMR, 1 Animator | Same behaviour, larger/stronger variant |
| Null Rat | `c1534c5a-ef15-44c0-88ae-aebc4e756c6c` | `SLZ.Bonelab.BehaviourOmniwheel` | 2 | 31 GOs, 2 SMRs, 2 Animators, **no `AgentLinkControl`** | Tiny wheeled pest; minimal hierarchy |
| Omni Projector | `c1534c5a-9c8a-47b8-8ceb-70b3456e656d` | `BehaviourOmniwheel` | 6 | 233 GOs, 2 SMRs, 3 Animators, `Gun` + `GunSFX` | Wheeled **armed** NPC |
| Omni Projector Hazmat | `c1534c5a-7c6d-4f53-b61c-e4024f6d6e69` | `BehaviourOmniwheel` | 6 | Same as Omni Projector | Armed variant |
| Cultist | `SLZ.BONELAB.Content.Spawnable.NPCCultist` | `BehaviourOmniwheel` | 6 | 312 GOs, 3 SMRs, 4 Animators, `Gun` + `GunSFX` | Armed humanoid-shaped omniwheel |
| Omni Turret | `c1534c5a-0df5-495d-8421-75834f6d6e69` | `BehaviourOmniwheel` (`prefabConfig = OmniTurret_Default_1`) | 4 | 69 GOs, 0 SMRs, 2 Animators, `Gun` + `GunSFX` | Fixed gun platform |
| Void Turret | `c1534c5a-290e-4d56-9b8e-ad95566f6964` | `BehaviourOmniwheel` | 4 | 43 GOs, 0 SMRs, `Gun` + `GunSFX` | Fixed gun platform |
| Target Rat | `SLZ.BONELAB.Content.Spawnable.TargetRat` | none (`Poolee` only) | 0 | 63 GOs, no brain | **Not** an AI donor; a target prop |

Sources: barcodes/titles `[local: N:\<BONELAB_INSTALL>\...\StreamingAssets\aa\StandaloneWindows64\SLZ.BONELAB.Content.pallet.json]`;
counts and classes `[local: ...\bonelabcontent_spawnables_assets_spawnable\{nullbody,ford,peasantnull,crablet,nullrat,cultist,omniprojector,omniturret,voidturret}.bundle]`;
BoneLib's NPC list also enumerates the same set `[local: Mods/BoneLib.dll → BoneLib.CommonBarcodes.NPCs]`.
`CommonBarcodes.NPCs.All` is the practical startup list for a donor picker; it includes the GUID and
semantic barcode forms. `[local: Mods/BoneLib.dll → CommonBarcodes.NPCs.All]`

**Which donor to pick.** For a humanoid custom character, use **Null Body** (clean 4-LOD visual split,
2 Animators, complete `EyeAndHeadAnimator`/`FootstepSFX`) or **Ford** (most complete face/hand art). Use
Crablet/Null Rat/Omniwheel donors only if the custom model is genuinely non-humanoid: their behaviour
classes are not `BehaviourPowerLegs`, and no amount of mesh work turns them into a biped.

**What "inherit" means here.** A spawned donor already satisfies every serialized reference in the NPC:
`AIBrain.behaviour` points at the concrete behaviour component, `AIBrain.puppetMaster` points at the
`Physics` branch's `PuppetMaster`, the `PuppetMaster.muscles[]` targets point at the animated skeleton, and
`Poolee`/`MarrowEntity` already know the instance. Nothing needs to be rewired for a reskin; rewiring is
what breaks it. [local: `nullbody.bundle`] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/AIBrain.cs:89-93]

## 2. What the clone inherits — preserve map

| Layer | Donor objects (Null Body names) | Clone rule |
|---|---|---|
| Brain / state | `AIBrain` on the root: `behaviour`, `puppetMaster`, `dontClearBaseConfig`, `isDead`, `onDeathDelegate`/`onResurrectDelegate`/`onNPC_DeathDelegate` | **Preserve.** Hook the delegates for custom death/respawn logic; do not replace the brain. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/AIBrain.cs:89-112] |
| Behaviour | `AiRig/BehaviourPowerLegs` (`PuppetMasta.BehaviourPowerLegs`); inline `sensors`, `health`, `sfx`, `ik`, `faceAnim`, `handPoser`; `overrideConfig`/`prefabConfig`; `eyeTran`, `standingIdle`, `spawnable` | **Preserve** the component and its target references. Replace only clip arrays and, deliberately, config values. [local: `nullbody.bundle`] [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/SubBehaviourFaceanim.cs:30-32] |
| Navigation | `AgentLinkControl` on the root; `NavMeshAgent`; `AiRig` (`LiteLoco` + `LocoController` components) | **Preserve.** Removing `AgentLinkControl` or the agent silently disables chase/traversal. Null Rat has no `AgentLinkControl`, so do not add one blindly. |
| Ragdoll | `Physics/PuppetMaster`: `targetRoot`, `state`, `mode`, `muscles[17]`, `mappingWeight`, `muscleWeight`, `muscleSpring`, `muscleDamper`, joint anchors | **Preserve.** `targetRoot` is `brettEnemy@neutral` on Null Body. Do not reparent, disable, or re-scale it. [local: `nullbody.bundle`] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/PuppetMaster.cs:601-659] |
| Body physics | 17 × `Rigidbody` + `ConfigurableJoint` + capsule/box collider + `Muscle` + `MuscleCollisionBroadcaster` + `MarrowBody`/`MarrowJoint` + `ImpactProperties` + `InteractableHost`/`Grip` + `Tracker` (18 total: 17 bodies + 1 root proxy) | **Preserve.** Adding/removing bodies invalidates `MarrowEntity`'s cached `_bodies`/`_joints` and the joint graph. |
| Entity / pool | `Poolee` on the root; `MarrowEntity` with `_tags`, `_behaviours`, `_bodies`, `_joints`, `_anchorBody`, `_originalScale`; `Tags = SLZ.Marrow.BoneTag.Being` | **Preserve.** Despawn through `Poolee`/`AssetSpawner`, never `Object.Destroy`. [local: `nullbody.bundle`] |
| Damage | `VisualDamageController` on the root (`Renderers`, `meshScaleFactor`, `hitScaleFactor`); 17 × `VisualDamageReceiver`; hit points on the behaviour's inline `health` (`SubBehaviourHealth.maxHitPoints`, `maxAppendageHp`, `aggression`, `irritability`) | Preserve `VisualDamageController`; re-point its `Renderers` at your renderers. There is **no** `Health` component to fetch — `GetComponent<Health>()` returns null on a donor. |
| Visuals | `char_voidNullmen` (4 LOD SMRs with `SkinnedBoneRebind`), `brettEnemy@neutral` (animated target rig + `EyeAndHeadAnimator`) on Null Body; `geoGrp` on Ford | **Replaceable** only by doc 40's procedure. Hide donor SMRs; keep both the `Physics` bodies and the animated target rig; bind your renderer's bones to the `Physics` bodies. [local: `nullbody.bundle`] |
| Audio | inline `sfx` (`SubBehaviourSfx`: `agro`, `unAgro`, `painSmall`, `painBig`, `death`, effort/attack/impact banks, loops, `impactSource`) and `FootstepSFX` (`walkConcrete`, `runConcrete`, overrides) | **Replaceable** by assigning clip arrays. See doc 40 for the full map; doc 32 for `MonoDisc`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourSfx.cs:10-53] |
| Face / eyes | inline `faceAnim` (`faceAnimEnabled`, `mouthTran`, face event clips), `EyeAndHeadAnimator`, `Jaw_M` muscle | **Replaceable** within the donor's contract; jaw/eye constraints are doc 40 and doc 37. |

In the shipped donor, `sensors`, `health`, `sfx`, `ik`, `faceAnim`, and `handPoser` are **inline
serialized objects of the behaviour**, not separate `MonoBehaviour`s: the `BehaviourBaseNav` wrapper
exposes them as properties (`sensors`, `health`, `sfx`) and `BehaviourPowerLegs` exposes `ik`,
`faceAnim`, `handPoser`. Doc 18's manual-authoring step describes adding sub-behaviour components for a
from-scratch build; on a runtime clone, assign the existing objects' fields and do not add or remove
components. `[game: Il2CppSLZ.Marrow.dll → BehaviourBaseNav/SubBehaviourSfx]`
`[game: Assembly-CSharp.dll → BehaviourPowerLegs]` `[local: nullbody.bundle]`

Two consequences drive the rest of this doc:

1. A reskin is a **renderer/clip swap on an already-working object**, not a prefab rebuild. Every field
   that makes the NPC an NPC is already serialized and bound.
2. The clone is a **runtime instance of a pooled template**. Anything you add to it is shared by every
   reuse of that pool slot unless you guard or undo it.

## 3. The runtime clone sequence

The sequence below is compile-shaped against the IL2CPP wrapper assemblies (`Il2CppSLZ.Marrow.dll`,
`Assembly-CSharp.dll`, `UnityEngine.*Module.dll`, `Il2CppUniTask.dll`). It was not compiled or run in this
wave; treat it as a recipe, not a tested artifact. The exact mesh/muscle/Animator work is doc 40.

### 3.1 Order of operations

1. **Wait for the warehouse.** `AssetWarehouse.Instance` is null until `InitAsync`. `TryGetCrate<T>` reads
   the inventory registry and does **not** test `ready`, and that registry fills during
   `LoadInitialPalletsAsync` before `ready` is set — a crate can resolve while `ready == false`. Gate on
   `AssetWarehouse.ready` (or `AssetWarehouse.OnReady`/`Hooking.OnWarehouseReady`) rather than expecting
   `TryGetCrate` to fail. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:126]
2. **Build and register the spawnable.** `Spawnable { crateRef = new SpawnableCrateReference(barcode) }`;
   `AssetSpawner.Register` once per `Spawnable` (BoneLib does this too). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:30] [local: Mods/BoneLib.dll → HelperMethods.SpawnCrate]
3. **Spawn asynchronously** when you need the handle: `Poolee p = await AssetSpawner.SpawnAsync(...)`.
   The synchronous `Spawn` gives you callbacks only, not a despawn handle.
4. **Sanity-check the instance before touching it.** Require `AIBrain`, non-null `behaviour` and
   `puppetMaster`, and a `PuppetMaster.targetRoot` with an `Animator`. If any is missing, log and despawn;
   do not half-reskin.
5. **Hide donor visuals; do not delete the animated rig.** Iterate `SkinnedMeshRenderer` under the root and
   disable them. This also removes the donor's LOD renderers without disturbing the bone hierarchy.
6. **Attach your visual** under the donor root, then run doc 40's rebind: map your mesh bones to the
   `Physics` ragdoll bodies (the animated target rig only drives the muscles). Do not parent the visual
   under `Physics` or replace `AiRig`.
7. **Replace clips** by assigning the inline `sfx` fields and `FootstepSFX` banks. Do not add a second
   `AudioSource` unless doc 40's routing section says the bank needs one.
8. **Optionally apply an AI config** (§6). Prefer `SetBaseConfig` over editing many public fields.
9. **Record the instance** so a pooled respawn does not double-apply. Use a named marker child (or a
   component), not a bare `GetInstanceID()` set; see §7.
10. **Despawn through the pool** with `AssetSpawner.Despawn(poolee)` (or `poolee.Despawn()`), never
    `Object.Destroy`.

### 3.2 Compile-shaped skeleton

```csharp
// compile-shaped: IL2CPP wrapper API, not compiled or run in this wave.
using Cysharp.Threading.Tasks;
using Il2CppInterop.Runtime.InteropTypes.Arrays;
using Il2CppSLZ.Marrow.AI;
using Il2CppSLZ.Marrow.Data;
using Il2CppSLZ.Marrow.Pool;
using Il2CppSLZ.Marrow.PuppetMasta;
using Il2CppSLZ.Marrow.Warehouse;
using MelonLoader;
using UnityEngine;

public static class DonorClone
{
    public const string NullBody = "c1534c5a-d82d-4f65-89fd-a4954e756c6c";

    public static async UniTask<Poolee> Spawn(string barcode, Vector3 pos, Quaternion rot,
        GameObject visualPrefab, AudioClip[] painSmall)
    {
        if (!AssetWarehouse.ready || AssetWarehouse.Instance == null ||
            !AssetWarehouse.Instance.TryGetCrate<SpawnableCrate>(new Barcode(barcode), out _))
            return null;

        var spawnable = new Spawnable
        {
            crateRef = new SpawnableCrateReference(barcode),
            policyData = null
        };
        if (!spawnable.IsValid())
            return null;

        AssetSpawner.Register(spawnable);
        Poolee poolee = await AssetSpawner.SpawnAsync(
            spawnable, pos, rot,
            new Il2CppSystem.Nullable<Vector3>(Vector3.one),
            null,            // parent
            ignorePolicy: false,
            groupID: null);

        if (poolee == null)
            return null;

        Apply(poolee.gameObject, visualPrefab, painSmall);
        return poolee;
    }

    public static void Apply(GameObject donor, GameObject visualPrefab, AudioClip[] painSmall)
    {
        AIBrain brain = donor.GetComponent<AIBrain>();
        if (brain == null || brain.behaviour == null || brain.puppetMaster == null)
        {
            MelonLogger.Warning("[NPC] donor is not a wired NPC");
            return;
        }

        BehaviourBaseNav behaviour = brain.behaviour;   // concrete PowerLegs/Crablet/Omniwheel
        Transform animatedRoot = brain.puppetMaster.targetRoot;
        if (animatedRoot == null || animatedRoot.GetComponent<Animator>() == null)
        {
            MelonLogger.Warning("[NPC] donor has no animated target root");
            return;
        }
        if (visualPrefab == null)
        {
            MelonLogger.Warning("[NPC] no custom visual assigned");
            return;
        }
        if (donor.transform.Find("__CustomVisual") != null)
            return;                                    // this pooled instance is already reskinned

        // 1. hide the donor skin, keep the skeleton
        foreach (SkinnedMeshRenderer smr in donor.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            smr.enabled = false;

        // 2. attach the custom visual; doc 40 rebinds it to the Physics ragdoll bodies
        GameObject visual = Object.Instantiate(visualPrefab, donor.transform, false);
        visual.name = "__CustomVisual";
        // Rebind(visual, animatedRoot, behaviour);   // doc 40, §3-4

        // 3. replace one clip bank (full bank list: doc 40, §5)
        if (painSmall != null && painSmall.Length > 0)
            behaviour.sfx.painSmall = new Il2CppReferenceArray<AudioClip>(painSmall);

        // 4. do NOT touch brain.dontClearBaseConfig / prefabConfig unless §6 says so
    }
}
```

API facts used above: `AIBrain.behaviour` is `SLZ.Marrow.PuppetMasta.BehaviourBaseNav` and
`AIBrain.puppetMaster` is `PuppetMaster` `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/AIBrain.cs:89-93]`;
`BehaviourBaseNav` exposes `sfx`, `sensors`, `health`, `prefabConfig` and `overrideConfig` as public
properties in the game wrapper `[game: Il2CppSLZ.Marrow.dll]`; `SubBehaviourSfx.painSmall` is
`AudioClip[]` `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourSfx.cs:10-53]`;
`PuppetMaster.targetRoot` is a `Transform` `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/PuppetMaster.cs:601-659]`.

**Why hide rather than destroy.** The donor's `SkinnedMeshRenderer`s carry `SkinnedBoneRebind`
(`SLZ.Marrow.PuppetMasta.SkinnedBoneRebind`, fields `bones`, `rebindBone`, `skinnedMeshRenderer`,
`meshToRead`, `meshToWrite`, `RebindTool()`), which is the game's own mechanism for driving a renderer
skeleton from the **`Physics` ragdoll bodies** (the `bones[]` array holds `Physics/*` transforms; the
animated target rig only drives the muscles). Leaving the components in place and disabling only the
renderers keeps that machinery available for inspection and avoids destroying LOD/visibility state the
rest of the prefab may reference. `[game: Il2CppSLZ.Marrow.dll → SkinnedBoneRebind]` `[local: nullbody.bundle]`

**Do not use the donor's own visual root as the new visual root's parent** unless doc 40's measurements
match: Null Body splits the head/gaze animator (`brettEnemy@neutral`) from the body skin
(`char_voidNullmen`), while Ford keeps the face/hair/hand SMRs under `brettEnemy@neutral/geoGrp`. A
single "attach to the first renderer's parent" rule is wrong for one of them. Parent under the NPC root
and let doc 40's rebind select bones. `[local: nullbody.bundle]` `[local: ford.bundle]`

### 3.3 What not to touch (checklist)

- `PuppetMaster.targetRoot`, `PuppetMaster.muscles[]`, every `Muscle.target`, joint anchors, and the
  `Physics` hierarchy.
- `AIBrain.behaviour`, `AIBrain.puppetMaster`, `AIBrain.dontClearBaseConfig`, `isDead`.
- `AgentLinkControl` (`navAgent`, `brain`, `baseBehaviour`, `legBehaviour`, `_puppet`, rigidbody/joint
  arrays) and the `NavMeshAgent`.
- `MarrowEntity._bodies`, `_joints`, `_behaviours`, `_anchorBody`, `_tags`, `_originalScale`.
- `Poolee` and its `SpawnableCrate` reference.
- `VisualDamageController.Renderers` unless you are deliberately re-pointing damage feedback at your
  renderers.

## 4. How custom assets reach the mod

Three delivery mechanisms; they differ in who owns the Addressables catalog and the unload path.

### 4.1 Embedded `AssetBundle` in the DLL

BoneLib exposes the whole path: `HelperMethods.LoadEmbeddedAssetBundle(Assembly, string)` reads the
manifest resource, copies it to a `MemoryStream`, and calls `AssetBundle.LoadFromMemory`;
`LoadPersistentAsset<T>(this AssetBundle, string)` calls `LoadAsset(name)`, sets `hideFlags = 32`
(`DontUnloadUnusedAsset`), and `TryCast<T>()`. `[local: Mods/BoneLib.dll → HelperMethods.LoadEmbeddedAssetBundle/LoadPersistentAsset]`

```csharp
// compile-shaped: recipe 8 in doc 14, reduced to the load step.
using System.Reflection;
using BoneLib;
using MelonLoader;
using UnityEngine;

AssetBundle bundle = HelperMethods.LoadEmbeddedAssetBundle(
    Assembly.GetExecutingAssembly(), "mymod.npcvisuals");
if (bundle == null)
{
    MelonLogger.Error("[NPC] embedded bundle missing");
    return;
}
GameObject visualPrefab = bundle.LoadPersistentAsset<GameObject>("Assets/MyNpc/MyNpc.prefab");
AudioClip[] pain = { bundle.LoadPersistentAsset<AudioClip>("Assets/MyNpc/pain_small.ogg") };
```

Project requirements: reference `UnityEngine.AssetBundleModule.dll`; add
`<EmbeddedResource Include="Resources\npcvisuals" LogicalName="mymod.npcvisuals" />`; build the bundle with
`BuildPipeline.BuildAssetBundles(..., BuildTarget.StandaloneWindows64,
BuildAssetBundleOptions.ChunkBasedCompression, ...)` in Unity **2021.3.16f1**. Full recipe and csproj:
doc [`14-code-mod-recipes.md`](14-code-mod-recipes.md) recipe 8.

Trade-offs: one-file distribution, no content project for the player, assets never appear in the
warehouse. But shaders/materials are the trap — a URP/Lit material whose shader is not in the bundle (or
not a game shader) renders magenta; include the shader dependency or use a game-shipped shader. Unity's
own bundle dependency tracking only helps if dependent assets are in the same build.

### 4.2 Loose `AssetBundle` next to the DLL

```csharp
// compile-shaped.
using System.IO;
using MelonLoader;
using UnityEngine;

string path = Path.Combine(
    Path.GetDirectoryName(typeof(MyMod).Assembly.Location) ?? "Mods",
    "mymod.npcvisuals");
AssetBundle bundle = AssetBundle.LoadFromFile(path);
if (bundle == null)
    MelonLogger.Error($"[NPC] failed to load bundle at {path}");
```

Trade-offs: fastest iteration (rebuild the bundle, restart, no DLL re-embed), and the bundle can be large
without bloating the DLL. But it is a second artifact to install/update, it is platform-specific
(`StandaloneWindows64`), and a mod-manager/repository installs only the DLL unless the repository ships
both. `AssetBundle.LoadFromFile` also requires the file to be a real bundle for the current player, not an
editor bundle.

### 4.3 Packed pallet asset (warehouse / Addressables)

This is the only route that gives you a catalog, manifest, barcode, unload, and mod-manager discovery.

- **Model:** pack a prefab as a `SpawnableCrate` main asset (or any `GameObjectCrate`). At runtime,
  `AssetWarehouse.Instance.TryGetCrate<SpawnableCrate>(new Barcode("Author.Pallet.Spawnable.Visual"), out SpawnableCrate crate)`
  then `GameObject prefab = await crate.LoadAssetAsync();` — `CrateT<T>.LoadAssetAsync()` forwards to
  `MainAsset.LoadAssetAsync<T>()`. `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:151-176]` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:118]`
- **Audio:** pack one `MonoDisc` per clip (a **bundled** data card; `IsBundledDataCard() => true`, packs
  the clip under key `"AudioClip"`). At runtime `TryGetDataCard<MonoDisc>(barcode, out MonoDisc disc)` and
  `disc.AudioClip.LoadAsset(cb)` / `LoadAssetAsync()`. `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MonoDisc.cs:12]` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:118-158]`
- **Config:** `BaseEnemyConfig`/`NPCProfile`/`EncounterProfile` are plain `ScriptableObject`s, not
  `DataCard`s. A pallet exposes only `Crate`/`DataCard` by barcode; an SO rides along as a dependency of
  the crate that references it and is reachable only through that crate's loaded asset. A
  `SpawnGroup`/`NPCProfile` asset can be referenced by a packed prefab field, but a code mod that needs a
  config should construct one at runtime (§6).
  `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/NPCProfile.cs:8-12]`

```csharp
// compile-shaped: warehouse load, then use as a visual or as a spawnable crate.
using Il2CppSLZ.Marrow.Warehouse;
using UnityEngine;

if (AssetWarehouse.Instance.TryGetCrate<SpawnableCrate>(
        new Barcode("Author.MyNpc.Spawnable.Visual"), out SpawnableCrate crate))
{
    GameObject visualPrefab = await crate.LoadAssetAsync();
    // hand visualPrefab to DonorClone.Apply(...)
}
```

Trade-offs: requires a content project and a packed pallet for every art iteration, and the pallet must be
built for the same game/SDK version. The payoff is that the assets are in a catalog: `MarrowAsset` resolves
dependencies (materials/shaders packed with the prefab), the warehouse can unload the pallet, and the
content is discoverable by the mod menu. `MarrowAsset` loads by GUID through
`Addressables.LoadAssetAsync<T>(AssetGUID)`, so a GUID that is not in a loaded catalog fails; a loose
bundle sidesteps the warehouse entirely. `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:80-90]`

**Do not ship a `BaseEnemyConfig` from a donor.** The donor's config asset (for example
`NullBody_3mVision_1`) lives in the shipped bundle and is referenced by `BehaviourBaseNav.prefabConfig`;
copying its values into a new asset is fine, redistributing the asset is not (§8).

## 5. Spawn and registration paths

Four practical ways to get the clone into the game. They are not interchangeable: each decides who owns
the object's lifetime and whether the player can find/save it.

| Path | What the player sees | Lifetime owner | Content needed | Best for |
|---|---|---|---|---|
| A. Direct `AssetSpawner` | Nothing unless your code places it | Your mod (`Poolee`) | None | Scripted encounters, debug, mod-driven events |
| B. BoneMenu button | A menu entry that spawns at the hand | Your mod (fire-and-forget callback) | None | Player-facing "spawn my NPC" toy |
| C. `CrateSpawner` + detour/patch | The level's normal spawner spawns a reskinned donor | The level's `CrateSpawner`/`SpawnGroup` | A level using a donor barcode | Retrofitting existing levels/encounters |
| D. Injected component on a custom pallet prefab | A new spawnable crate in the menu/level | The wrapper prefab's `Poolee` plus the donor's | Pallet + code mod | A first-class custom spawnable with its own barcode |

### A. Direct spawn

Use §3.2. The mod owns the `Poolee` and must despawn it. `Spawnable.policyData = null` means the spawn
goes through the pool with no `SpawnPolicy` limits; `ignorePolicy: true` bypasses policy entirely and
bypasses the `_pooleeToPolicy` bookkeeping, so prefer `false` + a real policy for anything persistent.
`[INFERENCE]` for the `_pooleeToPolicy` detail.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:30] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:8]

### B. BoneMenu button

BoneMenu pages are created from `Page.Root`; a button is `CreateFunction(name, color, Action)`. Spawn with
BoneLib's `HelperMethods.SpawnCrate`, whose `spawnAction` receives the spawned `GameObject`; pass
`Vector3.one` because the default `scale` is `default(Vector3)` (zero). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:30] [local: Mods/BoneLib.dll → HelperMethods.SpawnCrate]

```csharp
// compile-shaped: BoneMenu page + donor spawn.
using BoneLib;
using BoneLib.BoneMenu;
using MelonLoader;
using UnityEngine;

internal static class MyAssets          // filled once by the loader in §4
{
    internal static GameObject Visual;
    internal static AudioClip[] PainSmall;
}

public static class NpcMenu
{
    public static void Build(Page root)
    {
        Page page = root.CreatePage("My NPCs", Color.cyan);
        page.CreateFunction("Spawn Null Body clone", Color.white, () =>
        {
            if (!Player.HandsExist)
                return;
            Transform hand = Player.RightHand.transform;
            HelperMethods.SpawnCrate(
                DonorClone.NullBody,
                hand.position + hand.forward * 0.6f,
                hand.rotation,
                Vector3.one,
                ignorePolicy: false,   // honour the crate's SpawnPolicyData; §7 rule 5
                spawnAction: go => DonorClone.Apply(go, MyAssets.Visual, MyAssets.PainSmall),
                despawnAction: go => MelonLogger.Msg($"[NPC] despawned {go.name}"));
        });
    }
}
```

`MyAssets` is a small static holder for the already-loaded visual prefab and clip array (§4). Note that
BoneLib's `SpawnCrate` wraps the callbacks and does not return the `Poolee`; if you need a despawn handle,
use the §3.2 `AssetSpawner.SpawnAsync` path instead. Trade-offs: discoverable and cheap, but the button does not create a save entry or a `CrateSpawner`
relationship; `SpawnCrate` also does not return the `Poolee`, so keep the `despawnAction`/a registry if you
need to clean up. Menu/snippet details: doc [`30-ui-and-bonemenu.md`](30-ui-and-bonemenu.md) §6.3 and doc
[`14-code-mod-recipes.md`](14-code-mod-recipes.md) recipes 1–2.

### C. `CrateSpawner` + a detour/patch

If the level already contains a `CrateSpawner` pointing at a donor barcode (the "safest route" in doc 18),
the mod can reskin every instance that spawner produces. The game's own decorator contract is
`SpawnDecorator` (`MonoBehaviour` with `OnSpawn(GameObject)`, `OnDespawn(GameObject)`,
`_crateSpawner`); `SpawnAISettings` is the built-in AI decorator and also has `OnSpawn`,
`PostReactivate(BehaviourBaseNav)`, `OnDeath(AIBrain)`. `[game: Il2CppSLZ.Marrow.dll → SpawnDecorator/SpawnAISettings]`
`SpawnAISettings` runs only when the spawn comes from a `CrateSpawner`; that is `[INFERENCE]` from
`SpawnDecorator._crateSpawner` plus the hook names, and it is the reason §6.3 directs direct spawns to
`SetBaseConfig`. `[INFERENCE]`
`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/SpawnAISettings.cs:13-58]`

Two implementations:

1. **Injected `SpawnDecorator` (preferred, needs content).** Author a custom decorator deriving from
   `SpawnDecorator`, add it to the `CrateSpawner` in the level, and implement `OnSpawn` to call the reskin.
   The type must be injected and the prefab must carry the authoring dummy (doc 20 §4).
2. **Harmony/detour patch (no content).** Patch a spawn-side method and filter by the spawned object's
   crate barcode. MelonLoader's Il2CppInterop Harmony support detours the native entry for patched
   wrapper methods; this is the same mechanism doc 14 uses to patch `Gun.OnFire`, with the caveat that
   transpiling native logic is not reliable and inlined call sites may be missed. `[local: _research/recipes → Recipe04]`

```csharp
// compile-shaped: detour-style postfix. Filter by crate before reskinning.
using HarmonyLib;
using Il2CppSLZ.Marrow.Pool;
using Il2CppSLZ.Marrow.Warehouse;
using MelonLoader;
using UnityEngine;

[HarmonyPatch(typeof(CrateSpawner), "OnPooleeSpawn")]
internal static class DonorCratePatch
{
    private static void Postfix(GameObject go)
    {
        Poolee poolee = go.GetComponent<Poolee>();
        if (poolee == null || poolee.SpawnableCrate == null)
            return;
        if (poolee.SpawnableCrate.Barcode.ID != DonorClone.NullBody)
            return;
        DonorClone.Apply(go, MyAssets.Visual, MyAssets.PainSmall);
    }
}
```

`Poolee.SpawnableCrate` and `Scannable.Barcode` are the public handles; `Barcode.ID` is the string form.
`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Poolee.cs:21]` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:51]`
`[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:16]`

Trade-offs: works with existing levels and `SpawnGroup`/`Encounter` content, and the level owns spawn
counts/despawn. But a patch sees **every** spawner; filter strictly by barcode or you will reskin every
Null Body in the game. Pool reuse means the reskin must be idempotent (§7).

### D. Injected component on a custom pallet prefab

Author a prefab whose root carries an injected `MonoBehaviour` (`[RegisterTypeInIl2Cpp]`, matching
authoring dummy, doc 20 §4). The component spawns the donor on first activation and applies the reskin;
the prefab itself can be an otherwise empty transform. Pack it as your own `SpawnableCrate` so the player
gets a real barcode.

```csharp
// compile-shaped: injected component on a pallet prefab. One donor per wrapper.
using System;
using Cysharp.Threading.Tasks;
using Il2CppInterop.Runtime.InteropTypes.Fields;
using Il2CppSLZ.Marrow.Pool;
using MelonLoader;
using UnityEngine;

[RegisterTypeInIl2Cpp]
public class DonorNpcSpawner : MonoBehaviour
{
    public Il2CppStringField donorBarcode;              // authoring dummy: string
    public Il2CppReferenceField<GameObject> visualPrefab; // authoring dummy: GameObject
    private Poolee _donor;

    public DonorNpcSpawner(IntPtr ptr) : base(ptr) { }

    private void OnEnable()
    {
        if (_donor != null || string.IsNullOrEmpty(donorBarcode.Value))
            return;
        SpawnDonor().Forget();
    }

    private async UniTask SpawnDonor()
    {
        _donor = await DonorClone.Spawn(
            donorBarcode.Value, transform.position, transform.rotation,
            visualPrefab.Value, null);   // clips: load and pass here
    }

    private void OnDisable()
    {
        if (_donor != null && !_donor.IsInPool)
            AssetSpawner.Despawn(_donor);
        _donor = null;
    }
}
```

Trade-offs: this is the only route that yields a **first-class custom spawnable** — own barcode, BoneMenu
entry, level placement, `SpawnPolicyData`, and save/level ownership via the wrapper's `Poolee`. The costs
are the content pipeline, class injection, and a two-object lifetime: the wrapper is pooled by the game,
the donor is spawned by your component and must be despawned with it (implement `OnDisable`/`OnDestroy`
and `IPoolable`-style cleanup carefully; `IPoolable` is an IL2CPP interface, so prefer explicit
`AssetSpawner.Despawn` in your own lifecycle). Doc 20 owns the injection contract; doc 14 recipe 3 owns
the spawn call.

## 6. AI configuration overrides

There are three layers, and they are not equivalent.

| Layer | Where it lives | When it applies |
|---|---|---|
| `BaseEnemyConfig.prefabConfig` | Serialized on the concrete behaviour (`BehaviourBaseNav.prefabConfig`, public in the game wrapper; `protected` in the Extended dummy) | At prefab authoring/instantiation; `BehaviourPowerLegs` reads the five `UsageSettings` from it on mental-state changes |
| `BehaviourBaseNav.overrideConfig` | Serialized field; also `SpawnAISettings.overrideConfig` | Applied by the spawn path (`SpawnAISettings.OnSpawn`/`PostReactivate`) or explicitly by code |
| `AIBrain.SetBaseConfig(BaseEnemyConfig)` | Runtime call | Whatever your code calls it; the brain owns `_wasConfigSet`/`dontClearBaseConfig` |

`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BehaviourBaseNav.cs:55-59]` `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BaseEnemyConfig.cs:60-159]` `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/AIBrain.cs:89-136]`

### 6.1 What `dontClearBaseConfig` actually controls

AIBrain serializes `dontClearBaseConfig` and exposes `SetBaseConfig(BaseEnemyConfig)`. Every humanoid donor
and the omniwheel/turret donors ship it `0` with `prefabConfig` populated (for example Null Body's
`NullBody_3mVision_1`), with `overrideConfig` null; **Crablet and Null Rat ship `prefabConfig == null`**, so
a clone of those must create a config if it wants overrides. The unofficial NPC toolkit sets it to `1` on
generated NPCs and its validator fails the prefab when it is not `1`, alongside requiring
`prefabConfig == overrideConfig`. `[local: nullbody.bundle]`
`[local: online/npc/marrow-npc-toolkit/Packages/com.vergil333.marrow-npc-toolkit.patch6/Editor/MarrowNpcToolkitPatch6NativeInteractionPass.cs]`
`[local: .../MarrowNpcToolkitPatch6NativeBehaviourValidation.cs]`

The practical contract is: **`false` lets the brain clear/replace the base config on (re)spawn; `true`
preserves the prefab's baked config across pool reuse.** The exact internal call sequence is not readable
from the interop wrapper, so treat the mechanism as `[INFERENCE]` and the requirement as behaviorally
supported by the toolkit. For a clone:

- Leave the donor's value untouched if you are not overriding config. The donor already works.
- Set it to `true` if you assign a runtime `BaseEnemyConfig` that must survive despawn/respawn of the
  same pooled instance.
- Re-apply config on every spawn if you leave it `false` and expect per-spawn values.

### 6.2 Doing it from code

```csharp
// compile-shaped: snapshot the live donor config, then override a few fields.
using Il2CppSLZ.Marrow.AI;
using Il2CppSLZ.Marrow.PuppetMasta;
using UnityEngine;

// brain/behaviour are the references obtained in §3.2.
BaseEnemyConfig cfg = ScriptableObject.CreateInstance<BaseEnemyConfig>();
cfg.ApplyFrom(brain.behaviour);       // read live values, including UsageSettings
if (cfg.healthSettings == null)       // ApplyFrom may not allocate a missing nested object
    cfg.healthSettings = new BaseEnemyConfig.HealthSettings();

cfg.healthSettings.maxHitPoints = 50f;
cfg.healthSettings.aggression = 2f;
cfg.agroedSpeed = 2.5f;
cfg.activeRange = 10f;

brain.SetBaseConfig(cfg);             // brain-level application
// or: brain.behaviour.ApplyOverrideConfig(cfg);
brain.dontClearBaseConfig = true;     // survive pool reuse; see §6.1
// Keep cfg alive for the clone's lifetime; destroy it when the clone is torn down.
```

`BaseEnemyConfig.ApplyTo(BehaviourBaseNav)` / `ApplyFrom(BehaviourBaseNav)` are the copy methods.
`ApplyTo` dereferences `sensorSettings` and `healthSettings` on reactivation, so a config created without
those nested objects throws. `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BaseEnemyConfig.cs:155-159]`
`[local: online/npc/marrow-npc-toolkit/Packages/com.vergil333.marrow-npc-toolkit.patch6/Runtime/SLZMarrowDeclarations/BaseEnemyConfig.cs]`

**Do not `Destroy` the config immediately** if `SetBaseConfig`/`ApplyOverrideConfig` stores the reference:
the behaviour reads `UsageSettings` from `prefabConfig` later, on mental-state changes. Keep one config per
NPC (or one shared immutable config) for the object's lifetime and destroy it when you despawn/tear down
the clone. This is also why a `ScriptableObject.CreateInstance` per spawn is a leak if never released.

### 6.3 `SpawnAISettings` (content route)

`SpawnAISettings : SpawnDecorator` is the game's per-spawner AI override. Its only behaviourally important
property here is that it is **decorator-only**: it runs when a `CrateSpawner` (or `SpawnGroup`'s spawners)
spawns the object, through `OnSpawn`/`PostReactivate`/`OnDeath`. A direct `AssetSpawner.Spawn` bypasses it
entirely, so a code-spawned clone must apply config itself. The serialized override fields
(`overrideConfig`, `homeTransform`, `homeIsPost`, `investigateTimeout`, `roamArea`, `overrideRoam`,
`roamXz`/`roamXyz`, `roamSpeed`, `roamMode`, `waypointEvalMode`, `zone`) are tabulated in doc
[`05b-extended-weapon-authoring.md`](05b-extended-weapon-authoring.md) §6; do not duplicate them here.
`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/SpawnAISettings.cs:13-58]`
`[game: Il2CppSLZ.Marrow.dll → SpawnAISettings/SpawnDecorator]`

### 6.4 `BaseEnemyConfig` completeness

The toolkit's declaration carries a warning worth repeating: `BehaviourPowerLegs` reads the five
`UsageSettings` directly from `prefabConfig` when the mental state changes; an asset with missing usage
fields deserializes as all-zero and **disables every `PuppetMaster` muscle**. `ApplyTo` also dereferences
`sensorSettings`/`healthSettings` on reactivation. A runtime `ScriptableObject.CreateInstance` starts with
those nested objects null unless you initialize them (or `ApplyFrom` a complete donor config first).
`[local: online/npc/marrow-npc-toolkit/.../Runtime/SLZMarrowDeclarations/BaseEnemyConfig.cs]`
`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BaseEnemyConfig.cs:60-153]`

Consequently: `ApplyFrom` the live donor, then change what you need. Do not build a config field-by-field
unless you populate all nested settings.

## 7. Pooling and despawn

The game's pool is per-barcode: `AssetSpawner` maps `Barcode → Pool`, `Pool` holds a template
`GameObject` plus `_objects/_despawned/_spawned`, and `Poolee` marks the instance with
`SpawnableCrate`, `ID`, `IsInPool`, `OnSpawnDelegate`/`OnDespawnDelegate`/`OnRecycleDelegate`. The
lifecycle is: template instantiated once → free instance reactivated (`OnRecycleEvent`) or new instance
activated (`OnInitialize` → `OnSpawnEvent`/`OnSpawn`) → `AssetSpawner.Despawn(poolee)` →
`Pool.Despawn` → `OnDespawnEvent` → disabled, `IsInPool = true`. The reuse/init split is `[INFERENCE]`
from the `Poolee` field/method set (`_hasBeenInitialized`, `OnSpawnEvent`, `OnRecycleEvent`,
`OnDeinitialize`) plus doc 11's lifecycle table. `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Poolee.cs:21]`
`[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:30]` `[game: Il2CppSLZ.Marrow.dll → Pool/Poolee]`

Rules for a reskinned donor:

1. **Never `Object.Destroy` a spawned NPC.** It bypasses the pool, leaves the `Poolee` bookkeeping stale,
   and the next spawn can duplicate a body. Use `AssetSpawner.Despawn(poolee)` or `poolee.Despawn()`.
2. **Make the reskin idempotent per instance.** `OnPoolSpawn`/`OnSpawn` fires on every reuse; `Awake`/
   `OnPoolInitialize` fires once. (Ordering is `[INFERENCE]` from the method names; see §Open questions.) If your visual is a child of the donor, the first application must be
   detected (a named marker child, a component, or a per-instance record) or you get two models on the
   second spawn. The `transform.Find("__CustomVisual")` guard in §3.2 is the minimal version; it also
   survives Unity instance-ID reuse, unlike a bare `GetInstanceID` set.
3. **Do not reparent the donor root.** A `Poolee` instance is expected under the pool's parent transform;
   reparenting it to the player's hand or a level object changes what `Despawn`/`Clear` can reclaim.
   `[INFERENCE]`
4. **Do not change the root scale after spawn** without accounting for `MarrowEntity._originalScale` and
   the muscle targets. Use the `scale` argument at spawn time if you need a size change (and pass
   `Vector3.one` to BoneLib, never the zero default).
5. **Use `ignorePolicy: false` for NPCs.** `SpawnPolicyData.mode` is `GROW`/`REUSEOLDEST`/`REUSENEWEST`/
   `REUSENONE`; `ignorePolicy: true` forces instantiation and skips policy bookkeeping. `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:8]`
6. **Release your own assets.** A `ScriptableObject.CreateInstance<BaseEnemyConfig>` per clone is a leak
   until destroyed. `MarrowAsset.ReleaseAsset(bool forced = false)` **is public** — the protected
   `ReleaseAsset()` overload is the internal hook that the public one calls. Release the handle when the
   pallet/level unloads, or keep it alive for the mod's lifetime and release on shutdown.
7. **Despawn the wrapper and the donor together (path D).** The game despawns the wrapper's `Poolee`; your
   component must despawn the donor it spawned, or the donor outlives the wrapper and becomes an orphan
   AI.

**Spawn groups.** If you use a `SpawnGroup`/`Encounter`, the group owns `maxAlive`/`maxDead`/`totalSpawn`,
tracks `AIBrain`s, and calls `DespawnBrain`/`DespawnAllBrains`; a clone spawned outside the group is
invisible to that accounting. Add runtime clones to a group only through the group's registration path
(`HandleBrainRegistration`/`AddEncounter` are game-side), or accept that your mod owns them.
`[game: Il2CppSLZ.Marrow.dll → SpawnGroup]`

## 8. Legal: why shipping the donor is not allowed

This is not legal advice; it is the project rule plus the technical reason it is also the wrong design.

1. **The assets are Stress Level Zero content.** Donor prefabs, animation controllers, clips, textures,
   the `SkinnedBoneRebind` meshes, and the baked `BaseEnemyConfig` are shipped game content. A pallet
   embeds its assets, so putting a donor prefab in your pallet redistributes them. Doc 38's distribution
   rule applies: a pallet embeds assets, so redistribution rights are yours to justify; do not repack
   another project's content under your own barcode. [`38-mod-distribution-and-repositories.md`](38-mod-distribution-and-repositories.md) §11 item 7
   Doc 18 states the same for NPC prefabs/animations/audio/textures. [`18-npc-creation.md`](18-npc-creation.md) §9
2. **The prefab is not self-contained.** Its serialized references point at game `MonoScript`s
   (`SLZ.Marrow.dll`/`Assembly-CSharp.dll`) and at assets in game bundles. Copying the prefab into your
   project does not bring those dependencies; packing it into your pallet either produces missing
   references or drags a large, unlicensed dependency set into your mod.
3. **Packed identifiers are version-pinned.** A copied prefab freezes GUIDs, serialized field layouts, and
   `MonoScript` identities. A game patch that changes any of them breaks the copy; spawning the installed
   crate always resolves the current prefab.
4. **The donor config is part of the content.** `NullBody_3mVision_1` is a shipped asset; copying its
   values into a config you authored is fine, shipping the asset is not.
5. **What you may ship:** your own mesh/skeleton, your own materials/shaders (with licenses), your own
   clips, and your own code. The donor is referenced by barcode only; it is never embedded.

Practical consequence: **never put donor assets in the pallet, the DLL, or the bundle.** The mod's only
reference to a donor is its barcode string (or a `SpawnableCrateReference`).

## 9. Failure table

| Symptom | Likely cause | Check / fix |
|---|---|---|
| Nothing spawns; no log beyond your call | Warehouse not ready, barcode typo, or `Barcode.IsValidString` passed but `TryGetCrate` failed | Gate on `AssetWarehouse.ready`/`OnReady`; log the barcode and `TryGetCrate<SpawnableCrate>` result |
| Donor spawns tiny or invisible | BoneLib `scale` defaulted to `default(Vector3)` (zero), or the root was re-scaled after spawn | Pass `Vector3.one`; check `MarrowEntity._originalScale` |
| Two models overlap | Reskin ran twice on a pooled instance, or donor SMRs were not disabled | Guard per instance (marker child/component); disable all `SkinnedMeshRenderer`s under the root |
| NPC T-poses after the swap | `PuppetMaster.targetRoot` disabled/reparented, or the visual was parented under `Physics` instead of the root | Keep `targetRoot` and its `Animator`; parent the custom visual at the root and bind it to the `Physics` bodies (doc 40) |
| Ragdoll explodes on first physics frame | Added/removed rigidbodies, colliders, or joints under `Physics`; changed muscle targets; scaled the root | Touch only renderers and clip fields; no physics hierarchy edits |
| NPC never moves or chases | No NavMesh, `AgentLinkControl` removed, `NavMeshAgent` disabled, or config ranges zeroed | Restore the donor's navigation components; bake NavMesh; check `activeRange`/`agroedSpeed` |
| Muscles go limp after applying config | `BaseEnemyConfig` created without `UsageSettings`/`healthSettings` (zeroed usage disables muscles; `ApplyTo` derefs nested settings) | `ApplyFrom` the live donor first, or populate every nested field (§6.4) |
| Config override reverts after respawn | `AIBrain.dontClearBaseConfig == false` | Set `true` for a persistent runtime config, or re-apply on every spawn |
| No voice/pain/attack audio | Clips null, `sfx` object replaced instead of its fields assigned, or clips not loaded | Assign `behaviour.sfx.painSmall` etc.; verify the `AudioClip` is non-null; check `impactSource`/`_mouthSource` |
| Footsteps silent or wrong surface | `FootstepSFX.walkConcrete`/`runConcrete`/overrides not replaced, or `source` missing | Replace the banks and keep `source`; doc 40 owns routing |
| Damage shows no visual feedback | `VisualDamageController.Renderers` still points at disabled donor renderers | Re-point it at the custom renderers, or restore the donor renderers' hit feedback while keeping the donor art hidden (there is no `Health` component on an NPC) |
| Respawned clone keeps the first skin/variant | Reskin applied once per `Poolee`, not per spawn, while variants are chosen per spawn | Move variant choice to `OnPoolSpawn`-equivalent logic; keep the mesh swap idempotent |
| Despawn leaves an orphan NPC (path D) | Wrapper despawned but the donor it spawned was not | Despawn the donor in the wrapper's `OnDisable`/`OnDestroy` via `AssetSpawner.Despawn` |
| `Missing (Mono Script)` on the wrapper prefab | Injected type not in IL2CPP, dummy missing/mismatched, or load order | Follow doc 20 §4; inject at startup before the prefab instantiates |
| Custom bundle assets are null/magenta | Bundle built for the wrong platform, asset name mismatch, or shader not included | Rebuild for `StandaloneWindows64`; log `LoadAsset` failures; include shaders or use a game shader |
| `MarrowAsset` load fails | GUID is not in a loaded catalog (loose bundle or missing pallet) | Load the pallet first; for loose assets use `AssetBundle`, not `MarrowAsset` |
| Every Null Body in the level is reskinned | Patch filters by object type, not barcode | Filter `Poolee.SpawnableCrate.Barcode.ID == donor` before applying |

## 10. Cross-links and next steps

- Donor hierarchy, route comparison, field tables: [`18-npc-creation.md`](18-npc-creation.md).
- `AIBrain`/`PuppetMaster`/`SpawnAISettings` field reference: [`05b-extended-weapon-authoring.md`](05b-extended-weapon-authoring.md) §6.
- Class injection and the code/content boundary: [`20-custom-runtime-components.md`](20-custom-runtime-components.md) §4–7.
- Spawn recipes and the exact `Spawnable`/`Poolee` calls: [`14-code-mod-recipes.md`](14-code-mod-recipes.md) recipes 2–3, 7–8.
- **Mesh/audio work:** [`40-npc-model-and-audio-replacement.md`](40-npc-model-and-audio-replacement.md) — bone map, `SkinnedBoneRebind`, `PuppetMaster` targets, `sfx` bank replacement, mixer/3D routing, `faceAnim`, LODs/materials.
- Face/eye constraints for NPCs vs avatars: [`37-avatar-animation-and-face-tracking.md`](37-avatar-animation-and-face-tracking.md).
- Audio data cards and `MonoDisc`: [`32-audio-and-vfx.md`](32-audio-and-vfx.md) §1.1.

## Verification notes

- Read `SLZ.BONELAB.Content.pallet.json` for barcodes/titles; confirmed every barcode in §1 resolves to a
  crate entry and every bundle named in §1 exists.
- Scanned `nullbody`, `nullbodyagent`, `nullbodycorrupted`, `ford`, `peasantnull` plus every peasant variant
  (Male/Female L/M/S), `crablet`, `crabletplus`, `nullrat`, `cultist`, `earlyexitzombie`, `securityguard`,
  `skeleton`, `skeletonfiremage`, `skeletonsteel`, `omniprojector`, `omniprojectorhazmat`, `omniturret`,
  `voidturret` with UnityPy 1.25.4: GameObject/SMR/Animator/NavMeshAgent counts, MonoBehaviour class names
  via the `*_monoscripts.bundle` map, `PuppetMaster.muscles.Length`, `AIBrain.dontClearBaseConfig`, and
  `BehaviourPowerLegs.prefabConfig`/`overrideConfig`. The peasant set is uniformly 265 GOs / 8 SMRs except
  Peasant Female B (`SLZ.BONELAB.Content.Spawnable.NPCPeasantFemM`), which is 269 GOs / 12 SMRs.
- Resolved the donor's `PuppetMaster.targetRoot` (`brettEnemy@neutral`) and `BehaviourPowerLegs.eyeTran`
  (`EyeTran`) on Null Body; confirmed `sfx`, `faceAnim`, `ik`, `handPoser` are inline serialized
  sub-behaviour objects, not separate MonoBehaviours.
- Decompiled `Il2CppSLZ.Marrow.AI.AIBrain`, `Il2CppSLZ.Marrow.PuppetMasta.BehaviourBaseNav`,
  `Il2CppSLZ.Marrow.PuppetMasta.SubBehaviourSfx`, `Il2CppSLZ.Marrow.PuppetMasta.SkinnedBoneRebind`,
  `Il2CppSLZ.Marrow.Audio.FootstepSFX`, `Il2CppSLZ.Marrow.Zones.SpawnDecorator`,
  `Il2CppSLZ.Marrow.AI.SpawnAISettings`, and `Il2CppPuppetMasta.BehaviourPowerLegs` (interop wrappers:
  member names/types only; method bodies invoke native code and are not readable).
- Read the NPC toolkit's `dontClearBaseConfig` validator/assignment and its `BaseEnemyConfig` declaration
  comment; treated those as behavioral evidence, not as game source.
- **Not verified:** no Unity Editor, no AssetBundle build, no BONELAB launch, no spawn/despawn/pool test,
  and no in-game reskin. The `AIBrain` config-clearing sequence, `SetBaseConfig` storage semantics, and
  `ignorePolicy` pool-capacity interaction remain `[INFERENCE]`/`[UNVERIFIED]`.

## Open questions

- Does `AIBrain.SetBaseConfig` copy into `prefabConfig`, set `overrideConfig`, or only cache? The interop
  wrapper has no body; a runtime test that reads `prefabConfig`/`overrideConfig` after the call would
  settle it.
- Does `dontClearBaseConfig == true` also prevent a `SpawnAISettings.overrideConfig` from being applied on
  respawn, or only preserve the prefab config?
- Do pooled NPC instances re-run `SpawnEvents.OnPoolSpawn` before or after `AIBrain` resets state? The
  ordering decides whether a reskin placed in `OnPoolSpawn` sees the donor's final skeleton.
- Which `SpawnPolicyData` values vanilla NPC crates use is not exposed by the packed pallet; a runtime dump
  of `AssetSpawner._pooleeToPolicy`/`SpawnPolicy._data` would answer it.
