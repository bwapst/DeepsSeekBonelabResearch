---
title: LabFusion multiplayer — modules, messages, entity sync, content integration
applies_to: LabFusion 1.14.3 (installed) / BONELAB 1.744.58126 / MelonLoader 0.7.2 / Marrow SDK 1.2.x content
confidence: high (decompiled API), medium (self-delivery/routing edge cases, testing procedure)
last_verified: 2026-12-11
---

# LabFusion multiplayer

Everything here is decompiled from the installed `LabFusion.dll` 1.14.3 (`FileVersion 1.14.3`, 2026-11-27) plus the official Fusion wiki. Type/member claims cite `[game: LabFusion.dll 1.14.3 › Full.Type.Name]`; the DLL has no source lines, so the type path is the location. Content-side claims additionally cite the game assembly or the installed content pallets.

## TL;DR

- **Modules are the only supported code-mod extension point.** A module is a class deriving `LabFusion.SDK.Modules.Module`; Fusion does **not** scan other MelonLoader assemblies — you must call `ModuleManager.RegisterModule<T>()` from your `OnInitializeMelon`. Fusion only auto-loads its own assembly and its embedded Bonelab support module. [game: LabFusion.dll 1.14.3 › LabFusion.FusionMod.OnInitializeMelon; LabFusion.Support.SupportManager]
- Registration is permanent for the process: **`OnModuleUnregistered` is never called anywhere in 1.14.3** (declaration + one override, no invoker). Do not depend on teardown. [game: LabFusion.dll 1.14.3 › LabFusion.SDK.Modules.Module]
- Module messages are not typed messages with numeric tags. A handler is identified by a **64-bit deterministic hash of `AssemblyName` + handler `FullName`**, wrapped inside native tag `200` (`NativeMessageTag.Module`). Rename the assembly or namespace and old peers drop your messages. [game: LabFusion.dll 1.14.3 › LabFusion.SDK.Modules.ModuleMessageManager.RegisterHandler; LabFusion.Network.NetMessage.ModuleCreate]
- To send: `MessageRelay.RelayModule<THandler, TData>(data, route)`; `TData : INetSerializable, new()`. To receive: derive `ModuleMessageHandler`, override `OnHandleMessage(ReceivedMessage)`, call `received.ReadData<TData>()`. Register the handler in `OnModuleRegistered` **on every peer**. [game: LabFusion.dll 1.14.3 › LabFusion.Network.MessageRelay.RelayModule; LabFusion.Network.ReceivedMessage.ReadData]
- Sending with an unregistered handler returns `null` from `NetMessage.ModuleCreate` and silently sends nothing. Receiving an unknown handler hash is silently ignored. No error is logged in either case. [game: LabFusion.dll 1.14.3 › LabFusion.Network.ModuleMessage; LabFusion.SDK.Modules.ModuleMessageManager.ReadMessage]
- Authority is explicit, not automatic. `NetworkInfo.IsHost` / `NetworkInfo.HasServer` gate host logic; `NetworkEntity.OwnerID`/`IsOwner` gate per-object logic. Relayed client messages keep the original `ReceivedMessage.Sender`; the host validates it against the Steam platform ID. [game: LabFusion.dll 1.14.3 › LabFusion.Network.NativeMessageHandler.ValidateReceivedID]
- Networked prop spawning is barcode-based: `NetworkAssetSpawner.Spawn(SpawnRequestInfo)` sends a barcode + transform to the host; every client resolves the barcode through the AssetWarehouse. **All clients need the content pallet installed** (or Fusion's optional ModIO download must be enabled/possible). [game: LabFusion.dll 1.14.3 › LabFusion.RPC.NetworkAssetSpawner; LabFusion.Network.SpawnResponseMessage]
- Content mods get a large free surface (guns, magazines, grips, seats, inventory, constrainers, crate spawners, NPC death, etc.) plus UltEvent-driven `RPCEvent`/`RPCInt`/`RPCFloat`/`RPCBool`/`RPCString`/`RPCVector3` components. Anything else needs a code module. [web: https://github.com/Lakatrazz/BONELAB-Fusion/wiki/Script-Compatibility; game: LabFusion.dll 1.14.3 › LabFusion.Marrow.Extenders]
- Late joiners are not automatic for module state: the host must subscribe `CatchupManager.OnPlayerServerCatchup` and resend its state (or use entity data catchup). The built-in RPC-variable components already do this. [game: LabFusion.dll 1.14.3 › LabFusion.Network.CatchupManager; LabFusion.Network.ConnectionResponseMessage.CatchupPlayer]
- No dedicated server exists. "Host" is a player's game process; join is by Steam lobby/friends or a server code. Quest clients use a `Proxy` layer through FusionHelper. [game: LabFusion.dll 1.14.3 › LabFusion.Network.NetworkLayerDeterminer; LabFusion.Network.Proxy.ProxyNetworkLayer]

## 1. Installed evidence and version facts

| Item | Value | Evidence |
|---|---|---|
| Fusion assembly | `N:\<BONELAB_INSTALL>\Mods\LabFusion.dll`, FileVersion `1.14.3` | `[local: Mods\LabFusion.dll version info]` |
| Load log line | `LabFusion v1.14.3`, MelonLoader 0.7.2 | `[local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:71]` |
| Fusion data dir | `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Fusion\` | `[local: Latest.log:67]` |
| Content dependency | `Lakatrazz.FusionContent` 1.3.0 and `Lakatrazz.FusionCosmetics` 1.3.0 installed (content `Mods` folder) | `[local: %LocalLow%\Stress Level Zero\BONELAB\Mods\Lakatrazz.FusionContent.manifest; ...FusionCosmetics.manifest]` |
| Network stack | Steamworks relay/sockets; LiteNetLib proxy path for Android | `[game: LabFusion.dll 1.14.3 › LabFusion.Network.SteamNetworkLayer; LabFusion.Network.Proxy.ProxyNetworkLayer]` |
| Module API namespace | `LabFusion.SDK.Modules` | `[game: LabFusion.dll 1.14.3]` |
| Message API namespace | `LabFusion.Network`, serializers in `LabFusion.Network.Serialization` | `[game: LabFusion.dll 1.14.3]` |
| Entity API namespace | `LabFusion.Entities`; spawn RPC in `LabFusion.RPC` | `[game: LabFusion.dll 1.14.3]` |
| Content integration namespace | `LabFusion.Marrow.Integration`; extenders in `LabFusion.Marrow.Extenders` | `[game: LabFusion.dll 1.14.3]` |

Fusion refuses mismatched **major.minor** versions at connect time; 1.14.3 vs 1.14.9 is accepted, 1.13.x is not. The check discards build/revision: `new Version(major, minor, 0)`. [game: LabFusion.dll 1.14.3 › LabFusion.Network.NetworkVerification.CompareVersion]

There is no handshake for installed modules, module versions, or per-mod message schemas. Two peers on the same Fusion version but different module builds will connect and then desync silently.

## 2. Architecture

```
your MelonMod (OnInitializeMelon)
  └─ ModuleManager.RegisterModule<MyModule>()        // once, per process
       └─ Module.Register() → new ModuleLogger, OnModuleRegistered()
            ├─ ModuleMessageManager.RegisterHandler<MyMessageHandler>()
            │    tag = hash64(assemblyName, handlerFullName), stored in TagToHandlerLookup
            ├─ MultiplayerHooking / NetworkSceneManager / CatchupManager subscriptions
            └─ optional EntityComponentManager.RegisterComponent<MyExtender>()

send:    MessageRelay.RelayModule<THandler,TData>(data, route)
           → NetMessage.ModuleCreate: [MessagePrefix(tag=200, route, sender)][int64 handlerTag][TData bytes]
           → MessageSender (direct / to server / broadcast)
receive: NativeMessageHandler.ReadMessage → ModuleMessage.Handle (tag 200)
           → relay if this process is the server and route says so
           → ModuleMessageManager.ReadMessage → hash lookup → Handler.StartHandlingMessage
           → Handler.Handle → CheckExpectedConditions → OnHandleMessage(received)
```

Two independent layers sit under modules:

1. **Native messages** (`NativeMessageHandler`, byte tags 1–215). Fusion's built-ins and `ModuleMessage` (200) live here. `NativeMessageHandler.Handle` performs the server relay switch itself, then calls `OnHandleMessage` only if the message is not being relayed. [game: LabFusion.dll 1.14.3 › LabFusion.Network.NativeMessageHandler.Handle]
2. **Module messages** (tag 200 + 8-byte handler hash). `ModuleMessage` delegates to `ModuleMessageManager`, which dispatches to your `ModuleMessageHandler`. [game: LabFusion.dll 1.14.3 › LabFusion.Network.ModuleMessage]

Transport is per-`NetworkLayer`: `SteamNetworkLayer` (PCVR, host/client in one process), `SteamVRNetworkLayer`, `ProxySteamVRNetworkLayer` (Android via FusionHelper/LAN discovery), `EmptyNetworkLayer` (no networking). `NetworkLayerManager.Layer` is the active layer; `NetworkInfo` is the read-only facade. [game: LabFusion.dll 1.14.3 › LabFusion.Network.NetworkLayerDeterminer.LoadLayer; LabFusion.Network.NetworkInfo]

The simulation tick is fixed at 20 Hz: `NetworkTickManager.TickRate = 20f`, `IsTickThisFrame`, `InterpolationTime`. Use it for rate-limited state, not `Update`. [game: LabFusion.dll 1.14.3 › LabFusion.Network.NetworkTickManager]

## 3. Module API surface

### 3.1 `LabFusion.SDK.Modules.Module`

| Member | Signature | Notes |
|---|---|---|
| `Name` | `abstract string Name { get; }` | Shown in the load banner |
| `Author` | `virtual string Author { get; }` | `"Unknown"` default |
| `Version` | `virtual Version Version { get; }` | `new Version()` default; **not** checked by Fusion |
| `Color` | `virtual ConsoleColor Color { get; }` | `ConsoleColor.Magenta` default |
| `LoggerInstance` | `ModuleLogger LoggerInstance { get; private set; }` | Assigned by `Register()` before `OnModuleRegistered` |
| `OnModuleRegistered` | `protected virtual void` | Register handlers and hooks here |
| `OnModuleUnregistered` | `protected virtual void` | **Never invoked in 1.14.3** |

`ModuleManager`: `static List<Module> Modules`; `LoadModules(Assembly)` (scan all non-abstract `Module` types); `RegisterModule(Type)`; `RegisterModule<TModule>()`. `RegisterModule` constructs with `Activator.CreateInstance`, logs a colored banner, appends to `Modules`, then calls internal `Register()`. There is no unregister and no duplicate check. [game: LabFusion.dll 1.14.3 › LabFusion.SDK.Modules.ModuleManager]

`ModuleLogger`: `Log(string, ConsoleColor = White)`, `Warn`, `Error`, `LogException(string task, Exception)`. Lines are prefixed `-> [ModuleName]`. It writes through `FusionLogger`, i.e. MelonLoader's log/console, not a separate file. [game: LabFusion.dll 1.14.3 › LabFusion.SDK.Modules.ModuleLogger]

### 3.2 Message types

| Type | Key members |
|---|---|
| `ModuleMessageHandler` | `long? Tag { get; }`; `sealed override void Handle(ReceivedMessage)`; subclasses override `protected virtual void OnHandleMessage(ReceivedMessage)` and inherit `ExpectedReceiver`, `NetAttributes`, `OnPreRelayMessage` |
| `MessageHandler` | `virtual ExpectedReceiverType ExpectedReceiver` (`Both` default, `ServerOnly`, `ClientsOnly`); `abstract void Handle`; `protected virtual bool OnPreRelayMessage`; `protected virtual void OnHandleMessage`; `CheckExpectedConditions` throws `MessageExpectedServerException` / `MessageExpectedClientException` |
| `ModuleMessageManager` | `RegisterHandler<T>()`, `RegisterHandler(Type)`, `LoadHandlers(Assembly)`, `GetHandlerTagByType(Type) → long?`, `GetHandlerByType(Type)`, `PreRelayMessage`, `ReadMessage`; public dictionaries `TypeToHandlerLookup`, `TagToHandlerLookup`, `Handlers` |
| `ReceivedMessage` | `MessageRoute Route`, `byte? Sender`, `ulong? PlatformID`, `byte[] Bytes`, `bool IsServerHandled`, `T ReadData<T>() where T : INetSerializable, new()` |
| `MessageRoute` | struct; ctors `(RelayType, NetworkChannel)`, `(byte target, NetworkChannel)`, `(ArraySegment<byte> targets, NetworkChannel)`, `(NetworkChannel, params byte[] targets)`; properties `Type`, `Channel`, `Target`, `Targets` |
| `RelayType` | `None, ToServer, ToClients, ToOtherClients, ToTarget, ToTargets` |
| `NetworkChannel` | `Reliable, Unreliable` |
| `CommonMessageRoutes` | `None`, `ReliableToServer`, `ReliableToClients`, `UnreliableToClients`, `ReliableToOtherClients`, `UnreliableToOtherClients` |
| `MessageRelay` | `RelayModule<TMessage,TData>(TData data, MessageRoute route)`, `RelayNative<TData>(TData data, byte tag, MessageRoute route)` |
| `MessageSender` | `SendToServer`, `BroadcastMessage`, `BroadcastMessageExcept(...)`, `BroadcastMessageExceptSelf`, `SendFromServer(byte/ulong, ...)`; low-level, prefer `MessageRelay` |
| `NetMessage` | `Create(tag, NetWriter, route, sender)`, `ModuleCreate<TMessage>(...)`, `Length`, `ToByteArray()`, `Dispose()`; native memory via `Marshal.AllocHGlobal` |
| `NetWriter` / `NetReader` | big-endian primitives; `Create(int? capacity)` defaults 4096; `Length`/`Position`; no auto-grow |
| `INetSerializer` | `bool IsReader`; `SerializeValue(ref T)` overloads for primitives, `string`, `byte[]`, `ArraySegment<byte>`, `string[]`, enums (+`Precision`), nullable primitives |
| `INetSerializable` | `int? GetSize()` default `null`; `void Serialize(INetSerializer)` |

Custom data rules:

- Field order is the wire protocol. Add fields at the end; version-gate behavioral changes yourself.
- `GetSize()` is **capacity**, not a hint that is trimmed: `NetWriter.Create(size)` rents exactly that many bytes and `Write` has no bounds growth. Underestimating can throw `IndexOutOfRangeException` while sending (rented arrays are often larger, but never rely on that). Return `null`/omit to get the 4096-byte default. [game: LabFusion.dll 1.14.3 › LabFusion.Network.Serialization.NetWriter.Create]
- Strings serialize as `int32 length` + UTF-8; `null` is length `-1`; `string.GetSize()` (Fusion extension) = UTF-8 bytes + 4. [game: LabFusion.dll 1.14.3 › LabFusion.Network.Serialization.SizeExtensions]
- Nested `INetSerializable` works via the extension overload; `ReceivedMessage.ReadData<T>` always constructs a fresh `T` and reads from byte 0.
- Only `INetSerializable` data is accepted by `ReadData`; arbitrary `[Serializable]` classes go through Fusion's JSON path only if you call `SerializeValueByJson` yourself.

### 3.3 Routing semantics

`MessageRelay.Relay` builds a `NetMessage` and then:

| Route | On host | On client | Who runs `OnHandleMessage` |
|---|---|---|---|
| `None` | same as `ToServer` | same as `ToServer` | Host only (server-handled) |
| `ToServer` | delivered locally as server-handled | sent to host | Host |
| `ToClients` | broadcast; host receives via its own loopback client | sent to host; host rebroadcasts to **all** clients | All clients; **host does not handle a client's ToClients message** because the server relay path returns before dispatch |
| `ToOtherClients` | broadcast except sender | sent to host, rebroadcast except sender | Everyone except the sender (host included) |
| `ToTarget` | `SendFromServer(target)` | sent to host, host forwards to target | Target only |
| `ToTargets` | one send per target | sent to host, host forwards to each | Targets only |

Sources: `[game: LabFusion.dll 1.14.3 › LabFusion.Network.MessageRelay.Relay; LabFusion.Network.NativeMessageHandler.Handle]`. Consequences you must design around:

- If the host must observe a client-originated state change, send `ToServer` and have the host rebroadcast `ToClients`, or send `ToOtherClients` (which includes the host).
- `ToClients` from a client reaches that client again (broadcast is to all connected clients), so avoid infinite loops; guard with `Sender == LocalSmallID`. The host itself also receives its own `ToClients`/`ConnectionResponse` broadcasts through the local loopback connection, which is how the host inserts joining players. `[INFERENCE on ordering]`
- `RelayType.None` serializes no sender and is intended for connection-level messages; do not use it for gameplay.
- `ExpectedReceiver` is enforced **after** relay. A `ServerOnly` handler on a client that receives a relayed copy throws into the handler catch and logs. Set `ServerOnly` for requests, `ClientsOnly` for responses/broadcasts, `Both` for symmetric state.
- On the server, `ModuleMessage.OnPreRelayMessage` calls the module handler's `OnPreRelayMessage` before relaying; returning `false` suppresses the relay. This is an undocumented server-side inspection hook; the `ReceivedMessage` it receives has `Route` and `Bytes` but no `Sender`/`PlatformID`. Use it for coarse filtering only, not for applying state. [game: LabFusion.dll 1.14.3 › LabFusion.Network.ModuleMessage; LabFusion.SDK.Modules.ModuleMessageManager.PreRelayMessage]
- Handler exceptions never crash the game: `MessageHandler.FinishHandlingMessage` catches and logs `Failed handling message of type X with reason: ...`. `ModuleMessageManager.ReadMessage` also catches around dispatch. Silent failure + log line is the normal symptom. [game: LabFusion.dll 1.14.3 › LabFusion.Network.MessageHandler.FinishHandlingMessage]

`[Net.*]` attributes work on module handlers too because `CreateHandler` copies `NetAttribute`s from the handler type: `[Net.SkipHandleWhileLoading]`, `[Net.DelayWhileLoading]`, `[Net.DelayWhileTargetLoading]`. They only run on native dispatch, before `Handle`. [game: LabFusion.dll 1.14.3 › LabFusion.SDK.Modules.ModuleMessageManager.CreateHandler]

### 3.4 Identity, entities, ownership

`PlayerID`: `byte SmallID`, `ulong PlatformID`, `bool IsMe`, `PlayerMetadata Metadata`, `bool IsValid`. Statics: `PlayerIDManager.LocalSmallID`, `LocalPlatformID`, `LocalID`, `PlayerIDs`, `GetPlayerID(byte)`, `GetPlayerID(ulong)`, `HostSmallID = 0`, `MaxPlayerID = 255`. [game: LabFusion.dll 1.14.3 › LabFusion.Player.PlayerID; PlayerIDManager]

`NetworkEntity` (public, constructible):

| Member | Notes |
|---|---|
| `ushort ID`, `QueueID`, `bool IsRegistered/IsQueued/IsDestroyed` | Assigned by the host's ID manager |
| `PlayerID OwnerID`, `bool IsOwner`, `HasOwner`, `IsOwnerLocked` | `IsOwner` = `OwnerID.IsMe` |
| `EntitySource Source` | `None`, `Scene`, `Player` |
| `SetOwner(PlayerID)`, `RemoveOwner()`, `LockOwner()`, `UnlockOwner()` | No-op while locked |
| `Register(ushort)`, `Queue(ushort)`, `Unregister()` | Normally driven by `NetworkEntityManager` |
| `HookOnRegistered(NetworkEntityDelegate)`, `HookOnDataCatchup(PlayerID, ...)`, `HasDataCaughtUp` | Registration may be async (host allocates ID) |
| `OnEntityOwnershipTransfer`, `OnEntityCreationCatchup`, `OnEntityDataCatchup`, `OnEntityUnregistered` | Extenders hang here |
| `ConnectExtender(IEntityExtender)`, `GetExtender<T>()` | Component sync plumbing |

`NetworkEntityManager`: `IDManager`, `TransferOwnership(entity, PlayerID)`, `TakeOwnership(entity)`, `HookEntityRegistered(ushort, callback)`, `RequestUnqueue(ushort)`; `IDManager.RegisteredEntities.AllocateNewID()` on the host, `RegisterEntity(id, entity)`, `UnregisterEntity(...)`, `QueueEntity(entity)`, `UnqueueEntity(...)`. [game: LabFusion.dll 1.14.3 › LabFusion.Entities.NetworkEntity; NetworkEntityManager; EntityIDManager]

Ownership is **cooperative**:

- `TakeOwnership` validates `OwnershipTransferValidators` and refuses when `LocalControls.DisableInteraction`; clients request, host applies and broadcasts. Do not call `SetOwner` on a remote peer's entity to "steal" it.
- The owner is the only peer whose pose/damage updates are accepted for that entity (`NetworkProp` sends pose; `SubBehaviourHealthPatches` rejects damage on non-owners).
- Owner disconnect removes ownership (`OnPlayerLeft → RemoveOwner`), after which the next grab/interaction can claim it. [game: LabFusion.dll 1.14.3 › NetworkEntity.OnPlayerLeft; ImpactUtilities.OnHitRigidbody]

### 3.5 Scenes, catchup, spawning, mods

| API | Members / behavior |
|---|---|
| `NetworkSceneManager` | `Purgatory`, `IsLevelHost`, `IsLevelNetworked` (`HasServer && !Purgatory`), events `OnPurgatoryChanged`, `OnAllPlayersLoaded`, `OnPlayerLoadedIntoLevel(PlayerID,string barcode)`, `OnPlayerStartedLoading`; `InCurrentLevel`, `InLevel`, `GetLevelBarcode`, `GetLevelHost`, `GetPlayersInCurrentLevel` |
| `CatchupManager` | `OnPlayerServerCatchup` (host only; fired when a `ConnectionResponse` is processed for a joining player), `OnEntityDataCatchup`, `RequestEntityDataCatchup(NetworkEntityReference)` |
| `NetworkAssetSpawner` | `Spawn(SpawnRequestInfo)`, `Despawn(DespawnRequestInfo)`, `OnSpawnComplete`; structs `SpawnRequestInfo { Spawnable Spawnable; Vector3 Position; Quaternion Rotation; Action<SpawnCallbackInfo> SpawnCallback; bool SpawnEffect; EntitySource SpawnSource }`, `SpawnCallbackInfo { GameObject Spawned; NetworkEntity Entity }`, `DespawnRequestInfo { ushort EntityID; bool DespawnEffect }` |
| `PropSender` | `SendPropCreation(MarrowEntity, Action<NetworkEntity>, bool waitUntilEnabled)`, `SendCatchupCreation(NetworkProp, PlayerID)`; networks an existing scene prop by hierarchy hash |
| `NetworkModRequester` | `RequestMod(ModRequestInfo)`, `RequestAndInstallMod(ModInstallInfo)`; ModIO lookup/download keyed by barcode, with timeout |
| `NetworkInfo` | `HasLayer`, `Layer`, `Lobby`, `HasServer`, `IsHost`, `IsClient`, `ServerCanSendToHost`, `Platform`, `BytesUp`, `BytesDown` (reset every `FusionMod.OnUpdate`) |
| `MultiplayerHooking` | `OnStartedServer`, `OnJoinedServer`, `OnDisconnected`, `OnPlayerJoined`, `OnPlayerLeft`, `OnPlayerAction`, `OnUpdate/FixedUpdate/LateUpdate`, `OnMainSceneInitialized`, `OnLoadingBegin`, `OnTargetLevelLoaded`, `OnShouldAllowConnection` |
| `NetworkLayer` | abstract `Platform`, `CheckSupported`, `CheckValidation`, `StartServer`, `Disconnect`, `SendFromServer`, `SendToServer`, `BroadcastMessage`, `BroadcastMessageExcept`, `LogIn/LogOut`; `RegisterLayer<T>()` is public but the layer list is normally selected by `ClientSettings.NetworkLayerTitle` before login |
| `GamemodeRegistration` | `RegisterGamemode<T>()`, `LoadGamemodes(Assembly)`, `Gamemodes`, `GamemodeLookup` |
| `Gamemode` | `Title`, `Author`, `Barcode` (`Author + "." + Title`), `Metadata` (`NetworkMetadata`), `Relay` (`TriggerRelay`); virtual `OnGamemodeSelected/Started/Stopped/Ready/Unready`, `OnLevelReady`, `OnPlayerJoined/Left`; host-only metadata writes, replicated via `GamemodeMetadataSet/Remove` |

### 3.6 Metadata

`NetworkMetadata` is a `Dictionary<string,string>` with replicated-write delegates and local apply methods:

- `TrySetMetadata(key, value)` → calls `OnTrySetMetadata`, which for `PlayerID` sends a `PlayerMetadataRequest` when the caller has permission (host: anyone; client: only self). `TryRemoveMetadata` always returns `false` for players (`OnTryRemoveMetadata` is a stub). [game: LabFusion.dll 1.14.3 › LabFusion.Player.PlayerMetadata; LabFusion.Player.PlayerID.OnTrySetMetadata]
- `MetadataVariable` / `MetadataVariableT<T>` wrap JSON-serialized values (`SetValue(string)`, `SetValue<T>(T)`, `GetValue()`, `GetValue<T>()`); typed wrappers exist: `MetadataInt` (+Add/Subtract), `MetadataFloat` (+Add/Subtract/Multiply/Divide), `MetadataBool`, `MetadataVector3`.
- Player metadata keys are unvalidated strings. Namespace your keys (`MyMod.Foo`) and keep values small; the whole dictionary is re-serialized in player join and metadata messages.
- Gamemode metadata is host-authoritative, included in level/state catchup, and cleared when a gamemode is deselected.

## 4. Recipe R1 — registering a module (compile-verified)

Minimum viable MelonMod. This exact shape compiles against `LabFusion.dll` 1.14.3 (see Verification notes).

```csharp
using LabFusion.SDK.Modules;
using MelonLoader;

[assembly: MelonAdditionalDependencies("LabFusion")]

[assembly: MelonInfo(typeof(MyMod.MyMelon), "MyMod", "1.0.0", "you")]
public sealed class MyMelon : MelonMod
{
    public override void OnInitializeMelon()
    {
        ModuleManager.RegisterModule<MyModule>();
    }
}

public sealed class MyModule : Module
{
    public override string Name => "My Module";
    public override string Author => "you";
    public override System.Version Version => new System.Version(1, 0, 0);
    public override System.ConsoleColor Color => System.ConsoleColor.Cyan;

    protected override void OnModuleRegistered()
    {
        // register handlers, hooks, extenders here
        LoggerInstance.Log("registered");
    }
}
```

Rules and traps:

- `RegisterModule<T>()` is idempotent only in the sense that it does not check; calling twice creates two module instances and the second handler registration throws `ArgumentException: Handler X was already registered`. Guard with a static bool.
- If Fusion is optional, do **not** reference `ModuleManager` in the same method as the `FindMelon` check: JIT resolves Fusion types at method entry and throws `TypeLoadException`. Put registration in a separate method called only when Fusion is present. `[web: https://github.com/Lakatrazz/BONELAB-Fusion/wiki/Modules]`
- `[assembly: MelonOptionalDependencies("LabFusion")]` also works but does not protect type references. The wiki's recommended robust pattern is an embedded module assembly loaded by reflection.
- `AssemblyUtilities.IsValid(Assembly)` returns false when `assembly.FullName.Contains("System")`; do not name your module assembly `System...` (it will be skipped by `LoadModules`). `[game: LabFusion.dll 1.14.3 › LabFusion.Utilities.AssemblyUtilities.IsValid]`
- Module banners (`--==== Loaded Fusion Module ====--`) appear in `Latest.log`; absence means your registration never ran or Fusion loaded after you (dependency missing).

## 5. Recipe R2 — a message pair (compile-verified)

Complete request/response shape. One handler class can carry multiple logical message kinds by putting an opcode in the data, but a separate handler per direction is clearer.

```csharp
using System;
using LabFusion.Network;
using LabFusion.Network.Serialization;
using LabFusion.SDK.Modules;
using UnityEngine;

public sealed class ExampleStateData : INetSerializable
{
    public int Counter;
    public string Label = string.Empty;
    public Vector3 Position;
    // Field order == wire format. Do not reorder.

    public void Serialize(INetSerializer serializer)
    {
        serializer.SerializeValue(ref Counter);
        serializer.SerializeValue(ref Label);
        serializer.SerializeValue(ref Position);
    }
}

public sealed class ExampleStateMessage : ModuleMessageHandler
{
    protected override void OnHandleMessage(ReceivedMessage received)
    {
        ExampleStateData data = received.ReadData<ExampleStateData>();
        byte? sender = received.Sender;              // authenticated small ID
        bool fromServer = received.IsServerHandled;  // true on the host path
        // ... apply data ...
    }
}

public sealed class ExampleModule : Module
{
    public override string Name => "Example";
    public override string Author => "you";
    public override Version Version => new Version(1, 0, 0);

    protected override void OnModuleRegistered()
    {
        ModuleMessageManager.RegisterHandler<ExampleStateMessage>();
    }

    public static void Broadcast(int counter, Vector3 position)
    {
        if (!NetworkInfo.HasServer) return;
        MessageRelay.RelayModule<ExampleStateMessage, ExampleStateData>(
            new ExampleStateData { Counter = counter, Label = "state", Position = position },
            CommonMessageRoutes.ReliableToOtherClients);
    }
}
```

Why this works and what to watch:

- `TData` must have a public parameterless constructor; `ReadData<T>` uses `new T()`.
- `ModuleMessageHandler` seals `Handle`; overriding `Handle` is a compile error. Override `OnHandleMessage`.
- Sending before the handler is registered on the local process produces a `null` `NetMessage` and no packet. Registration must precede the first send on every peer.
- Do not reuse one data class for messages with different field sets unless you version/opcode it. A missing field on one peer throws `IndexOutOfRangeException` in `NetReader`, logged by the handler catch.
- Use `ReliableToServer` for requests, `ReliableToClients` for host responses/state, `UnreliableToOtherClients` for per-tick pose/effect data.

## 6. Sync patterns

### 6.1 Host-authoritative world state

Use when one source of truth is required (scores, timers, round state, doors, spawn permissions).

```csharp
// client request
MessageRelay.RelayModule<MyRequest, MyRequestData>(data, CommonMessageRoutes.ReliableToServer);

// host handler
protected override void OnHandleMessage(ReceivedMessage received)
{
    if (!NetworkInfo.IsHost) return;
    var req = received.ReadData<MyRequestData>();
    if (!Validate(received.Sender, req)) return;   // never trust blindly
    Apply(req);
    MessageRelay.RelayModule<MyState, MyStateData>(state, CommonMessageRoutes.ReliableToClients);
}
```

Rules: validate `Sender` (small ID 0 can only be the host), validate ranges, reject when `NetworkSceneManager.IsLevelNetworked == false`. The host's own `ToClients` broadcast is looped back through its local Steam connection (proven indirectly: the host inserts joining players while handling its own `ConnectionResponse`), so its handler runs; still apply state locally at the call site if ordering matters. `[INFERENCE on exact ordering]`

### 6.2 Owner-authoritative object state

For objects that a player manipulates, follow Fusion's own model: `NetworkProp` sends pose from `IsOwner` only; `SubBehaviourHealthPatches` rejects NPC damage on non-owners; `RPCEventSender`/`RPCVariableSender` check `RequiresOwnership` against the entity owner. A module doing custom object state should do the same:

```csharp
if (entity == null || !entity.IsOwner) return;       // only the owner writes
MessageRelay.RelayModule<MyObjectState, MyObjectData>(data, CommonMessageRoutes.UnreliableToOtherClients);
```

On the receiving side, find the object by `NetworkEntityReference` (`TryGetEntity`) or by the component path/hash; never by `GameObject.name` alone.

### 6.3 Late joiners

There are two catchup events:

- **Player catchup** (host, once per joining player): `CatchupManager.OnPlayerServerCatchup` fires from `ConnectionResponseMessage.CatchupPlayer` when the host processes a join. Resend module-level state here. [game: LabFusion.dll 1.14.3 › LabFusion.Network.ConnectionResponseMessage]
- **Entity data catchup** (owner/host per entity): subscribe `entity.OnEntityDataCatchup` or call `entity.HookOnDataCatchup(player, cb)`; `CatchupManager.RequestEntityDataCatchup(new NetworkEntityReference(entity))` asks the owner to send current data. Fusion's RPC variables use exactly this (`RPCVariableExtender.OnEntityDataCatchup` → `CatchupPlayer`). [game: LabFusion.dll 1.14.3 › LabFusion.SDK.Extenders.RPCVariableExtender]

```csharp
protected override void OnModuleRegistered()
{
    CatchupManager.OnPlayerServerCatchup += OnPlayerCatchup;
}

private static void OnPlayerCatchup(PlayerID player)
{
    if (!NetworkInfo.IsHost) return;
    MessageRelay.RelayModule<ExampleStateMessage, ExampleStateData>(
        Snapshot(), new MessageRoute(player.SmallID, NetworkChannel.Reliable));
}
```

Do not send catchup to a player whose `Metadata.Loading` is true; the built-in handlers use `[Net.DelayWhileTargetLoading]` for this. For module state, check `player.Metadata.Loading.GetValue()` or `NetworkSceneManager.InLevel(player, FusionSceneManager.Barcode)`.

### 6.4 Scene changes

- `NetworkSceneManager.IsLevelNetworked` is false while loading and in `Purgatory` (level download). Guard all sends.
- Level identity is a barcode (`LevelCrateReference`). The host broadcasts `LevelLoadMessage`; clients call `FusionSceneManager.SetTargetScene(barcode, loadingBarcode)` and stream the same content. [game: LabFusion.dll 1.14.3 › LabFusion.Network.LevelLoadMessage]
- `MultiplayerHooking.OnLoadingBegin`, `OnPurgatoryChanged`, `OnPlayerStartedLoading`, `OnPlayerLoadedIntoLevel`, `OnAllPlayersLoaded` are your reset points. Reset per-scene caches on load begin (and on purgatory entering), and re-apply state after `OnAllPlayersLoaded`.
- Scene-placed `MarrowEntity` components are hashed by `name + siblingIndex + scene.name + parent chain` (`GameObjectHasher.GetHierarchyHash`). Identical content must be loaded on every client or scene-prop messages target the wrong object / find nothing. Duplicated names at the same sibling index in the same scene collide; `ComponentHashData.Index` disambiguates only within one hash bucket. [game: LabFusion.dll 1.14.3 › LabFusion.Marrow.GameObjectHasher; ComponentHashTable]

### 6.5 Rate limiting

`NetworkTickManager.IsTickThisFrame` is true every 50 ms. Use it for continuous state (transforms, animation), and `Unreliable` channels. For one-shot events use `Reliable`. `NetworkInfo.BytesUp/BytesDown` reset each frame in `FusionMod.OnUpdate`, so log deltas to measure your module's bandwidth.

## 7. Networked props and barcodes

### 7.1 Spawning a crate (compile-verified)

```csharp
using LabFusion.Entities;
using LabFusion.RPC;
using Il2CppSLZ.Marrow.Data;
using Il2CppSLZ.Marrow.Warehouse;

NetworkAssetSpawner.Spawn(new NetworkAssetSpawner.SpawnRequestInfo
{
    Spawnable = new Spawnable
    {
        crateRef = new SpawnableCrateReference("your.pallet.Spawnable.Thing"),
        policyData = null,
    },
    Position = position,
    Rotation = rotation,
    SpawnEffect = true,
    SpawnSource = EntitySource.Scene,
    SpawnCallback = info =>
    {
        // Fires only on the client that called Spawn(), after it has the local object.
        if (info.Entity != null) { /* ownership is this client */ }
    },
});
```

Flow: caller sends `SpawnRequest` (barcode, transform, tracker id, source) to host → host allocates entity ID and broadcasts `SpawnResponse` → each client checks blacklists, resolves the barcode in `AssetWarehouse`, spawns locally via `LocalAssetSpawner`, creates `NetworkEntity` + `NetworkProp`, registers the entity ID, sets owner, and requests data catchup. The callback fires only for `OwnerID == LocalSmallID`. [game: LabFusion.dll 1.14.3 › LabFusion.RPC.NetworkAssetSpawner; LabFusion.Network.SpawnResponseMessage.OnSpawnFinished]

Failure conditions in the built-in path:

- Barcode blacklisted globally (`GlobalModBlacklistManager`) or locally (`ModBlacklist`) → silently skipped.
- Spawnable crate tagged `"Singleplayer Only"` → host rejects the request.
- Crate not installed: if `ClientSettings.Downloading.DownloadSpawnables` is on, Fusion tries a ModIO install from the owner (`NetworkModRequester`); only if that attempt fails does it log `Failed downloading spawnable <barcode>`. With downloads off, the client returns **silently** and never spawns the object. Host and every client still need the content unless the download succeeds.
- `SpawnableBlacklist.ClientSideBarcodes` contains the barcode → object spawns but no `NetworkEntity` is created on that client (client-side only).
- Host must also have the crate; the host processes its own `SpawnResponse` broadcast through the local loopback (`SpawnResponseMessage` is `ClientsOnly`), so loopback delivery is required for host-side spawning to work at all.

### 7.2 Despawning

`NetworkAssetSpawner.Despawn(new DespawnRequestInfo { EntityID = id, DespawnEffect = false })`. The `Poolee.Despawn` component path only lets the host or entity owner initiate it, but the direct spawner API itself has **no** sender/ownership validation: host `DespawnRequestMessage` relays any caller's request to all clients. Only call it from host/owner code. The despawn event unregisters the entity locally. [game: LabFusion.dll 1.14.3 › LabFusion.Marrow.Patching.PooleeDespawnPatch; DespawnResponseMessage]

### 7.3 Scene props that must always be networked

Scene props are created lazily: Fusion only wraps a `MarrowEntity` in a `NetworkEntity` when a player grabs/hits it (or a seat is used). A module that needs continuous sync for a specific scene prop can force creation:

```csharp
PropSender.SendPropCreation(marrowEntity, entity =>
{
    // host allocated an ID; entity.IsOwner is true for the creator
});
```

`PropSender.SendPropCreation` queues an entity, requests an ID from the host, then broadcasts `NetworkPropCreate` keyed by `MarrowEntity` hash. It only works on entities that passed `MarrowEntityPatches.Awake` (not pooled, not under an `Avatar`, not under `AntiHasher`). [game: LabFusion.dll 1.14.3 › LabFusion.Senders.PropSender; LabFusion.Marrow.Patching.MarrowEntityPatches]

Player-avatar sync (`PlayerRepAvatarData` → `RigAvatarSetter`, calibration fallback) is covered in `34-avatar-runtime-and-selection.md` §8.

### 7.4 Custom extenders (advanced, high risk)

`EntityComponentManager.RegisterComponent<T>()` is public and `EntityComponentExtender<TComponent>` is public abstract (`OnRegister/OnUnregister`). In principle a module can add a custom component synchronizer: register the extender type in `OnModuleRegistered`, then it is auto-applied to every entity created afterwards. This is **not** a documented API and depends on identical registration order on every peer, because `ComponentPathData.ComponentIndex` is the extender's index within the entity. Prefer plain module messages plus `NetworkEntityReference` unless you need per-object pose/state density. `[INFERENCE from EntityComponentManager/EntityComponentExtender implementations]`

## 8. Content mods: free vs code

### 8.1 Free (no code)

Scene/prop components patched or extended by Fusion 1.14.3. Add them in Unity, set fields, pack the pallet; no DLL.

| Component (game type) | What syncs | Evidence |
|---|---|---|
| `CrateSpawner` | Spawned poolee/entity, spawn event; requires ownership or level host; `manualMode` supported | `[game: LabFusion.dll 1.14.3 › LabFusion.Marrow.Patching.CrateSpawnerPatches]` |
| `Gun` | Firing (shot events) | `[… › LabFusion.Marrow.Extenders.GunExtender; LabFusion.Marrow.Messages.GunShotMessage]` |
| `Magazine` | Insert, eject, claim | `[… › MagazineExtender; MagazineInsert/Eject/ClaimMessage]` |
| `InventorySlotReceiver` / `InventoryAmmoReceiver` | Insert, drop, ammo grab | `[… › InventorySlotReceiverExtender; InventoryAmmoReceiverExtender]` |
| `Constrainer` | Mode, constraint create/delete | `[… › ConstrainerExtender; ConstraintCreate/DeleteMessage]` |
| `FlyingGun` | No-clip | `[… › FlyingGunExtender; NimbusGunNoClipMessage]` |
| `ButtonController`, `EventActuator`, `CircuitSocket` | Charge, rose/fell/one-shot, circuit plug | `[… › ButtonControllerExtender; CircuitSocketExtender; ButtonChargeMessage; EventActuatorMessage]` |
| `ObjectDestructible` | Destruction | `[… › ObjectDestructibleExtender; ObjectDestructibleDestroyMessage]` |
| `PuppetMaster` | Death/kill only (damage itself is owner-gated) | `[… › PuppetMasterExtender; PuppetMasterKillMessage; SubBehaviourHealthPatches]` |
| `Seat`, `Atv`, `Grip`, `InteractableHost`, `MarrowBody`, `WeaponSlot`, `AmmoSocket`, `PhysLimb` | Seating, vehicle, grip/hand, body pose, weapon slots, ammo sockets, limb state | `[… › LabFusion.Marrow.Extenders.*]` |
| `RPCEvent`, `RPCInt/Float/Bool/String/Vector3` | Event/state + late-join catchup | `[… › LabFusion.Marrow.Integration.*; LabFusion.SDK.Extenders.*]` |
| `AnimatorSyncer` | Animator layers at 20 Hz; in 1.14.3 the broadcaster is always the level host because `HasEntity` is never set true (the extender sets `IsOwner` only) | `[… › AnimatorSyncer; AnimatorSyncerExtender]` |
| `OwnershipEvents` | Owner gained/lost UltEvents, `TakeOwnership()` | `[… › OwnershipEvents; OwnershipEventsExtender]` |
| `Desyncer` | On the same GameObject as a `CrateSpawner`, opts that spawner out of networking (only known consumer in 1.14.3) | `[… › LabFusion.Marrow.Integration.Desyncer; CrateSpawnerPatches]` |
| `PlayerEvents`, `ServerEvents`, `GamemodeEvents`, `CelebrationEvents` | UltEvent hooks for join/leave/load/host/gamemode state | `[… › LabFusion.Marrow.Integration.*]` |
| `VoiceProxy` | Proximity/team voice channels | `[… › VoiceProxy; VoiceProxyExtender]` |
| `GamemodeMarker`, `GamemodeCrateSpawner`, `GamemodeDropper`, `Gamemode*Settings` | Gamemode map plumbing | `[… › LabFusion.Marrow.Integration.*]` |

`Desyncer` is not a general "don't sync this" switch in 1.14.3; only the `CrateSpawner` patch reads its cache.

### 8.2 RPC component semantics (exact)

`RPCEvent` fields: `relayType` (0 ToServer, 1 ToClients, 2 ToOtherClients), `channel` (0 Reliable, 1 Unreliable), `requiresOwnership`, `onEventReceivedHolder`. `Invoke()` returns false when not level-networked, when ownership is required and missing, or (for scene objects) when ownership is required and the caller is not host. It then sends on the configured route (a `ToServer` event only fires on the host; `ToClients`/`ToOtherClients` reach clients). `OnEventReceived` invokes the UltEvent. [game: LabFusion.dll 1.14.3 › LabFusion.Marrow.Integration.RPCEvent; LabFusion.Network.RPCEventSender]

`RPCInt/Float/Bool/String/Vector3` fields: `requiresOwnership`, `onVariableChangedHolder`; methods `GetLatestValue()`, `SetValue(value)`, `ReceiveValue(value)`, `CatchupPlayer(PlayerID)`. Server-side gating is identical to `RPCEvent`: entity-bound variables require entity ownership when flagged; static (non-entity) variables require host when flagged. Sends are always `ReliableToClients` (no unreliable option). Late joiners get `CatchupValue` via `OnEntityDataCatchup` (entity bound) or `CatchupManager.OnPlayerServerCatchup` (scene bound). [game: LabFusion.dll 1.14.3 › LabFusion.Marrow.Integration.RPCInt; RPCVariableExtender; RPCIntSender]

Hard rules from the wiki and code:

- **Never put RPC components on disabled GameObjects.** `Awake` builds the hash table entry; a disabled object never registers and can never be addressed. `[web: https://github.com/Lakatrazz/BONELAB-Fusion/wiki/Remote-Procedure-Calls]`
- Scene-bound RPC components are addressed by hierarchy hash, so the level must be identical on all clients.
- `RPCVariable` values are cached locally (`_latestValue`); the UltEvent is the only notification.
- `AnimatorSyncer` must sit on an Animator whose GameObject is enabled; it broadcasts every layer each network tick using `UnreliableToOtherClients`, and suppresses application within 0.05 s of the current state. In 1.14.3 `AnimatorSyncer.HasEntity` is only ever a public auto-property that nothing sets, so the `IsOwner` branch is dead and **the level host always broadcasts**, even for owned props. Content that expects the holder to drive the animator will disagree with the wire. `[INFERENCE from decompiled control flow]`

### 8.3 Needs code

- Any state not covered by the table above (custom health, ammo counters not using `Gun`, minigame scores, custom UI sync, custom NPC behavior, world events).
- Server-authoritative validation and anti-cheat decisions.
- Cross-scene persistence or per-player module preferences beyond string metadata.
- Dynamically created objects that are not Marrow `Spawnable` crates (custom `GameObject`s) — you must implement create/despawn messages with your own IDs.

## 9. Testing and triage

### 9.1 Setup

1. Confirm Fusion loaded: `Latest.log` contains `LabFusion v1.14.3` and the module banner after your `OnInitializeMelon`. If your banner is missing but Fusion's is present, your registration did not execute (dependency order/exception earlier in your mod).
2. Host: start Steam and log in first (Steamworks init is required even for PCVR). In game, use the Fusion menu to host a Sandbox lobby, or call `NetworkHelper.StartServer()`. `NetworkInfo.IsHost` becomes true and `GetServerCode()` returns a code.
3. Client: join by server code (`NetworkHelper.JoinServerByCode(code)`), Steam friends list, or the Fusion lobby list. `NetworkInfo.IsClient` is true only when not host.
4. Two clients on one machine is not supported by the Steam layer (one Steam client/account per OS session). Use a second PC/account, or a Quest + FusionHelper for the `Proxy` layer. There is no dedicated-server mode in 1.14.3. `[INFERENCE from SteamNetworkLayer/ProxyNetworkLayer]`
5. Test content prerequisites explicitly: install the pallet that owns every barcode you spawn on **both** peers before testing; then test once with it removed to see the failure mode (missing spawn vs ModIO download attempt).

### 9.2 Test matrix

| Case | Expected |
|---|---|
| Module registration | Banner logged once; `ModuleManager.Modules` contains one instance |
| Singleplayer (no server) | Every send is a no-op; no exceptions; handlers never run |
| Host-only action | Host applies locally; clients receive state |
| Client request → host | Host logs `received.Sender` correctly; response reaches all clients |
| Late join after state change | New client receives catchup snapshot; no stale defaults |
| Scene change with 2 players | `Purgatory` true only while a missing level downloads; `IsLevelNetworked` false while loading; `OnAllPlayersLoaded` fires once; old entity IDs are gone |
| Owner disconnect | Entity ownership removed; object can be reclaimed; no exceptions |
| Missing content barcode | Deterministic failure: no object, log line or download attempt |
| Disconnect/reconnect | No duplicate handlers (register once per process); no stale static references |

### 9.3 Failure table

| Symptom | Likely cause | Fix |
|---|---|---|
| Module banner absent | Registration not called; Fusion missing; assembly name contains `System` when using `LoadModules`; exception earlier in `OnInitializeMelon` | Call `RegisterModule<T>()` from a Fusion-only method; add `MelonAdditionalDependencies`; rename assembly; read log |
| `TypeLoadException` at startup | Fusion not installed/older, or a Fusion type is referenced in a method JITted without Fusion | Isolate Fusion code in a separate method/assembly; check `FindMelon("LabFusion", ...)` |
| `ArgumentException: Handler X was already registered` | Module registered twice, or two copies of the module assembly loaded | Register once; deduplicate assembly loads |
| `Handler X's hashed tag ... conflicts` | Same `AssemblyName` + handler full name in two loaded assemblies, or stale duplicate DLL | Remove duplicate DLL; change namespace/assembly |
| Messages sent, nothing received | Handler not registered on receiver; assembly renamed between peers; wrong route (`ToClients` from client is not handled by host); module absent on peer | Register on all peers; ship identical assembly; use `ToOtherClients`/`ToServer`; verify both logs |
| Host never reacts to client action | Client used `ToClients` (server relays without handling) | Send `ToServer`, or `ToOtherClients` |
| Sender's own callback never runs | `ToOtherClients` excludes the sender by design | Apply locally before sending |
| `IndexOutOfRangeException` while sending or handling | Field order/type mismatch between module versions; underestimated `GetSize` on send; truncated/missing field on receive | Version the protocol; omit or correctly size `GetSize`; test both builds |
| Handler logs `Failed handling message of type ...` every tick | Deserialization throw, null ref on missing entity, scene object not found | Log `Sender`/route; null-check `TryGetEntity`; check content parity |
| `NetworkAssetSpawner` callback never fires | Callback only fires for the requesting client; spawn rejected (blacklist, `Singleplayer Only`, missing crate) or the request never reached the host | Check the requester's log, the host log, content parity, and the barcode |
| Object appears on some clients only | Missing pallet/barcode; download disabled or ModIO lookup failed | Install content on all peers; enable `DownloadSpawnables`; verify `CrateFilterer.HasCrate` |
| Scene props drift or don't sync until touched | No `NetworkEntity` until interaction | Use `PropSender.SendPropCreation` for props that must always sync; ensure identical hierarchy |
| RPC variable `SetValue` returns false | Not level-networked; `RequiresOwnership` and caller is not owner (or static and not host) | Send from owner/host; check `NetworkSceneManager.IsLevelNetworked` |
| RPC component does nothing | Component on a disabled GameObject (no `Awake`), or not present in the loaded content | Enable the object; verify both peers loaded the same content |
| Late joiner sees defaults | No catchup handler; handler registered after join | Subscribe `OnPlayerServerCatchup`; send snapshot on join |
| Everything desyncs after scene load | Stale entity IDs/static caches; handler re-registration attempted | Reset caches on loading/purgatory; never re-register handlers |
| Connection denied with version text | Fusion major.minor mismatch (`Server is on an older/newer version`) | Match Fusion versions on all peers |
| Quest client cannot join PC host | Proxy layer/ FusionHelper not running, or wrong layer selected | Start FusionHelper, check `ClientSettings.NetworkLayerTitle` (`Proxy`) |
| Crash on disconnect | Module static state references destroyed `PlayerID`/`NetworkEntity`/Unity objects | Unsubscribe hooks; null-check and clear on `OnDisconnected`/`OnPlayerLeft` |

## 10. Gotchas

- `OnModuleUnregistered` is dead code in 1.14.3; there is no supported teardown. Design for process lifetime.
- No module/version handshake. If a peer lacks your module, all your messages are dropped with zero log output. Include a version byte in your data and log unknown versions.
- Handler hash includes the assembly name; renaming your DLL or changing a handler's namespace breaks compatibility with older installs.
- `GetSize()` is a hard capacity, not a trim hint (contrary to a loose reading of the wiki). A too-small value can throw while writing.
- `ModuleMessageManager.RegisterHandler` throws on duplicate type or tag conflict; no unregister API exists.
- `ModuleMessageHandler.Handle` is sealed; override `OnHandleMessage`, not `Handle`.
- `ExpectedReceiver` violations are logged, not fatal, and do not disconnect the peer.
- Sender IDs are small IDs (byte), not Steam IDs; map through `PlayerIDManager.GetPlayerID(byte)`. Do not send `PlayerID` objects in data.
- `NetworkInfo.HasServer` means "host or client"; use `IsHost` for authority and `IsClient` for non-host.
- `NetworkSceneManager.IsLevelNetworked` is false in purgatory/loading; all spawn/RPC paths silently no-op or return false.
- `NetworkEntity` IDs are host-allocated and reused after unregister; never persist them across scenes.
- `ReceivedMessage.PlatformID` is populated for server-handled reads (Steam ID); it is not a stable gameplay identifier for clients.
- Content barcodes are the only cross-peer asset identity. Prefab paths, instance IDs, and scene object references are not.
- `Desyncer` only affects `CrateSpawner` in 1.14.3; it is not a generic opt-out.
- `RPCVariable`/`RPCEvent` on a disabled GameObject never initializes (wiki warning, confirmed by `Awake`-only registration).
- `AnimatorSyncer` has no late-join snapshot; a joining client sees the current animator state only after the host's next tick. Continuous animation makes this acceptable; one-shot triggers do not — use `RPCEvent`.
- `PlayerID.Metadata` values are strings and removed only by player cleanup; `TryRemoveMetadata` is unimplemented for players. Do not use metadata as a reliable key-value store.
- The host also runs the game; heavy host-side validation in a message handler blocks rendering. Keep handlers bounded and avoid `Thread.Sleep`/blocking IO.

## 11. Verification notes

- `C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd -l c "N:\<BONELAB_INSTALL>\Mods\LabFusion.dll"` enumerated 700+ types; targeted decompiles used for every member table:
  - `LabFusion.SDK.Modules.{Module, ModuleManager, ModuleLogger, ModuleMessageHandler, ModuleMessageManager}`
  - `LabFusion.Network.{ModuleMessage, MessageRelay, MessageSender, MessageHandler, NativeMessageHandler, NetMessage, MessageRoute, ReceivedMessage, CommonMessageRoutes, NetworkInfo, NetworkLayer, NetworkLayerManager, NetworkLayerDeterminer, CatchupManager}`; `LabFusion.Scene.NetworkSceneManager`; `LabFusion.RPC.NetworkAssetSpawner`
  - `LabFusion.Network.Serialization.{INetSerializable, INetSerializer, NetWriter, NetReader, NetSerializerExtensions, SizeExtensions}`
  - `LabFusion.Entities.{NetworkEntity, NetworkEntityManager, EntityIDManager, EntityComponentManager, NetworkProp}`
  - `LabFusion.SDK.Extenders.{AnimatorSyncerExtender, OwnershipEventsExtender, RPCEventExtender, RPCVariableExtender, VoiceProxyExtender}`
  - `LabFusion.Marrow.Integration.{AnimatorSyncer, RPCEvent, RPCVariable, RPCInt/Float/Bool/String/Vector3, OwnershipEvents, Desyncer, PlayerEvents, ServerEvents}`
  - `LabFusion.Marrow.Patching.{CrateSpawnerPatches, MarrowEntityPatches, PooleeDespawnPatch, SubBehaviourHealthPatches}`
  - `LabFusion.Senders.{PropSender, SpawnSender}`, `LabFusion.Marrow.GameObjectHasher`, `LabFusion.Utilities.{MultiplayerHooking, AssemblyUtilities}`
- Compile verification: `_research/fusion/verify/FusionSkeleton.csproj` (net6.0) references `Mods\LabFusion.dll`, `Il2CppSLZ.Marrow.dll`, UnityEngine modules, and BoneLib. It builds `FusionSkeleton.cs` containing a `MelonMod` with `[assembly: MelonInfo]` and `[assembly: MelonAdditionalDependencies("LabFusion")]`, the module, `ModuleMessageHandler`, `INetSerializable` data, `MessageRelay.RelayModule`, `NetworkAssetSpawner.Spawn`, `CatchupManager.OnPlayerServerCatchup`, `NetworkSceneManager.OnPlayerLoadedIntoLevel`, and `PlayerID.Metadata.Metadata.TrySetMetadata`. Result: `Build succeeded. 0 Warning(s) 0 Error(s)`. No game launch or multiplayer session was performed.
- `[local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log:71]` confirms the installed Fusion version and MelonLoader version; line 67 confirms the Fusion data directory.
- `grep` over the decompiled assembly confirmed: `OnModuleUnregistered` has no invoker; `ModuleManager.LoadModules` is only called with `FusionAssembly` and the embedded Bonelab support assembly; `NativeMessageTag.Module = 200`; `NetworkTickManager.TickRate = 20f`; `ModuleMessageManager` silently ignores unknown tags; `RegisterHandler` throws on duplicate/conflict; `NetWriter.Create` has no growth path.
- Wiki claims cross-checked against code where possible: module registration/lifecycle, `GetSize` guidance (code contradicts the "trimmed" statement: capacity is fixed), RPC ownership gating, disabled-GameObject warning, and the free script-sync list. Where the wiki is ambiguous (self-delivery of `ToClients`), the code path is stated and marked `[INFERENCE]` in §3.3.

## Open questions

- Exact host self-delivery timing for `ToClients`/`ToOtherClients` through Steam's local loopback was not measured in a live session; the code path is inferred from `SteamSocketManager.OnConnected` registering the host's own Steam ID and `SteamSocketHandler.BroadcastToClients`. A live two-peer test should record whether the host handler runs before or after the originating call returns.
- Whether `EntityComponentManager.RegisterComponent<T>()` from an external module remains stable across Fusion versions is unverified; treat custom extenders as unsupported until tested on two peers with identical module DLLs.
- NPC health values beyond death are not synchronised (only `PuppetMasterKill` is); the exact client-visible health-bar behavior on non-owner clients was not tested in-game.
- Fusion's ModIO barcode-to-mod resolution for third-party pallets (not Fusion Content) was not exercised; `CrateFilterer.GetModID` requires a `PalletManifest` with a ModIO listing, so plain local pallets likely cannot be auto-downloaded. `[UNVERIFIED]`
