---
title: Runtime systems — entities, zones, circuits, combat, avatars
applies_to: Marrow SDK 1.2.0 / 1.2.1 (identical in scope), BONELAB 1.744.58126
confidence: high (API surface), medium (runtime dispatch/order)
last_verified: 2026-12-10
---

# Runtime systems used when authoring levels

This page covers the SDK-side components a level author places, their serialized fields, and what the game actually does with them. The single most important fact: **the SDK package ships stripped API skeletons, not working runtime code**. `Zone`, `Circuit`, `Actuator`, and `PlayerMarker` are empty `MonoBehaviour`s in 1.2.0/1.2.1; the real implementations exist only in the game's IL2CPP assemblies. Editor Play mode therefore does *not* run zone triggers, circuits, or impact FX. Pack the pallet and test in BONELAB.

## TL;DR

- `Zone` has **no serialized fields** in the SDK; its only code is `Reset()` forcing layer `EntityTrigger` (29). All trigger processing is game-side. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/Zone.cs:8-18]
- SDK listener interfaces are **empty**. The game's interfaces declare `OnZoneEntityEnter/Exit`, `OnZoneLinkEnter/Exit`, `OnSpawn/OnDespawn`, `ReceiveAttack`. Code compiled against the SDK does not supply the game's interface methods. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/IZoneEntityListenable.cs:5-7] [game: Il2CppSLZ.Marrow.dll, SLZ.Marrow.Zones.IZoneEntityListenable]
- `CrateSpawner`s are intended to auto-fire when the linked Zone they reside in activates; `ZoneEvents`/`ZoneLink` activator tags are `MarrowQuery` filters over `TagList` barcodes. [wiki: Zones.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneItem.cs:12]
- `ZoneLink.zoneLinks` is a directed array. Linking in the editor tools normally writes reciprocal entries; hand-authored prefabs must do it themselves. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLink.cs:16]
- `priority` arbitrates overlapping zones through a per-activator active-zone stack; higher priority wins the active slot. [game: SLZ.Marrow.Zones.ActiveZoneStack`1 / ZoneLinkManager`2] [INFERENCE from names + `CullerData.priority`]
- `Zone`/`ZoneLink`/`ZoneItem`/`ZoneLinkItem` form two event buses (zone-entity and link primary/secondary); `ZoneCuller` drives `MarrowEntity` hibernation/hide/despawn via `InactiveStatus` and a priority cull manager with “orphan” handling. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLinkItem.cs:7-19] [game: SLZ.Marrow.Zones.ZoneCullManager]
- Legacy `SLZ.Marrow.Circuits` is a fixed-update graph: nodes produce `sensorValue`/`inlineValue`, actuators consume a `Circuit` input. All wiring properties (`input`, `Value`) are hollow in the SDK. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ValueCircuit.cs:11-18]
- A newer, separate `SLZ.Marrow.VoidLogic` system exists in its own assemblies; `ZoneTriggerNode` is the bridge from zones to VoidLogic, not part of legacy Circuits. [game: SLZ.Marrow.Zones.ZoneTriggerNode]
- `ImpactProperties` in the SDK only stores a `SurfaceDataCard` reference + decal mode; `SurfaceData` (impact effect/decal spawning) exists only in the game assembly. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19-31] [game: SLZ.Marrow.ImpactProperties]
- Avatars: `Avatar` is a mesh/bone measurement component; `AvatarSoftBody.cs` contains only `Avatar.SoftEllipse`/`SoftBulge` data types, and `AvatarGizmos.cs` only adds `OnDrawGizmosSelected`. Neither is a separate component. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:9-42] [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:8-10]

## 0. SDK skeleton vs game implementation

`Scripts/SLZ.Marrow/**` compiles the *public authoring surface*. Runtime bodies and many public/protected members are absent. Consequences:

| Thing | In SDK 1.2.0/1.2.1 | In BONELAB runtime |
|---|---|---|
| `Zone` | `Reset()` only [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/Zone.cs:11-17] | `Awake`, `OnDisable`, `OnTriggerEnter/Exit`, `ProcessTriggerExit`, `OnTrackerDisable`, `Register/UnregisterZoneEventListener` |
| `ZoneLink` | fields + `Reset` only [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLink.cs:11-24] | `Awake/OnDestroy/OnEnable/OnDisable`, `OnZoneEntityEnter/Exit`, `OnEnter/Exit`, `OnPrimaryEnter/Exit`, `OnSecondaryEnter/Exit`, listener registration |
| `ZoneItem` | fields + `Reset` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneItem.cs:8-25] | `OnEnable/OnDisable`, virtual `OnEnter/Exit`, `OnZoneEntityEnter/Exit` |
| `PlayerMarker` | empty [src: Scripts/SLZ.Marrow/SLZ.Marrow.SceneStreaming/PlayerMarker.cs:12-16] | `_spawnListeners`, `_hasSpawned`, `_playerGameObject`, `RegisterSpawnEventListener`, `OnPlayerSpawned/Despawn`, `TryGetPlayerGameObject` |
| `Circuit`/`Actuator` | empty classes [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/Circuit.cs:6-10] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/Actuator.cs:6-10] | graph update, `sensorValue`, `inlineValue`, `inputs`, `outputs`, `actuators`, external delegates |
| `ImpactProperties` | card ref + `DecalType` [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19-31] | `surfaceData`, `megaPascalModifier`, async setup, `ReceiveAttack` |
| `IAttackReceiver` | empty [src: Scripts/SLZ.Marrow/SLZ.Marrow.Combat/IAttackReceiver.cs:5-7] | `void ReceiveAttack(Attack attack)` |
| `SpawnDecorator` | `_crateSpawner` + `Reset` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnDecorator.cs:7-19] | `public virtual OnSpawn(GameObject)`, `OnDespawn(GameObject)` |

Practical rules:

1. Do not call hollow members from editor scripts or Play mode. They log `Hollowed Method:` and throw `NotImplementedException`. Known in-scope hollowness: `SpawnForce.ApplyForce` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnForce.cs:36-41], `ValueCircuit.Value` setter [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ValueCircuit.cs:11-18], all `input` properties in Circuits, `MarrowSettings.Import/Export/Pack/GeneratePackedAssets` [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:69-85].
2. Do not implement `IZoneEntityListenable` etc. in mod code. The SDK declares them empty, so there are no interface slots to satisfy. Use `ZoneEvents` UltEvents or subscribe to `ZoneEvents`/`ZoneLinkItem` fields instead.
3. You cannot `override` runtime-only virtuals such as `SpawnDecorator.OnSpawn` against the SDK, because the base method is not declared. Compose with `CrateSpawner.onSpawnEvent` or use the built-in decorators. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:33-34]
4. Anything serialized must exist on the SDK type. Runtime-only fields (`SurfaceDataCard._surfaceData`, `ButtonController._pressClips`, `Zone._entityOverlapCounts`) are never serialized by an editor-authored prefab.

### Packed level vs editor

- **Edit mode:** `Reset()` helpers, gizmos, `ImpactProperties.ApplyPhysMatsRecursive`, asset tools. No gameplay.
- **Unity Play mode:** SDK skeleton assemblies. Zones never fire; circuits never tick; `ApplyForce`/`SpawnSpawnable` throw.
- **Packed pallet in BONELAB:** game IL2CPP assemblies; all systems below are live and data deserializes into game types.

Validate zone/circuit content in-game (or via a packed-level test flow), never in Play mode.

## 1. Entities and bodies

### `MarrowEntity` (`SLZ.Marrow.Interaction`)

`[SelectionBase]`, implements `ITaggable`. SDK surface is only tags; runtime is the physics/pose/cull root. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:10-18]

| Member | Type | Notes |
|---|---|---|
| `Tags` | `TagList` | serialized `_tags`; `BoneTagReference` list [src: Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:13-16] |
| `Bodies` / `Joints` / `AnchorBody` | runtime | physics islands; anchor used for hibernation/teleport |
| `_hostEntity` / `_parasites` | runtime | packed-body support |
| `IsInactive/IsCulled/IsHidden/IsDespawned`, `IsHibernating/IsGhosting`, `ScaleRatio` | runtime | state queries |
| `Teleport`, `SetActive`, `Hibernate`, `Ghost`, `EnableColliders/Triggers/Trackers` | methods | movement/physical state |
| `Pack`/`Unpack`, `AddForce/AddTorque`, `RegisterEventHandler(...)` | methods | body welding, forces, cull/hide/pose listeners |

`HibernationSources` is a flags enum used to arbitrate multiple reasons for sleep. Cull/hide/despawn flow through `InactiveStatus` (resolve → apply → complete) and `InactiveObjectManager` queues. [game: SLZ.Marrow.Zones.InactiveStatus]

### `MarrowEntityPose` / `MarrowEntity.Pose.cs`

The file name suggests a nested `Pose`, but the actual type is a top-level serializable class:

`[Serializable] public class MarrowEntityPose { [SerializeField] public SimpleTransform[] bodyPoses; }` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.Pose.cs:8-13]

Runtime counterpart: `MarrowEntity.WritePose(MarrowEntityPose)` / `ReadPose(ref MarrowEntityPose)` (internal), cached in `_defaultPoseCache`/`_teleportTransformCache`. `MarrowEntityPoseData` is a `ScriptableObject` wrapper with one `data` field. [game: SLZ.Marrow.Interaction.MarrowEntity.WritePose/ReadPose]

### `MarrowEntityPoseDecorator`

A `SpawnDecorator` (thus requires `CrateSpawner`) that applies an `EntityPose` data card to the spawned entity. [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowEntityPoseDecorator.cs:9-14]

Fields: `DataCardReference<EntityPose> _marrowEntityPose` and inherited `_crateSpawner`.

Runtime behavior: `OnSpawn(GameObject go)` finds the `MarrowEntity`, loads the `EntityPose`, and applies `PoseData`; `SpawnedEntity` exposes the result. `EntityPose` itself carries `PoseData`, an optional `SpawnableCrateReference Spawnable`, a preview `Mesh`, and `Bounds ColliderBounds`. Prefab decorators are the supported way to spawn pre-posed ragdolls/props.

### `MarrowBody`

`[DisallowMultipleComponent]`, implements `ITaggable`. One `MarrowBody` per `Rigidbody` on an entity. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:11-19]

SDK: `Entity` (read-only), `Tags`. Runtime: `Rigidbody`, `Colliders`, `Trackers`, `Triggers`, `Mass`, `CenterOfMass(InWorld)`, `Bounds`, `Host`, `IsHibernating`, `IsPacked`, `InJoints/OutJoints`, `trackerSettings`, `AddForce/AddTorque`, `Pack/Unpack`, `TryGetRigidbody`, `SetToDefaultConfig`. `CalculateMass` aggregates child colliders; `INT*` methods are internal hooks used by `MarrowEntity`.

### `MarrowLayers`

Exact values in 1.2.0/1.2.1 (identical runtime enum): [src: Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowLayers.cs:3-23]

| Value | Layers |
|---|---|
| 0 / 3 / 6 / 8 / 10 / 12 / 15 / 17 | `Default`, `ObserverTrigger`, `Fixture`, `Player`, `Dynamic`, `EnemyColliders`, `Interactable`, `Deciverse` |
| 18 / 19 | `Socket`, `Plug` |
| 23 / 24 / 25 | `FootballOnly`, `Football`, `NoFootball` |
| 26 / 27 / 28 | `EntityTracker`, `BeingTracker`, `ObserverTracker` (tracker colliders) |
| 29 / 30 | `EntityTrigger` (`Zone` colliders via `Zone.Reset`), `BeingTrigger` |

`ImpactProperties` recursion deliberately skips `ObserverTracker`, `BeingTracker`, `EntityTracker` children. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:64]

### Tags and queries

`TagList` holds `List<BoneTagReference>` plus `InheritTags`; `ITaggable` exposes `TagList Tags`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/TagList.cs:10-34,66-69] `Crate` separately has string `Tags` and `BoneTags` (used by avatar/spawnable crates). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:45-63]

`MarrowQuery` (used by `ZoneItem`, `ZoneLink`, `ZoneAggro`) contains `List<TagQuery> Tags`, `LogicOperator TagCrateOperator` (`And`/`Or`), and `List<GenericCrateReference> Crates`. `TagQuery` is `{ BoneTagReference BoneTag, bool Invert }`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowQuery.cs:14-35] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/TagQuery.cs:10-22] Runtime adds `Cache()`, `Matches(MarrowBody)`, `Matches(MarrowEntity)`, `Matches(ITaggable)`.

## 2. Impact properties and surface data

### `ImpactProperties` (`SLZ.Marrow`)

[src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:18-31]

| Serialized field | Type | Notes |
|---|---|---|
| `_surfaceDataCard` | `DataCardReference<SurfaceDataCard>` | pick a Surface Data Card |
| `decalType` | `DecalType` | `None = -1`, `Collider = 0` |

Runtime-only members: `SurfaceData surfaceData`, `float megaPascalModifier`, `bool _isSetup`, `bool _isSurfaceDataLoaded`, `SurfaceData _cachedSurfaceData`; methods `GetMaterialFromAttack(AttackType)`, `RandomizeLevel(IReadOnlyList<MaterialLevel>)`, `GetPenetrationResistance()`, `GetMegaPascals()`, `ReceiveAttack(Attack)`, `ReceiveAttackAsync`. [game: SLZ.Marrow.ImpactProperties]

Intended flow: attack hits collider → `ReceiveAttack` → wait for `SurfaceData` load → choose `BulletDecal` or `BluntDecal` level for `attackType` → randomize among valid levels → spawn `impactEffectSpawnable`/`bulletDecalSpawnable`. `megaPascalModifier` scales the reported MPa. [INFERENCE from field/method names; bodies are IL2CPP-stripped]

Editor-only behavior is real and useful: `ApplyPhysMatsRecursive(Transform)` assigns `SurfaceDataCard.PhysicsMaterial` when the object has a non-kinematic `Rigidbody`, otherwise `PhysicsMaterialStatic`; it skips trigger colliders and does not descend into children that already have `ImpactProperties`, a `Rigidbody`, or a tracker layer. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:41-70]

Editor statics for the Surface Painter: `surfaceDataBrush`, `surfaceDataBrushTarget`, `showMissingImpactProperties`. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:32-39]

### `SurfaceDataCard` and `SurfaceData`

SDK `SurfaceDataCard` (1.2.0 and 1.2.1 identical): [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:10-22]

| Member | Type | Default |
|---|---|---|
| `PenetrationResistance` / `megaPascal` | `float` / `float` | `0.9` (range .001–1) / `100` |
| `PhysicsMaterial` / `PhysicsMaterialStatic` | `MarrowAssetT<PhysicMaterial>` | dynamic / static material suggestion |

`IsBundledDataCard()` returns `true`; `ImportPackedAssets`/`ExportPackedAssets` only pack the two physics materials. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:24-48]

The game type additionally has `MarrowAssetT<SurfaceData> _surfaceData` and `SurfaceData` property. `SLZ.Data.SurfaceData` itself exists **only in the game assembly** (not in the SDK at all in 1.2.0/1.2.1). Its fields:

`float PenetrationResistance, megaPascal, fireResistance`; `bool isFlammable`; `Color ParicleColorTint` (sic); `PhysicMaterial physicMaterial`; `Spawnable impactEffectSpawnable, bulletDecalSpawnable`; `MaterialLevel[] BulletDecal, BluntDecal`.

`MaterialLevel` = `{ Material material; float size; DecalAtlasData atlasData; bool useVertexColor; }`. [game: SLZ.Data.SurfaceData]

**Consequence:** editor code cannot author or assign impact FX/decals. It can only reference a card that already carries runtime `SurfaceData` (e.g. base-game cards) and set physics materials. Treat custom impact surfaces as runtime/game-project data in 1.2.0/1.2.1. [INFERENCE from the type split]

## 3. Zones

### Component map

| Component | Base / requires | Serialized fields | Runtime hook |
|---|---|---|---|
| `Zone` | `MonoBehaviour` | none | `OnTriggerEnter/Exit`; layer forced to 29 on Reset [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/Zone.cs:8-18] |
| `ZoneItem` | `MonoBehaviour`, `IZoneEntityListenable` | `_zone`, `activatorTags` | registers with `Zone`; virtual `OnEnter/OnExit` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneItem.cs:8-25] |
| `ZoneLink` | requires `Zone` | `_zone`, `activatorTags`, `zoneLinks`, `priority` | primary/secondary dispatch; listener lists [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLink.cs:9-24] |
| `ZoneLinkItem` | `IZoneLink*Listenable` | `_zoneLink`, `_eventTypes` | virtual `OnEnter/Exit`, `OnPrimary*`, `OnSecondary*` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLinkItem.cs:7-29] |
| `ZoneEvents` | `ZoneItem`, requires `Zone` | `onZoneEnter`, `onZoneEnterOneShot`, `onZoneExit` (`UltEvent<MarrowEntity>`) | `OnEnter/OnExit` override [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneEvents.cs:8-22] |
| `ZoneCuller` | requires `ZoneLink` + `Zone` | `_zone`, `_zoneLink` | `OnZoneEntityEnter/Exit`, `OnZoneLinkEnter/Exit`, `ForceCull` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneCuller.cs:7-19] |
| `ZoneChunkLoader` | `ZoneLinkItem` | `SceneChunk[] chunks` | `OnPrimaryEnter` only [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneChunkLoader.cs:7-10] |
| `ZoneAmbience` | `ZoneLinkItem` | `clipMain`, `ambientTrack`, `volume`, fades, `reverbSettings` | `OnPrimaryEnter` only [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneAmbience.cs:13-33] |
| `ZoneMusic` | `ZoneLinkItem` | main/intro clips + tracks, volume, play/stop flags, fades, `onlyTriggerOnce`, `loop` | `OnPrimaryEnter/Exit` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneMusic.cs:12-47] |
| `ZoneAggro` | requires `ZoneLink` + `Zone` | `_zone`, `_zoneLink`, `beingTags`, `playerTag` | `OnZoneEntityEnter/Exit`, `AggroOnPlayer`, `AggroOn` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneAggro.cs:13-36] |
| `ZoneLoadLevel` | `ZoneItem` | `level`, `loadScreenLevelOverride`, `OnLevelSwitch` | `OnEnter` override [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLoadLevel.cs:10-15] |
| `SceneChunk` | `MonoBehaviour` | `sceneLayers` (`MarrowScene[]`), `zoneCullers` (`ZoneCuller[]`), `onChunkLoad`, `onChunkUnload` | `Load/LoadAsync/OnLoad/OnUnload`, `IsChunkLoaded` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SceneChunk.cs:12-29] |

### Listener interfaces (SDK vs game)

SDK declarations are empty shells; the game interfaces carry the methods. Never implement the SDK shells expecting callbacks.

| SDK interface | Game methods |
|---|---|
| `ISpawnListenable` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ISpawnListenable.cs:5-7] | `OnSpawn(GameObject)`, `OnDespawn(GameObject)` |
| `IZoneEntityListenable` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/IZoneEntityListenable.cs:5-7] | `OnZoneEntityEnter(MarrowEntity)`, `OnZoneEntityExit(MarrowEntity)` |
| `IZoneBodyListenable` / `IZoneTrackerListenable` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/IZoneEntityListenable.cs:9-15] | `OnZoneBody*`, `OnZoneTracker*` |
| `IZoneLinkListenable` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/IZoneLinkListenable.cs:5-7] | `OnZoneLinkEnter/Exit(MarrowEntity)` |
| `IZoneLinkPrimaryListenable` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/IZoneLinkListenable.cs:9-11] | `OnZoneLinkPrimaryEnter/Exit(MarrowEntity)` |
| `IZoneLinkSecondaryListenable` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/IZoneLinkListenable.cs:13-15] | `OnZoneLinkSecondaryEnter/Exit(MarrowEntity)` |
| `IZoneLinkable<T>` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/IZoneLinkable.cs:8-11] | `OnEnter/Exit`, `OnPrimaryEnter/Exit`, `OnSecondaryEnter/Exit` |
| `IZonePrioritizable` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/IZoneLinkable.cs:3-6] | `int Priority { get; }` |

Registration is by concrete overload on `Zone`: `RegisterZoneEventListener(IZoneBodyListenable|IZoneEntityListenable|IZoneTrackerListenable)` and matching unregister. [game: SLZ.Marrow.Zones.Zone]

### Trigger lifecycle (runtime)

The game's `Zone` fields expose the algorithm: [game: SLZ.Marrow.Zones.Zone]

- `_entityOverlapCounts : Dictionary<MarrowEntity,int>`, `_bodyOverlapCounts : Dictionary<MarrowBody,int>` — per-entity/body refcounts so multiple colliders do not produce duplicate enter/exit.
- `_trackerOverlap : HashSet<Tracker>`, `_trackerExitBuffer : List<Tracker>` — tracker-level membership and deferred exits.
- `_bodyListeners`, `_entityListeners`, `_trackerListeners` — registration-order lists.
- `_isProcessingEnterEvents`, `_isProcessingExitEvents`, `_isTriggerExitDeferred`, `_deferredTriggerExitTracker` — reentrancy/deferral guards.
- `_onTrackerDisableAction` — a `Action<Collider>` hooked to `Tracker.OnDeactivate`.

Derived order:

1. A collider with a `Tracker` enters the zone trigger; `Tracker` resolves `Entity`, `Body`, `Collider`.
2. Tracker enters `_trackerOverlap`; tracker listeners are notified.
3. First overlap for an entity increments the entity count and dispatches `OnZoneEntityEnter`; likewise per body.
4. Exit decrements counts; only the last overlap dispatches `OnZoneEntityExit`.
5. If an exit happens while enter dispatch is in progress (teleport/destroy), it is buffered via `_isTriggerExitDeferred`/`_trackerExitBuffer` and processed after enter dispatch.
6. `OnDisable`/tracker deactivation force-processes all remaining trackers as exits via `ProcessTriggerExit`.

[INFERENCE from field/method names; native bodies are not recoverable from the interop assembly]

Listener order is `List` order, i.e. `OnEnable` registration order. `ZoneLink` and `ZoneEvents` both register as entity listeners; do not depend on which fires first. Put ordering-sensitive logic in one UltEvent callback, not across components.

`ZoneEvents`: `onZoneEnter` fires on every valid enter; `onZoneEnterOneShot` fires only until `_hasZoneEntered` is set (never reset by exit); `onZoneExit` on exit. `ZoneEventCallback : UltEvent<MarrowEntity>`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneEvents.cs:12-22] [game: SLZ.Marrow.Zones.ZoneEvents._hasZoneEntered]

### ZoneLink primary/secondary model

- `activatorTags` filters which entities count (default resolution: `ZoneItem.Reset` injects `MarrowSettings.RuntimeInstance.PlayerTag`, barcode `SLZ.Marrow.BoneTag.Player`). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneItem.cs:14-24] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:155-158]
- `zoneLinks` is the neighbor array. The runtime `ZoneLinkManager<TActivator,TLink>` keeps per-activator `ActiveZoneStack` and `ActiveZoneState { curPri,nxtPri,curSec,nxtSec,cur,nxt }`. [game: SLZ.Marrow.Zones.ZoneLinkManager`2]
- Primary = activator is inside this link's zone. Secondary = activator is inside a linked neighbor; neighbor stays “hot” so its entities are not culled.
- `priority` (`IZonePrioritizable.Priority`) selects among overlapping active zones. Culler data also stores `priority`. [game: SLZ.Marrow.Zones.CullerData]
- On exit, the cull manager can “orphan” an entity to the last culler until another culler claims it; this is what prevents popping when crossing zone seams. [game: ZoneCullManager.Orphan/UnOrphan]

`ZoneLink` also exposes `OnEnter/OnExit` and `OnPrimary*/OnSecondary*` runtime virtuals, and registers `IZoneLinkListenable`, `IZoneLinkPrimaryListenable`, `IZoneLinkSecondaryListenable` in separate lists. [game: SLZ.Marrow.Zones.ZoneLink]

**Contradiction:** the wiki says linked zones default their activator to the Player, but `ZoneLink.Reset` only caches `_zone`; it does not add a Player tag. `ZoneItem.Reset` *does* add it, and the Zone creation overlay may add tags separately. Hand-adding a `ZoneLink` yields an empty query; verify matching semantics in-game. [wiki: ZoneLinks.md] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLink.cs:21-24] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneItem.cs:14-24]

### ZoneLinkItem event routing

`ZoneLinkItem` registers for link, primary, and secondary events, gated by `_eventTypes` (`Primary=1`, `Secondary=2`, default both) and cached `_hasPrimary/_hasSecondary`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLinkItem.cs:9-19] Subclasses only override the events they need:

- `ZoneMusic`: `OnPrimaryEnter`, `OnPrimaryExit` — reacts only when the player is directly in its own zone. [game: SLZ.Marrow.Zones.ZoneMusic]
- `ZoneAmbience`: `OnPrimaryEnter` only — ambience persists until another ambience starts.
- `ZoneChunkLoader`: `OnPrimaryEnter` only — loads chunks; no unload on exit.
- `ZoneCuller`: both entity and link events, because neighbor activation must keep entities alive.
- `ZoneCircuit` (game-only): maps primary enter/exit into a sensor value. [game: SLZ.Marrow.Circuits.ZoneCircuit]

### Culling and scene chunks

`SceneChunk` represents an additive scene group; `zoneCullers` lists cullers that must be hidden/frozen when it unloads. Runtime API: `Load()`, `LoadAsync()`, `OnLoad()`, `OnUnload()`, `IsChunkLoaded`, `RegisterEventHandler(IChunkLoadable)`. `IChunkLoadable` has `OnChunkLoad`/`OnChunkUnload`. [game: SLZ.Marrow.Zones.SceneChunk] [game: SLZ.Marrow.SceneStreaming.IChunkLoadable]

Flow: player enters a zone → `ZoneChunkLoader.OnPrimaryEnter` calls `Load()` on each listed `SceneChunk` → `SceneChunk` loads `sceneLayers` and fires `onChunkLoad`; cullers in `zoneCullers` define what gets frozen/hidden when the chunk streams out. [wiki: SceneChunks.md] [wiki: ZoneChunkLoader.md]

`ZoneCuller` runtime: `RegisterCuller()`, `ForceCull(bool)`, `_zoneId`, `_hasZoneId`, `_isCullForced`, `_activatorState : Dictionary<MarrowEntity,bool>`; per-entity hidden state is resolved through `ProcessesHiddenState(entity, wasActive)`. [game: SLZ.Marrow.Zones.ZoneCuller]

Caveats from the wiki that match the code shape: spawners in streamed-out additive scenes despawn their entities; spawners in the persistent root scene only freeze them. [wiki: SceneChunks.md]

### Zone audio, aggro, level load

`ZoneMusic`: `Play()`, `Stop()`, `PlayMusic(float fadeTime)`, `StopMusic(float fadeTime)`; `PlayMainAsync(double timecode)` / `PlayIntroMainAsync(double timecode)` load `MonoDisc` clips asynchronously; `_hasPlayedOnce` enforces `onlyTriggerOnce`. `clipMain`/`clipIntro` are direct `AudioClip` fallbacks alongside `track`/`introTrack` (`DataCardReference<MonoDisc>`). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneMusic.cs:17-45] [game: SLZ.Marrow.Zones.ZoneMusic]

`ZoneAmbience`: `GetAllValues()`, `GetParamVal(string,float)`, `SetAllValues()` manipulate mixer/reverb parameters; `reverbSettings` is `AudioReverbData`; `PlayMainAsync` loads the `MonoDisc`. [game: SLZ.Marrow.Zones.ZoneAmbience]

`ZoneAggro`: on player enter, `AggroOnPlayer()` resolves the player's `TriggerRefProxy`/`MarrowEntity` and calls `AggroOn(trp, isSecondary)`, adding matching entities to `_entities`. `beingTags` selects NPCs; `playerTag` identifies the player. [game: SLZ.Marrow.Zones.ZoneAggro]

`ZoneLoadLevel`: `OnEnter` calls the scene streamer with `level` and optional `loadScreenLevelOverride`; `OnLevelSwitch` is a public `UnityAction` field that other scripts can assign. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLoadLevel.cs:12-14] [game: SLZ.Marrow.Zones.ZoneLoadLevel.OnEnter]

## 4. Circuits

Legacy circuits are a fixed-update dataflow graph. Every node is a `Circuit`; every sink is an `Actuator`. Wiring is serialized (`_input`, `_inputs`) and resolved at `Awake/Start` by `SetupInputs`/`LinkInputs`; `UpdateCircuit`/`RecursiveUpdate` evaluate upstream nodes once per fixed timestep using `updateFixedTime` graph bookkeeping. [game: SLZ.Marrow.Circuits.Circuit]

| Node | Serialized input | Calculation |
|---|---|---|
| `ValueCircuit` | `_value` (float, default 1) | constant; implements `Initialize`, `ReadSensor`, `InlineCalculate` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ValueCircuit.cs:6-19] |
| `AddCircuit` | `Circuit[] _input` | sum of inputs [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/AddCircuit.cs:6-24] |
| `MultiplyCircuit` | `Circuit[] _input` | product of inputs [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/MultiplyCircuit.cs:6-24] |
| `RemapCircuit` | `_input`, `AnimationCurve _remapCurve` | curve-evaluate input (default linear 0→1) [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/RemapCircuit.cs:6-27] |
| `FlipflopCircuit` | `_setInput`, `_resetInput`, `setThreshold=1`, `resetThreshold=1` | latch: set → 1, reset → 0 [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/FlipflopCircuit.cs:6-48] |
| `XorCircuit` | `Circuit[] _input` | 1 when an odd number of inputs are active [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/XorCircuit.cs:6-24] |

| Actuator | Serialized input | Effect |
|---|---|---|
| `EventActuator` | `_input`, `lowThreshold=.05`, `highThreshold=.95` | UltEvents `InputUpdated`, `InputRose`, `InputHeld`, `InputFell`, `InputRoseOneShot` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/EventActuator.cs:9-28] |
| `MaterialSwitchActuator` | `_input`, `_renderers`, `_materialIndex`, `_offMat`, `_onMat`, low/high thresholds | swaps renderer materials at thresholds [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/MaterialSwitchActuator.cs:10-30] |
| `ExternalActuator` | `_input` + `ActuateDelegate actuate` | delegates actuation to another component [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ExternalActuator.cs:5-24] |
| `ActuatorSocket` (game-only) | `_input`, `Servo`, `Rigidbody` | drives a servo joint [game: SLZ.Marrow.Circuits.ActuatorSocket] |

Sources / sockets:

- `CircuitSocket : Circuit` is an empty SDK class; the **game** class adds `_input`, `Servo _servo`, `Rigidbody _rb`, `FixedUpdate`, and `InlineCalculate`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/CircuitSocket.cs:5-8] [game: SLZ.Marrow.Circuits.CircuitSocket]
- `ButtonController : CircuitSocket` declares `ButtonMode { ClickUp, ClickDown, Toggle, ContinuousDown, ContinuousFloat }`; the **game** class adds constants `downThreshold=0.9`, `upThreshold=0.1`, `ReadSensor`, and `_pressClips`/`_depressClips` audio. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ButtonController.cs:6-18] [game: SLZ.Marrow.Circuits.ButtonController]
- `ExternalCircuit` exposes `InitializeDelegate initialize`, `ReadSensorDelegate readSensor(double,float)`, `InlineCalculateDelegate inlineCalculate(float)`; assign these to inject custom values. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ExternalCircuit.cs:5-26]
- `ZoneCircuit` (game-only) feeds primary enter/exit into a circuit. [game: SLZ.Marrow.Circuits.ZoneCircuit]

Wiring model:

- A `Circuit` publishes to `outputs`; `TransferOutputs()`/`TransferActuators()` propagate links. A downstream node's `_inputs` must point at upstream `Circuit`s.
- `SetInputs(...)` overloads (0–3, array) exist at runtime and are the supported programmatic wiring path; the public `input` properties are hollow in the SDK and **throw**. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ExternalActuator.cs:9-22] [game: SLZ.Marrow.Circuits.Circuit.SetInputs]
- Decorators (`ActuatorSocketDecorator`, `ButtonDecorator`, `SwitchDecorator`) are `ISpawnListenable` components that sit on a `CrateSpawner` and copy their external wiring to the spawned instance's `ActuatorSocket`/`ButtonController` in `OnSpawn`, unlink in `OnDespawn`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ActuatorSocketDecorator.cs:7-16] [game: SLZ.Marrow.Circuits.ActuatorSocketDecorator.OnSpawn]

### Circuit snippet — custom value source

`ExternalCircuit` fields are real in the SDK; the engine that calls them is game-only. Label this runtime-only.

```csharp
using SLZ.Marrow.Circuits; using UnityEngine;
// Runtime-only: the game's Circuit graph invokes these delegates.
public sealed class SawtoothSource : ExternalCircuit
{
    private void Awake() { readSensor = Read; inlineCalculate = v => v; }
    private float Read(double t, float last) => Mathf.Repeat((float)t, 1f);
}
```

Assign in the inspector (`input`) or via runtime `SetInputs`; do **not** call `input = ...` from SDK-compiled code.

## 5. Combat

`IAttackReceiver` is the only combat contract in the SDK. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Combat/IAttackReceiver.cs:5-7]

SDK: `public interface IAttackReceiver : IEventSystemHandler { }`. Game: same interface plus `void ReceiveAttack(Attack attack)`.

`Attack` is a runtime struct (not in the SDK): `float damage; Vector3 normal, origin, direction; bool backFacing; int OrderInPool; Collider collider; AttackType attackType; TriggerRefProxy proxy;`. [game: SLZ.Marrow.Combat.Attack]

`ImpactProperties.ReceiveAttack` is the canonical receiver for level surfaces. Any custom receiver must expose the game-side `ReceiveAttack(Attack)` signature; implementing the empty SDK interface alone does nothing. [game: SLZ.Marrow.ImpactProperties.ReceiveAttack]

## 6. Avatars

### `SLZ.VRMK.Avatar`

Authoring fields (SDK 1.2.0/1.2.1): [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:17-31,545-557,686-702]

| Group | Members |
|---|---|
| Core / meshes | `Animator animator`; `bool requiredBonesOrRefsMissing`; `Transform eyeCenterOverride`; `float eyeOffset` (0–.16, default .02); `SkinnedMeshRenderer[] bodyMeshes/headMeshes/hairMeshes` |
| Bones | `wristLf/Rt`, `neck2`, `scapulaLf/Rt`, `carpalLf/Rt`, 6 twist bones (`twistUpperArm*`, `twistForearm*`, `twistUpperThigh*`) |
| Soft body / audio | `SoftEllipse` for thigh/knee/calf/ankle/upperarm/elbow/forearm/wrist; `SoftBulge` for breast/upperBack/abdomen/lowerBack/groin/butt; 10 `AudioVarianceData` fields; `surfaceDataCard` |

`Reset()` wires `animator`, `wristLf/Rt` from `HumanBodyBones.LeftHand/RightHand`, and auto-fills `bodyMeshes` from child `SkinnedMeshRenderer`s (excluding names containing “head”). [src: Scripts/SLZ.Marrow/SLZ.VRMK/Avatar.cs:835-860]

Runtime adds the measurement API: `height`, `eyeHeight`, `skullHeight`, `chestHeight`, `pelvisHeight`, arm/leg segment lengths, `heightPercent`, `eyeHeightPercent`, spine offsets, `massTotal/massChest/massPelvis/massHead/massArm/massLeg`, `strengthUpper/Lower/Grip`, `intelligence`, `agility`, `speed`, `vitality`, `PreComputed`, `hasUpperChest`. [game: Il2CppSLZ.VRMK.Avatar] These are computed from bone positions, not serialized. `MarrowEntity.ScaleRatio` scales the rig entity. [game: SLZ.Marrow.Interaction.MarrowEntity.ScaleRatio]

Eye height basics: if eye bones exist, `LeftEye/RightEye` are used; otherwise `eyeCenterOverride` supplies the center, and `eyeOffset` pushes the camera point forward (scaled by eye height). The editor gizmo draws a green eye dot and red error dots when `animator`, eyes/override, `requiredBonesOrRefsMissing`, or wrists are missing. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:10-56]

`AvatarSoftBody.cs` is **not** a component. It is a partial `Avatar` file declaring `SoftEllipse` (`XRadius/XBias/ZRadius/ZBias`, 0.01–0.1) and `SoftBulge` (apex/round/swell/rigidity + `primaryRt`/`secondaryLf`, `ComputeBulge`). [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarSoftBody.cs:9-42,42-78]

`AvatarGizmos.cs` only implements `OnDrawGizmosSelected`. [src: Scripts/SLZ.Marrow/SLZ.VRMK/AvatarGizmos.cs:8-10]

### Bone tags

`BoneTag : DataCard` is a barcode-identified tag; `BoneTagReference : DataCardReference<BoneTag>`. [game: SLZ.Marrow.Warehouse.BoneTag] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCardReference.cs:90-100] `TagList` stores `BoneTagReference`s; `MarrowQuery` matches a taggable against its cached barcode set. Runtime provides the built-ins `SLZ.Marrow.BoneTag.Player` and `SLZ.Marrow.BoneTag.Being`. [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:155-158]

### `AvatarCrate` linkage

- `AvatarCrate : SpawnableCrate` (no extra fields). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AvatarCrate.cs:7-9]
- The avatar prefab is the crate's `MainGameObject` (`GameObjectCrate.MainGameObject`). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:19-40]
- `RigManager` holds `AvatarCrateReference _avatarCrate`, `Avatar _avatar`, `_avatarOnDeck`, `_avatarCache`, and exposes `AvatarCrate`, `avatar`, `avatarID`, `HasInitialAvatar`; swap with `UniTask<bool> SwapAvatarCrate(Barcode barcode, bool cache=false, Action<bool> callback=null)` or `void SwapAvatar(Avatar)`. [game: SLZ.Marrow.RigManager]
- Player rig bone tags come from the avatar crate's `BoneTags`/`Tags` (`Crate.BoneTags`) applied to the rig's `MarrowEntity`. [INFERENCE from `Crate.BoneTags` + `MarrowQuery`]

## 7. Scene streaming, settings, utilities

### `PlayerMarker`

Empty in the SDK, but add it to the persistent scene; the game spawns the player at the transform's **position** (rotation ignored per wiki). [src: Scripts/SLZ.Marrow/SLZ.Marrow.SceneStreaming/PlayerMarker.cs:12-16] [wiki: PlayerMarker.md]

Runtime: `_spawnListeners : List<ISpawnListenable>`, `_hasSpawned`, `_playerGameObject`; `RegisterSpawnEventListener`, `UnregisterSpawnEventListener`, `OnPlayerSpawned(GameObject)`, `OnPlayerDespawn(GameObject)`, `TryGetPlayerGameObject(out GameObject)`. [game: SLZ.Marrow.SceneStreaming.PlayerMarker]

### `MarrowSettings`

`ScriptableObject` game settings. [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:23-45]

| Member | Type |
|---|---|
| `GameTitle` | `string` |
| `GamePallets`, `StandalonePallets` | `List<PalletReference>` |
| `PlayerTag`, `BeingTag` | `DataCardReference<BoneTag>` |
| `RuntimeInstance` | static `MarrowSettings` |

`RuntimeInstance` lazily creates the asset at `MarrowSDK.GetMarrowAssetsPath("Settings", "MarrowSettings.asset")` only in the editor and only when not playing; otherwise it returns the static `_runtimeInstance` that the game assigns. In a player build without the game bootstrap it is `null`. [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:47-64,122-158]

Hollow in SDK: `ImportPackedAssets`, `ExportPackedAssets`, `Pack`, `GeneratePackedAssets` (all throw). `Unpack` is real and reads `gameTitle`, `gamePallets`, `standalonePallets`. [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSettings.cs:69-120]

### `ObjectStore+Marrow`

`ObjectStoreMarrowExtensions.WithMarrowDefaults(builder)` registers serialization type renames (`crate#0`, `crate-gameobject#0`, `crate-spawnable#0`, `crate-avatar#0`, …) so packed JSON round-trips against game types. Used by packing, not by level runtime. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ObjectStore+Marrow.cs:9-11]

### `QueueEditorUpdateLoop`

Editor-only static helper (`#if UNITY_EDITOR`). `StartEditorUpdateLoop()`/`StopEditorUpdateLoop()` refcount a background UniTask loop that calls `EditorApplication.QueuePlayerLoopUpdate()` once per frame, keeping async editor operations (Addressables, UniTask awaits) progressing while the editor is otherwise idle. It does not exist in builds. [src: Scripts/SLZ.Marrow/QueueEditorUpdateLoop.cs:1-52]

### `SpawnForce` (adjacent, commonly used with zones)

Requires `CrateSpawner`. Fields: `applyForceOnSpawn`, `spawnVelocity`, `spawnAngularVelocity`, `min/maxSpawnAngularVelocity`, `additionalDelay`, `drawVelocity`. `ApplyForce()` is **hollow in the SDK** and throws; the game replaces it. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnForce.cs:14-41]

## 8. Zone event snippet

```csharp
using SLZ.Marrow.Interaction; using SLZ.Marrow.Zones; using UnityEngine;

// Compiles against SDK 1.2.0/1.2.1. Fires only in-game (Zone is a stub in editor Play).
[RequireComponent(typeof(ZoneEvents))]
public sealed class PlayerZoneLogger : MonoBehaviour
{
    [SerializeField] private ZoneEvents _events;
    private void OnEnable()  { _events.onZoneEnter.DynamicCalls += OnEnter; _events.onZoneExit.DynamicCalls += OnExit; }
    private void OnDisable() { _events.onZoneEnter.DynamicCalls -= OnEnter; _events.onZoneExit.DynamicCalls -= OnExit; }
    private void OnEnter(MarrowEntity e) => Debug.Log($"entered: {e.name}"); // tags already filtered
    private void OnExit(MarrowEntity e) { }
}
```

`DynamicCalls` is the non-serialized delegate on `UltEvent<T>`; use `PersistentCalls` only when the call must be saved in the prefab. [src: Scripts/UltEvents/UltEvents/UltEvent1.cs:40-79]

## 9. Impact properties snippet

```csharp
using SLZ.Marrow; using SLZ.Marrow.Warehouse; using UnityEngine;

public static class ImpactSetup
{
    public static void Apply(GameObject go, string surfaceDataCardBarcode)
    {
        var ip = go.GetComponent<ImpactProperties>();
        if (ip == null) ip = go.AddComponent<ImpactProperties>();
        ip.SurfaceDataCard = new DataCardReference<SurfaceDataCard>(surfaceDataCardBarcode);
        ip.decalType = ImpactProperties.DecalType.Collider;
        // Physics materials are applied only by the editor helper; assign collider.sharedMaterial yourself in builds.
    }
}
```

`DataCardReference<T>` accepts a barcode string and resolves through `AssetWarehouse`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCardReference.cs:53-63]

## Gotchas

- **Play mode is not a runtime test.** `Zone`, `ZoneEvents`, `Circuit`, `Actuator`, `PlayerMarker` have no behavior in the SDK assemblies. Test packed levels in BONELAB.
- **Empty interfaces.** Implementing `IZoneEntityListenable`, `ISpawnListenable`, `IAttackReceiver`, etc. against the SDK produces no callbacks. Use concrete components/UltEvents or game-side signatures.
- **Hollow properties throw.** `ValueCircuit.Value` setter, every circuit `input` setter/getter, `SpawnForce.ApplyForce`, `MarrowSettings` pack methods. Configure in the inspector instead.
- **`MarrowQuery` empty semantics are unverified.** Wiki says Zone Events default to no permissions (match anything?) while `ZoneItem.Reset` injects the Player tag. Verify on a test level before relying on empty queries.
- **`SurfaceDataCard.SurfaceData` is absent from the SDK.** You cannot create impact FX/decals in an SDK-only project; reference base-game cards.
- **`ZoneLink.zoneLinks` is one-way data.** Editor tools usually mirror links; code-authored links must add both sides. Listener order = `OnEnable` registration order, so do not split an atomic reaction across `ZoneLink` and `ZoneEvents`.
- **`ZoneChunkLoader` never unloads on exit.** Only `OnPrimaryEnter` exists; unloading is handled by the streaming/cull system. `SceneChunk` cullers must be listed in `zoneCullers` or they will not hide geometry.
- **`Zone` colliders must actually be triggers.** `Reset` only sets layer 29; it does not add/configure a `Collider`.
- **Editor-only helpers** (`ImpactProperties.ApplyPhysMatsRecursive`, `AvatarGizmos`, `QueueEditorUpdateLoop`, `SpawnForce` gizmos) do nothing in a build.

## Verification notes

- Read every file in `Scripts/SLZ.Marrow/SLZ.Marrow.Interaction`, `SLZ.Marrow.Zones`, `SLZ.Marrow.Circuits`, `SLZ.Marrow.Combat`, `SLZ.VRMK`, `SLZ.Marrow.SceneStreaming`, plus `MarrowEntityPoseDecorator.cs`, `ImpactProperties.cs`, `MarrowSettings.cs`, `ObjectStore+Marrow.cs`, `QueueEditorUpdateLoop.cs`, `SurfaceDataCard.cs`, `AvatarCrate.cs`, `SpawnDecorator.cs` — confirmed exact SDK fields, attributes, and hollow bodies cited above.
- `diff -rq` of 1.2.0 vs 1.2.1 for all six folders returned no `.cs` differences (only a `.meta` rename), so this page applies to both.
- `ilspycmd -l c` / `-t` on `Il2CppSLZ.Marrow.dll` (interop) and the Cpp2IL-reconstructed `…/Cpp2IL/cpp2il_out/SLZ.Marrow.dll` confirmed runtime-only members: `Zone.OnTriggerEnter`, overlap/deferral fields, `ZoneLinkManager`, `ActiveZoneStack`, `ZoneCullManager`, `SceneChunk.LoadAsync`, `Circuit`/`Actuator` graph methods, `ImpactProperties.ReceiveAttack`, `Avatar.height/eyeHeight`, `RigManager.SwapAvatarCrate`, `PlayerMarker`.
- `ilspycmd -t SLZ.Data.SurfaceData` succeeded against the game `SLZ.Marrow.dll` and failed against `ScriptAssemblies/SLZ.Marrow.dll` (“Could not find a type”), proving `SurfaceData` is game-only. Same for `Attack` and `ZoneCircuit`. Decompiled `ScriptAssemblies` `ValueCircuit`/`SurfaceDataCard` confirmed the hollow setter and missing `SurfaceData`.
- Checked wiki pages `Zones.md`, `ZoneLinks.md`, `ZoneEvents.md`, `ZoneLinkItems.md`, `ZoneCuller.md`, `ZoneChunkLoader.md`, `SceneChunks.md`, `PlayerMarker.md`, `ImpactProperties.md`, `SurfaceDataCards.md`, `Avatars.md`, `BoneTags.md`; contradictions are flagged inline.

## Open questions

- `MarrowQuery.Matches` for an empty tag list (match-all vs match-none) is not recoverable from signatures; wiki and `Reset` defaults disagree.
- `ZoneLink` priority order (ascending/descending) is unverified; test two overlapping zones. Behavior of mods implementing the empty SDK interfaces (type-load failure vs silent no-callback) is also unverified — assume no-callback.
