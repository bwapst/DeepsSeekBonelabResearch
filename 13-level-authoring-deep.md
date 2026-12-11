---
title: Level authoring deep dive — skeleton, zones, circuits, fixtures, impact, scene chunks
applies_to: Marrow SDK 1.2.0 / 1.2.1 (source deltas noted), Backlot 1.2.0, BONELAB 1.744.58126
confidence: high (serialized fields and editor labels), medium (runtime dispatch inferred from IL2CPP field/method names), low (native query/button semantics)
last_verified: 2026-12-10
---

# Level authoring deep dive

Companion to `03-runtime-systems.md` (runtime class map) and `04-editor-build-backlot.md` (build/pack flow). This page is the authoring reference: exact serialized fields, editor labels, wiring order, recipes, and symptom→cause tables. Paths are relative to the SDK package root unless marked `[local:]` or `[game:]`.

## TL;DR

- A level is a `LevelCrate` whose `MainScene` is the root scene; `MultiScene` unlocks `PersistentScenes`, `ChunkScenes`, `EditorScenes`. Only `MainScene` + `PersistentScenes` are always loaded; `ChunkScenes` must be listed or they are not built. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:19-60]
- The default level template already contains `Zone A` (Zone + ZoneLink + ZoneCuller + ZoneAmbience + ZoneAggro), `Player Marker`, Directional Light, Light Probe Group, baked Reflection Probe, URP `BakedVolumetricArea`, a post-process Volume, and a ground with `ImpactProperties`. [local: C:/Users/<USER>/Bonerlabs/Library/PackageCache/com.stresslevelzero.marrow.sdk@1.2.0/Editor/Assets/Scene Template/Marrow Template Scene.unity:143]
- `Zone` has no serialized fields. It needs a trigger collider on the same GameObject; `Reset()` forces layer `EntityTrigger` (29). Detection is done by the game's `Zone.OnTriggerEnter/Exit` over `Tracker` colliders. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/Zone.cs:8-18] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowLayers.cs:21]
- `ZoneLink` owns activation permissions (`activatorTags`) and the neighbor array (`zoneLinks`); the game keeps a per-activator active-zone stack and notifies linked neighbors with **Secondary** events when the occupied zone gets **Primary** events. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLink.cs:9-24] [game: Il2CppSLZ.Marrow.dll, ZoneLinkManager`2]
- `ZoneItem` (ZoneEvents, ZoneLoadLevel) and `ZoneLinkItem` (ZoneMusic, ZoneAmbience, ZoneChunkLoader) are two different event buses. Putting a `ZoneMusic` on a `ZoneEvents` object does nothing. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneItem.cs:8-25] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLinkItem.cs:7-28]
- An empty `activatorTags` is not obviously "match nothing": the game's `MarrowQuery.Matches` body is native/unreadable. Zone creation tools inject `SLZ.Marrow.BoneTag.Player`; the Zone Event menu deliberately clears tags. Add the Player tag if an event never fires. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor.Zones/ZoneEventsEditor.cs:60-63]
- Circuits are a fixed-update dataflow graph. Fixtures output roughly 0..1; `Add`/`Multiply`/`Value` can exceed 1, so retune actuator thresholds (`lowThreshold=0.05`, `highThreshold=0.95` by default). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/EventActuator.cs:10-17] [wiki: Fixtures.md]
- A fixture is a `Fixture` DataCard: interactive `FixtureSpawnable` + cosmetic `StaticFixturePrefab` + `Decorators` applied to the generated `CrateSpawner`. Drag-drop creates the spawner + decorator + static base and snaps to a child named `spawnpoint`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Fixture.cs:21-31] [src: Scripts/SLZ.Marrow.Editor/SLZ.Utilities/FixtureDragHandler.cs:543-570]
- `ImpactProperties` only stores a `SurfaceDataCard` reference and a decal mode in the SDK. Editor-time physics-material application is real; impact FX/decal spawning is game-only (`SurfaceData`, spawnable decals). [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19-31] [game: Il2CppSLZ.Marrow.dll, SLZ.Data.SurfaceData]
- **Editor Play mode does not run any of this.** SDK `Zone`, `ZoneLink`, `ZoneItem`, `Circuit`, `Actuator`, and `PlayerMarker` are data-only skeletons; `SpawnSpawnable` and `ApplyForce` throw `NotImplementedException`. Pack and test in BONELAB. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:61-66] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnForce.cs:36-41]

## 0. SDK skeleton vs game runtime

| Layer | What you can trust | What you cannot |
|---|---|---|
| SDK 1.2.0/1.2.1 source | `[SerializeField]` names/types/defaults, `Reset()` defaults, editor tools, packing keys | event dispatch, trigger counts, scene streaming, circuit evaluation |
| Unity editor (not Play) | inspectors, gizmos, zone-link overlay, Surface Painter, level scene setups | gameplay; circuits and zones never tick |
| Unity Play mode | nothing gameplay-relevant | `Zone.OnTriggerEnter` does not exist in the SDK class; `CrateSpawner.SpawnSpawnable()` throws |
| BONELAB 1.744 runtime | all detection/spawn/stream/audio/impact behavior | native method bodies are stripped from IL2CPP interop; behavior below is inferred where noted |

Consequence: every "verify" step in this doc means **pack the pallet, load the level in BONELAB**, not press Play. Runtime class/field evidence is in `03-runtime-systems.md`; this page cites game fields only where they change authoring decisions.

## 1. Level skeleton

### 1.1 `LevelCrate` serialized data

| Code field | Inspector label | Type | Default | Meaning |
|---|---|---|---|---|
| `_mainAsset` / `MainScene` | `Scene` — or `Root Persistent Scene` when Multi Scene is on | `MarrowScene` | empty | root scene; always loaded; becomes the active editor scene |
| `_additionalAssetReferences` | `Additional Scenes [DEPRECATED]` | `List<MarrowScene>` | empty | legacy multi-scene list; do not use for new levels |
| `_multiScene` | `Multi Scene` | `bool` | `false` | enables scene-chunk streaming and reveals the lists below |
| `_persistentScenes` | `Additional Persistent Scenes` | `List<MarrowScene>` | empty | always loaded alongside root until level change |
| `_chunkScenes` | `Chunk Scenes` | `List<MarrowScene>` | empty | dynamically loaded chunk scenes; **must be listed or excluded from build** |
| `_editorScenes` | `Editor Scenes` | `List<MarrowScene>` | empty | editor-only design scenes; not built, not loaded in game |

Sources: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:19-60]; label logic [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/LevelCrateEditor.cs:25-66]. `Pack` writes `multiscene` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:173-186].

Opening a multi-scene level crate restores main + persistent + chunk + editor scenes; main is active. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:96-120] Non-multi levels open only the main scene.

`Validate Scene Guid` (context menu) repairs one specific broken GUID (`99c9720ab356a0642a771bea13969a05`) by rewriting the scene `.meta`. It does **not** validate missing/empty scene references. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:63-87]

### 1.2 Create flow and default template

`Create Level Crate` (pallet inspector) creates `Assets/_MarrowAssets/Levels/<SanitizedTitle>.unity` from `Editor/Assets/Scene Template/Default Marrow SceneTemplate.scenetemplate`, then creates the `LevelCrate` in the pallet and adds it to `Pallet.Crates`. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CreateLevelCrateEditorWindow.cs:93-110] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:236-254]

The template's **default** scene contents (`Marrow Template Scene.unity`):

| Object | Components / values | Purpose |
|---|---|---|
| `ZONES` | empty parent | organization |
| `Zone A` | `BoxCollider` trigger `10 × 4.932 × 10`, center `(0,-1.216,0)`, local pos `(0,3.75,0)`, layer 29; `Zone`; `ZoneLink` with one `TagQuery` = `SLZ.Marrow.BoneTag.Player`; `ZoneCuller`; `ZoneAmbience` (`_eventTypes=Primary`, volume `.1`, fades `3/3`, reverb `SLZ_Outside`, empty track); `ZoneAggro` (`Being` + `Player` tags) | working default zone, audio, culling, aggro |
| `Player Marker` | `PlayerMarker`, layer 2, position `(0,0,0)` | spawn point; position only |
| `Lighting` | parent | organization |
| `Directional Light` | Directional, color `(1,.957,.839)`, intensity `1`, soft shadows, lightmapping Baked, URP `UniversalAdditionalLightData` | sun |
| `Light Probe Group` | baked probe positions | GI probes |
| `Reflection Probe` | Baked, resolution `128`, box `11×11×11`, offset `y=2.5`, blend `1`, HDR on, box projection off, culling mask all | baked reflections |
| `Volumetric` | URP `BakedVolumetricArea`: `TexelDensity=5`, `BoxScale=(10,5,10)`, pos `(0,2.5,0)` | baked volumetric fog |
| `Ground` | cube scaled `(10,1,10)` at `y=-0.5`, `BoxCollider`, `MeshRenderer`, `ImpactProperties` with empty card, `decalType=Collider`, `megaPascalModifier=1` | test floor |
| `PostProcessing` | global `Volume`, profile `Marrow Template PostProcessing Profile` | color grading |

Sources: scene YAML [local: .../Marrow Template Scene.unity:143,156,164-278,289-326,354-380,407,442,835,954,1038-1055,1067,1143].

Lighting settings asset (`Marrow Template Light Settings.lighting`): baked lightmaps on, realtime GI off, realtime environment lighting on, lightmap max size `2048`, bake resolution `16`, padding `2`, AO on, PVR sample count `512`, lightmap parameters `Marrow LightmapParameters`. [local: .../Marrow Template Light Settings.lighting:12-45]

The template uses a URP volumetric component and URP light data; the local BONELAB project selects custom SRP assets per quality level. [local: C:/Users/<USER>/Bonerlabs/ProjectSettings/QualitySettings.asset:47] Do not assume Built-in RP when adding lighting/volumetric objects to an SDK level; "Built-in" is only the project template, while the SDK installs SLZ's URP fork (see `01-ecosystem-and-setup.md` §3).

`Stress Level Zero/LevelTools/Level Utilities (EXPERIMENTAL)` can generate Reflection Probes, Light Probe Groups and Volumetric Areas from Zone bounds, selected geometry, or selected geo dimensions. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/LevelUtilitiesEditorWin.cs:29-225]

### 1.3 Player marker and reverb data

`PlayerMarker` has no serialized fields. Only the transform position is used; rotation/scale are ignored. The editor gizmo says `Default: Mortal / Level Reloads on Death`. Add via `GameObject/MarrowSDK/Player Marker`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.SceneStreaming/PlayerMarker.cs:12-17] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor.Zones/PlayerMarkerEditor.cs:37-62]

`ZoneAmbience.reverbSettings` is an `AudioReverbData` ScriptableObject (`StressLevelZero/Audio Reverb Data`). It is an array of 14 Unity reverb parameters with ranges: `DryLevel`, `Room`, `RoomHF`, `DecayTime`, `DecayHFRatio`, `Reflections`, `ReflectDelay`, `Reverb`, `ReverbDelay`, `Diffusion`, `Density`, `HFReference`, `RoomLF`, `LFReference`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Data/AudioReverbData.cs:8-42]

SDK presets live in `Runtime/Assets/ReverbData/`: `SLZ_Cave_Corridor`, `SLZ_Cave_Large_IntroEnding`, `SLZ_Cave_Large_Room`, `SLZ_Cave_Medium_Room`, `SLZ_Cave_Small_Room`, `SLZ_Concete_Tiny_Space` (sic), `SLZ_Concrete_Corridor`, `SLZ_Concrete_Huge_Room`, `SLZ_Concrete_Medium_Room`, `SLZ_Concrete_Small_Room`, `SLZ_Hub`, `SLZ_Metal_Tiny_Space`, `SLZ_Outside`, `SLZ_SewerPipe`, `SLZ_Void`, `Unity_DefaultReverbData`. The template uses `SLZ_Outside`. [local: .../Runtime/Assets/ReverbData]

`ZoneAmbience`'s reverb replaces Unity `AudioReverbZone`s; do not add both. [wiki: ZoneAmbience.md]

## 2. Zone model

### 2.1 Component and event map

| Component | Base / requires | Serialized data | Event role |
|---|---|---|---|
| `Zone` | `MonoBehaviour` | none | game `OnTriggerEnter/Exit`; layer 29 on Reset |
| `ZoneLink` | requires `Zone` | `_zone`, `activatorTags`, `zoneLinks`, `priority` | primary/secondary link bus + activation permission |
| `ZoneItem` | `MonoBehaviour`, `IZoneEntityListenable` | `_zone`, `activatorTags` | zone-entity bus; virtual `OnEnter/OnExit` |
| `ZoneLinkItem` | `MonoBehaviour`, link interfaces | `_zoneLink`, `_eventTypes` (`Primary=1`, `Secondary=2`, default both) | link bus; virtual primary/secondary enter/exit |
| `ZoneEvents` | `ZoneItem`, requires `Zone` | `onZoneEnter`, `onZoneEnterOneShot`, `onZoneExit` (`UltEvent<MarrowEntity>`) | action callbacks |
| `ZoneLoadLevel` | `ZoneItem` | `level`, `loadScreenLevelOverride`, `OnLevelSwitch` | level switch |
| `ZoneMusic` | `ZoneLinkItem` | see §3.2 | audio |
| `ZoneAmbience` | `ZoneLinkItem` | see §3.2 | audio/reverb |
| `ZoneAggro` | requires `ZoneLink`+`Zone` | `_zone`, `_zoneLink`, `beingTags`, `playerTag` | NPC alert |
| `ZoneCuller` | requires `ZoneLink`+`Zone` | `_zone`, `_zoneLink` | freeze/hide entities |
| `ZoneChunkLoader` | `ZoneLinkItem` | `SceneChunk[] chunks` | stream chunks |
| `SceneChunk` | `MonoBehaviour` | `sceneLayers`, `zoneCullers`, `onChunkLoad`, `onChunkUnload` | additive scene group |

Sources: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/Zone.cs:8-18], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLink.cs:9-24], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneItem.cs:8-25], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLinkItem.cs:7-28], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneEvents.cs:10-22], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLoadLevel.cs:10-15], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneAggro.cs:13-36], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneCuller.cs:9-19], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneChunkLoader.cs:7-10], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SceneChunk.cs:12-29].

### 2.2 What actually detects an activator

`Zone` has no fields because the game implements tracking. Observable runtime fields: `_entityOverlapCounts : Dictionary<MarrowEntity,int>`, `_bodyOverlapCounts`, `_trackerOverlap : HashSet<Tracker>`, `_trackerExitBuffer`, `_isProcessingEnterEvents/ExitEvents`, `_isTriggerExitDeferred`, `_deferredTriggerExitTracker`, and listener lists. [game: Il2CppSLZ.Marrow.dll, Zone]

Authoring consequences:

1. The zone trigger must overlap **tracker colliders** attached to a `MarrowEntity` (player rig, NPC, spawnable). A plain prop collider with no `MarrowEntity`/`Tracker` will not fire events, even if it has a Rigidbody.
2. Multiple colliders on one entity are ref-counted; do not expect one enter per body part.
3. Exits during an enter dispatch are buffered, and disabling a zone processes remaining trackers as exits. This prevents stuck "inside" state on teleport/despawn.
4. `ZoneLink` likely synthesizes an exit when the activator despawns (`_onActivatorDespawn` callback field). [game: ZoneLink] [INFERENCE from field name]

### 2.3 `ZoneLink`, directed links, primary/secondary, priority

`ZoneLink` fields: `_zone : Zone`, `activatorTags : MarrowQuery = new()`, `zoneLinks : ZoneLink[]`, `priority : int = 0`; `Priority` implements `IZonePrioritizable`. `Reset()` only caches `_zone`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLink.cs:11-24]

```
   player enters A
        │
        ▼
 ┌──────────────┐   zoneLinks[]   ┌──────────────┐
 │ Zone A       │ ──────────────▶ │ Zone B       │
 │ ZoneLink A   │ ◀────────────── │ ZoneLink B   │  (tools normally mirror)
 └──────┬───────┘                 └──────┬───────┘
        │ Primary enter                  │ Secondary enter
        ▼                                ▼
 A's ZoneItem / ZoneLinkItem      B's ZoneLinkItems (music/ambience/culler)
 (events, audio, aggro, cull)     B stays "hot" while player is in A
```

- **Primary** = the activator is inside this ZoneLink's own `Zone`. **Secondary** = the activator is inside a linked neighbor; that neighbor is kept loaded/active. [wiki: Zones.md] [wiki: ZoneLinks.md]
- `zoneLinks` is stored per link. The editor drag-drop tool adds the reverse entry and cleans duplicates; hand-authored prefabs must mirror the array themselves. A one-way array gives one-way activation. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor.Zones/ZoneLinkEditor.cs:59-92]
- `priority` resolves nested/overlapping zones ("which Zone Link should take precedence when a Zone resides entirely within another Zone"). The runtime keeps `ActiveZoneStack` + `ActiveZoneState {curPri,nxtPri,curSec,nxtSec,cur,next}` per activator. [src: Editor/Assets/EditorStyleSheets/Zones/ZoneLink.uxml:32] [game: ZoneLinkManager`2, ActiveZoneStack`1]
- Higher `priority` is intended to win the active slot. Exact comparison/tie-break is native and unverified; test nested volumes. [INFERENCE from `Priority`/`ActiveZoneStack` names; 03-runtime-systems.md]
- `ZoneLink` also has `OnEnter/OnExit`, `OnPrimaryEnter/Exit`, `OnSecondaryEnter/Exit` runtime virtuals and separate listener lists. `ZoneCircuit` (game-only) turns primary enter/exit into a circuit sensor. [game: ZoneLink, ZoneCircuit]

Wiring: give every zone a unique name (the creation tools try to enforce this); link by **line of sight**, including sightlines opened by jumping, climbing, or the Nimbus Gun. Do not link zones the player can never see from each other. [wiki: ZoneLinks.md]

### 2.4 Activator queries: `MarrowQuery`, `TagQuery`, `TagList`

| Type | Data | Semantics |
|---|---|---|
| `MarrowQuery` | `List<TagQuery> _tags`, `LogicOperator _operator` (`And=0`, `Or=1`), `List<GenericCrateReference> _crates` | tags: "matches if contains ALL listed tags"; crates: "matches if is any listed crates"; operator joins the tag and crate result sets |
| `TagQuery` | `BoneTagReference _boneTag`, `bool _invert` ("Exclude") | one bone-tag predicate, optionally negated |
| `TagList` | `List<BoneTagReference> _tags`, cached `HashSet<Barcode>`, optional `ITaggable _inheritTags` | entity-side tag set; inherited tags are added to the cache |

Sources: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowQuery.cs:13-35], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/TagQuery.cs:10-20], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/TagList.cs:9-63].

The SDK type contains no matcher. The game adds `Cache()` and `Matches(MarrowBody)`, `Matches(MarrowEntity)`, `Matches(ITaggable)`, plus `tagQuickLookup`, `tagExclusionQuickLookup`, `crateQuickLookup`. [game: MarrowQuery]

Authoring behavior:

- Tag query = **all** tags required; add multiple `TagQuery` entries for AND. To exclude, tick `Invert` on that entry.
- Crate query = **any** listed crate; it matches the spawnable crate an entity came from, not loose scene geometry.
- Mixing tags and crates uses the single `LogicOperator`; default `And` means "has all tags AND is one of the crates".
- `ZoneItem.Reset()` injects the Player tag; `ZoneAggro.Reset()` injects Being + Player; the Zone creation overlay injects Player into a new `ZoneLink`. `ZoneLink.Reset()` does **not**. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneItem.cs:13-24] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneAggro.cs:21-35] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ZoneCreateLinkOverlayToolbar.cs:2047-2050]
- The `GameObject/MarrowSDK/Zone Event` menu creates Zone + trigger + ZoneEvents and **clears** `activatorTags` (empty query; base-game workflows treat that as unrestricted — see §2.4). [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor.Zones/ZoneEventsEditor.cs:47-65]
- Empty-query semantics are not readable from the interop assembly. Base-game workflows rely on empty Zone Event queries firing for the player; if an empty query does not fire, add `SLZ.Marrow.BoneTag.Player`. [UNVERIFIED native `Matches` body]

### 2.5 Two event buses (do not mix them)

```
Zone entity bus                         Zone-link bus
Zone ──▶ IZoneEntityListenable          ZoneLink ──▶ IZoneLinkListenable
  ├─ ZoneItem (ZoneEvents,                ├─ IZoneLinkPrimaryListenable
  │   ZoneLoadLevel)                      ├─ IZoneLinkSecondaryListenable
  ├─ ZoneLink                             └─ ZoneLinkItem
  ├─ ZoneCuller                              ├─ ZoneMusic
  └─ ZoneAggro                               ├─ ZoneAmbience
                                             └─ ZoneChunkLoader
```

- `ZoneEvents`/`ZoneLoadLevel` subscribe through their `_zone` (sibling or parent). `ZoneMusic`/`ZoneAmbience`/`ZoneChunkLoader` subscribe through `_zoneLink`. A missing reference silently produces no callbacks.
- `ZoneMusic` and `ZoneAmbience` editors only offer `Event Types = Primary | Nothing`; code default is `Primary | Secondary`. Leave Primary unless deliberately reacting to a neighbor's activation. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor.Zones/ZoneMusicEditor.cs:18-118]

### 2.6 Enter, exit, one-shot, manual vs auto spawn

- `onZoneEnter` fires for every valid activator entry; `onZoneExit` for every valid exit; `onZoneEnterOneShot` fires only until `ZoneEvents._hasZoneEntered` is set. The one-shot flag is **not reset on exit**, so re-entry never re-fires it. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneEvents.cs:18-22] [game: ZoneEvents._hasZoneEntered]
- `CrateSpawner.manualMode = true` means "do not spawn when the associated Zone is triggered; wait for an event/button that calls `SpawnSpawnable()`". `manualMode = false` is the normal auto-fire path tied to zone activation/streaming. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:29-31]
- `CrateSpawner.onSpawnEvent` is `UltEvent<CrateSpawner, GameObject>`; hook it for post-spawn setup that must run after the poolee exists. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:32-34] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:152-155]
- Runtime spawn API: `SpawnSpawnable()`, `SpawnSpawnableAsync(bool isHidden=false)`, `ReSpawnSpawnable()`, `SetSpawnable()`, `RunQuery()`, `RegisterSpawnEventListener(ISpawnListenable)`. Only the async form is meaningfully awaitable in game code. [game: CrateSpawner]

## 3. Zone component reference

### 3.1 `ZoneEvents`, `ZoneLoadLevel`

`ZoneEvents` (inherits `ZoneItem`): [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneEvents.cs:10-22]

| Field | Type | Default | Inspector / tooltip |
|---|---|---|---|
| `_zone` | `Zone` | auto | `Zone` — sibling or parent trigger |
| `activatorTags` | `MarrowQuery` | Player on component Reset; empty from menu | `Activator Tags` |
| `onZoneEnter` | `ZoneEventCallback : UltEvent<MarrowEntity>` | empty | `On Zone Enter` — every valid entry |
| `onZoneEnterOneShot` | same | empty | `On Zone Enter OneShot` — first valid entry only |
| `onZoneExit` | same | empty | `On Zone Exit` — every valid exit |

Wiring: `ZoneEvents` must sit on the same GameObject as `Zone` + trigger, or on a child that can find a parent `Zone` via Reset. The menu-created object is a trigger with Zone + ZoneEvents. Add methods in the three UltEvent lists; the `MarrowEntity` argument can be used to get the activator's GameObject.

`ZoneLoadLevel` (inherits `ZoneItem`): [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLoadLevel.cs:10-15]

| Field | Type | Default | Inspector |
|---|---|---|---|
| `_zone` | `Zone` | auto | `Zone` |
| `activatorTags` | `MarrowQuery` | Player (ZoneItem Reset) | `Activator Tags` |
| `level` | `LevelCrateReference` | empty | `Level` — destination Level Crate |
| `loadScreenLevelOverride` | `LevelCrateReference` | empty | `Load Screen Level` — small, walled, low-asset loading scene |
| `OnLevelSwitch` | `UnityAction` | null | `On Level Switch` — code hook, not an UltEvent |

There is no one-shot flag: once loaded, the old level is gone. Guard against re-entry only if you keep the trigger alive across a failed load. Game runtime calls the scene streamer on `OnEnter` with `level`/`loadScreenLevelOverride`. [game: ZoneLoadLevel]

### 3.2 `ZoneMusic`, `ZoneAmbience`

`ZoneMusic` (inherits `ZoneLinkItem`): [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneMusic.cs:12-47]

| Field | Type | Default | Notes / exact tooltip |
|---|---|---|---|
| `_zoneLink` | `ZoneLink` | auto/parent | `Zone Link` |
| `_eventTypes` | `EventTypes` | `Primary\|Secondary` (editor forces Primary) | `Event Types` |
| `clipMain` | `AudioClip` | null | `Clip Main` — raw wav/ogg/mp3 |
| `track` | `DataCardReference<MonoDisc>` | empty | `Track` — MonoDisc alternative |
| `volume` | `float` | `0.2` (range 0..1) | "Recommended to keep volume below .3! You need to leave headroom for gunshots and impacts above your music..." |
| `playOnEnter` | `bool` | `true` | "Play track when entering zone. Fades in for fadeInTime." |
| `stopOnEnter` | `bool` | `false` | "Stop current track when entering zone. Fades out for fadeOutTime." |
| `stopOnExit` | `bool` | `false` | "Stop current track when exiting zone..." |
| `fadeInTime` | `float` | `1` (range .1..10) | fade to prevent audio pops |
| `fadeOutTime` | `float` | `3` (range .1..10) | fade to prevent audio pops |
| `onlyTriggerOnce` | `bool` | `true` | "Select to only trigger music actions the first time this zone is triggered..." |
| `loop` | `bool` | `false` | "Select to loop track until something else plays or a ZoneMusic with StopOnEnter/Exit is triggered." |
| `clipIntro` | `AudioClip` | null | optional one-time intro before main |
| `introTrack` | `DataCardReference<MonoDisc>` | empty | optional one-time intro MonoDisc |

`ZoneAmbience` (inherits `ZoneLinkItem`): [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneAmbience.cs:13-33]

| Field | Type | Default | Notes / tooltip |
|---|---|---|---|
| `_zoneLink` | `ZoneLink` | auto/parent | `Zone Link` |
| `_eventTypes` | `EventTypes` | `Primary\|Secondary` (editor forces Primary) | `Event Types` |
| `clipMain` | `AudioClip` | null | `Clip Main` |
| `ambientTrack` | `DataCardReference<MonoDisc>` | empty | `Ambient Track` |
| `volume` | `float` | `0.1` (range 0..1) | "Recommended range is .05 to .25!..." |
| `fadeInTime` | `float` | `3` (range .25..10) | seconds |
| `fadeOutTime` | `float` | `3` (range .25..10) | seconds |
| `reverbSettings` | `AudioReverbData` | `SLZ_Outside` in template | `Reverb Settings` |

Behavior: [wiki: ZoneMusic.md] [wiki: ZoneAmbience.md]

- `ZoneMusic` reacts on primary enter/exit. Without a later `ZoneMusic` with Stop On Enter/Exit, the most recent track keeps playing after the player leaves. `onlyTriggerOnce` also applies to stop actions — mismatched flags are a common silent-music bug.
- Intro plays once, then main; `loop` applies to main only.
- `ZoneAmbience` starts on primary enter and loops forever until another `ZoneAmbience` starts. For silence, place an ambience zone with volume 0. It does not unload on exit; avoid stacking many ambience sources.
- Audio is MonoDisc-backed at runtime (`PlayMusic(float fadeTime)`, `StopMusic(float fadeTime)`, `Play`, `Stop` on music; `Play`, `GetAllValues`, `SetAllValues` on ambience). [game: ZoneMusic, ZoneAmbience]

### 3.3 `ZoneAggro`, `ZoneCuller`, `ZoneChunkLoader`, `SceneChunk`

`ZoneAggro`: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneAggro.cs:13-36]

| Field | Type | Default | Notes |
|---|---|---|---|
| `_zone`, `_zoneLink` | `Zone`, `ZoneLink` | auto | requires both components |
| `beingTags` | `MarrowQuery` | `Being` tag on Reset | `Being Tags` — which NPCs are eligible |
| `playerTag` | `MarrowQuery` | `Player` tag on Reset | `Player Tag` — identifies the player |

On player enter, runtime calls `AggroOnPlayer()` then `AggroOn(TriggerRefProxy, bool isSecondary)` for matching entities; `_entities` and `_cache` are runtime fields. [game: ZoneAggro]

`ZoneCuller`: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneCuller.cs:9-19]

| Field | Type | Default | Notes |
|---|---|---|---|
| `_zone`, `_zoneLink` | `Zone`, `ZoneLink` | auto | no user tuning; editor tooltip says fields are auto-set |
| runtime `_zoneId`, `_hasZoneId`, `_isCullForced`, `_activatorState` | game-only | — | `ForceCull(bool)`, `RegisterCuller()`, `ProcessesHiddenState()` |

A `ZoneCuller` tracks entities inside its zone and freezes/hides them when the zone and its linked neighbors become inactive. It does not directly unload static geometry; that is the scene chunk's job. [wiki: ZoneCuller.md] [game: ZoneCuller]

`ZoneChunkLoader`: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneChunkLoader.cs:7-10]

| Field | Type | Default | Notes |
|---|---|---|---|
| `_zoneLink` | `ZoneLink` | auto | `ZoneLink` |
| `chunks` | `SceneChunk[]` | empty | `Chunks` — all chunks to load while this link is primary; include the current/self chunk |

`SceneChunk`: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SceneChunk.cs:12-29]

| Field | Type | Default | Inspector / tooltip |
|---|---|---|---|
| `sceneLayers` | `MarrowScene[]` | empty | `Scene Layers` — additive scene(s) of this chunk |
| `zoneCullers` | `ZoneCuller[]` | empty | `Zone Cullers` — areas culled when the chunk unloads |
| `onChunkLoad` | `UltEvent` | empty | `On Chunk Load` |
| `onChunkUnload` | `UltEvent` | empty | `On Chunk Unload` |
| `showZoneCullerHandles` | `static bool` | false | editor scene handles |

Runtime: `IsChunkLoaded`, `_loadables`, `Load()`, `LoadAsync()`, `OnLoad()`, `OnUnload()`, `RegisterEventHandler(IChunkLoadable)`. Loading can be serialized through the static `_isWaitingforLoad` flag. [game: SceneChunk]

### 3.4 `SpawnForce`, `SpawnDecorator`, `EntityPose`, `Fixture`

`SpawnForce` (inherits `SpawnDecorator`, requires `CrateSpawner`): [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnForce.cs:16-32]

| Field | Type | Default | Tooltip |
|---|---|---|---|
| `applyForceOnSpawn` | `bool` | `true` | apply when awakened from hibernation; otherwise call `ApplyForce()` from a trigger |
| `spawnVelocity` | `Vector3` | `(0,0,0)` | initial direct velocity, m/s |
| `spawnAngularVelocity` | `Vector3` | `(0,0,0)` | initial angular velocity, rad/s; disabled when max random > 0 |
| `minSpawnAngularVelocity` | `float` | `0` | minimum random angular magnitude |
| `maxSpawnAngularVelocity` | `float` | `0` | maximum random angular magnitude; `>0` enables random mode |
| `additionalDelay` | `float` | `0` | seconds after spawn before force |
| `drawVelocity` | `bool` | `false` | scene gizmo |

`ApplyForce()` is hollow in the SDK and throws. Use `applyForceOnSpawn` in authored content; in game, `ApplyForce()` calls the native implementation. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnForce.cs:36-41] The wiki notes that if `Apply Force On Spawn` is not visible, use Debug inspector mode. [wiki: SpawnForce.md]

`SpawnDecorator` (base): `[RequireComponent(typeof(CrateSpawner))]`, `_crateSpawner` (`[SerializeField][ReadOnly] protected CrateSpawner`), `Reset()` fills it; implements `ISpawnListenable`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnDecorator.cs:7-19]

`EntityPose` (DataCard): [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/EntityPose.cs:14-28]

| Field | Type | Default | Notes |
|---|---|---|---|
| `_poseData` | `MarrowEntityPose` | empty | `bodyPoses : SimpleTransform[]` (`position`, `rotation`) |
| `_spawnable` | `SpawnableCrateReference` | empty | owning spawnable |
| `_posePreviewMesh` | `MarrowAssetT<Mesh>` | empty | editor preview |
| `_colliderBounds` | `Bounds` | zero | preview/collision bounds |

Packed keys: `spawnable`, `colliderBounds`; exports `PosePreviewMesh`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/EntityPose.cs:35-68] `MarrowEntityPoseDecorator` on a `CrateSpawner` holds `_marrowEntityPose : DataCardReference<EntityPose>` and applies the pose at spawn. [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowEntityPoseDecorator.cs:9-15] Use it for fixture start states (for example "Slider - Down [0]") and for spawned ragdoll/NPC initial poses. [wiki: Fixtures.md]

`Fixture` (DataCard, extension `.fxt`, bundled): [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Fixture.cs:7-32]

| Field | Type | Default | Notes |
|---|---|---|---|
| `_fixtureSpawnable` | `SpawnableCrateReference` | empty | interactive fixture prefab |
| `_staticFixturePrefab` | `MarrowAssetT<GameObject>` | empty | cosmetic base; can be removed/altered |
| `_decorators` | `List<MarrowMonoScript>` | empty | components added to the generated `CrateSpawner` |

Drag-drop behavior: creates an `Auto CrateSpawner`, adds each `Decorators` script, assigns `FixtureSpawnable`, instantiates `StaticFixturePrefab` as a sibling `Base of CrateSpawner (<Title>)`, and positions the spawner at a child whose name contains `spawnpoint`. [src: Scripts/SLZ.Marrow.Editor/SLZ.Utilities/FixtureDragHandler.cs:433-470,543-570]

## 4. Circuits and fixtures

### 4.1 Runtime data model

`Circuit` (SDK empty) in game has `_updateFixedTime`, `_updateSeed`, `_graphId`, `_index`, `_sensorValue`, `_inlineValue`, `_inputs : Circuit[]`, `_outputs`, `_actuators`, `_externalCircuit`. `Actuator` has `_updateFixedTime`, `_updateSeed`, `_inputs : Circuit[]`, `_externalActuator`, plus `updateFixedTime`, `updateSeed`, `externalActuator` and `Awake`. [game: Circuit, Actuator]

Evaluation is fixed-timestep dataflow: a node gathers `_inputs`, computes a value, publishes to outputs; actuators consume their input and call `Actuate(double fixedTime, bool isInitializing)`. External sources implement delegates; sockets bind to a `Servo`/`Rigidbody`. [game: Circuit] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ExternalCircuit.cs:5-25]

Do not call the SDK `input`/`Value` properties: they log `Hollowed Property ...` and throw. Wire in the inspector (serialized `_input`/`_inputs`) or, in game-only code, use runtime `SetInputs(...)`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ValueCircuit.cs:11-18] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/EventActuator.cs:32-45]

### 4.2 Signals, thresholds, listeners

| Concept | Value / behavior |
|---|---|
| Fixture output | `Servo` travel normalized roughly 0..1; analog sliders/levers sweep the range |
| Button thresholds | `downThreshold = 0.9`, `upThreshold = 0.1` (private consts in the SDK-fork implementation; game exposes static fields) |
| Node math | `Value` constant; `Add`/`Multiply` can exceed 1; `Remap` maps to a curve; `Xor` = odd active inputs; `Flipflop` latches 0/1 |
| Actuator defaults | `lowThreshold = 0.05`, `highThreshold = 0.95` |
| `InputUpdated(float)` | every value change; tooltip: "EXPENSIVE, runs all callbacks on every value update" |
| `InputRose(float)` | input rises to/above high threshold |
| `InputHeld(float)` | input stays at/above high threshold |
| `InputFell(float)` | input falls to/below low threshold |
| `InputRoseOneShot(float)` | first rise above high only |

Sources: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/EventActuator.cs:10-31]; button constants [local: C:/Users/<USER>/marrow-research/extended/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ButtonController.cs:11-13]; [wiki: Fixtures.md].

Hysteresis band: Rose at high, Fell at low; values between thresholds hold the last state. Set `low < high`; if you set `low >= high` you get chatter or a dead band.

### 4.3 Nodes and actuators

| Component | Serialized fields (defaults) | Output / effect |
|---|---|---|
| `ValueCircuit` | `_value = 1` | constant value |
| `AddCircuit` | `_input : Circuit[]` | sum |
| `MultiplyCircuit` | `_input : Circuit[]` | product |
| `RemapCircuit` | `_input`, `_remapCurve` (linear 0→0, 1→1) | `curve(input)`; add keys for multi-step responses |
| `FlipflopCircuit` | `_setInput`, `_resetInput`, `setThreshold=1`, `resetThreshold=1` | latch 1 on set, 0 on reset |
| `XorCircuit` | `_input : Circuit[]` | 1 when an odd number of inputs are active |
| `EventActuator` | `_input`, `lowThreshold=.05`, `highThreshold=.95`, five `UltEvent<float>` | fires events |
| `MaterialSwitchActuator` | `_input`, `_renderers`, `_materialIndex`, `_offMat`, `_onMat`, low/high | swaps materials |
| `ExternalActuator` | `_input`, `ActuateDelegate actuate` | custom sink |
| `ActuatorSocket` (game) | `_input`, `_servo`, `_rb` | drives a servo joint |
| `CircuitSocket` (game) | `_input`, `_servo`, `_rb` | reads servo; base of button |
| `ButtonController` (game) | `_buttonMode`, `_pressClips`, `_depressClips`; static thresholds | fixture source |

Sources: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ValueCircuit.cs:6-19], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/AddCircuit.cs:6-24], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/MultiplyCircuit.cs:6-24], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/RemapCircuit.cs:6-27], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/FlipflopCircuit.cs:6-48], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/XorCircuit.cs:6-24], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/EventActuator.cs:8-45], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/MaterialSwitchActuator.cs:8-69], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ExternalActuator.cs:5-24], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/CircuitSocket.cs:5-8], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ButtonController.cs:6-18].

`MaterialSwitchActuator.Reset()` auto-fills `_renderers` with a `Renderer` on the same GameObject and `_materialIndex` with `0`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/MaterialSwitchActuator.cs:48-69]

### 4.4 Fixture sources and decorators

| Decorator | Base | Serialized fields | Binds to |
|---|---|---|---|
| `ButtonDecorator` | `ExternalCircuit`, `ISpawnListenable` | `buttonMode` (`ClickUp` default), `_crateSpawner` | spawned `ButtonController` |
| `SwitchDecorator` | `ExternalCircuit`, `ISpawnListenable` | `_crateSpawner` | spawned switch/lever circuit socket |
| `ActuatorSocketDecorator` | `ExternalActuator`, `ISpawnListenable` | `_crateSpawner` | spawned `ActuatorSocket` |
| `MarrowEntityPoseDecorator` | `SpawnDecorator` | `_marrowEntityPose` | spawned entity pose |
| `SpawnForce` | `SpawnDecorator` | see §3.4 | spawned entity physics |

Sources: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ButtonDecorator.cs:8-20], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/SwitchDecorator.cs:8-18], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ActuatorSocketDecorator.cs:7-17], [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowEntityPoseDecorator.cs:9-15], [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnForce.cs:16-32].

`ButtonController.ButtonMode`: `ClickUp`, `ClickDown`, `Toggle`, `ContinuousDown`, `ContinuousFloat`. The names plus the 0.9/0.1 thresholds imply: click modes emit a short press/release response, `Toggle` latches, `ContinuousDown` is 1 while held, `ContinuousFloat` exposes travel. Exact pulse width/edge behavior is native and unverified. [INFERENCE from enum/threshold names] Pick the mode that matches the physical fixture; a slider usually needs `ContinuousFloat`, a pushbutton `ClickUp` or `Toggle`.

Decorators sit on the **CrateSpawner**, not on the spawned prefab. They copy wiring to the instance on spawn and unlink on despawn; the scene-level circuit graph references the decorator component. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ActuatorSocketDecorator.cs:7-17] [game: ActuatorSocketDecorator.OnSpawn]

### 4.5 Circuit graph (ASCII)

```
 [ButtonDecorator A] ─┐
 (button fixture)     ├─▶ MultiplyCircuit ─▶ MaterialSwitchActuator ─▶ panel renderer
 [ButtonDecorator B] ─┘        │                     (high .95 / low .05)
 (button fixture)             │
                        ValueCircuit(1) optional
                        (scale/offset inputs)

 [SliderDecorator] ──▶ EventActuator ──▶ InputRose  ──▶ Light.enabled = true
 (ContinuousFloat)      high .95           InputFell ──▶ Light.enabled = false
                        low .05
```

### 4.6 Full light-switch example

Components:

1. Slider fixture placed from the BONELAB Content pallet (or a `CrateSpawner` whose spawnable is the slider). It spawns a prefab carrying `ButtonController`.
2. `ButtonDecorator` on that spawner, `Button Mode = ContinuousFloat`, `_crateSpawner` auto-filled.
3. `EventActuator` in the scene: `_input = ButtonDecorator`, `lowThreshold = 0.05`, `highThreshold = 0.95`.
4. `MarrowEntityPoseDecorator` on the same spawner with an `EntityPose` whose pose is the slider's down/zero position (base-game card "Slider - Down [0]").
5. Light GameObject with `Light` enabled = false initially.

Wiring:

- `InputRose` → `Light.enabled = true` (or `GameObject.SetActive(true)`).
- `InputFell` → `Light.enabled = false`.
- Optional `InputHeld` for a hum/loop; avoid `InputUpdated`.

Why the pose matters: the slider's physical travel is the sensor; if it spawns high, the circuit starts "on" and Rose may not fire until you cycle it. [wiki: Fixtures.md]

Verify: load in BONELAB, push slider up past 0.95 → light on; pull below 0.05 → off; re-enter after save/load and confirm initial state matches the pose.

### 4.7 Multi-button examples

**AND with Multiply (recommended):**

- Button A and B each use `ButtonDecorator` with `Button Mode = Toggle` (or `ClickUp` if momentary).
- `MultiplyCircuit._input = [A, B]`.
- `MaterialSwitchActuator._input = Multiply`; `highThreshold = 0.95`, `lowThreshold = 0.05`; panel renderer + on/off materials.
- Result: both latched (1×1=1) → on; either off (0×1=0) → off.

**AND with Add + tight hysteresis:**

- `AddCircuit._input = [A, B]` → sum 0..2.
- `EventActuator.highThreshold = 1.9`, `lowThreshold = 1.5`.
- Both pressed (2) → Rose; release either (1) → Fell; one pressed from idle (1) stays below high.
- Use `low = 1.5` rather than `.05` if you want "any release turns off"; with `low=.05` the output stays latched until both release.

**OR:** `Add` + `highThreshold = 0.9`, `lowThreshold = 0.05` (either button ≥1).

The wiki's multiply example uses a `ValueCircuit` on each button to scale above 1 and a material switch high threshold of `5.95`; that is only necessary when you need analog scaling or a deliberate product range. [wiki: Fixtures.md]

## 5. Impact properties and surface data

### 5.1 `ImpactProperties`

[src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19-31]

| Field | Type | Default | Inspector |
|---|---|---|---|
| `_surfaceDataCard` | `DataCardReference<SurfaceDataCard>` | empty | `Surface Data Card` |
| `decalType` | `DecalType` | `Collider` (`0`) | `Decal Type`; values `None=-1`, `Collider=0` |

Runtime-only: `surfaceData`, `megaPascalModifier` (template default `1`), `_isSetup`, `_isSurfaceDataLoaded`, `_cachedSurfaceData`; methods `SetupSurfaceData()`, `GetMaterialFromAttack(AttackType)`, `RandomizeLevel`, `GetPenetrationResistance()`, `GetMegaPascals()`, `ReceiveAttack/ReceiveAttackAsync`. [game: ImpactProperties]

Editor-only `ApplyPhysMatsRecursive(Transform)` (real code, not hollow): determines dynamic vs static from a non-kinematic `Rigidbody` on the ImpactProperties object, assigns `PhysicsMaterial` to non-trigger colliders when dynamic and `PhysicsMaterialStatic` otherwise, records prefab overrides, and stops descending at children with `ImpactProperties`, `Rigidbody`, or tracker layers. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:41-70]

### 5.2 `SurfaceDataCard`

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:10-22]

| Field | Type | Default | Notes |
|---|---|---|---|
| `PenetrationResistance` | `float` | `0.9` (range .001..1) | bullet penetration resistance |
| `megaPascal` | `float` | `100` | surface stiffness/tensile strength |
| `PhysicsMaterial` | `MarrowAssetT<PhysicMaterial>` | null | suggested dynamic material |
| `PhysicsMaterialStatic` | `MarrowAssetT<PhysicMaterial>` | null | suggested static material |

`IsBundledDataCard()` returns true; packing exports only the two physics materials. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:24-48]

Version skew: the game's `SurfaceDataCard` has an additional `_surfaceData : MarrowAssetT<SurfaceData>` field/property; neither SDK 1.2.0 nor 1.2.1 declares it. `SLZ.Data.SurfaceData` exists only in the game assembly and holds `MaterialLevel[] BulletDecal/BluntDecal`, `impactEffectSpawnable`, `bulletDecalSpawnable`, flammability/fire resistance, particle tint. [game: SurfaceDataCard, SLZ.Data.SurfaceData] [local: C:/Users/<USER>/marrow-research/packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:10-22]

Practical consequence: SDK-authored custom cards can set physics/penetration/MPa, but visual impact/decal data is carried by game-side `SurfaceData` assets. Reuse base-game surface cards (BONELAB Content pallet) when you need authored decals/FX. [INFERENCE from type split]

### 5.3 Surface Painter and Impact Props Utils

- `Surface Painter` is a Scene-view overlay (`surface-data-painter-overlay`). With it active, only non-trigger colliders and the special `ImpactPropertiesMeshGizmo` preview are pickable. Magenta checkerboard = collider/rigidbody missing `ImpactProperties`; cyan = `ImpactProperties` missing a card; otherwise color-coded by card. Select objects, pick a card in the overlay, click `Paint Selection`; painting adds `ImpactProperties` if missing. `Apply PhysMaterials` is on by default. [wiki: ImpactProperties.md] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/SurfaceDataPainterOverlay.cs:18-21]
- `Stress Level Zero/LevelTools/Impact Properties Utilities` lists all `ImpactProperties` in the level, supports per-field Apply, `Apply Modified Fields`, `Apply to Entire Selection`, and `Selection As List` (filter current hierarchy selection). [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ImpactPropUtilsNewEditorWindow.cs:52] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ImpactPropUtilsNewEditorWindow.cs:582] [wiki: ImpactProperties.md]
- The component's inspector shows a suggested physics material if the sibling collider's material differs from the card's suggestion, with an apply button. [wiki: ImpactProperties.md]

### 5.4 Performance and correctness

- Every unique `SurfaceDataCard` can trigger an async `SetupSurfaceData()` load per object the first time it is hit; share cards across large surfaces rather than painting per-object variants. [game: ImpactProperties]
- Skip trigger colliders; they do not receive impacts. Impact data belongs on the solid collider, or on the Rigidbody root for compound dynamic objects.
- Physics materials are a *suggestion*; BONELAB intentionally uses mismatched materials on some surfaces. Correctness of impact FX comes from the card, not the physics material.
- `decalType=None` suppresses decals but still allows impact effects; `Collider` projects on the hit collider. Do not use `None` expecting no impact FX.
- Too many small `ImpactProperties` objects increase editor validation time and runtime surface-data cache entries. Prefer one component per meaningful surface/rigidbody.

## 6. Scene chunks

### 6.1 When to use

Use `Multi Scene` when a level's geometry/lighting is too large for one scene or traversal should stream. Small/arena levels are fine as one scene. [wiki: SceneChunks.md]

Model:

- **Root persistent scene** (`MainScene`): Player Marker, Zones, ZoneLinks, ZoneMusic/Ambience, CrateSpawners, SceneChunk objects, sky, Directional Light, Light Probes, post processing. Always loaded.
- **Persistent scenes**: additional always-loaded scenes until level change.
- **Chunk scenes**: additive static geometry, baked lights, Reflection Probes, reverb/volumetric data. Loaded/unloaded by `SceneChunk`.
- **Editor scenes**: design-only, never built.

### 6.2 Level crate and chunk wiring rules

1. Set `LevelCrate.MultiScene = true`. Main scene label becomes `Root Persistent Scene`.
2. Add each chunk scene to `ChunkScenes`; add always-loaded scenes to `PersistentScenes`. Chunk scenes not listed are not included in the build. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:47-55]
3. Put a `SceneChunk` in the persistent scene; set `Scene Layers` to the chunk's additive scene(s); list the `ZoneCuller`s inside that chunk.
4. Put a `ZoneChunkLoader` on each zone that should stream chunks; `Chunks` must include the zone's own chunk plus every chunk visible/reachable from it.
5. Keep CrateSpawners in the persistent scene. See 6.3.
6. Bake lighting per chunk; light probe data is aggregated across scenes baked together, so probes can be organized per chunk without losing cross-scene interpolation. [wiki: SceneChunks.md]

The Scene Chunk creation tool automates: new additive scene next to the main scene, a `SceneChunk` under a `SCENECHUNKS` parent, adds the scene to `Scene Layers`, enables Multi Scene, updates `ChunkScenes`, optionally moves selected root objects into the new scene. [src: Editor/Assets/EditorStyleSheets/Zones/ZoneCreateLinkOverlay.uxml:137]

Once a `SceneChunk` exists, the zone creation tools auto-add `ZoneChunkLoader` to **new** zones; existing zones must be updated manually. [wiki: SceneChunks.md]

### 6.3 Culler and spawner caveats

- A `ZoneCuller` freezes/hides tracked entities; it does not unload static geometry. Static geometry/lighting disappears because the chunk scene unloads. List the chunk's cullers in `SceneChunk.zoneCullers` so they are processed on unload. [wiki: ZoneCuller.md] [wiki: SceneChunks.md]
- Spawners **not** in the root persistent scene activate on chunk load and deactivate on chunk unload. The spawned entity is despawned regardless of where it physically is when the spawner's scene streams out; streaming back in respawns at the spawner. [wiki: SceneChunks.md]
- Spawners in the root persistent scene only freeze their entities when those entities are in a culled chunk; if an entity moves into another chunk it stays active even if the spawner's scene is culled. [wiki: SceneChunks.md]
- Do not put quest-critical or persistent NPC spawners in chunk scenes unless respawn/duplication is acceptable.
- Chunks do not need to be small; one chunk can contain a whole traversal/combat section. [wiki: SceneChunks.md]

### 6.4 Line-of-sight linking and performance

Link zones and populate `Chunks` by line of sight: from zone A, include every chunk the player can see or reach, accounting for jumping/climbing/Nimbus. A chunk outside all sightlines and unreachable should not be loaded. [wiki: ZoneLinks.md] [wiki: ZoneChunkLoader.md]

Performance shape: unloaded chunks remove renderers, colliders, physics, AI, and audio; culled entities are frozen; zones themselves are cheap trigger volumes. The expensive mistakes are over-linking (load everything) or under-linking (pop-in), and putting spawners in streamed scenes.

## 7. Authoring recipes

All recipes assume: trigger collider on the zone GameObject, layer `EntityTrigger` (29), Player tag on a `ZoneLink`/`ZoneItem`, and game-side verification.

### (a) Enter/exit event with one-shot

| Component | Values |
|---|---|
| `Zone` + `BoxCollider` | `isTrigger=true`, layer 29 |
| `ZoneEvents` | `activatorTags`: one `TagQuery` = `SLZ.Marrow.BoneTag.Player` |
| `onZoneEnter` | door `GameObject.SetActive(true)` or Animator `SetBool("Open", true)` |
| `onZoneEnterOneShot` | `CrateSpawner.SpawnSpawnable()` on a one-time spawner, or enable a one-time light |
| `onZoneExit` | door `SetActive(false)` |

Behavior: enter re-fires every entry; one-shot never re-fires after the first (flag is not reset on exit); exit fires every leave. Verify by walking in/out twice.

### (b) Manual spawner + button

| Component | Values |
|---|---|
| Target `CrateSpawner` | `manualMode=true`, spawnable assigned |
| Button fixture `CrateSpawner` | from Fixture card; `ButtonDecorator` added by the fixture |
| `ButtonDecorator` | `buttonMode=ClickUp` (momentary) or `Toggle` |
| `EventActuator` | `_input=ButtonDecorator`, high `.95`, low `.05` |
| `InputRose` | target `CrateSpawner.SpawnSpawnable()` |

One-shot alternative: put the target spawner on the button actuator's `InputRose` only (not `Held`/`Updated`) and/or use a `ZoneEvents` one-shot. Verify: press once → exactly one spawn; press again → a second spawn only if intended.

### (c) Slider → material switch

| Component | Values |
|---|---|
| Slider fixture | spawns `ButtonController`; `ButtonDecorator.buttonMode=ContinuousFloat` |
| `MaterialSwitchActuator` | `_input=ButtonDecorator`, `_renderers=[panel]`, `_materialIndex=[0]`, `_offMat=red`, `_onMat=green`, low `.05`, high `.95` |
| `MarrowEntityPoseDecorator` | `EntityPose` = slider down/zero |

Verify: slide up → green at/above .95; slide down → red at/below .05; no flicker at mid-travel.

### (d) Multi-input AND gate

| Component | Values |
|---|---|
| Buttons A, B | `ButtonDecorator` each, `buttonMode=Toggle` |
| `MultiplyCircuit` | `_input=[A,B]` |
| `EventActuator` or `MaterialSwitchActuator` | `_input=Multiply`; high `.95`, low `.05` |

Add-node variant: `AddCircuit._input=[A,B]`, actuator high `1.9`, low `1.5` for "both on / any off". Verify all four states: 00 off, 10 off, 01 off, 11 on.

### (e) Level transition

| Component | Values |
|---|---|
| `Zone` + trigger | destination volume at level end |
| `ZoneLoadLevel` | `level` = destination Level Crate; `loadScreenLevelOverride` = small loading level; activator Player |
| Optional `ZoneEvents` | `onZoneEnterOneShot` → disable a blocker/fade |

Verify: enter → load screen → destination; return path loads back; no repeated load while standing in the trigger. Use `OnLevelSwitch` only from code (it is a `UnityAction`, not an event list).

### (f) Ambient and music zones

| Component | Values |
|---|---|
| `ZoneLink` on zone | Player tag; `zoneLinks` to LOS neighbors |
| `ZoneMusic` child | `Event Types=Primary`, `clipMain` or `track`, volume `.15–.2`, `playOnEnter=true`, `fadeIn=1`, `fadeOut=3`, `onlyTriggerOnce=true`, `loop=true` |
| `ZoneAmbience` child | `ambientTrack`, volume `.05–.1`, fade in/out `3`, `reverbSettings` matching space |
| Stop zones | a `ZoneMusic` with `stopOnEnter=true` or `stopOnExit=true`; keep `onlyTriggerOnce` consistent |

Use `Add ZoneMusic Child` / `Add ZoneAmbience Child` on the ZoneLink; `Connect Orphaned Child Audio To Zone` repairs a missing `_zoneLink`. Verify: cross zones → track changes with fade, ambience loops, stop zone actually stops.

### (g) Aggro trigger

| Component | Values |
|---|---|
| `Zone` + `ZoneLink` | Player tag; links to neighbor combat zones |
| `ZoneAggro` | `beingTags` = `SLZ.Marrow.BoneTag.Being`; `playerTag` = `SLZ.Marrow.BoneTag.Player` |

Requires NPCs with MarrowEntity/being tags and AI; ZoneAggro only alerts eligible beings, it does not spawn them. Verify with an NPC in range: entering the zone should alert it; a non-being prop should not.

### (h) Chunked level

| Step | Action |
|---|---|
| 1 | `LevelCrate.MultiScene=true` |
| 2 | Root persistent scene: Player Marker, Zones/ZoneLinks, ZoneMusic/Ambience, all CrateSpawners, SceneChunks, sky, sun, probes, post FX |
| 3 | Create chunk scenes and `SceneChunk` objects; set `Scene Layers`; add chunk scenes to `ChunkScenes` |
| 4 | Add `ZoneCuller` to each zone inside a chunk; list them in `SceneChunk.zoneCullers` |
| 5 | Add `ZoneChunkLoader` to every zone; `Chunks` = self + LOS-visible/reachable chunks |
| 6 | Bake lighting/reflection probes per chunk; keep light probes organized per chunk |
| 7 | Pack; confirm every chunk scene is in `ChunkScenes` |

Verify by walking the seams: no geometry pop, no enemy disappearing mid-fight, no duplicate respawns; check that distant chunks unload (profiler/visual).

## 8. Failure modes

| Symptom | Likely cause | Fix |
|---|---|---|
| Zone never fires | no trigger collider; `Zone` on a different GameObject than the collider; wrong layer; activator is a plain collider without `MarrowEntity`/`Tracker` | Put `Zone` + trigger on the same GO; layer 29; test with the player rig/NPC; check physics matrix |
| Zone fires for everything | empty `activatorTags` or only a crate filter that matches nothing | Add Player/Being tags; use `Invert` for exclusions; verify in game |
| Zone Event never fires though player is inside | `_zone` reference null; ZoneEvents on a child with no parent `Zone`; component disabled; `activatorTags` excludes player | Reassign `_zone`; move under the Zone; add Player tag; check `onZoneEnter` list has a method |
| One-shot fires again | flag reset by respawn/reload; multiple ZoneEvents objects; separate scene instance | One `ZoneEvents` per logical trigger; persist state externally if needed |
| Nested zones fight/cull wrong | both links primary; `priority` equal/unset | Give nested zone higher priority; link only by LOS; test `ActiveZoneStack` order |
| Linked neighbor stays dark/empty | one-way `zoneLinks` array | Mirror the link or use the link overlay; verify both arrays contain each other |
| Activator child culled while visible | ZoneCuller bounds exclude the child; chunk unloaded; spawner in a chunk scene | Expand culler bounds; move spawner to persistent scene; list culler in `SceneChunk` |
| Spawner fires on load unexpectedly | `manualMode=false`; chunk streamed in; zone activated | Set `manualMode=true` and call `SpawnSpawnable()` from an event/button |
| Spawner respawns/despawns enemies | spawner lives in a chunk scene | Move spawner (and its zone) to the root persistent scene |
| Circuit never updates | actuator `_input` unassigned; decorator not on the spawner; spawned prefab lacks `ButtonController`/`ActuatorSocket`; actuator disabled | Assign the decorator reference; verify prefab component; enable actuator; test in game |
| Circuit updates but wrong edge | thresholds too tight/loose; `InputUpdated` used instead of Rose/Fell; multiply product not what you expect | Log/observe values; retune low/high; use `Toggle`/`Flipflop` for latches |
| Material switch does nothing | `_renderers` empty; `_materialIndex` out of range; same material assigned on/off | Auto-fill via Reset or assign renderer/index; use distinct materials |
| Impact FX/decals missing | no `SurfaceDataCard`; card lacks game `SurfaceData`; trigger collider; card on wrong child | Assign a base-game card; put `ImpactProperties` on the solid collider/Rigidbody root |
| Physics material wrong | static vs dynamic path; collider under a nested `ImpactProperties`/`Rigidbody` skipped | Use the inspector's apply button; fix hierarchy; assign manually |
| Scene GUID error / chunk not built | cursed template GUID; empty `MainScene`; chunk missing from `ChunkScenes`; Multi Scene off | `Validate Scene Guid`; reassign Main Scene; add chunk to `ChunkScenes`; enable Multi Scene |
| Level transition does nothing | empty `level`; trigger not entered; activator filtered out; load screen missing | Assign Level Crate + load screen; check tags/collider; test in game |

## Verification notes

- Read SDK 1.2.0 sources under `Scripts/SLZ.Marrow/SLZ.Marrow.Zones`, `Scripts/SLZ.Marrow/SLZ.Marrow.Circuits`, `Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse`, `Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs`; confirmed every serialized field, default, enum value, `Reset()` behavior, and `RequireComponent` cited above.
- Read editor inspectors/UXML under `Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor.Zones`, `.../SLZ.MarrowEditor`, and `Editor/Assets/EditorStyleSheets/Zones`; confirmed inspector labels, tooltips, menu creation defaults, and the Zone Event tag-clearing behavior.
- Parsed `Editor/Assets/Scene Template/Marrow Template Scene.unity` and `Marrow Template Light Settings.lighting`; confirmed template objects, zone size/layer, probe/volumetric values, lighting settings, and the empty-card `ImpactProperties` on `Ground`.
- Diffed `SurfaceDataCard.cs` between SDK 1.2.0 and downloaded 1.2.1; identical, and neither contains `_surfaceData`. Decompiled the game's `Il2CppSLZ.Marrow.Warehouse.SurfaceDataCard` and `Il2CppSLZ.Data.SurfaceData` with `ilspycmd` to confirm the runtime-only field/type split.
- Decompiled game types `Zone`, `ZoneLink`, `ZoneItem`, `ZoneLinkItem`, `ZoneCuller`, `SceneChunk`, `ZoneMusic`, `ZoneAmbience`, `ZoneAggro`, `ZoneLoadLevel`, `Circuit`, `Actuator`, `CircuitSocket`, `ActuatorSocket`, `ButtonController`, `EventActuator`, `MaterialSwitchActuator`, `ExternalCircuit`, `ExternalActuator`, `CrateSpawner`, `SpawnForce`, `ImpactProperties`, `MarrowQuery`; field/method names in the text come from those interop wrappers. Native method bodies are stripped, so dispatch order and exact matching are marked inference where applicable.
- Counted the SDK reverb preset assets in `Runtime/Assets/ReverbData/`.
- No Unity Editor, Play mode, build, or BONELAB run was performed.

## Open questions

- Exact empty-`MarrowQuery` semantics (`Matches` with zero tags/crates) cannot be read from the IL2CPP interop assembly; verify in game with a hand-added ZoneEvents that has no Player tag.
- Whether higher `priority` numerically wins, and tie-break order for equal priorities, is inferred from `ActiveZoneStack`/`ActiveZoneState`; test two nested zones.
- `ButtonController` mode edge behavior (pulse length, toggle on press vs release) is not recoverable from the stripped native body; test each mode against the fixture prefab.
- Runtime `SurfaceDataCard._surfaceData` is absent from SDK 1.2.0/1.2.1; whether a mod-authored card can ever carry visual/decal data, or only reuses base-game cards, is unverified.
- `SceneChunk` load/unload timing and `_isWaitingforLoad` arbitration are game-internal; streaming latency thresholds are not documented.
- `SwitchDecorator` vs `ButtonDecorator` selection for a given base-game fixture is inferred from prefab contents; inspect the spawned prefab for `ButtonController` vs generic `CircuitSocket` before choosing.
