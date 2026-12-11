---
title: Extended component map — game-side type surface (package vs zip vs game)
applies_to: Extended package `com.stresslevelzero.marrow.sdk.extended` 1.2.1 (MarrowSDKExt git), Marrow-ExtendedSDK-MAINTAINED zip, BONELAB 1.744.58126
confidence: high for paths/counts/type names; medium for one-line responsibilities (inferred from type names and members)
last_verified: 2026-12-10
---

# Extended component map

Navigation map of the *game-side* (runtime) types that the Extended SDK exposes as
editor-compilable dummy scripts. Use it to answer: “which namespace/type should I add to
this prefab?” and “is that type actually available in my project, or game-only?”.

## TL;DR

- Two source trees, one rule: a type whose game assembly is `Il2CppSLZ.Marrow.dll` has its dummy in
  the **package** (`MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/...`); a type whose game assembly is
  `Assembly-CSharp.dll` has its dummy in the **zip** (`MAINTAINED/Scripts/Assembly-CSharp/...`).
- Package root has **654** `.cs`: **106** are the official SDK 1.2.1 source, **548** are Extended-added
  game dummies (539 of them under `SLZ/Marrow/`). `[local: MarrowSDKExt/Scripts/SLZ.Marrow]`
- Zip has **1239** `.cs`; **1187** filenames match a class in `Assembly-CSharp.dll`, 10 names collide
  with `SLZ.Marrow.dll` types. `[game: Assembly-CSharp.dll]` `[local: Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp]`
- Dummies are decompiler output with **empty method bodies** (e.g. `Gun.OnPoolInitialize` is `{ }` at
  `SLZ/Marrow/Gun.cs:635`). They are compile-time/serialization scaffolding only — never workflow logic.
- Most weapons, grips, rig, player, interaction and pooling types live in the **root** `SLZ/Marrow/`
  folder (153 files), not in a themed subfolder. Look there first.
- By-name coverage is essentially complete: only 4 game classes have no dummy at all
  (`SLZ.Marrow.DualHingeVirtualController`, `SLZ.Marrow.Zones.RecycleDecorator`,
  `SLZ.MLAgents.BMMPluginLauncher`, `SLZ.Marrow.Warehouse.MonoMovie`) plus DLL-only assemblies.
- Assemblies with **no source dummies** are shipped as DLLs in the zip: `SLZ.Algorithms`,
  `SLZ.Algorithms.Unity`, `SLZ.Marrow.VoidLogic.Core`, `SLZ.Marrow.VoidLogic.Engine`, `SLZ.ModIO`
  (`Plugins/Plugins/`); `SLZ.Serialize` ships in the package (`Plugins/Serialize/`).
- Concrete save/progression types (`DataManager`, `Save`, `Settings`, `PlayerProgression`,
  `PlayerUnlocks`) are in the **zip** under `SLZ.Bonelab.SaveData`; the package only has the
  `MarrowDataManager<...>` base and the `ISave/IProgression/IUnlocks/ISettings` interfaces.
- Type lookup order for an agent: **namespace → folder → file**. Folder names under `SLZ/Marrow/`
  are reliable namespace hints (`SLZ.Marrow.Input`, `SLZ.Marrow.Zones`, …).

## 1. Source split

### 1.1 What each surface is

| Surface | Root path | `.cs` | Mirrors game assembly | Kinds of types |
|---|---|---:|---|---|
| Official SDK source | `MarrowSDKExt/Scripts/SLZ.Marrow/` (dotted dirs + `SLZ.Marrow*`) | 106 | n/a (editor/runtime SDK) | `AssetWarehouse`, `Crate`, `Circuit`, `Zone`, `Avatar`, `MarrowEntity`, editor gizmos |
| Package dummies | `MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/` (+ `SLZ/Bonelab`, 6 misc under `SLZ/`) | 548 | `Il2CppSLZ.Marrow.dll` (987 classes, 964 under `SLZ.*`) | `SLZ.Marrow.*` MonoBehaviours, ScriptableObjects, node types |
| Zip dummies | `MAINTAINED/Scripts/Assembly-CSharp/` | 1239 | `Assembly-CSharp.dll` (2084 classes, 1591 under `SLZ.*`) | `SLZ.Bonelab.*`, `SLZ.Combat`, `SLZ.VFX`, `SLZ.MLAgents`, `PuppetMasta`, third-party |
| DLL-only game libs | zip `Plugins/Plugins/`, package `Plugins/Serialize/` | 0 | `SLZ.Algorithms*`, `VoidLogic.Core/Engine`, `SLZ.ModIO`, `SLZ.Serialize` | utility/engine APIs, interfaces used by node dummies |

Package arithmetic: 106 + 548 = 654. The 548 are exactly the files present in MarrowSDKExt but
absent from the official 1.2.1 package (`comm -23` of the two file lists; see Verification notes).
Dummy distribution: 539 `SLZ/Marrow/**`, 3 `SLZ/Bonelab/**`, 6 elsewhere under `SLZ/`
(`SLZ/Data/SurfaceData.cs`, `SLZ/EnumFlags.cs`, `SLZ/PhysXUtils.cs`, `SLZ/VFX/DecalProjector.cs`,
`SLZ/VRMK/AvatarExtension.cs`, `SLZ/MarrowEditor/OrderedContractResolver.cs`).

### 1.2 How the split was confirmed

Filename-to-class matching against the IL2CPP class lists:

| Set | Files | Match `Il2CppSLZ.Marrow` | Match `Assembly-CSharp` |
|---|---:|---:|---:|
| Package filenames | 654 | 568 | 10 |
| Zip filenames | 1239 | 10 | 1187 |

The 10 cross-matches are names that exist in both game assemblies
(`Saveable`, `SplineJoint`, `AmmoInventory`, `RegisteredSaveableInfo`, `ISettings`,
`PowerSource`, `MathUtilities`, `SingletonScriptableObject`, `ExtensionMethods`, `Utils`) — they are
not a split violation, just duplicate simple names. There is no dummy file for a type in the
“other” assembly on purpose; use the matching surface.

Counts are of *files*, not types: several official files declare multiple public types
(`SLZ.Marrow.Warehouse/Crate.cs` declares `Crate`, `CrateT<T>`, `ICrate` `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs]`).

## 2. Namespace / directory map

### 2.1 Official SDK directories (dotted names, 106 files)

These are real SDK code (implementations), not dummies. They define the contracts that dummies
inherit from.

| Directory | `.cs` | Key public types | Responsibility | Entry |
|---|---:|---|---|---|
| `SLZ.Marrow.Warehouse/` | 33 | `AssetWarehouse`, `Crate`, `CrateT<T>`, `SpawnableCrate`, `LevelCrate`, `Pallet`, `Barcode`, `MonoDisc` | warehouse/crate/pallet model | `SLZ.Marrow.Warehouse/AssetWarehouse.cs:30` |
| `SLZ.Marrow.Circuits/` | 17 | `Circuit`, `Actuator`, `ValueCircuit`, `RemapCircuit`, `ExternalCircuit` | circuit graph base | `SLZ.Marrow.Circuits/Circuit.cs:6` |
| `SLZ.Marrow.Zones/` | 18 | `Zone`, `ZoneCuller`, `SceneChunk`, `ZoneLink`, `SpawnForce`, `ZoneChunkLoader` | zones/culling/chunks | `SLZ.Marrow.Zones/Zone.cs:9` |
| `SLZ.Marrow.Utilities/` | 12 | `SerializableDictionary`, `SerializableType`, `MathUtils`, `DrawGizmoHelper` | serialization/editor helpers | `SLZ.Marrow.Utilities/SerializableDictionary.cs` |
| `SLZ.Marrow.Forklift.Model/` | 5 | `ModTarget`, `ModRepository`, `ModListing`, `DownloadableModTarget` | mod repository model | `SLZ.Marrow.Forklift.Model/ModRepository.cs` |
| `SLZ.Marrow.Interaction/` | 4 | `MarrowEntity`, `MarrowBody`, `MarrowLayers`, `MarrowEntityPose` | physics entity core | `SLZ.Marrow.Interaction/MarrowEntity.cs:18` |
| `SLZ.Marrow/` | 5 | `ImpactProperties`, `MarrowSDK`, `MarrowSettings`, `MarrowEntityPoseDecorator` | SDK entry / impact | `SLZ.Marrow/ImpactProperties.cs:19` |
| `SLZ.Marrow.Combat/` | 1 | `IAttackReceiver` | damage receiver contract | `SLZ.Marrow.Combat/IAttackReceiver.cs` |
| `SLZ.Marrow.Data/` | 1 | `AudioReverbData` | reverb data | `SLZ.Marrow.Data/AudioReverbData.cs` |
| `SLZ.Marrow.SceneStreaming/` | 1 | `PlayerMarker` | streaming marker | `SLZ.Marrow.SceneStreaming/PlayerMarker.cs` |
| `SLZ.VRMK/` | 3 | `Avatar`, `AvatarSoftBody`, `AvatarGizmos` | avatar model | `SLZ.VRMK/Avatar.cs` |
| `SLZ.Data/` | 1 | `AudioVarianceData` | audio variance | `SLZ.Data/AudioVarianceData.cs` |
| `SLZ.MarrowEditor/` | 2 | `SDKProjectPreferences`, `AssetWarehousePlaymodeHelper` | editor-only | `SLZ.MarrowEditor/SDKProjectPreferences.cs` |

`SLZ/EnumFlags.cs`, `SLZ/PhysXUtils.cs`, `QueueEditorUpdateLoop.cs` and `assembly.cs` sit at the root.

### 2.2 `SLZ/Marrow/` root (153 files, namespace `SLZ.Marrow`)

The largest bucket. Grouped by role (all files directly in `SLZ/Marrow/`):

| Role | Types |
|---|---|
| Weapons/ammo | `Gun:18`, `GunManager`, `GunSFX`, `Magazine`, `MagazineState`, `FirearmCartridge`, `Projectile`, `ProjectileEmitter`, `AmmoSocket`, `AmmoPlug`, `AmmoGroup`, `AmmoInventory`, `WeaponSlot`, `ShellSFX`, `RifleVirtualController`, `PumpShotgunVirtualController`, `HandgunVirtualController` |
| Grips/hands | `Grip`, `GenericGrip`, `BoxGrip`, `SphereGrip`, `CylinderGrip`, `CylinderConstraintJoint`, `TargetGrip`, `ForcePullGrip`, `WorldGrip`, `BarrelGrip`, `AvatarGrip`, `Hand`, `HandGripPair`, `HandPose`, `HandPoseAnimator`, `SkeletonHand`, `IGrippable`, `InteractableHost`, `InteractableHostManager` |
| Player/rig | `Rig`, `RigManager`, `ControllerRig`, `OpenControllerRig`, `PhysicsRig`, `PhysHand`, `PhysLimb`, `PhysTorso`, `PhysSoftBody`, `PhysGrounder`, `HeptaRig`, `RemapRig`, `InterpRig`, `OpenController`, `BodyPose`, `Health`, `Player_Health`, `PlayerDamageReceiver`, `PlayerTriggerProxy`, `PlayerAvatarArt` |
| Inventory | `Inventory`, `InventorySlot`, `InventoryHand`, `InventorySlotReceiver`, `InventoryHandReceiver`, `InventoryAmmoReceiver` |
| Interaction/world | `Seat`, `Socket`, `Plug`, `SlotContainer`, `LadderInfo`, `LadderPlatform`, `InteractionVolume`, `InteractionOptions`, `VirtualController`, `VirtualControllerSettings`, `VirtualControllerOverride`, `SlideVirtualController`, `SwingVirtualController`, `LadderVirtualController`, `Servo`, `Constrainer`, `ConstraintTracker` |
| Vehicles/destruction | `Atv:6`, `ObjectDestructible:15`, `SpawnFragment`, `SpawnFragmentArray`, `BallisticPassthrough`, `SpawnDeathEvent` |
| Save/misc | `Saveable:6`, `SaveFeatures`, `RegisteredSaveableInfo`, `MarrowLevelManager`, `TimeManager`, `Haptor`, `Mirror`, `DebugDraw`, `PhysicsExtensions`, `ConfigurableJointExtensions`, `Utils` |

Entry points: weapons `Gun.cs:18`; player `Rig.cs`/`RigManager.cs`; destruction
`ObjectDestructible.cs:15`; save `Saveable.cs:6`.

### 2.3 `SLZ/Marrow/*` subfolders

Namespace is `SLZ.Marrow.<Folder>` unless noted. Counts are `.cs` files.

| Folder | `.cs` | Key public types | Responsibility | Entry point |
|---|---:|---|---|---|
| `AI/` | 13 | `AIBrain:13`, `AIManager:9`, `Encounter:15`, `SpawnGroup:14`, `EncounterProfile`, `NPCProfile`, `RoamArea`, `TriggerRefProxy` | NPC brain, encounters, spawn groups | `AI/AIBrain.cs` |
| `Audio/` | 9 | `Audio3dManager:12`, `Audio2dManager`, `AudioPlayer`, `ManagedAudioPlayer`, `AmbAndMusic`, `FootstepSFX`, `MusicAmbience2dSFX` | 2D/3D playback, ambience, footsteps | `Audio/Audio3dManager.cs` |
| `Blueprints/` | 13 | `Blueprint:6` (`: DataCard`), `BlueprintSpawner:10`, `BillOfMaterials`, `SpawnData`, `KeyedComponents`, `VoidLogicConnection` | saved prefab/component assembly recipes | `Blueprints/Blueprint.cs` |
| `Circuits/` | 11 | `AngularXDriver:6`, `LinearXDriver`, `AngularXSensor`, `LinearXSensor`, `HingeController`, `SliderController`, `ZoneCircuit`, `ActuatorSocket` | motor/sensor circuit nodes | `Circuits/AngularXDriver.cs` |
| `Combat/` | 3 | `Attack` (struct, `:9`), `PosespaceImpactManager`, `VisualDamageController` | hit payload, damage visuals | `Combat/Attack.cs` |
| `Console/` | 12 | `BaseConsoleCommand:14`, `ConsoleCommandPlugin`, `ConsoleCommandAttribute`, `TokenSuggestions<T>`, `ObjectDescription` | in-game dev console commands | `Console/BaseConsoleCommand.cs` |
| `Data/` | 24 | `SpawnPolicyData:6`, `CartridgeData`, `MagazineData`, `ProjectileData`, `LootTableData`, `EnemyPoseData`, `HandPoseData`, `CurveData`, `VRPlatform` | ScriptableObject payloads | `Data/SpawnPolicyData.cs` |
| `Forklift/` | 10 | `ModIOManager:18`, `ModDownloader`, `ModRepositoryWorkflow`, `Result`, `FetchError` | mod browsing/download (Forklift UI backend) | `Forklift/ModIOManager.cs` |
| `Input/` | 46 | `XRHMD:6`, `XRController:6`, `XRHand:7`, `XRTracker:3`, `XRUICursor:6`, `XRUIInputModule`, `InputSubsystemManager`, `ActionMap`+Oculus maps | XR device abstraction and UI pointer | `Input/XRHMD.cs` |
| `Interaction/` | 31 | `MarrowJoint:14`, `SplineJoint`, `OverlapTrigger`, `Tracker`, `EntityManager:9`, `BodyGraph<TVert,TEdge>` | joints, triggers, entity bookkeeping | `Interaction/MarrowJoint.cs` |
| `LateReferences/` | 6 | `LateReferenceManager:6`, `LateReference`, `ExportTable`, `SceneExportTable` | stable scene-object references across streaming | `LateReferences/LateReferenceManager.cs` |
| `Mechanics/` | 1 | `LiteLoco:10` | lightweight procedural locomotion | `Mechanics/LiteLoco.cs` |
| `Plugins/` | 13 | `MarrowPlugins:17`, `IMarrowPlugin*`, `MarrowPluginAttribute` | plugin registration + level/run callbacks | `Plugins/MarrowPlugins.cs` |
| `Pool/` | 8 | `Poolee:11`, `AssetSpawner:11`, `Pool:12`, `SpawnPolicy`, `SpawnEvents:8` (`: MonoBehaviour, IPoolable`) | spawn/despawn/pooling | `Pool/Poolee.cs` |
| `PuppetMasta/` | 25 | `PuppetMaster:15`, `BehaviourPuppet:10`, `Muscle`, `SubBehaviourHealth`, `SubBehaviourSensors`, `PID_Controller`, `PhysXTools` | active-ragdoll physics rigs | `PuppetMasta/PuppetMaster.cs` |
| `Redacted/` | 10 | `Authenticator:7`, `Battery`, `BatteryHolder`, `Plug`, `Socket`, `IPlugable`, `ISocketable` | key/battery/socket power chain | `Redacted/Authenticator.cs` |
| `SaveData/` | 22 | `MarrowDataManager<...>:7` (abstract), `ISave`, `IProgression`, `IUnlocks`, `ISettings`, `SaveConverter`, `ProgressionHelper` | save/profile contracts, serialization | `SaveData/MarrowDataManager.cs` |
| `SceneStreaming/` | 10 | `SceneStreamer:11` (static), `SceneLoader`, `SceneStreamingManager`, `SceneBootstrapper`, `StreamSession` | additive scene load/stream | `SceneStreaming/SceneStreamer.cs` |
| `UniTaskExtensions/` | 1 | `CancellationTokenExtensions` | token helpers | `UniTaskExtensions/CancellationTokenExtensions.cs` |
| `UnityExtensions/` | 1 | `TransformExtensions` | transform helpers | `UnityExtensions/TransformExtensions.cs` |
| `Utilities/` | 36 | `MarrowBehaviour:6`, `MarrowUpdate`/`MarrowPlayerLoop`, `MarrowLogger`, `MarrowDebug`, `ComponentCache`, `MarrowGame`, `TextureStreamManager`, `ObjectCleanupVolume` | base behaviours, player-loop injection, logging | `Utilities/MarrowBehaviour.cs` |
| `VFX/` | 3 | `VFXPlugin:9`, `SpawnEffects`, `RBInfo` | pooled VFX hooks | `VFX/VFXPlugin.cs` |
| `VoidLogic/` | 48 | `VL:7` (static), `BaseNode:8`, `ValueType`, `DamageVolume`, `LinearJoint`, `RotatingJoint`, `EventAdapter`, `VoidLogicSpawnImport/Export` | logic-graph nodes and runtime evaluation | `VoidLogic/VL.cs` |
| `Warehouse/` | 3 | `CampaignData:6`, `CrateSpawnerGrid:12`, `SoundFx:11` | campaign/sound data cards | `Warehouse/CampaignData.cs` |
| `Zones/` | 27 | `ZoneManager:6`, `ZoneGraph<T>`, `ZoneLinkManager<,>`, `ZoneBodyTrigger:14`, `CrateSpawnSequencer:16`, `ZoneGun:9`, `ZoneLight`, `ZoneOcclusion`, `ZoneEnabler` | zone activation, culling, spawn sequencing | `Zones/ZoneManager.cs` |

Internal types to avoid in mods: `ZoneCullManager` is `internal` (`Zones/ZoneCullManager.cs:12`).
`ZoneGraph<T>` / `ZoneLinkManager<,>` are generic bases used by the concrete managers.

### 2.4 `SLZ/Bonelab/` (package, 3 files)

| File | Type | Role |
|---|---|---|
| `SLZ/Bonelab/FadeVolume.cs:15` | `FadeVolume : SpawnEvents` | screen fade trigger volume |
| `SLZ/Bonelab/PlayerRemappingConfigurator.cs:5` | `PlayerRemappingConfigurator : AvatarExtension` | remap player avatar bones |
| `SLZ/Bonelab/PolyEllipse.cs:7` | `PolyEllipse` | ellipse math helper |

## 3. Zip map (`MAINTAINED/Scripts/Assembly-CSharp`, 1239 files)

### 3.1 Top-level layout

| Directory | `.cs` | Namespace / role | Notable types |
|---|---:|---|---|
| `SLZ/Bonelab/` (root) | 569 | `SLZ.Bonelab` — game/level logic | `AgentLinkControl:15`, `BonelabGameControl:10`, 18 `Arena_*` controllers |
| `SLZ/Bonelab/Console/` | 15 | `SLZ.Bonelab.Console` — console commands | `SpawnConsoleCommand`, `LevelConsoleCommand`, `TeleportConsoleCommand` |
| `SLZ/Bonelab/SaveData/` | 17 | `SLZ.Bonelab.SaveData` — concrete save model | `DataManager:6`, `Save`, `Settings`, `PlayerProgression`, `PlayerUnlocks`, `AmmoInventory` |
| `SLZ/Bonelab/VoidLogic/` | 26 | `SLZ.Bonelab.VoidLogic` — game-specific nodes | `LogicGun:11`, `ContinuousSoundPlayer`, `TriggerNode`, `OneOff*` nodes |
| `SLZ/Bonelab/Obsolete/` | 16 | `SLZ.Bonelab.Obsolete` — legacy power system | `Powerable`, `PowerSocket`, `Manager_Circuit`, `GarageDoor_*` |
| `SLZ/Combat/` | 15 | `SLZ.Combat` — receivers/projectiles | `AttackReceiver:8`, `ColliderAttackReceiver`, `RigidbodyProjectile`, `GibletEllipsoid` |
| `SLZ/Data/` | 9 | `SLZ.Data` — game data | `EnemyProfile`, `SpawnLoader`, `HandPose2`, `AllianceData` |
| `SLZ/Interaction/` | 27 | `SLZ.Interaction` — game interaction | `Keycard`, `KeycardReceiver`, `Hardpoint`, `Connector`, `SwordVirtualController` |
| `SLZ/Marrow/` | 19 | `SLZ.Marrow.*` extras not in package | `EncounterButtonController`, `FizzleOnRecycleDecorator:8`, `PowerConduitDecorator`, `IgnoreColliders*` late refs |
| `SLZ/MLAgents/` | 104 | `SLZ.MLAgents` — arena agents | `BMMAgentConnector` |
| `SLZ/Player/` | 3 | `SLZ.Player` | `InteractableHighlight:6`, `NearEvents`, `FarEvents` |
| `SLZ/Props/` | 2 | `SLZ.Props` | `GachaCapsule`, `GachaUnlockEvent` |
| `SLZ/Rig/` | 5 | `SLZ.Rig` | `SkeletonRig:9` (`: HeptaRig`), `PancakeControllerRig`, `WASDCamera` |
| `SLZ/RoadToMarrow/` | 23 | `SLZ.RoadToMarrow` — *Deps scripts for built-in guns/avatars | `MK18Deps`, `MP5KDeps`, `M16MagDeps`, `AxeDeps` |
| `SLZ/SFX/` | 6 | `SLZ.SFX` | audio one-shots |
| `SLZ/UI/` | 3 | `SLZ.UI` — menu panel views | `SpawnablesPanelView:13`, `AvatarsPanelView`, `ButtonReferenceHolder` |
| `SLZ/Utilities/` | 23 | `SLZ.Utilities` — game helpers | `PrefabSpawner:6`, `GenericTrigger`, `IgnoreColliders`, `DespawnOnJointBreak` |
| `SLZ/VFX/` | 18 | `SLZ.VFX` — game VFX | `DrawLine2Points:6`, `FadeMaterials`, `ParticleImpactSpawn`, `ScopeManager` |
| `SLZ/VRMK/` | 7 | `SLZ.VRMK` (game side) | avatar rig helpers |
| `SLZ/Vehicle/` | 1 | `SLZ.Vehicle` | `Atv_WheelColliders` (wheel collider wrapper with `WheelType`, `SpeedUnit`) |
| `PuppetMasta/` | 15 | `PuppetMasta` — game-specific behaviours | `BehaviourPowerLegs:14` (`: BehaviourGrabbableBaseNav`), `PropSpawner:12`, `BehaviourFall`, `SubBehaviourBalancer` |
| root `*.cs` | 88 | mixed — prototypes/tools | `NPC_Tracker:10`, `BMMAgentConnector`, `LocoController`, LeanTween files |
| other (libraries) | ~243 | third-party (TriangleNet 90, MK 31, SplineMesh 26, PathCreation 11, RealisticEyeMovements 11, Trees 10, …) | not Marrow surface |

`NPC_Tracker` is at the zip root (`Assembly-CSharp/NPC_Tracker.cs:10`) and implements
`ISpawnListenable` — a common hook for level scripts.

### 3.2 Where game-only logic clusters

- Arena/level flow: 569 files in `SLZ/Bonelab/` root + 18 `Arena_*` controllers.
- Spawn tracking: root `NPC_Tracker`, `PalletTracker`, `SpawnerEvents`, `SpawnRecycleTester`.
- Built-in content wiring: `SLZ/RoadToMarrow/*Deps.cs` (the `*Deps` classes are the component
  sets used by shipped guns/props; useful as authoring reference).
- Menu UI: `SLZ/UI/*PanelView` derives from `PanelView`, which is in the zip at
  `SLZ/Bonelab/PanelView.cs:5` (`: MonoBehaviour`).

## 4. Find-a-component index

| Task / keyword | Namespace / type | File (surface) |
|---|---|---|
| vehicle, ATV | `SLZ.Marrow.Atv`; `SLZ.Vehicle.Atv_WheelColliders` | `SLZ/Marrow/Atv.cs:6` (pkg); `SLZ/Vehicle/Atv_WheelColliders.cs` (zip) |
| destruction, debris, loot | `SLZ.Marrow.ObjectDestructible`, `SpawnFragmentArray`, `SLZ.Marrow.Data.LootTableData` | `SLZ/Marrow/ObjectDestructible.cs:15` |
| save, checkpoint | `SLZ.Marrow.Saveable`, `SaveFeatures`, `RegisteredSaveableInfo` | `SLZ/Marrow/Saveable.cs:6` |
| save model, progression | `SLZ.Marrow.SaveData.*` (contracts) + `SLZ.Bonelab.SaveData.DataManager` | `SLZ/Marrow/SaveData/MarrowDataManager.cs:7`; zip `SLZ/Bonelab/SaveData/DataManager.cs:6` |
| UI, menu, cursor | `SLZ.Marrow.Input.XRUICursor`, `XRUIInputModule`, `IUIInteractor`; `SLZ.UI.SpawnablesPanelView` | `SLZ/Marrow/Input/XRUICursor.cs:6`; zip `SLZ/UI/SpawnablesPanelView.cs:13` |
| logic graph, nodes | `SLZ.Marrow.VoidLogic.*` (`VL`, `BaseNode`, `DamageVolume`) | `SLZ/Marrow/VoidLogic/VL.cs:7` |
| assembly, prefab recipe | `SLZ.Marrow.Blueprints.Blueprint`, `BlueprintSpawner`, `KeyedComponents` | `SLZ/Marrow/Blueprints/Blueprint.cs:6` |
| scene references | `SLZ.Marrow.LateReferences.LateReference`, `LateReferenceManager` | `SLZ/Marrow/LateReferences/LateReferenceManager.cs:6` |
| spawn, pooling | `SLZ.Marrow.Pool.Poolee`, `AssetSpawner`, `SpawnPolicy`; `SpawnPolicyData` | `SLZ/Marrow/Pool/Poolee.cs:11` |
| weapon, gun, magazine | `SLZ.Marrow.Gun`, `Magazine`, `FirearmCartridge`; `Data.CartridgeData`, `MagazineData` | `SLZ/Marrow/Gun.cs:18` |
| ammo/inventory | `SLZ.Marrow.AmmoSocket/Plug/Inventory`, `InventoryHand`, `WeaponSlot` | `SLZ/Marrow/AmmoInventory.cs` |
| NPC, enemy | `SLZ.Marrow.AI.AIBrain`, `Encounter`; `SLZ.Marrow.PuppetMasta.PuppetMaster` | `SLZ/Marrow/AI/AIBrain.cs:13`; `SLZ/Marrow/PuppetMasta/PuppetMaster.cs:15` |
| enemy legs, nav | `PuppetMasta.BehaviourPowerLegs`, `SLZ.Bonelab.AgentLinkControl` | zip `PuppetMasta/BehaviourPowerLegs.cs:14`, `SLZ/Bonelab/AgentLinkControl.cs:15` |
| power, battery, key | `SLZ.Marrow.Redacted.Authenticator`, `Battery`, `Plug`, `Socket` | `SLZ/Marrow/Redacted/Authenticator.cs:7` |
| zones, culling | `SLZ.Marrow.Zones.ZoneManager`, `ZoneBodyTrigger`, `ZoneOcclusion` | `SLZ/Marrow/Zones/ZoneManager.cs:6` |
| scene streaming, level load | `SLZ.Marrow.SceneStreaming.SceneStreamer`, `SceneLoader` | `SLZ/Marrow/SceneStreaming/SceneStreamer.cs:11` |
| audio, music, ambience | `SLZ.Marrow.Audio.Audio3dManager`, `Audio2dManager`, `AmbAndMusic`; `Warehouse.SoundFx` | `SLZ/Marrow/Audio/Audio3dManager.cs:12` |
| grip, hand pose | `SLZ.Marrow.Grip` family, `HandPose`, `HandPoseAnimator` | `SLZ/Marrow/Grip.cs` |
| player rig, physics body | `SLZ.Marrow.Rig`, `RigManager`, `PhysicsRig`, `PhysHand` | `SLZ/Marrow/Rig.cs` |
| joints, physics constraint | `SLZ.Marrow.Interaction.MarrowJoint`, `SplineJoint`; `ConfigurableJointExtensions` | `SLZ/Marrow/Interaction/MarrowJoint.cs:14` |
| impact, surface | `SLZ.Marrow.ImpactProperties`, `SLZ.Marrow.Warehouse.SurfaceDataCard`; `SLZ.Combat.AttackReceiver` | `SLZ.Marrow/ImpactProperties.cs:19`; zip `SLZ/Combat/AttackReceiver.cs:8` |
| doors, keycards | `SLZ.Interaction.Keycard`, `KeycardReceiver`, `KeyReceiver` | zip `SLZ/Interaction/Keycard.cs` |
| seats, ingress | `SLZ.Marrow.Seat`; `SLZ.Interaction.SeatIngressVirtualController` | `SLZ/Marrow/Seat.cs` |
| mods download, Forklift | `SLZ.Marrow.Forklift.ModIOManager`, `ModDownloader` | `SLZ/Marrow/Forklift/ModIOManager.cs:18` |
| console commands | `SLZ.Marrow.Console.BaseConsoleCommand`, `ConsoleCommandPlugin` | `SLZ/Marrow/Console/BaseConsoleCommand.cs:14` |
| plugins/init/level callbacks | `SLZ.Marrow.Plugins.MarrowPlugins`, `IMarrowPlugin*` | `SLZ/Marrow/Plugins/MarrowPlugins.cs:17` |
| VFX, lines, particles | `SLZ.Marrow.VFX.VFXPlugin`; `SLZ.VFX.DrawLine2Points` | `SLZ/Marrow/VFX/VFXPlugin.cs:9`; zip `SLZ/VFX/DrawLine2Points.cs:6` |
| prefab spawn helpers | `SLZ.Utilities.PrefabSpawner`, `GenericTrigger` | zip `SLZ/Utilities/PrefabSpawner.cs:6` |
| arena/game modes | `SLZ.Bonelab.Arena_*`, `BonelabGameControl` | zip `SLZ/Bonelab/Arena_GameController.cs`, `BonelabGameControl.cs:10` |
| avatar, remap | `SLZ.VRMK.Avatar`; `SLZ.Bonelab.PlayerRemappingConfigurator` | `SLZ.VRMK/Avatar.cs`; `SLZ/Bonelab/PlayerRemappingConfigurator.cs:5` |
| mesh/collision utilities | `SLZ.Marrow.Utilities.*`, `SLZ.Marrow.PhysicsExtensions` | `SLZ/Marrow/PhysicsExtensions.cs`, `SLZ/Marrow/Utilities/MeshCroncher.cs` |

## 5. Package vs zip vs game-only gaps

### 5.1 Coverage result

After normalizing names (strip nested `+` types and generic arity), the game class lists contain:

- `SLZ.Marrow.*`: 964 top-level-ish classes; every one has a package-file match **except**
  `DualHingeVirtualController` and `RecycleDecorator`, plus types declared inside multi-class files
  (generic bases, interfaces, nested enums).
- `SLZ.*` in `Assembly-CSharp.dll`: 1591 classes; every one has a zip or package-file match except
  `SLZ.MLAgents.BMMPluginLauncher`.

### 5.2 Real “no dummy” types (cannot be added/compiled in the editor)

- `SLZ.Marrow.Warehouse.MonoMovie` (`DataCard`, `MarrowAssetT<VideoClip> _videoClip`) — present in `Il2CppSLZ.Marrow.dll`, no file or declaration in either Extended tree.

| Type (game) | Game assembly | Status |
|---|---|---|
| `SLZ.Marrow.DualHingeVirtualController` | `Il2CppSLZ.Marrow.dll` | no file in package or zip; sibling `HingeVirtualController`, `SlideVirtualController` do exist |
| `SLZ.Marrow.Zones.RecycleDecorator` | `Il2CppSLZ.Marrow.dll` | no file; `FizzleOnRecycleDecorator` (zip `SLZ/Marrow/Zones/FizzleOnRecycleDecorator.cs:8`) implements `IRecycleListenable` instead |
| `SLZ.MLAgents.BMMPluginLauncher` | `Assembly-CSharp.dll` | no zip file; MLAgents folder has 104 other files |

These were confirmed by `grep -rn "class <Name>"` over both trees (zero hits) and by presence in
the ilspy class list. `[game: Il2CppSLZ.Marrow.dll]` `[game: Assembly-CSharp.dll]`

### 5.3 Types that are not dummies but exist as DLLs (usable, no source)

| Assembly | Classes (ilspy count) | Provided at |
|---|---:|---|
| `SLZ.Marrow.VoidLogic.Core` | 15 (`IVoidLogicNode`, `InputPortReference`, `OutputPortReference`, `VoidLogicSubgraph`, …) | zip `Plugins/Plugins/SLZ.Marrow.VoidLogic.Core.dll` |
| `SLZ.Marrow.VoidLogic.Engine` | 4 (`VoidLogicManager`, `GraphUpdate`) | zip `Plugins/Plugins/SLZ.Marrow.VoidLogic.Engine.dll` |
| `SLZ.Algorithms` | 7 (`DirectedGraph<T>`, `Collections`, `Math`, `Strings`) | zip `Plugins/Plugins/SLZ.Algorithms.dll` |
| `SLZ.Algorithms.Unity` | 1 (`InterfaceAttribute`) | zip `Plugins/Plugins/SLZ.Algorithms.Unity.dll` |
| `SLZ.ModIO` | 86 | zip `Plugins/Plugins/SLZ.ModIO.dll` |
| `SLZ.Serialize` | 9 (`ObjectStore`, `IPackable`) | package `Plugins/Serialize/SLZ.Serialize.dll` |

Consequence: package dummies reference `IVoidLogicNode` etc.; those references resolve only because
the package asmdef references the DLL assemblies (`SLZ.Marrow.asmdef` references
`SLZ.Marrow.VoidLogic.Core`, `SLZ.Marrow.VoidLogic.Engine`, `SLZ.Algorithms`). If a project strips
those plugins, the dummy scripts fail to compile. `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.asmdef]`

### 5.4 Fidelity gaps (same name, different surface)

- **Empty bodies.** Every dummy method is `{ }` (e.g. `Gun.cs:635-638`). Calls compile but do
  nothing in edit mode; only the game's real assembly executes them.
- **Private/internal members omitted.** `ZoneCullManager` is present but internal; private fields
  and nested state machines are decompiler artifacts, not an API.
- **Serialized fields are the useful part.** Dummies preserve public/`[SerializeField]` fields and
  event types, which is why they are good for prefab authoring; they are not a runtime reference.
- **Version drift.** Dummies were generated from a game build near 1.744.58126; names are complete
  here, but a future game patch can add/rename fields without a matching dummy update.
- **Editor-only types have no game counterpart** (`EditorMeshGizmo`, `AssetWarehousePlaymodeHelper`,
  `SDKProjectPreferences`); the reverse is covered in 5.2.
- **82 package files and 48 zip files** do not match a game class *by filename* — mostly because one
  file declares several types (`MarrowAsset.cs` holds `MarrowAsset`, `MarrowAssetT<T>`, `MarrowGameObject`,
  `MarrowMesh`, `MarrowScene`, `MarrowMonoScript`, … `[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:393]`),
  or the type is an editor-only helper.

### 5.5 Practical rule

Need to *place* a component in a prefab/level → type must exist in package or zip dummies; both
trees together cover essentially the whole game surface. Need to *call* game behavior → dummies are
useless; use BoneLib/Harmony against `Il2CppSLZ.Marrow.dll` / `Assembly-CSharp.dll` at runtime.

## 6. Recommended reading order

1. **Spawn/item pipeline:** `Pool/Poolee.cs` → `Pool/AssetSpawner.cs` → `Data/SpawnPolicyData.cs` →
   `Pool/SpawnEvents.cs` → zip `SLZ/Bonelab/SaveData/AmmoInventory.cs`.
2. **Weapons:** `Gun.cs` → `Magazine.cs` → `Data/CartridgeData.cs` + `Data/MagazineData.cs` →
   `FirearmCartridge.cs` → zip `SLZ/Combat/AttackReceiver.cs`.
3. **NPC/AI:** `AI/AIBrain.cs` → `AI/Encounter.cs` → `AI/SpawnGroup.cs` → `PuppetMasta/PuppetMaster.cs`
   → `PuppetMasta/BehaviourPuppet.cs` → zip `PuppetMasta/BehaviourPowerLegs.cs`.
4. **Level/logic:** official `SLZ.Marrow.Zones/Zone.cs` → `Zones/ZoneManager.cs` →
   `Zones/ZoneBodyTrigger.cs` → `VoidLogic/BaseNode.cs` → `VoidLogic/VL.cs` → zip
   `SLZ/Bonelab/VoidLogic/TriggerNode.cs`.
5. **Player/rig:** official `SLZ.Marrow.Interaction/MarrowEntity.cs` → `Rig.cs` → `RigManager.cs` →
   `PhysicsRig.cs` → `Hand.cs` → `Grip.cs`.
6. **Save:** `SaveData/MarrowDataManager.cs` → `Saveable.cs` → `RegisteredSaveableInfo.cs` → zip
   `SLZ/Bonelab/SaveData/Save.cs` → `.../DataManager.cs`.
7. **UI/input:** `Input/XRHMD.cs` → `Input/XRController.cs` → `Input/XRUICursor.cs` → zip
   `SLZ/UI/SpawnablesPanelView.cs`.
8. **Mod loading:** `Forklift/ModIOManager.cs` → `Forklift/ModRepositoryWorkflow.cs` → official
   `SLZ.Marrow.Warehouse/Pallet.cs` → `RuntimePallet.cs`.

## Verification notes

- `find MarrowSDKExt/Scripts/SLZ.Marrow -name '*.cs' | wc -l` → 654; `SLZ/` subtree 548;
  `SLZ/Marrow/` 539 (root 153 + 386 in 25 subfolders); `SLZ/Bonelab/` 3.
- `comm -23` of MarrowSDKExt vs official 1.2.1 file lists → 548 Extended-only files; `comm -13` → 0,
  so the package is a strict superset of official 1.2.1 (no removals).
- Per-folder counts from `for d in SLZ/Marrow/*/; do find "$d" -name '*.cs' | wc -l; done`
  (AI 13, Audio 9, Blueprints 13, Circuits 11, Combat 3, Console 12, Data 24, Forklift 10,
  Input 46, Interaction 31, LateReferences 6, Mechanics 1, Plugins 13, Pool 8, PuppetMasta 25,
  Redacted 10, SaveData 22, SceneStreaming 10, UniTaskExtensions 1, UnityExtensions 1,
  Utilities 36, VFX 3, VoidLogic 48, Warehouse 3, Zones 27).
- Zip counts from `find Scripts/Assembly-CSharp -name '*.cs'` → 1239; `SLZ/` 910;
  `SLZ/Bonelab` 643 (569 root + 15 Console + 16 Obsolete + 17 SaveData + 26 VoidLogic);
  `SLZ/MLAgents` 104; `SLZ/Marrow` 19; root `*.cs` 88.
- Game class counts: `ilspycmd -l c <dll> | wc -l` → `Il2CppSLZ.Marrow.dll` 987,
  `Assembly-CSharp.dll` 2084, `VoidLogic.Core` 15, `VoidLogic.Engine` 4, `SLZ.Serialize` 9,
  `SLZ.Algorithms` 7, `SLZ.Algorithms.Unity` 1, `SLZ.ModIO` 86.
- Split verified by simple-name intersection of filenames against ilspy output:
  package 568/654 match `SLZ.Marrow` types, zip 1187/1239 match `Assembly-CSharp` types;
  10 names occur in both lists (`Saveable`, `SplineJoint`, …).
- `grep -rn "class DualHingeVirtualController|class RecycleDecorator|class BMMPluginLauncher"`
  over both source trees → no hits; all three appear in the ilspy class lists.
- Empty dummy bodies confirmed at `SLZ/Marrow/Gun.cs:635-641`
  (`OnPoolInitialize`, `OnPoolDeInitialize` bodies are `{ }`).
- `SLZ.Marrow.asmdef` lists `SLZ.Algorithms`, `SLZ.Marrow.VoidLogic.Core`, `SLZ.Marrow.VoidLogic.Engine`
  as references, confirming DLL-only dependencies.
- Line numbers cited were read with `grep -n` on the exact files; directory-level claims are
  counts, reproducible with the commands above.

## Open questions

- Whether `DualHingeVirtualController` / `RecycleDecorator` are actually reachable/serialized in
  game content or are dead types in 1.744.58126 (only presence is proven, not usage).
- Zip dummy fidelity vs package dummy fidelity differs per file (both are decompiled snapshots);
  no line-by-line diff against the live IL2CPP signatures was performed.
