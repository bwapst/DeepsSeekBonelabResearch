---
title: Custom Spawnables and Items — prefab contract, crates, policy, pooling
applies_to: Marrow SDK 1.2.0/1.2.1 (warehouse types), Extended Marrow SDK 1.2.1 (dummy game types), BONELAB 1.744.58126
confidence: high for source-verified fields; medium for runtime ordering and packing behavior
last_verified: 2026-12-11
---

# Custom Spawnables and Items

This is the general spawnable/item contract, not the gun/NPC guides. Gun component wiring lives in
`05b-extended-weapon-authoring.md`; NPC rigs in `18-npc-creation.md`; vehicles in
`21-vehicles-physics-destruction.md`; pallet JSON schema in `10-file-formats-and-serialization.md`.

## TL;DR

- A BONELAB spawnable is a **prefab** referenced by a `SpawnableCrate` (`: GameObjectCrate`), not a new
  prefab type. `SpawnableCrate` declares **no members**. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SpawnableCrate.cs:7]
- Official wiki definition: spawnable crates are “physical objects that have at least one rigidbody” and are
  spawned by `CrateSpawner`. [wiki: Spawnables.md]
- The minimum runtime identity is a root `Poolee` + `MarrowEntity` + `MarrowBody` (+ `Rigidbody`), with an
  `InteractableHost` and a `Grip` subclass if it is grabbable, and `ImpactProperties`/`ImpactSFX` if it reacts
  to impacts. Observed in every sampled prop prefab below.
- `Poolee` must sit on the **same GameObject** as `MarrowEntity`: `MarrowEntity.ValidateComponent()` uses
  `GetComponent<Poolee>()`, not `GetComponentInParent`. The auto-add is commented out, so a missing `Poolee`
  stays missing. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:589]
- `SpawnEvents` descendants may sit anywhere below the entity; validation uses
  `GetComponentInParent<Poolee>(true)`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:43]
- Authoring-time `SpawnableCrate` works in base SDK, but the base SDK (1.2.0/1.2.1) contains **no**
  `InteractableHost`, `Grip`, `Poolee`, `SpawnEvents`, `AssetSpawner`, `Spawnable`, or `SpawnPolicyData`.
  Extended 1.2.1 supplies dummy authoring types; the game supplies real implementations.
  [game: Il2CppSLZ.Marrow.dll] [src: sdk120/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:11]
- `Spawnable` is a **struct** of exactly `SpawnableCrateReference crateRef` + `SpawnPolicyData policyData`.
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:8]
- `SpawnPolicyData` has exactly four fields: `groupByCrate`, `maxSize`, `mode` (`GROW`, `REUSEOLDEST`,
  `REUSENEWEST`, `REUSENONE`), `skipDisable`. Do not invent more. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:17]
- Runtime spawn entry point is `AssetSpawner.Spawn(Spawnable, …)`; `SpawnAsync` returns a `Poolee` handle;
  `Despawn(Poolee)` returns it to the pool. The SDK/Extended copies are hollow or empty; only the game runs
  them. [game: Il2CppSLZ.Marrow.dll] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:44]

## 1. Types and assembly boundary

Three different things are named `SLZ.Marrow`:

| Surface | What it is | Relevant spawnable types |
|---|---|---|
| Base Marrow SDK 1.2.0/1.2.1 | authoring package in Unity project | `Crate`, `GameObjectCrate`, `SpawnableCrate`, `MarrowAsset`, `CrateSpawner` (partial, hollow spawn methods), skeleton `MarrowEntity`/`MarrowBody`, `ImpactProperties` |
| Extended Marrow SDK 1.2.1 | community fork package + dummy game scripts | adds `Spawnable`, `SpawnPolicyData`, `AssetSpawner`, `Pool`, `SpawnPolicy`, `Poolee`, `SpawnEvents`, `InteractableHost`, all grip types, `RigidbodySettings`, `MarrowJoint`, `Tracker`, full serialized fields, editor validate/populate menus |
| BONELAB game assembly | IL2CPP runtime | real implementations of everything above; content binds to these at load |

Evidence for the split:

- Base SDK has only 19-line `MarrowEntity` and 20-line `MarrowBody`, each just `Tags`.
  [src: sdk120/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:11]
  [src: sdk120/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:11]
- Base SDK has no `InteractableHost`, `Grip`, `Poolee`, `SpawnEvents`, `AssetSpawner`, `Spawnable`, or
  `SpawnPolicyData` anywhere under `Scripts` (grep returned no files). This is the mechanical reason the
  official docs say custom spawnables are unsupported, not a missing “crate” type.
- Extended `AssetSpawner` methods have empty bodies and `Spawnable.IsValid()` returns `false`; Extended
  `Pool.Spawn`/`SpawnPolicy.Spawn` return `default`.
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:30]
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:16]
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Pool.cs:81]
- Game assembly contains the real types:
  `SLZ.Marrow.Data.{Spawnable,SpawnPolicyData}`, `SLZ.Marrow.Pool.{AssetSpawner,Pool,Poolee,SpawnPolicy,SpawnEvents}`,
  `SLZ.Marrow.{InteractableHost,Grip,TargetGrip,CylinderGrip,BarrelGrip,BoxGrip,SphereGrip,ForcePullGrip,ImpactProperties,ImpactSFX}`,
  `SLZ.Marrow.Interaction.{MarrowEntity,MarrowBody,MarrowJoint,Tracker,RigidbodySettings}`.
  [game: Il2CppSLZ.Marrow.dll]

Content prefabs serialize script references by namespace/class; the game binds them to its IL2CPP types at
load. That is why Extended dummy classes must use the **exact** game names and fields — renaming one breaks
the binding. `[INFERENCE: established KB behavior in AGENTS.md + identical type names in the game assembly]`

## 2. Crate and asset types

### 2.1 Hierarchy

```
Scannable : ScriptableObject
└─ Crate (abstract)                         ICrate, MainAsset, AssetType, Tags, BoneTags
   ├─ CrateT<T>                             typed LoadAssetAsync<T>
   │  └─ GameObjectCrate : CrateT<GameObject>
   │     └─ SpawnableCrate                  empty body
   │        ├─ AvatarCrate                  empty body
   │        └─ VFXCrate                     empty body
   └─ LevelCrate                            scene asset, not a spawnable
```

`SpawnableCrate` is exactly `public class SpawnableCrate : GameObjectCrate {}`.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SpawnableCrate.cs:7]
`AvatarCrate` and `VFXCrate` are likewise empty subclasses of `SpawnableCrate`.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AvatarCrate.cs:7]

### 2.2 `Crate` / `GameObjectCrate` fields

| Member | Type | Notes |
|---|---|---|
| `MainAsset` | `MarrowAsset` virtual | `GameObjectCrate` narrows to `MarrowGameObject`; assigning a plain `MarrowAsset` wraps its GUID. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:23] |
| `MainGameObject` | `MarrowGameObject` | typed accessor on `GameObjectCrate`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:40] |
| `AssetType` | `Type` | `CrateT<T>` returns `typeof(T)`: `GameObject` for a spawnable. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:153] |
| `Tags` | `List<string>` | free-form crate tags; used by `CrateQuery`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:48] |
| `BoneTags` | `TagList` | separate from crate `Tags`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:62] |
| `Pallet` | `Pallet` | non-serialized back-reference; set by `Crate.CreateCrate`, otherwise fill manually. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:31] |
| `PreviewMesh` | `MarrowAssetT<Mesh>` | packed preview mesh, optional. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:43] |
| `CustomQuality` | `bool` | preview mesh generation quality toggle. |
| `PreviewMeshQuality` | `float` (0–1, default 0.5) | |
| `MaxLODLevel` | `int` (0–5) | |
| `ColliderBounds` | `Bounds` | packed as `colliderBounds`; generated from non-trigger colliders. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:61] |

`GameObjectCrate.GenerateColliderBounds(GameObject)` instantiates the prefab, unions every **non-trigger**
`Collider.bounds`, subtracts the instance position, and returns the `Bounds`.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:97]
`GeneratePackedAssets(bool saveAsset = true)` is editor-only and calls `GenerateColliderBounds()` +
`GeneratePreviewMesh()`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:79]

`Crate.CreateCrate(Type, Pallet, string, MarrowAsset, bool)` only accepts the exact types
`SpawnableCrate`, `LevelCrate`, `AvatarCrate`, `VFXCrate`; any other type, including `GameObjectCrate` or a
custom subclass, returns `null`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:126]

### 2.3 `MarrowAsset` — GUID-based Addressables handle

| Member | Type | Verified behavior |
|---|---|---|
| `AssetGUID` | `string` | serialized GUID; Addressables **address** is the GUID. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:24] |
| `OperationHandle` | `AsyncOperationHandle` | load handle cache. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:27] |
| `Asset` | `Object` | `null` until the handle is valid and done. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:29] |
| `LoadAssetAsync<T>()` | `UniTask<T>` | returns cached completed result or calls `Addressables.LoadAssetAsync<T>(AssetGUID)`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:118] |
| `LoadAsset<T>(Action<T>)` | `void` | callback form. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:147] |
| `UnloadAsset(bool forced=false)` | `bool` | no-op unless `forced: true` because refcount is compiled out. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:180] |
| `ReleaseAsset(bool forced=false)` | `bool` | same forced-only behavior. |
| `EditorAsset` | `Object` | editor-only `AssetDatabase` lookup. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:274] |
| `SetEditorAsset(Object)` | `bool` | editor-only; writes the GUID from the asset path. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:291] |

`MarrowGameObject : MarrowAssetT<GameObject>` is the concrete type stored by `GameObjectCrate`.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:393]

## 3. Prefab contract

The official definition is a physical object with **at least one Rigidbody**.
[wiki: Spawnables.md] A prefab with only a mesh is a prop, not a BONELAB spawnable.

### 3.1 Component roles

| Component | Where | Required? | Function / serialized surface |
|---|---|---|---|
| `Poolee` | root, same GO as `MarrowEntity` | yes | pool identity, `ID`, lifecycle callbacks. `SpawnableCrate`, `ID`, `IsInPool`, `OnSpawnDelegate`, `OnDespawnDelegate`, `OnRecycleDelegate`; no serialized fields. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Poolee.cs:11] |
| `MarrowEntity` | root | yes | `TagList _tags`; physics arrays `_bodies`, `_joints`, `_anchorBody`, `_poolee`, `_behaviours`, `_originalScale`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:22] |
| `MarrowBody` | root + every other Rigidbody body | yes, one per body | binds a `Rigidbody` + its colliders/trackers/triggers to the entity; `Entity`, `HasRigidbody`, `isCenterOfMassOverride`, `CenterOfMass`, `InitInEntityTransform`, `_rigidbody`, `_colliders`, `_trackers`, `_triggers`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:14] |
| `InteractableHost` | grabbable body (usually root) | for grabbable items | `manager`, `ignoreBodyOnGrab`, delegates; discovers `Grip`/`ForcePullGrip` children at runtime. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/InteractableHost.cs:13] |
| `Grip` subclass | child collider on layer 15 | for grabbable items | attach point, hand pose, break force, throwability. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Grip.cs:13] |
| `ImpactProperties` | body surface | for impact/decal/damage | `SurfaceDataCard` reference, `decalType`, impact scaling. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19] |
| `ImpactSFX` | body surface | optional | impact/destruction/joint-break audio arrays. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ImpactSFX.cs:10] |
| `RigidbodySettings` | body | optional | mass, COM, inertia-tensor and velocity limits. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/RigidbodySettings.cs:5] |
| `MarrowJoint` | joint GO | for multi-body props | wraps a `ConfigurableJoint`; `_bodyA`, `_bodyB`, `_configurableJoint`, `_entity`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/MarrowJoint.cs:14] |
| `Tracker` | child of each `MarrowBody` | yes, one per body (auto-created) | `_entity`, `_body`, `_collider`; layer 26; collision/trigger proxy. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/Tracker.cs:11] |
| `SpawnEvents` subclass | anywhere below entity | optional | lifecycle hooks; `_poolee` serialized; `OnPoolInitialize/OnPoolSpawn/OnPoolDeInitialize`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:8] |

### 3.2 Exact field tables

**`Grip`** (`Grip : HandReciever, IPoolable`) [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Grip.cs:13] — `isThrowable`,
`ignoreGripTargetOnAttach`, `gripColliders : Collider[]`, `additionalGripColliders : Collider[]`,
`handleAmplifyCurve : AnimationCurve`, `handPose : HandPose`, `primaryMovementAxis`/`secondaryMovementAxis :
Vector3`, `gripOptions : InteractionOptions` (`MultipleHands=1`, `ToggledGrip=2`, `FarHover=4`,
`SwitchHands=8`), `priority : float` (Range 0–10, 0 wins), `minBreakForce`/`maxBreakForce : float`,
`defaultGripDistance`, `radius`, `targetTransform : Transform`.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Grip.cs:91-146] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/InteractionOptions.cs:6]

Grip subclasses (same namespace; most derive from `TargetGrip`; `GenericGrip` derives directly from `Grip`, and `ForcePullGrip` from `MonoBehaviour`):

| Type | Adds |
|---|---|
| `TargetGrip` | `rotationLimit` (0–180, tooltip “Defaults to 180”), `rotationPriorityBuffer`, `handPoseOnFlippedPrimaryAxis`, `targetFlipOnPrimaryAxis`, `targetFlipOnTertiaryAxis`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/TargetGrip.cs:6] |
| `CylinderGrip` | `dynamicFriction`, `staticFriction`, `limit` (“Meters plus and minus”), `hasCapA`, `hasCapB`, `ignoreFlipOnZ`, `rotationalFrictionMult`, `aspectRatio`, `variableRadius`, `RadiusCurve`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/CylinderGrip.cs:7] |
| `SphereGrip` | `autoConfigure`, `dynamicFriction`, `staticFriction`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SphereGrip.cs:7] |
| `BarrelGrip` | per-region ring/side/edge/cap poses + break forces, `ringThickness`, `isCurveOverride`, `heightAndRadiusCurve`, `enabledCaps` (`PositiveCap=1`, `NegativeCap=2`). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/BarrelGrip.cs:8] |
| `BoxGrip` | `sandwichSize=0.15`, `edgePadding=0.2`, `faceInsetdistance`, `faceDepth`, face/edge/corner poses + radii, `enabledFaces`/`enabledEdges`/`enabledCorners` flags, `canBe{...}Grabbed`, `_boxCollider`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/BoxGrip.cs:14] |
| `ForcePullGrip : MonoBehaviour` | **not a `Grip`**: `maxSpeed`, read-only `state` (`IDELING`, `LONGHOVERING`, `PULLING`), `Enable()`, `Disable()`, `OnForcePullComplete(Hand)`; place beside a grip. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ForcePullGrip.cs:10] |

**`InteractableHost`** [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/InteractableHost.cs:84] — `manager`,
`ignoreBodyOnGrab`, `onHandAttachedDelegate`/`onHandDetachedDelegate : Action<InteractableHost,Hand>`;
private `_grips`/`_fpGrips`; runtime `Colliders`, `Body`, `Rb`, `IsStatic`, `HasRigidbody`, `IsAttached`,
`IsPulling`.

**`ImpactProperties`** — authoring surface is only `DataCardReference<SurfaceDataCard> _surfaceDataCard` and
`DecalType decalType` (`None=-1`, `Collider=0`). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19] Game adds
`surfaceData : SurfaceData`, `megaPascalModifier`, `_isSetup`, `_isSurfaceDataLoaded`, `_cachedSurfaceData`,
`SetupSurfaceData()`, `ReceiveAttack(Attack)`. [game: Il2CppSLZ.Marrow.dll]

**`ImpactSFX`** [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ImpactSFX.cs:10] — `impactSoft`, `impactHard`, `destruction`,
`jointBreak`, `altImpact` (`AudioClip[]`), `altImpactColliders : Collider[]`, `pitchMod`, `bluntAttack`,
`bluntDamageMult`, `minVelocity`, `velocityClipSplit`, `jointBreakVolume`, `manager`.

**`RigidbodySettings`** [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/RigidbodySettings.cs:5] — `disableITCalc`,
`scaleMass`, `comOverride`, `maxAv`, `iTensorMult`, `ignoreHierarchy`, `drawCom`, `resetOnEnable`,
`localColliders`, `collidersToIgnore`.

**`MarrowBody`** [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:14] — `Entity`, `_tags`, `HasRigidbody`,
`isCenterOfMassOverride`, `CenterOfMass`, `InitInEntityTransform`, `_rigidbody`, `_defaultRigidbodyInfo`,
`_colliders`, `_trackers`, `_triggers`, `_bodiesToIgnore`, `_collidersToIgnore`.
**`MarrowJoint`** [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/MarrowJoint.cs:17] — `_bodyA`, `_bodyB`,
`_configurableJoint`, `_entity`, `_defaultConfigJointInfo`.
**`Tracker`** [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/Tracker.cs:16] — `_entity`, `_body`, `_collider`;
validation adds a `BoxCollider`, assigns body/entity, renames `Tracker[<body>]`, and destroys itself if no
ancestor body exists. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/Tracker.cs:108]

### 3.3 Editor validation wiring

`MarrowEntity.ValidateComponent()` is the authoritative prefab fix-up pass
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:525]:

1. `_originalScale = transform.localScale`.
2. For every `Tracker` below: `tracker.ValidateComponent()` (adds collider, sets layer ≥26, assigns body/entity).
3. For every `MarrowBody` below: `body.ValidateComponent()`, keep only bodies whose `Entity == this`, set
   `_anchorBody = _bodies[0]`.
4. For every `MarrowJoint` below: validate, assign entity.
5. For every `MarrowBehaviour` below: set `marrowEntity`, keep only those parented to this entity.
6. `_poolee = GetComponent<Poolee>()` — **does not add one** (the `AddComponent` is commented out).
7. For every `SpawnEvents` below: `spawnEvent.ValidateComponent()` → `_poolee = GetComponentInParent<Poolee>(true)`.

`MarrowBody.ValidateComponent()` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:398]:

- If the body has no `InteractableHost` but has at least one `Grip` in its subtree, it **adds**
  `InteractableHost` automatically.
- Resolves `Entity` from self or parent entity; computes `InitInEntityTransform`.
- Caches `_rigidbody` and `HasRigidbody` (true only if a `Rigidbody` is on that exact GO).
- Splits colliders: those under a `Tracker` go to `_trackers`; other triggers go to `_triggers`; others to
  `_colliders`.
- If no tracker exists, `GenerateNewTracker()` creates one.
- Recomputes bounds.

`Tracker.ValidateComponent()` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/Tracker.cs:108]:

- Adds a `BoxCollider` if `_collider` is null.
- Requires an ancestor `MarrowBody`; otherwise destroys itself and its GameObject.
- Sets `_entity` from ancestor `MarrowEntity`, then `ValidateLayer()` forces layer ≥ 26 (EntityTracker).

Extended also provides editor menus
`GameObject/[Experimental] Populate Marrow Components` and `[Experimental] Delete Marrow Components`.
The menu handler adds `Poolee` if absent, then adds a `MarrowEntity`, a `MarrowBody` per `Rigidbody`, a
`MarrowJoint` per `ConfigurableJoint`, and runs `ValidateComponent()` on every entity. It does **not** add
`InteractableHost`, grips, `ImpactProperties`, or `ImpactSFX`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:713]

### 3.4 Layers

`MarrowLayers` values that matter for items: `Dynamic = 10`, `Interactable = 15`, `Socket = 18`, `Plug = 19`,
`EntityTracker = 26`, `BeingTracker = 27`, `ObserverTracker = 28`, `EntityTrigger = 29`.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowLayers.cs:3]

Observed convention in shipped mod prefabs:

| Object | Layer |
|---|---|
| prefab root | 0 (`Default`) |
| physics/mesh body with collider | 10 (`Dynamic`) |
| grip object with collider | 15 (`Interactable`) |
| tracker object | 26 (`EntityTracker`) |

`[local: Mods/BaBaCorp.BaBasToybox/babastoybox_spawnables_assets_spawnable/beachball.bundle]` — root 0,
`Grip` 15, `Beach ball` 10, `Tracker[Beach Ball]` 26. Same pattern in `bigsqueakhammer.bundle`.
`Tracker.ValidateLayer()` only enforces `>= 26`, so it will not fix a grip on the wrong layer.

### 3.5 Empirically observed prefab shapes

Read with UnityPy 1.25.4 from installed, read-only mod bundles (script class names are stripped; component
types below were inferred from exact serialized field sets):

- **Simple grabbable prop** — `beachball.bundle`: root Transform + Rigidbody + `UpdateEvents`, `Poolee`
  (zero fields), `MarrowEntity`, `MarrowBody`, `InteractableHost`, `ImpactProperties`, `ImpactSFX`; child
  `Grip` layer 15 with `SphereCollider` + `Grip`; child `Beach ball` layer 10 with mesh + collider;
  child `Tracker[Beach Ball]` layer 26. [local: Mods/BaBaCorp.BaBasToybox/babastoybox_spawnables_assets_spawnable/beachball.bundle]
- **Hinged / multi-body** — `treasurechest.bundle`: root `Chest` + `Lid` child, each with its own
  `Rigidbody`; `Lid` also has `ConfigurableJoint`, `MarrowBody`, `MarrowJoint`, impact components.
- **Multi-body melee** — `bigsqueakhammer.bundle`: root + `Left End`/`Right End` bodies with
  `ConfigurableJoint` + `MarrowBody` + `MarrowJoint`; `Handle Grip` has `CylinderGrip` + `ForcePullGrip`;
  `Weapon Slot` has a `WeaponSlot`; trackers on root and both ends.
- **Ammo pickup** — `lplightammopickup.bundle`: standard root plus a `trigger` child with `AmmoPickup`
  (`ammoGroup`, `ammoCount`, `collectAudioClip`, `OnAmmoCollect`, three `Spawnable` VFX fields), and a
  `targetGrip` child with `SphereGrip`. [local: Mods/CyberBlue.LowPolyMiscs/lowpolymiscs_spawnables_assets_spawnable/lplightammopickup.bundle]
- **Weapon** — `ak203.bundle` root adds `Animator`, `RigidbodySettings`, `Gun`, `GunSFX`, handgun + slide
  virtual controllers to the standard set (11 MonoBehaviours). [local: Mods/CyberBlue.LowPolyWeaponPack/lowpolyweaponpack_spawnables_assets_spawnable/ak203.bundle]

## 4. Spawn path and pooling

### 4.1 `AssetSpawner` public API

Exact game signatures [game: Il2CppSLZ.Marrow.dll]; Extended has the same names with empty bodies
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:30].

| Method | Signature | Purpose |
|---|---|---|
| `Register` | `static void Register(Spawnable spawnable)` | register/preload a spawnable; recipe guides say once per `Spawnable`. |
| `RegisterAsync` | `static UniTask RegisterAsync(Barcode barcode)` | async registration by crate barcode. |
| `InstantiateForWarmupAsync` | `static UniTask InstantiateForWarmupAsync(Spawnable spawnable)` | warm the pool/template. |
| `Spawn` | `static void Spawn(Spawnable spawnable, Vector3 position, Quaternion rotation, Vector3? scale, Transform parent, bool ignorePolicy, int? groupID, Action<GameObject> spawnCallback, Action<GameObject> despawnCallback)` | fire-and-forget spawn. |
| `SpawnAsync` | `static UniTask<Poolee> SpawnAsync(Spawnable, Vector3 = default, Quaternion = default, Vector3? = null, Transform = null, bool ignorePolicy = false, int? groupID = null, Action<GameObject> spawnCallback = null, Action<GameObject> despawnCallback = null, Action<GameObject> recycleCallback = null)` | spawn and return a handle. |
| `Clear` | `static void Clear(Poolee poolee)` | remove from pool tracking (level unload / hard cleanup). |
| `Despawn` | `static void Despawn(Poolee poolee)` | return to pool. |
| `GetNewID` | `static ulong GetNewID()` | spawn ID allocator. |

Internal bookkeeping (game): `_barcodeToPool : Dictionary<Barcode, Pool>`,
`_pooleeToPolicy : Dictionary<Poolee, SpawnPolicy>`, `_policySpawns : Dictionary<int, SpawnPolicy>`,
`_poolList : List<Pool>`, static `_spawnCount`.
[game: Il2CppSLZ.Marrow.dll]

`Spawnable` is a value type. Configure `crateRef` and `policyData` **before** `Register`/`Spawn`.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:8]

### 4.2 `Pool`, `SpawnPolicy`, `Poolee`

`Pool` (game/Extended same surface) [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Pool.cs:12]:

| Member | Type |
|---|---|
| `_crate` | `SpawnableCrate` |
| `_templateObject` | `GameObject` |
| `_objects`, `_despawned`, `_spawned` | `List<Poolee>` |
| `Pool(SpawnableCrate sc, Transform rootTransform = null)` | ctor |
| `Spawn(Vector3, Quaternion, Vector3?, Transform, bool forceInstantiation = false)` | `UniTask<Poolee>` |
| `Clear(Poolee)` / `Despawn(Poolee, bool skipDisable = false)` | pool lifecycle |

`SpawnPolicy` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnPolicy.cs:12] — `_poolees : List<Poolee>`,
`_requestedSpawns : int`, `_data : SpawnPolicyData`; `SpawnPolicy(SpawnPolicyData)`;
`virtual UniTask<Poolee> Spawn(Pool, Vector3 = default, Quaternion = default, Vector3? = null, Transform = null)`;
`virtual UniTask<Poolee> SpawnFromPool(…)`; `Clear(Poolee)`; `virtual bool Despawn(Pool, Poolee)`.

`Poolee` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Poolee.cs:11] — `SpawnableCrate`, `ID : ulong`, `IsInPool`;
`OnInitialize`, `OnSpawnEvent`, `OnSpawn`, `OnDespawnEvent`, `OnRecycleEvent`, `OnDeinitialize`,
`Despawn()`, `RegisterPoolable(IPoolable)`, `DeregisterPoolable(IPoolable)`;
delegates `Action<GameObject> OnSpawnDelegate/OnDespawnDelegate/OnRecycleDelegate`.

`IPoolable` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/IPoolable.cs:3] — `OnPoolInitialize()`, `OnPoolSpawn()`,
`OnPoolDeInitialize()`. `SpawnEvents`, `Grip`, and `ObjectDestructible` implement it.

Lifecycle ordering is not visible from IL2CPP stubs; the method names imply:
template instantiate → `OnInitialize`/`OnSpawnEvent` → `OnSpawn` → despawn
`OnDespawnEvent` → disable + `IsInPool=true` → recycle `OnRecycleEvent` → `OnInitialize` again.
`[INFERENCE: Poolee method names + doc 11]` Treat “OnSpawnEvent before OnSpawn” as unverified; do not
depend on callback order across separate components.

### 4.3 `SpawnPolicyData`

Exact fields [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:6]:

| Field | Type | Tooltip / values |
|---|---|---|
| `groupByCrate` | `bool` | “Grouping pools by crate will apply policy rules per-crate” |
| `maxSize` | `int` | “Maximum size the pool will contain” |
| `mode` | `SpawnPolicyData.PolicyRule` | `GROW = 0`, `REUSEOLDEST = 1`, `REUSENEWEST = 2`, `REUSENONE = 3` |
| `skipDisable` | `bool` | “Skips Disable phase of the pool spawning” |

Asset menu: `Assets > Create > StressLevelZero > Spawn Policy Data`.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:5] The game type has identical field names/types
[game: Il2CppSLZ.Marrow.dll].

There is no `maxSize` default in the source (C# `0` unless the asset was authored otherwise). Do not assume
`0` means unlimited or that `GROW` ignores `maxSize`; both are unverified.

### 4.4 `ignorePolicy` and `groupID`

`ignorePolicy: true` is the only explicit bypass on the spawn call. It is used for scripted one-shots and
previews. It does **not** mean “no pooling”: the object is still a `Poolee` from a `Pool`.
`[INFERENCE: AssetSpawner signature + Pool.Spawn(forceInstantiation) + doc 11; exact native branch unverified]`

Because `ignorePolicy` objects may not be registered in `_pooleeToPolicy`, do not rely on policy bookkeeping
for them. If you need normal capacity/reuse semantics, pass `ignorePolicy: false` and a real
`SpawnPolicyData`. `[INFERENCE]`

`groupID` groups policy spawns under an integer key; `SpawnPolicyData.groupByCrate` is the per-crate variant.
Precedence between `groupID` and `groupByCrate` is not verified.

## 5. Crate and policy setup

### 5.1 Authoring a `SpawnableCrate` (base SDK works)

```csharp
#if UNITY_EDITOR
using SLZ.Marrow.Warehouse;
using UnityEditor;
using UnityEngine;

public static class SpawnableItemAuthoring
{
    public static SpawnableCrate Create(Pallet pallet, string title, GameObject prefab, string folder)
    {
        string guid = AssetDatabase.AssetPathToGUID(AssetDatabase.GetAssetPath(prefab));
        var crate = Crate.CreateCrate(typeof(SpawnableCrate), pallet, title, new MarrowAsset(guid));
        if (crate == null) { Debug.LogError("crate type rejected"); return null; }

        var spawnable = (SpawnableCrate)crate;
        spawnable.MainGameObject.SetEditorAsset(prefab);          // editor-only
        spawnable.ColliderBounds = GameObjectCrate.GenerateColliderBounds(prefab);
        spawnable.Tags.Add("Prop");
        spawnable.GenerateBarcode(true);                           // embeds pallet barcode

        AssetDatabase.CreateAsset(spawnable, $"{folder}/{spawnable.GetAssetFilename()}");
        pallet.Crates.Add(spawnable);                              // CreateCrate does not add it
        EditorUtility.SetDirty(pallet);
        AssetDatabase.SaveAssets();
        return spawnable;
    }
}
#endif
```

Ordering constraints:

- Generate the **pallet** barcode before crates; crate barcodes embed `Pallet.Barcode.ID`
  (`palletBarcode + crateName + title`). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:85]
- `Crate.CreateCrate` sets `Title`, `Pallet`, `MainAsset`, and optionally generates the barcode, but does
  **not** add the crate to `pallet.Crates` or save the asset. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:126]
- `MainAsset` setter converts a plain `MarrowAsset` to `MarrowGameObject`; passing a `MarrowGameObject`
  directly is also valid. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:31]
- `GenerateColliderBounds` ignores trigger colliders. If your item is entirely triggers, the packed bounds
  are empty. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:110]

### 5.2 Policy asset

Only Extended (or a game-side code mod) can compile against `SpawnPolicyData`:

```csharp
#if UNITY_EDITOR
using SLZ.Marrow.Data;
using UnityEditor;
using UnityEngine;

public static class PolicyAuthoring
{
    public static SpawnPolicyData Create(string path)
    {
        var p = ScriptableObject.CreateInstance<SpawnPolicyData>();
        p.groupByCrate = true; p.maxSize = 16;
        p.mode = SpawnPolicyData.PolicyRule.REUSEOLDEST;
        p.skipDisable = false;
        AssetDatabase.CreateAsset(p, path);
        AssetDatabase.SaveAssets();
        return p;
    }
}
#endif
```

In base SDK this snippet does not compile; in Extended it compiles but is only data for the game's
runtime `SpawnPolicy`.

Where the policy is attached:

| Host | Field | Availability |
|---|---|---|
| `SLZ.Marrow.Data.Spawnable` (per spawn call) | `policyData` | game + Extended |
| `SLZ.Marrow.Warehouse.CrateSpawner` (scene spawner) | `policyData` | **game only**; base SDK `CrateSpawner` has no such field. [game: Il2CppSLZ.Marrow.dll] |


### 5.3 Pallet packing facts

- `Crate.Pack` writes `mainAsset` (the GUID string) and `tags`; `GameObjectCrate.Pack` adds
  `colliderBounds`; `GameObjectCrate.ExportPackedAssets` adds `PreviewMesh`.
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:103] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:175]
- Packed output is `<PalletBarcode>.pallet.json` plus a catalog and Addressables bundles; schema details
  are in `10-file-formats-and-serialization.md`.
- Sampled installed pallets contain **no** `spawn-policy-data` object. Policy assets appear inside
  `deduped_assets_spawnpolicydata/` bundle folders when referenced, not as pallet JSON entries.
  [local: Mods/CyberBlue.LowPolyWeaponPack/] `[INFERENCE: pallet JSON serializes Crates/DataCards only]`
- Tags are per-crate strings; `CrateQuery.Filter` returns true if the tag matches **or** the title matches
  (OR, not AND), tag comparison is `OrdinalIgnoreCase`, title is substring.
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateQuery.cs:78]

### 5.4 Base SDK limitation, precisely

| Doable with base SDK 1.2.0/1.2.1 | Not doable with base SDK |
|---|---|
| Create/save a `SpawnableCrate` asset; set `MainGameObject`, `PreviewMesh`, `ColliderBounds`, `Tags`. | Add `InteractableHost`, `Grip`, `Poolee`, `SpawnEvents`, `MarrowJoint`, `Tracker`, or `RigidbodySettings` to the prefab — the types are absent. |
| Pack a pallet containing that crate and a prefab GUID. | Make the prefab behave as a first-class spawnable (grab, pool, impact, despawn) without Extended or game-side components. |
| Reference and spawn existing game/mod crates from a level via `CrateSpawner`. | Author `SpawnPolicyData`, `Spawnable`, or call `AssetSpawner` from SDK code. |

Official docs: “Creating Custom Spawnables is not currently supported.”
[wiki: Spawnables.md] The 1.2.0 changelog repeats `Custom Spawnables unsupported`; 1.2.1 omits the
Known Issues section but the docs page is unchanged. [src: com.stresslevelzero.marrow.sdk@1.2.0/CHANGELOG.md:26]

`BuildPallet.md` nevertheless says a mod containing “a `Spawnable` custom item” can be found in the Utility
Gun menus, which is why working custom items exist in the wild.
[wiki: BuildPallet.md] Treat the exact game-version behavior as `[UNVERIFIED]`.

## 6. Item categories

### 6.1 Simple prop / pickup

1. Root `Transform`; no collider/renderer on the root (observed convention).
2. `Rigidbody` on every physical body; root must have one (wiki definition).
3. `Poolee` + `MarrowEntity` on the root; `MarrowBody` on root and every other Rigidbody body.
4. `InteractableHost` on the grabbable body; a `Grip` subclass under a collider on layer 15 with
   `targetTransform`, `handPose`, `gripOptions`; set `isThrowable` if throwable.
5. `ImpactProperties` with a `SurfaceDataCard`; `ImpactSFX` if it should make noise; a `Tracker` under each
   `MarrowBody` (validation creates it, layer 26).
6. Validate with `MarrowEntity.ValidateComponent()` (or the Populate menu); check `_bodies` non-empty,
   `_poolee` non-null, `HasRigidbody` true, one tracker per body.

Observed: `Beach Ball` (sphere grip, throwable), `Paper Cup` (many child colliders), `Cigarette`.

### 6.2 Melee

Prop recipe plus:

- `CylinderGrip` on the handle (observed in `bigsqueakhammer.bundle`), with `limit`,
  `dynamicFriction`/`staticFriction`, `hasCapA/B`, and a sibling `ForcePullGrip`.
- Optional `WeaponSlot` child (`slotType`, `interactableHost`, `grip`, `onSlotInsert`, `onSlotRemove`).
- `ImpactSFX` with `bluntAttack`/`bluntDamageMult` or `destruction`; `ImpactProperties` on the head.
- Hinged/floppy weapons: multiple `Rigidbody` + `MarrowBody` bodies joined by `ConfigurableJoint` +
  `MarrowJoint`; each body needs its own `Tracker`.
- `ObjectDestructible` only if it should break (see 6.5).

### 6.3 Throwable

- Same as simple prop; set `Grip.isThrowable = true`.
- The grip builds velocity history (`velocityHistory`, `angVelocityHistory`) used for throw release.
- Use `SphereGrip` for balls, `CylinderGrip` for bottles/bats, `BoxGrip` for crates.
- Do not put the `Rigidbody` on the grip child; it belongs on the physical body. Observed grips are
  collider-only children.

### 6.4 Ammo, magazines, attachments, consumables

**Ammo pickup** — game-side `SLZ.Bonelab.AmmoPickup : SpawnEvents` [game: Assembly-CSharp.dll] fields:
`ammoGroup : AmmoGroup`, `ammoCount : int`, `collectAudioClip : AudioClip`, `OnAmmoCollect : UnityEvent`,
`animeCollectVFXSpawnable`/`bulletBlastVFXSpawnable`/`smokerVFXSpawnable : Spawnable`, `_isCollected : bool`,
`scale : Vector3`. Place it on a trigger child; the root still needs `Poolee`, `MarrowEntity`, `MarrowBody`,
`InteractableHost`, impact components, and a `Grip` if pick-up-able. Observed
`lplightammopickup.bundle` matches this.

**Magazine / attachment** — `Magazine : SpawnEvents` carries `magazineState`, `magazinePlug : AmmoPlug`,
`grip : Grip`, `insertPointTransform`, `interactableHost`, cartridge targets, `ammoPouchOffset`.
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Magazine.cs:13] `AmmoPlug : AlignPlug` adds
`magazine`; `AmmoSocket : Socket` adds `IsClearOnInsert`, `HasMagazine`, `EjectMagazine`,
`ForceLoadAsync(MagazineData)`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AmmoPlug.cs:3]
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AmmoSocket.cs:9] Base `Plug`: `host`,
`effectiveRadius`; base `Socket`: `proxyGrip`, `endDistance`, `influenceRadius`, `endTransform`, `host`,
`cutoffDirection`; layers socket 18, plug 19. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Plug.cs:5]
[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowLayers.cs:13]

**Consumable / usable** — no single engine component. Observed `burger.bundle` composes a normal prop
with `BoxGrip`, a trigger hierarchy carrying zone/UltEvent components, and a child `CrateSpawner (Effect -
Eat)` that spawns the effect crate. Use a trigger + `CrateSpawner`/`SpawnEvents` script for the effect, or a
custom `MarrowBehaviour` for game logic. Do not expect an SDK-side “consumable” base class.

### 6.5 Deformable / destructible

`ObjectDestructible : SpawnEvents, IAttackReceiver` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ObjectDestructible.cs:15]:

| Group | Fields |
|---|---|
| Loot | `lootTable : LootTableData`, `OnLootSpawn : DestructableLootSpawnEvent`, `spawnTarget` |
| Damage | `minVelocityDeltaSqr`, `damageFromImpact`, `maxHealth`, `reqHitCount`, `perBloodied`, `explosiveForceOnDestruct` |
| Attack | `damageFromAttack`, `attackMod`, `attackType`, `modTypeDamage` |
| Critical | `colCrit`, `modCrit`, `modImpact`, `thrImpact`, `feetDamageMult` |
| Fragments | `spawnFragments : SpawnFragmentArray[]`, `CustomFragmentObjects : GameObject[]` |
| Dependencies | `_impactSfx`, `blasterDustSpawnable`, `impactSmokerSpawnable`, `breakEffectSpawnable` |

Because it extends `SpawnEvents`, put it on a child of the root `Poolee` (parent lookup works) or on the
root. Full destruction/joint/impact depth is in `21-vehicles-physics-destruction.md`.

### 6.6 Vehicle

- Crate tag observed: `Vehicle` (6 of 7 crates in `BaBaCorp.AssortedAutomobiles`).
- Game/Extended `Atv` component fields: four `ConfigurableJoint` wheel joints, `maxSpeed`, `wheelRadius`,
  `steeringWheel`, `frontAxle`, `mainBody`, `driverSeat`, `motorSfx`, seat physic materials, four
  `CollisionStaySensor`s, skid clips. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Atv.cs:6]
- Vehicles are multi-body spawnables: every `Rigidbody` needs `MarrowBody`, every `ConfigurableJoint` needs
  `MarrowJoint`, and every body needs a `Tracker`. Driving/wheel/suspension details are deferred to doc 21.

## 7. Real installed examples (pallet-level)

All values read from installed pallet JSON/manifests. Mods were not modified.

| Pallet | SDK / pkg version | Spawnable crates | Evidence |
|---|---|---:|---|
| `BaBaCorp.BaBasToybox` | 1.2.0 / 1.0.0 | 137 (+14 BoneTag DataCards) | tags: `Prop` 117, `Toy` 39, `Complex` 37, `Construction` 28; examples `Beach Ball`, `Big Squeak Hammer`, `Treasure Chest`, `Burger`, `Micro Sopper` (`Vehicle`). [local: Mods/BaBaCorp.BaBasToybox/BaBaCorp.BaBasToybox.pallet.json] |
| `CyberBlue.LowPolyWeaponPack` | 1.2.0 / 1.2.1 | 206 | 194 tagged; `Gun`/`Rifle`/`Pistol`/`Shotgun`/`SMG`/`Sniper` plus `Cartridge`; e.g. `AK-203`, `AA-12`, `M134`-style cartridge props. [local: Mods/CyberBlue.LowPolyWeaponPack/CyberBlue.LowPolyWeaponPack.pallet.json] |
| `Cappycot.M134Minigun` | 1.1.0 / 1.2.5 | 3 | `M134 Minigun`, `M134 Minigun (3000 RPM)`, `M134 Tracer Projectile`; tags `Gun`,`Weapon` on the first two. Old bundle format (UnityPy could not read the minigun payload). [local: Mods/Cappycot.M134Minigun/Cappycot.M134Minigun.pallet.json] |
| `CyberBlue.LowPolyMiscs` | 1.2.0 / 0.11 | 28 | 6 `Ammo` pickups (`LP - Light/Medium/Heavy`, plus small variants), NPCs, FX; e.g. `LP - Light Ammo Pickup`, `LP - Small Light Ammo Pickup (15)`. [local: Mods/CyberBlue.LowPolyMiscs/CyberBlue.LowPolyMiscs.pallet.json] |
| `BaBaCorp.AssortedAutomobiles` | 1.2.0 / 1.0.0 | 7 | 6 tagged `Vehicle` (coupe, sedan, SUV, go-kart, van, pickup) + `Spraypaint Mist`. [local: Mods/BaBaCorp.AssortedAutomobiles/BaBaCorp.AssortedAutomobiles.pallet.json] |

Cross-pallet observations:

- These examples are dominated by `crate-spawnable#0` and `datacard-bonetag#0` objects, but not exclusively: `CyberBlue.LowPolyMiscs` also contains a `SurfaceDataCard` (`datacard-surfacedata#0`). Do not assume a pallet only holds crates and tags; `deduped_assets_spawnpolicydata/` appears where referenced.
- Tags are crate metadata, not gameplay tags on `MarrowEntity`/`MarrowBody`.
- A pallet can contain a crate whose prefab is broken; packing does not validate component wiring. The
  runtime failure appears only when spawned.

## 8. Test checklist

Editor / asset:

- [ ] Pallet barcode valid and generated **before** crates. Crate barcode embeds it.
- [ ] `SpawnableCrate.MainGameObject` points at the prefab; `AssetGUID` non-empty.
- [ ] `ColliderBounds` non-zero and encloses the visual mesh (non-trigger colliders only).
- [ ] Crate tags present and intended for `CrateQuery`/Utility Gun filtering.
- [ ] Prefab root has `Poolee` and `MarrowEntity` on the **same** GameObject.
- [ ] `MarrowEntity.ValidateComponent()` leaves `_poolee != null`, `_bodies.Length > 0`,
      `_anchorBody != null`, one `Tracker` per body.
- [ ] Every `Rigidbody` has a `MarrowBody` with `HasRigidbody == true`.
- [ ] Every `MarrowBody` has a `Tracker` on layer 26.
- [ ] Grabbable body has `InteractableHost`; grip collider is on layer 15; `targetTransform` assigned.
- [ ] Impact surfaces have `ImpactProperties` with a valid `SurfaceDataCard`; `ImpactSFX` clips assigned.
- [ ] Multi-body props: each `ConfigurableJoint` has a `MarrowJoint` with `_bodyA`/`_bodyB` set.
- [ ] No missing scripts in the prefab (base SDK cannot resolve Extended/game types).

Pack / install:

- [ ] Pallet packs without `ValidatePallet` warnings (title/author/barcode).
- [ ] `<Barcode>.pallet.json`, `catalog_*.json`, and bundles exist in the output folder.
- [ ] Mod folder copied under `Mods/`; manifest `active: true`; catalog path exists.

In game:

- [ ] Spawn once from the Utility Gun / crate menu; object appears at the expected scale.
- [ ] Grab with either hand; release; throw; re-grab.
- [ ] Impact a wall/another prop; decal and SFX fire; no console exception.
- [ ] Despawn (or leave the zone); spawn again — confirms pooling/recycle, not a one-shot instantiate.
- [ ] Spawn a second copy; confirms `maxSize`/reuse rule if a policy is attached.
- [ ] Multi-body: joints do not explode; trackers stay on their bodies.
- [ ] Ammo/attachment: trigger collects; socket locks/ejects; `Poolee` still valid after collection.

Code path:

- [ ] `AssetWarehouse.Instance.TryGetCrate<SpawnableCrate>(barcode, out var crate)` succeeds.
- [ ] `new Spawnable { crateRef = new SpawnableCrateReference(crate.Barcode) }.IsValid()` is true in game.
- [ ] `AssetSpawner.Register(spawnable)` before the first `Spawn`/`SpawnAsync`.
- [ ] Keep the returned `Poolee`; `AssetSpawner.Despawn(poolee)` on cleanup. Never `Object.Destroy` a
      pooled instance.
- [ ] Log `poolee.ID`, `poolee.SpawnableCrate.Barcode.ID`, and `poolee.IsInPool` around despawn.

## 9. Failure table

| Symptom | Likely cause | Fix / evidence |
|---|---|---|
| Spawned prefab falls through world / no physics | root has no `Rigidbody`, or `MarrowBody` not on the Rigidbody GO | Add `Rigidbody` + `MarrowBody`; wiki requires at least one rigidbody. [wiki: Spawnables.md] |
| Object spawns but cannot be grabbed | no `InteractableHost`, or grip collider not on layer 15, or no `Grip` subclass | Add host + grip; observed grips are children on layer 15. `MarrowBody.ValidateComponent` auto-adds host only when a grip exists. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:412] |
| Grip hovers but hand snaps to origin | `targetTransform` unassigned or grip child has no collider | Assign target; add collider to the grip GO; layer 15. |
| Weapon/item not initialized, no spawn callback, despawn broken | `Poolee` missing or on a different GO than `MarrowEntity` | Add `Poolee` to the entity root; `MarrowEntity` uses `GetComponent<Poolee>()`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:589] |
| `SpawnEvents._poolee` is null | `Poolee` is not an ancestor | `SpawnEvents.ValidateComponent()` uses `GetComponentInParent<Poolee>(true)`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:43] |
| Tracker GameObject disappears when validating | tracker has no ancestor `MarrowBody` | Put tracker under a body; validation destroys it otherwise. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/Tracker.cs:126] |
| Jointed prop explodes / parts separate | child Rigidbody lacks `MarrowBody`/`MarrowJoint`, or joint bodies unassigned | One `MarrowBody` per body; one `MarrowJoint` per `ConfigurableJoint`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:719] |
| Hits do nothing / no decals | `ImpactProperties` missing or `SurfaceDataCard` invalid | Add both; game loads `SurfaceData` asynchronously and uses `megaPascalModifier`. [game: Il2CppSLZ.Marrow.dll] |
| No impact sound | `ImpactSFX` missing or arrays empty | Add `ImpactSFX`; assign `impactSoft`/`impactHard`/`destruction`/`jointBreak`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ImpactSFX.cs:10] |
| Mass/COM feels wrong, spins wildly | no `RigidbodySettings`, or COM override wrong | Add/comfigure `RigidbodySettings` (`scaleMass`, `comOverride`, `maxAv`, `iTensorMult`). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/RigidbodySettings.cs:5] |
| Crate packs but is invisible in game | `MainGameObject` GUID not in Addressables/bundle, or prefab missing scripts | Verify `mainAsset` GUID in pallet JSON and bundle contents; pack registry builds. |
| Spawn call does nothing | `crateRef` empty/invalid, warehouse not ready, or `Register` not called | Check `crateRef.Barcode.ID`, `AssetWarehouse.ready`, call `Register` once. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:30] |
| Spawned object destroyed on zone unload but pool still holds it | `Object.Destroy` used instead of `AssetSpawner.Despawn` | Use `Poolee.Despawn()`/`AssetSpawner.Despawn`; `Clear` for pool teardown. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:53] |
| `SpawnPolicyData` limits ignored | `ignorePolicy: true` or policy not attached | Pass `ignorePolicy: false` and a `policyData`; game-only `CrateSpawner.policyData` field. [game: Il2CppSLZ.Marrow.dll] |
| `CrateQuery` spawns the wrong crate | tag/title filter is OR, tag is exact, title is substring; editor-only barcode override | Use direct `SpawnableCrateReference` for deterministic runtime spawns. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateQuery.cs:78] |

## 10. Gotchas

- **`Spawnable` is a struct.** Mutating a copy after `Register` does not update the pool.
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:8]
- **`Poolee` is not auto-added by `MarrowEntity`.** The AddComponent line is commented out; use the
  Extended populator or add it manually. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:589]
- **`Tracker` self-destructs** if it cannot find a `MarrowBody` ancestor. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/Tracker.cs:126]
- **`MarrowBody` auto-adds `InteractableHost` only in editor validation and only if a grip exists below it.**
  Do not rely on this at runtime; add the host explicitly. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:412]
- **`MarrowAsset.UnloadAsset()` is a no-op unless `forced: true`.** Refcounting is compiled out.
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:180]
- **`CrateSpawner.SpawnSpawnable()` throws in the SDK**, logs `Hollowed Method:`; the game replaces it.
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:66]
- **Base SDK `CrateSpawner` has no `policyData`**; the game type does. Do not write editor code that
  assumes the field exists. [game: Il2CppSLZ.Marrow.dll]
- **`ColliderBounds` ignores triggers.** A trigger-only pickup gets zero bounds in the crate.
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:110]
- **Layer 15 is a convention, not enforced by `Tracker.ValidateLayer()`.** That method only bumps to 26.
  [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/Tracker.cs:100]
- **Prefab root usually has no collider.** Physics colliders live on child body GOs on layer 10; the root
  carries the Rigidbody and Marrow identity. `[INFERENCE: observed in every sampled bundle]`

## Verification notes

- Read the Warehouse, Pool/data, interaction, grip, entity/body/joint/tracker, impact, destructible, ammo,
  and vehicle types under `ext/MarrowSDKExt/Scripts/SLZ.Marrow/` (full list in the file tree).
- `rg` over base SDK `com.stresslevelzero.marrow.sdk@1.2.0/Scripts` confirmed no `InteractableHost`, `Grip`,
  `Poolee`, `SpawnEvents`, `AssetSpawner`, `Spawnable`, or `SpawnPolicyData`; its `MarrowEntity.cs` is 19
  lines and `MarrowBody.cs` 20 lines (tags only).
- Decompiled with `ilspycmd 11.2.0`: `Il2CppSLZ.Marrow.dll` (`AssetSpawner`, `SpawnPolicyData`, `Spawnable`,
  `Poolee`, `SpawnEvents`, `InteractableHost`, `ImpactProperties`, grips, `RigidbodySettings`,
  `MarrowEntity`, `CrateSpawner`, `CrateSpawnerGrid`) and `Assembly-CSharp.dll` (`AmmoPickup`).
- `jq` over read-only pallet JSON/manifests for `BaBaCorp.BaBasToybox`, `CyberBlue.LowPolyWeaponPack`,
  `Cappycot.M134Minigun`, `CyberBlue.LowPolyMiscs`, `BaBaCorp.AssortedAutomobiles`.
- UnityPy 1.25.4 over read-only `beachball`, `bigsqueakhammer`, `treasurechest`, `lplightammopickup`,
  `ak203` bundles. Script names are stripped, so components were identified by exact serialized field sets;
  the zero-field root MonoBehaviour is inferred to be `Poolee` and marked `[INFERENCE]`.
- Did not run Unity, pack a pallet, or load a mod in BONELAB. No mod file was modified.

## Open questions

- Does a base-SDK-packed `SpawnableCrate` with no Extended/game components spawn at all in 1.744.58126, or
  does the game require a `Poolee`/`MarrowEntity` to consider it a spawnable? Not tested in-game.
- Is `Poolee` added automatically by `Pool.Spawn` at runtime if the prefab lacks it? The Extended validation
  path explicitly does not add it, but the native `Pool` implementation is not visible from IL2CPP stubs.
- What is the exact precedence when both `CrateSpawner.policyData` and `Spawnable.policyData` are set?
- What does `maxSize == 0` mean in practice (unlimited, or no spawns)? No source default or runtime probe.
- Does `ignorePolicy: true` bypass `maxSize` entirely or only policy bookkeeping? Not exercised.
- Are `SpawnPolicyData` assets always bundled when referenced by a `CrateSpawner` prefab, or must they be
  added to Addressables explicitly? Pallet JSON sampled contains no policy objects.
