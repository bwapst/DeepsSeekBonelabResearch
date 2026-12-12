---
title: Glossary
applies_to: Marrow SDK/Backlot/Extended, BONELAB runtime, MelonLoader modding
confidence: high
last_verified: 2026-12-10
---

# Glossary

Terms are defined as they are used in this KB. Version-specific behavior is noted.

## Content model

**Marrow** — Stress Level Zero's content/runtime framework used by BONELAB (and internally by other SLZ projects). The name covers the SDK, the runtime assembly, and the asset conventions.

**Marrow SDK** — Unity editor package (`com.stresslevelzero.marrow.sdk`) for authoring Pallets, Crates, and DataCards and packing them. It compiles facsimiles of runtime types; it is not the game implementation.

**Marrow Backlot** — Official asset-only package (`com.stresslevelzero.marrow.backlot`) with modular level kit, materials, and fixture bases. No gameplay code. Extended projects need `Marrow-Backlot-Standalone` instead.

**Extended Marrow SDK** — Community stack that adds the game-side types missing from the official SDK (guns, ammo, NPC/PuppetMaster) as dummy scripts, plus a forked SDK package. Two halves: `MarrowSDKExt` UPM package and a repo zip under `Assets/`.

**Dummy script** — An authoring-time C# class with the same namespace/class (and usually fields) as a game type, but empty method bodies. It lets Unity serialize a component reference; BONELAB binds the reference to its real IL2CPP type at load. Bodies never execute.

**Hollow method** — An SDK method that logs `Hollowed Method:` and throws `NotImplementedException`. It exists only to satisfy compilation/serialization; the game supplies the implementation. Seven exist in SDK 1.2.0.

**Pallet** — A `Scannable` container for Crates and DataCards, identified by a barcode of the form `Author.PalletName`. Packed to `<barcode>.pallet.json` plus Addressables content. The unit users install.

**Crate** — A `Scannable` that references one main asset: `SpawnableCrate`, `AvatarCrate`, `LevelCrate`, `VFXCrate` (and the internal `GameObjectCrate` base). Crates embed the pallet barcode in their own barcode.

**DataCard** — A `Scannable` holding digital data rather than a scene object: `BoneTag`, `MonoDisc`, `SurfaceDataCard`, `Fixture`, `EntityPose`.

**Spawnable** — In content terms, a prefab crate (`SpawnableCrate`). In runtime terms, `SLZ.Marrow.Data.Spawnable` is a struct pairing a `SpawnableCrateReference` with a `SpawnPolicyData`; the game's spawner consumes it.

**Barcode** — Dotted string identity for every `Scannable`, e.g. `Author.Pallet.Spawnable.MyGun`. Sanitized to `[A-Za-z0-9.]`, max 120 chars. Serialized references store barcodes, so regenerating barcodes breaks references.

**Scannable** — Base `ScriptableObject` for everything the Asset Warehouse indexes: barcode, title, description, tags, packed assets.

**MarrowAsset** — Serializable reference to one Unity asset by GUID; the GUID doubles as the Addressables address. Loading goes through Addressables and caches a handle.

**PackedAsset / PackedSubAsset** — Serialized records of additional assets shipped with a crate (preview mesh, scenes, audio, physics materials), each with a title and GUID.

**Asset Warehouse** — The editor window and the runtime registry. Editor window browses/creates content; runtime `SLZ.Marrow.Warehouse.AssetWarehouse` resolves barcodes, loads catalogs, and manages pallets.

**Pallet manifest** — `<barcode>.manifest` JSON written by the game/installer (not the SDK) recording pallet path, catalog path, version, dates, and active state. Drives runtime discovery.

**Catalog** — Addressables catalog JSON (`catalog_<barcode>.json`) mapping addresses/internal IDs to bundles. Loaded per pallet at runtime.

**Bundle** — Unity AssetBundle built by Addressables; contains scenes, prefabs, meshes, materials, or monoscripts. Stored under group-named subfolders in the pallet folder.

**Addressables group / schema** — Editor build organization. SDK adds `PalletGroupSchema` to mark pallet/game builds; custom build/load paths point at `BuiltPallets/<target>/<barcode>`.

**BuiltPallets** — Project-relative output root of a pallet build (`BuiltPallets/StandaloneWindows64/<barcode>/`).

**MarrowGame** — Game-content build descriptor (`MarrowGame.json`, serialized `MarrowSettings`) used by SLZ-internal game builds. The public SDK can read but not write it (`Pack` is hollow).

**Mods folder (content)** — `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`: installed pallets, manifests, catalogs, bundles.

**Mods folder (code)** — `<game>\Mods`: MelonLoader mod DLLs. Different from the content folder; confusing them is the most common install failure.

## Level systems

**Zone** — Trigger volume placed in a level. In the SDK it is a skeleton `MonoBehaviour`; the game implements overlap tracking, activator filtering, and events.

**ZoneLink** — Component that links Zones and relays primary/secondary activation events; used for culling/spawning/audio coordination. Links are directed in serialized data; editor tools usually write reciprocal links.

**ZoneItem / ZoneLinkItem** — Base components for things that react to zone events (events, level load, music, ambience, aggro, culling, chunk loading).

**Activator / activator tags** — `MarrowQuery`/`TagList` filters (BoneTags and/or Crates, AND/OR) deciding which entities can trigger a zone. ZoneLinks default to Player; ZoneEvents default to empty.

**PlayerMarker** — Level component marking the player spawn point. Empty in the SDK; game implements spawn/despawn listeners.

**ZoneCuller** — Freezes/hides/despawns entities tracked by zones when a scene chunk streams out.

**ZoneChunkLoader** — Lists SceneChunks to load while its zone is active.

**SceneChunk** — Multi-scene streaming unit; holds additive scene layers and the ZoneCullers to apply. Enabled by `LevelCrate.MultiScene`.

**ImpactProperties** — Component tying a collider to a `SurfaceDataCard` for impact FX/decals/physics response. SDK stores the card + decal mode; runtime adds `surfaceData` and damage handling.

**SurfaceDataCard** — DataCard with penetration resistance, megaPascal, dynamic/static physics materials, and impact/decal data.

**Fixture** — DataCard describing an interactive prop (button, lever, switch, slider, airlock): spawnable reference, static prefab, decorators.

**Circuit** — Legacy fixed-update signal graph (`SLZ.Marrow.Circuits`). Nodes output values; actuators consume inputs with Low/High thresholds.

**Actuator / EventActuator / MaterialSwitchActuator** — Circuit consumers that fire UltEvents or swap materials at thresholds.

**Socket / decorator** — `CircuitSocket` and `*Decorator` components that attach a fixture's signal to a circuit/actuator.

**VoidLogic** — Separate, newer logic-graph system in `SLZ.Marrow.VoidLogic.*` assemblies; zones can bridge via `ZoneTriggerNode`. Not the same as legacy Circuits.

**SpawnForce** — Zone/spawn decorator that applies an initial force. Hollow in the SDK (`ApplyForce`).

**EntityPose** — DataCard holding a serialized `MarrowEntityPose` for spawning a prop in a specific pose.

## Entity/runtime

**MarrowEntity** — Runtime entity wrapper used for culling, pooling, pose capture, and despawn. SDK has a partial/pose subset; game adds lifecycle.

**MarrowBody** — Physics body wrapper used by entities/interaction.

**Poolee** — Game-side pooled object handle returned by `AssetSpawner`; used to despawn/recycle spawnables.

**SpawnPolicy / SpawnPolicyData** — Game-side rules for how a spawnable is instantiated/pooled. Absent from the SDK, which is why custom spawnables are unsupported officially.

**CrateSpawner** — Level component referencing a `SpawnableCrate` (or query) and spawning it on zone activation or manually. SDK methods are hollow; game implements `SpawnSpawnableAsync`, `policyData`, `shouldSpawn`.

**RigManager** — Player rig root: avatar, physics rig, controller rig, health, inventory, `SwitchAvatar`.

**Hand / Grip / HandReciever** — Interaction primitives: a hand attaches/detaches objects; grips define attach points; receivers raise attach/detach events.

**Avatar / VRMK** — `SLZ.VRMK.Avatar` describes body measurements, meshes, eye offset, soft body, sounds; VRMK is the avatar/rig math layer.

**Hand pose** — Serialized finger/transform pose used by avatars and weapons; Extended ships pose assets under `Data/HandPose`.

## Avatar animation and face tracking

**RealisticEyeMovements** — Third-party eye/head-animation package vendored into `Assembly-CSharp` under its original namespace. It ships `EyeAndHeadAnimator`, `LookTargetController`, `ControlData`, eye/eyelid rotation limiters, and the `CritDampTweenQuaternion` struct. It is not an official SDK type; the Extended SDK supplies authoring dummy scripts for it.

**EyeAndHeadAnimator** — `RealisticEyeMovements.EyeAndHeadAnimator : MonoBehaviour`: procedural eye look, blinks, and head tween. Referenced by `PuppetMasta.BehaviourHead._eyeBlinker`, i.e. **NPC heads only**. The player-avatar path never attaches one; a custom avatar gets it only if you add it in the editor.

**JawFlapper** — LabFusion class that turns voice amplitude into a jaw angle (max 40°, 12/s decay). Owner and remote clients each simulate it locally; the jaw angle is not in the network payload.

**Viseme** — A mouth shape mapped to a phoneme, normally driven from speech audio. BONELAB ships no viseme/lip-sync/phoneme system; VRChat viseme and ARKit face-tracking setups stay inert unless your own code drives the shapes. NPC faces are clip/Animator-driven, and LabFusion's jaw flap is the only speech-linked mouth motion.

## Weapons/NPC (Extended/runtime)

**Gun** — Game runtime weapon component (`SLZ.Marrow.Gun`): fire modes, RPM, muzzle/eject/slide/hammer/cartridge state, reload/fire methods. Not in the official SDK.

**Magazine / CartridgeData / MagazineData** — Ammo container and data definitions used by `Gun`.

**AmmoInventory / AmmoGroup** — Ammo accounting and grouping for weapons/inventory.

**AIBrain / BehaviourBaseNav / PuppetMaster** — NPC brain, navigation behavior, and physical puppet systems. Assembly-CSharp/Extended dummies; not official SDK content.

**Encounter / SpawnGroup / RoamArea / NPCProfile** — NPC spawning/encounter authoring types present in the Extended/game surface.

**BaseEnemyConfig** — ScriptableObject holding NPC health, vision, roam, aggro, and combat tuning; assigned through `BehaviourBaseNav.overrideConfig` or `SpawnAISettings.overrideConfig`.

**BehaviourPowerLegs** — Concrete `PuppetMasta` locomotion/combat behaviour used by vanilla humanoid NPCs; derives from `SLZ.Marrow.PuppetMasta.BehaviourBaseNav`. Lives in `Assembly-CSharp`, supplied by the MAINTAINED zip.

**SubBehaviourHealth / Sensors / Sfx / Faceanim / HandPose / Ik / Balancer** — Behaviour modules for HP/stun, vision/touch, audio, face lines, hand poses, IK, and balance.

**AgentLinkControl** — Root NPC component holding the NavMeshAgent, brain/behaviour refs, rigidbody/joint arrays, and link traversal state.

**Muscle** — One PuppetMaster physics body: rigidbody, collider, joint, target bone, and `Muscle.Props` tuning.

## Distribution and repositories

**Forklift** — The game's mod-distribution layer, `SLZ.Marrow.Forklift` (`Model.*`, `ModRepositoryWorkflow`, `ModDownloader`, `ModTargetResolver`) plus the in-game mod browser. It reads repository JSON, resolves per-platform targets, downloads/unzips pallets into `Mods/`, and writes the manifest `modListing` field.

**Mod repository** — A `mod-repo#0` v2 object store (`title`, `description`, `mods[]` references to listings), normally served as `repository.json`. BONELAB has a built-in official repository URL and reads extra URLs from `repositories.txt`; whether the two are always merged is `[UNVERIFIED]`.

**Mod listing** — A `mod-listing#0` entry: pallet `barcode`, `title`, `description`, `author`, `version`, `thumbnailUrl`, and a `targets` map keyed by platform (`pc`, `oculus-quest`). Targets are `mod-target-downloadable#0` (`url`) or `mod-target-modio#0` (`gameId`/`modId`/`modfileId`).

**`repositories.txt`** — One repository URL per line in the game's persistent-data directory (`...\Stress Level Zero\BONELAB\repositories.txt` on PC, `.../com.StressLevelZero.BONELAB/files/` on Quest). Loaded at startup; developer mode edits it live with `repo.add`/`repo.list`/`repo.del`. Whether `#` comment lines are skipped is `[UNVERIFIED]`.

**`PalletCollisionException`** — Forklift install-time rejection when a downloaded pallet's barcode already exists. The warehouse load path does not use it: `_palletRegistry[barcode]` silently last-write-wins.

## NPC cloning and reskin (PCVR)

**Donor clone** — Runtime approach to a custom NPC: spawn a shipped NPC crate (for example `SLZ.BONELAB.Content.Spawnable.NullBody`), keep its AI brain, behaviour, ragdoll, and Animator, then replace the visible mesh and audio with mod-owned assets. The donor prefab and its clips are never copied or shipped.

**`SkinnedBoneRebind`** — `SLZ.Marrow.PuppetMasta.SkinnedBoneRebind` component on each donor LOD renderer. Its `bones[]` array holds `Physics/*` ragdoll bodies, so it rebinds the visible skin from the **ragdoll**, not the animated target rig. `rebindBone[]`, `skinnedMeshRenderer`, `meshToRead`, `meshToWrite`, and `RebindTool()` are the public surface.

**`SubBehaviourSfx`** — Serialized NPC voice/impact sub-behaviour on the AI behaviour: 16 `AudioClip[]` banks (`agro`, `painSmall`, `painBig`, `death`, `impactHead`…), three loop clips, `pitchMultiplier`, and an `impactSource` `AudioSource`. The prefab has no separate voice `AudioSource`; banks are replaced on the behaviour.

**`NPCFaceAudio`** — `SpawnDecorator` that wires `AIBrain` + `BehaviourPowerLegs` and exposes `TriggerGreeting(int)`/`TriggerGesture(int)`; the public entry point for a scripted "say hello" or gesture.

**`SpawnAISettings`** — `SpawnDecorator` used by `CrateSpawner` encounters: `overrideConfig` (`BaseEnemyConfig`), home/roam/waypoint fields. It only applies through a `CrateSpawner` decorator; a direct-spawn clone must call `AIBrain.SetBaseConfig` or `BehaviourBaseNav.ApplyOverrideConfig`.

**`VisualDamageController`** — Root component on a shipped NPC (`Renderers[]`, `meshScaleFactor`, `hitScaleFactor`) that flashes the damage visuals. It is **not** `Health`; NPC hit points live in the behaviour's inline `SubBehaviourHealth`.

## Code modding

**MelonLoader** — IL2CPP/Mono Unity mod loader. Injects via `version.dll`, generates `Il2CppAssemblies`, loads `Mods`/`Plugins`/`UserLibs`.

**Il2CppInterop** — Generates C# proxy assemblies (`Il2Cpp*`) and native detours so managed mods can call/patch IL2CPP code.

**MelonMod / MelonInfo / MelonGame** — Base mod class and assembly-level metadata attributes. `OnInitializeMelon` is the entry point.

**HarmonyX / 0Harmony** — Patching library bundled with MelonLoader. `Il2CppInterop.HarmonySupport` supplies the native-detour patcher used for game methods.

**BoneLib** — Community runtime API mod: `Player`, `Hooking`, `BoneMenu`, `HelperMethods`, `Audio`, notifications, safe actions.

**BoneMenu** — BoneLib's in-game menu API: `Page.Root.CreatePage(...)`, element factories, dialogs.

**LabFusion** — Community multiplayer mod. Separate API/assembly; modules use `LabFusion.Network.ModuleMessage`.

**UserLibs** — Game-root folder for shared managed/native dependencies loaded before mods; reference-only assemblies.

**MelonPreferences** — Loader config API (`UserData\MelonPreferences.cfg`), per-mod categories/entries.

**DevMode** — In-game Developer Mode + local WebSocket console (`ws://127.0.0.1:50152/console`) for `aw.reload`, `level.reload`, `repo.add`, etc. Used with the SDK DevMode window.

**Il2Cpp prefix** — Interop assemblies rename game namespaces/types with an `Il2Cpp` prefix (e.g. `Il2CppSLZ.Marrow.Gun`). Original identity is preserved in `[OriginalName]` metadata and is what content serialization binds to.

## Version shorthand

- **1.2.0** — SDK/Backlot release shipped with BONELAB Patch 6 (2024-08-27); local project version.
- **1.2.1** — SDK release 2026-12-08; UltEvents 3, small fixes; no public Marrow API additions.
- **1.744.58126** — Installed BONELAB build; Patch 6 + 2024-10-31 hotfix `[INFERENCE]`.
- **Patch 6** — BONELAB update adding fixtures/circuits/EntityPose and the 1.2.0 SDK line.
