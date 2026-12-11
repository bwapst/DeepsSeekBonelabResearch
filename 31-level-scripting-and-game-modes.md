---
title: Level scripting, complex logic, and game modes
applies_to: Marrow SDK 1.2.0 / 1.2.1, Extended 1.2.1, BONELAB 1.744.58126, LabFusion 1.14.3
confidence: high (serialized fields and APIs), medium (runtime ordering and edge behavior), low (VoidLogic port names/order and native dispatch)
last_verified: 2026-12-11
---

# Level scripting, complex logic, and game modes

This page is the stateful-logic companion to `13-level-authoring-deep.md` (zone/fixture basics), `11-game-runtime-internals.md` (runtime class map), `20-custom-runtime-components.md` (code/content boundary), `22-save-data-progression.md` (save hooks), and `25-labfusion-multiplayer.md` (Fusion). It covers UltEvents call wiring, multi-stage zone/circuit logic, VoidLogic, Blueprint assembly, and custom game-mode patterns.

## TL;DR

- **UltEvents calls are synchronous reflection calls.** A persistent call is `target + method name + serialized argument array`; an exception in one call aborts the remaining calls of that event because `InvokePersistentCalls` only has a `try/finally`, not a per-call `catch`. [src: Scripts/UltEvents/UltEvents/UltEventBase.cs:203-226] [src: Scripts/UltEvents/UltEvents/PersistentCall.cs:245-334]
- **"OneShot" is an event, not an edge mode.** `ZoneEvents.onZoneEnterOneShot` is a separate `UltEvent<MarrowEntity>` guarded by `ZoneEvents._hasZoneEntered`; the flag is not reset in observed behavior, so re-entry does not re-fire it. [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.Zones.ZoneEvents] [UNVERIFIED: native OnEnter/OnExit reset]
- **Legacy circuits are float math, not a scripting language.** Available SDK nodes are Value, Add, Multiply, Remap, FlipFlop, Xor; there is no counter, timer, or ordered-sequence node. Multi-stage logic needs VoidLogic, `CrateSpawnSequencer`/`MobileEncounter`, or code. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/AddCircuit.cs:6-24] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/FlipflopCircuit.cs:6-48]
- **VoidLogic is a separate, game-side graph.** `SLZ.Marrow.VoidLogic.Core`, `.Engine`, and the concrete nodes live in the game (and in Extended's dummy scripts/DLLs), not in the official SDK 1.2.0/1.2.1 package. It adds `CounterNode`, `MemoryNode`, `ToggleNode`, `SequencerNode`, `RatchetNode`, comparators, and sensors. [game: Il2CppSLZ.Marrow.VoidLogic.Core.dll; Il2CppSLZ.Marrow.dll › SLZ.Marrow.VoidLogic] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.asmdef:31-32]
- **`ZoneTriggerSource` is the supported zone→VoidLogic bridge** (`BetaSupported`), replacing deprecated `ZoneTriggerNode`. Its `TriggerBehavior` is `Always`, `Once`, or `Pinned`; it keeps `_count` plus read-only `_blockIncrement`/`_blockDecrement`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/ZoneTriggerSource.cs:12-110]
- **Blueprints are a data-card assembly format:** a `Blueprint : DataCard` holds `SpawnData[] spawnables` and a `VoidLogicConnection` of edges; `BlueprintSpawner` instantiates each crate at a `SimpleTransform`, then restores cross-spawnable VoidLogic edges by spawnable index/key and port index. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/Blueprint.cs:17-19] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/VoidLogicPort.cs:8-16]
- **There is no supported "custom game mode" component contract in BONELAB.** The campaign controllers (`BaseGameController`, `Arena_GameController`, `TimeTrial_GameController`, `BonelabInternalGameControl`) are game scripts tied to campaign level flow. For mod levels, either (a) build outcomes from zones/spawners/events, or (b) write a code mod that owns score/timer/round state. [game: Assembly-CSharp.dll › SLZ.Bonelab.BaseGameController; BonelabInternalGameControl]
- **Multiplayer needs explicit host authority.** Zones, UltEvents, and VoidLogic run locally on every client; use Fusion `Gamemode`/`GamemodeManager` metadata or module messages for scores, timers, and round state, and spawn networked props through `NetworkAssetSpawner` so every client resolves the same barcode. [game: LabFusion.dll 1.14.3 › LabFusion.SDK.Gamemodes.Gamemode; LabFusion.RPC.NetworkAssetSpawner] [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.Zones.ZoneTriggerSource]
- **Editor Play mode does not execute any of this.** SDK zones/circuits are data skeletons; `CrateSpawner.SpawnSpawnable()` and `SpawnForce.ApplyForce()` throw `NotImplementedException`; the VoidLogic manager and blueprint spawning exist only in the game runtime. Pack and test in BONELAB. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:62-66] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnForce.cs:36-41]
- **SDK 1.2.1's UltEvents 3 additions are not in the shipped game's `Il2CppUltEvents.dll`.** Field writes (`FieldNameSuffix '='`), `Blacklist`, `Operators`/`Accessors`/`Reflectors`, data holders, and `InvokeIf` exist in the 1.2.1 SDK but not in BONELAB 1.744's UltEvents type list. Do not build content that depends on them for runtime behavior. [local: packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk/Scripts/UltEvents/UltEvents/PersistentCall.cs:36-46,411-437] [game: Il2CppUltEvents.dll type list]

## 0. Choose the mechanism

| Need | Use | Runtime owner | Limits |
|---|---|---|---|
| Player/NPC enter or exit a volume | `ZoneEvents`, `ZoneLinkEvents`, `ZoneAggro` | game `Zone`/`ZoneLink` dispatch | activator tags must match; one-shot flags never reset |
| Latch / toggle state | `FlipflopCircuit`, `ZoneEnabler`, VoidLogic `ToggleNode`/`MemoryNode` | circuits or VoidLogic manager | circuit latch has no reset priority; VoidLogic needs game-side authoring |
| Boolean AND/OR gate | `MultiplyCircuit` (AND), `AddCircuit` + thresholds (OR) | circuit graph | values can exceed 1; retune thresholds |
| Count events | VoidLogic `CounterNode`; code; 1.2.1 `Operators.Add` + field write (editor-only in current game) | VoidLogic manager or code | no counter in legacy circuits |
| Timed sequence | VoidLogic `SequencerNode`; `CrateSpawnSequencer`; coroutine | VoidLogic / spawner / code | `DelayedUltEventHolder` is scaled-time only |
| Timed wave defense | `CrateSpawnSequencer`, `MobileEncounter` + `SpawnGroup` | game spawner/AI | NPC/entity budget; no built-in win condition |
| Prefab assembly / modular spawn | `Blueprint` + `BlueprintSpawner` + `BillOfMaterials` | game `AssetSpawner`/`Poolee` | game/Extended types only; no official SDK asset menu |
| Score / round / win/lose | code mod; optionally Fusion `Gamemode` | your assembly or Fusion | content pallets cannot ship code |
| Save/checkpoint | `ZoneCheckpoint`, `LevelState`/`ProgressionHelper` | game save system | custom `Saveable` unsupported (see doc 22) |

## 1. Assembly and execution boundary

| Layer | Types | Authoring availability | Runs in Editor? |
|---|---|---|---|
| Marrow SDK 1.2.0/1.2.1 | `SLZ.Marrow.Zones.Zone`, `ZoneLink`, `ZoneEvents`, `ZoneItem`, `ZoneLinkItem`; `SLZ.Marrow.Circuits` (Add/Multiply/Remap/Value/FlipFlop/Xor plus actuators); `CrateSpawner`; `ZoneLoadLevel` | package source + inspectors | data only; no trigger dispatch |
| Marrow SDK UltEvents | `UltEvents.UltEvent*`, `UltEventHolder`, `DelayedUltEventHolder`, `LifeCycleEvents` | package source + drawers | events invoke in Play mode, but nothing drives them |
| Game Marrow | `VoidLogic.*`, `Blueprints.*`, `ZoneTriggerSource`, `ZoneTriggerNode`, `ZoneCircuit`, extra sensors/actuators, `BaseGameController` | only via decompiled/dummy scripts | native gameplay behavior |
| Extended 1.2.1 | dummy `SLZ.Marrow.*` and `Assembly-CSharp` scripts; `SLZ.Marrow.VoidLogic.Core/Engine.dll` in the MAINTAINED zip | editor facsimiles + plugin DLLs | dummies are non-functional; real game types win at load |
| Code mods | your DLL against `Il2Cpp*` assemblies | MelonLoader/BoneLib project | runtime only |

Two different `SLZ.Marrow` assemblies exist: the SDK/Extended editor facsimile and the game's `Il2CppSLZ.Marrow.dll`. Prefabs serialize original namespace/type names, and BONELAB binds them to game types at load. Code mods reference `Il2CppSLZ.Marrow.*`, never the SDK assembly. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:62-66] [game: Il2CppSLZ.Marrow.dll]

Consequences:

- Treat every SDK `Zone`, `Circuit`, `Actuator`, `BaseNode` as a **serialization schema**. Their SDK methods either do nothing or throw; behavior comes from the game.
- `VoidLogic`, `Blueprint`, `ZoneTriggerSource`, `ZoneTriggerNode`, `ZoneCircuit`, `SpawnerToggle`, `ZoneEnabler`, `CrateSpawnSequencer`, `RandomizeCrate`, `MobileEncounter`, `SpawnGroup`, `BaseGameController`, and `ZoneCheckpoint` are **not** in the official SDK package. Without Extended dummies, Unity cannot add them to a scene and will strip serialized references.
- Extended's package `SLZ.Marrow.asmdef` references `SLZ.Marrow.VoidLogic.Core` and `.Engine`, but the package ships neither; the MAINTAINED repo zip supplies `Plugins/Plugins/SLZ.Marrow.VoidLogic.{Core,Engine}.dll`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.asmdef:31-32] [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:40] [src: ext/Marrow-ExtendedSDK-MAINTAINED/Plugins/Plugins/]

## 2. UltEvents

### 2.1 Serialized shape

| Type | Serialized members | Meaning |
|---|---|---|
| `UltEventBase` | `_PersistentCalls : List<PersistentCall>` | inspector-authored calls, invoked in list order |
| `PersistentCall` | `_Target : UnityEngine.Object`, `_MethodName : string`, `_PersistentArguments : PersistentArgument[]` | one target member and its argument values |
| `PersistentArgument` | `_Type`, `_Int`, `_String`, `_X/_Y/_Z/_W`, `_Object` | literal, event parameter, or return-value link |
| `UltEvent` / `UltEvent<T…>` | `_DynamicCalls` (non-serialized) | runtime delegates added by code; never saved |

Sources: [src: Scripts/UltEvents/UltEvents/UltEventBase.cs:46] [src: Scripts/UltEvents/UltEvents/PersistentCall.cs:25-47] [src: Scripts/UltEvents/UltEvents/PersistentArgument.cs:10-77].

Invocation order per event: all persistent calls in order, then dynamic calls. `DynamicInvoke` caches parameters first, so a linked argument can reference an event parameter; each call's return value is added to a per-invocation cache, so a later call can consume it. [src: Scripts/UltEvents/UltEvents/UltEventBase.cs:186-226]

### 2.2 What can be a target

| Target | Serialized as | Notes |
|---|---|---|
| Instance method | `_Target` + method name | any access; `AnyAccessBindings` includes non-public |
| Static method | assembly-qualified declaring type + `.` + method name, `_Target = null` | renaming/moving the declaring type breaks resolution |
| Constructor | `_MethodName = "ctor"` | args resolved by parameter types; `_Target` ignored |
| Property getter/setter | picker selects the accessor | setter only if the property type is a supported native type; special-name/obsolete properties are hidden |
| Field | 1.2.1 only: `_MethodName` ends with `=` | reads with zero args; writes with one arg; **not understood by the game's older UltEvents** |

Method resolution uses `Type.GetMethod(name, AnyAccessBindings, null, parameterTypes, null)`. Changing an overload, parameter type, or method name leaves a null `Method`; invocation logs a warning and returns. Supported literal argument types are `bool`, `string`, `int`, enum-with-int, `float`, `Vector2/3/4`, `Quaternion`, `Color`, `Color32`, `Rect`, `UnityEngine.Object`, and subclasses. Arrays, lists, interfaces, and arbitrary structs are not supported as literals. [src: Scripts/UltEvents/UltEvents/PersistentCall.cs:57-94, 422-446] [src: Scripts/UltEvents/UltEvents.Editor/MethodSelectionMenu.cs:554-600]

Property selection is real in 1.2.0: the menu chooses the setter when the property type is supported, otherwise the getter. [src: Scripts/UltEvents/UltEvents.Editor/MethodSelectionMenu.cs:554-580]

### 2.3 Invocation semantics and pitfalls

- **One exception kills the rest of the event list.** `InvokePersistentCalls` iterates without a per-call `catch`; its `finally` only clears linked-value state. A missing scene object, a `NullReferenceException`, or a target exception stops all later calls. Split long event lists or make each call defensive.
- **Destroyed target:** `_Method.Invoke(_Target, …)` is called with a Unity object that may be destroyed; instance calls can throw `TargetException`/`NullReferenceException`. There is no skip-on-null guard. Disable/clear events when despawning actors.
- **Missing method:** logs `Attempted to Invoke a PersistentCall which couldn't find it's method` and returns `null`; the remaining calls continue. [src: Scripts/UltEvents/UltEvents/PersistentCall.cs:245-252]
- **One-shot:** no built-in flag. `onZoneEnterOneShot`/`InputRoseOneShot` are separate events with their own state.
- **`InputUpdated` is explicitly expensive:** it runs every callback on every value change. `InputHeld` runs every fixed tick while high. Prefer `InputRose`/`InputFell`/`InputRoseOneShot` on Quest. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/EventActuator.cs:19-29] [wiki: Fixtures.md]
- **Persistent vs dynamic:** delegates added at runtime go to `DynamicCalls` and are not serialized. The `+` operator adds persistent calls only in edit mode when the target is a `UnityEngine.Object`. [src: Scripts/UltEvents/UltEvents/UltEvent0.cs:90-110]
- **Delayed calls:** `DelayedUltEventHolder` starts a coroutine and uses `WaitForSeconds`, i.e. scaled time. Disabling/destroying the GameObject stops the coroutine and the event never fires. [src: Scripts/UltEvents/UltEvents/DelayedUltEventHolder.cs:13-56]
- **Conditional invoke:** 1.2.1 adds `UltEventHolder.InvokeIf(bool)`; the shipped 1.2.0-era holder does not have it. Do not wire it into runtime content for BONELAB 1.744. [local: packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk/Scripts/UltEvents/UltEvents/UltEventHolder.cs:42] [game: Il2CppUltEvents.dll › UltEventHolder]
- **Security filter:** 1.2.0's `PersistentCall` hardcodes blocked namespaces (`Oculus`, `Steamworks`, `System.Diagnostics`, `System.IO`, `System.Net`, `System.Runtime`, `System.Security`, `System.Xml`, `UnityEngine.Networking`, `UnityEngine.Windows`, `WebSocketSharp`) and types (`UnityEngine.Application`, `Microphone`, `WebCamTexture`, `WWW`). 1.2.1 moves this to `Blacklist` and blocks many more (`System.Linq`, `System.Reflection`, `System.Threading`, `UnityEngine.Events`, `Unity.Jobs`, etc.). [src: Scripts/UltEvents/UltEvents/PersistentCall.cs:255-285] [local: packages/sdk-1.2.1/com.stresslevelzero.marrow.sdk/Scripts/UltEvents/UltEvents/Blacklist.cs:10-120]
- **Version mismatch:** the shipped game's `Il2CppUltEvents.dll` contains the older event core and holders but no `Blacklist`, `Operators`, `Accessors`, `Reflectors`, `SimpleTimer`, `FloatHolder`/`BoolHolder`, or `InvokeIf`. 1.2.1-authored field calls or holder components will not bind at runtime in BONELAB 1.744. Keep runtime content to method calls and the classic holders; verify in game. [game: Il2CppUltEvents.dll type list] [INFERENCE: the game's `PersistentCall` has only `_MethodName` lookup, so a `Foo=` member name resolves to no method]

| Symptom | Cause | Fix |
|---|---|---|
| Later actions stop after one action | earlier call threw | split events; add null checks inside target methods; disable events on despawn |
| Event does nothing, console warning “couldn't find it's method” | renamed/removed method, changed overload, or static type moved | re-pick the method in the inspector |
| Static call stops working after rename | static calls store a fully qualified type name | re-pick after moving/renaming the class |
| Field write silently ignored in game | authored with 1.2.1 field access; game UltEvents has no field support | use a public method wrapper |
| One-shot fires again after reload | new scene instance / new component | persist the fact yourself (save key or code) |
| Delayed event never fires | object disabled/destroyed before delay, or time scale is 0 | keep holder active; use unscaled coroutine in code |

### 2.4 Designing a method surface for UltEvents

UltEvents is a reflector, not a compiler. Keep call targets boring. Snippets in this doc are compile-shaped; the game-assembly ones were not compiled in this wave.

```csharp
using UnityEngine;

public sealed class ArenaSignals : MonoBehaviour
{
    public int Score { get; private set; }
    public bool Running { get; private set; }

    // No overloads, no generics, primitive/UnityObject parameters only.
    public void StartRun() { Running = true; Score = 0; }
    public void AddScore(int amount) { if (Running) Score += amount; }
    public void StartWave(int index) { /* spawn wave */ }
    public void CompleteObjective(string id) { /* advance state */ }
    public void FailRun() { Running = false; }
}
```

Rules: public instance methods; one method name per action; avoid overloads; avoid `ref/out`, arrays, interfaces, and custom structs; make each method idempotent and never throw. If a value is a game type, take `UnityEngine.Object`/`GameObject` and resolve inside the method.

## 3. Zone events and circuits for multi-stage logic

### 3.1 Two buses

| Base | Components | Subscribes through | Events |
|---|---|---|---|
| `ZoneItem` | `ZoneEvents`, `ZoneLoadLevel`, `ZoneTriggerSource` | `_zone` (same GO or parent) | entity enter/exit; one-shot enters |
| `ZoneLinkItem` | `ZoneMusic`, `ZoneAmbience`, `ZoneCuller`, `ZoneChunkLoader`, `ZoneEnabler`, `CrateSpawnSequencer`, `ZoneLinkEvents` | `_zoneLink` | primary/secondary link enter/exit |

`ZoneLinkItem.EventTypes` is a `[Flags]` enum: `Primary = 1`, `Secondary = 2`, default both. A `ZoneMusic` on a `ZoneEvents` object does nothing because it subscribes to `ZoneLink`, not `Zone`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneItem.cs:8-25] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLinkItem.cs:7-28]

Primary = activator inside this link's own zone; secondary = activator inside a linked neighbor. The runtime keeps an `ActiveZoneStack` per activator and a `priority` on each link; nested/overlapping zones resolve by priority. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLink.cs:9-24] [game: Il2CppSLZ.Marrow.dll › ZoneLinkManager`2; ActiveZoneStack`1]

`ZoneEvents` fields: `onZoneEnter`, `onZoneEnterOneShot`, `onZoneExit` (`UltEvent<MarrowEntity>`), each with `activatorTags` inherited from `ZoneItem`. `ZoneLinkEvents` adds `onZoneLinkEnter`, `onZoneLinkEnterOneShot`, `onZoneLinkExit`, `onSecondaryZoneLinkEnter/Exit`, `onPrimaryZoneLinkEnter/Exit` (`UltEvent<MarrowEntity>`) and a `_hasZoneLinkEntered` flag. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneEvents.cs:10-23] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/ZoneLinkEvents.cs:9-41]

Wiring rule: put the component on the same GameObject as `Zone` + trigger (or a child that `Reset()` can find a parent `Zone` from). A missing `_zone`/`_zoneLink` silently produces no callbacks.

### 3.2 State primitives without code

| Primitive | Fields / calls | Behavior |
|---|---|---|
| Enable/disable objects | `GameObject.SetActive(bool)` via UltEvent | cheapest latch; disabling a `ZoneItem` unsubscribes it, enabling re-subscribes |
| `ZoneEnabler` | `_gameObjects : GameObject[]` | link-item helper that toggles objects on primary enter/exit [INFERENCE: from type/field and name] |
| `SpawnerToggle` | `shouldSpawn : bool`, `SpawnerEnabled(bool)` | gates a `CrateSpawner`; `SpawnGroup.useSpawnerToggle` consumes it [INFERENCE] |
| `CrateSpawnSequencer` | `initialDelay`, `spawnInterval`, `maxConcurrent`, `randomizeSpawner`, `crateSpawners`, `despawnAndReuseOldest`, `despawnCount`; `StartSpawning()`, `StopSpawning()` | timed wave emitter; tracks `spawnedPoolees` and `ISpawnListenable` callbacks |
| `RandomizeCrate` | `crates : SpawnableCrateReference[]`, `spawnOnStart`; `SelectRandomCrate()`, `SelectAndSpawnRandomCrate(bool)` | swaps a spawner's crate per spawn [INFERENCE] |
| `MobileEncounter` | `spawnOrder` (`PARALLEL`/`SERIES`), `spawnGroups : SpawnGroup[]`, `OnComplete : UltEvent`, `onGroupComplete : Action<SpawnGroup>` | staged NPC encounter; public `StartEncounter()`, `StopEncounter()`, `CompleteEncounter()`; `PauseEncounter()` is protected |
| `SpawnGroup` | `encounterProfile`, `maxAlive`, `maxDead`, `totalSpawn`, `initialGroupDelay`, `spawnInterval`, `despawnInterval`, `spawners : CrateSpawner[]`, `aiSettings : SpawnAISettings[]`, `onComplete : UltEvent`, `OnDeathEvent : UltEvent<AIBrain>` | one wave; `OnGroupSpawned/OnGroupComplete/OnCleanup` are plain `Action`s, not inspector-wireable |

Sources: [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/CrateSpawnSequencer.cs:54-101] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/RandomizeCrate.cs:32-35] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/SpawnerToggle.cs:7-22] [game: Assembly-CSharp.dll › SLZ.Marrow.Zones.MobileEncounter; SLZ.Marrow.AI.SpawnGroup]

`CrateSpawner.manualMode = true` opts out of zone-triggered auto-spawn; the game's `SpawnSpawnable()` is the actual entry point. In the SDK it throws, but at runtime it works. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:26-34, 62-66]

### 3.3 Circuit patterns

| Pattern | Wiring | Tuning |
|---|---|---|
| AND of N buttons | each `ButtonDecorator` (`Toggle`) → `MultiplyCircuit._input` | actuator high `.95`, low `.05` |
| OR of N buttons | each button → `AddCircuit._input` | high `.9`, low `.05` |
| Latch set/reset | `FlipflopCircuit._setInput`, `_resetInput` | `setThreshold = 1`, `resetThreshold = 1` |
| Multi-step response | `RemapCircuit._input` + `_remapCurve` | add keys; curve evaluated as `curve(input)` |
| Zone → circuit | game-only `ZoneCircuit` (`_externalCircuit`, `_sensorValue`; `OnPrimaryEnter/Exit`) | zone enter raises the sensor; output is consumed by an `ExternalCircuit` |

`EventActuator` thresholds are `lowThreshold = 0.05`, `highThreshold = 0.95`; `InputRose`/`InputFell` are edge events, `InputHeld` repeats while high, and `InputRoseOneShot` is first-rise-only via `_hasBeenHigh`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/EventActuator.cs:10-31]

Do **not** call the SDK `input`/`Value` properties: they log a hollow-method message and throw. Wire serialized fields in the inspector; in game-side code, use the runtime `SetInputs(...)`/actuator APIs. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/ValueCircuit.cs:11-18] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Circuits/EventActuator.cs:32-45]

`ZoneCircuit` is game-only and turns primary zone enter/exit into a circuit sensor. The SDK has no `ZoneCircuit`; authoring it requires Extended dummies. [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.Circuits.ZoneCircuit]

### 3.4 Multi-stage skeleton

```
[Zone A + ZoneEvents] --enter--> [CrateSpawnSequencer A].StartSpawning()
        |                                   |
        |                          (NPCs die, timer, or player reaches B)
        v                                   v
[Zone B + ZoneEvents] --enter--> StopSpawning(A); StartSpawning(B)
        |
        v
[Zone C / exit] --enter--> opens door; ZoneLoadLevel loads next level
```

For kill-gated progression, `SpawnGroup.onComplete` is an `UltEvent` and can call the next stage directly. `OnGroupComplete` is an `Action<SpawnGroup>` and cannot be wired in the inspector; use `onComplete` or `MobileEncounter.OnComplete`, or write a small code adapter. [game: Assembly-CSharp.dll › SLZ.Marrow.AI.SpawnGroup; SLZ.Marrow.Zones.MobileEncounter]

## 4. VoidLogic

### 4.1 Assemblies and evaluation

| Assembly | Contents |
|---|---|
| `SLZ.Marrow.VoidLogic.Core.dll` | `IVoidLogicNode`, `IVoidLogicSink`, `IVoidLogicSource`, `IVoidLogicSensor`, `IVoidLogicActuator`, `NodeState`, `PortInfo`, `PortMetadata`, `InputPortReference`, `OutputPortReference`, `VoidLogicSubgraph`, `VL` |
| `SLZ.Marrow.VoidLogic.Engine.dll` | `VoidLogicManager`, `GraphUpdate` |
| `SLZ.Marrow.dll` (`SLZ.Marrow.VoidLogic`) | concrete nodes, `PowerSource`, `EventAdapter`, `MaterialSwitcher`, `TextAdapter`, joints, `DamageVolume`, `ZoneTriggerNode`, `VoidLogicSpawn*` |
| `SLZ.Marrow.dll` (`SLZ.Marrow.Zones`) | `ZoneTriggerSource` (`ZoneItem` + source), `ZoneCircuit` (legacy circuits) |

`VoidLogicManager.Update()` drains add/remove and input queues, then calculates subgraphs in reverse dependency order and fills node/graph state. Method names in the game expose the pipeline: `_drainUpdateQueue`, `_step1_FlushPendingAddRemovesToWorkingSet`, `_step2_FlushInputUpdateQueueToWorkingSet`, `_step3a_CalculateSubgraphsFromWorkingSet`, `_step3b_OrderSubgraphNodesInReverseDependencyOrder`, `_step4_FillNodeAndGraphStates`. [game: Il2CppSLZ.Marrow.VoidLogic.Engine.dll › VoidLogicManager] [game: Il2CppSLZ.Marrow.VoidLogic.Core.dll]

| Axis | Legacy Circuits (`SLZ.Marrow.Circuits`) | VoidLogic (`SLZ.Marrow.VoidLogic`) |
|---|---|---|
| Graph representation | serialized `Circuit` references (`_input`, `_inputs`) | typed ports (`PortMetadata`) + `_previousConnections` edges |
| Evaluation | game circuit graph, fixed timestep | `VoidLogicManager` time-sliced steps over subgraphs |
| Signal model | float values; fixtures ~0..1 | float values per port, with inline constants |
| State | `FlipflopCircuit` only | counter, memory, toggle, ratchet, sequencer, edge detectors |
| Sensors | circuit sockets, `ZoneCircuit`, game-only hinge/slider sensors | button/lever/slider, zone trigger source, transform sensor |
| Authoring | SDK inspectors + fixture decorators | game-only; Extended dummies; no official graph editor |
| Status | shipped and stable | newer; several nodes `AlphaSupported`/`BetaSupported` |

### 4.2 Data model

| Type | Fields / methods | Meaning |
|---|---|---|
| `NodeState` | `data[32]`, `Initialized`, `Enabled`, `GetValueF(uint)`, `SetValueF(uint,float)`, `SetValueF(float)`, `CopyValueToPreviousValueF()`, `CopyValueToPreviousValueAndSetF(float)`, `DistanceFromValueToPreviousValueF()` | per-node inline state; values by port index; previous value supports edge detection |
| `PortInfo` | `Name`, `Plural`, `Width` | one port descriptor |
| `PortMetadata` | `InputPropertyName`, `InputPropertyArrayName`, `InputIsArray`, `Inputs`, `Outputs` | node's declared ports |
| `OutputPortReference` | `NodeMb`, `Index`, `UseInlinePower`, `InlinePowerValue`, `Source`, `Node` | source endpoint; can carry a constant instead of a node |
| `InputPortReference` | `NodeMb`, `Index` | sink endpoint |
| `VoidLogicSubgraph` | `subgraphEnabled`, `valid`, `dirty`, `nodes/sensors/sources/actuators`, `cachedStates`, `_node2Index`; `ProcessSubgraph()`, `EnableNode(MonoBehaviour)`, `DisableMode(MonoBehaviour)` | evaluation group |

`NodeState` is a 32-byte inline buffer plus `_initialized`/`_enabled` flags; it is not a normal C# object graph. `OutputPortReference` is serializable and stores the source `MonoBehaviour` plus port index, so editor wiring survives as a direct scene reference. [game: Il2CppSLZ.Marrow.VoidLogic.Core.dll › NodeState; OutputPortReference; PortMetadata]

### 4.3 Node catalog

| Node | Kind | Tunables / fields | Notes |
|---|---|---|---|
| `PowerSource` | source | `_value` | constant source; `OutputValue` property |
| `ButtonNode` | sensor/actuator | `_lowThreshold`, `_highThreshold`, `_joint`, `_endTransform`, `_pressClips`, `_depressClips`, `_ignoreColliders`, `_buttonShaftCollider` | physical button drives a value |
| `ToggleButtonNode : ButtonNode` | sensor | `_multiplier` | latches button state [INFERENCE: from name/field] |
| `LeverNode` | sensor/actuator | `_curve`, `_steps`, `_leverRigidBody`, `_servo`, `_interactableHost`, `force_Spring/Damper/Max` | free/momentary/stepped lever |
| `SliderNode` | sensor/actuator | `_curve`, `_steps`, `_sliderConfigurableJoint`, `_interactableHost`, `force_Spring/Damper` | free/momentary/stepped slider |
| `AddNode` / `SubtractNode` / `MultiplyNode` / `DivideNode` / `MinNode` / `MaxNode` | math | — | float math |
| `RemapNode` | math | `_remapCurve` | curve mapping |
| `PassthroughNode` | gate | `_cutoff`; `Toggle()`, `TurnOn()`, `TurnOff()` | cut or pass signal |
| `CounterNode` | state | `Value`, `Min`, `Max`; increment/decrement/reset `EdgeDetector`s | integer counter |
| `MemoryNode` | state | `Value`; store/clear `EdgeDetector`s | stores a float on an edge |
| `ToggleNode` | state | `Value`; set/reset `EdgeDetector`s | boolean latch |
| `RatchetNode` | state | `lowThreshold`, `_maximumValueEverReached`; `ResetRatchet()` | only increases [INFERENCE: from field/name] |
| `SequencerNode` | state/time | `Sequence : AnimationCurve`, `RealTime`, `TimeScale`, `Loop`, `ResetTimeOnSequenceCompletion`, start/reset `EdgeDetector`s | animation-curve timer/output |
| `EdgeDetector` | helper | `HighThreshold`, `LowThreshold`, `TriggerBehavior`, `MaximumRepeatRate`; ctor defaults `(0.05, 0.95, OnRisingEdge, 60)` | edge/hold/repeat filtering |
| `EqualNode` / `GreaterThanNode` / `GreaterThanEqualNode` / `LessThanNode` / `LessThanEqualNode` | compare | `_tolerance` | float comparison |
| `XorNode` | logic | — | odd number of active inputs |
| `EventAdapter` | sink/actuator | `_previousConnection`, `lowThreshold`, `highThreshold`; `InputUpdated/Rose/Held/Fell/RoseOneShot : UltEvent<EventAdapter, IVoidLogicSource, float>` | VoidLogic→UltEvents bridge |
| `MaterialSwitcher` | sink | `_previousConnection`, `_renderers`, `_materialIndex`, `_offMat`, `_onMat`, low/high | material swap |
| `TextAdapter` | sink | `_previousConnection`, `tmp : TextMeshPro`, `labelText`, `emptyText` | number/label display |
| `DamageVolume` | sink | damage fields (see Extended dummy) | applies damage from logic |
| `LegacySoundPlayer`, `ToneGenerator` | sink | audio fields | sound output |
| `LinearJoint`, `RotatingJoint` | actuator | joint fields | drives joints |
| `ZoneTriggerSource` | zone source | `_triggerBehavior`, `_count`, `_blockIncrement`, `_blockDecrement` | zone occupancy → logic |
| `ZoneTriggerNode` | deprecated zone source | `_zone`, four `UltEvent`s, `logicMultiplier`, `_previousConnections` | replaced by `ZoneTriggerSource`; still in game |
| `VoidLogicSpawnInput` / `Output` / `Import` / `Export` | spawn bridge | `_previousConnection` | carries logic across spawned objects |
| `ZoneBodyTrigger` | sink/source | `_zone`, `aggregator`, four `UltEvent`s | `Unsupported` (“Not (yet?) supported”) |

Sources: [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VoidLogic/BaseNode.cs:8] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VoidLogic/CounterNode.cs:9] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VoidLogic/SequencerNode.cs:9] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VoidLogic/EventAdapter.cs:11] [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.VoidLogic.*] [game: Il2CppSLZ.Marrow.VoidLogic.Core.dll]

`TriggerBehavior` enum: `DontTrigger`, `OnValue`, `OnRisingEdge`, `OnFallingEdge`, `OnRisingAndFallingEdge`; `EdgeType`: `NotAnEdge`, `RisingEdge`, `FallingEdge`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VoidLogic/TriggerBehavior.cs:5-11] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VoidLogic/EdgeType.cs:5-9]

### 4.4 Zone bridges

`ZoneTriggerSource : ZoneItem` (Beta) is the supported bridge. It increments/decrements `_count` on enter/exit and exposes one output. `TriggerBehavior` is documented in the inspector as:

| Value | Behavior |
|---|---|
| `Always` | enter and exit |
| `Once` | enter and exit, once |
| `Pinned` | enter pins the output “on” |

`_blockIncrement`/`_blockDecrement` are read-only runtime flags. Exact output scaling (count vs binary) is not exposed by IL2CPP; treat the output as an occupancy signal and verify in game. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/ZoneTriggerSource.cs:82-110] [INFERENCE: on scaling]

`ZoneTriggerNode` is the older bridge: it has `_zone`, `_previousConnections`, four `UltEvent`s (`OnBodyTriggerEnter/Exit`, `OnEntityTriggerEnter/Exit`), and `logicMultiplier`. It is marked `Deprecated` and `[AddComponentMenu(null)]`; do not use it for new content. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/ZoneTriggerNode.cs:14-143]

### 4.5 Authoring constraints

1. **No official authoring UI.** Neither SDK 1.2.0/1.2.1 nor Backlot 1.2.0/standalone contains VoidLogic node inspectors or a graph editor. The game's own editor tools are not shipped. The practical authoring route is Extended MAINTAINED: git package for node dummy scripts + repo zip for `SLZ.Marrow.VoidLogic.Core/Engine.dll`. [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:40-52] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.asmdef:31-32]
2. **Wiring is serialized, not visual.** Each input is an element of `_previousConnections : OutputPortReference[]` on `BaseNode`; array order is the input port index. `OutputPortReference` supports `UseInlinePower` + `InlinePowerValue` for constants. Port names come from `PortMetadata`; the interop dump does not expose the literal strings, so port order/names below the first input are [UNVERIFIED]. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VoidLogic/BaseNode.cs:102-115] [game: Il2CppSLZ.Marrow.VoidLogic.Core.dll › OutputPortReference]
3. **Runtime wiring API:** `VL.UpdateConnection(InputPortReference to, OutputPortReference from)` and `VL.UpdateConnection(IVoidLogicSink sink, uint inputIndex, OutputPortReference from)`; `VL.AddNode/RemoveNode/EnableNode/DisableNode`; `VL.GetValue(port)`, `VL.TryGetValue`, `VL.State(source)`. Use these for code-driven assembly instead of reflecting into `_previousConnections`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VoidLogic/VL.cs:9-53]
4. **No edit-mode simulation.** `NotUsedInEditModeAttribute` and the manager's runtime-only pipeline mean nodes do not evaluate in Unity Play mode until a level/subgraph is initialized by the game. Test in BONELAB. [game: Il2CppSLZ.Marrow.VoidLogic.Core.dll › NotUsedInEditModeAttribute]
5. **Subgraph membership is automatic-ish.** `VoidLogicSubgraph` holds node/sensor/source/actuator arrays and `cachedStates`; the manager keeps `_node2Subgraph` and invalidates dirty graphs. If a node is added at runtime, call `VL.AddNode`/`VL.UpdateConnection` (or mark the subgraph dirty) rather than only setting `_previousConnections`. [game: Il2CppSLZ.Marrow.VoidLogic.Core.dll › VoidLogicSubgraph] [INFERENCE: on required dirty/update call]
6. **Cross-prefab edges belong in a Blueprint.** Scene references into a spawned prefab cannot survive instantiation; use `VoidLogicConnection.edges` with `spawnableIndex`/`spawnableKey` + `portIndex`, or `VoidLogicSpawnInput/Output`.

## 5. Blueprints, BillOfMaterials, SpawnData

| Type | Members | Role |
|---|---|---|
| `Blueprint : DataCard` | `spawnables : SpawnData[]`, `voidLogicConnection : VoidLogicConnection` | assembly recipe; warehouse DataCard |
| `SpawnData` (struct) | `crateRef : SpawnableCrateReference`, `transform : SimpleTransform` | one spawned crate and local pose |
| `BlueprintSpawner : MonoBehaviour` | `Blueprint` property, `ShouldSpawn : Func<bool>`, `SpawnBlueprint(bool ignoreCondition = false)`, `SpawnBlueprintAsync(bool)` (private `DoSpawn`/`DoRestore` are not API) | instantiates the list under a parent GameObject |
| `BillOfMaterials : MonoBehaviour, IBillOfMaterials` | `Components : KeyedComponents`, `AllComponents : Dictionary<string,Component>`, explicit `IBillOfMaterials.Resolve(string)` | named component lookup on a spawned object; cast to the interface to call `Resolve` |
| `KeyedComponents : SerializableDictionary<string,Component>` | key→component | inspector-editable BOM |
| `VoidLogicConnection : IConnection` | `edges : VoidLogicEdge[]`; `Restore(BlueprintSpawner, (SpawnData,Poolee)[], Dictionary<Poolee,IBillOfMaterials>)` | reconnects edges after all spawns |
| `VoidLogicEdge` | `from`, `to : VoidLogicPort` | one edge |
| `VoidLogicPort` | `spawnableIndex`, `spawnableKey`, `portIndex`, `useInlinePower`, `inlinePowerValue` | endpoint address across spawned objects |

Sources: [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/Blueprint.cs:17-19] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/SpawnData.cs:8-12] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/BlueprintSpawner.cs:52-75] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/BillOfMaterials.cs:8-18] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/VoidLogicPort.cs:8-16]

Flow (from signatures; exact order is [INFERENCE]):

```
BlueprintSpawner.SpawnBlueprintAsync
  └─ for each SpawnData: AssetSpawner spawns crateRef at transform -> (SpawnData, Poolee)
       └─ parent GO collects spawned objects; BOM cache built from each Poolee's BillOfMaterials
  └─ voidLogicConnection.Restore(spawner, spawns, bomCache)
       └─ each VoidLogicEdge resolves from/to port:
            spawnableIndex or spawnableKey -> spawned object
            portIndex -> OutputPortReference/InputPortReference
            useInlinePower -> constant source
```

Authoring facts:

- `Blueprint` is a `DataCard`, so it lives in a pallet and is packed; it has no `[CreateAssetMenu]`. Create it with `DataCard.CreateDataCard<Blueprint>(pallet, title)` or an editor script calling `ScriptableObject.CreateInstance<Blueprint>()`, then add it to the pallet's `DataCards` and save the asset. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCard.cs:122-144]
- The official SDK has no `Blueprint` type, so a project without Extended dummies cannot create or reference one. The game and Extended both have it. [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.Blueprints.Blueprint] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/Blueprint.cs:6]
- `ShouldSpawn` is a `Func<bool>` field, not a Unity-serialized event; set it from code before calling `SpawnBlueprint()`. A null `ShouldSpawn` must be handled by `ignoreCondition = true` or by assigning it. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/BlueprintSpawner.cs:75] [INFERENCE: `Awake`/`SpawnBlueprint` condition check]
- Spawned poolees are parented under a generated parent GO [INFERENCE: async state field _parentGO_5__2]; despawn/restore uses `Poolee`. Blueprint spawning is async and pool-backed; do not assume all objects exist on the same frame as the call.
- `VoidLogicPort.spawnableIndex` is positional. Removing/reordering `spawnables` silently rewires edges to the wrong object; prefer stable `spawnableKey` values where possible.

## 6. Game modes

### 6.1 What the game ships

| Type | Relevant members | Use |
|---|---|---|
| `BaseGameController` | `GameMode {LINEAR, ARENA, TIME_TRIAL}`, `TimerMode {COUNT_UP, COUNT_DOWN, REALTIME, COUNT_UP_REALTIME}`, `EndMode {LOAD_NEXT, RELOAD_CURRENT, NONE, EXPLICIT}`, `LevelKey`, `gameMode`, `timerMode`, `maxTime`, `timerValue`, `score`, `enemiesKilled`, `totalEnemiesKilled`, `isSessionOngoing`, `onSessionBegin/End : UnityEvent`, `sessionBegin/End : UltEvent`; `BeginSession`, `EndSession`, `SubmitScoreByType`, `LOADNEXTLEVEL`, `RELOADCURRENTLEVEL` | campaign game-mode controller; a reference implementation, not a mod-level API |
| `Arena_GameController : BaseGameController` | objective events (`ObjectiveInitiated/Completed/Failed`, `OnSaveReady`, `OnStackCompletion`), spawner lists, wave/profile logic | campaign Arena; depends on Arena data/profile types |
| `TimeTrial_GameController` | kill-count/time-trial state, ammo counts | campaign time trial |
| `Linear_GameController` | linear level flow | campaign linear levels |
| `GenGameControl_Trigger` | `disableOnTrigger`, `ignoreEnemies`, `OnPlayerEnter/Exit`, `OnNPCEnter/Exit` (UnityEvents), `OnNPC_ProxyEnter/Exit` (Actions) | generic campaign trigger; use `ZoneEvents` for new content |
| `BonelabInternalGameControl : BonelabGameControl` | `NextCampaignLevel`, `Unlocks`, `LevelComplete()`, `LevelCompleteWithDelayAsync(TimeSpan)`, `JustJumpToLevel(LevelCrateReference)` | campaign completion/unlocks |
| `LevelCompletion` | `LevelKey`, `SaveWrite()` | writes level completion save data |
| `ZoneCheckpoint : ZoneLinkItem` | `onlySetOnce`, `setOnEnter`, `setOnExit`, `_hasSetOnce`; `SetCheckpoint()`, `OnPrimaryEnter/Exit` | checkpoint capture; needs campaign level flow to persist [INFERENCE] |

Sources: [game: Assembly-CSharp.dll › SLZ.Bonelab.BaseGameController; Arena_GameController; TimeTrial_GameController; Linear_GameController; GenGameControl_Trigger; BonelabInternalGameControl; LevelCompletion; ZoneCheckpoint] [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/SLZ/Bonelab/ZoneCheckpoint.cs:5-24]

Do not drop `BaseGameController`/`Arena_GameController` into a custom level and assume campaign behavior: their fields reference campaign profiles, `Arena_DataManager`, unlock lists, and level-flow controls that a mod level does not provide. Use them as a design reference or subclass them only in a code mod with the same dependencies. [INFERENCE]

### 6.2 Content-only vs code mod vs Fusion

| Approach | What runs | Can do | Cannot do |
|---|---|---|---|
| Content-only | zones, spawners, circuits, UltEvents, Blueprints | waves, gates, locks, doors, ambience, level transitions, simple counters (VoidLogic) | reliable score/round persistence, complex validation, custom UI, network authority |
| Code mod (single-player) | your MonoBehaviour(s) in a MelonLoader DLL | score, timers, objectives, validation, save keys, scene load/reload, spawning | ship code in a pallet; assume Editor Play mode |
| Content + code mod | prefabs with game components + your runtime behaviour | hybrid: content-authored waves, code-owned rules | code must find components by type/name; versioning |
| Content + Fusion | Fusion `Gamemode`/`ScoreKeeper`/`TeamManager` + content markers | multiplayer rounds, teams, scores, catchup | no dedicated server; all peers need the pallet/module |

### 6.3 Hooks by game-mode concern

| Concern | Hook / API | Owner |
|---|---|---|
| Objective started | `ZoneEvents.onZoneEnterOneShot`, `MobileEncounter.StartEncounter`, `GamemodeManager.StartGamemode` | content or Fusion host |
| Objective completed | `SpawnGroup.onComplete`, `MobileEncounter.OnComplete`, `GamemodeManager.StopGamemode` | content/host |
| Score | `ScoreKeeper<T>.AddScore/SetScore` (Fusion metadata) or your own int | host/authority |
| Timer | `SequencerNode` (VoidLogic), coroutine, Fusion `GamemodeManager.StartTimer` property/ready timer | host for multiplayer |
| Win | `ZoneLoadLevel`, `SceneStreamer.Load`, `LevelCompletion.SaveWrite`, `GamemodeManager.StopGamemode` | content/host |
| Lose | `SceneStreamer.Reload`, `Player_Health.OnPlayerDeath`, `GamemodeManager.StopGamemode` | content/code/host |
| Respawn | `ZoneCheckpoint.SetCheckpoint`, `ResumePoint`, custom transform respawn | game save flow or code |
| Persist progress | `LevelState` via `ProgressionHelper`, `ZoneCheckpoint`, custom JSON | game save or code |

`ZoneLoadLevel : ZoneItem` has `level : LevelCrateReference`, `loadScreenLevelOverride : LevelCrateReference`, and `OnLevelSwitch : UnityAction`; it fires on zone enter only, so use a dedicated exit volume (or `SceneStreamer.Load` from code) for win transitions. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLoadLevel.cs:9-15]

Fusion specifics: `GamemodeManager.SelectGamemode/StartGamemode/StopGamemode/ReadyGamemode` are host-gated by `NetworkInfo.IsHost`; `Gamemode.Metadata` writes are host-only and replicated; `ScoreKeeper<T>` stores scores in `NetworkMetadata` and is cleared when the gamemode is deselected/changed. [game: LabFusion.dll 1.14.3 › LabFusion.SDK.Gamemodes.Gamemode; GamemodeManager; ScoreKeeper`1]

### 6.4 Minimal round state machine

```
IDLE --host Select/Ready--> READY --ready timer or StartGamemode--> RUNNING
RUNNING --objective complete--> WON --StopGamemode--> IDLE
RUNNING --player death/timeout--> LOST --StopGamemode/Reload--> IDLE
```

Guard every transition: check `IsStarted`/`IsReady`, check the caller is host, and make `Stop` idempotent. For content-only, replace `READY` with a start trigger and `WON` with an exit zone; do not fake score persistence.

## 7. Recipes

### 7.1 Three-stage encounter (content-only)

| Stage | Components | Wiring |
|---|---|---|
| 1 | `MobileEncounter` 1, `spawnOrder=SERIES`, one `SpawnGroup` (2–4 NPCs), `maxAlive` 4, `totalSpawn` 6 | `ZoneEvents A.onZoneEnterOneShot` → `encounter1.StartEncounter()` |
| 2 | `MobileEncounter` 2 on an inactive GameObject, one `SpawnGroup` (4–6 NPCs) | `encounter1.OnComplete` → `stage2.SetActive(true)`; its `Start()` starts the encounter [INFERENCE]. If it does not, add a `ZoneEvents B.onZoneEnterOneShot` → `encounter2.StartEncounter()` after activation. |
| 3 | `MobileEncounter` 3 with boss `SpawnGroup` (`maxAlive=1`, `totalSpawn=1`) | `encounter2.OnComplete` → `stage3.SetActive(true)` (same start caveat); `encounter3.OnComplete` → open exit door / enable `ZoneLoadLevel` |

Requirements: each `SpawnGroup.spawners` is a `CrateSpawner[]` with `manualMode=true`; `aiSettings` must be non-empty; `spawnOrder=SERIES` makes groups wait. `OnComplete` is an `UltEvent`, so it is inspector-wireable; `OnGroupComplete` is not. Verify stage transitions by watching `spawnedPoolees`/NPC count and by loading the level twice.

### 7.2 Blueprint-assembled prop rack

| Step | Action |
|---|---|
| 1 | Create a `Blueprint` DataCard in the working pallet with `DataCard.CreateDataCard<Blueprint>(pallet, "Rack")` (editor script; no Create menu). |
| 2 | Add `SpawnData` entries for base, shelf, and props; set `crateRef` and `transform` (local pose relative to the spawner). |
| 3 | Put `BillOfMaterials` on prefabs that need cross-references; key each component (`"door"`, `"lamp"`, `"logic"`). |
| 4 | Add `VoidLogicConnection.edges` describing `from`/`to` `VoidLogicPort`s: `spawnableIndex` (or `spawnableKey`), `portIndex`, optional inline power. |
| 5 | Place a `BlueprintSpawner` in the level, assign the Blueprint, and call `SpawnBlueprint(true)` (`ignoreCondition`) from a `ZoneEvents` one-shot or `UltEventHolder` so a null `ShouldSpawn` does not block it. |

Verify: all spawnables appear under one parent; BOM `((IBillOfMaterials)bom).Resolve("door")` returns the expected component; edges connect after all spawns (not before); changing the order of `spawnables` does not silently miswire (`spawnableKey` preferred).

### 7.3 Code-locked door

**Simple, order-insensitive (legacy circuits):**

| Component | Values |
|---|---|
| 4 buttons | `ButtonDecorator.buttonMode = Toggle` |
| `MultiplyCircuit` | `_input = [button1..button4]` |
| `EventActuator` | `_input = multiply`, high `.95`, low `.05` |
| Door blocker | `InputRose` → `blocker.SetActive(false)`; `InputFell` → `blocker.SetActive(true)` |
| Indicator | optional `MaterialSwitchActuator` on the same input |

**Ordered keypad (VoidLogic):** use `ButtonNode`/`ToggleButtonNode` sources → `CounterNode` increments; `EqualNode` compares the counter to 1/2/3; a `MultiplyNode` gates each next button with the matching `EqualNode` result so only the expected key advances the counter; a wrong key resets the counter via the reset edge. `EventAdapter.InputRose` at the final count opens the door. Exact port order/names are [UNVERIFIED]; verify each gate in game, and prefer code if the sequence must be robust against rapid/duplicate inputs.

```csharp
// Runtime assembly escape hatch; requires VoidLogic assemblies referenced by the mod.
public static void Wire(IVoidLogicSink sink, uint input, OutputPortReference source)
    => VL.UpdateConnection(sink, input, source);
```

**Recommended for production:** a small code `Keypad` with an int index, a `string code`, `Press(int digit)`, `Reset()`, and a `UnityEvent`/public `Unlock()`; this avoids VoidLogic port-order uncertainty and is testable. [INFERENCE]

### 7.4 Timed defense

| Concern | Setup |
|---|---|
| Wave emission | `CrateSpawnSequencer` on a `ZoneLinkItem`: `initialDelay=5`, `spawnInterval=8`, `maxConcurrent=6`, `crateSpawners=[...]`; `StartSpawning()` from the start zone; `StopSpawning()` from the end zone/timeout |
| Timer | `SequencerNode` with a linear `AnimationCurve` from 1→0 over 120 s, `Loop=false`, `TimeScale=1`, `RealTime=true`; feed `EventAdapter` low/high `.05/.95`; `InputFell` = time expired; `StartEdgeDetector` must be pulsed if the sequence does not auto-start [INFERENCE] |
| Win | `EventAdapter.InputFell` → `exitDoor.SetActive(false)` or `ZoneLoadLevel` trigger enable; or `MobileEncounter.OnComplete` |
| Lose | `Player_Health.OnPlayerDeath` (code) → `SceneStreamer.Reload()`; or a fail trigger/`ZoneLoadLevel` to a retry level |
| HUD | `TextAdapter` on the sequencer output (0–1) for a countdown bar/number |

`CrateSpawnSequencer` tracks spawned poolees and supports `despawnAndReuseOldest`/`despawnCount` to cap memory. Always set `maxConcurrent`; an uncapped emitter plus NPC AI is the fastest way to miss Quest frame time. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/CrateSpawnSequencer.cs:54-86] [game: Il2CppSLZ.Marrow.VoidLogic.Engine.dll › VoidLogicManager]

### 7.5 Checkpointed arena

| Step | Action |
|---|---|
| 1 | Create a checkpoint volume: `Zone` + `ZoneLink` + `ZoneCheckpoint`; `onlySetOnce=true`, `setOnEnter=true` |
| 2 | If the level has a campaign-style controller, add a `ResumePoint` to its `ProgressionPoint` list with `spawnLocation`, `checkpoint`, `enableObjects`/`disableObjects` |
| 3 | For a custom level without a campaign controller, add a code `ArenaCheckpoint` that stores the player's `RigManager` transform and respawns it on death; optionally call `ZoneCheckpoint.SetCheckpoint()` only if a compatible flow manager exists [INFERENCE: SetCheckpoint depends on level flow] |
| 4 | Persist a stage index with `ProgressionHelper`/`LevelState` using namespaced keys; never rewrite `progress`/`completed` |

```csharp
using BoneLib;              // Player.RigManager
using Il2CppSLZ.Marrow;
using UnityEngine;

public sealed class ArenaCheckpoint : MonoBehaviour
{
    public Transform respawnPoint;
    private Vector3 _pos;
    private Quaternion _rot;

    public void Capture()
    {
        var rig = Player.RigManager;
        if (rig == null) return;
        if (respawnPoint != null)
        {
            _pos = respawnPoint.position;
            _rot = respawnPoint.rotation;
        }
        else
        {
            _pos = rig.transform.position;
            _rot = rig.transform.rotation;
        }
    }

    public void Respawn()
    {
        var rig = Player.RigManager;
        if (rig == null) return;
        rig.transform.SetPositionAndRotation(_pos, _rot);
    }
}
```

Verify: die after checkpoint → respawn at the stored transform, not the level start; reload the save → the stage index survives; `onlySetOnce` prevents repeated checkpoint writes while standing in the volume.

### 7.6 Custom game-mode skeleton (code mod)

Compile-shaped, not compiled in this wave. It targets the shipped IL2CPP assemblies, not the SDK facsimile.

```csharp
using System.Collections;
using Il2CppSLZ.Marrow;
using Il2CppSLZ.Marrow.SceneStreaming;
using Il2CppSLZ.Marrow.Warehouse;
using UnityEngine;

public sealed class ArenaMode : MonoBehaviour
{
    public CrateSpawner[] waveSpawners;       // manualMode = true
    public LevelCrateReference nextLevel;     // optional win target
    public ZoneCheckpoint checkpoint;         // optional campaign checkpoint
    public float waveSeconds = 60f;
    public int scorePerKill = 10;

    private int _wave, _score;
    private bool _running;
    private float _timeLeft;

    public void StartRun()
    {
        if (_running) return;
        _running = true; _wave = 0; _score = 0;
        StartCoroutine(WaveTimer());
        StartWave(0);
    }

    public void StartWave(int index)
    {
        if (!_running || index < 0 || index >= waveSpawners.Length) return;
        _wave = index; _timeLeft = waveSeconds;
        waveSpawners[index].SpawnSpawnable();
    }

    // Wire from SpawnGroup.OnDeathEvent (no-arg-compatible wrapper) or your own hook.
    public void NotifyKill() { if (_running) _score += scorePerKill; }

    public void AddScore(int amount) { if (_running) _score += amount; }

    public void CompleteRun()
    {
        if (!_running) return;
        _running = false; StopAllCoroutines();
        if (nextLevel != null) SceneStreamer.Load(nextLevel, null);
    }

    public void FailRun()
    {
        if (!_running) return;
        _running = false; StopAllCoroutines();
        SceneStreamer.Reload();
    }

    private IEnumerator WaveTimer()
    {
        while (_running)
        {
            _timeLeft -= Time.deltaTime;
            if (_timeLeft <= 0f) { FailRun(); yield break; }
            yield return null;
        }
    }

    private void OnEnable() { Player_Health.OnPlayerDeath += OnPlayerDeath; }
    private void OnDisable() { Player_Health.OnPlayerDeath -= OnPlayerDeath; }
    private void OnPlayerDeath() { FailRun(); }
}
```

`SpawnSpawnable()` is hollow in the SDK but implemented by the game; `SceneStreamer.Load(LevelCrateReference, LevelCrateReference)` and `Reload()` are game statics. Compile against `Il2Cpp*` assemblies, not the SDK. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:62-66] [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.SceneStreaming.SceneStreamer]

For multiplayer, do not port this MonoBehaviour to run on every client. Subclass `LabFusion.SDK.Gamemodes.Gamemode`, keep `_score`/`_wave` in `NetworkMetadata` or `ScoreKeeper<T>`, call `GamemodeManager.StartGamemode/StopGamemode` only on the host, and reset per-level caches in `OnLevelReady`/`OnMainSceneInitialized`. `[game: LabFusion.dll 1.14.3 › Gamemode; GamemodeManager; PlayerScoreKeeper]`

## 8. Multiplayer and Quest implications

| Area | Multiplayer | Quest |
|---|---|---|
| Zone events / UltEvents | fire locally on every client; a door opened by a local zone event is not synced | cheap on edges; avoid per-frame `InputUpdated`/`InputHeld` |
| `CrateSpawner` | Fusion patches spawn/despawn; requires ownership or level host; `Desyncer` opts out | cap concurrent NPCs/props; use `manualMode` for staged spawns |
| VoidLogic | local only; no network replication | fixed-update graph cost; keep subgraphs small; no per-frame sensor spam |
| Score/timer/round | host-authoritative via Fusion `Gamemode`/metadata; late joiners need catchup | timer HUD via `TextAdapter`/TMP, not per-frame string alloc |
| Level transition | host broadcasts `LevelLoadMessage`; all clients need the level pallet | stream chunks; bake lighting; no realtime shadows in Quest preset |
| Save/progression | host/client save state is local; do not treat a client's progress as authoritative | avoid `LevelState` writes every frame; debounce saves |

Quest numbers from `23-quest-build-performance.md`: 72 FPS = 13.9 ms/frame; Quest preset has no shadow maps, MSAA 1x, render scale 1.0, 3 additional lights/object; memory limits 4.4 GiB (Quest 2/Pro) / 5.75 GiB (Quest 3). Static batching only covers marked static renderers; skinned NPCs and spawned props dominate. [local: C:/Users/<USER>/Bonerlabs/Library/PackageCache/com.unity.render-pipelines.universal@8148.0.7-4/Presets/QualitySettings/PipelineAsset - Quest.asset:27-59] [web: https://developers.meta.com/horizon/documentation/native/android/po-perf-opt-mobile]

## 9. Failure modes

| Symptom | Likely cause | Fix |
|---|---|---|
| UltEvent action list stops midway | one target threw (missing object/exception) | split events; null-check; clear events on despawn |
| Event fires but nothing happens | method renamed/overload changed; static type moved; skipped component | re-pick target; check console warning |
| One-shot event never fires again | `_hasZoneEntered`/`_hasZoneLinkEntered` is sticky | use normal enter or reset state in code |
| Zone event never fires | no trigger collider, wrong layer (29), missing `_zone`, activator tags exclude player | fix hierarchy/layer; assign `_zone`; add Player tag |
| Circuit output stuck | actuator `_input` null; decorator not on spawner; spawned prefab lacks controller | assign reference; verify prefab; test in game |
| Counter never increments | no edge on input (steady high); wrong port order; subgraph not initialized | feed edges; verify ports in game; call `VL.AddNode`/dirty subgraph |
| Blueprint edges wrong after edit | `spawnableIndex` shifted when list reordered | use stable `spawnableKey`; recheck ports |
| Blueprint spawns nothing | `ShouldSpawn` false/null; blueprint not assigned; crates missing from warehouse | assign Blueprint; set `ShouldSpawn`; verify pallet |
| Arena stage never advances | `OnGroupComplete` (Action) used instead of `onComplete`/`OnComplete` | wire the UltEvent; or add a code adapter |
| Quest frame time collapses during waves | uncapped `maxConcurrent`/`maxAlive`, too many NPCs, per-frame events | set caps; use `ZoneCuller`/chunks; edge events only |
| Multiplayer desync on score/doors | local UltEvent changed state only on one client | host-authoritative Fusion metadata/RPC; guard by `NetworkInfo.IsHost` |

## Verification notes

```bat
:: SDK 1.2.0 / 1.2.1 source
rg -n "class (ZoneEvents|ZoneLinkItem|EventActuator|CounterNode|SequencerNode|Blueprint|BlueprintSpawner|BillOfMaterials)" "C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\Scripts"
diff -rq "C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\Scripts\UltEvents" "C:\Users\<USER>\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk\Scripts\UltEvents"

:: Game-side types and members
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -l c "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -t Il2CppSLZ.Marrow.Zones.ZoneTriggerSource "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -t Il2CppSLZ.Marrow.VoidLogic.CounterNode "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -l c "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Il2CppUltEvents.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -l c "N:\<BONELAB_INSTALL>\Mods\LabFusion.dll"
```

- Read SDK 1.2.0 source for `ZoneEvents`, `ZoneLinkItem`, `CrateSpawner`, `EventActuator`, `ValueCircuit`, `AddCircuit`, `MultiplyCircuit`, `RemapCircuit`, `FlipflopCircuit`, `XorCircuit`, `UltEventBase`, `PersistentCall`, `PersistentArgument`, `UltEventHolder`, `DelayedUltEventHolder`, `LifeCycleEvents`; line citations above are from those files.
- Diffed 1.2.0 vs 1.2.1 `Scripts/UltEvents`: 1.2.1 is UltEvents 3 with `Accessors.cs`, `Blacklist.cs`, `Operators.cs`, `Reflectors.cs`, `SimpleTimer.cs`, data holders, field access (`FieldNameSuffix='='`), and `InvokeIf`; 1.2.0 has none of these.
- Decompiled `Il2CppSLZ.Marrow.dll`, `Il2CppSLZ.Marrow.VoidLogic.Core.dll`, `Il2CppSLZ.Marrow.VoidLogic.Engine.dll`, `Il2CppAssembly-CSharp.dll`, and `Il2CppUltEvents.dll` with `ilspycmd` 11.2.0 for the game-side type/field/method names. `Il2CppUltEvents.dll` contains no `Operators`, `Accessors`, `Reflectors`, `Blacklist`, `SimpleTimer`, `FloatHolder`, `BoolHolder`, or `InvokeIf` — the shipped UltEvents is older than SDK 1.2.1's.
- Decompiled `LabFusion.dll` 1.14.3 (`Mods/LabFusion.dll`) for `Gamemode`, `GamemodeManager`, `GamemodeRegistration`, `GamemodeRoundManager`, `ScoreKeeper<T>`, `PlayerScoreKeeper`, `Team`, `TeamManager`, `GamemodeEvents`, `GamemodeMarker`, `GamemodeCrateSpawner`, `RPCEvent`, `RPCInt`, `RPCVariable`; verified host gating and metadata-backed scores.
- Read Extended dummy scripts under `ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/{Zones,VoidLogic,Blueprints}` and the MAINTAINED repo `Plugins/Plugins/SLZ.Marrow.VoidLogic.{Core,Engine}.dll`; these are the authoring facsimiles, not runtime implementations.
- Read wiki `UltEvents.md`, `ZoneEvents.md`, `Fixtures.md`, `Zones.md`, `ZoneLinks.md`, `ZoneLoadLevel.md`; read `13-level-authoring-deep.md`, `11-game-runtime-internals.md`, `20-custom-runtime-components.md`, `22-save-data-progression.md`, `23-quest-build-performance.md`, `25-labfusion-multiplayer.md`.
- No Unity project was opened and no game process was launched. Runtime edge behavior (`ZoneTriggerSource` output scaling, `SpawnerToggle`/`ZoneEnabler` enter/exit direction, `MobileEncounter` auto-start, `BlueprintSpawner.Awake` spawn) is marked [INFERENCE]/[UNVERIFIED].

## Open questions

- Exact `PortMetadata` port names/order for `CounterNode`, `EqualNode`, and `SequencerNode` are not present in IL2CPP interop or the dummy scripts; verify in the in-game inspector or a decompiler with metadata strings before documenting a definitive wiring table.
- Whether `ZoneTriggerSource` outputs the raw `_count` or a 0/1 occupancy signal; native `Calculate` is not visible in interop.
- Whether `BlueprintSpawner.Awake` auto-spawns when `ShouldSpawn` is set, or only when `SpawnBlueprint` is called; method names exist but native bodies are stripped.
- Whether `BaseGameController`/`Arena_GameController` can run in a custom mod level without campaign singleton dependencies (`BonelabGameControl`, `Arena_DataManager`, `RoundProfileGroup`).
- The `MarrowSDKExt` git package ships VoidLogic node dummies but no Core/Engine DLLs; whether a zip-less install can compile them is unresolved (the package asmdef references both assemblies).
