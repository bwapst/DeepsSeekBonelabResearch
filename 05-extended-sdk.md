---
title: Extended Marrow SDK (community)
applies_to: Marrow SDK 1.2.0 / 1.2.1 / Extended 1.2.1 / Backlot Standalone 1.2.0 / BONELAB 1.744.58126
confidence: medium-high
last_verified: 2026-12-10
---

# Extended Marrow SDK (community)

**Citation roots** (short prefixes used throughout):
- `ext/` = `C:\Users\<USER>\marrow-research\extended` (repos: `Marrow-ExtendedSDK`, `Marrow-ExtendedSDK-PATCH-2`, `Marrow-ExtendedSDK-MAINTAINED`, `Marrow-ExtendedSDK-Labworks`, `MarrowSDKExt`)
- `sdk/` = `C:\Users\<USER>\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk` (official 1.2.1 package)
- `sdk120/` = `C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0`
- `game/` = `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies`
- `bl/` = `C:\Users\<USER>\marrow-research\online\Marrow-Backlot-Standalone`

## TL;DR

- Extended SDK is **community**, not Stress Level Zero. It is an MIT-licensed fork of the official SDK that adds *empty* ("dummy") copies of the game's own MonoBehaviour/ScriptableObject types so you can author prefabs the official SDK cannot describe.
- It solves the official SDK's `Known Issues: Custom Spawnables unsupported` by supplying the type shapes for guns, ammo, NPC/PuppetMaster, hand poses and interaction components.
- Install is **two halves, both mandatory**: (1) the git UPM package `com.stresslevelzero.marrow.sdk.extended` **1.2.1** from `https://github.com/notnotnotswipez/MarrowSDKExt.git`; (2) a repo zip extracted into `Assets/` that adds `Assembly-CSharp`-resident dummies, data assets, plugins and (in old forks) examples.
- **Never** install the official Marrow SDK or official Marrow Backlot alongside it: both define the same namespaces/assembly name `SLZ.Marrow` and compilation fails.
- Use **MAINTAINED** (`notnotnotswipez`, last commit 2026-07-24) as the zip. The original repo (`meowsandstuff`) is **archived**; `Kairus101/MarrowSDKExt` is stale (last push 2023-01-27).
- Old forks (`original`, `PATCH-2`) carry **stale namespaces** (`SLZ.Props.Weapons.Gun`, `SLZ.Interaction.CylinderGrip`). The current game uses `SLZ.Marrow.Gun` / `SLZ.Marrow.CylinderGrip`. Their example prefabs therefore do not describe current game types.
- Dummies carry **no behavior**: method bodies are empty and properties return `null`/`default`. Behavior comes from the game at runtime. Authoring only.
- Backlot content requires **Marrow Backlot Standalone** (`https://github.com/EvroDeveloper/Marrow-Backlot-Standalone.git`); the registry Backlot depends on the official SDK and re-introduces the conflict.

## 1. What it is and why it exists

### 1.1 The gap in the official SDK

The official package repeats this under `Known Issues` for 0.6.0, 1.1.0 and 1.2.0:

- `- Custom Spawnables unsupported` — [src: sdk120/CHANGELOG.md:24-26], repeated at `:49-51` and `:94-98`; the 1.2.1 changelog keeps the same bullets for 1.2.0 at [src: sdk/CHANGELOG.md:46, 71, 118] and its 1.2.1 section (`:7-24`) adds no custom-spawnable support.
- The wiki states it plainly: `### Creating Custom Spawnables is not currently supported.` [wiki: Spawnables.md].

Concretely, the official 1.2.1 package ships only SDK/editor API code: 106 `.cs` files under `Scripts/SLZ.Marrow` [verified by file count]. It contains **no** `Gun.cs`, `Magazine.cs`, `AmmoSocket.cs` or `InteractableHost.cs` [verified: `find` over the package returns none]. A crate can be created and packed, but a gun/magazine/ammo/NPC prefab cannot be assembled, because the components the game expects do not exist in the editor.

The missing types are exactly the ones BONELAB implements in its own assemblies (`SLZ.Marrow.dll`, `Assembly-CSharp.dll`) — see `[game: Il2CppSLZ.Marrow.dll]` / `[game: Assembly-CSharp.dll]` class lists. Shipping an editor-only copy of their *shape* is what Extended does. The repo says the same in its own words: *"This repo only has dummy scripts and basic data… It deliberately does not have any art, code implementation, or other IP"* [ext: Marrow-ExtendedSDK/README.md:27-28].

### 1.2 The two installable halves

| Half | Identity | Supplies | Evidence |
|---|---|---|---|
| **A. UPM git package** | `com.stresslevelzero.marrow.sdk.extended` **1.2.1**, display name `Extended Marrow SDK`, Unity 2021.3.16f1 | The whole SDK source (fork of official 1.2.1) **plus** dummy game scripts for types whose game assembly is `SLZ.Marrow.dll`: `Gun`, `Magazine`, `AmmoGroup`, `AmmoInventory`, `AmmoSocket`, `AmmoPlug`, `Grip`/`CylinderGrip`/`TargetGrip`, `InteractableHost`, `HandPose`, `Data.CartridgeData/MagazineData/ProjectileData`, `SLZ.Marrow.PuppetMasta.*`, `SLZ.Marrow.AI.*`, `SLZ.VRMK.AvatarExtension`, `SLZ.VFX.DecalProjector`, `SLZ.PhysXUtils`, global `IRecycleListenable`, plus `link.xml` | [src: ext/MarrowSDKExt/package.json:2-6, 32]; 654 `.cs` under `Scripts/SLZ.Marrow` vs 106 in official 1.2.1; subtrees `SLZ/Marrow` 539, `SLZ/Bonelab` 3, `SLZ/Data` 1, `SLZ/MarrowEditor` 1, `SLZ/VFX` 1, `SLZ/VRMK` 1, plus `IRecycleListenable.cs` + `PhysXUtils.cs` |
| **B. Repo zip → `Assets/`** | A plain folder, e.g. `Assets/Marrow-ExtendedSDK-MAINTAINED` | Dummies for types whose game assembly is `Assembly-CSharp.dll` (e.g. `SLZ.Interaction.InteractableIcon`, RootMotion `PuppetMasta.*`), precompiled SLZ plugins (`SLZ.Algorithms.dll`, `SLZ.Algorithms.Unity.dll`, `SLZ.Marrow.VoidLogic.Core.dll`, `SLZ.Marrow.VoidLogic.Engine.dll`, `SLZ.ModIO.dll`), `Data/HandPose` + `Data/PhysicsMaterials`, and (old forks only) `Examples/` | [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:40]; `Plugins/` file list; `Data/` tree |

The split is not "package = SDK, zip = dummies". Verified rule: **package dummies cover `SLZ.Marrow.dll` types; zip dummies cover `Assembly-CSharp.dll` types.** `InteractableIcon` (game: `Assembly-CSharp.dll`) is absent from the package; `Gun` (game: `SLZ.Marrow.dll`) is absent from the MAINTAINED zip.

Neither half is optional:

- Without the zip, the package's `SLZ.Marrow.asmdef` references `SLZ.Algorithms`, `SLZ.Algorithms.Unity`, `SLZ.ModIO`, `SLZ.Marrow.VoidLogic.Core`, `SLZ.Marrow.VoidLogic.Engine` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.asmdef:9-11, 31-32] but ships none of those assemblies; the zip's `Plugins/` is where they come from [INFERENCE: unresolved asmdef references block compilation, which is the failure the README attributes to a missing zip at `README.md:90`].
- Without the package, the zip has no `Gun`/`Magazine`/data classes at all (MAINTAINED ships none) and no SDK editor.

## 2. Dummy-script mechanism

### 2.1 What a dummy looks like

Dummies are decompiled class shells with bodies stripped:

```csharp
// ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs
public class Gun : SpawnEvents, IMarrowEntityCullable      // :18
{
    public static ComponentCache<Gun> Cache => null;        // :609
    public void MakeStatic() { }                            // :623
    public void MakeDynamic() { }                           // :627
    protected override void Awake() { }                     // :631
}
```

- Nested async state machines, `[CompilerGenerated]`, `[AsyncStateMachine]` and `[StructLayout(3)]` are retained from the decompiler; every `MoveNext()` is empty or `throw new NotImplementedException()` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Magazine.cs:14-45].
- `IRecycleListenable.cs` still carries `using Cpp2IlInjected;` — direct proof the sources are Cpp2IL/Il2CppInterop output, not hand-written [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/IRecycleListenable.cs:2].
- `SLZ.VRMK.AvatarExtension` is the minimal example: 4 empty virtual/private methods [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/VRMK/AvatarExtension.cs:5-24].
- Inspector fields survive, so prefabs can be authored: `Magazine` exposes `magazineState`, `magazinePlug`, `grip`, `insertPointTransform`, `interactableHost`, `firstCartridgeTarget`, `secondCartridgeTarget`, `ammoPouchOffset`, `isMagazineInserted` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Magazine.cs:54-88].

### 2.2 How the game binds them

Verified facts:

1. **Namespace + class match the game type exactly.** `SLZ.Marrow.Gun` dummy ↔ `Il2CppSLZ.Marrow.Gun` in `Il2CppSLZ.Marrow.dll`; same for `Magazine`, `AmmoGroup`, `AmmoInventory`, `AmmoSocket`, `SLZ.Marrow.Data.CartridgeData`, `SLZ.VRMK.AvatarExtension`, `SLZ.VFX.DecalProjector`, `SLZ.PhysXUtils`, global `IRecycleListenable` [verified by cross-checking each dummy's `namespace`/`class` against `ilspycmd -l c` listings of both game assemblies].
2. **The game's original assembly names are recorded by Il2CppInterop.** `[OriginalName("SLZ.Marrow.dll", "", "FireMode")]` on `Gun`'s nested enum [game: Il2CppSLZ.Marrow.dll, decompiled `Il2CppSLZ.Marrow.Gun`], and `[OriginalName("Assembly-CSharp.dll", "", "Flip")]` on `InteractableIcon` [game: Assembly-CSharp.dll]. So the interop layer itself records (assembly, namespace, class) per type — the identity any substitute must reproduce. The editor GUID plays no part in it.
3. **The package reproduces the assembly name.** Its asmdef is `"name": "SLZ.Marrow"` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ.Marrow.asmdef:2] — the same name as the game's `SLZ.Marrow.dll`. Zip scripts sit outside any asmdef and therefore compile into `Assembly-CSharp`, matching `Assembly-CSharp.dll`.
4. **The editor GUID is a separate, purely editor-time concern.** Prefab YAML stores `m_Script: {fileID: 11500000, guid: <dummy .cs.meta guid>, type: 3}`; if that GUID is absent the component renders as *Missing (Mono Script)* and its type is lost when packing.

[INFERENCE] At runtime the asset bundle contains no managed code. The serialized script reference resolves to whichever loaded assembly provides the recorded type; because the game already contains the real `SLZ.Marrow.Gun`, the real implementation runs. This is the standard Unity bundle behavior and is consistent with the assembly-name split in (2)/(3), but it was not runtime-tested here. What *is* verified is that the dummies are empty and that a project-side copy of the type is what makes authoring possible.

### 2.3 GUIDs are per-fork, not global

Same class, different GUID across forks:

| Script | original / PATCH-2 | MAINTAINED / Labworks |
|---|---|---|
| `SLZ.Interaction.InteractableIcon` | `74b21b17af79fac40828f2a90b4d6394` [src: ext/Marrow-ExtendedSDK/SDK Extras/Assembly-CSharp/SLZ/Interaction/InteractableIcon.cs.meta:2] | `cb55c3b532cbe826b16f2ed48d3c622b` [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/SLZ/Interaction/InteractableIcon.cs.meta:2] |
| `Gun` | `432e94eb357902648b8ca0aab3f50799` (namespace `SLZ.Props.Weapons`) | provided by package as `870aefdd688302d3a03031e2bfd4ad8c` (namespace `SLZ.Marrow`) |

MAINTAINED and Labworks share identical GUIDs for the files they have in common (both carry `cb55c3b5…`), which is why switching between those two zips does not re-link existing prefabs; original/PATCH-2 use a different GUID generation.

Consequence: prefabs are tied to the fork that authored them. `MinimalRifle.prefab:481` points at `432e94eb…`, i.e. the *old* `SLZ.Props.Weapons.Gun`; a 1.2.1 project has `SLZ.Marrow.Gun` under a different GUID, so that component shows Missing.

**Do not rename, move, or re-namespace a dummy script.** It changes both the GUID (new `.meta`) and the type identity the game looks up.

## 3. Install matrix

### 3.1 Decision table

| I want… | Package | Zip | Backlot |
|---|---|---|---|
| Official level/avatar modding only | `com.stresslevelzero.marrow.sdk` 1.2.1 (registry) | none | official `com.stresslevelzero.marrow.backlot` 1.2.0 |
| Guns / ammo / magazines / NPCs | `com.stresslevelzero.marrow.sdk.extended` (git) | MAINTAINED zip | **Backlot Standalone** (git) |
| Labworks-specific content (patch 6 era) | `volx64/MarrowSDKExt-Labworks.git#patch6` | Labworks zip | Backlot Standalone |
| Patch-2-era project, already working | Kairus101 / PATCH-2 era (legacy) | PATCH-2 zip | none |
| Just read/port examples | — | original or PATCH-2 zip (reference only) | — |

### 3.2 Exact URLs and package identities

```
Package A (SDK fork):   https://github.com/notnotnotswipez/MarrowSDKExt.git
Zip B (dummy + data):   https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED  (Code → Download ZIP)
Backlot (required):     https://github.com/EvroDeveloper/Marrow-Backlot-Standalone.git
Labworks variant:       https://github.com/volx64/MarrowSDKExt-Labworks.git#patch6
```

- Package A `name`/`version`: `com.stresslevelzero.marrow.sdk.extended` / `1.2.1`; `unity` 2021.3, `unityRelease` 16f1 [src: ext/MarrowSDKExt/package.json:2-6, 32].
- Backlot Standalone `name`/`version`: `com.stresslevelzero.marrow.backlot` / `1.2.0`, **no `dependencies` block at all** [src: bl/package.json:2-3].
- Official Backlot has the *same package name* but depends on `com.stresslevelzero.marrow.sdk: 1.2.0` — installing it silently pulls the official SDK back in [local: C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.backlot@1.2.0/package.json]. This is why the README says the base Backlot is "**not** compatible" [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:43].
- The Extended package is **not** on the SLZ registry: `https://registry.stresslevelzero.com/com.stresslevelzero.marrow.sdk.extended` returns HTTP 404 [verified]. It must come from git.
- Its dependencies do resolve from the registry, including SLZ's modified URP `com.unity.render-pipelines.universal: 8148.0.7-4` ("SLZ's modified URP") [src: ext/MarrowSDKExt/package.json:7-21; registry metadata].

### 3.3 Step-by-step (fresh project)

1. Install **Unity 2021.3.16f1** via Unity Hub with `Windows Build Support (IL2CPP)` and `Android Build Support`. Missing modules surface later as `catalog.json` pack errors [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:96-106].
2. Create a **3D (Built-in Render Pipeline)** project; the SDK pulls in SLZ's URP itself [wiki: ProjectSetup.md].
3. Install Git and restart Unity; if `No 'git' executable was found`, add `C:\Program Files\Git\cmd` to PATH [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:50-55].
4. Add the scoped registry `https://registry.stresslevelzero.com` with scopes `com.stresslevelzero`, `com.unity.render-pipelines`, `com.unity.shadergraph` [wiki: ProjectSetup.md].
5. **Do not install** `Marrow SDK` or `Marrow Backlot` from My Registries: *"DO NOT INSTALL THE SLZ MARROWSDK PACKAGE OR THE BACKLOT PACKAGE AFTER ADDING THE SCOPED REGISTRY"* [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:16-17].
6. Package Manager → **+ → Add package from git URL** → `https://github.com/notnotnotswipez/MarrowSDKExt.git` [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:26]. Wait for SLZ URP + Addressables etc. to finish resolving.
7. Download the MAINTAINED repo zip (Code → Download ZIP) and extract its **contents** so you end up with exactly one `Assets/Marrow-ExtendedSDK-MAINTAINED/` containing `Scripts/`, `Data/`, `Plugins/` [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:40].
8. Optional but needed for level/Backlot work: add git URL `https://github.com/EvroDeveloper/Marrow-Backlot-Standalone.git`.
9. Let Unity recompile; Console must be free of `CS####` errors.

### 3.4 Migrating from the official SDK

1. Package Manager → uninstall `Marrow Backlot` **and** `Marrow SDK` [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:18-19].
2. Delete any `Assets/Marrow-ExtendedSDK*` folder from a previous attempt (the README stresses full deletion before updating, `README.md:21-22`).
3. Continue at step 6 above.

Installing both SDKs produces `The namespace '[...]' already contains a definition for '[...]'` because both packages define the same types in assemblies both named `SLZ.Marrow` [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:84-89].

### 3.5 Verification checklist

- Package Manager lists **Extended Marrow SDK 1.2.1** (id `com.stresslevelzero.marrow.sdk.extended`) and **no** `com.stresslevelzero.marrow.sdk`.
- `Packages/manifest.json` contains the git URL entry and no `"com.stresslevelzero.marrow.sdk": "1.2.x"` line. `Packages/packages-lock.json` shows the resolved revision hash.
- Exactly **one** `Assets/Marrow-ExtendedSDK-*` folder exists (no `-main`, `-1`, or nested duplicates).
- Console: no `CS####`; specifically no `already contains a definition` and no `does not exist in the namespace` [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:84-92].
- `Project Settings → Tags and Layers` still has the Marrow layers (see the `ExtendedSDKSetup` gotcha in §7); a project with only MAINTAINED/Labworks is unaffected.
- A dummy resolves: create an empty GameObject → Add Component → search `Gun`; you should see `Gun` (script `SLZ.Marrow`), not a missing script.
- Backlot check (if installed): `Grid` prefabs load, and the package version is 1.2.0 with zero dependencies.

## 4. Fork comparison

| | original (`meowsandstuff`) | PATCH-2 (`notnotnotswipez`) | MAINTAINED (`notnotnotswipez`) | Labworks (`volx64`) | Package (`MarrowSDKExt`) |
|---|---|---|---|---|---|
| Repo | `meowsandstuff/Marrow-ExtendedSDK` | `notnotnotswipez/Marrow-ExtendedSDK-PATCH-2` (fork of original) | `notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED` | `volx64/Marrow-ExtendedSDK-Labworks` (fork of MAINTAINED) | `notnotnotswipez/MarrowSDKExt` (fork of `Kairus101/MarrowSDKExt`) |
| Last commit | 2023-09-10 (`7d656aa`); pushed 2024-01-01 | 2024-03-07 (`db43a04`) | **2026-07-24** (`82c6342`) | 2024-08-27 (`721599c`) | **2026-12-08** (`4e67145`, tag `1.2.1`) |
| GitHub status | **archived = true**, 29★ | active, 14★ | active, 44★ | active, 1★ | active fork, 8★ |
| Target | pre-1.2 official SDK era | BONELAB **Patch 2** (`README.md:5`) | current SDK 1.2.1 line | BONELAB **Patch 6** (commit msg) | SDK **1.2.1** |
| `.cs` files | 1574 | 2181 | 1727 | 1884 | 989 |
| Prefabs / `.asset` | 9 / 98 | 9 / 98 | 1 / 24 | 1 / 24 | 0 / — |
| `Examples/` | **yes** (`Minimal Rifle…`, `SimpleCanItem`, `SimpleHandgunExample`, `MinimalSword`, 1 scene) | **yes** (same set) | no | no | no |
| PuppetMaster dummies | 0 | **29** (`PuppetMasta.*`, RootMotion) | 15 (`PuppetMasta.*`) | 15 | **25** (`SLZ.Marrow.PuppetMasta.*`) + 47 game classes exist |
| Hand poses / physics materials | 30 / 1 | 30 / 1 | 24 / **30** | 24 / 30 | — |
| Extras | `SDK Extras/Editor` tools, `Curve`, `Cartridges`/`Magazines`/`Projectiles` data | same + PuppetMaster | `Plugins/` DLLs, `Data/` | `Plugins/` DLLs, `Data/`, VoidLogic updates | SDK + 548 dummy scripts + `link.xml` |
| Recommendation | **reference only** (archived, stale namespaces) | only for a Patch-2-era project | **use this zip** | use only if you need its Labworks/patch-6 specifics | **required** |

Notes:

- The package's own git history is a single squashed `1.2.1` commit; upstream `Kairus101/MarrowSDKExt` last pushed 2023-01-27 and is still the fork parent [GitHub API].
- MAINTAINED and Labworks ship **no examples**. The only examples in existence are from the original/PATCH-2 era and are stale (§7.1).
- Labworks' README warns it "may contain some scripts that are no longer in game" [src: ext/Marrow-ExtendedSDK-Labworks/README.md:4-5].

## 5. Contents map

### 5.1 Package (`ext/MarrowSDKExt`)

```
Assets/PhysicMaterials/{Dynamic,Static}   – the SDK's physic materials
Editor/{AA,Assets,Circuits,SDKDocumentation,Tools}
Libraries/websocket-sharp
Plugins/{Serialize,UltEvents,UniTask,Unity Mesh Simplifier}
Runtime/{Assets,Core Pallet}
Scripts/
  SLZ.Marrow/                 – asmdef "SLZ.Marrow"  (654 .cs)
    SLZ/Marrow/               – 539 dummy files (game assembly SLZ.Marrow.dll)
    SLZ/{Bonelab,Data,MarrowEditor,VFX,VRMK}/   – 1–3 files each
    IRecycleListenable.cs, PhysXUtils.cs, QueueEditorUpdateLoop.cs
  SLZ.Marrow.Editor/           – editor tooling
  UltEvents*, UniTask*, Whinarn.UnityMeshSimplifier*
link.xml                       – preserves MarrowSettings and collections from IL2CPP stripping
```

| Namespace / type | What it is | Kind |
|---|---|---|
| `SLZ.Marrow.Gun` | Firearm controller: `FireMode {MANUAL, SEMIAUTOMATIC, AUTOMATIC}`, `AnimationStates`, `SlideStates`, `HammerStates`, `CartridgeStates`; fields for slide/mag helpers, chamber art, grips, SFX [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs:18-64] | dummy |
| `SLZ.Marrow.Magazine` + `MagazineState` | Magazine behaviour; plug/grip/insert point/cartridge targets [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Magazine.cs:13-88] | dummy |
| `SLZ.Marrow.AmmoGroup`, `AmmoInventory` | Ammo bookkeeping: `AmmoGroup {KeyName, CartridgeData[] cartridges}` with `CreateAssetMenu` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AmmoGroup.cs:8-13]; inventory groups light/medium/heavy [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/AmmoInventory.cs:12-28] | dummy |
| `SLZ.Marrow.AmmoSocket`, `AmmoPlug` | Magazine well (eject/force-load) and magazine plug | dummy |
| `SLZ.Marrow.Grip` family (`CylinderGrip`, `TargetGrip`, `ForcePullGrip`, `BarrelGrip`, `BoxGrip`, …) | Interaction grip markup used by hands | dummy |
| `SLZ.Marrow.InteractableHost` | Interaction host for a held object | dummy |
| `SLZ.Marrow.HandPose` | Hand pose ScriptableObject (`primaryAxis`, `secondaryAxis`, `wristOffset`, …) | dummy (data consumers live in `Data/HandPose`) |
| `SLZ.Marrow.Data.CartridgeData` | `projectile`, `cartridgeSpawnable`, `cartridgeCaseSpawnable` [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/CartridgeData.cs:6-11] | dummy SO |
| `SLZ.Marrow.Data.MagazineData` | `spawnable`, `platform`, `rounds` [local: ext/Marrow-ExtendedSDK/Examples/Minimal Rifle with Mag and Projectile/MinimalMagazineData.asset] | dummy SO |
| `SLZ.Marrow.Data.ProjectileData` | `spawnable`, `mass`, `startVelocity`, `AttackType`, `damageMultiplier`, `count`, `emissionType`, `angle`, `radius` [local: ext/Marrow-ExtendedSDK/Examples/Minimal Rifle with Mag and Projectile/MinimalProjectileData.asset] | dummy SO |
| `SLZ.Marrow.AI.*` | `AIBrain`, `Encounter`, `EncounterProfile`, `NPCProfile`, `SpawnGroup`, `TriggerRefProxy`, … | dummy |
| `SLZ.Marrow.PuppetMasta.*` | SLZ's PuppetMaster fork (`BehaviourPuppet`, `PuppetMaster`, `Muscle*`, `SubBehaviour*`) — 25 dummies vs 47 game classes | dummy |
| `SLZ.VRMK.AvatarExtension` | Avatar extension hook base | dummy |
| `SLZ.VFX.DecalProjector` | Decal spawner (`SpawnEvents`) | dummy |
| `IRecycleListenable` (global) | `void OnRecycle(GameObject go)`; matches game's global-namespace interface | dummy |
| `SLZ.PhysXUtils` | Static helper (`GetCenterOfMass`, `DivByInertia`, …) returning `default`/`Vector3.zero` | dummy |

### 5.2 Zip (MAINTAINED layout)

```
Scripts/Assembly-CSharp/…   – ≈1400 dummy scripts (SLZ.Bonelab 566, SLZ.MLAgents 104, SLZ.Interaction 27,
                              PuppetMasta 15, SLZ.VFX 18, SplineMesh/TriangleNet/MK/RootMotion/…)
Scripts/{Barracuda,NavMeshComponents,RootMotion,Sentis,com.unity.ml-agents} – vendored third-party code
Plugins/*.dll               – SLZ.Algorithms, SLZ.Algorithms.Unity, SLZ.Marrow.VoidLogic.{Core,Engine}, SLZ.ModIO
Data/HandPose/              – 24 hand pose assets (reference package `SLZ.Marrow.HandPose`, GUID c8dee6e9…)
Data/PhysicsMaterials/{Active,Player,Static} – 30 physic materials (Gun, Body, Feet, Glass, …)
```

Original/PATCH-2 instead use `SDK Extras/` with: `Assembly-CSharp/` (dummies), `SLZ.Marrow/` (118 files, now redundant), `SLZ.Marrow.SDK/` (SDK editor scripts), `SLZ.Algorithms/`, `StubClasses/` (27 ML-Agents/OpenXR stubs), `NavMeshComponents/`, `Curve/`, `Cartridges/` (16 assets), `Magazines/` (24), `Projectiles/` (14), `HandPoses/` (30), `AnimationsBlanks/`, `Editor/`, `Examples/`.

| Zip item | Purpose | Functional? |
|---|---|---|
| `SLZ.Interaction.InteractableIcon`, RootMotion `PuppetMasta.*` | component shapes the game defines in `Assembly-CSharp.dll` | dummy |
| `StubClasses/` (27) | ML-Agents + OpenXR stubs so the vendored zip scripts compile | dummy |
| `Editor/ExtendedSDKSetup.cs` | rewrites `ProjectSettings/TagManager.asset` on every script reload (see §7) | **functional** — and destructive |
| `Editor/GunValidation.cs`, `MagazineValidation.cs`, `SwordValidation.cs`, `SharedValidation.cs` | menu items `Tools/Validate Gun Prefab`, `Tools/Validate Magazine Prefab`, `Tools/Validate Sword prefab`; check host/grip/socket wiring [src: ext/Marrow-ExtendedSDK/SDK Extras/Editor/GunValidation.cs:16] | **functional** |
| `Data/HandPose`, `Data/PhysicsMaterials`, `Cartridges/Magazines/Projectiles` assets | ready-made data for guns | data |
| `Plugins/*.dll` | resolve the package's asmdef references | functional (precompiled) |

## 6. Authoring workflows

### 6.1 Custom gun from `Minimal Rifle with Mag and Projectile`

Reference example (original/PATCH-2 only): `ext/Marrow-ExtendedSDK/Examples/Minimal Rifle with Mag and Projectile/`. Its readme: *"This is a minimal example, of replacing the magazine, cartridges, and projectile."* [src: ext/Marrow-ExtendedSDK/Examples/Minimal Rifle with Mag and Projectile/Readme.txt:5].

**Hierarchy (parsed from `MinimalRifle.prefab`):**

| Node | Components |
|---|---|
| `MinimalRifle` (root) | `Animator`, `Rigidbody`, `GunSFX`, `ImpactSFX`, `RigidbodySettings`, **`Gun`**, `SlideVirtualController`, `RifleVirtualController`, `InteractableHost` |
| `Charging Slider` | `InteractableIcon`, `SphereCollider`, `TargetGrip`, `SlideMover`; children `Indicator Location`, `Charging Handle` (renderer) |
| `WeaponData` | `WeaponSlot` |
| `Mesh/*` | `Hand Grip`, `Barrel`, `Magazine Holder`, `Trigger`, `Stock`, `Gun Body`, `Barrel tip`, indicator renderers (colliders on each) |
| `Sockets/Ammo Socket` | `SphereCollider`, **`AmmoSocket`**, layer 18 `Socket`; child `GripCapsule` (`TargetGrip`, `InteractableIcon`, `SphereCollider`, layer 15) |
| `Grips/*` | 7 grips: `Stock Grip Top/Bottom`, `Barrel Grip`, `Barrel Tip Grip`, `Gun Body Grip Top/Front`, `Handle Grip` (`CylinderGrip`/`TargetGrip`/`ForcePullGrip` + `InteractableIcon` + collider), all on layer 15 `Interactable` |
| `ImportantPoints/*` | `Case_5.56_Next`, `Case_5.56_Chamb`, `EjectPoint`, `Chamb_Case`, `Chamb_Cart`, `TrackTarget`, `FirePoint`, `CenterOfMass`, `ShoulderPoint` |

**`Gun` serialized fields visible in the example** (`MinimalRifle.prefab:481+`): `parent`, `isSilenced`, `roundsPerMinute` (700), `muzzleVelocity` (950), `fireMode` (1 = SEMIAUTOMATIC), `fireCurve`, `returnCurve`, `isSlideLockedOnEmpty`, `muzzleFlareSpawnable` (crateRef + policyData), `animator`, `host`, `internalMagazine`, `defaultMagazine`, `defaultCartridge`, `slideVirtualController`, `chargingHandleHelperRenderer`, `magazineHelperRenderer`, `triggerGrip`, `gunSFX`, `shellSpawnTransform`, `shellOrientationTransform`, `firePointTransform`, `nextCartridgeGameObject`, `chamberedCaseGameObject`, `chamberedCatridgeGameObject`.

**Magazine prefab** (`MinimalMagazine.prefab`): root `Rigidbody`, `ImpactSFX`, **`Magazine`**, `RigidbodySettings`, `InteractableHost`; `Plug` (`SphereCollider`, `AmmoPlug`, layer 19 `Plug`); `Mesh`; `Grips/Main Grip` (`TargetGrip`, `InteractableIcon`, `ForcePullGrip`, `BoxCollider`); `ImportantPoints/{First Cartridge, InsertPoint, Second Cartridge}`. Wire `magazinePlug`, `insertPointTransform`, `firstCartridgeTarget`, `secondCartridgeTarget`, `grip` on `Magazine`.

**Data chain:**

1. `ProjectileData` → prefab with `Projectile` + collider (`MinimalProjectile.prefab`).
2. `CartridgeData` → `projectile`, `cartridgeSpawnable`, `cartridgeCaseSpawnable` (case prefab: `FirearmCartridge` + `ShellSFX`).
3. `MagazineData` → `spawnable` (mag prefab crate), `platform` (`CustomRifle` in the example), `rounds` (30).
4. `Gun` → `defaultMagazine` / `defaultCartridge` point at those assets.

**Packaging / test loop:**

1. Create a pallet + pallet barcode (SDK workflow; see `BuildPallet.md` / `PalletsAndCrates.md`).
2. Create a `SpawnableCrate` asset (`SpawnableCrate.cs`, GUID `34569ddb84e20304981812b1c448d930`) for the rifle, magazine, cartridge, cartridge case and projectile; set `_mainAsset` to the prefab (`Minimal Rifle.asset:29`, `_title: Minimal Rifle`).
3. Set `Assigned Pallet`, barcode, title, description, tags, and the `SpawnPolicyData`.
4. Validate with `Tools/Validate Gun Prefab` (old forks only) — it checks host, grips, socket layers [src: ext/Marrow-ExtendedSDK/SDK Extras/Editor/GunValidation.cs:16-35].
5. Pack the pallet with the SDK packer, then load the `.pallet` in BONELAB and spawn from the menu.
6. Iterate in-editor first: play mode exercises the SDK's Addressables/warehouse path. [INFERENCE] the gun cannot actually fire in the editor because the dummy methods are empty; do the behavioural test in game.

> Warning: old example prefabs reference the pre-1.2.1 namespaces/GUIDs (`SLZ.Props.Weapons.Gun`, `SLZ.Interaction.CylinderGrip`). Treat them as a **structural reference** and rebuild components from the package's `SLZ.Marrow.*` types instead of importing the prefab and expecting it to bind.

### 6.2 Simple spawnable item from `SimpleCanItem`

Source: `ext/Marrow-ExtendedSDK/Examples/SimpleCanItem/` (`SimpleCanItem.prefab`, `canlol.fbx`).

Parsed hierarchy: `SimpleCanItem` → `Grips/Cylinder Grip` (`CylinderGrip`), `Mesh`.

Recipe:

1. New empty GameObject, add mesh child (`canlol.fbx`), add a `BoxCollider`/`CapsuleCollider` on the root.
2. `Rigidbody` (mass ≈ 0.2–1), `InteractableHost` on the root.
3. `CylinderGrip` on a child at the grab point. Layer must be `Interactable` (15); sleeves go on `Socket` (18) and magazine plugs on `Plug` (19) — see `MarrowLayers` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Interaction/MarrowLayers.cs:3-22]. The example uses exactly 15/18/19.
4. Optional: `ImpactSFX`, `InteractableIcon`.
5. Create a `SpawnableCrate`, assign the prefab, barcode + pallet, pack.

The example prefab itself uses `InteractableHost`, `CylinderGrip`, `ImpactSFX`, `InteractableIcon` — all zip/package dummies, so it is only as current as the fork you took it from.

### 6.3 NPC / PuppetMaster caveats

- There are **two** PuppetMaster families in the game:
  - `SLZ.Marrow.PuppetMasta.*` — 47 classes in `SLZ.Marrow.dll`, covered by 25 package dummies (incomplete).
  - `PuppetMasta.*` (RootMotion) — 26 classes in `Assembly-CSharp.dll`, covered only by zip dummies (PATCH-2 29 files, MAINTAINED 15).
- PATCH-2's README is explicit: adding its PuppetMaster scripts makes existing NPC references go missing — *"some script references on NPCs will be MISSING! … delete your puppetmaster/behavior/NPC dummy scripts that you used prior … as there will be conflicts"* [src: ext/Marrow-ExtendedSDK-PATCH-2/README.md:7].
- Never mix a zip's `PuppetMasta/` with the package's `SLZ/Marrow/PuppetMasta/` *and* a third-party PuppetMaster asset. Duplicate class names in `PuppetMasta` are the classic source of `already contains a definition`.
- `PuppetMasta.BehaviourPuppet` (RootMotion namespace) was not found in the current `Assembly-CSharp.dll` class list [UNVERIFIED: `ilspycmd -l c` grep returned no match]; the SLZ equivalent `SLZ.Marrow.PuppetMasta.BehaviourPuppet` does exist.
- Behaviour is entirely game-side; the dummies only allow the component to exist on a prefab.

## 7. Compatibility and failure modes

### 7.1 Version pairing (most important)

| Package | Zip that matches | Why |
|---|---|---|
| `com.stresslevelzero.marrow.sdk.extended` **1.2.1** | MAINTAINED (2026-07-24) or Labworks | their `Data/` assets reference the package's dummy GUIDs (e.g. `HandPose` `c8dee6e9…` resolves inside `MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/HandPose.cs`) |
| same | PATCH-2 | compiles, but examples/data use pre-1.2 GUIDs and old namespaces |
| same | original | same problem, and the repo is archived |
| Kairus101-era package | original / PATCH-2 | the only combination those zips were authored for |

A project still on **official 1.2.0** cannot simply add Extended on top: every dummy type duplicates a type in the official package regardless of whether that version is 1.2.0 or 1.2.1, so the official SDK must be removed first (§3.4).

Verified stale references: 6 distinct script GUIDs in the original and PATCH-2 zips resolve to **no** file in any fork or in 1.2.1 — affecting `SDK Extras/Cartridges/*.asset`, `Magazines/*.asset`, `Projectiles/*.asset`, `GunCartridgePolicyData`/`GunMagazinePolicyData`, `Curve/*.asset`, and the example's `MinimalCartridgeData`/`MinimalMagazineData`/`MinimalProjectileData`. MAINTAINED/Labworks leave only 2 unresolved refs, both inside ML-Agents test prefabs.

Namespaces drifted between patches:

| Old dummy (zip) | Current game type | Where |
|---|---|---|
| `SLZ.Props.Weapons.Gun` [src: ext/Marrow-ExtendedSDK/SDK Extras/Assembly-CSharp/SLZ/Props/Weapons/Gun.cs:19] | `SLZ.Marrow.Gun` | `SLZ.Marrow.dll` |
| `SLZ.Interaction.CylinderGrip` [src: ext/Marrow-ExtendedSDK/SDK Extras/Assembly-CSharp/SLZ/Interaction/CylinderGrip.cs:5] | `SLZ.Marrow.CylinderGrip` | `SLZ.Marrow.dll` |
| `SLZ.Interaction.InteractableHost` | `SLZ.Marrow.InteractableHost` | `SLZ.Marrow.dll` |
| `SLZ.Interaction.InteractableIcon` | unchanged (`SLZ.Interaction.InteractableIcon`) | `Assembly-CSharp.dll` |

Only the last one still matches; the first three exist in old zips with obsolete namespaces and therefore must not be used to build new content.

### 7.2 Symptom → cause → fix

| Symptom | Cause | Fix |
|---|---|---|
| `The namespace 'X' already contains a definition for 'Y'` | official SDK + Extended installed together, or two zip folders | uninstall `Marrow SDK`/`Marrow Backlot`; keep one `Assets/Marrow-ExtendedSDK-*` |
| `The type or namespace name 'X' does not exist in the namespace 'Y'` | git package installed, zip not extracted | extract the zip's contents into `Assets/` [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:90-92] |
| Assembly/asmdef error naming `SLZ.Algorithms`, `SLZ.ModIO`, `SLZ.Marrow.VoidLogic.*` | zip `Plugins/*.dll` missing | restore `Plugins/` from the same fork |
| Prefab component shows *Missing (Mono Script)* in the editor | GUID not in project: wrong fork, stale example, or re-GUIDed script | use the matching-generation zip; re-add the component from the package's `SLZ.Marrow.*` type |
| Component present but nothing happens in game | expected: dummy has no implementation | test in BONELAB, not in the editor |
| Prefab works in editor, breaks in game | dummy namespace no longer exists in the game (`SLZ.Props.Weapons.Gun`, `SLZ.Interaction.CylinderGrip`) | rebuild with `SLZ.Marrow.*` components |
| NPC script refs vanish after switching to PATCH-2 | added PuppetMaster dummies re-GUIDed existing components | delete the older PuppetMaster/NPC dummies, then re-assign [src: ext/Marrow-ExtendedSDK-PATCH-2/README.md:7] |
| `Could not find a part of the path … catalog.json` on pack | any compile error, or missing Windows/Android build modules | fix Console errors; add IL2CPP + Android modules [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:96-106] |
| `No 'git' executable was found` | Git missing or not on PATH | install Git, add `C:\Program Files\Git\cmd` |
| `fatal: not in a git directory` during package add | Unity project path not a git safe directory | `git config --global --add safe.directory "<project path>"` [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:63] |
| Custom tags/layers wiped after import | `SDK Extras/Editor/ExtendedSDKSetup.cs` rewrites `ProjectSettings/TagManager.asset` on every script reload unless the tag `NoFootBall` exists [src: ext/Marrow-ExtendedSDK/SDK Extras/Editor/ExtendedSDKSetup.cs:8-17] | delete the script (only original/PATCH-2 have it) or add that tag before importing |
| Backlot prefabs missing | official Backlot installed, or none | install Marrow Backlot Standalone via git [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:43] |
| Everything compiles, but the SDK menus are absent | pre-existing `CS####` errors elsewhere | clear all compile errors first [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:93-94] |
| Updating the zip leaves old scripts behind | stale folder contents | delete `Assets/Marrow-ExtendedSDK-*` entirely before extracting the new zip [src: ext/Marrow-ExtendedSDK-MAINTAINED/README.md:21-22] |

### 7.3 Update policy

- The dummy set is only valid for the game build it was decompiled from. A BONELAB patch can rename/move types and silently invalidate prefabs; the fix is to update the **package** (dummies ship there) and re-check `SLZ.Marrow.*` names.
- The zip is data + plugins; it changes less often, but hand-pose/physics-material GUIDs must still match the package.
- `link.xml` in the package preserves `SLZ.Marrow.MarrowSettings` and Unity collections from IL2CPP stripping [src: ext/MarrowSDKExt/link.xml:1-14] — do not delete it.
- Because Extended is MIT and unofficial, there is no support guarantee; SLZ updates may obsolete it at any time [src: ext/Marrow-ExtendedSDK/README.md:24-25].

## Verification notes

- File counts: `find <repo> -name '*.cs' | wc -l` per fork → 1574 / 2181 / 1727 / 1884 / 989; prefab and `.asset` counts likewise. Hand-pose and physic-material counts from `find` on `Data/` and `SDK Extras/`.
- Git dates/archival: `git -C <repo> log -1` for local timestamps, `api.github.com/repos/<owner>/<repo>` for `archived`, `pushed_at`, stars, fork parents.
- Package identities: read `ext/MarrowSDKExt/package.json`, `bl/package.json`, and the local official Backlot `package.json`. Registry checks: `com.stresslevelzero.marrow.sdk` → 1.2.1; `com.stresslevelzero.marrow.sdk.extended` → HTTP 404; `com.unity.render-pipelines.universal` → `8148.0.7-4` "SLZ's modified URP".
- Dummy proof: empty method bodies in `Gun.cs:623-633`, `AvatarExtension.cs:5-24`, `Magazine.cs:14-45`; `using Cpp2IlInjected;` in `IRecycleListenable.cs:2`.
- Assembly mapping: `ilspycmd -l c Il2CppSLZ.Marrow.dll` (987 lines of classes) and `ilspycmd -l c Assembly-CSharp.dll` (2084) were grepped per type. `Gun`, `Magazine`, `AmmoGroup`, `AmmoInventory`, `AmmoSocket`, `CartridgeData`, `AvatarExtension`, `DecalProjector`, `PhysXUtils`, `IRecycleListenable`, `FadeVolume` exist **only** in `Il2CppSLZ.Marrow.dll`; `InteractableIcon` and `PuppetMasta.*` only in `Assembly-CSharp.dll`; `SLZ.Marrow.PuppetMasta.*` (47) in `Il2CppSLZ.Marrow.dll`, `PuppetMasta.*` (26) in `Assembly-CSharp.dll`.
- `[OriginalName(...)]` evidence: `ilspycmd -t Il2CppSLZ.Marrow.Gun Il2CppSLZ.Marrow.dll` prints `[OriginalName("SLZ.Marrow.dll", "", "FireMode")]`; `-t Il2CppSLZ.Interaction.InteractableIcon Assembly-CSharp.dll` prints `[OriginalName("Assembly-CSharp.dll", "", "Flip")]`.
- GUID analysis: `.cs.meta` guids read directly; prefab `m_Script` GUIDs mapped against a 6133-entry guid map built from the official 1.2.1 package plus all forks. Original/PATCH-2 → 6 unresolved distinct script GUIDs; MAINTAINED/Labworks → 2 (ML-Agents test prefabs only).
- Prefab hierarchies and component lists were parsed from the YAML (GameObject/Transform/MonoBehaviour blocks) rather than eyeballed.
- NOT verified: runtime substitution behavior of dummies in a built bundle (no BONELAB session was run); the exact Unity lookup rule for a namespace-drifted dummy.

## Open questions

- Does the runtime resolve a bundle's script reference by (namespace+class) alone, or does the assembly name have to match? Old zips ship `SLZ.Props.Weapons.Gun` inside `Assembly-CSharp`; if assembly identity were required, those prefabs could never bind. Only an in-game load test would settle it.
- Why does the game expose both `PuppetMasta` (RootMotion, `Assembly-CSharp.dll`) and `SLZ.Marrow.PuppetMasta` (`SLZ.Marrow.dll`) — which one do shipped NPC prefabs actually use? Not determined.
- The extended package's asmdef references `SLZ.Algorithms`/`SLZ.ModIO`/`VoidLogic` but ships none of those DLLs, while the official 1.2.1 asmdef has an identical reference list and also ships none. Where a working official project gets them is unresolved (the zip's `Plugins/` covers Extended).
- `BehaviourPuppet` in the RootMotion `PuppetMasta` namespace appears in PATCH-2's dummies but not in the current `Assembly-CSharp.dll` class list; whether that component is dead or renamed is unknown.
