---
title: Weapon attachments, sockets, magazines and ammo
applies_to: Extended 1.2.1 (package + MAINTAINED zip) / Marrow SDK 1.2.0-1.2.1 / BONELAB 1.744.58126
confidence: high on field/type names, medium on runtime sequencing, high on installed-pack observations
last_verified: 2026-12-11
---

# Weapon attachments, sockets, magazines and ammo

Deep dive beyond `05b-extended-weapon-authoring.md` (gun prefab basics). Everything here is about
what hangs off a gun, what a magazine is, and how rounds get from a crate into a chamber.

**Citation roots**

| Prefix | Root |
|---|---|
| `ext:` | `C:\Users\<USER>\marrow-research\extended\MarrowSDKExt` (package `com.stresslevelzero.marrow.sdk.extended` 1.2.1) |
| `maint:` | `C:\Users\<USER>\marrow-research\extended\Marrow-ExtendedSDK-MAINTAINED` (zip dropped into `Assets/`) |
| `sdk:` | `C:\Users\<USER>\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk` |
| `game:` | `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies` (decompiled with `ilspycmd`) |
| `local:` | installed content under `C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods` (UnityPy 1.25.4 parses) |

`ext:` files are **dummies**: correct type shape, empty bodies. `game:` method bodies are IL2CPP
thunks; only names/fields are evidence. Do not read dummy bodies as behaviour.

## TL;DR

- **There is no generic "Attachment" type in Marrow.** `Gun` has no attachment/stat fields; no
  `Attachment`, `Scope`, `Laser`, `Muzzle` or `Stock` type exists in `SLZ.Marrow.dll`. Attachments are
  cosmetic children, baked variants, or plug/socket assemblies.
- **Three socket systems, never interchangeable:** legacy `Socket`+`Plug`+`AlignPlug`; magazine-specific
  `AmmoSocket`+`AmmoPlug` (`[Obsolete]` but still the type `Gun.ammoSocket` expects); modern
  `Redacted.Socket`+`Plug` (tag query, `Zone`/`Tracker`).
- **`WeaponSlot` is a holster, not a rail** (sidearm/primary/secondary/head flags only).
- **Real detachable weapon attachments are rare.** Of 83 installed pallets, one crate is a muzzle-FX
  suppressor; none are detachable scopes/lasers/stocks. Packs bake parts into the gun and switch them
  with UltEvents.
- **Optic and laser behaviour is vanilla, not SDK**: `SLZ.VFX.ScopeManager` (camera → RT → lens) and
  `SLZ.Bonelab.SLZ_LaserPointer` (+ `ToggleObject`, `SimpleGripEvents`). Real Rexmeck AKM: 8 sight slots
  (4 scoped), RT 256, frameskip 1. Real Alrauna MCX: 100 m green laser.
- **Ammo chain**: `ProjectileData` → `CartridgeData` → `MagazineData` → `Gun`, each prefab with its own
  `SpawnableCrate`. Caliber is not typed: `MagazineData.platform` must equal `AmmoSocket.platform`.
- **`AmmoInventory` counts rounds; `InventoryAmmoReceiver` holds physical magazines.** `Gun.ammoSocket`
  may be null in shipped content — keep at least the socket→gun reference.
- **Layers**: grip 15, socket 18, plug 19; Redacted sockets are `Zone`s on 29 (`EntityTrigger`) and
  plugs are `Tracker`s needing `MarrowBody`/`MarrowEntity`.

## 1. What exists: capability matrix

| Capability | Vanilla component | Assembly | Authorable in official SDK? | Authorable in Extended? |
|---|---|---|---|---|
| Mount an optic, render through it | `SLZ.VFX.ScopeManager` | `Assembly-CSharp.dll` | No (no type) | Yes, MAINTAINED zip dummy |
| Laser pointer beam | `SLZ.Bonelab.SLZ_LaserPointer` | `Assembly-CSharp.dll` | No | Yes, MAINTAINED zip dummy |
| Toggle a child object on/off | `SLZ.Bonelab.ToggleObject` (`ObjectToToggle`, `Toggle()`) | `Assembly-CSharp.dll` | No | Yes |
| Grip-button events | `SLZ.Bonelab.SimpleGripEvents` | `Assembly-CSharp.dll` | No | Yes |
| Flip-up iron sight | `SLZ.Interaction.SightFlipGrip : TargetGrip` | `Assembly-CSharp.dll` | No | Yes |
| Muzzle-brake data | `SLZ.Combat.MuzzleBreakObject` + `MuzzleBreakVariables` | `Assembly-CSharp.dll` | No | Yes |
| Magazine well | `SLZ.Marrow.AmmoSocket` | `SLZ.Marrow.dll` | No (Extended only) | Yes |
| Magazine plug | `SLZ.Marrow.AmmoPlug` | `SLZ.Marrow.dll` | No | Yes |
| Generic rail-style plug/socket | `SLZ.Marrow.Redacted.Socket`/`Plug` | `SLZ.Marrow.dll` | No | Yes (dummy in package) |

Marrow types end at `AmmoSocket`/`AmmoPlug`/`AlignPlug`/`Magazine`/`WeaponSlot`; optic, laser, sight
and muzzle types live only in `Assembly-CSharp.dll` `[game: Il2CppSLZ.Marrow.dll]`
`[game: Assembly-CSharp.dll]`.

`Gun`'s only accessory-adjacent serialized fields are `muzzleFlareSpawnable`, `weaponSlot`,
`ammoSocket`, `internalMagazine`, `defaultMagazine`, `defaultCartridge`, `otherGrips`, `triggerGrip`
and the charging/magazine helper renderers `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:428-512]`.
The game adds runtime fields `chamberedCartridge` and `_ammoInventory` `[game: Il2CppSLZ.Marrow.Gun]`.
No field accepts a scope, laser, stock, suppressor, muzzle brake or generic attachment.

## 2. Attachment model

### 2.1 The four legitimate ways to attach something

| Pattern | Runtime object | Physics | Tool | When to use |
|---|---|---|---|---|
| **Baked child** | plain GameObject mesh | none | Unity hierarchy | iron sights, rails, moulded grips |
| **Grab-toggle child** | mesh + `Grip` + `SimpleGripEvents` + `ToggleObject`/UltEvent | grip only | Extended zip | suppressor, flip sight, laser switch |
| **Legacy plug/socket** | `Plug`/`AlignPlug` + gun `Socket` | joint + trigger colliders | Extended dummies | magazines, chunky accessories |
| **Redacted plug/socket** | `Plug : Tracker` + gun `Socket : Zone` | joint + bind | package dummies | tag-matched rails, power parts; needs code for behaviour |

There is no "attach mesh at runtime" API. A content-only attachment either ships already in the
prefab, or it is a separate spawnable that a hand/socket moves into place.

### 2.2 Legacy plug/socket contract (magazines and physical accessories)

`Socket : MarrowBehaviour` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Socket.cs:9]`:

| Field | Type | Role |
|---|---|---|
| `proxyGrip` | `Grip` | grip exposed while a plug hovers/locks |
| `endDistance` | float | insertion depth before lock |
| `influenceRadius` | float | hover detection radius |
| `endTransform` | `Transform` | alternate insertion endpoint (null = socket transform) |
| `host` | `InteractableHost` | host whose colliders belong to the socket |
| `cutoffDirection` | `Transform` | direction past which the plug is rejected |
| `LockedPlug` / `IsLocked` | read-only | current lock state; `onPlugLockDelegate`/`onPlugUnlockDelegate` are code hooks |

Its trigger callbacks are real: `OnTriggerEnter/Exit/Stay(Collider)` `[game: Il2CppSLZ.Marrow.Socket]`.
That means the socket GameObject needs a **trigger collider** (real gun: `SphereCollider` on
`InsertTarget`) and the plug needs a collider on layer 19.

`Plug : MarrowBehaviour` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Plug.cs:5]` has only `host : InteractableHost` and
`effectiveRadius : float`, plus hover callbacks. `AlignPlug : Plug` adds the physical insertion state
machine: `proxyGrip : Grip`, `minSwingAngle : float` (30-90), `ConfigurableJoint _joint`,
`ForceInSocket(Socket)`, `ClearFromSocket()`, `EjectPlug()`, `OnPlugInsertComplete()`
`[ext: Scripts/SLZ.Marrow/SLZ/Marrow/AlignPlug.cs:7-33, 73-107]`. `AmmoPlug : AlignPlug` adds `magazine : Magazine`
`[ext: Scripts/SLZ.Marrow/SLZ/Marrow/AmmoPlug.cs:3-7]`.

Real magazine hierarchy (Rexmeck `mag_ak.bundle`, parsed):

```
mag_AK_lt                     Rigidbody, ImpactSFX, Magazine, InteractableHost, MarrowEntity, MarrowBody, Poolee
  Plug (L19)                  SphereCollider, AmmoPlug  {host, effectiveRadius, proxyGrip, minSwingAngle}
  FirstCartridge / SecondCartridge     (empty transforms, layer 0)
  Grips/... (L15)             grip + InteractableIcon
```

`Magazine.magazinePlug` points at that `AmmoPlug`; the plug carries `magazine` back to the root
`[local: Mods/Rexmeck.WeaponPackLT/weaponpacklt_spawnables_assets_spawnable/mag_ak.bundle]`.

### 2.3 `AmmoSocket` / `AmmoPlug` — the magazine specialization

`AmmoSocket : Socket` is marked `[Obsolete("Deprecated. Use the new plug and socket system instead.")]`
in 1.2.1 `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/AmmoSocket.cs:8]`, but it is still the declared type of `Gun.ammoSocket`
`[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:460]`. Do not replace it with plain `Socket`.

| Field | Type | Meaning |
|---|---|---|
| `platform` | string | compatibility key; must equal `MagazineData.platform` |
| `primaryGrip` | `Grip` | grip on the gun that stays usable while the mag is inserted |
| `gun` | `Gun` | owning gun |
| `despawnOnInsert` | bool | despawn the magazine instead of keeping it physical |
| `onUpdateProxyGripState` | `Action<Gun>` | runtime notification |
| inherited | | `proxyGrip`, `endDistance`, `influenceRadius`, `endTransform`, `host`, `cutoffDirection` |

Methods: `EjectMagazine()`, `ForceLoadAsync(MagazineData)`, `HasMagazine`, `GetHost()`,
`UpdateProxyGripState(Hand)`, `UpdateMagGripPriority(int ammoCount)`, plus
`OnPlugLocked(Plug)`/`OnPlugUnlocked()` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/AmmoSocket.cs:56-75, 31]`.

**Real wiring (AKM):** `InsertTarget` (layer 18, `SphereCollider`, `AmmoSocket`) has
`platform = "AKM"`, `gun -> root Gun`, `primaryGrip = null`, `despawnOnInsert = 0`;
`Gun.ammoSocket = null`. So the socket→gun reference is the one that matters in shipped content,
and `Gun.ammoSocket` is optional in practice `[local: Mods/Rexmeck.WeaponPackLT/weaponpacklt_spawnables_assets_spawnable/akm.bundle]`.

### 2.4 Redacted plug/socket — the modern, tag-matched system

`SLZ.Marrow.Redacted.Plug : Tracker` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Redacted/Plug.cs:10]`:
`TagList _interfaceTags`, `InteractableHost _host`, `List<Socket> _sockets`,
`Socket _attachedSocket`, `MarrowJoint _joint`, static `_minAttachDistSqr`/`_maxAttachDistSqr`;
`IsAttached`, `IsBound`, `Attach(Socket)`, `Detach()`, `MakeJoint(MarrowBody)`, `IsAttached`.

`SLZ.Marrow.Redacted.Socket : Zone, IZoneTrackerListenable`
`[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Redacted/Socket.cs:12]`:
`MarrowQuery _interfaceTags`, `bool _isAutobindOnAttached`, four `AudioClip[]` arrays
(`_attachedClips`, `_detachedClips`, `_boundClips`, `_unboundClips`), four
`UltEvent<Plug>` callbacks (`onPlugAttached`, `onPlugDetached`, `onPlugBound`, `onPlugUnbound`),
`MarrowBody _body`, `Collider[] _collidersToIgnore`, `Bind()`, `Unbind()`, `Detach()`.

Compatibility is **tag matching**, not platform strings:
- Socket query is a `MarrowQuery` whose tooltip says "Matches if contains ALL listed tags"; it has
  per-tag `Invert`, a crate list, and an `And`/`Or` operator
  `[sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowQuery.cs:16-35]`.
- Plug tags are a `TagList` of `BoneTagReference` `[sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/TagList.cs:13]`.
- `BoneTag : DataCard` `[sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/BoneTag.cs:7]`, created through the DataCard creator
  (`DataCardCreatorEditor.ShowWindowBoneTag`) `[sdk: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/DataCardCreatorEditor.cs:34-39]`.

`Plug` is a `Tracker`, not a `MarrowBehaviour`. `Tracker` caches `_entity : MarrowEntity`,
`_body : MarrowBody`, `_collider : Collider` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/Tracker.cs:11-43]`. A
`MarrowBody` with no `Tracker` auto-creates one (`GenerateNewTracker()`, a child named
`Tracker[GameObject]`) `[ext: Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:385-392, 484-487]`. `Socket` is a `Zone`,
and `Zone.Reset()` puts the object on layer `EntityTrigger` = 29
`[sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/Zone.cs:12-16] [sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowLayers.cs:21]`.

Use this system when you need **capability-based compatibility** (e.g. any item tagged
`Rail.Muzzle.5.56` fits) and attach/detach UltEvents. No vanilla weapon uses it, so test it yourself.

### 2.5 `WeaponSlot` is a holster, not a rail

`WeaponSlot` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/WeaponSlot.cs:12-27]`:
`slotType : SlotType`, `interactableHost`, `grip`, `onSlotInsert : UnityEvent`,
`onSlotRemove : UnityEvent`, plus `onMakeStaticAction`/`onMakeDynamicAction`.

`SlotType` is `[Flags]`: `SIDEARM = 1`, `PRIMARY = 2`, `SECONDARY = 4`, `HEAD = 8`
`[ext: Scripts/SLZ.Marrow/SLZ/Marrow/SlotType.cs:5-12]`. The rig side is `InventorySlotReceiver`
`[ext: Scripts/SLZ.Marrow/SLZ/Marrow/InventorySlotReceiver.cs:122-143]`: `priority`, `slotType`, `primaryAxis`, `isFlipped`,
`useOffset`, `OnSlotActivate/OnSlotDeactivate`, `ClaimedHosts`, `InsertInSlot(InteractableHost)`,
`DropWeapon()`, `SpawnInSlotAsync(Barcode)`. A gun with a bigger scope still uses the same holster
transform; there is no holster-fit check on attachment bounds `[INFERENCE]`.

In a shipped AKM the `WeaponSlot` sits on a `WeaponData` child with `slotType = 2` (PRIMARY) and
**null** `interactableHost`/`grip` `[local: Mods/Rexmeck.WeaponPackLT/weaponpacklt_spawnables_assets_spawnable/akm.bundle]`. Null host/grip still works, so treat
those refs as optional-but-recommended.

## 3. Authoring attachments

### 3.1 Cosmetic rail item (simplest, always works)

1. Model the accessory as a child of the gun under a named socket node (e.g.
   `Accessories/RailTop`, `Muzzle`, `Stock`). Keep the gun root at scale 1.
2. Remove/disable colliders if it must not catch physics or raycasts; use layer 0.
3. If it should be grabbable/removable, add a `Grip` on layer 15 with a collider, a `HandPose`, and an
   `InteractableIcon` (see `05b` §1.2 for grip fields).
4. If it should switch state, add `SimpleGripEvents` + `ToggleObject` or an `UltEventHolder`.

This is what nearly all installed packs do: the part is part of the gun mesh or a child mesh under
`Animator`, never a separate spawnable.

### 3.2 Grab-interactive attachment

`SimpleGripEvents` exposes `OnIndexDown`, `OnMenuTapDown`, `OnAttach`, `OnDetach`,
`Grips : Grip[]`, `doNotRetriggerOnMultiGirp` `[maint: Scripts/Assembly-CSharp/SLZ/Bonelab/SimpleGripEvents.cs:7-20]`.
`ToggleObject` flips `ObjectToToggle.activeSelf` from `Toggle()`
`[maint: Scripts/Assembly-CSharp/SLZ/Bonelab/ToggleObject.cs:5-13]` (there is an identical `SLZ.Utilities.ToggleObject`
variant `[maint: Scripts/Assembly-CSharp/SLZ/Utilities/ToggleObject.cs:5-13]`).

Pattern for a removable suppressor/flashlight:

```
Attachment (child of Muzzle/FirePoint)
  Grip (L15)            TargetGrip/BarrelGrip + collider + handPose + InteractableIcon
  SimpleGripEvents      Grips = [that grip]; OnDetach -> UltEvent
  ToggleObject          ObjectToToggle = attachment mesh or a "mounted" wrapper
  AudioSource / UltEventHolder   swap fire loops, VFX, muzzle flash
```

Rexmeck's AKM does exactly this at `Animator/FirePoint/762x39_Suppressor`: layer-0 LOD child with
`gripevent` (`SimpleGripEvents`), `suppressorstate/on|off` UltEvents, `ToggleSync` (`fusion_bool`),
a layer-15 `BarrelGrip (1)` inside its `state`, and a duplicate suppressed `GunAudioSystem2`. It is
**not** socketed; it is a child state machine
`[local: Mods/Rexmeck.WeaponPackLT/weaponpacklt_spawnables_assets_spawnable/akm.bundle]`.

`SightFlipGrip : TargetGrip` is the flip-sight variant: `sight`, `openSight`, `closedSight`, and
`OnHandHoverUpdate(Hand)` starts `CoFlipSight(Transform)`
`[maint: Scripts/Assembly-CSharp/SLZ/Interaction/SightFlipGrip.cs:11, 86-101]`. No installed pack uses
it `[UNVERIFIED runtime]`.

### 3.3 Functional optic: `ScopeManager`

`ScopeManager` fields `[maint: Scripts/Assembly-CSharp/SLZ/VFX/ScopeManager.cs:5-29]`:

| Field | Type | Notes |
|---|---|---|
| `ScopeCamera` | `Camera` | private serialized; renders the view |
| `ScopeRenderer` | `Renderer` | lens mesh sampling the RenderTexture |
| `frameskip` | int `[Range(0,10)]` | render every N frames |
| `RenderTextureRes` | int `[Range(0,1028)]` | RT resolution |
| `camRT`, `ScopeMat`, `DeltaID`, `framecounter`, `rotationHistory` | runtime | private render state |

`Start/LateUpdate/RenderScope/OnDisable` are the implementation
`[game: Il2CppSLZ.VFX.ScopeManager]`. Real AKM values: 4 `ScopeManager`s, `frameskip = 1`,
`RenderTextureRes = 256`, `ScopeCamera` FOV 24.8 / 5.5 / 3.344, all cameras targeting one shared
RenderTexture, with `SightView` lens meshes
`[local: Mods/Rexmeck.WeaponPackLT/weaponpacklt_spawnables_assets_spawnable/akm.bundle]`.

Recipe: lens mesh with an unlit RenderTexture material → child `Camera` at the ocular end (culling
mask excludes gun/player, real value `57524087`, `targetTexture` = RT asset) → `ScopeManager` with
`ScopeCamera`/`ScopeRenderer` assigned, `frameskip >= 1`, `RenderTextureRes` 256 PC / 128 Quest.
Keep the camera out of animator states that disable it. There is no ADS input: the player physically
puts the lens in front of the HMD camera; `CameraSettings` only holds `cam`/`cameraData`
`[game: Il2CppSLZ.Marrow.CameraSettings]`.

### 3.4 Functional laser / light

`SLZ_LaserPointer : MarrowBehaviour` `[maint: Scripts/Assembly-CSharp/SLZ/Bonelab/SLZ_LaserPointer.cs:6-60]`:

| Field | Type | Notes |
|---|---|---|
| `laserLine`, `glowingPoint` | `Transform` | beam axis / hit glow (real `lasercylinder`, `glowtrail`) |
| `renderers`, `LaserPointerMeshs` | `Renderer[]` | beam renderers |
| `trail` | `TrailRenderer` | optional |
| `MotionBlurMesh`, `FrameSkip` | bool / int `[Range(0,6)]` | stretch + throttle |
| `RaycastDistance`, `Masks` | float / `LayerMask` | real 100 / `33854785` |
| `LaserColor` | HDR `Color` | real green `(0,1,0.13)` |

It raycasts and rebuilds a beam mesh in `Update` (names `InitializeMesh`, `MeshUpdate`)
`[game: Il2CppSLZ.Bonelab.SLZ_LaserPointer]`. Toggle it with `ToggleObject`; trigger the toggle from
`SimpleGripEvents.OnIndexDown/OnMenuTapDown`.

Real Alrauna SIG MCX-SPEAR: `laser light combo component` + `laser-light` + `lasertoggleobject`
children, `ToggleObject.ObjectToToggle` pointing at itself/light, `logog` holding
`SLZ_LaserPointer` with `laserLine = lasercylinder`, `glowingPoint = glowtrail`,
`RaycastDistance = 100`, `MotionBlurMesh = 1`
`[local: Mods/Alrauna.AlraPack/alrapack_spawnables_assets_spawnable/sigsauermcxspear6.8x51mm.bundle]`.

### 3.5 True detachable rail attachment (two viable designs)

**A. Legacy `Socket` + `AlignPlug`.** Copy the magazine pattern: `Socket` on the rail (layer 18,
trigger collider, `host`, `proxyGrip`, `endDistance`, `influenceRadius`) and `AlignPlug` on the
accessory (layer 19, collider, `host`, `proxyGrip`, `minSwingAngle`) plus a `Grip`. The plug swings
into the socket and locks with a `ConfigurableJoint`; `proxyGrip` is required for hand insertion.

**B. Redacted `Socket` + `Plug`.** `Socket` on the rail (layer 29, plus `MarrowBody`/`MarrowEntity`)
with a tag query (a `RailTop` BoneTag you create); accessory `Plug` + `MarrowBody` + collider with `RailTop`/`Scope`
tags. Set `_isAutobindOnAttached` for hands-free snap; listen to `onPlugAttached/Detached` to enable
the camera, laser or audio. This is the only tag-based compatibility path.

Either way the accessory needs its own crate unless it is already a child; there is no
"attach this GameObject" call on `Gun`.

### 3.6 Multi-sight selector (real pattern)

Rexmeck's AKM has eight sight slots under `Animator/Dovetail/PicatinnySights/{0..7}`. Each
`SightVariable`/`SightVariableV2` contains `ScopeManager`, `SightView` lens, `ScopeCamera`, `RearLens`,
`Logics/{Elevation,Windage,Zoom}` (each with `float/min_float/max_float/increment/decrement/
fusion_float` children) and `life`; `Logics/Zoom/update_scope` is an `UltEventHolder`; `SelectorSync`
switches the active sight
`[local: Mods/Rexmeck.WeaponPackLT/weaponpacklt_spawnables_assets_spawnable/akm.bundle]`.

Content-only "attachment system": pre-mounted variants selected by UltEvents with zero spawning. It
costs one `ScopeManager` + camera per sight, so disable inactive ones.

### 3.7 Muzzle devices, suppressors, stocks, grips

- **Muzzle brake data has no consumer in `Gun`**: `MuzzleBreakObject { MuzzleBreakVariables }` with
  `muzzleBreakType`, `RecoilCompensation`, `MuzzleRiseCompensation`
  `[maint: Scripts/Assembly-CSharp/SLZ/Combat/MuzzleBreakObject.cs:5-9]`
  `[maint: Scripts/Assembly-CSharp/SLZ/Combat/MuzzleBreakVariables.cs:7-19]`; enum `Standard,
  Suppressed, HexaStar, Tanker` `[maint: Scripts/Assembly-CSharp/SLZ/Combat/MuzzleBreakType.cs:3-9]`.
  No `Gun` field references it; only a code mod could apply it `[UNVERIFIED current use]`.
- **Suppression** in vanilla is `Gun.isSilenced`, which switches the gun to its slow/suppressed audio
  path (`GunSFX` carries both `fire` and `fireSlow`) `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:429]`
  `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/GunSFX.cs:6-26]` `[INFERENCE]`. Shipped AKM keeps
  `isSilenced = 0` even with its suppressor child and swaps audio via its own `GunAudioSystem2`
  `[local: Mods/Rexmeck.WeaponPackLT/weaponpacklt_spawnables_assets_spawnable/akm.bundle]`.
- **Muzzle flash** is only `Gun.muzzleFlareSpawnable`; the AKM leaves it null and uses its own FX
  (`[05b §4]`).
- **Stocks/grips have no stat fields**: they are a `Grip` + mesh; handling changes only through the
  extra hand and virtual-controller solve. Weight comes from Rigidbody mass.
- **Hand poses**: every `Grip` needs `handPose`; `TargetGrip` also supports
  `handPoseOnFlippedPrimaryAxis` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/TargetGrip.cs:6-29]`.

## 4. Ammo model

### 4.1 The chain

```
ProjectileData (asset) ──spawnable──► Projectile prefab crate
        ▲
CartridgeData (asset) ──projectile──┘
   ├─cartridgeSpawnable──► FirearmCartridge prefab crate
   └─cartridgeCaseSpawnable──► spent-case prefab crate
        ▲
MagazineData (asset) ──spawnable──► Magazine prefab crate
   ├─platform (string) ──matched by── AmmoSocket.platform
   └─rounds (int) ──fed to── MagazineState.Initialize
        ▲
Gun.defaultMagazine / internalMagazine
        ▲
AmmoGroup (asset) ──listed in── AmmoInventory.light/medium/heavyAmmoGroup
```

### 4.2 Exact data types

| Type | Fields | Source |
|---|---|---|
| `MagazineData : ScriptableObject` | `spawnable : Spawnable`, `platform : string`, `rounds : int` | `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Data/MagazineData.cs:5-13]` |
| `CartridgeData : ScriptableObject` | `projectile : ProjectileData`, `cartridgeSpawnable : Spawnable`, `cartridgeCaseSpawnable : Spawnable`, `Name : string` (private `_name`) | `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Data/CartridgeData.cs:5-20]` |
| `ProjectileData : ScriptableObject` | `spawnable`, `mass`, `startVelocity`, `AttackType`, `damageMultiplier`, `count` (1-10), `emissionType`, `angle` (0-180), `radius` (0-1) | `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Data/ProjectileData.cs:5-37]` |
| `Spawnable` struct | `crateRef : SpawnableCrateReference`, `policyData : SpawnPolicyData` | `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:7-17]` |
| `AmmoGroup : ScriptableObject` | `KeyName : string`, `cartridges : CartridgeData[]`; menu `StressLevelZero/Ammo Group` | `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/AmmoGroup.cs:8-13]` |
| `AmmoInventory : MonoBehaviour` | `lightAmmoGroup`, `mediumAmmoGroup`, `heavyAmmoGroup`, `Action onAmmoUpdate`, `Action<string,int> onAmmoUpdateCount`, static `Instance`; `GetCartridgeCount(CartridgeData/string)`, `AddCartridge`, `RemoveCartridge`, `GetGroupByCartridge`, `ClearAmmo` | `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/AmmoInventory.cs:9-80]` |
| `MagazineState` `[Serializable]` | `magazineData`, `cartridgeData`, private `List<CartridgeData> _cartridges`, `Action<int> onAmmoChange`, `AmmoCount`; `Initialize`, `Refill`, `PullCartridge`, `SetCartridge`, `AddCartridge`, `ClearMagazine`, `GetCartridgeData` | `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/MagazineState.cs:7-48]` |
| `Magazine : SpawnEvents` | `magazineState`, `magazinePlug : AmmoPlug`, `grip`, `insertPointTransform`, `interactableHost`, `firstCartridgeTarget`, `secondCartridgeTarget`, `ammoPouchOffset : SimpleTransform`, `isMagazineInserted`, `ignoreSecondBulletSpawn`; runtime `IsClaimed/Claim`, `Initialize/InitializeAsync`, `OnInsert/OnEject`, `HideBulletArt/ShowBulletArt`, `CheckBulletArt` | `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Magazine.cs:53-88, 98-120]`, `[game: Il2CppSLZ.Marrow.Magazine]` |
| `AmmoInventory` runtime | counts dictionaries `_groupCounts`, `_cartridgeToKey`, `_AmmoCountsByCartridge`, `_cartridgeCounts` | `[game: Il2CppSLZ.Marrow.AmmoInventory]` |

`AttackType` is `[Flags]` `Piercing=1, Blunt=2, Fire=8, Slicing=0x10, Stabbing=0x20, None=0x40`;
`EmissionType {POINT=0, CONE=1, SPHERE=2}` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Data/AttackType.cs] [ext: Scripts/SLZ.Marrow/SLZ/Marrow/Data/EmissionType.cs]`.

### 4.3 "Caliber" is a platform string, not a type

There is no `Caliber` enum or numeric caliber field. Compatibility is:

```csharp
magazineData.platform == ammoSocket.platform   // exact string compare, case-sensitive
```

Real CyberBlue LowPolyWeaponPack data (UnityPy parse of `deduped_assets_magazinedata/*.bundle`):

| Magazine asset | `platform` | `rounds` |
|---|---|---|
| 1911LP Mag | `1911` | 7 |
| aa12 mag | `AA12` | 20 |
| ak74u mag | `AK74` | 30 |
| CZ BREN MAG | `BREN` | 30 |
| DeagleMag | `DEAGLE` | 7 |
| DeagleMag EXT | `DEAGLE` | 15 |
| DT MDR-C Mag | `STANAG` | 30 |
| G17Mag | `EDER` | 17 |
| G18Mag | `EDER` | 33 |
| G19Mag | `EDER` | 15 |
| Gepard Mag | `GSMG` | 22 |
| LP-S556 | `SIGSG` | 30 |

`EDER` (Glock family), `STANAG`, `SIGSG`, `GSMG`, `AK74`, `BREN`, `DEAGLE`, `AA12`, `1911` are
**author-chosen tokens**. Two packs rarely agree on them, which is why cross-pack magazines do not fit.
Use a stable convention for your own pack (e.g. `5.56`, `9x19`, `12G`) and never change it after release.

### 4.4 Real projectile values (what the numbers do)

From CyberBlue `deduped_assets_projectiledata/*.bundle`:

| Projectile | mass | startVelocity | count | emission | angle | radius |
|---|---|---|---|---|---|---|
| 00 Buck | 0.00358 | 720 | 10 | CONE (1) | 8.2 | 0.063 |
| 00 Buck | 0.0025 | 780 | 8 | CONE | 5.5 | 0 |
| .45 | 0.015 | 410 | 1 | POINT (0) | 0 | 0 |
| .45 | 0.005 | 725 | 1 | POINT | 0 | 0 |
| #4 Buck | 0.0245 | 1250 | 1 | POINT | 0 | 0 |

`count` × `emissionType` is the entire shotgun/buckshot model: multiple `Projectile` instances in a
cone. `damageMultiplier` multiplies hit damage; `mass` is applied to the projectile Rigidbody;
`startVelocity` is overridden by `Gun.muzzleVelocity` when set (`[05b §1.1]`, `[INFERENCE]`).

Real cartridge prefab: `FirearmCartridge.startSpeed = 2`, `startAxisSpeed = 100`,
`ShellSFX {impact, eject, ejectSlowmo}` `[local: Mods/Rexmeck.WeaponPackLT/weaponpacklt_spawnables_assets_spawnable/cartridge12gauge.bundle]`.

### 4.5 Reload / eject / chamber flow

All of these are native; the sequence below is reconstructed from method names and serialized fields,
so treat exact ordering as `[INFERENCE]`.

**Insert**
1. `AmmoPlug` enters `AmmoSocket` trigger; `Socket` hovers/locks (`LockedPlug`, `IsLocked`).
2. `AmmoSocket.OnPlugLocked(Plug)` calls `Gun.OnMagazineInserted()` and `Magazine.OnInsert()`
   `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/AmmoSocket.cs:36-42] [game: Il2CppSLZ.Marrow.AmmoSocket]`.
3. `Gun._magState` (the `MagazineState`) is initialized from the magazine's
   `magazineState.magazineData` / `cartridgeData` / `rounds`; `MagazineState.onAmmoChange` updates UI.
4. `Magazine.isMagazineInserted = true`; `Magazine.magazinePlug` stays locked.

**Eject**
1. `AmmoSocket.EjectMagazine()` → `OnPlugUnlocked` → `Gun.OnMagazineRemoved()` → `Magazine.OnEject()`.
2. If `despawnOnInsert` is true the magazine object is despawned; otherwise it becomes physical again.
3. `Gun.isMagEjectOnEmpty` auto-ejects when the last round is fired.

**Chamber / charge**
- `Gun.isCharged`, `Gun.isLoaded`, `Gun.chargingHelperHighRes/LowRes`,
  `Gun._chargingHandleHelperRenderer` drive the charging-handle blink/state.
- `Gun.Charge()`, `Gun.RequiresChargingHandle()`, `Gun.InstantLoadAsync()`,
  `Gun.PullCartridge()` → `MagazineState.PullCartridge()`; the result lands in
  `Gun.chamberedCartridge` (`CartridgeData`) and sets `cartridgeState` (`UNSPENT`/`SPENT`).

**Fire**: `Gun.OnFire()/Fire()` → static `ProjectileEmitter.Emit(ProjectileData, Transform,
TriggerRefProxy)` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/ProjectileEmitter.cs:12-58]`;
`SpawnFlareAsync` uses `muzzleFlareSpawnable`; `SpawnCartridge`/`EjectCartridge` handle next-round
art and spent case (`FirearmCartridge.startSpeed/startAxisSpeed`); `ApplyBulletArt`/`UpdateMagazineArt`
swap `nextCartridgeGameObject`, `chamberedCaseGameObject`, `chamberedCatridgeGameObject`.

### 4.6 Ammo pouch and reserve

Two different components:

| Component | Where | What it does |
|---|---|---|
| `AmmoInventory` | singleton on the player rig `[INFERENCE from static Instance + Gun._ammoInventory]` | counts rounds per `CartridgeData`/`AmmoGroup`; `GetCartridgeCount`, `AddCartridge`, `RemoveCartridge` |
| `InventoryAmmoReceiver : InventoryHandReceiver` | rig hand receiver | owns the physical magazines and the three default tiers |

`InventoryAmmoReceiver` fields `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/InventoryAmmoReceiver.cs:141-183]`:
`priority`, `validateTarget`, `grabClips`, `default{Light,Medium,Heavy}{Mag,Cart}`, and private
`_ammoArtTargets`, `_selectedCartridgeData`, `_selectedMagazineData`, `_platformStack`,
`_cartridgeStack`, `_activeMagazines`, `_parentRigManager`, `_magazineArts`, `_curMagIdx`,
`_nextMagazine`, `_isSwitching`, `_hasMagazineInQueue`; methods `RegisterMagazine`,
`UnregisterMagazine`, `SwitchMagazine`, `GrabMagAsync`, `SpawnAndPlaceMagazineAsync`, `UpdateAmmoArt`
`[ext: Scripts/SLZ.Marrow/SLZ/Marrow/InventoryAmmoReceiver.cs:216-248]`.

`Magazine._lastAmmoInventory`/`_lastAmmoInventoryReceiver`/`_isMagazineClaimed` and
`IsClaimed()/Claim()` `[game: Il2CppSLZ.Marrow.Magazine]` prevent double-counting a physical mag.
`AmmoGroup.KeyName` is the key for `GetCartridgeCount(string)`; read vanilla `AmmoGroup` assets for
the exact light/medium/heavy strings — do not invent them `[UNVERIFIED exact strings]`.

### 4.7 Custom ammo spawnables (checklist)

1. Projectile prefab: `Projectile` + `Rigidbody` + `Collider` + `TrailRenderer` (optional), configure
   `startSpeed`, `Mass`, `ammoAttribute`, `collisionLayers`, `allowBulletDrop`, `MaxParticleSpawns`.
2. Cartridge prefab: `FirearmCartridge` + `ShellSFX`; children for bullet and case art.
3. Spent-case prefab: same `FirearmCartridge` + `ShellSFX`, case mesh only.
4. Create a `SpawnableCrate` for each, with `mainAsset` = prefab, tags like `Cartridge`, and
   `redacted = true` if it should not appear in the spawn menu.
5. Create `ProjectileData` → point `spawnable` at the projectile crate.
6. Create `CartridgeData` → point `projectile`, `cartridgeSpawnable`, `cartridgeCaseSpawnable`.
7. Create `MagazineData` → point `spawnable` at the magazine crate; set `platform`, `rounds`.
8. Add the `CartridgeData` to the correct `AmmoGroup.cartridges`; assign groups to `AmmoInventory`.
9. Wire `Gun.defaultMagazine` / `defaultCartridge` (or `internalMagazine` for a fixed mag).

## 5. Animation, SFX, hand poses and virtual controllers

| Concern | Rule |
|---|---|
| Animator | Attachments need their own Animator or a child node driven by the gun's states. `Gun` drives `SlidePerc`/`FireSpeed` and `Neutral/SlidePull/SlideReturn/SlideLocked/SlideFire` (`05b §4`); don't put a camera/laser under a disabling state. |
| Hand pose | Every `Grip` requires `handPose`; `TargetGrip` can supply `handPoseOnFlippedPrimaryAxis`. Missing pose = bad placement, not a crash. |
| Grip events | `SimpleGripEvents` (`OnIndexDown`, `OnMenuTapDown`, `OnAttach`, `OnDetach`) toggles lasers/lights/suppressors from the gripping hand. |
| Magazine SFX | `GunSFX` has `magazineInsert`, `magazineDrop`, `slidePull`, `slideRelease`, `dryFire`, `fire`, `fireSlow` etc. `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/GunSFX.cs:6-26]`; `ShellSFX` handles case `eject`/`ejectSlowmo`. |
| Socket SFX | Legacy `Socket` has no audio fields. Redacted `Socket` has `_attachedClips`, `_detachedClips`, `_boundClips`, `_unboundClips` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/Redacted/Socket.cs:104-114]`. |
| Impact SFX | `ImpactSFX` on gun/mag/cartridge handles collision/destruction/joint-break sounds; `altImpactColliders` + `altImpact` for special surfaces `[05b §1.5]`. |
| Virtual controllers | `RifleVirtualController` uses `shoulderTransform`, `testCollider`, `maxDistance`, `rotationMult`, `positionMult`; `HandgunVirtualController` uses `shoulderTransform`; `SlideVirtualController` uses `trackTransform` outside the slide object and `pullDistance` `[ext: Scripts/SLZ.Marrow/SLZ/Marrow/RifleVirtualController.cs] [ext: Scripts/SLZ.Marrow/SLZ/Marrow/HandgunVirtualController.cs] [ext: Scripts/SLZ.Marrow/SLZ/Marrow/SlideVirtualController.cs]`. Attachments do not extend arms; they add a grip or change mass. |
| Recoil | No serialized recoil curve on `Gun`; muzzle-brake compensation data is not consumed by `Gun`. Recoil is game-side; only a code mod can scale it. |

## 6. Real installed packs (pallet-level + parsed prefabs)

| Pack | Crates | What it demonstrates |
|---|---|---|
| **Rexmeck.WeaponPackLT** | 147: 54 Gun, 22 Magazine, 44 Cartridge, 5 VFX, 2 Melee | best attachment reference; AKM with 8 pre-mounted `ScopeManager` sights and a state-machine suppressor |
| **CyberBlue.LowPolyWeaponPack** | ~207 objects: 50+ guns, 68 magazines, 54 cartridges, 48 projectiles | full caliber/platform taxonomy; every cartridge/mag crate `redacted: true`; no detachable attachments |
| **HunterMvPz.HuntersWeaponPack** | 70: 4 guns, rest hidden mags/carts/shells | minimal tags; most ammo crates unnamed/redacted |
| **Alrauna.AlraPack** | 16 spawnables: 3 guns, mags, cartridges | `ScopeManager` + `SLZ_LaserPointer` laser/light combo on SIG MCX-SPEAR; `ToggleObject` toggles |
| **Cappycot.M134Minigun** | 3: two gun variants, one redacted tracer projectile | ammo entirely projectile-based, no magazine |
| **notnotnotswipez.GunFord** | 3: gun, non-alert variant, hidden mag | one-off gun with no tags |

Real AKM (`Rexmeck`) serialized values: `roundsPerMinute 590`, `muzzleVelocity 1000`,
`fireMode 2 (AUTOMATIC)`, `isSilenced 0`, `isCharged 0`, `isLoaded 0`, `isSlideLockedOnEmpty 0`,
`isMagEjectOnEmpty 0`, `triggerGrip -> handle_gripPoint`, `animator -> Animator`,
`host -> InteractableHost`, `slideVirtualController -> Slide Track`, `Gun.ammoSocket = null`,
`AmmoSocket { platform = "AKM", gun -> Gun, primaryGrip = null, despawnOnInsert = 0 }`,
`WeaponSlot { slotType = 2, interactableHost = null, grip = null }`
`[local: Mods/Rexmeck.WeaponPackLT/weaponpacklt_spawnables_assets_spawnable/akm.bundle]`.

Real SIG MCX-SPEAR (`Alrauna`) laser values: `RaycastDistance 100`, `Masks 33854785`,
`LaserColor (0, 1, 0.13)`, `MotionBlurMesh true`, `FrameSkip 0`, `laserLine -> lasercylinder`,
`glowingPoint -> glowtrail`; `Scope` node carries `ScopeManager` with `frameskip 1`,
`RenderTextureRes 256` `[local: Mods/Alrauna.AlraPack/alrapack_spawnables_assets_spawnable/sigsauermcxspear6.8x51mm.bundle]`.

Across all 83 installed pallets, a scan for titles/tags matching scope/sight/muzzle/suppressor/
laser/attachment found **one** relevant crate: `Rexmeck.WeaponPackLT.Spawnable.MuzzleFlashSuppressor`
(tag `VFX`). All other "suppressed" guns are baked variants; all optics are prefab children.

## 7. Crate / pallet setup and test loop

**Per prefab, one crate.** `SpawnableCrate` requires `_mainAsset` = prefab GUID, `_pallet`, `_title`,
`_description`, `_tags`, `_barcode` (auto), `_previewMesh`, `_colliderBounds`, `_unlockable`,
`_redacted`. Barcode generation is code:
`Barcode.GenerateID(force, Pallet.Barcode.ID, GetCrateName(type), Title.Replace(".",""))`
`[sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:85-88]`, sanitized to `[a-zA-Z0-9.]`,
separator `.`, max 120 chars `[sdk: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:44,74-92]`.

Real conventions:
- Gun crates: `tags: ["Gun","Rifle"]` / `["Gun","Pistol"]`, `redacted: false`.
- Magazine/cartridge crates: `tags: ["Magazine"]` / `["Cartridge"]`, `redacted: true`
  (`CyberBlue`, `HunterMvPz`), or empty tags and hidden (`Rexmeck` magazines often `[]`).
- Muzzle-flare VFX crate: `tags: []`, `redacted: true`, zero `colliderBounds`.
- Attachment crates: no standard tag. Use `Attachment` plus a role tag of your own; nothing in the
  game reads it.

**Order**: prefab → crate → data asset → gun. `Spawnable.crateRef` stores a barcode, so the crate must
exist before the data asset can reference it.

**Pack/test**:
1. Asset Warehouse → Pallet → *Pack Pallet* → PC (and Quest if needed) → *Install for BONELAB on PC*.
2. Launch BONELAB; spawn the gun from the spawn/utility menu.
3. Functional test in game only; Editor play mode does not run the dummy scripts.

Checklist:
- [ ] Gun spawns with accessories present and correctly scaled.
- [ ] Magazine inserts/locks/feeds; ammo count updates; eject and empty-eject work; no duplicate ammo.
- [ ] Reload from reserve decreases `AmmoInventory` once.
- [ ] Scope renders (not black/upside-down); laser stops at `RaycastDistance`.
- [ ] Suppressor toggles audio/FX and survives holster/re-grab; holster events fire.
- [ ] Multiplayer (if LabFusion): attachment state syncs.

## 8. Failure table
| Symptom | Likely cause | Fix |
|---|---|---|
| Magazine will not insert | `AmmoSocket.platform != MagazineData.platform` | make strings identical (case-sensitive) |
| Magazine passes through the well | plug not on layer 19, socket not on 18, missing trigger collider, `AmmoSocket.host` unset | set layers/colliders/host |
| Magazine inserts but gun has 0 rounds | `MagazineState` never initialized; `MagazineData.rounds` 0; `defaultCartridge` empty | fill `MagazineData`; assign `defaultMagazine`/`defaultCartridge` |
| Mag inserts, gun fires one shot then dead | `Gun.isCharged/isLoaded` false and no charging handle; `MagazineState.PullCartridge` returns null | enable charging state or set `isLoaded`; check cartridge data |
| Infinite ammo / duplicated rounds | `Magazine.Claim()` not called, `internalMagazine` set together with `defaultMagazine`, or mag spawned twice | remove one source; ensure claim/register path |
| Ammo count UI never changes | `MagazineState.onAmmoChange` not subscribed; `InventoryAmmoReceiver` missing | wire the event; add receiver to rig |
| `AmmoSocket` shows Missing Script | used `SLZ.Marrow.Redacted.Socket` or old `SLZ.Interaction.AmmoSocket` GUID | re-add `SLZ.Marrow.AmmoSocket` |
| `ScopeManager` shows Missing Script | only official SDK installed; type lives in `Assembly-CSharp.dll` and dummy only in Extended zip | install MAINTAINED/PATCH-2 zip, or rebuild with the game type |
| Scope lens is black | `ScopeCamera`/`ScopeRenderer` unassigned, camera disabled by animator state, culling mask excludes everything, RT not set | assign refs, keep camera enabled, widen mask, set RT |
| Scope tanks FPS | multiple active `ScopeManager`s, `frameskip 0`, high RT | disable inactive sights, `frameskip >= 2`, lower res |
| Laser invisible | `laserLine`/`glowingPoint`/`renderers` unset, `ToggleObject` off, mask misses world | assign refs, enable object, widen `Masks` |
| Attachment will not socket (Redacted) | plug tags don't satisfy socket `MarrowQuery`, plug lacks `MarrowBody`/`Tracker`, socket not on layer 29 | fix `BoneTag`s, add Marrow components, set Zone layer |
| Attachment floats/snaps at wrong angle | `endTransform`/`endDistance`/`minSwingAngle`/`effectiveRadius` | tune on socket/plug |
| Attachment attaches but does nothing | you only added a mesh; no component reads it | add `ScopeManager`, `SLZ_LaserPointer`, `ToggleObject` or a code mod |
| Suppressor still loud | `Gun.isSilenced` unchanged and no audio swap | set `isSilenced` or replicate Rexmeck's audio-state child |
| Holster does nothing | `WeaponSlot.slotType` not in `InventorySlotReceiver.slotType`, receiver absent, host null | match flags; add receiver; assign host |
| Quest build crashes/low FPS with scopes | one camera + RT per scope | reduce count/res, disable when not held |

## 9. Compatibility notes

- **Official SDK vs Extended.** Optic/laser/muzzle/sight components are `Assembly-CSharp.dll` types
  with no official facsimile; a pure official project cannot add them. Extended package has
  `SLZ.Marrow` dummies only; these dummies come from the **zip**
  (`Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/...`) dropped into `Assets/`.
- **1.2.0 vs 1.2.1.** Cited `Gun`/`Magazine`/`AmmoSocket`/`AmmoPlug`/`AlignPlug`/`AmmoInventory`/
  `InventoryAmmoReceiver` fields are unchanged between 1.2.0 and 1.2.1 `[INFERENCE: identical dummy
  shapes; no 1.2.0 Extended package to diff]`.
- **`AmmoSocket` is obsolete but not replaceable.** `[Obsolete]` is a compile warning, not a runtime
  migration; `Gun.ammoSocket` is still typed `AmmoSocket`. Existing packs serialize it and work.
- **`Gun.ammoSocket` can be null.** Real AKM does this; the socket's `gun` back-reference is the
  authoritative link. Keep at least one direction.
- **PC vs Quest.** `ScopeManager` cameras and RenderTextures are the main cost; each active scope is
  a second render. Cap active scopes, drop RT to 128/64, set `frameskip` 2-3, and avoid 8 mounted
  scopes on Quest. `SLZ_LaserPointer` raycast is cheap; `MotionBlurMesh`/trail costs more.
- **LabFusion.** Rexmeck uses `fusion_bool`/`fusion_float` nodes; content-only toggles desync unless
  you add the same network variables (`25-labfusion-multiplayer.md`).
- **Old fork GUIDs.** Example prefabs use `SLZ.Interaction.*`/`SLZ.Props.Weapons.*`/`SLZ.Combat.*`
  GUIDs that don't resolve in 1.2.1; rebuild components (see `05b §7`).
- **No code in content mods.** New behaviour (recoil compensation, scripted ammo switching,
  attachment stat modifiers) needs a code mod (`20-custom-runtime-components.md`).
## Gotchas

- `Socket`/`Plug` exist in **two namespaces** (`SLZ.Marrow` legacy and `SLZ.Marrow.Redacted`); mixing
  them compiles but serializes the wrong script GUID.
- `AmmoSocket`'s collider must be a **trigger** (`SphereCollider` on `InsertTarget`, layer 18); the
  magazine plug uses a `SphereCollider` on layer 19. Grips go on layer 15 or hands never find them.
- `MarrowBehaviour` (base of `Plug`, `Socket`, `Projectile`, `FirearmCartridge`, etc.) has a public
  `marrowEntity` field; validation fills it. `MarrowBody` auto-creates a `Tracker[GameObject]` child
  when none exists; a Redacted `Plug` needs a collider or it never enters a `Zone`.
- `MuzzleFlareDeps` is a static string-array dependency declaration, not a component
  `[maint: Scripts/Assembly-CSharp/MuzzleFlareDeps.cs:1-6]`. Never rename `ScopeManager`/
  `SLZ_LaserPointer` fields: content serializes by field name.
- `ProjectileData.count` is clamped 1-10 and `angle` 0-180; values outside are clamped by the
  inspector, not by the runtime.

## Verification notes

- `ilspycmd -l c Il2CppSLZ.Marrow.dll`: confirmed the legacy/Redacted socket, magazine, ammo and
  weapon-slot types listed in §1; no attachment/scope/laser/stock type.
- `ilspycmd -l c Assembly-CSharp.dll` (the file is **not** `Il2CppAssembly-CSharp.dll`): confirmed
  `ScopeManager`, `SLZ_LaserPointer`, `SightFlipGrip`, `MuzzleBreakObject`, `ToggleObject`,
  `SimpleGripEvents`, `LaserVector`; `ilspycmd -t` extracted all `NativeFieldInfoPtr_*` names.
- Read every cited `ext:` dummy (`Gun`, `Magazine`, `MagazineState`, `AmmoSocket`, `AmmoPlug`,
  `AlignPlug`, `Socket`, `Plug`, `Redacted/*`, `AmmoInventory`, `AmmoGroup`, `InventoryAmmoReceiver`,
  `InventorySlotReceiver`, `WeaponSlot`, `SlotType`, `Data/*`, `Tracker`, `MarrowBody`) and the
  `maint:` dummies for the Assembly-CSharp types.
- Parsed installed bundles with UnityPy 1.25.4: `akm.bundle` (8 sights, 4 `ScopeManager`, FOV
  24.8/5.5/3.344, RT 256, frameskip 1, suppressor subtree, Gun/AmmoSocket/WeaponSlot values),
  `mag_ak.bundle` (layer-19 `AmmoPlug` + `Magazine` refs), `cartridge12gauge.bundle`
  (`startSpeed 2`, `startAxisSpeed 100`), `sigsauermcxspear6.8x51mm.bundle` (Scope + laser combo),
  and CyberBlue `_magazinedata`/`_cartridgedata`/`_projectiledata` (68/54/48 assets; tables in
  §4.3/§4.4).
- Scanned all 83 installed `*.pallet.json`: one attachment-adjacent crate
  (`MuzzleFlashSuppressor`, tag `VFX`); no detachable scopes/lasers/stocks.
- Read `sdk:` `TagList`, `MarrowQuery`, `BoneTag`, `TagQuery`, `MarrowLayers`, `Zone`, `Crate`,
  `Barcode`, `DataCard`, `DataCardCreatorEditor`.
- NOT verified: native `Gun.Fire`/`AmmoSocket` internals; any vanilla weapon using Redacted sockets;
  `SightFlipGrip` in current content; exact `AmmoGroup.KeyName` strings; `MuzzleBreakObject` use.

## Open questions

- Is `MuzzleBreakObject` dead data? No `Gun` field references it; a non-interop game system may.
- Does `Gun.ammoSocket` ever need setting? The AKM leaves it null and the socket's `gun` back-ref
  suffices, but 05b's example wires both.
- Which component calls `AmmoInventory.AddCartridge/RemoveCartridge` on pickup/reload? The caller is
  native and not visible in interop.
- Are `Redacted` sockets used by any weapon, vanilla or modded? None found; only power parts.
- Exact `AmmoGroup.KeyName` values and whether `GetCartridgeCount` keys off group or cartridge name.
