---
title: Vehicles, joints, physics, and destruction
applies_to: Extended Marrow SDK 1.2.1 / BONELAB 1.744.58126 / Marrow SDK 1.2.0 (ImpactProperties only)
confidence: high
last_verified: 2026-12-11
---

# Vehicles, joint physics, and destruction

This slice covers the physics-side authoring surface that the base SDK does **not** ship: `Atv`, the `MarrowBody`/`MarrowEntity`/`MarrowJoint` wrapper layer, the spline-joint toolkit, and `ObjectDestructible` + fragments/loot. Exact serialized fields come from the Extended 1.2.1 dummy scripts and, where available, from real shipped content bundles in the local Mods folder. Runtime behavior is the game's IL2CPP implementation; Extended method bodies are empty or throw `NotImplementedException`, so never treat them as executable editor logic.

## TL;DR

- `SLZ.Marrow.Atv` is a **ConfigurableJoint vehicle**, not a `WheelCollider` vehicle. The separate game type `SLZ.Vehicle.Atv_WheelColliders` is the older WheelCollider path.
- Base SDK 1.2.0 contains none of `Atv`, `MarrowJoint`, `SplineJoint`, `ObjectDestructible`; they exist in Extended 1.2.1 as authoring facsimiles and in BONELAB as runtime types. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Atv.cs:6]
- A real BONELAB vehicle prefab (BaBaCorp *Cindle Cottle Coupe*) uses four wheel `Rigidbody`s + `SphereCollider`s, four suspension joints to the main body, and **two extra steering joints on each front wheel** tied to the handlebar rigidbody. [local: Mods/BaBaCorp.AssortedAutomobiles/assortedautomobiles_spawnables_assets_spawnable/cindlecottlecoupe.bundle]
- Suspension joints are `x=Locked, y=Limited, z=Locked`, `targetPosition.y=-0.03`, `linearLimit=0.05`, `YDrive = spring 50000, damper 1200, maxForce 80000`, `swapBodies=true`, `connectedMassScale=0.5`. [local: same bundle]
- The front steering joint to the handlebar is fully free linearly (`x/y/z=Free`) with `angularX=Free`, `angularY/Z=Locked`; turning the handlebar axle steers both front wheels. [local: same bundle]
- `Atv` exposes exactly four joints, four `CollisionStaySensor`s, a driver `Seat`, `MotorSFX`, two seat physic materials, a material-swap collider, and one skid clip. There is no wheel-collider array and no per-wheel torque field. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Atv.cs:8-62]
- Use `MarrowEntity` → `MarrowBody` (one per Rigidbody) → `MarrowJoint` (one per ConfigurableJoint) when you need culling, pooling, joint break callbacks, collider/trigger toggling, and joint restore. Validate the hierarchy with the component's `Validate` button; it fills the serialized caches. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:525]
- `SplineJoint` is a spline-following ConfigurableJoint generator with 1-, 2-, or 4-contact modes, built on `UnityEngine.Splines`; the package pins `com.unity.splines` 1.0.1. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/SplineJoint.cs:14][local: MarrowSDKExt/package.json]
- `ObjectDestructible` derives from `SpawnEvents` (pooled) and combines impact damage, attack damage, critical colliders, health/hit counts, explosive fragment spawning, and a loot table. [src: Scripts/SLZ.Marrow/SLZ/Marrow/ObjectDestructible.cs:15]
- Fragments are pooled spawnables referenced by `SpawnableCrateReference[]` and governed by a `SpawnPolicyData`; a real fuel-tank destructible uses 8 fragment crates, 5 fragments, 8 spawn points, `groupByCrate=true`, `maxSize=3`, `REUSEOLDEST`. [local: Mods/BaBaCorp.MiscExplosiveDevices/miscexplosivedevices_spawnables_assets_spawnable/fueltank.bundle]
- `BallisticPassthrough` is a one-flag collider marker (`isPassthrough`) with `Evaluate(RaycastHit)`, used by ballistic raycast code to skip a collider. [src: Scripts/SLZ.Marrow/SLZ/Marrow/BallisticPassthrough.cs:7-11]
- `PropSpawner` (namespace `PuppetMasta`) spawns a hat/head prop, joints it to an attach Rigidbody with a ConfigurableJoint, and optionally despawns it when detached. [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/PropSpawner.cs:47-89]

## 1. The two vehicle stacks

### 1.1 Where each type lives

| Type | Namespace / assembly | Version state | Notes |
|---|---|---|---|
| `Atv` | `SLZ.Marrow` in Extended package; runtime `Il2CppSLZ.Marrow.Atv` | Extended 1.2.1 / game 1.744 | Current joint-based ATV. Dummy methods are empty bodies. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Atv.cs:72-82] |
| `Atv_WheelColliders` | `SLZ.Vehicle` in game `Assembly-CSharp.dll`; old Extended copy under `SDK Extras/Assembly-CSharp/SLZ/Vehicle` | older / legacy | Unity `WheelCollider` path plus a parallel ConfigurableJoint block; not the same type as `Atv`. [game: Assembly-CSharp.dll → Il2CppSLZ.Vehicle.Atv_WheelColliders] |
| `RollingSFX` | `SLZ.Marrow` | Extended 1.2.1 / game | Wheel rolling audio; references `MarrowBody[] mbWheels`, not `Atv`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/RollingSFX.cs:79] |
| `MotorSFX` | `SLZ.Marrow` | Extended 1.2.1 / game | Engine audio state machine. [src: Scripts/SLZ.Marrow/SLZ/Marrow/MotorSFX.cs:6] |
| `Seat` | `SLZ.Marrow` | Extended 1.2.1 / game | Rig ingress/egress and seat joints. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Seat.cs:9] |

Important version note: the older decompiled `SLZ.Vehicle.Atv` has `AudioPlayer _skidAp`, `AudioMixerGroup outputMixer`, and `StopSkid()`; the current `SLZ.Marrow.Atv` has `ManagedAudioPlayer _mapSkid`, no mixer field, and no `StopSkid`. Use the current fields for 1.744 content.

### 1.2 `Atv` serialized fields (exact)

All fields are public and serialized unless noted. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Atv.cs:8-70]

| Field | Type | Purpose / wiring |
|---|---|---|
| `frontLf`, `frontRt`, `backLf`, `backRt` | `ConfigurableJoint` | The four **suspension** joints. Each must live on the corresponding wheel Rigidbody and connect to `mainBody`. |
| `maxSpeed` | `float` | Top speed used by the motor/velocity limiter. Real values 30–65. |
| `wheelRadius` | `float` | Used to convert linear speed to wheel angular speed and for skid audio. Real values 0.6–0.9 m. |
| `steeringWheel` | `Rigidbody` | Physical steering-wheel body; `_steeringHinge` is created at runtime. |
| `frontAxle` | `Rigidbody` | Handlebar/axle body that the front wheels' steering joints attach to. |
| `mainBody` | `Rigidbody` | Chassis body; all suspension joints connect here. |
| `_steeringHinge` | `ConfigurableJoint` (private) | Runtime-created joint between `steeringWheel` and `frontAxle`. |
| `driverSeat` | `Seat` | Occupancy/ingress and input context. |
| `motorSfx` | `MotorSFX` | Engine start/stop/loop audio. |
| `inSeatMaterial` | `PhysicMaterial` | Swapped onto `colliderToMaterialSwap` while seated. |
| `outOfSeatMaterial` | `PhysicMaterial` | Restored when unseated. |
| `colliderToMaterialSwap` | `Collider` | Usually the chassis floor/seat collider; may be null in real prefabs. |
| `frontLfStaySensor` … `backRtStaySensor` | `CollisionStaySensor` | Per-wheel ground contact/pressure/skid data. |
| `skidPavement` | `AudioClip` | Skid loop clip. |
| `_mapSkid` | `ManagedAudioPlayer` (private) | Runtime skid player. |
| `_frontLfRb` … `_backRtRb` | `Rigidbody` (private) | Cached wheel bodies from the joints. |
| `_lastFrontLfPressure` … `_lastBackRtPressure` | `float` (private) | Previous-frame pressure for audio smoothing. |
| `_lastThrottleSet`, `_lastNormedSpeed`, `_motorRunning` | private | Motor state. |

`Atv` has only `Start()`, `Update()`, and `UpdateSkid(float skidSpeed, float pressure, Vector3 localPosition)` in the authoring assembly, and all three bodies are empty. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Atv.cs:72-82]

### 1.3 Real prefab anatomy: BaBaCorp *Cindle Cottle Coupe*

Parsed directly from the shipped bundle with UnityPy typetrees. The same pattern holds across the six cars in the pallet. [local: Mods/BaBaCorp.AssortedAutomobiles/assortedautomobiles_spawnables_assets_spawnable/cindlecottlecoupe.bundle]

```
Cindle Cottle Coupe                  Rigidbody 1060 kg, MarrowEntity, MarrowBody,
│                                    InteractableHost, Atv, MotorSFX, ImpactSFX,
│                                    ImpactProperties
├─ Art Coupe                         (visual only; coupe body, gauges)
├─ ATV_test (1)
│  └─ handleBars                     Rigidbody 20 kg, ConfigurableJoint → root
├─ SteeringWheel                     Rigidbody 18 kg, ConfigurableJoint → root
├─ Wheel_FrontLf                     Rigidbody 20 kg, SphereCollider,
│                                    ConfigurableJoint → root (suspension),
│                                    ConfigurableJoint → handleBars (steer),
│                                    CollisionStaySensor, RollingSFX, MarrowJoint ×2
├─ Wheel_FrontRt                     same as front left
├─ Wheel_RearLf                      Rigidbody 20 kg, SphereCollider,
│                                    ConfigurableJoint → root, sensor, MarrowJoint
├─ Wheel_RearRt                      same as rear left
├─ Seat Stuff
│  ├─ Seat                           Seat component, BoxCollider trigger
│  ├─ FootLf
│  └─ FootRt
├─ Shifter, Doors, Trunk, Headlights, Horn, sprayCan, Media Player Logic
└─ Col                               collider-only hierarchy
```

Root has no serialized `ConfigurableJoint`; `Atv` creates `_steeringHinge` in `Start()`. The root's `MarrowBody` is backed by the 1060 kg chassis Rigidbody (its `HasRigidbody` is set during validation); every wheel, door, trunk, steering wheel, and handlebar is its own `MarrowBody` with a ConfigurableJoint to its parent body. [INFERENCE from parsed components and MarrowEntity/MarrowBody fields]

Wheel visual children are `Wheel_fl/Wheelcap_fl` under `Wheel_FrontLf`, etc. The `SphereCollider` is on the wheel root. `RollingSFX` sits on the front-left wheel and points at `mbWheels` (all four `MarrowBody`s), `sourceObj` (the root), and the two clips. [local: same bundle]

### 1.4 Exact joint wiring and tuning (real prefab)

Each wheel has a **suspension joint** whose `connectedBody` is the root chassis. Front wheels additionally have a **steer joint** whose `connectedBody` is `handleBars`.

| Joint location | Connected body | Linear motion (x/y/z) | Angular (x/y/z) | Drives / limits |
|---|---|---|---|---|
| `Wheel_FrontLf` suspension | root chassis | Locked / Limited / Locked | Free / Free / Free | `linearLimit=0.05`; `targetPosition.y=-0.03`; `YDrive spring=50000 damper=1200 maxForce=80000`; `swapBodies=true`; `connectedMassScale=0.5`; `enableCollision=false`; break `inf` |
| `Wheel_FrontRt` suspension | root chassis | same | same | same |
| `Wheel_RearLf` suspension | root chassis | same | **Locked / Locked / Locked** | same linear/YD; **angularXDrive damper=100 maxForce=2700** |
| `Wheel_RearRt` suspension | root chassis | same | Locked / Locked / Locked | same as rear left |
| `Wheel_FrontLf` steer joint | `handleBars` | Free / Free / Free | Free / Locked / Locked | no drives; `autoConfigureConnectedAnchor=true`; `connectedMassScale=0.05`; `enableCollision=false` |
| `Wheel_FrontRt` steer joint | `handleBars` | same | same | same |
| `handleBars` joint | root chassis | Locked / Locked / Locked | Limited / — / — | `axis=Y`, `secondaryAxis=X`; `angularXDrive spring=300 damper=30 maxForce=20`; connected anchor `(0,0.298,0.976)` |
| `SteeringWheel` joint | root chassis | Locked / Locked / Locked | Free / — / — | `axis=Y`; no drive (hands apply torque) |
| `Door FL/FR` | root chassis | Locked | Locked | angularXDrive damper=40 |
| `Trunk Upper` | root chassis | Locked | Locked | angularXDrive spring=500 damper=30 |

All suspension joints use `anchor=(0,0,0)`, `axis=X`, `secondaryAxis=Y`, `autoConfigureConnectedAnchor=true`, `projectionDistance=0.1`, `projectionAngle=180`, `massScale=1`, `breakForce=breakTorque=Infinity`. [local: Cindle bundle; exact serialized values]

> Steering geometry: the front wheel's steer joint has `connectedMassScale=0.05`, so the wheel resists steering much less than the chassis. The handlebar joint's low `maxForce=20` is deliberate: the player can turn the bar, and the bar drags the wheels through the steer joints. [INFERENCE from mass scales and drive forces]

### 1.5 Tuning across the real vehicle set

| Prefab | `maxSpeed` | `wheelRadius` | Chassis mass | Wheel mass | Front axle mass | Steering wheel mass |
|---|---:|---:|---:|---:|---:|---:|
| Cindle Cottle Coupe | 65 | 0.90 | 1060 | 20 | 20 | 18 |
| Sendal Sopper Sedan | 55 | 0.90 | 1300 | 20 | 20 | 18 |
| Pibble Pobble Pickup | 55 | 0.90 | 1270 | 20 | 20 | 18 |
| Suddle Sunder SUV | 45 | 0.90 | 1755 | 35 | 20 | 18 |
| Vindlevobble Van | 45 | 0.90 | 2100 | 35 | 20 | 18 |
| Gingle Guggle Go-Kart | 30 | 0.60 | 135 | 7 | 20 | 18 |

Wheel `Rigidbody` settings in the coupe: drag 0.12, angular drag 0.10 (front) / 0.07 (rear), interpolation None, collision detection Continuous (front/rear wheels). Chassis: drag 0.12, angular drag 0.5, interpolation None, collision detection Discrete. [local: six bundles in BaBaCorp.AssortedAutomobiles; values from UnityPy typetrees]

### 1.6 Runtime model (inferred, not decompiled)

The following is consistent with the fields and prefab but is **not** verified method-by-method because IL2CPP wrappers expose only native calls:

1. `Start()` caches the four wheel `Rigidbody`s from the joint components and creates `_steeringHinge` between `steeringWheel` and `frontAxle`.
2. `Update()` reads throttle/steer input, computes normalized speed from `mainBody.velocity` and `maxSpeed`, drives `frontAxle`'s joint (or applies torque to `steeringWheel`), applies force/torque to `mainBody`, and runs `MotorSFX.UpdateMotor(velocity, acceleration, loadPercent)`.
3. While `driverSeat.seated`, the chassis collider's material is `inSeatMaterial`; otherwise `outOfSeatMaterial`.
4. Each `CollisionStaySensor` reports `isGrounded`, `pressureKgs`, `skidMag`, `skidVelocity`; `UpdateSkid()` plays `skidPavement` at the wheel's local position when pressure and slip exceed thresholds.
5. `MotorSFX.StartMotor()` / `StopMotor()` are triggered on seat occupancy or throttle transitions.

[INFERENCE: Scripts/SLZ.Marrow/SLZ/Marrow/Atv.cs:72-82 + Seat.cs + CollisionStaySensor.cs + real prefab fields]

### 1.7 `Atv_WheelColliders` (legacy path)

`Il2CppSLZ.Vehicle.Atv_WheelColliders` is a separate `MonoBehaviour` in `Assembly-CSharp.dll`. It exposes Unity `WheelCollider` wheel entries and a parallel ConfigurableJoint block.

| Field / type | Purpose |
|---|---|
| `Wheel[] wheels` (`Wheel` has `WheelCollider collider`, `GameObject mesh`, `WheelType wheelType`) | PhysX wheel colliders + visual meshes. |
| `maxTorque`, `maxBrakeTorque`, `maxSteerAngle`, `downForce` | WheelCollider motor/brake/steer/downforce. |
| `speedUnit` (`Imperial`/`Metric`), `topSpeed`, `topReverseSpeed`, `centerOfMass` | HUD/limit setup. |
| `Accelerating`, `Deccelerating`, `Left`, `Right`, `HandBrake` | Runtime inputs. |
| `throttleGrip` (`Grip`), `wheel` (`InteractableHost`) | VR controls. |
| `frontLf/frontRt/backLf/backRt`, `steeringWheel`, `frontAxle`, `_steeringHinge`, `driverSeat`, `steeringLerpScale`, `use_keyboard` | The same joint-based controls as `Atv`. |
| `WheelType` enum | `FrontLeft`, `FrontRight`, `RearLeft`, `RearRight`. |

[game: Assembly-CSharp.dll → Il2CppSLZ.Vehicle.Atv_WheelColliders; src: ext SDK Extras/Assembly-CSharp/SLZ/Vehicle/Atv_WheelColliders.cs:7-135]

Do not mix it with `Atv`: the two types have different component contracts and different prefab hierarchies. Pick one per vehicle.

## 2. Vehicle authoring recipe

### Step 1 — chassis root

1. Create an empty root with a `Rigidbody` (mass 1000–2100 kg for cars; 135 kg for a kart), `MarrowEntity`, `MarrowBody`, `Poolee`, `InteractableHost`, `ImpactSFX`, and `ImpactProperties`.
2. Set chassis `drag≈0.12`, `angularDrag≈0.5`, `interpolation=None`, `collisionDetection=Discrete`.
3. Add a center-of-mass helper (`COM override` child) and assign it to `Rigidbody.centerOfMass`; the real prefab has one.
4. Keep the chassis collider on a child (`Col/...` in the real prefab), not on the root, so wheel colliders do not self-collide.

### Step 2 — wheels

For each wheel:

1. Empty `Wheel_FrontLf` / `Wheel_FrontRt` / `Wheel_RearLf` / `Wheel_RearRt` with `Rigidbody` (mass 20 kg car / 7 kg kart; drag 0.12; angular drag 0.10 front, 0.07 rear; collision detection Continuous).
2. Add a `SphereCollider` sized to `wheelRadius` (0.9 m car, 0.6 m kart).
3. Parent visual mesh and wheelcap under the wheel root.
4. Add a `CollisionStaySensor` and a `MarrowJoint` for every ConfigurableJoint on that wheel.
5. Add `RollingSFX` on one wheel; assign `mbWheels` to all four wheel `MarrowBody`s, `sourceObj` to the root, and the two loop clips.

### Step 3 — suspension joints

On each wheel root, add a `ConfigurableJoint`:

```
connectedBody   = chassis Rigidbody
anchor          = (0,0,0)
axis            = (1,0,0)
secondaryAxis   = (0,1,0)
autoConfigureConnectedAnchor = true
xMotion = Locked; yMotion = Limited; zMotion = Locked
linearLimit.limit = 0.05
targetPosition = (0,-0.03,0)
yDrive = { positionSpring 50000, positionDamper 1200, maximumForce 80000 }
angularX/YZ = Free on front, Locked on rear (rear angularXDrive damper 100, maxForce 2700)
swapBodies = true
connectedMassScale = 0.5
enableCollision = false
breakForce = breakTorque = Infinity
```

The exact values are from the coupe; SUVs/vans use the same spring/damper and only change masses. [local: Cindle bundle; inference that the pattern is shared]

### Step 4 — front axle, handlebars, steering wheel

1. `handleBars` Rigidbody (20 kg) with a ConfigurableJoint to the chassis: `axis=Y`, `secondaryAxis=X`, all linear locked, `angularX=Motion.Limited`, `angularXDrive = {300,30,20}`, connected anchor at the steering column.
2. `SteeringWheel` Rigidbody (18 kg) with a ConfigurableJoint to the chassis: `axis=Y`, all linear locked, `angularX=Free`.
3. On each front wheel, add a **second** ConfigurableJoint to `handleBars`: all linear Free, `angularX=Free`, `angularY/Z=Locked`, `connectedMassScale=0.05`, no drives. This is the steering coupling.
4. Assign `Atv.frontAxle = handleBars`, `Atv.steeringWheel = SteeringWheel`, and the four suspension joints to `frontLf/frontRt/backLf/backRt`.
5. Let `Atv` create `_steeringHinge` at runtime; do not serialize a duplicate.

> If you instead connect the front wheels directly to the chassis and rely on a visual steering wheel, the car will not steer physically. The double-joint front wheel is the defining feature of this rig.

### Step 5 — seat

1. Add a trigger `BoxCollider` and a `Seat` component on a `Seat` child.
2. Assign `seatRb` to the seat or chassis Rigidbody, `footLf`/`footRt` transforms, and bounds (`minSeatBounds`, `maxSeatBounds`).
3. Set ingress flags (`frontIngress`, `leftIngress`, `rightIngress`) and `blockUnseatAction` as needed.
4. `spineRom` is `(flexion, rotation, lateral flexion, extension)` in degrees/units used by the rig; leave defaults if unsure. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Seat.cs:47-48]
5. Assign `Atv.driverSeat` and the two physic materials. `inSeatMaterial` is usually a low-friction material; the real prefab uses `ZeroFriction` in seat and `JunkerSkis` out of seat. [local: Cindle bundle]

`Seat` methods the game calls: `IngressRig`, `EgressRig`, `TeleportRigToSeat`, `ToggleSeatLock`, `OnPlayerAbstractInput`, `OnPlayerPreSpine`, `OnPlayerPostSpine`, `OnBeingFixedUpdate`, `OnPlayerAfterFixedUpdate`, `OnPlayerPreArt`. Override them only in a code mod, not in a content prefab. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Seat.cs:202-262]

### Step 6 — sensors and audio

- One `CollisionStaySensor` per wheel. Do not put it on the chassis: `pressurePoint`, `pressureNormal`, and `skidVelocity` are expected in wheel space.
- `MotorSFX` on the chassis root. Fill `startMotor/stopMotor`, `idleLoop`, `velocityLoopStandardLoad`, `velocityLoopUnloaded`, `accelerationLoop`, `decelerationLoop`; set volumes/min distances and `minVelocityPitch`/`maxVelocityPitch`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/MotorSFX.cs:9-46]
- `Atv.skidPavement` is a loop clip. The game creates `_mapSkid` automatically; no AudioSource is serialized on `Atv`.

### Step 7 — crate/pallet

- Crate type: `crate-spawnable`; tag the crate `Vehicle`. Real pallet uses barcode `BaBaCorp.AssortedAutomobiles.Spawnable.CindleCottleCoupe`, `mainAsset` = prefab GUID, `tags: ["Vehicle"]`, and a `colliderBounds` block for preview/spawn placement. [local: BaBaCorp.AssortedAutomobiles.pallet.json]
- `colliderBounds` is authored data, not runtime collision: center/extents describe the whole vehicle for spawning/preview.
- Include a `PreviewMesh` packed asset if you want the spawn menu preview.
- If the vehicle is pooled, `Poolee` must be on the root and `ObjectDestructible`/`SpawnEvents` children will receive `OnPoolInitialize`/`OnPoolSpawn`.

## 3. Physics joint toolkit

### 3.1 `MarrowBody`

`MarrowBody` is the per-Rigidbody wrapper used by `MarrowEntity`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:14]

| Serialized field (private unless noted) | Type | Meaning |
|---|---|---|
| `_rigidbody` | `Rigidbody` | Body to manage; may be null for static bodies. |
| `_defaultRigidbodyInfo` | `RigidbodyInfo` | Snapshot used to restore mass/drag/constraints. |
| `_colliders` | `Collider[]` | Non-trigger colliders owned by this body. |
| `_triggers` | `Collider[]` | Trigger colliders owned by this body. |
| `_trackers` | `Tracker[]` | Tracker children (observer/being/entity layers). |
| `_bodiesToIgnore` | `MarrowBody[]` | Bodies whose collisions are ignored. |
| `_collidersToIgnore` | `Collider[]` | Extra colliders to ignore. |
| `_bounds` | `Bounds` | Baked local bounds used for culling. |
| `trackerSettings` (public) | `TrackerSettingsGroup` | Per-body tracker configuration. |
| `Entity` (public getter) | `MarrowEntity` | Owner entity. |
| `HasRigidbody`, `CenterOfMass`, `isCenterOfMassOverride` | public getters | Cached body state. |

`ValidateComponent()` does the editor wiring: finds/creates `InteractableHost` if grips exist, resolves `Entity` from itself or its parent, captures `RigidbodyInfo`, gathers colliders/triggers/trackers, generates a `Tracker` if none exist, and bakes bounds. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowBody.cs:398-490]

Runtime API: `TryGetRigidbody(out Rigidbody)`, `Pack(MarrowBody)`, `Unpack()`, `AddForce`, `AddTorque`, `IgnoreCollision`, `SetToDefaultConfig`. [game: Il2CppSLZ.Marrow.dll → Il2CppSLZ.Marrow.Interaction.MarrowBody]

`RigidbodyInfo` captures `mass`, `drag`, `angularDrag`, `useGravity`, `isKinematic`, `detectCollisions`, `interpolate`, `collisionDetection`, `constraints`, `centerOfMass`, `inertiaTensor`, `inertiaTensorRotation`, initial linear/angular velocity. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/RigidbodyInfo.cs:7-65]

### 3.2 `MarrowEntity`

`MarrowEntity` owns the body/joint graph and the pool lifecycle. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:18]

| Member | Type | Meaning |
|---|---|---|
| `Bodies` | `MarrowBody[]` | All bodies whose `Entity` is this. |
| `Joints` | `MarrowJoint[]` | All authored joints under this entity. |
| `AnchorBody` | `MarrowBody` | First body; used as the entity anchor. |
| `RuntimeJoints` | `IReadOnlyList<MarrowJoint>` | Joints created at runtime (e.g. Constrainer). |
| `Poolee` | `Poolee` | Pool owner, if any. |
| `ConnectedEntities` | `IReadOnlyList<MarrowEntity>` | Graph links through joints. |
| `IsHibernating`, `IsGhosting`, `IsCollidersEnabled`, `IsTriggersEnabled`, `IsTrackersEnabled`, `ScaleRatio` | runtime state | Culling/physics state. |

`ValidateComponent()` collects `MarrowBody`s, sets `_anchorBody` to the first, collects `MarrowJoint`s (calling `SetEntity`), binds `MarrowBehaviour`s, finds `Poolee`, and validates every `SpawnEvents`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:525-600]

Runtime API: `Teleport`, `SetActive`, `Hibernate`, `Ghost`, `Pack/Unpack`, `EnableColliders/Triggers/Trackers`, `AddForce/AddTorque`, `IgnoreCollision`, `Despawn`, `OnPoolInitialize/Spawn/DeInitialize`. [game: Il2CppSLZ.Marrow.dll → Il2CppSLZ.Marrow.Interaction.MarrowEntity]

### 3.3 `MarrowJoint`

`MarrowJoint` is the authoring wrapper around one `ConfigurableJoint`. It stores both bodies, the joint, the owning entity, and a serialized copy of the joint's default configuration. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/MarrowJoint.cs:16-40]

| Field | Type | Meaning |
|---|---|---|
| `_bodyA` | `MarrowBody` | Local body (the body on this GameObject). |
| `_bodyB` | `MarrowBody` | Connected body (from `ConfigurableJoint.connectedBody`). |
| `_configurableJoint` | `ConfigurableJoint` | The joint to manage. |
| `_entity` | `MarrowEntity` | Owning entity. |
| `_defaultConfigJointInfo` | `ConfigurableJointInfo` | Serialized snapshot for restore. |
| `_jointSpace` | `SimpleTransform` | Cached joint-space transform. |
| `_disableJointInfo` | `DisabledJointInfo` | Saved state while the joint is disabled. |
| `_jointBreakActions`, `_jointDestroyActions` | `List<Action<MarrowJoint>>` | Callbacks. |

`ValidateComponent()` (editor) requires `_configurableJoint`; it fills `_bodyA` from the same GameObject's `MarrowBody`, `_bodyB` from `connectedBody.GetComponent<MarrowBody>()`, and copies the joint into `_defaultConfigJointInfo`. If no joint is assigned, it destroys the component. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/MarrowJoint.cs:335-363]

Runtime API highlights:

| Method | Effect |
|---|---|
| `CreateJoint(ConfigurableJointInfo, MarrowBody, MarrowBody)` | Builds/configures a joint at runtime. |
| `Destroy()` | Destroys the joint and fires destroy callbacks. |
| `TryGetConfigurableJoint(out ConfigurableJoint)` | Safe access. |
| `SetToDefaultConfig()` / `SetFromDefaultConfig()` | Restore/snapshot. |
| `FreeAllConstraints()` | Sets all motions free and zeroes drives. |
| `SetJointLimitsAll(float linearLimit, Vector4 angularLimits)` | Bulk limit set. |
| `SetX/Y/ZDrive(springMult, damperMult, maxForceMult)` | Multiplies the base drive. |
| `SetAngularX/YZ/SlerpDrive(...)` | Multiplies angular base drives. |
| `SetX/Y/ZDriveBase(spring, damper, maxForce)` | Replaces the base drive. |
| `RegisterOnBreakEvent` / `RegisterOnDestroyEvent` | Callback registration. |

`SetXDrive` etc. compute `driveBase * multiplier`; `Set*DriveBase` replaces the base. `FreeAllConstraints` is the safe "ragdoll this joint" call. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/MarrowJoint.cs:181-318]

`DisabledJointInfo` saves the six motions and six drives plus the attached body, then restores them or clears the joint. Use it when you need to temporarily disable a joint without losing tuning. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/DisabledJointInfo.cs:8-46]

### 3.4 `ConfigurableJointInfo` and the `*Ext` types

`ConfigurableJointInfo` is a serializable mirror of a ConfigurableJoint with `JointDriveExt`, `SoftJointLimitExt`, `SoftJointLimitSpringExt`, and `JointProjectionModeExt` substituted for Unity structs. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/ConfigurableJointInfo.cs:7-91]

| Type | Fields |
|---|---|
| `JointDriveExt` | `positionSpring`, `positionDamper`, `maximumForce`; ctor from `JointDrive`; `ToUnityJointDrive()`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/JointDriveExt.cs:7-26] |
| `SoftJointLimitExt` | `limit`, `bounciness`, `contactDistance`; ctor from `SoftJointLimit`; `ToUnitySoftJointLimit()`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/SoftJointLimitExt.cs:7-26] |
| `JointProjectionModeExt` | `None=0`, `PositionAndRotation=1`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/JointProjectionModeExt.cs:6-9] |

`ConfigurableJointInfo.CopyFrom(ConfigurableJoint)` is a **lossy editor utility**, not a perfect round-trip. Known defects in the Extended 1.2.1 source:

- `enablePreprocessing = joint.enableCollision` — copies the wrong field. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/ConfigurableJointInfo.cs:108]
- `xDriveExt = new JointDriveExt(joint.zDrive)` — copies Z into X. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/ConfigurableJointInfo.cs:129]
- `rotationDriveMode = (RotationDriveMode)(int)joint.projectionMode` — reads projection mode as rotation drive mode. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/ConfigurableJointInfo.cs:117]

`CopyTo` has an empty body in the authoring facade, so do not rely on `ConfigurableJointInfo` to push values back in-editor. Use it as a data container; write the joint fields directly or use `MarrowJoint` methods. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/ConfigurableJointInfo.cs:93-95]

### 3.5 `ConfigurableJointExtensions`

Static helpers that convert world/local targets into ConfigurableJoint space. [src: Scripts/SLZ.Marrow/SLZ/Marrow/ConfigurableJointExtensions.cs:6]

| Method | Use |
|---|---|
| `GetJointSpace()` | Joint-space rotation from axis/secondary axis. |
| `SetTargetPositionLocal(Vector3, Quaternion, Quaternion startLocalRotation[, Quaternion worldToJointSpace])` | Drive a joint's target position/rotation in local space. |
| `SetTargetRotationLocal(Quaternion, Quaternion startLocalRotation[, Quaternion worldToJointSpace])` | Rotational target in local space. |
| `SetTargetRotation(Quaternion targetWorldRotation, Quaternion startWorldRotation[, Quaternion worldToJointSpace])` | World-space rotational target. |
| `SetTargetRotationAndAngVelocityLocal(...)` | Rotation + angular velocity feed-forward. |
| `CalculateAngVelocity(Quaternion start, Quaternion end, float deltaTime)` | Angular velocity helper. |
| `SetupAsCharacterJoint()` | Applies a standard character-joint configuration. |
| `GetAxisInWorld()`, `GetSecondaryAxisInWorld()`, `GetConnectedAnchorInWorld()` | World-space joint axes/anchor. |
| `GetTwistInDegrees(...)`, `GetTwistInLimitPercent(...)`, `GetSwingInDegrees(...)`, `GetSwingInLimitPercent(...)` | Joint-angle readback. |

These are the functions to use for procedural joint targets (doors, turrets, suspension compression, hand targets) instead of hand-rolling quaternion conjugation.

### 3.6 `CylinderConstraintJoint`

A plain C# helper (not a MonoBehaviour) that creates and updates a ConfigurableJoint with Coulomb-style friction. [src: Scripts/SLZ.Marrow/SLZ/Marrow/CylinderConstraintJoint.cs:5]

| Member | Type | Meaning |
|---|---|---|
| `hasXFriction`, `hasYFriction`, `hasZFriction` | `bool` | Enable per-axis linear friction. |
| `hasAngularXFriction`, `hasAngularYZFriction` | `bool` | Enable angular friction. |
| `Create(Rigidbody body, Rigidbody connectedBody = null, bool swapBodies = false, Vector3 axis = default, Vector3 secondaryAxis = default, float linearLimit = 0, float xAngLimit = 0, float yzAngLimit = 0)` | Builds the joint. |
| `SetNormalForce(float)`, `SetBreakForce(float)`, `SetStaticCoefficient(float)`, `SetKineticCoefficient(float)` | Friction/strength. |
| `SetAnchor(Vector3)`, `SetConnectedAnchor(Vector3)` | Anchors. |
| `SetTargetRotation(Quaternion)`, `SetTargetPosition(Vector3)` | Targets. |
| `UpdateBeforeSolve()` | Refreshes friction drives; call each FixedUpdate. |
| `Destroy()`, `Draw()` | Cleanup/gizmos. |

Constants: max drive spring `1e10`, max dampen `1e8`, position threshold `0.005` (squared `2.5e-5`), rotation dot thresholds `0.9999999`/`0.9999985`/`0.9961947`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/CylinderConstraintJoint.cs:7-19]

Use it for sliding/friction joints (drawers, pistons, rotating knobs) where you want stick-slip behavior without writing a custom solver.

### 3.7 `HandJointConfiguration`

A serializable copy of a hand joint's full configuration, used by the hand/grab system. [src: Scripts/SLZ.Marrow/SLZ/Marrow/HandJointConfiguration.cs:5]

Fields mirror `ConfigurableJoint`: `connectedBody`, `axis`, `anchor`, `connectedAnchor`, `autoConfigureConnectedAnchor`, `breakForce`, `breakTorque`, `enableCollision`, `enablePreprocessing`, `currentForce`, `currentTorque`, `massScale`, `connectedMassScale`, `projectionAngle`, `projectionDistance`, `projectionMode`, `slerpDrive`, `angularYZDrive`, `angularXDrive`, `rotationDriveMode`, `targetAngularVelocity`, `targetRotation`, `z/y/xDrive`, `targetVelocity`, `targetPosition`, `angularZ/Y/highAngularX/lowAngularX/linearLimit`, `angularYZ/X/linearLimitSpring`, `angularZ/Y/XMotion`, `z/y/xMotion`, `secondaryAxis`, `configuredInWorldSpace`, `swapBodies`, and `joint` reference. [src: Scripts/SLZ.Marrow/SLZ/Marrow/HandJointConfiguration.cs:7-100]

Methods: `ApplyConfiguration(ConfigurableJoint)`, `LockConfiguration`, `FreeConfiguration`, `ApplyConfiguration(Quaternion localRotation, ConfigurableJoint)`, `CopyConfiguration`, `SleepDrives(ConfigurableJoint, Rigidbody)`, `WakeupDrives(...)`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/HandJointConfiguration.cs:101-129]

### 3.8 `SplineJoint` (spline-following joint)

`SplineJoint` is a `MonoBehaviour` with `[RequireComponent(typeof(Rigidbody))]`; it creates ConfigurableJoints that keep a body on a `PolyLine` spline. It uses `Unity.Mathematics` and `UnityEngine.Splines`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/SplineJoint.cs:14-20]

| Serialized field | Type | Meaning |
|---|---|---|
| `_contactCount` | `ContactCount` | `One=1`, `Two=2`, `Four=4`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/ContactCount.cs:3-8] |
| `_axis` | `Vector3` | Primary orientation axis (default forward). |
| `_secondaryAxis` | `Vector3` | Secondary orientation axis (default up). |
| `_size` | `Vector2` | Contact footprint: `x` = width (right), `y` = length (front). |
| `_anchor` | `Vector3` | Local contact origin. |
| `_linearXDriveSpeed` | `float` | Linear X drive speed. |
| `_linearXDrive` | `DampenContactDrive` | `positionDamper`, `maximumForce`. |
| `_angularXMotion` | `ConfigurableJointMotion` | Twist motion; default `Locked`. |
| `_angularXMinLimit`, `_angularXMaxLimit` | `float` | −177..177. |
| `_angularXDriveSpeed` | `float` | Twist drive speed. |
| `_angularXDrive` | `SpringContactDrive` | spring/damper/maxForce. |
| `_linearYZMotion` | `SplineJointMotion` | `Locked` / `Limited`. |
| `_linearYZLimit` | `SoftSplineJointLimit` | `limit`, `bounciness`, `contactDistance`. |
| `_linearYZDrive` | `SpringContactDrive` | spring/damper/maxForce. |
| `_angularYZMotion` | `ConfigurableJointMotion` | Swing motion; default `Locked`. |
| `_angularYZLimit` | `float` | 0..177. |
| `_angularYZDrive` | `SpringContactDrive` | spring/damper/maxForce. |
| `_rigidbody` | `Rigidbody` | Body to constrain; auto-filled in `Reset()`. |
| `polyLine` | `PolyLine` | Spline source. |

`ContactCount` semantics (from the gizmo and placement code):

- **One**: a single contact at `_anchor`; body orientation follows the spline tangent/up. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/SplineJoint.cs:230-251]
- **Two**: front/back contacts separated by `_size.y`; the body's forward vector is the chord between the two nearest spline points. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/SplineJoint.cs:253-278]
- **Four**: front/back plus left/right contacts using `_size.x`; used for wide platforms/vehicles. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/SplineJoint.cs:253-278,306-329]

`PlaceOnSpline()` is a real editor helper: it finds the nearest spline point, evaluates position/tangent/up, synthesizes a rotation, and sets the Rigidbody's position/rotation. The inspector exposes a **Place On Spline** button. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/SplineJoint.cs:230-280,334-349]

Drive setters (`SetAngularXDriveSpeed`, `SetLinearXDriveSpeed`, `SetYZDrive*`, etc.) are hollow in the Extended facade: they log `Hollowed Method:` and throw `NotImplementedException`. Do not call them in editor scripts; the runtime game type implements them. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/SplineJoint.cs:106-174]

`PolyLine`:

- Requires a `SplineContainer`, exposes `SplineContainer`, and stores baked `PolyLineData` (`segmentResolution`, `polyVerts`, `totalDistance`). [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/PolyLine.cs:12-30; Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/PolyLineData.cs:7-42]
- `PolyLineInspector` bakes at Millimeter/Centimeter/Decimeter/Meter resolution. Bake before using `SplineJoint`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/PolyLine.cs:101-193]
- Query API: `GetNearestPoint`, `GetPointAtLinearDistance`, `GetNearestPointFromIndex`, `IsACappedIndex`, `GetPointAtIndex`, `Mod`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/PolyLine.cs:36-82]

`Contact` is the internal per-contact ConfigurableJoint wrapper: it creates a joint with twist/swing limits, stores the start rotation and world-to-joint-space, and exposes `LimitDirection`/`FreeDirection`, `SwingTwistSpringStabilization`, `SetAngularXDrive*`, `SetLinearYZDrive*`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Interaction/Contact.cs:7-117]

Use `SplineJoint` for cable cars, hanging hoses, conveyor-mounted props, or any body that must slide along an authored spline with spring limits. Use `MarrowJoint` for ordinary hinge/fixed joints.

## 4. Destruction

### 4.1 `ObjectDestructible` fields

`ObjectDestructible : SpawnEvents, IAttackReceiver`; all gameplay fields are public and serialized. [src: Scripts/SLZ.Marrow/SLZ/Marrow/ObjectDestructible.cs:15-125]

| Field | Type | Meaning |
|---|---|---|
| `lootTable` | `LootTableData` | Optional loot rolled on destruction. |
| `OnLootSpawn` | `DestructableLootSpawnEvent` | UnityEvent `(ObjectDestructible, Spawnable, GameObject)`. |
| `spawnTarget` | `Transform` | Optional loot spawn point. |
| `minVelocityDeltaSqr` | `float` | Squared relative-velocity floor for impact damage. |
| `damageFromImpact` | `bool` | Enable collision damage. |
| `spawnFragments` | `SpawnFragmentArray[]` | Fragment groups to spawn. |
| `CustomFragmentObjects` | `GameObject[]` | Pre-authored fragment objects (activated instead of spawned prefabs). |
| `maxHealth` | `float` | Total HP. |
| `reqHitCount` | `int` | Hits required before damage applies; 1 = default. |
| `perBloodied` | `float` (0–1) | Bloodied/damage-effect threshold percentage. |
| `explosiveForceOnDestruct` | `float` | Explosive impulse applied to fragments. |
| `damageFromAttack` | `bool` | Enable melee/attack damage. |
| `attackMod` | `float` | Global attack-damage multiplier. |
| `attackType` | `AttackType` flags | Attack types this object accepts. `Piercing=1`, `Blunt=2`, `Fire=8`, `Slicing=0x10`, `Stabbing=0x20`, `None=0x40`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/AttackType.cs:6-14] |
| `modTypeDamage` | `float` | Multiplier when `AttackType` matches. |
| `colCrit` | `Collider[]` | Critical-hit colliders. |
| `modCrit` | `float` | Critical-hit modifier percent. |
| `modImpact` | `float` | Collision-damage multiplier. |
| `thrImpact` | `float` | Impact magnitude threshold (`FormerlySerializedAs("thrNewtons")`). |
| `feetDamageMult` | `float` | Multiplier for feet-layer hits. |
| `_impactSfx` | `ImpactSFX` (private) | Audio hook. |
| `OnDestruction` | `Action<ObjectDestructible>` | C# destruction callback. |
| `OnDestruct` | `UnityEvent` | Inspector destruction event. |
| `OnStatDestruction` | `static event Action<ObjectDestructible>` | Global statistics event. |
| `BlasterTint` | `Color` | Tint applied to fragment blasters. |
| `blasterDustSpawnable`, `impactSmokerSpawnable`, `breakEffectSpawnable` | `Spawnable` (private) | Break/dust/smoke effects. |
| `blasterScale`, `BlasterPosition` | `Vector3` (private) | Deprecated blaster placement. |

Runtime methods: `GetRigidBody()`, `OnPoolInitialize()`, `DestroyNoDebris()`, `SendDamage(float)`, `ReceiveAttack(Attack)`, private `OnCollisionEnter`, `OnSignificantCollision`, `TakeDamage(Vector3 normal, float damage, bool crit = false, AttackType attackType = AttackType.None)`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/ObjectDestructible.cs:141-188]

### 4.2 Damage flow

The method set is verified from the authoring facade and the game type; the exact state transitions below are **inferred** from field names and method names, not read from IL bodies.

1. `Awake()` caches `Rigidbody`, `ImpactSFX`, and the feet layer. `OnPoolInitialize()` exists as the pool hook and is the natural place to reset `_health`, `_hits`, `_bloodied`, `_isDead`, and fragment buffers; the facade body is empty. [src: Scripts/SLZ.Marrow/SLZ/Marrow/ObjectDestructible.cs:141-168] [INFERENCE]
2. `OnCollisionEnter` ignores collisions below `minVelocityDeltaSqr`, computes impact impulse/relative velocity, and calls `OnSignificantCollision`. If `damageFromImpact`, damage = `(impact - thrImpact) * modImpact`, gated by `thrImpact`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/ObjectDestructible.cs:30-80,154-168] [INFERENCE]
3. `ReceiveAttack(Attack)` checks `damageFromAttack`, `attackType` flags, `attackMod`, `modTypeDamage`, critical collider (`colCrit`), and `modCrit`, then calls `TakeDamage`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/ObjectDestructible.cs:182-184] [INFERENCE for the checks]
4. `TakeDamage` subtracts health, increments `_hits`, triggers bloodied effects at `perBloodied`, and when `_health <= 0` or `_hits >= reqHitCount` runs destruction. `feetDamageMult` applies when the hit collider is on the feet layer. [INFERENCE from fields/method names]
5. Destruction spawns `spawnFragments` groups, activates `CustomFragmentObjects`, rolls `lootTable`, applies `explosiveForceOnDestruct`, fires `OnDestruction`, `OnDestruct`, and `OnStatDestruction`, plays `ImpactSFX.DestructionEvent`, and despawns the pooled object. [INFERENCE from fields and game method names]

`DestroyNoDebris()` is the "destroy without fragment prefabs" path. The game class contains a `GameObject` callback (`_DestroyNoDebris_b__0(GameObject go)`), which is consistent with a residual effect/loot spawn; the exact action is native. [game: Il2CppSLZ.Marrow.dll → ObjectDestructible+<>c__DisplayClass52_0] [INFERENCE]

Real tuning examples:

| Prefab | `maxHealth` | `reqHitCount` | `thrImpact` | `modImpact` | `attackMod` | `modTypeDamage` | `attackType` | `explosiveForceOnDestruct` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Battery Acid Glass | 4 | 1 | 4 | 1.0 | 1.5 | 2.0 | 48 (`Slicing` + `Stabbing`) | 0.6 |
| Fuel Tank | 6 | 1 | 10 | 0.1 | 2.0 | 2.0 | -1 (all flags) | 3000 |

[local: BaBaCorp.MiscExplosiveDevices/.../batteryacidglass.bundle and fueltank.bundle]

### 4.3 Fragments

`SpawnFragmentArray` is a `MonoBehaviour` placed as a child of the destructible. [src: Scripts/SLZ.Marrow/SLZ/Marrow/SpawnFragmentArray.cs:8]

| Field | Type | Meaning |
|---|---|---|
| `massPercentage` | `float` | Fraction of parent mass represented by this fragment group. |
| `fragmentCount` | `int` | Number of fragments to spawn. |
| `fragmentMaterial` | `Material` | Override material; otherwise fragment material. |
| `applicator` | `TextureArrayApplicator` | Texture-array painter for the fragment. |
| `applicatorTextureIndex`, `applicatorTextureIndex2` | `int` | Texture indices. |
| `applicatorColor` | `Color` | Paint color. |
| `overrideBlasterTint` | `bool` | Use a custom blaster tint. |
| `blasterTintOverrideColor` | `Color` (private serialized) | Tint value. |
| `fragmentSFXCount` | `int` | Number of fragments that get SFX. |
| `isRandom` | `bool` | Randomize fragment selection. |
| `fragmentSpawnPoints` | `Transform[]` | Explicit spawn positions. |
| `overrideAngularVelocityRb` | `Rigidbody` | Use this body's angular velocity for fragments. |
| `fragmentCrates` | `SpawnableCrateReference[]` | Pooled fragment prefabs. |
| `fragmentSpawnPolicy` | `SpawnPolicyData` | Pool policy for fragments. |

`Spawn(Rigidbody parentRB, Vector3 velocity, Vector3 angularVelocity, Vector3 worldCenter, float explosiveForce)` is the runtime entry point. [src: Scripts/SLZ.Marrow/SLZ/Marrow/SpawnFragmentArray.cs:62]

Real fuel-tank setup: `massPercentage=1.0`, `fragmentCount=5`, `isRandom=false`, `fragmentSFXCount=0`, 8 `fragmentCrates` (`TankPiece1`..`TankPiece8`), 8 spawn points, policy `groupByCrate=true`, `maxSize=3`, `mode=REUSEOLDEST`, `skipDisable=false`. [local: fueltank.bundle]

Fragment prefabs should carry `SpawnFragment` if they need material tinting, physics propagation, or sound:

| `SpawnFragment` member | Meaning |
|---|---|
| `_sfx` (`ImpactSFX`) | Fragment impact audio. |
| `_renderer` (`Renderer[]`) | Renderers to recolor. |
| `_ObjectDestructible` | Nested destructible (fragment can break again). |
| `UpdateFragmentPhysics(velocity?, angularVelocity?, mass?, worldCenter?, explosiveForce?)` | Applies inherited motion. |
| `SetMaterial(Material)`, `OverrideBlasterTint(Color)`, `EnableSound(float pitchMultiplier=1f)`, `getObjDest()` | Material/tint/audio helpers. |

[src: Scripts/SLZ.Marrow/SLZ/Marrow/SpawnFragment.cs:8-45]

### 4.4 Loot

| Type | Fields / API | Use |
|---|---|---|
| `LootTableData` | `LootItem[] items`, `GetLootItem()` | Weighted loot table asset (`CreateAssetMenu > Variables/LootTable`). [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/LootTableData.cs:8-17] |
| `LootItem` | `float percentage` (0–100), `Spawnable spawnable` | One entry. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/LootItem.cs:7-13] |
| `Spawnable` | `SpawnableCrateReference crateRef`, `SpawnPolicyData policyData`, `IsValid()` | Crate + pool policy. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:8-19] |
| `DestructableLootSpawnEvent` | `UnityEvent<ObjectDestructible, Spawnable, GameObject>` | Inspector event for loot spawn. [src: Scripts/SLZ.Marrow/SLZ/Marrow/DestructableLootSpawnEvent.cs:9] |
| `ObjectDestructibleDecorator` | `LootTableData lootTable`, `OnSpawn(GameObject go)` | Spawn-time loot override; requires `SpawnDecorator`/`CrateSpawner`. [game: Assembly-CSharp.dll → Il2CppSLZ.Bonelab.ObjectDestructibleDecorator] |

If `lootTable` is null, the game uses `_defaultLootTable` (private, likely resolved from the crate/default). Assign it explicitly for predictability. [INFERENCE from `_defaultLootTable` field, ObjectDestructible.cs:22]

### 4.5 `ImpactSFX`

`ImpactSFX` is the shared audio component for impacts, destruction, and joint breaks. [src: Scripts/SLZ.Marrow/SLZ/Marrow/ImpactSFX.cs:10]

Fields: `impactSoft[]`, `impactHard[]`, `destruction[]`, `jointBreak[]`, `altImpactColliders[]`, `altImpact[]`, `pitchMod`, `bluntAttack`, `bluntDamageMult`, `minVelocity`, `velocityClipSplit`, `jointBreakVolume`, `manager`, private `_host`/`_rb`/`_mapImpact`, and `Action<Collision,float> OnSignificantCollision`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/ImpactSFX.cs:12-59]

`ObjectDestructible._impactSfx` is typically the same component; `OnSignificantCollision` is how the destructible hears impacts. [INFERENCE from field and event]

### 4.6 Destructible prefab recipe

1. Root: `Rigidbody` + `MarrowBody` + `Poolee` + `ObjectDestructible` (or a child with `MarrowBody`). `ObjectDestructible` extends `SpawnEvents`, so it must be under a `Poolee`.
2. Set `maxHealth`, `reqHitCount=1`, `damageFromImpact=true`, `damageFromAttack=true`, `thrImpact`, `modImpact`, `attackMod`, `attackType` flags.
3. Add `ImpactSFX` and assign it to `_impactSfx` (private serialized; use the inspector or `GetRigidBody` context menu).
4. Add one or more `SpawnFragmentArray` children. For each: set `fragmentCount`, `massPercentage`, `fragmentCrates`, `fragmentSpawnPoints`, `fragmentSpawnPolicy`, and optional material/tint.
5. Author fragment prefabs with `Rigidbody`, collider, `Poolee`, and `SpawnFragment` if they need physics/audio/material behavior.
6. Optional: assign `lootTable`, `spawnTarget`, `OnLootSpawn`, `CustomFragmentObjects`, `explosiveForceOnDestruct`.
7. Add `ImpactProperties` with a `SurfaceDataCard` for correct collision material/decals.
8. Pack the crate as `crate-spawnable`; the fragments are separate `crate-spawnable` assets referenced by barcode. The real fuel tank's fragment crates are `BaBaCorp.MiscExplosiveDevices.Spawnable.TankPiece1..8`.

### 4.7 Pooling contract

- `ObjectDestructible` inherits `OnPoolInitialize`, `OnPoolSpawn`, `OnPoolDeInitialize`, and `Despawn` from `SpawnEvents`; `Poolee` calls these. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:8-41]
- `Poolee` exposes `SpawnableCrate`, `ID`, `IsInPool`, `OnSpawnDelegate`, `OnDespawnDelegate`, `OnRecycleDelegate`, and `Despawn()`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Poolee.cs:11-117]
- Fragment spawning uses `SpawnPolicyData`: `groupByCrate`, `maxSize`, `mode` (`GROW`, `REUSEOLDEST`, `REUSENEWEST`, `REUSENONE`), `skipDisable`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:8-27]
- Do not manually `Instantiate` fragments if you want pooling; use `SpawnableCrateReference` + `SpawnPolicyData` so `Poolee` can recycle them.

## 5. Ballistics, impact surfaces, props

### 5.1 `BallisticPassthrough`

`BallisticPassthrough` is a `MonoBehaviour` with one serialized flag and two members. [src: Scripts/SLZ.Marrow/SLZ/Marrow/BallisticPassthrough.cs:5-14]

| Member | Type | Meaning |
|---|---|---|
| `isPassthrough` | `bool` | Marks the collider as pass-through for ballistics. |
| `Normal` | `Vector3` property | Surface normal override used by the ballistic evaluator. |
| `Evaluate(RaycastHit hit)` | `bool` | Returns whether the hit should be treated as passthrough. |

Usage: add it to a collider that bullets should ignore (grass, chain-link, thin cloth, water surface), then in a ballistic raycast loop call `hit.collider.GetComponent<BallisticPassthrough>()?.Evaluate(hit) == true` before applying damage. The exact predicate inside `Evaluate` is native; `isPassthrough` and `Normal` are the knobs. [INFERENCE from the public surface and field names; game type is `Il2CppSLZ.Marrow.BallisticPassthrough`]

### 5.2 `ImpactProperties` and `SurfaceDataCard`

`ImpactProperties` is the per-collider surface descriptor. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19]

| Field | Type | Meaning |
|---|---|---|
| `_surfaceDataCard` | `DataCardReference<SurfaceDataCard>` | Surface data asset. |
| `SurfaceDataCard` | public getter/setter | Same reference for code. |
| `decalType` | `DecalType` (`None=-1`, `Collider=0`) | Decal projection mode. |

Editor behavior: when the card changes, `ApplyPhysMatsRecursive` walks the hierarchy and assigns `PhysicsMaterial` for dynamic bodies or `PhysicsMaterialStatic` for static bodies, skipping triggers, nested `ImpactProperties`, nested `Rigidbody`s, and tracker layers. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:41-71]

`SurfaceDataCard` (official SDK 1.2.0) fields: `PenetrationResistance` (0.001–1, default 0.9), `megaPascal` (default 100), `PhysicsMaterial`, `PhysicsMaterialStatic`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:10-23]

The game runtime `ImpactProperties` adds private `_isSetup`, `surfaceData`, `megaPascalModifier`, `_isSurfaceDataLoaded`, `_cachedSurfaceData` and async setup (`_SetupSurfaceData_d__20`). Those are not authorable fields; use the surface card. [game: Il2CppSLZ.Marrow.dll → Il2CppSLZ.Marrow.ImpactProperties]

### 5.3 `PropSpawner`

`PropSpawner` (namespace `PuppetMasta`, game `Assembly-CSharp.dll`; copied in Extended's SDK Extras) attaches a spawned prop to an NPC/avatar body with a ConfigurableJoint. [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/PropSpawner.cs:12]

| Field | Type | Meaning |
|---|---|---|
| `propRb` | `Rigidbody` (hidden) | Spawned prop body. |
| `attachRb` | `Rigidbody` | Body to attach to (head/hand). |
| `ignoreColliders` | `Collider[]` | Colliders ignored between prop and host. |
| `localPosOffset`, `localRotOffset` | `Vector3` | Spawn offsets. |
| `anchorFix` | `Vector3` | Joint anchor correction. |
| `headSpawnable`, `altHeadSpawnable` | `Spawnable` | Prop prefabs. |
| `isAltObj` | `bool` | Use alternate spawnable. |
| `spawnOnEnable` | `bool` | Spawn automatically. |
| `despawnDetachedProp` | `bool` | Despawn when the joint breaks/detaches. |
| `_hasBeenSpawnedOnce` (hidden) | `bool` | One-shot guard. |
| private `_faceJoint`, `_propPoolee`, `_poolee`, `breakDistance`, `linearLimit`, `cbPos`, `anchorPos` | | Joint/limit state. |

Methods: `OnSpawn(GameObject)`, `OnDespawn(GameObject)`, `OnPropDespawn(GameObject)`, `FixedUpdate()`, `SpawnHatJoint()` (async UniTaskVoid), `SetupFaceJoint(GameObject)`, `IgnoreCollisions`. [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/PuppetMasta/PropSpawner.cs:91-131]

`SpawnHatJoint` waits for the pool spawn, creates a ConfigurableJoint between `propRb` and `attachRb`, sets `breakDistance`/`linearLimit`, and wires `OnDespawn`/`OnPropDespawn` for cleanup. Use it for hats, glasses, masks, and head props on puppets. [INFERENCE from fields/method names and the async pool await]

### 5.4 `Poolee`, `SpawnEvents`, and spawn policy

| Type | Key members |
|---|---|
| `Poolee` | `SpawnableCrate`, `ID`, `IsInPool`, `Despawn()`, `RegisterPoolable`, `DeregisterPoolable`, `OnSpawnDelegate`, `OnDespawnDelegate`, `OnRecycleDelegate`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Poolee.cs:11-117] |
| `SpawnEvents` | `_poolee`, `ID`, `IsDespawned`, `Despawn()`, `OnPoolInitialize`, `OnPoolSpawn`, `OnPoolDeInitialize`, `ValidateComponent()`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:8-41] |
| `SpawnPolicyData` | `groupByCrate`, `maxSize`, `mode`, `skipDisable`. [src: Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:8-27] |

`MarrowEntity` exposes public `OnPoolInitialize`, `OnPoolSpawn`, `OnPoolDeInitialize`, and `Despawn` methods and forwards pool events to its bodies/joints, so a spawned vehicle or destructible can reset physics state on recycle. It is declared `ITaggable`, not `IPoolable`, so callers should not assume interface dispatch. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowEntity.cs:18][game: Il2CppSLZ.Marrow.dll → Il2CppSLZ.Marrow.Interaction.MarrowEntity]

## 6. Failure table

| Symptom | Likely cause | Fix |
|---|---|---|
| Vehicle spawns but does not move | `mainBody`/wheel joints unassigned, or suspension joints connect to the wrong body | Assign all four `Atv` joints; verify each joint's `connectedBody` is `mainBody`; front steer joint must connect to `frontAxle`. |
| Vehicle drifts / pulls to one side | mismatched wheel masses, collider offsets, or `targetPosition.y`/spring values left/right | Mirror wheel masses and suspension values exactly; compare left/right `connectedAnchor`. |
| Vehicle jitters or explodes on spawn | overlapping wheel/chassis colliders, `enableCollision` on suspension, or excessive drive force | Move chassis colliders to a child, set suspension `enableCollision=false`, reduce `yDrive.maximumForce`/spring. |
| No steering | missing second front-wheel joint to `handleBars`, or `frontAxle` not assigned | Add the steer joint (free linear, angularX free, angularY/Z locked) and assign `Atv.frontAxle`. |
| Steering wheel spins but wheels do not | `_steeringHinge` missing or `Atv` not on the root | Let `Atv.Start()` create the hinge; confirm the component is enabled. |
| Wheels sink through floor | `SphereCollider` radius wrong, or wheel body is not at the visual wheel center | Match collider radius to `wheelRadius`; center the wheel root on the axle. |
| Skid audio never plays | sensors not on wheels, or `skidPavement` empty | Put one `CollisionStaySensor` per wheel; assign the clip; check `pressureKgs`/`skidMag` in play mode. |
| Motor audio stuck on idle | `MotorSFX.UpdateMotor` not called, or `driverSeat` unassigned | Assign `driverSeat` and `motorSfx`; verify seat ingress returns `seated=true`. |
| Vehicle cannot be entered | `Seat` trigger missing/too small, or `Seat.seatRb` unassigned | Add a trigger `BoxCollider`; set bounds and `seatRb`. |
| Destructible never breaks from bullets | `damageFromAttack=false`, `attackType` mismatch, or collider lacks `ImpactProperties` | Enable attack damage; set `attackType` flags (e.g. `Piercing|Blunt`); add `ImpactProperties`. |
| Destructible breaks instantly | `maxHealth` too low, `thrImpact` too low, or `modImpact` too high | Raise HP/threshold, lower multiplier; test with a known mass/velocity. |
| Fragments do not spawn | `spawnFragments` empty, fragment crates invalid, or no `Poolee` on fragment prefabs | Add a `SpawnFragmentArray`; assign `fragmentCrates`; ensure each fragment prefab has `Poolee`. |
| Fragments spawn at origin | `fragmentSpawnPoints` empty and `spawnTarget` unset | Add spawn-point transforms; assign `spawnTarget`. |
| Loot never appears | `lootTable` null, percentages sum to 0, or `spawnTarget` invalid | Assign a `LootTableData`; give items non-zero percentages; set a spawn target. |
| `MarrowJoint` does nothing | component not validated; `_configurableJoint` null → it self-destructs in editor | Assign the ConfigurableJoint and click **Validate**. |
| `MarrowEntity` loses bodies/joints | hierarchy changed after validation | Re-run **Validate** on the entity; it rebuilds `Bodies`, `Joints`, `AnchorBody`. |
| `SplineJoint` body snaps to origin | `polyLine` unassigned or not baked | Assign a `PolyLine` and bake it at a sensible resolution. |
| `SplineJoint` throws `NotImplementedException` in editor | calling the drive setters in the Extended facade | Call them only at runtime, or use the runtime game type. |
| Editor `ConfigurableJointInfo` round-trip corrupts drives | `CopyFrom` bugs (`enablePreprocessing`, `xDriveExt`, `rotationDriveMode`) | Do not rely on `CopyFrom`/`CopyTo` for round-trips; set fields directly. |
| `ImpactProperties` materials not applied | card invalid or colliders are triggers/nested bodies | Assign a valid `SurfaceDataCard`; run the editor apply; check nested `Rigidbody`. |

## 7. Diagnostics

- Dump a prefab's `Atv` fields and joint graph without Unity:

```python
import UnityPy
p = r"...\cindlecottlecoupe.bundle"
env = UnityPy.load(p)
for o in env.objects:
    if o.type.name == "MonoBehaviour":
        d = o.read_typetree()
        if "frontLf" in d and "driverSeat" in d:
            print(d["maxSpeed"], d["wheelRadius"])
```

- Inspect the running game types:

```bat
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -t "Il2CppSLZ.Marrow.Atv" "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -t "Il2CppSLZ.Marrow.ObjectDestructible" "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -t "Il2CppSLZ.Vehicle.Atv_WheelColliders" "N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Assembly-CSharp.dll"
```

- In Unity play mode, watch `Atv` private fields (`_motorRunning`, `_lastNormedSpeed`) and each `CollisionStaySensor` (`isGrounded`, `pressureKgs`, `skidMag`). If sensors never ground, fix collider placement before tuning drives.
- For destruction, add temporary `Debug.Log` to `ObjectDestructible.TakeDamage`/`OnSignificantCollision` in a code mod (not in the SDK), or inspect `_health`/`_hits` via reflection. Content prefabs cannot log by themselves.

## Verification notes

- Read Extended 1.2.1 sources: `Atv.cs`, `MotorSFX.cs`, `Seat.cs`, `CollisionStaySensor.cs`, `MarrowEntity.cs`, `MarrowBody.cs`, `MarrowJoint.cs`, `SplineJoint.cs`, `Contact.cs`, `PolyLine.cs`, `ConfigurableJointInfo.cs`, `JointDriveExt.cs`, `SoftJointLimitExt.cs`, `JointProjectionModeExt.cs`, `DisabledJointInfo.cs`, `HandJointConfiguration.cs`, `CylinderConstraintJoint.cs`, `ConfigurableJointExtensions.cs`, `ObjectDestructible.cs`, `SpawnFragmentArray.cs`, `SpawnFragment.cs`, `LootTableData.cs`, `LootItem.cs`, `DestructableLootSpawnEvent.cs`, `BallisticPassthrough.cs`, `ImpactProperties.cs`, `ImpactSFX.cs`, `PuppetMasta/PropSpawner.cs`, `Pool/Poolee.cs`, `Pool/SpawnEvents.cs`, `SpawnPolicyData.cs`.
- Parsed real bundles with UnityPy 1.25.4: `BaBaCorp.AssortedAutomobiles` (six vehicle prefabs, joint fields, Rigidbodies, masses) and `BaBaCorp.MiscExplosiveDevices` (`batteryacidglass`, `fueltank`). Bundle contents are read-only.
- Decompiled game types with `ilspycmd` 11.2.0: `Il2CppSLZ.Marrow.Atv`, `Il2CppSLZ.Marrow.ObjectDestructible`, `Il2CppSLZ.Marrow.CollisionStaySensor`, `Il2CppSLZ.Marrow.ImpactProperties`, `Il2CppSLZ.Marrow.BallisticPassthrough`, `Il2CppSLZ.Marrow.Interaction.MarrowJoint`, `Il2CppSLZ.Vehicle.Atv_WheelColliders`, `Il2CppSLZ.Bonelab.ObjectDestructibleDecorator`.
- Confirmed the Extended package pins `com.unity.splines` 1.0.1 in `package.json`.
- Confirmed official SDK 1.2.0 contains `ImpactProperties` and `SurfaceDataCard` but no `Atv`, `MarrowJoint`, `SplineJoint`, or `ObjectDestructible`.

## Open questions

- Exact `Atv.Start/Update` implementation is native and cannot be read from IL2CPP wrappers; the runtime model above is inferred from fields, joint configs, and the real prefab. A runtime reflection dump or a debug build would settle throttle/steer math.
- `BallisticPassthrough.Evaluate` logic (does it use `Normal` only, or also layer/material?) is native; test in-game with a known surface.
- `ObjectDestructible` exact `_health`/`_hits` reset and loot-roll order is inferred from field names and method names; a debug build with breakpoints would confirm.
- `MarrowJoint` break-cleanup timing (`JointCleanupCheckAsync`) is implemented natively; the authoring facade only exposes the async stub.
- `SplineJoint` drive-setter behavior in the game build is not verified; the Extended facade throws on those methods.
