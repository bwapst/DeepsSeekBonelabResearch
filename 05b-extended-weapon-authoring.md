---
title: Extended SDK weapon & NPC prefab authoring
applies_to: Extended 1.2.1 (package) + MAINTAINED/PATCH-2 zip; Marrow SDK 1.2.1; BONELAB 1.744.58126
confidence: medium-high (field names high, runtime semantics medium)
last_verified: 2026-12-10
---

# Extended SDK weapon & NPC prefab authoring

Companion to `05-extended-sdk.md` (install/what-it-is). This is the build-the-prefab manual.

**Citation roots used below**

| Prefix | Root |
|---|---|
| `src:` | `C:\Users\<USER>\marrow-research\extended`; every `[src: ext/...]` path is relative to this root (`ext/MarrowSDKExt` is the git package `com.stresslevelzero.marrow.sdk.extended` 1.2.1) |
| `ex:` | `C:\Users\<USER>\marrow-research\extended\Marrow-ExtendedSDK` (original fork: Examples + `SDK Extras`) |
| `ex2:` | `C:\Users\<USER>\marrow-research\extended\Marrow-ExtendedSDK-PATCH-2` |
| `maint:` | `C:\Users\<USER>\marrow-research\extended\Marrow-ExtendedSDK-MAINTAINED` |
| `sdk:` | `C:\Users\<USER>\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk` (official, for crate/pallet API only) |
| `game:` | an assembly under `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies` |
| `local:` | absolute machine path (installed mods / pallets) |

Everything in `src:` is a **dummy**: correct type shape, empty bodies. "game implements" means the behaviour exists only in BONELAB. Do not describe dummy methods as working.

## TL;DR

- Build guns only from `SLZ.Marrow.*` types. `SLZ.Props.Weapons.Gun`, `SLZ.Interaction.CylinderGrip`, `SLZ.Combat.Projectile`, `SLZ.SFX.GunSFX` are **dead namespaces** that still exist only in the old example zips.
- A gun prefab is 7 root components plus one aim/slide controller: `Gun`, `GunSFX`, `ImpactSFX`, `InteractableHost`, `Rigidbody`, `RigidbodySettings`, `SlideVirtualController`, and `HandgunVirtualController` or `RifleVirtualController` (8 total on the example pistol), plus reference nodes; nothing else creates a working weapon.
- All `Gun` references are plain object refs. If a field is empty, that feature is simply off (no runtime search fallback is documented in the dummy).
- Every dynamic object (cartridge, case, projectile, magazine) must first exist as its own prefab **and its own `SpawnableCrate`**; `Spawnable` stores `crateRef` (barcode) + `policyData`, so data assets can only point at packed crates.
- `MagazineState` is an inline `[Serializable]` class, not an asset: it serialises inside `Magazine` (`magazineState:` block in YAML).
- `AmmoSocket` is `[Obsolete]` in 1.2.1 but is still the type `Gun.ammoSocket` expects. Do **not** replace it with `Socket`.
- Layers are load-bearing: grips 15 `Interactable`, socket 18 `Socket`, plug 19 `Plug` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowLayers.cs:11-14].
- The animator contract is visible only in the shipped blank controller: float `SlidePerc`, float `FireSpeed`, states `Neutral`, `SlidePull`, `SlideReturn`, `SlideLocked`, `SlideFire`, `SlideRetract`, `SlideExtend` [src: ext/Marrow-ExtendedSDK/SDK Extras/AnimationsBlanks/Gun.controller:12-233].
- Old example prefabs are structurally usable as a *picture* but their script GUIDs are the old fork's: all 14 distinct `m_Script` GUIDs in `MinimalRifle.prefab` resolve only in `ext/`, none in the 1.2.1 package. Rebuild components; never import-and-hope.
- NPCs use `SLZ.Marrow.AI.AIBrain` + `SLZ.Marrow.PuppetMasta.PuppetMaster` (assembly `SLZ.Marrow.dll`). The zip's `PuppetMasta.*` (namespace without `SLZ.Marrow.`) is the *other* family and does not satisfy `AIBrain.puppetMaster`.

## 0. Which fork gives which field set

| Surface | Original `ex:` | PATCH-2 `ex2:` | Package `src:` (1.2.1) | Use |
|---|---|---|---|---|
| `Gun` fields | `SLZ.Props.Weapons.Gun` (no `weaponSlot`/`ammoSocket`/`entity`, extra `chamberedCartridgeSpentGameObject`) | same | `SLZ.Marrow.Gun` + 3 extra refs, 1 field removed | **package** |
| `Magazine` | `SLZ.Props.Weapons.Magazine` | same | `SLZ.Marrow.Magazine` | package |
| Grips | `SLZ.Interaction.*` | same | `SLZ.Marrow.*` | package |
| Projectile/StabSlash/FirearmCartridge | `SLZ.Combat.*` | same | `SLZ.Marrow.*` | package |
| `InteractableIcon`, global `RigidbodySettings` | `Assembly-CSharp` dummies | same | not in package | MAINTAINED zip (`Scripts/Assembly-CSharp`) |
| RootMotion `PuppetMasta.*` | none | 24 behaviours | not in package | avoid for NPCs |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:424-512] vs [ex: SDK Extras/Assembly-CSharp/SLZ/Props/Weapons/Gun.cs:66-137]; [game: Il2CppSLZ.Marrow.dll] `Il2CppSLZ.Marrow.Gun` field list matches the package dummy (109 field tokens, incl. `weaponSlot`, `ammoSocket`, `entity`, `chamberedCaseGameObject`, `chamberedCatridgeGameObject`; no `chamberedCartridgeSpentGameObject`).

## 1. Component reference

Defaults: dummy fields have no initialisers, so Unity defaults apply (`false`, `0`, `null`) unless noted. "Example" = value in the shipped rifle example.

### 1.1 Root / controller

**`Gun`** — `public class Gun : SpawnEvents, IMarrowEntityCullable` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:18]. Serialized group headers: `Settings`, `Spawn Dependencies`, `References` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:428-461].

| Field | Type | Notes |
|---|---|---|
| `isSilenced` | bool | changes `GunSFX` clip choice (game implements) |
| `roundsPerMinute` | float | example 700 |
| `muzzleVelocity` | float | m/s, used when projectile has no velocity; example 950 |
| `fireMode` | `FireMode` | 0 MANUAL, 1 SEMIAUTOMATIC, 2 AUTOMATIC; example 1 |
| `fireCurve` | `CurveData` | slide pull animation curve |
| `returnCurve` | `CurveData` | slide return curve |
| `isSlideReleaseOnCollision` | bool | |
| `allowFireOnSlideGrabbed` | bool | |
| `isCharged` | bool | initial chamber state |
| `isSlideLockedOnEmpty` | bool | example 1 |
| `isLoaded` | bool | |
| `isMagEjectOnEmpty` | bool | |
| `muzzleFlareSpawnable` | `Spawnable` | crateRef + policyData (struct) |
| `weaponSlot` | `WeaponSlot` | holster slot on the same prefab |
| `ammoSocket` | `AmmoSocket` | magazine well |
| `animator` | `Animator` | required for slide/charging art |
| `host` | `InteractableHost` | normally the same GameObject |
| `entity` | `MarrowEntity` | usually editor-added by "Populate Marrow Components" |
| `internalMagazine` | `MagazineData` | built-in mag (e.g. shotgun tube); conflicts with reload if set |
| `defaultMagazine` | `MagazineData` | spawned when a mag is inserted/pulled |
| `defaultCartridge` | `CartridgeData` | direct chamber round |
| `slideVirtualController` | `SlideVirtualController` | |
| `chargingHandleHelperRenderer` | `Renderer` | highlight target for charging handle |
| `magazineHelperRenderer` | `Renderer` | highlight target for magwell |
| `triggerGrip` | `Grip` | index-finger trigger grip |
| `otherGrips` | `Grip[]` | grips excluded from trigger logic |
| `gunSFX` | `GunSFX` | |
| `proxyOverride` | `TriggerRefProxy` | damage attribution override |
| `shellSpawnTransform` | `Transform` | example `Case_5.56_Chamb` |
| `shellOrientationTransform` | `Transform` | example `EjectPoint` |
| `firePointTransform` | `Transform` | example `FirePoint` |
| `nextCartridgeGameObject` | `GameObject` | art for next round; example `Case_5.56_Next` |
| `chamberedCaseGameObject` | `GameObject` | example `Chamb_Case` |
| `chamberedCatridgeGameObject` | `GameObject` | (typo is in the game type); example `Chamb_Cart` |
| `onFireDelegate` | `Action<Gun>` | runtime event |
| `OnSlideUpdate` | `Action<float>` | |
| `OnSlideGrabbed` / `OnSlideReleased` | `Action` | |
| `OnMagazineEjectDelegate` | `Action` | |
| `isFiring`, `isTriggerPulled` | bool | runtime state, serialized by accident of visibility |
| `animationState` | `AnimationStates` | example 1 = NEUTRAL |
| `slideState` | `SlideStates` | example 1 = RETURNED |
| `hammerState` | `HammerStates` | example 0 = UNCOCKED |
| `cartridgeState` | `CartridgeStates` | example 0 = NONE |
| `lastCompletedAnimation` | `AnimationStates` | `[HideInInspector]` |

Enums [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:20-60]: `FireMode {MANUAL, SEMIAUTOMATIC, AUTOMATIC}`; `AnimationStates {NONE, NEUTRAL, SLIDEPULL, SLIDEPULLREVERSED, SLIDERETURN, SLIDERETURNREVERSED, SLIDELOCKED, SLIDELOCKEDREVERSED, FIRE, FIRERETURN}`; `SlideStates {RETURNING, RETURNED, PULLING, PULLED, LOCKED}`; `HammerStates {UNCOCKED, COCKED}`; `CartridgeStates {NONE, UNSPENT, SPENT}`. `public MagazineState MagazineState {get;set;}` and `MakeStatic()/MakeDynamic()` complete the public surface [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:609-627].

**`GunSFX`** — 12 `AudioClip[]` arrays on one MonoBehaviour [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/GunSFX.cs:6-26]: `fire`, `fireSlow`, `grab`, `secondGrip`, `slidePull`, `slideRelease`, `magazineInsert`, `magazineDrop`, `dryFire`, `dryFireSlow`, `slideLockFire`, `slideLockFireSlow`. Methods the game calls: `GunError`, `GunShot`, `Grab(Vector3 localPosition)`, `SecondGrip(Vector3)`, `SlidePull`, `SlideRelease`, `MagazineInsert`, `MagazineDrop`, `SlideLock`, `DryFire` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/GunSFX.cs:30-75] (game implements). No mixer field: it builds a `ManagedAudioPlayer` internally.

**`GunManager`** — scene singleton, not per-weapon [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/GunManager.cs:8-25]: `static bool HasInstance`, `static GunManager Instance`, serialized `MarrowQuery _playerTag`, `bool CanFireGun`. Event API: `RegisterGunFireCallback(Action<Gun>)`, `RegisterGunGrabbedCallback(Action<Hand,Gun>)`, `RegisterGunDroppedCallback(Action<Hand,Gun>)` (+ Unregister), `DisableGunFire()`, `EnableGunFire()`. Do **not** put it on a gun prefab.

**`SpawnEvents`** (base of Gun/Magazine/AIBrain) — `[SerializeField] protected Poolee _poolee` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:11]. `ValidateComponent()` does `GetComponentInParent<Poolee>(true)` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:41-46], surfaced by an inspector **Validate** button [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:56-72]. If the prefab has no `Poolee`, the button cannot fix it: create one via the editor menu below.

**`InteractableHost`** — `public InteractableHostManager manager`, `public bool ignoreBodyOnGrab`, `Action<InteractableHost,Hand> onHandAttachedDelegate/onHandDetachedDelegate` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/InteractableHost.cs:84-112]. Colliders/grips/force-pull grips are discovered by the host (`Colliders`, `GetGrip()`, `GetForcePullGrip()`) — no inspector list to fill in.

**`WeaponSlot`** — `slotType` (`SlotType {SIDEARM=1, PRIMARY=2, SECONDARY=4, HEAD=8}`), `interactableHost`, `grip`, `UnityEvent onSlotInsert/onSlotRemove` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/WeaponSlot.cs:14-28] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SlotType.cs:6]. 1.2.1 has **no** `gun`/`magazineSocket` fields (old forks did).

### 1.2 Grips

`Grip : HandReciever, IPoolable` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Grip.cs:13].

| Field | Type | Default / range |
|---|---|---|
| `isThrowable` | bool | |
| `ignoreGripTargetOnAttach` | bool | use original target, not virtualised |
| `gripColliders` | `Collider[]` | `[HideInInspector]`; populated by the grip (not authored) |
| `additionalGripColliders` | `Collider[]` | validator checks non-null |
| `handleAmplifyCurve` | `AnimationCurve` | |
| `handPose` | `HandPose` | validator requires non-null |
| `primaryMovementAxis` / `secondaryMovementAxis` | `Vector3` | |
| `gripOptions` | `InteractionOptions` | flags `MultipleHands=1, ToggledGrip=2, FarHover=4, SwitchHands=8` |
| `priority` | float | 0..10; 0 guarantees victory |
| `minBreakForce` / `maxBreakForce` | float | |
| `defaultGripDistance` | float | |
| `radius` | float | |
| `targetTransform` | `Transform` | grip frame; usually a child named `target` |

Subclasses — every serialized/public field:

| Type | Fields (name:type) |
|---|---|
| `TargetGrip : Grip` | `rotationLimit:float` (0-180, default 180), `rotationPriorityBuffer:float`, `handPoseOnFlippedPrimaryAxis:HandPose`, `targetFlipOnPrimaryAxis:bool`, `targetFlipOnTertiaryAxis:bool` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/TargetGrip.cs:6-29] |
| `CylinderGrip : TargetGrip` | `dynamicFriction:float`, `staticFriction:float`, `limit:float` (m ±), `hasCapA:bool`, `hasCapB:bool`, `ignoreFlipOnZ:bool`, `rotationalFrictionMult:float`, `aspectRatio:float`, `variableRadius:bool`, `RadiusCurve:AnimationCurve` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/CylinderGrip.cs:7-33] |
| `BarrelGrip : TargetGrip` | `ringThickness:float`, `ringHandPose:HandPose`, `ringMinBreakForce/ringMaxBreakForce:float`, `sideHandPose:HandPose`, `sideMin/MaxBreakForce:float`, `edgeHandPose:HandPose`, `edgeMin/MaxBreakForce:float`, `capHandPose:HandPose`, `capMin/MaxBreakForce:float`, `isCurveOverride:bool`, `heightAndRadiusCurve:AnimationCurve`, `enabledCaps:Caps` (flags) [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/BarrelGrip.cs:53-99] |
| `BoxGrip : TargetGrip` | `sandwichSize:float=0.15`, `edgePadding:float=0.2`, `faceInsetdistance:float`, `faceDepth:float`, `sandwichHandPose:HandPose`, `canBeSandwichedGrabbed:bool`, `edgeHandPose:HandPose`, `edgeHandPoseRadius:float=0.05`, `canBeEdgeGrabbed:bool`, `cornerHandPose:HandPose`, `cornerHandPoseRadius:float=0.05`, `canBeCornerGrabbed:bool`, `faceHandPose:HandPose`, `faceHandPoseRadius:float=1`, `canBeFaceGrabbed:bool`, `enabledFaces/ enabledEdges/ enabledCorners` (flags), `_boxCollider:BoxCollider` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/BoxGrip.cs:94-157] |
| `ForcePullGrip : MonoBehaviour` | `maxSpeed:float`, `state:GripState` (property), `Enable()/Disable()`, `OnForcePullComplete(Hand)` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ForcePullGrip.cs:10-169]. Not a `Grip`: place it **on the same GameObject** as a grip; validator requires ≥1 `Grip` there |
| `AlignPlug : Plug` | `proxyGrip:Grip`, `minSwingAngle:float` (Range 30-90), protected `_lastSocket:Socket` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AlignPlug.cs:7-34] |
| `AmmoPlug : AlignPlug` | `magazine:Magazine` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AmmoPlug.cs:3-7] |

`Plug` base: `host:InteractableHost`, `effectiveRadius:float` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Plug.cs:7-9]. `Socket` base: `proxyGrip:Grip`, `endDistance:float`, `influenceRadius:float`, `endTransform:Transform`, `host:InteractableHost`, `cutoffDirection:Transform` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Socket.cs:17-32].

### 1.3 Magazine + socket

**`Magazine : SpawnEvents`** [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Magazine.cs:13,53-88]:

| Field | Type | Notes |
|---|---|---|
| `magazineState` | `MagazineState` | `[SerializeField]`, inline |
| `magazinePlug` | `AmmoPlug` | the `Plug` node |
| `grip` | `Grip` | primary grab grip |
| `insertPointTransform` | `Transform` | example node `InsertPoint` |
| `interactableHost` | `InteractableHost` | same GameObject |
| `firstCartridgeTarget` | `GameObject` | art slot 1 |
| `secondCartridgeTarget` | `GameObject` | art slot 2 |
| `ammoPouchOffset` | `SimpleTransform` | position+rotation offset when stored in pouch |
| `isMagazineInserted` | bool | `[HideInInspector]` |
| `ignoreSecondBulletSpawn` | bool | |

**`MagazineState`** `[Serializable]`: `magazineData:MagazineData`, `cartridgeData:CartridgeData`, `Action<int> onAmmoChange`, `int AmmoCount` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/MagazineState.cs:7-16]. Game methods: `Initialize(CartridgeData,int)`, `Refill`, `PullCartridge`, `SetCartridge`, `AddCartridge(int,CartridgeData=null)`, `ClearMagazine`, `GetCartridgeData` (game implements).

**`AmmoSocket : Socket`** — `[Obsolete("Deprecated. Use the new plug and socket system instead.")]` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AmmoSocket.cs:8]. Still referenced by `Gun.ammoSocket`.

| Field | Type | Example (`MinimalRifle`) |
|---|---|---|
| `platform` | string | `CustomRifle` — must equal `MagazineData.platform` |
| `primaryGrip` | `Grip` | the rifle's `triggerGrip` grip |
| `gun` | `Gun` | root Gun |
| `despawnOnInsert` | bool | 0 |
| `onUpdateProxyGripState` | `Action<Gun>` | runtime |
| inherited `proxyGrip` | `Grip` | grip reachable on the magwell |
| inherited `endDistance` | float | 0.0654 |
| inherited `influenceRadius` | float | 0.25 |
| inherited `endTransform` | `Transform` | 0 (uses socket transform) |

### 1.4 Ammo / data assets

| Type | Fields | Source |
|---|---|---|
| `MagazineData : ScriptableObject` | `spawnable:Spawnable`, `platform:string`, `rounds:int` | [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/MagazineData.cs:5-13] |
| `CartridgeData : ScriptableObject` | `projectile:ProjectileData`, `cartridgeSpawnable:Spawnable`, `cartridgeCaseSpawnable:Spawnable`, `Name:string` (getter; private `_name` set in `Awake`, game implements) | [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/CartridgeData.cs:5-20] |
| `ProjectileData : ScriptableObject` | `spawnable:Spawnable`, `mass:float` (kg), `startVelocity:float` (m/s), `AttackType:AttackType`, `damageMultiplier:float`, `count:int` (1-10), `emissionType:EmissionType`, `angle:float` (0-180), `radius:float` (0-1) | [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/ProjectileData.cs:5-37] |
| `AmmoGroup : ScriptableObject` | `KeyName:string`, `cartridges:CartridgeData[]` | [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AmmoGroup.cs:8-13] |
| `AmmoInventory : MonoBehaviour` | `lightAmmoGroup`, `mediumAmmoGroup`, `heavyAmmoGroup` (`AmmoGroup`), `Action onAmmoUpdate`, `Action<string,int> onAmmoUpdateCount`; API `GetCartridgeCount`, `AddCartridge`, `RemoveCartridge`, `GetGroupByCartridge` | [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AmmoInventory.cs:12-80] |
| `Spawnable` (struct) | `crateRef:SpawnableCrateReference`, `policyData:SpawnPolicyData` | [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:7-17] |
| `SpawnPolicyData : ScriptableObject` | `groupByCrate:bool`, `maxSize:int`, `mode:PolicyRule {GROW, REUSEOLDEST, REUSENEWEST, REUSENONE}`, `skipDisable:bool` | [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:5-27] |

`AttackType` is `[Flags]`: `Piercing=1, Blunt=2, Fire=8, Slicing=0x10, Stabbing=0x20, None=0x40` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/AttackType.cs:5-12]. `EmissionType {POINT=0, CONE=1, SPHERE=2}` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/EmissionType.cs]. `AmmoInventory` belongs on the **player rig**, not the gun (it is the pouch reserve).

### 1.5 Projectile, cartridge, FX

There is **no `Bullet` component** in 1.2.1: the projectile is `SLZ.Marrow.Projectile` (old fork: `SLZ.Combat.Projectile`). Emission is handled by the static `SLZ.Marrow.ProjectileEmitter` (`Register(ProjectileData)`, `Emit(ProjectileData, Transform, TriggerRefProxy)`) [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ProjectileEmitter.cs:12-58] — it is not a component, so there is nothing to add to a prefab.

| Type | Fields |
|---|---|
| `Projectile : MonoBehaviour` | `trail:TrailRenderer`, `startSpeed:float`, `Mass:float`, `ammoAttribute:AttackType`, `collisionLayers:LayerMask`, `allowBulletDrop:bool`, `applyRemainderForceToCollision:bool`, `MaxParticleSpawns:int` (Range 0-19), `onCollision:UnityEventCollision`, `showDebugLines:bool`; private `_data:ProjectileData` is **not** serialized in 1.2.1 [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Projectile.cs:12-72] |
| `FirearmCartridge : MarrowBehaviour, IPoolable` | private `_poolee:Poolee` `[SerializeField]`, `shellSfx:ShellSFX`, private `renderers:Renderer[]` `[SerializeField]`, `startSpeed:float`, `startAxisSpeed:float` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/FirearmCartridge.cs:8-19] |
| `ShellSFX` | `impact:AudioVarianceData`, `eject:AudioVarianceData`, `ejectSlowmo:AudioVarianceData` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ShellSFX.cs:7-13] |
| `ImpactSFX` | `impactSoft/ impactHard/ destruction/ jointBreak:AudioClip[]`, `altImpactColliders:Collider[]`, `altImpact:AudioClip[]`, `pitchMod:float`, `bluntAttack:bool`, `bluntDamageMult:float`, `minVelocity:float`, `velocityClipSplit:float`, `jointBreakVolume:float`, `manager:ImpactSfxManager` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ImpactSFX.cs:10-37] |

Example projectile values: `startSpeed 800`, `Mass 0.015`, `ammoAttribute 1` (Piercing), `collisionLayers 54902033`, `allowBulletDrop 1`, `MaxParticleSpawns 3`, `onCollision` → `ParticleSystem.Play` [ex: Examples/Minimal Rifle with Mag and Projectile/MinimalProjectile.prefab:156-200]. The old prefab also serialises `onCreate`/`onDestroy` and `projectileMeshGameObject`, which 1.2.1 `Projectile` does not declare — harmless dead keys.

### 1.6 Virtual controllers

`VirtualControllerOverride : MonoBehaviour`: `host:IGrippable`, `allowSingleHandOverride:bool`, `useTheseSettings:bool`, `virtualControllerSettings:VirtualControllerSettings`, `primaryGrips:Grip[]`, `ignoreGrips:Grip[]` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VirtualControllerOverride.cs:6-20].

| Type | Fields |
|---|---|
| `HandgunVirtualController` | `shoulderTransform:Transform`; consts `enhanceIntensity=0.6`, `angleThreshold=15`; `Reset()` exists (game implements it) `[INFERENCE]` it seeds `virtualControllerSettings` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/HandgunVirtualController.cs:9-16] |
| `SlideVirtualController : ... , IGunSlideable` | `pullDistance:float`, protected `speedLimit:float`, `trackTransform:Transform`, `slideDirectionInTrack:Vector3`, protected `_isFrozen`, `_slideDistance`, `_lastContDisp`, `_slideDirectionInSecGripHandle`, `_slideIsPulled`, `_lastDeltaMag`; events `OnSlideGrabbed`, `OnSlideReleased`, `OnSlideUpdate(Action<float>)`, `OnSlidePulled`, `OnSlideReturned` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SlideVirtualController.cs:7-116] |
| `RifleVirtualController` | `shoulderTransform:Transform`, `testCollider:Collider`, `maxDistance:float`, `rotationMult:float`, `positionMult:float` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/RifleVirtualController.cs:6-16] |
| `PumpShotgunVirtualController : SlideVirtualController` | `rifleVirtualController:VirtualControllerOverride`; private `_virtualPerc`, `_currentPerc`, `_finalSlideDistance` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PumpShotgunVirtualController.cs:3-9] |

Wiring rule from the old validator: `SlideVirtualController.trackTransform` must reference a transform **outside** the `SlideMover` GameObject, and `primaryGrips` must equal `ignoreGrips` [ex: SDK Extras/Editor/GunValidation.cs:92-113]. `HandgunVirtualController` should have `virtualControllerSettings.lookRotationWeight == 0` and a non-null `shoulderTransform` [ex: GunValidation.cs:74-90].

### 1.7 Hand poses

`HandPose : ScriptableObject` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/HandPose.cs:8-96]: `primaryAxis:Vector3`, `secondaryAxis:Vector3`, `wristOffset:Vector3`, `swingRotationLimit:float`, `twistRotationLimit:float`, `poseData:PoseDataGroup[]`, `leftOffsetRotation:Quaternion`, `rightOffsetRotation:Quaternion`; nested `PoseDataGroup {radius:float, poseArray:PoseData[]}` and `PoseData {nativePry, thumb1, index1, middle1, ring1, pinky1:Quaternion, thumb2/3 … pinky2/3:float, leftHandle/invLeftHandle/rightHandle/invRightHandle/leftArtHandle/rightArtHandle:SimpleTransform}`. Pose assets ship in the zip at `maint:Data/HandPose/` (24 assets, e.g. `BarrelGrip.asset`), referenceable because they point at the package GUID `c8dee6e9…`. Attach one per `Grip.handPose`; use `TargetGrip.handPoseOnFlippedPrimaryAxis` for mirrored grabs.

### 1.8 Old-fork field deltas (do not copy blindly)

| Old type (fork) | Delta vs 1.2.1 | Consequence |
|---|---|---|
| `SLZ.Props.Weapons.Gun` | has `chamberedCartridgeSpentGameObject`, `Action onFireDelegate` (no `Gun` arg), `OnMagazineForceInsert`, `kickForce`; lacks `weaponSlot`, `ammoSocket`, `entity` | old prefab YAML has a dead `chamberedCartridgeSpentGameObject` key and no socket ref |
| `SLZ.Props.Weapons.WeaponSlot` | has `gun:Gun`, `magazineSocket:AmmoSocket` | old validators reference them; 1.2.1 `WeaponSlot` has neither |
| `SLZ.Combat.Projectile` | has `onCreate`/`onDestroy` (UltEvents), `projectileMeshGameObject` | dead keys on import |
| `SLZ.SFX.GunSFX` | same 12 arrays | only namespace differs |
| `SLZ.Interaction.SlideMover` → `SLZ.Marrow.SlideMover` | same purpose, new namespace/GUID | old `m_Script` missing |
| global `RigidbodySettings` → `SLZ.Marrow.Interaction.RigidbodySettings` | new namespace/GUID (`ed9c69cc…`) | old prefab shows Missing on that component |
| `SLZ.Bonelab.DisableDelay` | no current equivalent dummy resolves; nearest is `SLZ.Marrow.Pool.DespawnDelay` (`secondsUntilDisable:float`) | projectile root has one unresolved script |

## 2. Prefab hierarchy recipes

Common rules: root has **no** collider/renderer (validator "best practice" [ex: SDK Extras/Editor/SharedValidation.cs:82-92]); the root gets `Rigidbody`, `InteractableHost`, `RigidbodySettings`, `Gun` (the same validator also advises "Root shouldn't have Rigidbody", which every shipped gun example violates — keep the Rigidbody on the root, as the examples and the game's own prefabs do); grips live on layer 15 with a collider and an `InteractableIcon`; the ammo socket GameObject is layer 18; the magazine plug is layer 19.

### 2.1 Recipe A — minimal semi-automatic pistol

```
Pistol (L0)                       Rigidbody, InteractableHost, RigidbodySettings, ImpactSFX,
                                  Gun, GunSFX, SlideVirtualController, HandgunVirtualController  [+MarrowEntity]
  Mesh/                           (no components)
    Body                          MeshFilter/MeshRenderer, BoxCollider(s)
    Slide                         MeshFilter/MeshRenderer, BoxCollider
  Colliders/                      (optional; colliders may live on Mesh)
  Grips/
    HandlePrimaryGrip (L15)       TargetGrip, ForcePullGrip, SphereCollider, InteractableIcon
      HandlePrimaryTarget (L15)   (grip target transform)
    HandleSecondaryGrip (L15)     TargetGrip, SphereCollider, InteractableIcon
      HandleSecondaryTarget
    SlideGrip (L15)               TargetGrip, SlideMover, SphereCollider, InteractableIcon
      TargetFrontSlide (L15)
      TargetBackSlide (L15)
  PointOfInterest/
    FirePoint          CenterOfMass        EjectPoint        Case
    BulletChamb1       BulletChamb2        ShoulderPoint     SlideGuide
  Sockets/
    Ammo Socket (L18)             SphereCollider, AmmoSocket
      GripCapsule (L15)           TargetGrip, InteractableIcon, SphereCollider
```

Mirrors `SimpleHandgunExample.prefab` (root components + `HandgunVirtualController` + `SlideVirtualController`, grips and point nodes exactly as above) [ex: Examples/SimpleHandgunExample.prefab]. `SlideMover` is on the slide grip, not the root [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/SlideMover.cs].

Pistol wiring (field → node):

| Gun field | Target |
|---|---|
| `host` | root `InteractableHost` |
| `animator` | root `Animator` |
| `gunSFX` | root `GunSFX` |
| `ammoSocket` | `Sockets/Ammo Socket` `AmmoSocket` |
| `triggerGrip` | `Grips/HandlePrimaryGrip` `TargetGrip` |
| `otherGrips` | `HandleSecondaryGrip`, `SlideGrip` |
| `slideVirtualController` | root `SlideVirtualController` |
| `shellSpawnTransform` | `Case` |
| `shellOrientationTransform` | `EjectPoint` |
| `firePointTransform` | `FirePoint` |
| `chamberedCaseGameObject`, `chamberedCatridgeGameObject`, `nextCartridgeGameObject` | `Case`/`BulletChamb1`/`BulletChamb2` art children (use the matching art nodes) |
| `defaultMagazine` / `defaultCartridge` | data assets (§3) |
| `muzzleFlareSpawnable` | VFX crate |
| `HandgunVirtualController.shoulderTransform` | `PointOfInterest/ShoulderPoint` |
| `AmmoSocket.primaryGrip`, `AmmoSocket.gun`, `AmmoSocket.platform` | trigger grip / root Gun / magazine platform string |
| `SlideVirtualController.trackTransform` | `SlideGuide` (outside the slide-mover object) |

`SimpleHandgunExample` uses `SLZ.Interaction.*`/`SLZ.Props.Weapons.*` scripts only — structurally correct, type-stale [ex: Examples/SimpleHandgunExample.prefab m_Script GUIDs].

### 2.2 Recipe B — magazine-fed rifle with charging handle and ejection

```
Rifle (L0)                        Rigidbody, InteractableHost, RigidbodySettings, ImpactSFX,
                                  Gun, GunSFX, SlideVirtualController, RifleVirtualController  [+MarrowEntity]
  WeaponData                      WeaponSlot
  Grips/
    Handle Grip (L15)             TargetGrip, ForcePullGrip, SphereCollider, InteractableIcon   [triggerGrip]
    Barrel Grip (L15)             CylinderGrip, CapsuleCollider, InteractableIcon
    Barrel Tip Grip (L15)         CylinderGrip, CapsuleCollider, InteractableIcon
    Stock Grip Bottom/Top (L15)   CylinderGrip, CapsuleCollider, InteractableIcon
    Gun Body Grip Front (L15)     TargetGrip, BoxCollider, SphereCollider, InteractableIcon
    Gun Body Grip Top (L15)       CylinderGrip, CapsuleCollider, InteractableIcon
  Charging Slider (L15)           TargetGrip, SlideMover, SphereCollider, InteractableIcon
    Indicator Location (L15)
    Charging Handle               (mesh)
  Sockets/
    Ammo Socket (L18)             AmmoSocket, SphereCollider
      GripCapsule (L15)           TargetGrip, InteractableIcon, SphereCollider
  ImportantPoints/                (empty transforms)
    ShoulderPoint   TrackTarget   EjectPoint   FirePoint   CenterOfMass
    Case_5.56_Chamb  Chamb_Case   Chamb_Cart   Case_5.56_Next      (L10 Dynamic)
  Mesh/                           Gun Body, Barrel, Barrel tip, Stock, Trigger, Hand Grip,
                                  Magazine Holder, Trigger Floor, indicators
```

Parsed from `MinimalRifle.prefab` (layers and components exactly as listed; note the example root lacks `MarrowEntity`) [ex: Examples/Minimal Rifle with Mag and Projectile/MinimalRifle.prefab].

Verified reference values in that prefab: `roundsPerMinute 700`, `muzzleVelocity 950`, `fireMode 1`, `isSlideLockedOnEmpty 1`; `animator`→root Animator, `host`→root host, `slideVirtualController`→root, `gunSFX`→root; `shellSpawnTransform`→`Case_5.56_Chamb` transform, `shellOrientationTransform`→`EjectPoint`, `firePointTransform`→`FirePoint`, `nextCartridgeGameObject`→`Case_5.56_Next`, `chamberedCaseGameObject`→`Chamb_Case`, `chamberedCatridgeGameObject`→`Chamb_Cart`, `triggerGrip`→`Handle Grip`'s `TargetGrip`; `AmmoSocket` values `platform CustomRifle`, `endDistance 0.0654`, `influenceRadius 0.25`, `primaryGrip`→trigger grip, `gun`→root [ex: …/MinimalRifle.prefab:481-540, 1245-1258].

Magazine prefab (companion):

```
Magazine (L0)                     Rigidbody, InteractableHost, ImpactSFX, Magazine, RigidbodySettings
  Plug (L19)                      AmmoPlug            → Magazine.magazinePlug
  Grips/
    Main Grip (L15)               TargetGrip, ForcePullGrip, BoxCollider, InteractableIcon
      target (L0)                 (grip target)
  ImportantPoints/
    First Cartridge  Second Cartridge   → firstCartridgeTarget / secondCartridgeTarget
    InsertPoint                          → insertPointTransform
  Mesh/                           Cube, Cube (1)
```

`AmmoPlug` in the example: `host`→magazine root host, `effectiveRadius 0.1`, `proxyGrip`→`Main Grip` `TargetGrip`, `minSwingAngle 45`, `magazine`→root `Magazine` [ex: …/MinimalMagazine.prefab:325-345].

Cartridge prefab: root `FirearmCartridge` + `ShellSFX`, children `bullet` (visual) and `case` [ex: …/Minimal Cartridge.prefab]. Case prefab: root `FirearmCartridge` + `ShellSFX`, child `case` [ex: …/Minimal Cartridge Case.prefab].

Projectile prefab: root `Projectile` + `Rigidbody` + `Collider` (+ trailing script the old fork called `DisableDelay`), `TrailRenderer` assigned to `trail`, optional particle child driven by `onCollision` [ex: …/MinimalProjectile.prefab].

### 2.3 Recipe C — melee sword and throwable prop

Sword (parsed):

```
Sword (L10 Dynamic)               Rigidbody, InteractableHost, RigidbodySettings, StabSlash, WeaponSlot(child)
  Grips/
    Handle Grip (L15)             CylinderGrip, ForcePullGrip, CapsuleCollider, InteractableIcon
    Blade Grip Top (L15)          BoxGrip, BoxCollider
  Hitboxes/
    blade (L10)                   CapsuleCollider        → StabSlash.stabPoints[].pointCollider
  ImportantPoints/com, Tip
  Mesh/ Guard, Blade, Handle
```

`SLZ.Marrow.StabSlash` serialized: `stabPoints:StabPoint[]`, `slashBlades:SlashBlade[]`, `bladeAudio:BladeAudio` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/StabSlash.cs:288-292]. `StabPoint` fields: `pointTran:Transform`, `pointCollider:Collider`, `maxDepth`, `aspectRatio`, `stabBreakForce`, `sharpness`, `depthResistanceMult`, `linearSpring`, `linearDamp`, `damage` (all float) [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/StabSlash.cs:37-62]. Example values: `maxDepth 0.8`, `aspectRatio 5.01`, `stabBreakForce 100000`, `sharpness 0.1`, `linearSpring 4500`, `linearDamp 800`, `damage 1` [ex: Examples/MinimalSword.prefab:183-200]. The old prefab's `StabSlash` GUID belongs to `SLZ.Combat.StabSlash`; do not reuse.

Throwable (can): root `Rigidbody`, `InteractableHost`, `ImpactSFX`; child `Grips/Cylinder Grip` (`CylinderGrip` + `InteractableIcon` + `CapsuleCollider`); mesh child with colliders [ex: Examples/SimpleCanItem/SimpleCanItem.prefab]. Set `Grip.isThrowable = true` if it should leave the hand on release. Note the can example leaves the grip on layer 0; on a 1.2.x project put it on 15 (validator "Recommended: Grips are all on the Interactable layer").

## 3. Data-asset chain

Order matters: **prefab → crate → data asset**. `Spawnable.crateRef` stores a barcode; the crate must exist before the data asset can point at it.

1. `ProjectileData` (`Variables/Projectile Data`) → `spawnable` = SpawnableCrate of the projectile prefab; `mass 0.009`, `startVelocity 838`, `AttackType 1`, `damageMultiplier 1.5`, `count 1`, `emissionType 0` in the example [ex: …/MinimalProjectileData.asset:25-35].
2. `CartridgeData` (`Variables/Bullet Item`) → `projectile` = that asset; `cartridgeSpawnable` = cartridge prefab crate; `cartridgeCaseSpawnable` = case prefab crate [ex: …/MinimalCartridgeData.asset:14-32].
3. `MagazineData` (`Variables/Magazine Item`) → `spawnable` = magazine crate, `platform` = `CustomRifle`, `rounds` = 30 [ex: …/MinimalMagazineData.asset:20-34].
4. `Gun.defaultMagazine` / `Gun.defaultCartridge` → those two assets (rifle prefab does exactly this). For a fixed-magazine gun use `Gun.internalMagazine` instead and leave `defaultMagazine` empty. The old validator warns when `internalMagazine` is set *and* `defaultMagazine.rounds == 999999`, implying 999999 is used as an "infinite" marker [ex: SDK Extras/Editor/GunValidation.cs:47-54] `[UNVERIFIED]` game semantics.
5. `AmmoGroup` assets (`StressLevelZero/Ammo Group`) assign light/medium/heavy pools on the player's `AmmoInventory`. `AmmoGroup.KeyName` is the string that `AmmoSocket.platform`-independent reserve lookups use (`GetCartridgeCount(string groupKey)`).
6. Spawn policy: assign a `SpawnPolicyData` (`StressLevelZero/Spawn Policy Data`) to each `Spawnable.policyData`. The old `GunCartridgePolicyData.asset`/`GunMagazinePolicyData.asset` are **not** special types — they are `SpawnPolicyData` assets whose `m_Script` GUID (`35da7452…`) no longer resolves, containing only `maxSize`/`mode` [ex: SDK Extras/Cartridges/GunCartridgePolicyData.asset]. Recreate them as `SpawnPolicyData` with `groupByCrate/maxSize/mode/skipDisable`.

Creation menus (package attributes): `Variables/Projectile Data`, `Variables/Bullet Item`, `Variables/Magazine Item`, `Variables/Animation Curve` (`CurveData`, used by `fireCurve`/`returnCurve`), `StressLevelZero/Ammo Group`, `StressLevelZero/Spawn Policy Data`, `StressLevelZero/HandPose`, `StressLevelZero/HandPoseData`, `StressLevelZero/Base Enemy Config`, `StressLevelZero / NPC_Profile`, `StressLevelZero / EncounterProfile` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/CurveData.cs:5].

GUID caveat: the four example `.asset` files reference `m_Script` GUIDs `e5542b3b…` (`CartridgeData`), `7455af27…` (`MagazineData`), `9c9e8f88…` (`ProjectileData`), which resolve to **no** `.meta` in any fork or the package (verified by walking every `.cs.meta` in all Extended repos + official 1.2.1). They will show as *Missing (Mono Script)* and must be recreated, not imported. Cross-references *between* the example assets (`defaultMagazine`, `projectile`) are still valid because those GUIDs belong to the `.asset` files themselves.

## 4. Animation / audio / FX wiring

Animator contract (only place it is written down is the fork's blank controller) [src: ext/Marrow-ExtendedSDK/SDK Extras/AnimationsBlanks/Gun.controller:11-233]:

| Kind | Names |
|---|---|
| Float parameters | `SlidePerc` (default 1), `FireSpeed` (default 1) |
| States (Base Layer) | `Neutral`, `SlidePull`, `SlideReturn`, `SlideLocked`, `SlideFire`, `SlideRetract`, `SlideExtend` |

`Gun` caches hashes `fireSpeedHash`, `neutralHash`, `slidePullHash`, `slideReturnHash`, `slideLockedHash` at Awake [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:544-554] — i.e. it drives `FireSpeed` float and plays the five matching states; `SlidePerc` comes from `SlideVirtualController.OnSlideUpdate` [game: Il2CppSLZ.Marrow.dll `Il2CppSLZ.Marrow.Gun`]. The literal strings are not recoverable from the interop metadata (they are passed to `Animator.StringToHash`/`Animator.Play` at runtime), so copy a shipped gun's controller or build the seven states with these names. `[UNVERIFIED]` exact enum→state mapping for `FIRE`/`FIRERETURN`.

Audio: root `GunSFX` (12 arrays, §1.1). Gun code calls `GunShot`, `DryFire`, `SlidePull`, `SlideRelease`, `MagazineInsert`, `MagazineDrop`, `SlideLock`, `Grab`, `SecondGrip` (game implements). `ImpactSFX` handles collision/destruction/joint-break sounds; `ShellSFX` (on the cartridge/case prefab) handles `eject`/`ejectSlowmo`/`impact`.

Muzzle FX: `Gun.muzzleFlareSpawnable` is a `Spawnable`; the example stores `crateRef` with barcode `c1534c5a-93e8-405b-89e2-e39c466c6172` (GUID-form barcode, generated) and a `policyData` [ex: …/MinimalRifle.prefab:503-515]. Use a crate with `SpawnPolicyData` sized for rapid fire (`maxSize` ≫ magazine size) and `skipDisable` if the flash is one-frame.

Shell ejection: `Gun.shellSpawnTransform` = spawn pose, `shellOrientationTransform` = facing (`EjectPoint`), art keys `nextCartridgeGameObject`, `chamberedCaseGameObject`, `chamberedCatridgeGameObject`; `FirearmCartridge.startSpeed` / `startAxisSpeed` set the toss. `CartridgeData.cartridgeSpawnable` is what gets instantiated, `cartridgeCaseSpawnable` is the spent case.

Hand poses: assign `HandPose` on every `Grip` (validator fails otherwise [ex: SDK Extras/Editor/SharedValidation.cs:55-63]); `TargetGrip` supports a flipped-axis pose. `SimpleTransform ammoPouchOffset` on `Magazine` positions the mag in the pouch (example pos `(-0.0057, 0, -0.0008)`, rot `(0.1001,-0.0622,-0.7067,0.6976)`).

## 5. Packaging

Per prefab, create one `SpawnableCrate` (GUID `34569ddb84e20304981812b1c448d930` [ex: …/Minimal Rifle.asset:11]):

| Field | Value |
|---|---|
| `_mainAsset._assetGUID` | prefab GUID (`0b26e131…` = `MinimalRifle.prefab`; matches exactly [ex: …/Minimal Rifle.asset:29]) |
| `_pallet` | your Pallet asset |
| `_title` / `_description` | display text |
| `_tags` | free strings; real packs use `Gun`, `Weapon`, `Rifle`, `Pistol`, `SMG`, `Shotgun`, `Magazine`, `Cartridge`, `Ammo`, `Melee` |
| `_barcode` | auto-generated: `<PalletBarcode>.<CrateTypeName>.<Title-without-dots>` |
| `_previewMesh` | optional preview mesh asset |
| `_colliderBounds` | auto-computed from prefab bounds |
| `_unlockable` / `_redacted` | mags are usually `_redacted: 1` so they cannot be spawned directly |

Barcode derivation is code, not convention: `Barcode.GenerateID(force, Pallet.Barcode.ID, GetCrateName(type), Title.Replace(".",""))` [sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:85-88], sanitised to `[a-zA-Z0-9.]`, separator `.`, max 120 chars [sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:44,74-92] and [sdk: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:280-288]. Real output confirms the shape: `Alrauna.AlraPack.Spawnable.IWIUziProPistol`, `…Spawnable.IWIUProMagazine`, `…Spawnable.Cartridge9mm`, `…Spawnable.Cartridge9mmCase` [local: C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods\Alrauna.AlraPack\Alrauna.AlraPack.pallet.json]. Magazines/cartridges are almost always `tags: []` and hidden from the menu; only the gun carries `Gun`/`Rifle`.

Validation:
- Old forks: `Tools/Validate Gun Prefab`, `Tools/Validate Magazine Prefab`, `Tools/Validate Sword prefab` in the Prefab Stage [ex: SDK Extras/Editor/GunValidation.cs:14-16; MagazineValidation.cs:6-8]. They check host/socket/grip references and layers; they compile only with the old `SLZ.Interaction`/`SLZ.Props.Weapons` types, so they **do not exist** in a MAINTAINED/current project.
- Current: manual checklist — root has `InteractableHost`; every grip on layer 15 with a collider + non-null `handPose`; socket on 18 with `host`; plug on 19 with `host`; `AmmoSocket.platform == MagazineData.platform`; `Gun.host`/`defaultMagazine`/`defaultCartridge` set; `Poolee` present (use `GameObject/[Experimental] Populate Marrow Components` to add `Poolee`+`MarrowEntity`+`MarrowBody`/`MarrowJoint`s [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:705-735]).

Pack/install: Asset Warehouse → select Pallet → **Pack Pallet** → *Pack for PC* / *Pack for Quest* → **Install for BONELAB on PC** or copy `AuthorName.PalletName` into `…\AppData\LocalLow\Stress Level Zero\BONELAB\Mods` → spawn from the Utility Gun menu [wiki: BuildPallet.md]. Dummies never execute in the editor, so the only behavioural test is in game.

## 6. NPC / PuppetMaster authoring

Two component families exist in the game; only one is an NPC:

| Family | Assembly | Classes (game count) | Package/zip coverage |
|---|---|---|---|
| `SLZ.Marrow.PuppetMasta.*` | `SLZ.Marrow.dll` | 47 | 25 package dummies (`src:…/PuppetMasta/`) — **this is the NPC family** |
| `PuppetMasta.*` (RootMotion-derived, no `SLZ.Marrow`) | `Assembly-CSharp.dll` | 26 | 15 MAINTAINED zip dummies under `maint:Scripts/Assembly-CSharp/PuppetMasta/`; PATCH-2 ships them under `SDKScriptExtras/PuppetMasta/` |

Evidence for the split: `AIBrain.puppetMaster` is typed `SLZ.Marrow.PuppetMasta.PuppetMaster` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/AIBrain.cs:9,91], and `PuppetMasta.PuppetMaster` does not exist in either zip — only `SLZ.Marrow.PuppetMasta.PuppetMaster` does [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/PuppetMaster.cs:12-15]. **Both families are used in a vanilla NPC.** The puppet solver (`PuppetMaster`) is the package family; the concrete locomotion behaviour (`PuppetMasta.BehaviourPowerLegs`) is the zip family and satisfies `AIBrain.behaviour` because it derives from `SLZ.Marrow.PuppetMasta.BehaviourBaseNav`. Do not substitute the zip's `PuppetMasta.PuppetMaster` for the package `PuppetMaster`. See `18-npc-creation.md` §2 for the parsed vanilla Null Body hierarchy and §6 for the full manual recipe.

Parsed vanilla hierarchy (Null Body, UnityPy):

```
NullBody (root)                    Health, AIBrain, InteractableHostManager, AgentLinkControl, MarrowEntity
  AiRig                            BehaviourPowerLegs (zip), anim targets, NavMeshAgent
  Physics                          PuppetMaster (package), 17 muscle bodies/joints
  brettEnemy@neutral               Animator (head/gaze)
  char_voidNullmen                 Animator + SkinnedMeshRenderers (visuals)
```

Full component roles, field contracts, and the step-by-step assembly are in `18-npc-creation.md`.

| Component | Role / key fields |
|---|---|
| `AIBrain : SpawnEvents` | `behaviour:BehaviourBaseNav`, `puppetMaster:PuppetMaster`, `dontClearBaseConfig:bool`, `isDead:bool`, `Action<AIBrain> onDeathDelegate/onResurrectDelegate/onNPC_DeathDelegate`, `SpawnGroupEvent OnGroupDeregister`; `MentalState` property [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/AIBrain.cs:89-112] |
| `PuppetMaster : MarrowBehaviour, IPoolable` | `humanoidConfig:PuppetMasterHumanoidConfig`, `targetRoot:Transform`, `state:PuppetMaster.State`, `stateSettings:PuppetMaster.StateSettings`, `mode:PuppetMaster.Mode`, `blendTime:float`, `solverIterationCount:int`, `visualizeTargetAnimation/visualizeTargetPose:bool`, `mappingWeight/muscleWeight/muscleSpring/muscleDamper:float`, `updateJointAnchors/angularLimits/internalCollisions:bool`, `muscles:Muscle[]`, `OnPostInitiate/OnRead/OnWrite/OnPostLateUpdate/OnHierarchyChanged` delegates [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/PuppetMaster.cs:597-669] |
| `BehaviourPuppet : BehaviourBase` | `masterProps:MasterProps`, `groundLayers:LayerMask`, `collisionLayers:LayerMask`, `collisionThreshold:float`; `MasterProps` contains `normalMode`, `mappingBlendSpeed`, `activateOnStaticCollisions`, `activateOnImpulse`, pin weights `unpinParents/unpinChildren/unpinGroup`, `minMappingWeight/maxMappingWeight`, `disableColliders`, `regainPinSpeed`, `collisionResistance`, `knockOutDistance`, `puppetMaterial/unpinnedMaterial:PhysicMaterial`, `groups:Muscle.Group[]`, `props:MuscleProps` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BehaviourPuppet.cs:30-118] |
| `BehaviourBaseNav : BehaviourBase` | `overrideConfig:BaseEnemyConfig`, `behaviourConfigSuffix/configSavePath:string`, `restingRange/activeRange/roamSpeed/roamAngSpeed/roamFrequency:float`, `freezeWhileResting/homeIsPost:bool`, `roamRange:Vector2`, `roamRange3D:Vector3`, `roamWanders:bool`, `waypoints:Vector3[]`, `waypointObjects:GameObject[]`, `currWaypoint:int`, `roamArea:RoamArea`, `wpMinTime:float` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BehaviourBaseNav.cs:55-113] |
| `TriggerRefProxy` | `triggerType:TriggerType`, `npcType:NpcType`, `teamNumber:int`, `root:GameObject`, `targetHead/lfHandRb/rtHandRb:Rigidbody`, `chestTran/feetTran:Transform`, `legacyProxy:Transform` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/TriggerRefProxy.cs:34-52] |
| `RoamArea` | `roamScale:Vector2`, `roamScale3D:Vector3`, `uniformScale:float`, `roamScaleVis/roamScale3DVis:bool` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/RoamArea.cs:7-19] |
| `SpawnAISettings : SpawnDecorator` | `overrideConfig:BaseEnemyConfig`, `homeTransform:Transform`, `homeIsPost:bool`, `roamArea:RoamArea`, `overrideRoam:bool`, `roamXz/roamXyz/roamOffset/roamOffset3D`, `roamSpeed`, `wpWaitDuration`, `waypointMinTime`, `startWaypointIndex`, `spawnerOffset`, `roamMode:BehaviourBaseNav.RoamMode`, `waypointEvalMode`, `roamSpline:SplineContainer`, `objectPoints:GameObject[]`, `zone:Zone` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/SpawnAISettings.cs:13-58] |

Data assets:
- `NPCProfile` (`StressLevelZero / NPC_Profile`): `spawnable:Spawnable`, `baseConfig:BaseEnemyConfig` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/NPCProfile.cs:10-12].
- `BaseEnemyConfig` (`StressLevelZero/Base Enemy Config`): vision/health/aggro/roam settings incl. `defaultSavePath`, `puppetState:PuppetMaster.State`, `restingRange`, `activeRange`, `roamSpeed`, `roamRange`, `roamFrequency`, `investigateRange`, nested `SensorSettings{blockVisionRaycast:LayerMask, visionFov:float}` and `HealthSettings{maxHitPoints, maxAppendageHp, stunRecovery, maxStunSeconds, minHeadImpact, minSpineImpact, minLimbImpact}` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/BaseEnemyConfig.cs:6-92].
- `EncounterProfile` (`StressLevelZero / EncounterProfile`): `List<NPCProfile> npcProfileList` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/EncounterProfile.cs:9].

Spawning: `SpawnGroup` (`encounterProfile`, `maxAlive/maxDead/totalSpawn:uint`, `initialGroupDelay/spawnInterval/despawnInterval:float`, `spawners:CrateSpawner[]`, `spawnerToggles:List<SpawnerToggle>`, `hostileGroup:bool`) [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/SpawnGroup.cs:164-194] drives `CrateSpawner`s; `Encounter : ZoneLinkItem` (`spawnOrder`, `spawnGroups:SpawnGroup[]`, music/volume/loop/fade, `UltEvent OnComplete`) triggers them from a zone [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AI/Encounter.cs:91-119]. `CrateSpawner` is official SDK, with `spawnableCrateReference`, optional `crateQuery`/`useQuery`, `manualMode`, `onSpawnEvent` [sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:26-43].

Known conflicts / failure modes:
- Adding the zip's RootMotion `PuppetMasta/**` over an existing project re-GUIDs NPC components; PATCH-2's README says script refs on NPCs go missing and older puppetmaster/behaviour/NPC dummies must be deleted first [ex2: README.md:7] (restated in `05-extended-sdk.md`).
- Mixing `PuppetMasta.BehaviourPuppet` (zip) with `SLZ.Marrow.PuppetMasta.BehaviourPuppet` (package) is legal at compile time but wrong at runtime for an `AIBrain` NPC: the `AIBrain.puppetMaster` slot will reject the RootMotion component.
- Package `PuppetMasta` dummies are incomplete (25 of 47 game classes); if a shipped behaviour class has no dummy, it cannot be added in the editor at all — the NPC must ship without it or you must copy the missing class shape from the game assembly yourself.
- `BehaviourPuppet` in the RootMotion namespace was not found in the current `Assembly-CSharp.dll` class list `[UNVERIFIED]`; treat zip `PuppetMasta.*` as legacy-only.

This section owns the NPC field tables. For cloning a shipped donor's AI instead of authoring a behaviour from scratch, see [39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md); for replacing its model and audio, see [40-npc-model-and-audio-replacement.md](40-npc-model-and-audio-replacement.md).

## 7. Example teardown (evidence + staleness)

Parsed YAML, not eyeballed. Root = `MinimalRifle`, `MinimalMagazine`, `MinimalProjectile`, `Minimal Cartridge`, `Minimal Cartridge Case`, `SimpleCanItem`, `MinimalSword`, `SimpleHandgunExample`.

| Prefab | Components (root → leaf) | Key serialized values |
|---|---|---|
| `MinimalRifle.prefab` | root: `GunSFX, ImpactSFX, RigidbodySettings, Gun, SlideVirtualController, RifleVirtualController, InteractableHost`; `WeaponData:WeaponSlot`; grips (`TargetGrip`/`CylinderGrip`/`ForcePullGrip`); `Charging Slider` (`TargetGrip, SlideMover`); `Sockets/Ammo Socket` (`AmmoSocket`); `ImportantPoints/*` | `roundsPerMinute 700`, `muzzleVelocity 950`, `fireMode 1`, `isSlideLockedOnEmpty 1`, `defaultMagazine 35b43506…`, `defaultCartridge ae187b64…`, `platform CustomRifle` |
| `MinimalMagazine.prefab` | root: `ImpactSFX, Magazine, RigidbodySettings, InteractableHost`; `Plug:AmmoPlug`; `Main Grip: TargetGrip, InteractableIcon, ForcePullGrip` | `magazineState.magazineData 35b43506…`, `.cartridgeData fa84fc07…`, `rounds 30` (in data), `effectiveRadius 0.1`, `minSwingAngle 45` |
| `MinimalProjectile.prefab` | root: `Projectile` + unresolved script `282182d4…` (+ rigidbody/collider) | `startSpeed 800`, `Mass 0.015`, `ammoAttribute 1`, `MaxParticleSpawns 3` |
| `Minimal Cartridge.prefab` | root: `FirearmCartridge, ShellSFX`; children `bullet`, `case` | old GUIDs only |
| `Minimal Cartridge Case.prefab` | root: `FirearmCartridge, ShellSFX`; child `case` | old GUIDs only |
| `SimpleCanItem.prefab` | root: `Rigidbody, InteractableHost, ImpactSFX`; `Cylinder Grip: CylinderGrip, InteractableIcon` (layer 0!) | grip layer not 15 — fix on rebuild |
| `MinimalSword.prefab` | root (L10): `Rigidbody, RigidbodySettings, StabSlash, InteractableHost`; `WeaponData:WeaponSlot`; grips (`CylinderGrip+ForcePullGrip`, `BoxGrip`); `Hitboxes/blade` | `StabSlash` stab point: `maxDepth 0.8`, `aspectRatio 5.01`, `stabBreakForce 100000` |
| `SimpleHandgunExample.prefab` | root: `Rigidbody, GunSFX, ImpactSFX, RigidbodySettings, Gun, SlideVirtualController, InteractableHost, HandgunVirtualController` | pistol layout incl. `Sockets/Ammo Socket`, `PointOfInterest/*` |

Old → current component map (GUID is the old fork's; current is the package's):

| Old example component | Old namespace | Current type | Old GUID | Current GUID |
|---|---|---|---|---|
| `Gun` | `SLZ.Props.Weapons` | `SLZ.Marrow.Gun` | `432e94eb…` | `870aefdd…` |
| `Magazine` | `SLZ.Props.Weapons` | `SLZ.Marrow.Magazine` | `f7e47323…` | `db749235…` |
| `WeaponSlot` | `SLZ.Props.Weapons` | `SLZ.Marrow.WeaponSlot` | `46d7b71d…` | `4e7ec9f6…` |
| `SlideVirtualController` | `SLZ.Interaction` | `SLZ.Marrow.SlideVirtualController` | `92f267cc…` | `52bea698…` |
| `RifleVirtualController` | `SLZ.Interaction` | `SLZ.Marrow.RifleVirtualController` | `9ef202f2…` | `df9d6cb4…` |
| `HandgunVirtualController` | `SLZ.Interaction` | `SLZ.Marrow.HandgunVirtualController` | — | `ead55eab…` |
| `InteractableHost` | `SLZ.Interaction` | `SLZ.Marrow.InteractableHost` | `85b1d6dd…` | `2d98d8b7…` |
| `CylinderGrip` | `SLZ.Interaction` | `SLZ.Marrow.CylinderGrip` | `e6fdea84…` | `bc3e13ca…` |
| `TargetGrip` | `SLZ.Interaction` | `SLZ.Marrow.TargetGrip` | `b85e60f0…` | `57cedaf5…` |
| `ForcePullGrip` | `SLZ.Interaction` | `SLZ.Marrow.ForcePullGrip` | `1db89134…` | `420f1e06…` |
| `AmmoSocket` | `SLZ.Interaction` | `SLZ.Marrow.AmmoSocket` | `8ee5266d…` | `cc0ad4a3…` |
| `AmmoPlug` | `SLZ.Interaction` | `SLZ.Marrow.AmmoPlug` | `19ee290b…` | `073e9d2f…` |
| `SlideMover` | `SLZ.Interaction` | `SLZ.Marrow.SlideMover` | `d26448d5…` | `f75660c8…` |
| `GunSFX` | `SLZ.SFX` | `SLZ.Marrow.GunSFX` | `a1280f01…` | `e3dcb0cc…` |
| `ImpactSFX` | `SLZ.SFX` | `SLZ.Marrow.ImpactSFX` | `061c8733…` | `101293d4…` |
| `ShellSFX` | `SLZ.SFX` | `SLZ.Marrow.ShellSFX` | `6f271506…` | `76446591…` |
| `FirearmCartridge` | `SLZ.Combat` | `SLZ.Marrow.FirearmCartridge` | `d58893f2…` | `9f2a94f4…` |
| `Projectile` | `SLZ.Combat` | `SLZ.Marrow.Projectile` | `4190e3c6…` | `c59f433c…` |
| `StabSlash` | `SLZ.Combat` | `SLZ.Marrow.StabSlash` | `44e09e33…` | `816d0480…` |
| `RigidbodySettings` | global (`Assembly-CSharp`) | `SLZ.Marrow.Interaction.RigidbodySettings` | `d95556da…` | `ed9c69cc…` |
| `InteractableIcon` | `SLZ.Interaction` (`Assembly-CSharp`) | unchanged | `74b21b17…` | `cb55c3b5…` (MAINTAINED) |
| `DisableDelay` (projectile) | `SLZ.Bonelab` | none (stale) / nearest `SLZ.Marrow.Pool.DespawnDelay` | `282182d4…` | `10371160…` |

Dead serialized keys in old prefabs that 1.2.1 ignores: `Gun.parent`, `Gun.chamberedCartridgeSpentGameObject`, `Magazine.parent`, `Projectile.onCreate/onDestroy/projectileMeshGameObject`. Example data assets additionally carry pre-1.2 script GUIDs (`e5542b3b`/`7455af27`/`9c9e8f88`) that no project can resolve.

## 8. Debugging table

| Symptom | Most likely cause | Fix |
|---|---|---|
| Gun never fires | `Gun.host` null or not the root `InteractableHost`; `triggerGrip` not on layer 15; no `Rigidbody` | assign root host + trigger grip, add Rigidbody, check layers |
| Gun fires but no damage | `defaultCartridge`/`defaultMagazine` empty, or cartridge's `projectile` empty | fill the data chain (§3) |
| Magazine will not insert | `AmmoSocket.platform` ≠ `MagazineData.platform`; plug not on layer 19; `AmmoPlug.magazine` unset | match strings, move plug to 19, assign `magazine` |
| Magazine falls through the gun | socket collider missing / `Socket.host` unset; `AmmoSocket.endDistance` too large | add collider, set `host`, lower `endDistance` |
| Mag ejects immediately / cannot be pulled out | `despawnOnInsert` on, or `ammoPouchOffset` zero with no `AmmoInventory` reserve | disable `despawnOnInsert`, set pouch offset, grant ammo in game |
| No ammo / infinite reload loop | `internalMagazine` set **and** `defaultMagazine` set | clear `internalMagazine` unless tube-fed; a `rounds: 999999` marker is only for infinite-ammo guns (`[UNVERIFIED]`) |
| Slide/charging animation frozen | controller has no `Neutral`/`SlidePull`/`SlideLocked` states or `FireSpeed` param; `trackTransform` inside the `SlideMover` object | copy the names from §4, move `trackTransform` out |
| Wrong scale / rotated in hand | grip `targetTransform` local rotation, or prefab authored at 100× mesh scale | keep 1 unit = 1 m; align grip target `+Z` forward; scale the mesh child, never the root |
| Hand pose missing / hand clips | `Grip.handPose` null, or pose asset from a different fork | assign a `maint:Data/HandPose/*.asset` pose; check validator rows |
| Components show *Missing (Mono Script)* after import | stale example GUID (old namespace) | delete component, re-add `SLZ.Marrow.*` equivalent; rebuild prefab rather than import |
| Projectile spawns then freezes/despawns instantly | old `DisableDelay` script missing → component lost; `MaxParticleSpawns`/collider not set | add `DespawnDelay`, `Rigidbody`, collider; set `startSpeed`/`Mass` |
| Projectile does nothing on hit | `Projectile` has no `onCollision` handler and `ImpactSFX` absent; `ammoAttribute` zero | wire `onCollision`, add `ImpactSFX`, set `AttackType` |
| Crate spawns but prefab invisible | `SpawnableCrate._mainAsset` points at a prefab whose renderers are inactive/`PreviewMesh` only; `colliderBounds` degenerate | set `mainAsset` to the prefab, enable renderers, regenerate bounds |
| NPC T-poses and never moves | `AIBrain.puppetMaster` empty/wrong family; `Animator` without controller; `BehaviourBaseNav` missing | use `SLZ.Marrow.PuppetMasta.PuppetMaster` + `BehaviourBaseNav`, assign Animator |
| PuppetMaster explodes on spawn | ragdoll joints not configured (`muscles` empty), colliders on layer 12 `EnemyColliders` missing, `BehaviourPuppet` pins unset | run PuppetMaster's muscle setup, check `groundLayers`/`collisionLayers`, add `CharacterJoint`s |
| NPC spawns but AI dead | no `TriggerRefProxy`, no `SpawnAISettings` on the `CrateSpawner`, `BaseEnemyConfig` missing | add proxy + settings + config |
| Custom tags/layers wiped after zip import | `SDK Extras/Editor/ExtendedSDKSetup.cs` (original/PATCH-2 only) rewrites `TagManager.asset` on reload | delete that script or add the `NoFootBall` tag before importing |

## Verification notes

- Read every field from the package dummies: `Gun.cs` (833 lines; fields at 424-512, state at 581-590), `GunSFX.cs`, `GunManager.cs`, `Magazine.cs` (13-88), `MagazineState.cs`, `AmmoSocket.cs`, `AmmoPlug.cs`, `AlignPlug.cs`, `Socket.cs`/`Plug.cs`, `Grip.cs` (13-190), `TargetGrip.cs`, `CylinderGrip.cs`, `BarrelGrip.cs`, `BoxGrip.cs`, `ForcePullGrip.cs`, `InteractableHost.cs`, `WeaponSlot.cs`, `SpawnEvents.cs`, `FirearmCartridge.cs`, `Projectile.cs`, `ShellSFX.cs`, `ImpactSFX.cs`, `StabSlash.cs`, the four `Data/*Data.cs`, `AmmoGroup.cs`, `AmmoInventory.cs`, `Spawnable.cs`, `SpawnPolicyData.cs`, `HandPose.cs`, and `AI/*`/`PuppetMasta/*`.
- Cross-checked `Gun` against the game by decompiling `Il2CppSLZ.Marrow.Gun` (`ilspycmd -t`) and extracting all `NativeFieldInfoPtr_*` names: 109 tokens, matching the dummy apart from the old-fork-only `chamberedCartridgeSpentGameObject`, confirming the dummy is current.
- Confirmed the live type set by `ilspycmd -l c Il2CppSLZ.Marrow.dll`: `Gun`, `Magazine`, `MagazineState`, `FirearmCartridge`, `Projectile`, `ProjectileEmitter`, `ImpactSFX`, `ShellSFX`, `AmmoGroup`, `AmmoInventory`, `GunManager`, `WeaponSlot`, `SlideMover`, `Data.{CartridgeData,MagazineData,ProjectileData,SpawnPolicyData,VFXSpawnPolicyData}`, `Pool.DespawnDelay`, `Interaction.RigidbodySettings`. No `GunCartridgePolicyData`/`GunMagazinePolicyData` type exists.
- Parsed prefab hierarchies from YAML (GameObject/Transform/m_Children/m_Component/m_Script) for `MinimalRifle`, `MinimalMagazine`, `MinimalProjectile`, `Minimal Cartridge`, `Minimal Cartridge Case`, `MinimalSword`, `SimpleCanItem`, `SimpleHandgunExample`; resolved `Gun` reference fileIDs to node names (shellSpawn=`Case_5.56_Chamb`, shellOrientation=`EjectPoint`, firePoint=`FirePoint`, nextCart=`Case_5.56_Next`, chamberedCase=`Chamb_Case`, chamberedCart=`Chamb_Cart`, triggerGrip=`Handle Grip`'s TargetGrip).
- Built a GUID map over every `.cs.meta`/`.asset.meta` in all Extended repos plus official 1.2.1, and mapped all 14 distinct `m_Script` GUIDs in `MinimalRifle.prefab` (all to old forks, none to the package); `MinimalSword`/`SimpleCanItem`/`SimpleHandgunExample` behave the same. The projectile prefab carries `282182d4…`, which resolves nowhere. Confirmed the three example data-asset script GUIDs (`e5542b3b…`, `7455af27…`, `9c9e8f88…`) resolve nowhere, while the asset-to-asset GUIDs (`35b43506…` = `MinimalMagazineData.asset`, `ae187b64…` = `MinimalCartridgeData.asset`, `c749e8cf…` = `MinimalProjectileData.asset`) are valid.
- Animator contract read from `ex: SDK Extras/AnimationsBlanks/Gun.controller` (2 float params, 7 states, no transitions). `Gun` hash-field names taken from the dummy.
- Packaging rules verified against `sdk: Crate.cs:85-88`, `Barcode.cs:44,74-92`, `MarrowSDK.cs:280-288`, `SpawnableCrate`/`GameObjectCrate` field names, and real pallet JSON (`Alrauna.AlraPack`, `notnotnotswipez.GunFord`, `HunterMvPz.HuntersWeaponPack`) for barcode shapes, tags, `mainAsset` GUIDs and magazine `redacted` usage.
- Validation rules quoted from the original fork's `SDK Extras/Editor/{Gun,Magazine,Shared,Sword}Validation.cs` (menu items, checks, and the "root shouldn't have Rigidbody" best-practice rule that the shipped examples themselves violate).
- NOT verified: any runtime behaviour (no BONELAB session); the exact `Animator` string names; whether the current game still runs the `[Obsolete]` `AmmoSocket` path or has moved fully to `Plug`/`Socket`; whether a ZIP-only RootMotion `PuppetMasta` behaviour is still loadable.

## Open questions

- `Gun.chamberedCartridgeSpentGameObject` was removed from the game type; how are spent chambered cartridges shown now — via `FirearmCartridge` art swap or `MagazineState`? No dummy code path is available.
- The dummy `Gun` exposes public `chargingHandleHelperRenderer`/`magazineHelperRenderer`, while the game field list has private `_chargingHandleHelperRenderer` plus `chargingHelperHighRes/LowRes`; which one the game serialises from a prefab is unresolved.
- `AmmoSocket` is marked `[Obsolete]` yet is the only socket type the 1.2.1 `Gun` references — whether new content should still author `AmmoSocket` (and what replaces it) is not documented anywhere found.
- No shipped NPC prefab exists in any Extended repo to confirm the real `AIBrain`/`PuppetMaster` node layout or which behaviours BONELAB's NPCs actually carry; the NPC hierarchy in §6 is inferred from field types.
