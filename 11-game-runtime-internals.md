---
title: BONELAB game runtime internals (decompiled Marrow + Assembly-CSharp)
applies_to: BONELAB 1.744.58126 (Unity 2021.3.16f1, MelonLoader 0.7.2, Il2CppInterop 1.5.1); contrasts Marrow SDK 1.2.0
confidence: high (names/signatures/fields), medium (behaviour; IL2CPP bodies are interop stubs)
last_verified: 2026-12-10
---

# BONELAB game runtime internals

Read from the interop assemblies dumped by MelonLoader/Cpp2IL at `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies` `[game: Il2CppSLZ.Marrow.dll, Assembly-CSharp.dll]`. Every method body there is an `IL2CPP.il2cpp_runtime_invoke` stub: **names, types, fields, base types and attributes are reliable; bodies are not**. Behavioural claims not backed by a name/attribute/enum value are marked `[INFERENCE]`.

## TL;DR

- Interop prefixes namespaces with `Il2Cpp` (`SLZ.Marrow` → `Il2CppSLZ.Marrow`), nested types use `+` (`Il2CppSLZ.Marrow.Gun+FireMode`). In mod code you write `Gun` after `using Il2CppSLZ.Marrow;`.
- Spawning is game-only: `SLZ.Marrow.Pool.{AssetSpawner,Pool,Poolee,SpawnPolicy}` and `SLZ.Marrow.Data.{Spawnable,SpawnPolicyData}` do not exist anywhere in SDK 1.2.0.
- `AssetSpawner.Spawn(Spawnable, …)` is the single runtime spawn entry point; `Pool` caches per barcode, `SpawnPolicy` enforces `GROW/REUSEOLDEST/REUSENEWEST/REUSENONE`, `Poolee` marks the instance.
- `CrateSpawner` is `partial`: SDK ships fields + two hollow methods (`throw new NotImplementedException()`); the game adds `policyData`, `shouldSpawn`, `_spawnable`, `SpawnSpawnableAsync`, `ReSpawnSpawnable`, `RunQuery`.
- `AssetWarehouse` is the one surface that is nearly identical in SDK and game (`Instance`, `ready`, `TryGetCrate<T>`, `OnReady`); the game adds folder/ModIO/catalog/manifest loading and `Init()`.
- `RigManager` is the player hub; `Hand` performs attaches (`AttachObject`, `m_CurrentAttachedGO`); `Grip : HandReciever`; damage is `Health.TAKEDAMAGE` overridden by `Player_Health`.
- Weapons are in `Il2CppSLZ.Marrow` (not Bonelab): `Gun : SpawnEvents`, `Magazine : SpawnEvents`, `MagazineState` (a class, not an enum), `AmmoInventory`, `GunManager`, `GunSFX`.
- NPC stack is a **game-side fork of PuppetMaster inside Marrow**: `Il2CppSLZ.Marrow.PuppetMasta.*`, not `Il2CppRootMotion.dll`, not the SDK.
- Culling = `ZoneCullManager` + per-entity `InactiveStatus` (`InactiveStates` flags); zones feed it through `ZoneLink.priority` / `ZoneLink.zoneLinks`.
- VoidLogic spans `VoidLogic.Core` (interfaces, `NodeState`), `VoidLogic.Engine` (`VoidLogicManager`) and game nodes (`ZoneTriggerNode`); the manager's `_step1…_step4` method names expose the pipeline.
- Existence ≠ safety: `CallerCount(0)` methods, struct-returning stubs and static events are the usual crash/leak sources (see §9 safety rules and Gotchas).

## 0. Assemblies and namespace ownership

| Assembly | Classes | Carries |
|---|---:|---|
| `Il2CppSLZ.Marrow.dll` | 986 | Pool, Warehouse, Data, AI, Zones, Interaction, PuppetMasta, Gun, Rig, SceneStreaming |
| `Assembly-CSharp.dll` | 2083 | `Il2CppSLZ.Bonelab.*` (UIRig, SaveData, ZoneCheckpoint, VoidLogic nodes), `Il2CppSLZ.Interaction.*` |
| `Il2CppSLZ.Marrow.VoidLogic.Core.dll` | 14 | `IVoidLogicNode/Sink/Source/Sensor/Actuator`, `NodeState`, `PortInfo`, `PortMetadata`, `VoidLogicSubgraph` |
| `Il2CppSLZ.Marrow.VoidLogic.Engine.dll` | 3 | `VoidLogicManager`, `GraphUpdate` |
| `Il2CppSLZ.Algorithms.dll` | 6 | `SLZ.Algorithms.{Collections,Math,Strings}`, `SLZ.Marrow.Graphs.DirectedGraph<T>` |
| `Il2CppSLZ.Algorithms.Unity.dll` | 1 | `SLZ.Algorithms.Unity.InterfaceAttribute` |
| `Il2CppSLZ.Serialize.dll` | — | ObjectStore/JObject used by `Crate.Pack/Unpack` |

| Type(s) | Namespace | Assembly |
|---|---|---|
| `Gun`, `Magazine`, `MagazineState`, `AmmoInventory`, `AmmoGroup`, `GunManager`, `GunSFX` | `SLZ.Marrow` | Marrow |
| `Spawnable`, `SpawnPolicyData`, `MagazineData`, `CartridgeData`, `SurfaceData`, `AttackType` | `SLZ.Marrow.Data` | Marrow |
| `AssetSpawner`, `Pool`, `Poolee`, `SpawnPolicy`, `SpawnEvents` | `SLZ.Marrow.Pool` | Marrow |
| `PuppetMaster`, `BehaviourBaseNav`, `BehaviourPuppet`, `SubBehaviourHealth`, `BaseEnemyConfig` | `SLZ.Marrow.PuppetMasta` | Marrow (fork) |
| `AIBrain`, `Encounter`, `EncounterProfile`, `SpawnGroup`, `RoamArea`, `NPCProfile` | `SLZ.Marrow.AI` | Marrow |
| `MarrowEntity`, `MarrowBody`, `MarrowBehaviour` | `SLZ.Marrow.Interaction` | Marrow |
| `Attack`, `IAttackReceiver` | `SLZ.Marrow.Combat` | Marrow |
| `UIRig`, `Saveable`, `ZoneCheckpoint`, `SaveData.Save`, `SaveData.DataManager` | `SLZ.Bonelab*` | Assembly-CSharp |

## 1. Spawn pipeline

### 1.1 Type map

| Type | Base | Role |
|---|---|---|
| `AssetSpawner` | `MonoBehaviour` | static façade; owns pools + policy bookkeeping |
| `Pool` | `System.Object` | one barcode → `Poolee` pool, template `GameObject` |
| `Poolee` | `MonoBehaviour` | per-instance marker, pool callbacks, `ID` |
| `SpawnPolicy` / `VFXSpawnPolicy` | `System.Object` / `SpawnPolicy` | size/reuse + VFX throttling |
| `Spawnable` / `VFXSpawnable` | `System.ValueType` (struct) | crate ref + policy data, passed by value |
| `SpawnPolicyData` / `VFXSpawnPolicyData` | `ScriptableObject` | serialized policy config |
| `CrateSpawner` / `CrateSpawnerGrid` | `MonoBehaviour` | level-placed / grid spawner (grid is game-only) |
| `SpawnableCrate` | `GameObjectCrate : CrateT<GameObject> : Crate : Scannable` | warehouse entry; declares no own members |

### 1.2 `AssetSpawner` (static)

Fields: `static bool _hasInstance`; `static AssetSpawner _instance`; `Dictionary<Barcode,Pool> _barcodeToPool`; `Dictionary<Poolee,SpawnPolicy> _pooleeToPolicy`; `Dictionary<int,SpawnPolicy> _policySpawns`; `List<Pool> _poolList`; `static ulong _spawnCount`.

```csharp
void  Instantiate();                       ulong GetNewID();
void  Register(Spawnable spawnable);       UniTask RegisterAsync(Barcode barcode);
UniTask InstantiateForWarmupAsync(Spawnable spawnable);
void  Spawn(Spawnable spawnable, Vector3 position = default, Quaternion rotation = default,
            Nullable<Vector3> scale = null, Transform parent = null, bool ignorePolicy = false,
            Nullable<int> groupID = null, Action<GameObject> spawnCallback = null,
            Action<GameObject> despawnCallback = null);
UniTask<Poolee> SpawnAsync(Spawnable spawnable, …same six args…, Action<GameObject> recycleCallback = null);
void  Clear(Poolee poolee);                void Despawn(Poolee poolee);
```

### 1.3 `Pool` / `Poolee`

`Pool` fields: `SpawnableCrate _crate`, `bool _hasTemplateObject`, `bool _isTemplateLoading`, `GameObject _templateObject`, `Transform _parentTransform`, `string _prefabName`, `List<Poolee> _objects/_despawned/_spawned`. Methods: `Pool(SpawnableCrate sc, Transform rootTransform = null)`; `UniTask<Poolee> Spawn(Vector3 position = default, Quaternion rotation = default, Nullable<Vector3> scale = null, Transform parent = null, bool forceInstantiation = false)`; `void Clear(Poolee)`; `void Despawn(Poolee poolee, bool skipDisable = false)`.

`Poolee` fields: `static ComponentCache<Poolee> _cache`/`Cache`, `SpawnableCrate _SpawnableCrate_k__BackingField`/`SpawnableCrate`, `ulong _ID_k__BackingField`/`ID`, `bool _isInPool`/`IsInPool`, `List<IPoolable> _poolables`, `bool _hasBeenInitialized`, `Action<GameObject> OnSpawnDelegate/OnDespawnDelegate/OnRecycleDelegate`. Methods: `Awake/OnEnable/OnDestroy`, `OnInitialize()`, `OnSpawnEvent()`, `OnSpawn()`, `OnDespawnEvent()`, `OnDeinitialize()`, `OnRecycleEvent()`, `Despawn()`, `RegisterPoolable(IPoolable)`, `DeregisterPoolable(IPoolable)`.

Lifecycle `[INFERENCE: member names + generated `_Spawn_b__10_0` predicate]`: template instantiated once → free instance reused (`OnRecycleEvent`) or new activated (`OnInitialize` → `OnSpawnEvent`/`OnSpawn`) → `AssetSpawner.Despawn(poolee)` → `Pool.Despawn(poolee, skipDisable)` → `OnDespawnEvent()` → disabled, `IsInPool = true`. `Clear` removes from the pool (level unload). `IPoolable` registered on the `Poolee` replaces `OnEnable`-style init.

### 1.4 Policies / data

`SpawnPolicy`: `List<Poolee> _poolees`, `int _requestedSpawns`, `SpawnPolicyData _data`; `SpawnPolicy(SpawnPolicyData)`; `virtual UniTask<Poolee> Spawn(Pool, Vector3 = default, Quaternion = default, Nullable<Vector3> = null, Transform = null)`; `virtual UniTask<Poolee> SpawnFromPool(…same…)`; `void Clear(Poolee)`; `virtual bool Despawn(Pool, Poolee)`. `VFXSpawnPolicy` adds `double _timeOfLastSpawn`, `Poolee _lastSpawn`, `new VFXSpawnPolicyData _data`; overrides `Spawn` only.

| `SpawnPolicyData` field | Type | `VFXSpawnPolicyData` field | Type |
|---|---|---|---|
| `groupByCrate` | `bool` | `spawnFrequency` | `float` |
| `maxSize` | `int` | `spawnDistance` | `float` |
| `mode` | `SpawnPolicyData.PolicyRule` | `spawnStackDistance` | `float` |
| `skipDisable` | `bool` | `spawnStackCount` | `int` |

`enum PolicyRule { GROW, REUSEOLDEST, REUSENEWEST, REUSENONE }`. `struct Spawnable { SpawnableCrateReference crateRef; SpawnPolicyData policyData; bool IsValid(); }` `struct VFXSpawnable { VFXCrateReference crateRef; VFXSpawnPolicyData policyData; bool IsValid(); }`

**`ignorePolicy`** bypasses the `SpawnPolicy` instance (hence `maxSize`, reuse rule, VFX distance throttle) and spawns through `Pool.Spawn(..., forceInstantiation: true)`; the object is not registered in `_pooleeToPolicy`, so nothing reclaims it later `[INFERENCE: `_pooleeToPolicy`/`_policySpawns` bookkeeping + the only `bool` on the route + `Pool.Spawn`'s `forceInstantiation`]`. Use for one-shot scripted props, never for guns/NPCs the player owns.

### 1.5 `CrateSpawner` / `CrateSpawnerGrid`

| Field | Type |
|---|---|
| `spawnableCrateReference` | `SpawnableCrateReference` |
| `policyData` | `SpawnPolicyData` |
| `crateQuery` / `useQuery` / `manualMode` | `CrateQuery` / `bool` / `bool` |
| `onSpawnEvent` | `OnSpawnEvent` |
| `previewMeshInPlaymode` / `playmodePreviewMaterial` | `bool` / `Material` |
| `_spawnListeners` / `_recycleListeners` | `List<ISpawnListenable>` / `List<IRecycleListenable>` |
| `_onPooleeSpawn` / `_onPooleeDespawn` / `_onPooleeRecycle` | `Action<GameObject>` |
| `shouldSpawn` | `Func<bool>` |
| `_spawnedSpawnable` / `_spawnable` | `GameObject` / `Spawnable` |
| `_runtimeMeshGenerated` / `_runtimeMeshAsset` | `bool` / `MarrowAsset` |

Methods: `Awake()`, `OnPersistentLoad()`, `OnPooleeSpawn/Despawn/Recycle(GameObject)`, `SpawnableCrateReference GetCrateReference()`, `void SpawnSpawnable()`, `void SetSpawnable()`, `UniTask<Poolee> SpawnSpawnableAsync(bool isHidden = false)`, `void ReSpawnSpawnable()`, `void RunQuery()`, `void CreateRuntimePreview()`, `RegisterSpawnEventListener(ISpawnListenable)` (+`IRecycleListenable` overloads) and `Unregister…`. SDK copy is `partial` and contains only `spawnableCrateReference`, `crateQuery`, `useQuery`, `manualMode`, `onSpawnEvent`, `GetCrateReference()`, plus hollow `SpawnSpawnable`/`SetSpawnable` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64]` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:70]` — that is why `SpawnSpawnable()` throws in-editor and works in-game.

`CrateSpawnerGrid` (game-only): `BoxCollider boxCollider`, `bool allPallets`, `List<PalletReference> pallets`, `float margin`, `float padding`, `bool invertDirection`, `bool manualSpawn`, `List<SpawnableCrateReference> cratesToExclude`, `List<CrateSpawner> crateSpawners`, `List<float> rowMarkers`, `List<float> longestLengths`; `SpawnGrid()`, `UniTask SpawnGridAsync()`.

### 1.6 Recipe

```csharp
using Il2CppSLZ.Marrow.Data; using Il2CppSLZ.Marrow.Pool; using Il2CppSLZ.Marrow.Warehouse;
var sp = new Spawnable { crateRef = new SpawnableCrateReference("my.pallet.crate"), policyData = null };
AssetSpawner.Spawn(sp, pos, rot);                    // fire-and-forget
Poolee p = await AssetSpawner.SpawnAsync(sp, pos, rot);
AssetSpawner.Despawn(p);
```

`SpawnableCrateReference(Barcode)`, `(string)`, `()` and `Barcode(string newId)` all exist `[game]`.

## 2. Warehouse runtime

### 2.1 `AssetWarehouse` (game)

| Member | Type |
|---|---|
| `Instance` | `static AssetWarehouse` (property in game, field in SDK) |
| `ready` | `static bool` |
| `_onReady` | `static Action` |
| `_initializing` / `initialized` / `_initialLoaded` | `bool` |
| `palletManifests` | `Dictionary<Barcode,PalletManifest>` |
| `modioPalletManifestsLookup` | `Dictionary<int,PalletManifest>` |
| `loadedCatalogs` | `List<string>` |
| `gamePallets` | `HashSet<Barcode>` |
| `marrowGames` / `marrowGameLocations` | `Dictionary<string,MarrowSettings>` / `Dictionary<string,string>` |
| `palletToMarrowGameLookup` | `Dictionary<Barcode,MarrowSettings>` |
| `_inventoryRegistry` / `_oldBarcodeInventoryRegistry` | `Dictionary<Barcode,Scannable>` |
| `_palletRegistry` / `_crateRegistry` / `_dataCardRegistry` | `Dictionary<Barcode,Pallet/Crate/DataCard>` |
| `_allTags` | `List<string>` |
| `OnChanged` / `OnPalletAdded` / `OnCrateAdded` / `OnDataCardAdded` | `Action` / `Action<Barcode>` |

Query API: `static void OnReady(Action)`, `UniTask InitAsync()`, `void Init()`, `AssetWarehouse(bool autoInit = true)`, `UniTask LoadInitialPalletsAsync()` (+`_Build`, `_Editor`), `bool TryGetPallet(Barcode, out Pallet)`, `bool TryGetCrate(Barcode, out Crate)`, `bool TryGetCrate<T>(Barcode, out T)`, `TryGetDataCard<T>`, `TryGetScannable`, `TryGetScannable<T>`, `HasCrate(Barcode)`, `HasCrate<T>(Barcode)`, `HasPallet/HasDataCard/HasScannable`, `int CrateCount()`, `List<Crate> GetCrates()`, `List<T> GetCrates<T>(ICrateFilter<T> = null)`, `int PalletCount()`, `List<Pallet> GetPallets()`, `bool UnloadCrateAsset(Crate, bool forcedUnload = false)`, `void UnloadCrate/UnloadPallet/UnloadAllPallets`, `void AddPallet/AddCrate/AddDataCard`, `void ReloadPallet(Barcode)`, `void DeletePallet(Barcode)`.

### 2.2 Loading (game-only)

`LoadPalletsFromModsFolderAsync()`, `LoadPalletsFromFolderAsync(string)`, `UniTask<bool> LoadPalletFromFolderAsync(string palletPath, bool updateCatalog = false, string customCatalog = null, ModListing modListing = null)`, `UniTask LoadMarrowGame(MarrowSettings, string contentPath)`, `UniTask LoadGamePallets(MarrowSettings, string contentPath, bool loadStandalonePallets = true)`, `UniTask LoadInternalGamePallets()`, `UniTask<bool> LoadPalletFromMarrowGame(Barcode, string palletPath)`, `UniTask<bool> LoadPalletAsync(Pallet, string palletPath, bool updateCatalog = false, string customCatalog = null, ModListing = null, bool loadDataCards = true)`, `LoadAndUpdatePalletManifest(Pallet, ModListing, string palletPath, string catalogPath, IResourceLocator = null)`, `TryLoadCachedPalletManifest(out PalletManifest, string manifestPath, out string json)`, `TryGetPalletManifest(Barcode, out PalletManifest)`, `UpdatePalletManifest(PalletManifest, string json = "")`, `CachePalletManifest(PalletManifest)`, `LoadPalletDataCards(Pallet, bool mutablePallet)`.

Order `[INFERENCE: state-machine names `_InitAsync_d__37`, `_LoadInitialPalletsAsync_Build_d__44`, `_LoadInternalGamePallets_d__107`, `_LoadGamePallets_d__108`, `_LoadPalletsFromModsFolderAsync_d__105`]`: `InitAsync` → `LoadInitialPalletsAsync` (`_Build`/`_Editor`) → `LoadInternalGamePallets` → `LoadGamePallets` per MarrowGame → `LoadPalletsFromModsFolderAsync` → per pallet `LoadPalletFromFolderAsync` → `LoadPalletAsync` → `LoadAndUpdatePalletManifest` + `LoadPalletDataCards` → `ready = true` + `_onReady`. Before `ready`, every barcode lookup fails.

### 2.3 Pallet types

- `RuntimePallet : Pallet` — exactly `IResourceLocator catalog`, `AsyncOperationHandle catalogOperationHandle`, `string catalogPath`.
- `PalletManifest` (sealed) — `Barcode _palletBarcode`/`PalletBarcode`, `string _palletPath`/`PalletPath`, `_catalogPath`/`CatalogPath`, `_version`/`Version`, `_installedDate`/`InstalledDate`, `_updatedDate`/`UpdatedDate`, `ModListing _modListing`/`ModListing`, `Pallet _pallet`/`Pallet`, `IResourceLocator _catalog`/`Catalog`, `string _manifestPath`/`ManifestPath`, `bool _active`/`Active`, `static string EXTENSION_NAME`; `SetInstalledDateToNow()`, `SetUpdateDateToNow()`, `static GetManifestPath(Pallet)`, `static PalletManifest CreateManifest(Type)`, `CopyTo(PalletManifest)`, `Pack/Unpack`.
- `Pallet : Scannable` — `_author`, `_version`, `_sdkVersion`, `_internal`, `_crates`, `_dataCards`, `_tags`, `_changeLogs`, `_palletDependencies` (+ matching properties); `static string PALLET_JSON_FILENAME`; `GetScannables(ref List<Scannable>)`, `IsInMarrowGame()`, `static Pallet CreatePallet(string title, string author, bool generateBarcode = true)`.

### 2.4 `MarrowGame` (`SLZ.Marrow.Utilities`, static, game-only)

`static AssetWarehouse assetWarehouse`, `static MarrowSettings marrowSettings`, `static XRApi xr`, `static MarrowPlayerLoop playerLoop`, `static Action<string> OnLogUpdate`, `static Action _onReady`, `static bool IsInitialized` (backing `_IsInitialized_k__BackingField`); `static void RuntimeInitializeAfterAssembliesLoaded()`, `static void RegisterOnReadyAction(Action)`, `static UniTask Initialize(string appId)`, `static UniTask TryInitializeXRApi()`, `static void OnApplicationQuit()`. Absent from SDK source: `grep -rn "class MarrowGame"` over the 1.2.0 package returns nothing `[local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0]`.

### 2.5 SDK vs game

| Concern | SDK 1.2.0 | Game 1.744 |
|---|---|---|
| `Instance`, `ready`, `OnReady` | yes `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:32]` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:126]` | yes (properties) |
| `TryGetCrate` / `TryGetCrate<T>` | yes `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:340]` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:352]` | yes + `TryGetScannable`, `HasScannable` |
| Disk/mod loading, catalogs, manifests | editor simulation only | real (Addressables + ModIO) |
| `Init/InitAsync/(bool autoInit)` | no | yes |
| `RuntimePallet` | yes, 3 fields | yes, identical |
| `CrateSpawner` | partial + hollow | full + policy/listeners |
| `Spawnable`, `Pool`, `Poolee`, `AssetSpawner`, `MarrowGame` | **absent** | present |

## 3. Player, rig, interaction

### 3.1 `RigManager : MonoBehaviour`

| Field | Type |
|---|---|
| `controllerRig` / `remapHeptaRig` | `ControllerRig` / `RemapRig` |
| `animationRig` / `interpRig` / `virtualHeptaRig` | `AnimationRig` / `InterpRig` / `GameWorldSkeletonRig` |
| `physicsRig` | `PhysicsRig` |
| `inventory` / `health` / `activeSeat` | `Inventory` / `Health` / `Seat` |
| `_avatar`/`avatar` / `_avatarOnDeck` / `_avatarDirty` | `SLZ.VRMK.Avatar` / `Avatar` / `bool` |
| `_avatarID`/`avatarID` | `string` |
| `_avatarCrate`/`AvatarCrate` / `_calibrationAvatar`/`CalibrationAvatar` | `AvatarCrateReference` / `Avatar` |
| `_avatarCache` | `SerializableDictionary<Barcode,Avatar>` |
| `worldGrip` / `worldGripHandPose` | `WorldGrip` / `HandPose` |
| `remapRigs` | `Il2CppReferenceArray<Rig>` |
| `onAvatarSwapped` / `onAvatarSwapped2` | `Action` / `Action<Barcode>` |
| `OnPreAvatarEarlyUpdate` / `OnPostLateUpdate` | `Action` |
| `checkpointPosition` / `checkpointFwd` | `Vector3` |
| `_teleportQueued` / `_zeroVelocity` / `_leashed` | `bool` |
| `_leashPositionWorld` / `_leashRotationWorld` | `Vector3` / `Quaternion` |
| `_maxBounds` / `_minBounds` | `Vector2` |
| `_leashJoint1` / `_leashJoint2` | `ConfigurableJoint` |
| `bodyState` / `_bodyState` | `BodyState` |

`static ComponentCache<RigManager> _cache/Cache`; `Rig GetPhysInputRig()`; `SwitchBodyState(BodyState)`; `UniTask<bool> SwapAvatarCrate(Barcode barcode, bool cache = false, Action<bool> callback = null)`; `void SwapAvatar(Avatar)`; `bool SwitchAvatar(Avatar)`; `bool Teleport(Vector3 feetDestinationWorld, bool zeroVelocity = true)`; `bool Teleport(Vector3, Vector3 fwdSnap, bool zeroVelocity = true)`; `bool Teleport(Transform, bool zeroVelocity = true)`; `bool TeleportToPose(Vector3, Vector3 fwdSnap, bool zeroVelocity = true)`; `bool LeashPlayerCircle(Vector3 positionWorld, float minRadius, float maxRadius)`; `Vector3 UpdateLeashCircle(Vector3 headDelta)`; `void UnleashPlayer()`.

### 3.2 Rig family

| Type | Base | Distinctive members |
|---|---|---|
| `Rig` | `MonoBehaviour` | `OnRigEnable(bool reEnable)`, `OnEarlyUpdate`, `OnUpdate` virtuals |
| `HeptaRig` | `Rig` | body-pose solver base |
| `ControllerRig` | `HeptaRig` | `leftController`/`rightController` (`BaseController`), `IsMenuTapDisabled`, `_isPaused`, `GetController(Handedness)`, `GetCrouch()`, `GetPrimaryAxis()`, `SetAvatar(Avatar)` |
| `OpenControllerRig` | `ControllerRig` | `headset`, `trackedChest/ShoulderLf/ShoulderRt/ElbowLf/ElbowRt/Pelvis/KneeLf/KneeRt/FootLf/FootRt`, `tracker*` mirrors, `vrRoot`, `cameras`, `isRightHanded`, `quickmenuEnabled`, `OculusHandOffsetLf/Rt`, `leftHandOffset`/`rightHandOffset`, `static Action<bool> OnPauseStateChange` |
| `RemapRig` | `HeptaRig` | `maxVelocity`, `maxAcceleration`, `jumpVelocity`, `dragPerSec`, `brakingMult`, `doubleJumpPower`, `travState`, `vertState`, `jumpEnabled`, `doubleJump`, `onPlayerJump`, `NavMeshAgent _navAgent`, `_crouchTarget`, `_smoothTwist` |
| `PhysicsRig` | `Rig` | `marrowEntity`, `leftHand`/`rightHand`, `torso` (`PhysTorso`), `legLf`/`legRt` (`PhysLimb`), `softbody`, `artOutput` (`ArtRig`), `_impactProperties`, `_collisionCollectors`, `bodyMassState`, `onLadder`, `shutdown` |
| `MirrorControllerRig` | `ControllerRig` | spectator/mirror input |
| `UIRig` | `MonoBehaviour` (`SLZ.Bonelab`, Assembly-CSharp) | `static Instance`, `popUpMenu`, `uiHud`, `scaleOffset`, `controlPlayer`, `feedbackAudio`, `feedbackTactile`, `leftUIController`/`rightUIController`, `UI_AVATARSCALE(float armLength)` |

### 3.3 `Hand : MonoBehaviour`

Fields: `m_CurrentAttachedGO` (`GameObject`); `_AttachedReceiver_k__BackingField`/`AttachedReceiver`, `_mHoveringReceiver`/`HoveringReceiver`, `m_FarHoveringReciever`/`farHoveringReciever` (`HandReciever`); `manager` (`RigManager`); `handedness` (`Handedness`); `otherHand` (`Hand`); `_controller`/`Controller` (`BaseController`); `_skeleton`/`Skeleton` (`SkeletonHand`); `_animator`/`Animator` (`HandPoseAnimator`); `physHand` (`PhysHand`); `joint`/`tempJoint` (`ConfigurableJoint`); `rb`/`collider`; `slot` (`InventorySlot`); `hoverLayerMask`/`farHoverLayerMask`/`playerLayerMask` (`LayerMask`); `farHoverEnabled`, `_isWarmup`; `_GrabLock_k__BackingField`/`GrabLock`; `_hoverLocked_k__BackingField`/`hoverLocked`; `_indexButton`, `_indexButtonDown`, `_indexButtonUp`, `_indexTriggerAxis`. Events: `onRecieverAttached/Detached/HoverBegin/HoverEnd` (`Action<HandReciever>`), `onRTSkeleFixedUpdateDelegate` (`Action`), `onAnchorUpdate`/`onConnectedAnchorUpdate` (`Action<Hand,Vector3>`).

`SetManager(RigManager)`, `AttachObject(GameObject)`, `DetachObject()`, `DetachJoint(bool isQuick = false, Grip lastGrip = null)`, `PrepareJoint(GameObject, bool isSilent = false, Action OnBeforeAttach = null)`, `AttachJoint(GameObject)`, `CreateConfigurableJoint()`, `SetGripStrength(float)`, `SimpleTransform GetGripInHand()`, `bool HasAttachedObject()`, `HoverLock()`, `HoverUnlock()`, `IgnoreHostColliders(Grip)`, `UnignoreHostColliders(Grip)`, `DisableCollider()`, `EnableCollider()`, `GetIndexButton/Down/Up()`, `float GetIndexTriggerAxis()`. `AttachObject` is the low-level attach (no grip events); the normal grab path is `Grip` hover → `HandReciever.OnAttachedToHand` → `Hand.AttachObject` `[INFERENCE]`.

### 3.4 `Grip : HandReciever`

Fields: `isThrowable`; `gripColliders`/`additionalGripColliders` (`Collider[]`); `attachedHands` (`List<Hand>`); `_handStates` (`Dictionary<Hand,HandToGripState>`); `gripTargetsInBaseTarget` (`Dictionary<Hand,SimpleTransform>`); `handPose` (`HandPose`); `primaryMovementAxis`/`secondaryMovementAxis` (`Vector3`); `gripOptions` (`InteractionOptions`); `priority`, `minBreakForce`, `maxBreakForce`, `defaultGripDistance`, `gripDistance`, `radius` (`float`); `targetTransform` (`Transform`); `_marrowEntity` (`MarrowEntity`); `_isInteractionDisabled`/`IsInteractionDisabled`; `hasStartedToGrip`; delegates `attachedUpdateDelegate`, `attachedHandDelegate`, `detachedHandDelegate`, `hoverBegin/End/Update`, `farHoverBegin/End/Update`, `forcePullCompleteDelegate` (`Grip.HandDelegate`).

`VirtualController GetVirtualController(Hand)`, `virtual CheckHandPriority(ref HandGripPair, ref HandGripPair)`, `SimpleTransform GetNeutralTargetInWorld(Hand)`, `GetTargetInWorld/InBase(Hand)`, `SetTargetInBase(Hand, Vector3 = default, Quaternion = default)`, `SimpleTransform SetTargetInWorld(Hand, Vector3 = default, Quaternion = default)`, `RemoveTarget(Hand)`, `virtual float GetSwingLimit(Hand)`, `virtual float GetTwistLimit(Hand)`, `HasGripFlag/AddGripFlag/RemoveGripFlag(Hand, GripFlags)`, `virtual Vector3 GetPrimaryAxis/SecondaryAxis/TertiaryAxis(Hand = null)`, `virtual void SetupConfiguration(HandJointConfiguration)`, `virtual void UpdateJointConfiguration(Hand)`, `override DisableInteraction()/EnableInteraction()`, `ForceDetach(bool isQuick)`. `priority` is grip arbitration (`CheckHandPriority` is its only consumer) `[INFERENCE]`.

### 3.5 `HandReciever` / `BaseController`

`HandReciever : MonoBehaviour` — `IGrippable Host` (backing `_Host_k__BackingField`), `bool _isEnabled`/`IsEnabled`, `HandJointConfiguration _handJointConfig`/`HandJointConfig`, properties `IsFarHoverEnabled`, `IsStatic`, `HasRigidbody`, `HasHost`. Virtuals: `Awake`, `OnDestroy`, `DisableInteraction`, `EnableInteraction`, `SimpleTransform GetHostTransform()`, `ValueTuple<float,float,Vector3,Vector3> ValidateGripScore(Hand, SimpleTransform)`, `OnAttachedToHand`, `OnJointAttached`, `OnHandAttachedUpdate`, `OnHandHoverBegin/Update/End`, `OnFarHandHoverBegin/Update/End`, `OnDetachedFromHand`.

`BaseController : MonoBehaviour` — `Handedness handedness`, `ControllerRig contRig`, `XRControllerType Type`, `Haptor _haptor/haptor`, `GesturePose _gesturePose`, `bool isBelowGripThreshold`, `isGrabInputPressedFinal`/`isGrabInputReleasedFinal`, `float _gripForce`, `_primaryAxis`, `_solvedGrip`, `_solvedGripVelocity`, `Vector2 _thumbstickAxis`, `_touchPadAxis`, `bool _aButton/_bButton/_menuTap/_appMenu` (+Up/Down variants). Virtuals: `GetGesturePose(out float poseIntensity, bool forceUpdate = false)`, `OnUpdate()`, `OnFixedUpdate(float secFromNow = 0f)`, `OnVrFixedUpdate(Vector3 headPos, float deltaTime)`, `GetPrimaryInteractionButton/Down/Up()`, `GetSecondaryInteractionButton/Down/Up()`, `GetPrimaryInteractionButtonAxis()`, `GetSecondaryInteractionButtonAxis()`, `GetGripForce()`, `GetIndexCurlAxis()`, `GetMiddleCurlAxis()`, `GetRingCurlAxis()`, `GetPinkyCurlAxis()`, `GetThumbCurlAxis()`, `HasBeenGrabbed()`, `ClearHasBeenGrabbed()`, `GetLastTimeGrabbed()`.

### 3.6 `Health` / `Player_Health`

`Health : MonoBehaviour` — `RigManager _rigManager`, `HeadSFX _headSfx`, `HealthMode healthMode`, `prevHealthMode`, `float max_Health`, `curr_Health`, `bool alive`, `stunActive`, `deathIsImminent`, `Coroutine _deathRoutine`, `float cur_arm_lf/rt`, `cur_leg_lf/rt`, `stun_spine`, `stun_arm_lf/rt`, `stun_leg_lf/rt`, `usage_hips/spine/arm_lf/arm_rt/leg_lf/leg_rt`, `int Count`, `List<Matrix4x4> HitPoint`, `HitPos`, `Count_CUT`, `CutPoint`, `CutPos`, `float meshScaleFactor`, `hitScaleFactor`, `int NumberOfHits/NumberOfCuts`. Methods: `virtual Awake()`, `virtual void OnReceivedDamage(Attack attack, PlayerDamageReceiver.BodyPart part)`, `virtual void TAKEDAMAGE(float damage)`, `virtual void Dying(float damage)`, `virtual void Death()`, `virtual void Respawn()`, `virtual void SetFullHealth()`, `virtual void SetAvatar(Avatar)`, `void SetHealthMode(int)`, `void TeleportToCheckpoint()`.

`Player_Health : Health` adds `bool reloadLevelOnDeath`, `damageFromImpact`, `float mod_Impact`, `thr_Impact`, `useMask`, `LayerMask msk_Impact`, `mod_Minimal`, `GameObject[] prop_Hero`, `spawnHeroProps`, `Transform[] spawn_points`, `GameObject fx_death`, `SceneManager boneworks_SceneManager`, `slowMoOnDeath`, `deathTimeAmount`, `instaDeathTimeAmount`, `deathTimeReduction`, `playerDamageScore`, `playerDeathSaves`, `Transform uiTarget`, `Vector3 canvasOffset`; overrides `OnReceivedDamage`, `TAKEDAMAGE`, `Dying`, `Death`, `SetFullHealth`; adds `OnPuppetDeath(PuppetMaster)`, `ApplyKillDamage()`, `ToggleInstantDeathMode(bool)`, `LifeSavingDamgeDealt()`, `ShowHealthInstaDeathMode()`, `STARTDATA()`, coroutines `CoBrightenDeathSave`, `CoFadeVignette`, `CoFadeDeathVignette(float)`, `CoRegenHealth(float)`, `CoLowPassFilter(bool)`, `CoWaitAndReloadScene`, `CoWaitAndGoToRespawn`.

Static events — **three different delegate shapes**, verified from the nested delegate `Invoke` signatures:

```csharp
// Player_Health+PlayerDeath: Invoke()
public static event Player_Health.PlayerDeath OnPlayerDeath;
// Player_Health+PlayerDamageReceived: Invoke(float damageAmount)
public static event Player_Health.PlayerDamageReceived OnPlayerDamageReceived;
// Player_Health+PlayerDeathImminent: Invoke(bool isDying)
public static event Player_Health.PlayerDeathImminent OnDeathImminent;

// Subscribe with the matching shapes:
Player_Health.OnPlayerDeath += () => { };
Player_Health.OnPlayerDamageReceived += (float damage) => { };
Player_Health.OnDeathImminent += (bool isDying) => { };

[HarmonyPatch(typeof(Player_Health), nameof(Player_Health.TAKEDAMAGE))]
static class NoPlayerDamage { static bool Prefix() => false; }
```

## 4. Weapons

### 4.1 `Gun : SpawnEvents : MonoBehaviour`

| Field | Type |
|---|---|
| `roundsPerMinute`, `muzzleVelocity` | `float` |
| `fireMode` | `Gun.FireMode` |
| `fireCurve`, `returnCurve` | `CurveData` |
| `isSilenced`, `isSlideReleaseOnCollision`, `allowFireOnSlideGrabbed` | `bool` |
| `isCharged`, `isSlideLockedOnEmpty`, `isLoaded`, `isMagEjectOnEmpty` | `bool` |
| `muzzleFlareSpawnable` | `Spawnable` |
| `weaponSlot` | `WeaponSlot` |
| `ammoSocket` | `AmmoSocket` |
| `animator` / `host` / `entity` | `Animator` / `InteractableHost` / `MarrowEntity` |
| `internalMagazine`, `defaultMagazine` | `MagazineData` |
| `defaultCartridge` | `CartridgeData` |
| `slideVirtualController` | `SlideVirtualController` |
| `chargingHelperHighRes`, `chargingHelperLowRes`, `magazineHelperHighRes`, `magazineHelperLowRes` | `MeshRenderer` |
| `_chargingHandleHelperRenderer`, `_magazineHelperRenderer` | `Renderer` |
| `triggerGrip` / `otherGrips` | `Grip` / `Il2CppReferenceArray<Grip>` |
| `gunSFX` | `GunSFX` |
| `proxyOverride` | `TriggerRefProxy` |
| `shellSpawnTransform`, `shellOrientationTransform`, `firePointTransform` | `Transform` |
| `nextCartridgeGameObject`, `chamberedCaseGameObject`, `chamberedCatridgeGameObject` | `GameObject` |
| `_chamberedCartridgeArt`, `_chamberedCartridgeCaseArt`, `_nextCartridgeArt` | `FirearmCartridge` |
| `_hasChamberedCartArt`, `_hasChamberedCaseArt`, `_hasNextCartArt` | `bool` |
| `onFireDelegate` / `OnSlideUpdate` / `OnSlideGrabbed`, `OnSlideReleased`, `OnMagazineEjectDelegate` | `Action<Gun>` / `Action<float>` / `Action` |
| `isTriggerPulledOnAttach` | `bool` |

State: `_magState` (`MagazineState`), `_hasMagState`, `MagazineState` property, `isFiring`, `isTriggerPulled`, `isTriggerPressed`, `hasFiredOnce`, `pullAnimationPerc`, `returnAnimationPerc`, `pullAnimationSpeed`, `returnAnimationSpeed`, `roundsPerSecond`, `fireDuration`, `slideLockDuration`, `chamberedCartridge` (`CartridgeData`), `_wasInstaLoaded`, `_isUpdatingArt`, `_waitForEOF`, `_ammoInventory`, `animationState` (`AnimationStates`), `slideState` (`SlideStates`), `hammerState` (`HammerStates`), `cartridgeState` (`CartridgeStates`), `cachedVelocity`, `blinkHighlightCoroutine`, `overridePerc`, `isSlideOverride`, `_isSlideGrabbed`, `lastCompletedAnimation`, `leftOverTime`, `playAnimationStateCoroutine`. **`chamberedCatridgeGameObject` is misspelled in the shipped game** — reflection must use that spelling.

Nested enums: `FireMode { MANUAL, SEMIAUTOMATIC, AUTOMATIC }`; `AnimationStates { NONE, NEUTRAL, SLIDEPULL, SLIDEPULLREVERSED, SLIDERETURN, SLIDERETURNREVERSED, SLIDELOCKED, SLIDELOCKEDREVERSED, FIRE, FIRERETURN }`; `SlideStates { RETURNING, RETURNED, PULLING, PULLED, LOCKED }`; `HammerStates { UNCOCKED, COCKED }`; `CartridgeStates { NONE, UNSPENT, SPENT }`.

```csharp
void MakeStatic(); void MakeDynamic();
override void Awake(); override void OnPoolInitialize(); override void OnPoolDeInitialize();
void Start(); void OnDestroy(); void OnCollisionEnter(Collision); void Update();
UniTask InstantLoadAsync();
void Charge(); void OnMagazineInserted(); void OnMagazineRemoved(); UniTaskVoid UpdateMagazineArt();
FirearmCartridge ApplyBulletArt(GameObject go, Transform parent);
virtual int AmmoCount(); void CheckGunRequirements(); bool RequiresChargingHandle();
void SlideOverride(); void SlideOverrideReleased(); void SlideGrabbed(); void SlideGrabbedReleased();
void UpdateSlidePercentage(float perc); void SlidePull(); void SlideLocked(); void SlideRelease();
UniTaskVoid SpawnFlareAsync();
virtual void OnFire();        // protected virtual new
virtual void Fire();          // public virtual new
void CeaseFire();
void SetAnimationState(AnimationStates state, float perc);
void PlayAnimationState(AnimationStates state, float startPerc = 0f);
IEnumerator CoPlayAnimation(AnimationStates state, bool isReversed = false, float startPerc = 0f,
                            float duration = 1f, AnimationCurve curve = null);
void PullCartridge(); UniTaskVoid SpawnCartridge(Spawnable spawnableCartridge); void EjectCartridge();
void UpdateArt(); void CompleteSlidePull(); void CompleteSlideReturn();
void OnGripAttached(InteractableHost host, Hand hand); void OnGripDetached(InteractableHost host, Hand hand);
virtual void OnTriggerGripAttached(Hand hand); virtual void OnTriggerGripDetached(Hand hand);
virtual bool HasMagazine(); virtual void OnEntityCull(); virtual void OnEntityUncull();
```

Fire flow `[INFERENCE: `OnFire` is `CallerCount(0)` protected-virtual-new, `Fire` is `CallerCount(1)` public-virtual-new; `PullCartridge`/`EjectCartridge`/`SpawnFlareAsync` exist]`: `Fire()` → guards (`isFiring`, `roundsPerSecond`, slide/hammer state) → `OnFire()` → `PullCartridge()` → `SpawnFlareAsync()` → `EjectCartridge()`/`SpawnCartridge()`. Patch `OnFire` for per-shot effects.

### 4.2 Magazines and ammo

`MagazineState` (**class**, holds the live ammo): `MagazineData magazineData`, `CartridgeData cartridgeData`, `List<CartridgeData> _cartridges`, `Action<int> onAmmoChange`, `int AmmoCount { get; }`; `Initialize(CartridgeData catridgeData, int ammoCount)`, `Refill()`, `CartridgeData PullCartridge()`, `SetCartridge(int)`, `AddCartridge(int count, CartridgeData cart = null)`, `ClearMagazine()`, `CartridgeData GetCartridgeData()`.

`Magazine : SpawnEvents` — `MagazineState magazineState`, `AmmoPlug magazinePlug`, `Grip grip`, `Transform insertPointTransform`, `InteractableHost interactableHost`, `GameObject firstCartridgeTarget`, `secondCartridgeTarget`, `FirearmCartridge _firstCartridgeArt`, `_secondCartridgeArt`, `bool _isInitalized` (game typo), `_isArtHidden`, `_isMagazineClaimed`, `AmmoInventory _lastAmmoInventory`, `InventoryAmmoReceiver _lastAmmoInventoryReceiver`, `SimpleTransform ammoPouchOffset`, `bool isMagazineInserted`, `ignoreSecondBulletSpawn`; `IsClaimed()`, `Claim()`, `Initialize(CartridgeData, int)`, `UniTask InitializeAsync(CartridgeData, int)`, `ApplyBulletArt(GameObject, Transform)`, `OnAmmoChange(int)`, `OnGrab(Hand)`, `OnEject()`, `OnInsert()`, `HideBulletArt()`, `ShowBulletArt()`, `SetCartActive(FirearmCartridge, bool)`, `CheckBulletArt()`.

| Asset | Fields |
|---|---|
| `MagazineData : ScriptableObject` | `Spawnable spawnable`, `string platform`, `int rounds` |
| `CartridgeData : ScriptableObject` | `string _name`/`Name`, `ProjectileData projectile`, `Spawnable cartridgeSpawnable`, `Spawnable cartridgeCaseSpawnable` |
| `AmmoGroup : ScriptableObject` | `string KeyName`, `Il2CppReferenceArray<CartridgeData> cartridges` |
| `FirearmCartridge : SpawnEvents` | `Poolee _poolee`, `ShellSFX shellSfx`, `Renderer[] renderers`, `float startSpeed`, `startAxisSpeed`, `bool _isStatic`; `Despawn()`, `ForceInDirection(Vector3, Vector3, Rigidbody)`, `MakeStatic()`, `MakeDynamic()`, `SetRenderActive(bool)` |

`AmmoInventory : MonoBehaviour` (singleton `Instance`): `AmmoGroup lightAmmoGroup/mediumAmmoGroup/heavyAmmoGroup`, `Action onAmmoUpdate`, `Action<string,int> onAmmoUpdateCount`, `Dictionary<string,int> _groupCounts`, `Dictionary<string,string> _cartridgeToKey`, `Dictionary<string,int> _AmmoCountsByCartridge`, `Dictionary<CartridgeData,int> _cartridgeCounts`; `RegisterAmmoGroup(AmmoGroup)`, `ClearAmmo()`, `int GetCartridgeCount(CartridgeData)`, `int GetCartridgeCount(string groupKey)`, `AddCartridge(CartridgeData, int)`, `AddCartridge(AmmoGroup, int)`, `RemoveCartridge(CartridgeData, int)`, `string GetGroupByCartridge(CartridgeData)`.

`GunManager : MonoBehaviour` — `static bool HasInstance`, `static GunManager Instance`, `Dictionary<Gun,int> _gunGrabCount`, `List<Action<Gun>> _gunFireCallbacks`, `List<Action<Hand,Gun>> _gunGrabbedCallbacks/_gunDroppedCallbacks`, `bool _canFireGun`/`CanFireGun`, `MarrowQuery _playerTag`; `RegisterGunFireCallback(Action<Gun>)`, `RegisterGunGrabbedCallback(Action<Hand,Gun>)` (+Unregister), `RegisterGunDroppedCallback` (+Unregister), `OnGunGrabbed`, `OnGunDropped`, `OnGunFire`, `DisableGunFire()`, `EnableGunFire()`.

`GunSFX : MonoBehaviour` — `AudioClip[] fire`, `fireSlow`, `grab`, `secondGrip`, `slidePull`, `slideRelease`, `magazineInsert`, `magazineDrop`, `dryFire`, `dryFireSlow`, `slideLockFire`, `slideLockFireSlow`; `InteractableHost _host`; `ManagedAudioPlayer _gunshotMap`; `GunShot()`, `GunError()`, `Grab(Vector3 = default)`, `SecondGrip(Vector3 = default)`, `SlidePull()`, `SlideRelease()`, `MagazineInsert()`, `MagazineDrop()`, `SlideLock()`, `DryFire()`.

`AmmoSocket` — `string platform`, `Grip primaryGrip`, `Gun gun`, `bool despawnOnInsert`, `_isHostGrabbed`, `_isMagazineInserted`, `_isProxyGripState`, `AmmoPlug _magazinePlug`, `Action<Gun> onUpdateProxyGripState`, `override bool IsClearOnInsert`, `bool HasMagazine`; `OnPlugLocked(Plug)`, `OnPlugUnlocked()`, `OnPlugEnter/Exit(Plug)`, `EjectMagazine()`, `UpdateMagGripPriority(int)`, `UniTask ForceLoadAsync(MagazineData)`.

| Virtual controller | Base | Fields / methods |
|---|---|---|
| `SlideVirtualController` | `VirtualControllerOverride` | `pullDistance`, `speedLimit`, `Transform trackTransform`, `Vector3 slideDirectionInTrack`, actions `OnSlideGrabbed/Released/Update/Pulled/Returned`, `_isFrozen`, `_slideDistance`; `Freeze()`, `UnFreeze()` |
| `HandgunVirtualController` | `VirtualControllerOverride` | `static float enhanceIntensity`, `static float angleThreshold`, `Transform shoulderTransform`, `_angleThresholdCos`; `EyePoint(...)`, `AimEnhancer(...)` |
| `PumpShotgunVirtualController` | `SlideVirtualController` | `_virtualPerc`, `_currentPerc`, `_finalSlideDistance`, `VirtualControllerOverride rifleVirtualController` |

## 5. NPC / AI (all `Il2CppSLZ.Marrow`)

For end-to-end NPC authoring and the parsed vanilla hierarchy, see `18-npc-creation.md`; this section is the runtime type/field reference.

| Type | Base | Key members |
|---|---|---|
| `AIBrain` | `SpawnEvents` | `BehaviourBaseNav behaviour`, `PuppetMaster puppetMaster`, `Action<AIBrain> onDeathDelegate/onResurrectDelegate/onNPC_DeathDelegate`, `bool isDead`, `Coroutine arenaEntranceRoutine`, `float entranceTimer`, `MentalState` property, `bool IsSoundAggroWhenInSecondaryZone` |
| `NPCProfile` | `ScriptableObject` | `Spawnable spawnable`, `BaseEnemyConfig baseConfig` |
| `EncounterProfile` | `ScriptableObject` | `List<NPCProfile> npcProfileList` |
| `Encounter` | `ZoneLinkItem` | `SpawnOrder spawnOrder`, `SpawnGroup[] spawnGroups`, `AudioClip encounterMusic`, `float volume/loop/fadeInTime/fadeOutTime`, `int completeCount`, `bool _complete/_isEncounterActive/isWarmed`, `MarrowEntity playerEntity`, `UltEvent OnComplete`, `Action OnEncounterReset` |
| `SpawnGroup` | `System.Object` | see §5.2 |
| `RoamArea` | `MonoBehaviour` | `Vector2 roamScale`, `Vector3 roamScale3D`, `float uniformScale`; `GetRoamTarget()`, `GetRoamTarget3D()` |
| `BehaviourBaseNav` | `BehaviourBase` | see §5.3 |
| `PuppetMaster` | `MarrowBehaviour` | `Poolee _poolee`, `Transform targetRoot`, `State state/_initialState`, `StateSettings stateSettings`, `Mode mode/_initialMode`, `float blendTime`, `int solverIterationCount`, `float mappingWeight/muscleWeight/muscleSpring/muscleDamper`, `bool updateJointAnchors/angularLimits/internalCollisions/cullAnimators`, `Muscle[] muscles`, `List<SolverManager> solvers`, `Animator targetAnimator`; delegates `OnPostInitiate/OnRead/OnWrite/OnPostLateUpdate/OnHierarchyChanged`, `OnMuscleRemoved`, `OnFreeze/OnUnfreeze/OnDeath/OnResurrection`, `static Action<PuppetMaster> OnDeathStatsEvent`; props `behaviours`, `initiated`, `isActive`, `isBlending`, `isSwitchingMode`, `isSwitchingState`, `isKilling`, `activeState`, `activeMode`, `mappingBlend` |
| `BehaviourPuppet` | `BehaviourBase` | `MasterProps masterProps`, `LayerMask groundLayers/collisionLayers`, `float collisionThreshold`, `Weight collisionResistance`, `CollisionResistanceMultiplier[] collisionResistanceMultipliers`, `int maxCollisions`, `float regainPinSpeed`, `boostFalloff`, `MuscleProps defaults`, `MusclePropsGroup[] groupOverrides`, `knockOutDistance`, `unpinnedMuscleWeightMlp`, `maxRigidbodyVelocity`, `pinWeightThreshold`, `bool unpinnedMuscleKnockout`, `canGetUp`, `getUpDelay`, `blendToAnimationTime`, `maxGetUpVelocity`, `minGetUpDuration`, `Vector3 getUpOffsetProne/Supine`, `PuppetEvent onGetUpProne/Supine/onLoseBalance/onRegainBalance`, `CollisionDelegate OnCollision`, `CollisionImpulseDelegate OnCollisionImpulse` |
| `BaseEnemyConfig` | `ScriptableObject` | tuning: `PuppetMaster.State puppetState`, ranges/speeds, `meleeAttackMask`, throw/gun params, `Color baseColor/agroColor`, `SensorSettings sensorSettings`, `HealthSettings healthSettings`, `string defaultSavePath` |

### 5.1 `AIBrain`

`SetBaseConfig(BaseEnemyConfig)`, `SetVelocity(Vector3)`, `SetAngularVelocity(Vector3)`, `SetAngularVelocity(float,float)`, `OnDeath()`, `OnResurrection()`, `SpawnGroupIgnore(bool)`, `StartArenaEntranceTimer(float time = 120f)`, `StopArenaEntranceTimer()`, `IEnumerator CoArenaEntrance()`. Death flow `[INFERENCE: names only]`: `PuppetMaster.OnDeath` → `BehaviourBaseNav.KillStart()/KillEnd()` → `AIBrain.OnDeath()` → `onDeathDelegate`/`onNPC_DeathDelegate`; `Player_Health.OnPuppetDeath(PuppetMaster)` is subscribed separately. `SubBehaviourHealth` holds hits (`float cur_hp`, `maxHitPoints`, appendage hp, `bluntMult`, `stabMult`, `pierceMult`, `float maxHitPoints/maxAppendageHp`, `stunRecovery/maxStunSeconds`) and exposes `static NPCDamageRecieved OnNPCDamage` (`delegate void(float)`), plus `static Action OnHeadShot`.

### 5.2 `SpawnGroup` / `Encounter`

Fields: `EncounterProfile encounterProfile`, `uint maxAlive/maxDead/totalSpawn`, `float initialGroupDelay/spawnInterval/despawnInterval`, `CrateSpawner[] spawners`, `SpawnAISettings[] aiSettings`, `List<SpawnerToggle> spawnerToggles`, `bool hostileGroup`, `int _deadCount/_spawnCount`, `HashSet<AIBrain> _aliveBrains/_deadBrains/_spawnedBrains/_ignoredBrains`, `int _spawnerIndex`, `Action<GameObject> _onCrateDespawned`, `Action<AIBrain> _onDeath/_onResurrect`, `Action<GameObject,SpawnGroup> OnGroupSpawned`, `Action<SpawnGroup> OnGroupComplete/OnCleanup`, `bool isComplete`, `MentalMode mentalMode`, `float investigateTimeout`, `bool useSpawnerToggle/useSpawnEffect`, `Dictionary<CrateSpawner,RandomizeCrate> _crateRandLookup`, `TriggerRefProxy playerProxy`, `UltEvent onComplete`, `UltEvent<AIBrain> OnDeathEvent`, `bool isSetup`.

Methods: `GetAISettings()`, `GetCrateRandomizers()`, `KillAll()`, `MentalAllGroup(TriggerRefProxy)`, `Setup()`, `ResetVariables()`, `Cleanup()`, `HandleBrainRegistration(AIBrain, bool)`, `OnSpawn(GameObject)`, `OnDespawn(GameObject)`, `OnDeath(AIBrain)`, `OnResurrect(AIBrain)`, `AddEncounter/RemoveEncounter(AIBrain)`, `IsAllDead()`, `IsUnderTotalSpawned()`, `IsUnderMaxAlive()`, `IsOverMaxDead()`, `IsOverMaxAlive()`, `UniTask SpawnAsync()`, `UniTask SpawnProfileAsync()`, `KillAlive()`, `Despawn()`, `UniTask DespawnBrain(AIBrain)`, `UniTask WaitAndDespawnAllDead()`, `UniTask DespawnAllBrains(bool useGroupDelay)`, `CompleteGroup()`, `UniTask DespawnToMaxDeadCount()`. `Encounter` drives groups: `StartEncounter()`, `StartEncounter(MarrowEntity)`, `WarmupEncounter()`, `StartGroupEncounter(int groupID)`, `PauseEncounter()`, `AwardGroupCompletion(SpawnGroup)`, `MentalAllEncounter(MarrowEntity)`, `CompleteEncounter()`, `ForceStopContext()`, `ForceStopAndReset(bool killAll = true)`, `ForceStopCompContext()`, `ForceStopAndComplete(bool killAll = true)`, `OnEnter/OnExit(MarrowEntity)` overrides.

### 5.3 `BehaviourBaseNav`

`BehaviourBaseNav : BehaviourBase` — movement: `roamSpeed`, `roamRange` (`Vector2`), `roamRange3D`, `roamAngSpeed`, `roamFrequency`, `roamWanders`, `restingRange`, `freezeWhileResting`, `homeIsPost`, `activeRange`, `Vector3[] waypoints` (`Il2CppStructArray<Vector3>`), `GameObject[] waypointObjects`, `int currWaypoint`, `RoamArea roamArea`, `RoamMode roamMode`, `WaypointEvalMode waypointEvalMode`. Combat: `investigateRange`, `TriggerRefProxy.NpcType agroOnNpcType`, `breakAgroTargetDistance`, `breakAgroHomeDistance`, `agroedSpeed`, `agroedAngSpeed`, `LayerMask meleeAttackMask`, `enableThrowAttack`, `throwAttackUsesGravity`, `forceAgentPath`, `fwdDotThresh`, `throwMaxRange/MinRange/Cooldown/Velocity`, `gunRange`, `gunCooldown`, `accuracy`, `reloadTime`, `clipSize`, `burstSize`, `desiredGunDistance`. State: `MentalState mentalState`, `cachedMentalState`, `applyCachedMental`, `LocoState locoState`, `float aiTickFreq`, `Transform eyeTran`, `SubBehaviourSensors sensors`, `SubBehaviourSfx sfx`, `SubBehaviourHealth health`, `Color baseColor/agroColor`, `Renderer[] emissionRenderers`. Nested enums: `MentalState { Rest, Roam, Investigate, Agroed, Engaged, MindControlled }`, `LocoState { Standing, Walking, Fallen, GetUp, Jumping, InAir, Grappling }`. API: `SetRoam(Vector2, float speed = 0.8f, float frequency = 0.2f)`, `SetRoam(Vector3, float, bool wanders, float)`, `Investigate(Vector3, bool isPosition = false, float investForSeconds = 2f)`, `SetAgro(TriggerRefProxy)`, `SetTeam(int)`, `SetEngaged(TriggerRefProxy)`, `AddThreat(TriggerRefProxy, float)`, `SetHomePosition(Vector3, bool goToHome = true, bool homePost = false)`, `SetPath(Vector3)`, `ClearPath()`, `SwitchMentalState(MentalState)`, `SwitchLocoState(LocoState, float coolDown = 0f, bool forceSwitch = false)`, `virtual DealMeleeDamage(MuscleCollision, float)`, `static bool PredictiveAim(...)`, `ApplyOverrideConfig(BaseEnemyConfig)`, `RestorePrefabState()`, `OnReactivate(int phase = 0)`, `Resurrect()`, `PuppetMasterKill()`, `KillStart()`, `KillEnd()`, `OnEntityCull()`, `OnEntityUncull()`.

## 6. Zones, culling, VoidLogic

| Type | Base | Key fields |
|---|---|---|
| `Zone` | `MonoBehaviour` | `Dictionary<MarrowEntity,int> _entityOverlapCounts`, `Dictionary<MarrowBody,int> _bodyOverlapCounts`, `HashSet<Tracker> _trackerOverlap`, `List<Tracker> _trackerExitBuffer`, listener lists (`IZoneBodyListenable/IZoneEntityListenable/IZoneTrackerListenable`), `_isProcessingEnterEvents/ExitEvents`, `_isTriggerExitDeferred`, `_deferredTriggerExitTracker` |
| `ZoneItem` | `MonoBehaviour` | `Zone _zone`, `MarrowQuery activatorTags`; virtual `OnEnter/OnExit(MarrowEntity)`, `OnZoneEntityEnter/Exit` |
| `ZoneLink` | `MonoBehaviour` | `Zone _zone`, `MarrowQuery activatorTags`, `ZoneLink[] zoneLinks`, **`int priority`**, `_zoneLinkListeners/_zoneLinkPrimaryListeners/_zoneLinkSecondaryListeners`, `Action<GameObject> _onActivatorDespawn`, `virtual int Priority` |
| `ZoneLinkItem` | `MonoBehaviour` | `ZoneLink _zoneLink`, `EventTypes _eventTypes`, `bool _hasPrimary/_hasSecondary`; `OnEnter/OnExit`, `OnPrimaryEnter/Exit`, `OnSecondaryEnter/Exit` virtuals |
| `ZoneCullManager` | `System.Object` | `Dictionary<int,CullerData> _cullerDatas`, `Dictionary<InactiveStatus,List<int>> _entityToCullerId`, `Dictionary<InactiveStatus,int> _orphanEntityToLastCullerId`, `List<CullerData> _changedCullers`, `bool _isWaitingToSolveCullState` |
| `CullerData` | `System.Object` | `bool isSet/isCulled/isCullForced`, `int priority`, `List<InactiveStatus> disableables/orphanDisableables` |
| `InactiveStatus` | `System.Object` | `Action<InactiveStatus,bool> OnHideResolve/OnCullResolve/OnDespawnResolve/OnHideApply/OnCullApply/OnDespawnApply`, `InactiveStates request/resolved/applied/completed`; `IsActive()`, `IsCulled()`, `IsHidden()`, `IsDespawned()`, `Hide(bool)`, `Cull(bool)`, `Despawn(bool)`, `Clear()` |
| `ActiveZoneStack<TZoneLink>` | `System.Object` | `Dictionary<TZoneLink,List<TZoneLink>> _stackLookup`, `List<TZoneLink> _activeZones`/`ActiveZones`; `GetZoneStack(TZoneLink)`, `bool Activate(TZoneLink previous, TZoneLink next)`, `Activate(TZoneLink)`, `Deactivate(TZoneLink)` |
| `ZoneTriggerNode` | `MonoBehaviour` | `Zone _zone`, `VoidLogicSubgraph _Subgraph_k__BackingField`, `bool _deprecated`, `MonoBehaviour[] _previous`, `OutputPortReference[] _previousConnections`, `UltEvent<MarrowBody> OnBodyTriggerEnter/Exit`, `UltEvent<MarrowEntity> OnEntityTriggerEnter/Exit`, `float logicMultiplier`, `static PortMetadata _portMetadata` |

```csharp
public enum InactiveStates { None = 0, Hide = 1, Cull = 2, Despawn = 4, All = Hide | Cull | Despawn }
void Register(int cullerId, int priority);   void Unregister(int cullerId);
void Register(int cullerId, MarrowEntity entity);
void Unregister(int cullerId, InactiveStatus disableCallbackHandler);
void Cull(InactiveStatus activatorEntity, int cullerId, bool isCulled);  // 1st param IS InactiveStatus
void ForceCull(int cullerId, bool isCulled); bool IsCulled(int cullerId);
void Clear(InactiveStatus disableCallbackHandler);
void Orphan(InactiveStatus entity, int cullerId); void UnOrphan(InactiveStatus entity);
void SolveOrphanedCullState(InactiveStatus); void SolveCullState(InactiveStatus);
bool TryGetCullerData(int cullerId, out CullerData cullerData); UniTaskVoid WaitToSolveCullState();
```

`Cull`'s first parameter is named `activatorEntity` but is typed `InactiveStatus` in the native metadata (`NativeMethodInfoPtr_Cull_Public_Void_InactiveStatus_Int32_Boolean_0`) — leftover name from an older API. Priority semantics `[INFERENCE: `Register(int,int priority)` + `CullerData.priority` + `_changedCullers` + `SolveCullState`]`: cullers register with priorities; state is resolved one frame later and only when all requesting cullers agree, highest priority deciding.

### 6.1 VoidLogic

Core interfaces: `IVoidLogicNode`, `IVoidLogicSink`, `IVoidLogicSource`, `IVoidLogicSensor`, `IVoidLogicActuator` (there is **no** shared node base class in the game build — nodes are `MonoBehaviour`s that implement these; concrete nodes live in `Il2CppSLZ.Bonelab.VoidLogic.*`, Assembly-CSharp, e.g. `TriggerNode`, `LegacySourceNode`, `OneOffThruster`, `OneOffCollisionSensor`, `ContinuousSoundPlayer`, `LogicGun`); structs `NodeState`, `PortInfo`, `PortMetadata`, `InputPortReference`, `OutputPortReference`; plus `VoidLogicSubgraph`, `VoidLogicExtensions`, `NotUsedInEditModeAttribute`, `SupportAttribute` `[game: Il2CppSLZ.Marrow.VoidLogic.Core.dll]`.

`NodeState`: float slots via `GetValueF(uint index)`, `SetValueF(uint,float)`, `SetValueF(float)`, `CopyValueToPreviousValueF()`, `CopyValueToPreviousValueAndSetF(float)`, `DistanceFromValueToPreviousValueF()`; `bool Initialized`, `Enabled`; `WeakReference<object> _entity`.

`VoidLogicSubgraph`: `bool subgraphEnabled/valid/dirty`, `MonoBehaviour[] nodes/sensors/sources/actuators`, `NodeState[] cachedStates`, `Dictionary<MonoBehaviour,int> _node2Index`; `int ProcessSubgraph()`, `EnableNode(MonoBehaviour)`, `DisableMode(MonoBehaviour)`.

`VoidLogicManager` (Engine): `List<VoidLogicSubgraph> subgraphs`, `long deadlineTicks`, `bool running`, `int cursor`, `Stopwatch _stopwatch`, `Dictionary<MonoBehaviour,VoidLogicSubgraph> _node2Subgraph`, `Dictionary<MonoBehaviour,GraphUpdate> _pendingAddRemoves`, `Queue<GraphUpdate> _inputQueue/_toggleQueue`, `HashSet<MonoBehaviour> _nodeAdds/_nodeRemoves`, `HashSet<VoidLogicSubgraph> _invalidatedGraphs`. Flow, verbatim method names: `Update()` → `_drainUpdateQueue()` → `_step1_FlushPendingAddRemovesToWorkingSet()` → `_step2_FlushInputUpdateQueueToWorkingSet()` → `_step3a_CalculateSubgraphsFromWorkingSet()` → `_step3b_OrderSubgraphNodesInReverseDependencyOrder(List<MonoBehaviour>)` → `_step4_FillNodeAndGraphStates(MonoBehaviour[])` → `_stepFinal_PropagateEnableDisable()` → `_collectGarbage()`; plus `_addNode(IVoidLogicNode, UnityEngine.Object)`, `_removeNode`, `_updateConnection(InputPortReference, OutputPortReference)`, `_enableNode`, `_disableNode`. `deadlineTicks` + `cursor` + `subgraphs` imply a time-sliced round-robin `[INFERENCE]`. Ordering uses `SLZ.Marrow.Graphs.DirectedGraph<T>` (`_edges`, `_reverseEdges`, `ConnectedComponents_Tarjan`) `[game: Il2CppSLZ.Algorithms.dll]`.

**Bridge:** `ZoneTriggerNode` is a zone trigger *and* a VoidLogic source: it implements `SLZ_Marrow_VoidLogic_IVoidLogicNode_Initialize(ref NodeState)` and `SLZ_Marrow_VoidLogic_IVoidLogicSource_Calculate(ref NodeState)` (explicit interface implementations are flattened to these names by interop), while its `OnBodyTriggerEnter/Exit` and `OnEntityTriggerEnter/Exit` are `UltEvent`s. Zones raise triggers → node writes `NodeState` → manager processes the subgraph.

## 7. Entities and physics

`Poolee` (§1.3) is the spawn-side half of this lifecycle; `MarrowEntity` mirrors it with `Physics_OnPoolInitialize`, `Physics_OnSpawn`, `Physics_OnPoolDeinitialize`, `Physics_OnLevelLoadComplete`.

### 7.1 `MarrowEntity : MonoBehaviour`

Fields: `TagList _tags`/`Tags`; `bool _IsDestroyed_k__BackingField`/`IsDestroyed`; `Il2CppReferenceArray<MarrowBehaviour> _behaviours`; `List<IMarrowEntityCullable> _cullables`, `List<IMarrowEntityHideable> _hideables`, `List<IMarrowEntityDespawnable> _despawnables`, `List<IMarrowEntityPoseable> _poseables`; `bool _hasInactiveState`; `InactiveStatus _inactiveStatus`; `bool _isDisableOnCullPrevented`; `HibernationSources allHibernationSources/_hibernationFlags`; `Vector3 _originalScale`; `MarrowBody[] _bodies`/`Bodies`, `MarrowJoint[] _joints`/`Joints`, `List<MarrowJoint> _runtimeJoints`/`RuntimeJoints`; `MarrowBody _anchorBody`/`AnchorBody`; `SimpleTransform[] _defaultPoseCache/_teleportTransformCache`; `MarrowEntity _hostEntity`; `List<MarrowEntity> _parasites`; `Poolee _poolee`; flags `IsInactive/IsCulled/IsHidden/IsDespawned/IsHibernating/IsGhosting/IsCollidersEnabled/IsTriggersEnabled/IsTrackersEnabled`; `float ScaleRatio`.

`Teleport(Vector3 position, Quaternion rotation, bool doResetPose = false)`, `SetActive(bool)`, `Hide(bool isHidden = true, bool doApplyImmediately = false)`, `Hibernate(bool setHibernating = true, HibernationSources source = HibernationSources.Default)`, `ClearHibernation()`, `Ghost(bool)`, `ClearGhost()`, `EnableColliders(bool = true)`, `EnableTriggers(bool = true)`, `EnableTrackers(bool = true)`, `AddForce(Vector3, ForceMode = ForceMode.Force)`, `AddTorque(Vector3, ForceMode)`, `Vector3 GetCenterOfMassInWorld()`, `Unpack(MarrowBody hostBody, MarrowBody parasiteBody)`, `Pack(...)`, `RegisterEventHandler(IMarrowEntityCullable)` (+Hideable/Despawnable overloads), `InitializeInactiveState()`, `PreventDisableOnCull(bool isPrevented = true)`, `OnCullResolve/OnCullApply/OnDespawnApply/OnHideApply(InactiveStatus,bool)`, `Activate(InactiveStatus)`. `enum HibernationSources { Default = 1, Culling = 2, Loading = 4 }`.

`MarrowBody : MonoBehaviour` — `MarrowEntity Entity`, `TagList _tags`/`Tags`, `bool HasRigidbody`, `Rigidbody _rigidbody`, `RigidbodyInfo _defaultRigidbodyInfo/_cachedRigidbodyInfo`, `Collider[] _colliders` (+`_colliderStates`), `Tracker[] _trackers`, `Collider[] _triggers` (+`_triggerStates`), `MarrowBody[] _bodiesToIgnore`, `Collider[] _collidersToIgnore`, `HibernationBodyInfo _hibernationBodyInfo`, `bool IsHibernating/IsPacked`, `MarrowBody Host`, `Transform _lastParent`, `List<MarrowBody> INTParasites`, `SimpleTransform InitInEntityTransform`, `Bounds Bounds`, `TrackerSettingsGroup trackerSettings`, `HashSet<MarrowJoint> _connectedJoints`, `List<MarrowJoint> _inJoints/_outJoints`, `Dictionary<Collider,int> _ignoredColliders`; read-only `Mass`, `CenterOfMassInWorld`, `Colliders`, `Trackers`, `Triggers`, `InJoints`, `OutJoints`.

### 7.2 `InteractableHost : MarrowBehaviour`

`VirtualController VirtualController`, `TriggerRefProxy LastGrabbedProxy`, `InteractableHostManager manager`, `bool ignoreBodyOnGrab`, `bool IsInteractionDisabled`, `bool IsFarHoverEnabled`, `bool IsStatic`, `MarrowBody Body` (`_marrowBody`), joints `_monofootJoint/_pelvisJoint/_spineJoint/_chestJoint/_neckJoint/_headJoint` (`ConfigurableJoint`), `List<Hand> _hands`, `Hand _lastHand`, `List<Grip> _grips`, `List<ForcePullGrip> _fpGrips`, `Action<InteractableHost,Hand> onHandAttachedDelegate/onHandDetachedDelegate`. Methods: `GetHostTransform()`, `GetTransform()`, `GetHostGameObject()`, `SetProxy(GameObject)`, `RemoveProxy()`, `AttachHand(Hand)`, `DetachHand(Hand)`, `Hand GetHand(int idx = 0)`, `GetLastHand()`, `HandCount()`, `ForceDetach(bool isQuick = false)`, `Grip GetGrip()`, `ForcePullGrip GetForcePullGrip()`, `Freeze()`, `Unfreeze()`, `DisableColliders()`, `EnableColliders()`, `DisableInteraction()`, `EnableInteraction()`, `DisableFarHover()`, `EnableFarHover()`, `DestroyJoints()`, `DecorateHostOnChildGrips(Transform)`.

### 7.3 `ImpactProperties : MonoBehaviour, IAttackReceiver`

Game fields: `DataCardReference<SurfaceDataCard> _surfaceDataCard`/`SurfaceDataCard`, `bool _isSetup`, `SurfaceData surfaceData`, `DecalType decalType`, `float megaPascalModifier`, `bool _isSurfaceDataLoaded`, `SurfaceData _cachedSurfaceData`. Methods: `SurfaceData.MaterialLevel GetMaterialFromAttack(AttackType)`, `static SurfaceData.MaterialLevel RandomizeLevel(IReadOnlyList<SurfaceData.MaterialLevel>)`, `float GetPenetrationResistance()`, `float GetMegaPascals()`, `UniTask SetupSurfaceData()`, `virtual void ReceiveAttack(Attack)`, `UniTaskVoid ReceiveAttackAsync(Attack)`. SDK copy has only `SurfaceDataCard`, `decalType` and editor statics `[src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19-38]` — `surfaceData`, `megaPascalModifier`, `ReceiveAttack` and setup are runtime-only. `SurfaceData` (`SLZ.Data`): `PenetrationResistance`, `megaPascal`, `isFlammable`, `fireResistance`, `ParicleColorTint` (game typo), `physicMaterial`, `impactEffectSpawnable`, `bulletDecalSpawnable`, `MaterialLevel[] BulletDecal/BluntDecal`.

`Attack` is a **struct** (`Il2CppSystem.ValueType`), pooled (`OrderInPool`): `float damage`, `Vector3 normal/origin/direction`, `bool backFacing`, `int OrderInPool`, `Collider collider`, `AttackType attackType`, `TriggerRefProxy proxy`. `[Flags] enum AttackType { Piercing = 1, Blunt = 2, Fire = 8, Slicing = 0x10, Stabbing = 0x20, None = 0x40 }`. `IAttackReceiver` is flattened by interop into a class with one virtual `void ReceiveAttack(Attack attack)`.

## 8. Level streaming and save

| Type | Where | Members |
|---|---|---|
| `SceneStreamer` (static) | Marrow / `SLZ.Marrow.SceneStreaming` | `static StreamSession Session`, `_session`, `static Action doAnyLevelLoad/doAnyLevelUnload`; `Load(Barcode levelBarcode, Barcode loadLevelBarcode = null)`, `Load(LevelCrateReference, LevelCrateReference)`, `UniTask LoadAsync(LevelCrateReference level, LevelCrateReference loadLevel = null)`, `Reload()`, `UniTask ReloadAsync()` |
| `StreamSession` | same | `StreamStatus Status`, `SceneLoader SceneLoader`, `LevelCrate Level/LoadLevel`, `SceneLoadQueue _persistentQueue`, `List<PlayerMarker> _playerMarkers`; `AddDoLevelLoadCallback(Action)`, `AddDoLevelUnloadCallback(Action)`, `AddWillPersistentLoadCallback(Action)`, `AddDoPersistentLoadCallback(Action)`, `UniTask Load()`, `End()`, `Refresh()`, `UniTask<Scene> LoadPersistentScenes()`, `UniTask UnloadAllOtherScenes(Scene)`, `RegisterLoadDependency()` |
| `LevelCrate : Crate` | Marrow / Warehouse | `MarrowScene _mainAsset`/`MainScene`, `List<MarrowScene> _additionalAssetReferences`, `bool _multiScene`/`MultiScene`, `List<MarrowScene> _persistentScenes`/`PersistentScenes`, `_chunkScenes`/`ChunkScenes`, `_editorScenes`/`EditorScenes`, `override MarrowAsset MainAsset`, `override Type AssetType` |
| `MarrowScene` | Marrow / Warehouse | `Type _assetType1`; `MarrowScene(string guid)` |
| `ZoneCheckpoint` | Assembly-CSharp / `SLZ.Bonelab` | `bool onlySetOnce/setOnEnter/setOnExit/_hasSetOnce`; `Set(RigManager)`, `SetCheckpoint()`, `OnPrimaryEnter/Exit(MarrowEntity)` |
| `Saveable` | Assembly-CSharp / `SLZ.Bonelab` | `string BakedObjectPath/HashAlgorithm/UniqueId/LastBaked/Data`; `CopyFrom(Saveable)`, `Unbake(bool thisIsRiskyAndIKnowWhatImDoing = false)` |
| `SaveData.Save` | Assembly-CSharp / `SLZ.Bonelab.SaveData` | `Version`, `Modified`, `Name`, `PlayerSettings`, `Unlocks`, `Progression`, `SerializedUnlocks`, `SerializedProgression`; `FixFieldsIfNeeded()` |
| `SaveData.DataManager` (static) | same | `static DataManager Instance`, `static Settings Settings`, `static Save ActiveSave`; `TrySaveSettings()`, `TryLoadActiveSave(SaveFlags)`, `TrySaveActiveSave(SaveFlags)`, `TryAutosaveAndSetActive(Save, SaveFlags)` |

Level load goes `SceneStreamer.LoadAsync` → `StreamSession.Load()` → persistent scenes → chunk scenes → `doAnyLevelLoad`; unload reverses through `doAnyLevelUnload` `[INFERENCE: names]`. Saving is BONELAB-specific (`SLZ.Bonelab.SaveData`), not Marrow, and not in the SDK.

## 9. Lookup cookbook

```bat
set ILSPY=C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd
set ASM=N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies
```

Enumerate: `%ILSPY% -l c|-l e|-l i|-l s <dll>` (classes / enums / interfaces / structs). `-l c` lists **classes only** — enums never appear there, which is why `FireMode` "does not exist" until `-l e` shows `Il2CppSLZ.Marrow.Gun+FireMode`.

Decompile one type: `%ILSPY% -t Il2CppSLZ.Marrow.Gun "%ASM%\Il2CppSLZ.Marrow.dll"`. Nested uses `+`; generics need a backtick: `-t "Il2CppSLZ.Marrow.Zones.ActiveZoneStack`1"`.

Members only (kills the stub noise; members are exactly one tab deep):

```bash
ilspycmd -t Il2CppSLZ.Marrow.Pool.Poolee "$ASM/Il2CppSLZ.Marrow.dll" \
 | grep -E '^\t(public|private|protected|internal|static) ' \
 | grep -vE 'Native|_d__|IL2CPP|Il2CppObjectBase| (sealed |abstract )?(class|struct|enum|interface) '
```

Private serialized fields appear under their real names (`_isInPool`); auto-properties also show `_Name_k__BackingField`.

Existence checks:

```bash
ilspycmd -l c "$ASM/Il2CppSLZ.Marrow.dll" | grep -F "SLZ.Marrow.Gun"
ilspycmd -t Il2CppSLZ.Marrow.Gun "$ASM/Il2CppSLZ.Marrow.dll" | grep -E '^\tpublic .*(chamberedCatridgeGameObject|MagazineState)\b'
```

Runtime check: `typeof(Gun).GetProperty("MagazineState", BindingFlags.Public|BindingFlags.Instance) != null` or `GetField("_magState", BindingFlags.NonPublic|BindingFlags.Instance) != null`.

Game-only vs SDK-only:

```bash
grep -rn "(class|struct) AssetSpawner\b" "C:/Users/<USER>/Bonerlabs/Library/PackageCache/com.stresslevelzero.marrow.sdk@1.2.0/Scripts"
ilspycmd -l c "$ASM/Il2CppSLZ.Marrow.dll" | grep -E "AssetSpawner$"
```

Empty SDK grep + game hit = runtime-only (spawn/pool, guns, hands, rigs, AI, culling, VoidLogic, `MarrowGame`). Both hit = author against the SDK type but expect game extras (`CrateSpawner`, `ImpactProperties`, `MarrowEntity`, `ZoneLink`). SDK-only = editor scaffolding (`MarrowSDK`, gizmos, `PackedAsset`).

Safety rules: `CallerCount(0)` means the dump saw no managed callers — dead, native-only, or stripped; never "exists ⇒ works". `[ObfuscatedName("…+<Method>d__N")]` marks compiler-generated state machines (a name map, not obfuscation) — patch the outer method. Struct-returning stubs (`Attack`, `NodeState`, `Spawnable`) box through `il2cpp_object_unbox`; prefer reading fields over calling methods on them. Static events on `Health`/`Player_Health` are process-global — always unsubscribe.

## Gotchas

1. `Il2Cpp` prefix is mandatory in mod code; `using Il2CppSLZ.Marrow;` + `Gun` works, `SLZ.Marrow.Gun` does not resolve unless you reference the SDK (which has no `Gun`).
2. `CrateSpawner.SpawnSpawnable()` throws in the editor (hollow SDK body) and works in game — use `AssetSpawner.Spawn` for scripted spawns.
3. Gate on `AssetWarehouse.ready` / `OnReady` / `MarrowGame.RegisterOnReadyAction`; lookups before ready fail.
4. `Spawnable` is a struct — build it in one expression, never mutate a copy and spawn the original.
5. `ignorePolicy` is not "instant": it skips policy bookkeeping only.
6. Exact-name traps: `Gun.chamberedCatridgeGameObject`, `Magazine._isInitalized`, `MagazineState.Initialize(CartridgeData catridgeData, …)`, `SurfaceData.ParicleColorTint`.
7. `Grip` **is** a `HandReciever` (cast up works, down does not); use `HandReciever.Host` for the owner.
8. `RigManager.avatar` flips asynchronously via `SwapAvatarCrate` (`UniTask<bool>`); watch `_avatarOnDeck`.
9. `GetComponent<Rig>()` may return `RemapRig`, `ControllerRig` or `PhysicsRig` — check the concrete type.
10. `Health.TAKEDAMAGE` is virtual and overridden by `Player_Health`; patch the most specific type you need.
11. `ZoneCullManager.Cull`'s first arg is `InactiveStatus` despite the name `activatorEntity`.
12. VoidLogic nodes use explicit interface methods (`SLZ_Marrow_VoidLogic_IVoidLogicSource_Calculate`); call through the interface, not the mangled name.

## Verification notes

- `ilspycmd -l c` counts: Marrow 986, Assembly-CSharp 2083, VoidLogic.Core 14, VoidLogic.Engine 3, Algorithms 6, Algorithms.Unity 1. `-l e` confirmed the nested `Gun` enums, `InactiveStates`, `HibernationSources`.
- All field/method tables came from `ilspycmd -t <type>` filtered to one-tab declarations (§9); no member was written from memory. Base types were read from each type's declaration line (`Grip : HandReciever`, `Gun : SpawnEvents`, `PuppetMaster : MarrowBehaviour`, `Encounter : ZoneLinkItem`, `Attack : Il2CppSystem.ValueType`, …).
- `MelonLoader/Latest.log`: `Game Version: 1.744.58126`, Unity `2021.3.16f1`, Il2CppInterop `1.5.1+dbaf825aab891ff1e1627bea691bde0a81d1ad98`.
- SDK comparisons: `Instance`/`ready` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:32]`, `OnReady` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:126]`, `TryGetCrate` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:340]`; hollow spawner `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64]` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:70]`; `ImpactProperties` surface `[src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19-38]`; `RuntimePallet` catalog fields `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/RuntimePallet.cs:9]`. Absence of `MarrowGame`, `AssetSpawner`, `Spawnable`, `Pool`, `Poolee` in `com.stresslevelzero.marrow.sdk@1.2.0/Scripts` verified by `grep -r`. `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneLink.cs:15-19]` confirms `activatorTags`/`zoneLinks`/serialized `priority`/`Priority`.
- Delegate shapes (nested in `Player_Health`): `PlayerDeath.Invoke()` → `void()`, `PlayerDamageReceived.Invoke(float damageAmount)` → `void(float)`, `PlayerDeathImminent.Invoke(bool isDying)` → `void(bool)`. Verified with `ilspycmd -t Il2CppSLZ.Marrow.Player_Health`.
- No Unity Editor run, no writes outside this file, installed mods untouched.

## Open questions

- Does `Gun.Fire()` call `OnFire()`, or does the trigger path call both? Requires real method bodies (Cpp2IL with IL, or a Harmony trace).
- `AssetSpawner.Spawn` behaviour when `policyData == null` (default `GROW` vs a global default policy) — only `_policySpawns`/`_pooleeToPolicy` bookkeeping is visible.
- Warehouse init ordering is inferred from async state-machine names; `LoadInternalGamePallets` vs `LoadGamePallets` per MarrowGame is unverified.
- `Encounter`/`SpawnGroup` timing: both `IEnumerator` coroutines and `UniTaskVoid` members exist; which drives spawn/despawn intervals is unknown.
- `ZoneCullManager` priority rule (winner selection vs resolution order) — `SolveCullState` body unavailable.
