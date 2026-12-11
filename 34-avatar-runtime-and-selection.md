---
title: Avatar runtime, selection, save, and multiplayer
applies_to: BONELAB 1.744.58126 / Marrow SDK 1.2.0–1.2.1 / BoneLib 3.1.4 (installed, 3.2.1-era APIs) / LabFusion 1.14.3 / Extended 1.2.1
confidence: high for decompiled type/member names and signatures; medium for native method bodies and lifecycle ordering; low for Quest-specific behavior
last_verified: 2026-12-11
---

# Avatar Runtime, Selection, Save, and Multiplayer

## TL;DR

- The player avatar is owned by **`SLZ.Marrow.RigManager`**. The swap entry point is `UniTask<bool> SwapAvatarCrate(Barcode barcode, bool cache = false, Action<bool> callback = null)`; `AvatarCrate` is only the warehouse crate, not the live body. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/RigManager.cs:286]
- Live body = `SLZ.VRMK.Avatar` under the rig. `RealHeptaAvatar : Avatar` is the real-world-measurement/calibration variant and must not receive copied network stats. [game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.Marrow.RealHeptaAvatar] [game: LabFusion.dll 1.14.3 › LabFusion.Patching.AvatarPatches]
- There is **no `AvatarManager`, `AvatarSpawner`, or current `NpcAvatar` type** in `Assembly-CSharp` / `Il2CppSLZ.Marrow`. `PlayerAvatarManager` loads the save selection; `RigManager` performs the swap. `NpcAvatar`, `ForceAvatar`, and `AvatarProxyMap` survive only in old Extended SDK Extras dumps.
- Selection UI is **`SLZ.UI.AvatarsPanelView : PanelView`**. It builds `avatarCrates`, `avatarFlatDictionary`, `avatarGroupDictionary`, paging counters, favorites, and cached previews from `AssetWarehouse.GetCrates<AvatarCrate>()`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/UI/AvatarsPanelView.cs:282]
- Save keys are **`current_avatar`**, **`fallback_avatar`**, and **`favorite_avatars`** inside `player_settings`; they are barcode strings, not `PlayerPrefs` keys. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/PlayerSettings.cs:374]
- `PlayerAvatarManager.LoadAvatarFromSaveDataAsync()` reads `currentAvatar` and `fallbackAvatar` locals and awaits two operations (a `UniTask` and a `UniTask<bool>`), which is the best available evidence of the try-current-then-fallback sequence. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/PlayerAvatarManager.cs:23]
- Validate before swapping: `Barcode.IsValidString`, `AssetWarehouse.Instance.TryGetCrate<AvatarCrate>(barcode, out var crate)`, then `crate.LoadAsset(...)` or `RigManager.SwapAvatarCrate`. `AvatarCrateReference.Crate` is null when the barcode is absent. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:352] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateReference.cs:86]
- BoneLib exposes `Player.RigManager`, `Player.Avatar`, `Hooking.OnSwitchAvatarPrefix/Postfix`, and stock barcode constants; it does not wrap the swap call. Use `RigManager.SwapAvatarCrate` directly. [game: BoneLib.dll › BoneLib.Player] [game: BoneLib.dll › BoneLib.Hooking]
- LabFusion sends `PlayerRepAvatarData { SerializedAvatarStats Stats; string Barcode; }`; remote rigs apply it through `RigAvatarSetter`, which downloads the missing crate if allowed and falls back to the calibration avatar. [game: LabFusion.dll 1.14.3 › LabFusion.Network.PlayerRepAvatarData] [game: LabFusion.dll 1.14.3 › LabFusion.Entities.RigAvatarSetter]
- Authoring fields, bone requirements, and editor validation live in [12-avatar-and-rig-authoring.md]; FBX/crate packing lives in [33-avatar-modding-and-import.md]; measured budgets and case studies live in [35-avatar-performance-and-case-studies.md].

## 1. Runtime assembly and type map

Two assemblies matter. `Il2CppSLZ.Marrow.dll` contains the Marrow/VRMK types; `Assembly-CSharp.dll` contains `SLZ.UI` and `SLZ.Bonelab` game types. BoneLib and LabFusion are separate MelonLoader assemblies.

| Type | Assembly / namespace | Role |
|---|---|---|
| `RigManager` | `Il2CppSLZ.Marrow.dll` / `SLZ.Marrow` | Player rig hub; owns `avatar`, `AvatarCrate`, cache, swap coroutine, swap events |
| `SLZ.VRMK.Avatar` | `Il2CppSLZ.Marrow.dll` / `SLZ.VRMK` | Live body component: measurements, meshes, audio, hand schematics |
| `RealHeptaAvatar` | `Il2CppSLZ.Marrow.dll` / `SLZ.Marrow` | `Avatar` subclass with real-world defaults and overridden measurement methods |
| `AvatarExtension` | `Il2CppSLZ.Marrow.dll` / `SLZ.VRMK` | `MonoBehaviour` hook for `OnWriteTransforms` / `OnRefreshBodyMeasurements` |
| `AvatarGrip` | `Il2CppSLZ.Marrow.dll` / `SLZ.Marrow` | `Grip` subclass wired to `PhysicsRig` and body rigidbodies |
| `PlayerAvatarArt` | `Il2CppSLZ.Marrow.dll` / `SLZ.Marrow` | Head/hair visibility and third-person camera art layer |
| `Mirror` | `Il2CppSLZ.Marrow.dll` / `SLZ.Marrow` | Reflection rig with its own `Reflection` avatar and `_cachedReflections` |
| `AvatarCrate` | `Il2CppSLZ.Marrow.dll` / `SLZ.Marrow.Warehouse` | Empty `SpawnableCrate` subclass; asset + preview mesh |
| `AvatarCrateReference` | `Il2CppSLZ.Marrow.dll` / `SLZ.Marrow.Warehouse` | Serializable barcode reference with `.Crate` |
| `AvatarsPanelView` | `Assembly-CSharp.dll` / `SLZ.UI` | In-game avatar selection panel |
| `PlayerAvatarManager` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | Level-side save-avatar loader and override |
| `AvatarDice` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | Physical die that randomly selects from a list |
| `AvatarGun` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | Avatar blaster that swaps another rig |
| `AvatarPedestal` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | Gacha/unlock pedestal |
| `RandomAvatar` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | Simple randomizer with `RANDOMAVATAR()` |
| `PlayerAvatarDecorator` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | Level-level forced avatar and swap lock |
| `AvatarDecorator` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | `SpawnDecorator` that assigns an avatar to a spawned object |
| `BonelabAvatarLevelGameControl` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | Avatar-gacha level flow |
| `PullCordDevice` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | Body log: avatar list, preview, `ForceAvatarChange` |
| `HubModule_AvatarSelect` | `Assembly-CSharp.dll` / `SLZ.Bonelab` | Hub confirmation module with `onConfirm` |
| `AvatarConsoleCommand` | `Assembly-CSharp.dll` / `SLZ.Bonelab.Console` | Built-in console command `avatar` |
| `LocalAvatar` | `LabFusion.dll` / `LabFusion.Player` | Local player's avatar barcode, stats, override, height override |
| `RigAvatarSetter` | `LabFusion.dll` / `LabFusion.Entities` | Per-remote-player avatar download/swap state machine |
| `PlayerRepAvatarData` / `PlayerRepAvatarMessage` | `LabFusion.dll` / `LabFusion.Network` | Wire payload and handler for a player's avatar |
| `SerializedAvatarStats` | `LabFusion.dll` / `LabFusion.Data` | 420-byte body measurement snapshot; `CopyTo(Avatar)` |
| `AvatarCosmeticPoint` | `LabFusion.dll` / `LabFusion.Marrow.Integration` | Index marker placed on avatars for cosmetics |

Absent from the current game assemblies (verified by listing all types and grepping for `Avatar`): `NpcAvatar`, `AvatarProxyMap`, `ForceAvatar`, `AvatarManager`, `AvatarSpawner`. Old Extended `SDK Extras` contain the first three. [src: ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/SLZ/VRMK/NpcAvatar.cs:6] [src: ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/ForceAvatar.cs:12] [src: ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/AvatarProxyMap.cs:8]

> Access-modifier warning: Il2CppInterop wrappers often expose private game methods as `public unsafe` shims. Treat the Extended dummy source (which preserves C# visibility) as authoritative for what a code mod can call. Example: `AvatarGun.SwapAvatar` is private in the dummy but appears public in the interop wrapper. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/AvatarGun.cs:163] `[INFERENCE]`

## 2. `RigManager` avatar surface

The Extended authoring facsimile preserves the serialized fields and tooltips; the IL2CPP interop assembly preserves the runtime method signatures. Both agree on the member set.

| Member | Type | Access / notes |
|---|---|---|
| `_avatar` | `SLZ.VRMK.Avatar` | `[SerializeField]`, `[ReadOnly(false)]`, tooltip says to change the scene avatar use **Avatar Override** [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/RigManager.cs:106-110] |
| `_avatarOnDeck` | `Avatar` | Staged next avatar; not serialized |
| `_avatarDirty` | `bool` | Dirty flag applied by the rig update |
| `_avatarID` | `string` | String avatar identity |
| `_avatarCrate` | `AvatarCrateReference` | Scene override, tooltip: “Overrides the avatar for the scene (overrides the loaded avatar)” [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/RigManager.cs:118-120] |
| `_calibrationAvatar` | `Avatar` | Calibration body; `calibrationAvatarBarcode` is private |
| `_avatarCache` | `SerializableDictionary<Barcode, Avatar>` | Per-barcode live-avatar cache [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/RigManager.cs:127] |
| `onAvatarSwapped` | `Action` | Fires after a swap completes |
| `onAvatarSwapped2` | `Action<Barcode>` | Same event with the barcode |
| `OnPreAvatarEarlyUpdate` | `Action` | Called before avatar early update |
| `OnPostLateUpdate` | `Action` | Called after late update |
| `avatar` | `Avatar` | Public getter; private setter |
| `avatarID` | `string` | Public getter |
| `HasInitialAvatar` | `bool` | Public getter; true once an initial avatar is applied |
| `AvatarCrate` | `AvatarCrateReference` | Public get/set; setting it is data-only, not a swap |
| `CalibrationAvatar` | `Avatar` | Public get/set |

Methods:

| Signature | Access | Meaning |
|---|---|---|
| `UniTask<bool> SwapAvatarCrate(Barcode barcode, bool cache = false, Action<bool> callback = null)` | public | Async crate→instance→rig swap; returns success |
| `void SwapAvatar(Avatar newAvatar)` | public | Apply an already-instantiated `Avatar`; no crate resolution |
| `bool SwitchAvatar(Avatar newAvatar)` | private | Internal apply step used by the swap path |
| `Rig GetPhysInputRig()` | public | Physics input rig |
| `void SwitchBodyState(BodyState bState)` | private | `OnFoot`, `Seated`, `ActiveRagdoll`, `Ragdoll` |
| `static ComponentCache<RigManager> Cache` | public | Global rig lookup |

**What is verified vs inferred.** The signature, fields, events, and cache type are verified from source/interop; the native body of `SwapAvatarCrate` is not visible in IL2CPP. The best evidence for its sequence is LabFusion's public-API reimplementation: resolve `AvatarCrate` from the barcode (null → callback false), `crate.LoadAsset`, instantiate/parent to the rig, `rm.SwapAvatar(avatarComponent)` and wait until `rm.avatar == avatarComponent`, then set `rm._avatarCrate`, invoke `onAvatarSwapped` + `onAvatarSwapped2(barcode)`, and callback true. Every step uses a real field/event, and the ordering is consistent with `_avatarOnDeck`/`_avatarDirty`; treat it as `[INFERENCE]`, not proof the native method is identical. [game: LabFusion.dll 1.14.3 › LabFusion.Extensions.RigManagerExtensions+CoWaitAndSwapAvatarRoutine]

**Cache, events, staging.** `cache` is a `bool` on the swap state machine and `_avatarCache` is `SerializableDictionary<Barcode, Avatar>`; the exact branch is `[UNVERIFIED]` (do not assume read-through vs write-back). `SwapAvatar(Avatar)` does not set `AvatarCrate` and does not fire `onAvatarSwapped` in Fusion's manual path, so callers of `SwapAvatar` must do both. `_avatarDirty` and `EarlyUpdate` imply the swap is staged and applied on a later update; reading `rm.avatar` in the same frame can return the old body. [game: LabFusion.dll 1.14.3 › LabFusion.Player.LocalAvatar.RefreshAvatar] `[INFERENCE]`

## 3. Runtime `Avatar` vs the authoring component

`SLZ.VRMK.Avatar` in the SDK is a data bag; the game type adds body computation and runtime-only state. The full serialized field tables are in [12-avatar-and-rig-authoring.md] §1; do not duplicate them here.

Verified runtime-only/public surface:

| Member | Signature / type | Use |
|---|---|---|
| `height` | `float` get | Measured avatar height |
| `eyeHeight` | `float` get | Eye height used for all ratios |
| `heightPercent` / `eyeHeightPercent` | `float` get | Relative proportions |
| `massTotal` | `float` get | Total mass computed from segments |
| `PrecomputeAvatar()` / `PrecomputeAvatar(float eyeHeight)` | `virtual void` | Build measurements before/after scale |
| `RefreshBodyMeasurements()` | `virtual void` | Recompute from current transforms |
| `RefreshBodyMeasurements(Avatar calibrationAvatar)` | `virtual void` | Copy/derive from a calibration avatar |
| `SetTorsoFromCircumferences(float chestPerc, float underbustPerc, float waistPerc, float hipsPerc)` | `void` | Body-vitals path |
| `SetPlayerWingspan(float wingspan, float height)` | `virtual void` | Body-vitals path |
| `SetPlayerInseam(float inseem, float height)` | `virtual void` | Body-vitals path |
| `ComputeMass(float normalizeTo82 = 0.5f)` | `void` | Mass model |
| `ComputeBaseStats()` | `void` | Derived stats |
| `SetBounds(SkinnedMeshRenderer renderer, bool isHead = false)` | `void` | Bounds update |
| `TempCopyHands(Avatar inAvatar)` | `void` | Hand pose copy |
| `GuessLimbAxis(...)` | `static` | Bone-axis inference |

[game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.VRMK.Avatar]

`Avatar` also exposes the standard Humanoid transform properties (`hips`, `spine`, `chest`, `head`, `leftHand`, …), `hasUpperChest`, `eyeCenterOverride`, `eyeOffset`, `wristLf`, `wristRt`, and the body/head/hair mesh arrays. Field names and defaults are in doc 12; runtime init order is `PrecomputeAvatar` → `RefreshBodyMeasurements` → `ComputeMass`/`ComputeBaseStats`. `[INFERENCE]`

**`RealHeptaAvatar`.** Adds `realWorldHeight` and a large set of `_*Default` baseline measurements, and overrides `PrecomputeAvatar(float)`, `RefreshBodyMeasurements(Avatar)`, `SetPlayerWingspan`, and `SetPlayerInseam`. LabFusion explicitly refuses to copy remote `SerializedAvatarStats` onto a `RealHeptaAvatar`, so treat it as the local calibration/real-world body, not a normal avatar. [game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.Marrow.RealHeptaAvatar] [game: LabFusion.dll 1.14.3 › LabFusion.Patching.AvatarPatches]

**`PlayerAvatarArt`.** Current game type is `SLZ.Marrow.PlayerAvatarArt` with `_openCtrlRig` (`OpenControllerRig`), `scale`, `SetAvatar()`, `EnableHead/DisableHead`, `EnableHair/DisableHair`, `OnPreAvatarEarlyUpdate()`, `OnPostAvatarArt()`, and `OnSpawnStateChanged(bool isPaused)`. Older Extended dumps have `SLZ.VRMK.PlayerAvatarArt` with `_rigManager` instead; this is version drift, not two live types. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PlayerAvatarArt.cs:6] [src: ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/SLZ/VRMK/PlayerAvatarArt.cs:7]

**`AvatarExtension`.** Subclass `SLZ.VRMK.AvatarExtension` and override `OnWriteTransforms()` (after animation/pose writes) or `OnRefreshBodyMeasurements()` (after body recompute). `_avatar` is `protected`, `Awake` is `protected virtual`, and both hooks are `public virtual`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/VRMK/AvatarExtension.cs:5]

**Mirrors.** `Mirror` keeps `_reflection` and `_cachedReflections` (`SerializableDictionary<Barcode, Avatar>`), exposes `Reflection`, and has `UniTask SwapReflectionAvatar()` plus `UniTask SwapReflectionAvatar(Barcode barcode)`. `AvatarsPanelView` calls its own `SwapReflectionAvatar(Barcode)`; a mirror does not automatically inherit the player's new body on the same frame. [game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.Marrow.Mirror] [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/UI/AvatarsPanelView.cs:460]

## 4. Avatar lifecycle

### 4.1 Boot and menu

`AssetWarehouse` loads pallets and catalogs; `OnReady(Action)` fires immediately if `ready` is already true, and `InitialLoaded` is the public readiness flag. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:126]

Startup/menu controls read the save and preview the avatar. `GameControl_startup` has `avatarTransform`, `avatarMeshFilter`, `avatarName`, `avatarMeshScaleTune`, a private `AvatarCrate avatarCrate`, and `public UniTask LoadAvatarFromSaveDataAsync()`; `SetPreviewMesh(AvatarCrate)` is private. `GameControl_MenuVoidG114` has the same fields/loader. The preview is a mesh swap (`avatarMeshFilter` + `avatarName`), not a live rig swap, so opening the menu does not change `RigManager.avatar`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/GameControl_startup.cs:266] [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/GameControl_startup.cs:411]

`AvatarsPanelView` populates from the warehouse when activated/level-loaded; `PopulateMenuAsync()` is public, `PopulateMenu()`/`UpdatePageItems` are private. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/UI/AvatarsPanelView.cs:426]

### 4.2 Save keys

The live save schema is `player_settings` inside the save JSON. Avatar keys are barcode strings:

| JSON key | C# property | Type |
|---|---|---|
| `current_avatar` | `PlayerSettings.CurrentAvatar` | `string` |
| `fallback_avatar` | `PlayerSettings.FallbackAvatar` | `string` |
| `favorite_avatars` | `PlayerSettings.FavoriteAvatars` | `List<string>` |

[src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/PlayerSettings.cs:360] [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/PlayerSettings.cs:374] [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/SaveData/PlayerSettings.cs:388]

These are **not** `PlayerPrefs` keys and not per-mod preferences. The full save model, ciphertext handling, and migration are in [22-save-data-progression.md]. `modified` is a string timestamp; `active_save_game` is a filename, not an avatar.

### 4.3 Level load and `PlayerAvatarManager`

`PlayerAvatarManager` is the level-side component: `public bool loadAvatarFromSaveData`, private `_hasAvatarOverride`, private `Start()`, `public UniTask LoadAvatarFromSaveDataAsync()`, and `public void OverrideAvatar(Barcode barcode, bool cached)`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/PlayerAvatarManager.cs:51]

The async state machine has locals `currentAvatar` and `fallbackAvatar` and awaits one `UniTask` plus one `UniTask<bool>`, matching “read settings → try current → fall back”. The native body is not in the dummy, so the order is `[INFERENCE]`; the two local names and two awaiters are verified. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/PlayerAvatarManager.cs:23]

A level can force an avatar with `PlayerAvatarDecorator`:

- `[RequireComponent(typeof(PlayerMarker))]`
- header: “Use this to force player into an avatar at the start of a level”
- `public AvatarCrateReference overrideAvatar`
- `public bool preventSwap`
- lifecycle `OnSpawn`/`OnDespawn`/`OnLevelLoad`/`SwapAvatar`

[src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/PlayerAvatarDecorator.cs:9]

`RigManager` also has a serialized `_avatarCrate` scene override with the tooltip “Overrides the avatar for the scene (overrides the loaded avatar)”. It is private; use `PlayerAvatarDecorator` or the public `AvatarCrate` property in code. Setting `AvatarCrate` alone does not instantiate anything. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/RigManager.cs:118-120]

### 4.4 Swap sequence and rig rebuild

```text
barcode
  → AvatarCrateReference.Crate           (null if absent)
  → crate.LoadAsset / LoadAssetAsync     (GameObject prefab)
  → Instantiate + parent to RigManager
  → RigManager.SwapAvatar(Avatar)
  → Avatar.PrecomputeAvatar / RefreshBodyMeasurements / ComputeMass
  → PlayerAvatarArt.SetAvatar
  → rig body/pose rebuild, mirrors refresh
  → onAvatarSwapped, onAvatarSwapped2(barcode), callback(bool)
```

The first two steps and the `Avatar` methods are verified APIs. The rebuild and mirror steps are `[INFERENCE]` from `PlayerAvatarArt.SetAvatar`, `Mirror.SwapReflectionAvatar`, and the `PlayerAvatarArt` head/hair methods. `SwapAvatarCrate` itself may perform additional native work (colliders, body state, audio) that is not visible in IL2CPP.

Scene transitions: `PlayerAvatarManager`/`PlayerAvatarDecorator` run per level, and `AvatarsPanelView.OnLevelLoad` is private but exists. A mod that swaps once at boot will be overwritten by the level's save/override load. Re-apply on `Hooking.OnLevelLoaded` if the avatar must persist. `[INFERENCE]`

### 4.5 Crate validation

`AvatarCrate` is literally empty; all asset/crate behavior comes from `SpawnableCrate → GameObjectCrate → CrateT<GameObject>`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AvatarCrate.cs:7] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:19]

Minimum runtime checks:

```csharp
using Il2CppSLZ.Marrow.Warehouse;

static bool TryResolveAvatar(string barcode, out AvatarCrate crate)
{
    crate = null;
    if (string.IsNullOrWhiteSpace(barcode) || !Barcode.IsValidString(barcode))
        return false;
    return AssetWarehouse.Instance != null
        && AssetWarehouse.Instance.TryGetCrate(new Barcode(barcode), out crate)
        && crate != null;
}
```

`Barcode.IsValidString` is in `Barcode.cs`; `TryGetCrate<T>` is the generic warehouse lookup. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:139] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:352]

Additional crate-level signals:

| Member | Meaning |
|---|---|
| `crate.Barcode` | Canonical barcode; use this, not the input string |
| `crate.Tags` | Menu grouping tags; sparse in real mods |
| `crate.Pallet` | Owning pallet; Fusion derives a mod ID from it |
| `crate.Unlockable` / `crate.Redacted` | Lock/visibility flags used by `SLZ.Bonelab.CrateFilters` |
| `crate.MainAsset` | Must resolve to a GameObject prefab containing `SLZ.VRMK.Avatar` |

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:51] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:32]

The game ships `SLZ.Bonelab.CrateFilters` nested filters (`UnlockedCrateFilter`, `UnlockedAndNotRedactedCrateFilter`, `UnlockableNotUnlockedAndNotRedactedFilter`, `NonAvatarCrateFilter`, `NonRedactedCrateFilter`, …). Use these instead of reimplementing visibility rules. [game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.CrateFilters]

### 4.6 Failure and fallback

`AvatarCrateReference.Crate` returns null when the warehouse is not ready or the barcode is absent. The save loader carries a `fallbackAvatar` local (current → fallback), and LabFusion re-swaps to `MarrowGameReferences.CalibrationAvatarReference` on `false`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateReference.cs:86] [game: LabFusion.dll 1.14.3 › LabFusion.Player.LocalAvatar.SwapAvatarCrate]

Do not rely on the callback alone: Fusion's extension invokes `callback(false)` when the crate is null, but the native body is not visible. Validate first, use the callback, and bound the wait with your own timeout. `[UNVERIFIED]` for callback-always-fires.

### 4.7 Quest / menu differences

No Quest-only avatar type or assembly split was found: the same `RigManager`, `Avatar`, `AvatarsPanelView`, and `PlayerAvatarManager` are used. What differs is packaging (Android bundles, ASTC, platform pallet) and memory/perf headroom; `HelperMethods.IsAndroid()` is available for branching. Quest-specific avatar budgets are `[UNVERIFIED]`; see [23-quest-build-performance.md] and [35-avatar-performance-and-case-studies.md]. [game: BoneLib.dll › BoneLib.HelperMethods]

## 5. Selection UI and selection APIs

### 5.1 `AvatarsPanelView`

`AvatarsPanelView : PanelView` is the avatar page in the pop-up menu. It is a scene/prefab view with serialized references, not a runtime-constructed list.

Query/visibility controls:

| Field | Type | Meaning |
|---|---|---|
| `includeInternalAvatars` | `bool` | Include built-in game avatars (tooltip) |
| `includeExternalAvatars` | `bool` | Include mod avatars (tooltip) |
| `filterByTag` | `bool` | Enable tag grouping |
| `favoritesMode` | `bool` | Show favorites page |
| `avatarFavorites` | `AvatarCrateReference[]` | Serialized favorites |

[src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/UI/AvatarsPanelView.cs:195-202] [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/UI/AvatarsPanelView.cs:264]

Collections and paging:

| Field | Type | Meaning |
|---|---|---|
| `avatarCrates` | `List<AvatarCrate>` | Flat list currently displayed |
| `avatarFlatDictionary` | `Dictionary<Barcode, AvatarCrate>` | Barcode → crate lookup |
| `avatarGroupDictionary` | `Dictionary<string, List<AvatarCrate>>` | Tag → crates |
| `avatarGroupDictionaryIndex` | `List<string>` | Ordered tag list |
| `selectedTag` | `string` | Current group |
| `totalAvatars` | `int` | Filtered total |
| `numberOfPages` | `int` | Page count |
| `currentPage` | `int` | Active page |
| `cashedCurrentPage` / `cashedCurrentGroupPage` / `cashedCurrentAllPage` | `int` | Remembered page positions |

[src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/UI/AvatarsPanelView.cs:274-286]

Preview state: `previewTransform` (anchor), `cachedPreviews` (`Dictionary<Barcode, Avatar>`), `previewAvatar`, `isBodyMall`, plus `lights`/`lightMats`/`arrow` arrays. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/UI/AvatarsPanelView.cs:304]

Public methods a code mod can call:

| Method | Effect |
|---|---|
| `SwitchTab(int tab)` | Switch page/tab |
| `NextPage()` / `PrevPage()` | Page navigation |
| `SelectItem(int idx)` | Select a list item and update preview/details |
| `ConfirmSelection()` | Commit the selected avatar |
| `SelectSlot(int i)` | Select a slot button |
| `StatsDetailButton(int idx)` | Toggle stats detail |
| `BackButton()` | Leave group/subpage |
| `BodyLogSet()` / `DisconnectBodyLog(bool inHand = false)` | Body-log interaction |
| `Activate()` / `Deactivate()` | Panel lifecycle overrides |
| `PopulateMenuAsync()` | Rebuild from warehouse |

[src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/UI/AvatarsPanelView.cs:361-426]

`ConfirmSelection` is the only public “commit” entry. Its native body is not visible; based on the field names it writes the selected crate to the save/current avatar and calls the private `SwapAvatar(AvatarCrate)`. `[INFERENCE]` Do not call the private `SwapAvatar`/`SwapReflectionAvatar` directly; call `RigManager.SwapAvatarCrate` for an explicit swap.

The panel keeps a static `PlayerUnlocks u` and uses unlock/redaction filters. `PlayerUnlocks` exposes `UnlockCountForBarcode(Barcode)`, `IncrementUnlockForBarcode(Barcode)`, and `ClearUnlockForBarcode(Barcode)`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/UI/AvatarsPanelView.cs:339] [game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.SaveData.PlayerUnlocks]

**Tag and page behavior.** The panel's data model is clear: tags come from `crate.Tags`, groups are a dictionary, and pages are index ranges with cached positions. Real installed content shows both tagged and untagged avatars: across all 88 installed pallets (83 schema-v2 `*.pallet.json` + five schema-v1 `pallet.json`), 41 contain avatar crates; 154 avatar crates total (146 in the 83 v2 pallets); 82 of 154 crates carry at least one tag (top tags: `nitwit` 39, `Team Fortress 2` 39, `Half-Life` 18, `MGRR` 14); the remaining 72 are untagged, so tagged and untagged avatars are both well represented in the unfiltered list. [local: Mods/*.pallet.json, measured 2026-12-11]

### 5.2 Body log and hub

`PullCordDevice` (the body log) is the physical selection device:

| Member | Type | Meaning |
|---|---|---|
| `apv` | `AvatarsPanelView` | Linked panel |
| `avatarCrateRefs` | `AvatarCrateReference[]` | Hologram carousel |
| `avatarIndex` / `lastAvatarIndex` | `int` (private) | Carousel position |
| `bodyLogEnabled` | `bool` (setter only) | Enable/disable interaction |
| `bodyLogFirstUse` | `bool` | First-use animation |
| `ForceAvatarChange(AvatarCrateReference avatarRef, int stopIndex = -1)` | `void` | Public force-change with animation |
| `AddAvatarToPCD(Transform addPosition, SpawnableCrate addCrate)` | `void` | Public add-to-carousel |

[src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/PullCordDevice.cs:464] [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/PullCordDevice.cs:616] [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/PullCordDevice.cs:848]

`ForceAvatarChange` is the cleanest built-in way to force the local player onto an avatar with the body-log animation. It does not save the selection by itself; `ForceAvatar`'s legacy `saveAvatar` field suggests an older path did. `[INFERENCE]`

`HubModule_AvatarSelect` is intentionally tiny: `public UnityEvent onConfirm` and `public void CONFIRM()`. Wire the UnityEvent in the scene; do not expect a C# API to select an avatar. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/HubModule_AvatarSelect.cs:9]

`AvatarConsoleCommand` is the built-in console command **`avatar`**: `[ConsoleCommand("__builtin", "avatar", "Switch into avatar")]`. Use it for manual testing, not as a stable mod API. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/Console/AvatarConsoleCommand.cs:7]

### 5.3 BoneLib integration

BoneLib does not add a separate avatar manager. It exposes shortcuts:

| Member | Signature | Meaning |
|---|---|---|
| `Player.RigManager` | `static RigManager` | Current player rig |
| `Player.Avatar` | `static Avatar => RigManager.avatar` | Current live body |
| `Hooking.OnSwitchAvatarPrefix` | `event Action<Avatar>` | Before a swap |
| `Hooking.OnSwitchAvatarPostfix` | `event Action<Avatar>` | After a swap |
| `CommonBarcodes.Avatars.*` | `const string` | Stock avatar barcodes |
| `CommonBarcodes.Avatars.All` | `static readonly List<string>` | All stock barcodes |

[game: BoneLib.dll › BoneLib.Player] [game: BoneLib.dll › BoneLib.Hooking] [game: BoneLib.dll › BoneLib.CommonBarcodes+Avatars]

Stock constants include `Jimmy = "SLZ.BONELAB.Content.Avatar.CharJimmy"`, `FordBW`, `FordBL`, `Nullbody`, `Heavy`, `Fast`, `Short`, `Tall`, `Strong`, `Light`, `PeasantFemaleA/B/C`, `PeasantMaleA/B/C`, `Skeleton`, `SecurityGuard`, `DuckSeasonDog`, `PolyBlank`, and `PolyDebugger`. Use these for a guaranteed-present fallback instead of hardcoding user mod barcodes. [game: BoneLib.dll › BoneLib.CommonBarcodes+Avatars]

`Hooking.OnSwitchAvatarPostfix` is the right place to react to any swap (menu, body log, Fusion, script). It is an `Action<Avatar>`, so re-read `Player.RigManager.AvatarCrate` for the barcode. [game: BoneLib.dll › BoneLib.Hooking]

### 5.4 Custom BoneMenu page

BoneMenu is the safe place for a “select avatar by barcode” page. It cannot draw in the world and it does not replace `AvatarsPanelView`; it is a C# settings/spawn menu. Full BoneMenu behavior is in [30-ui-and-bonemenu.md].

```csharp
using BoneLib.BoneMenu;
using BoneLib;
using Il2CppSLZ.Marrow;
using MelonLoader;
using UnityEngine;

// Compile-shaped; call Build once after BoneLib is initialized.
internal static class AvatarMenu
{
    internal static void Build(Page root)
    {
        Page page = root.CreatePage("Avatars", Color.cyan);
        foreach (string barcode in CommonBarcodes.Avatars.All)
        {
            string captured = barcode;
            page.CreateFunction(captured, Color.white,
                () => AvatarOps.Swap(captured));
        }
    }
}

internal static class AvatarOps
{
    internal static void Swap(string barcode)
    {
        RigManager rm = Player.RigManager;
        if (rm == null) return;
        System.Action<bool> callback = success => MelonLogger.Msg($"avatar swap: {success}");
        rm.SwapAvatarCrate(new Il2CppSLZ.Marrow.Warehouse.Barcode(barcode), false, callback);
    }
}
```

BoneMenu page/element creation rules and the “`Value` setter does not invoke your callback” trap are documented in [30-ui-and-bonemenu.md] §5.

## 6. Avatar gameplay props and level devices

### 6.1 `AvatarGun`

`AvatarGun : MonoBehaviour` is the avatar blaster. Public serialized fields: `triggerGrip` (`Grip`), `firePoint` (`Transform`), `selectorKnob` (`GameObject`), `playerLayerMask` (`LayerMask`), `avatarCrates` (`AvatarCrateReference[]`), `laser`, `fireSFX`, `misfireSFX`, `modeSFX`, `collisionLayers`, `effectiveRange`. Private state includes `initialAvatar`, `lastAvatar`, `avatarIndex`, `choice`, `rigManager`, `defaultFavoriteAvatarsBarcodes`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/AvatarGun.cs:83-124]

All behavior is private: `OnTriggerGripAttached/Detached/Update`, `LoadFavoriteAvatars`, `SwapAvatar(AvatarCrateReference, RigManager)`, `PlayParticles`, `GetVolumeSurface`. You cannot call `SwapAvatar` from a mod; a custom avatar gun must do its own raycast and call `RigManager.SwapAvatarCrate`.

### 6.2 `AvatarDice`

`AvatarDice : MonoBehaviour` has `dice` (`Dice`), `avatars` (`List<AvatarCrateReference>`), `useOverrideFirstAvatar`, `firstAvatar`, `OnHandAttach` (`UnityEvent`); private `rigManager`, `interactableHost`, `firstRoll`, and `ActiveRoll`/`DiceResult`/`ChangeAvatar` coroutines. It selects a random entry from `avatars` and swaps the local rig. `[INFERENCE]` from the coroutine names. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/AvatarDice.cs:120-136]

### 6.3 `RandomAvatar`

`RandomAvatar : MonoBehaviour` has `public RigManager rm`, `public AvatarCrateReference[] avatarCrates`, `public void RANDOMAVATAR()`, and private `UniTaskVoid SwapAvatar(AvatarCrate)`. It is the simplest reusable randomizer. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/RandomAvatar.cs:48]

### 6.4 `AvatarPedestal` and gacha

`AvatarPedestal : MonoBehaviour` has `selectedCrate` (`GenericCrateReference`), `gacha` (`GachaCapsule`), `dome`, `lightGlow`, `domeBlip`, private `called`, and public `Awake()`, `UNLOCKAVATAR()`, `IEnumerator DestroyDome()`. It unlocks an avatar crate; it is not a simple “select this avatar” pedestal. `[INFERENCE]` from `UNLOCKAVATAR`/`gacha`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/AvatarPedestal.cs:79]

`BonelabAvatarLevelGameControl : BonelabInternalGameControl` drives the avatar-gacha level: private `nextButton`, `startExtraButtons`, `endExtraButtons`, `unlockCrate` (`GenericCrateReference`), `avatarGacha` (`CrateSpawner`), `waitForObjectiveComplete`, `placeAvatarGachaOnStart`; public `Start`, `ObjectiveComplete`, `GachaPopped`, `DoLevelComplete`; protected `LevelSetup`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/BonelabAvatarLevelGameControl.cs:7]

### 6.5 Level override and NPC/spawnable avatars

`PlayerAvatarDecorator` is the supported level-forced avatar. Set `overrideAvatar` to an `AvatarCrateReference` and `preventSwap` to true; it reacts on spawn/level load. `OnSpawn`/`OnDespawn`/`OnLevelLoad`/`SwapAvatar` exist in the runtime wrapper; the older dummy marks some private, so treat direct calls as version-sensitive. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/PlayerAvatarDecorator.cs:11]

`AvatarDecorator : SpawnDecorator` has an `AvatarCrateReference _avatarCrate` and `OnSpawn(GameObject go)`. It is the content-side way to give a spawned prefab an avatar; it runs through the spawn decorator pipeline, not `RigManager.SwapAvatarCrate`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/AvatarDecorator.cs:7] [game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.AvatarDecorator]

For NPCs, the current game uses a normal `SLZ.VRMK.Avatar` on the NPC art hierarchy; there is no live `NpcAvatar` type in the current assemblies. The old `NpcAvatar` component (rigidbodies, configurable joints, capsule/mesh colliders, `CylinderGrip`s, `SetAvatar`, `MountPuppetMuscle`) is a pre-Marrow/PuppetMaster relic. Current NPC authoring is in [18-npc-creation.md]; do not build against `NpcAvatar`. [src: ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/SLZ/VRMK/NpcAvatar.cs:6]

`ForceAvatar` (`public RigManager rm`, `public AvatarCrate avatarCrate`, `public bool saveAvatar`, `FORCEAVATAR()`) is Extended-only and absent from the live assembly. Use `PullCordDevice.ForceAvatarChange`, `PlayerAvatarDecorator`, or a direct `SwapAvatarCrate` instead. [src: ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/ForceAvatar.cs:12]

`AvatarProxyMap : BoneProxyMap<AvatarProxy, Avatar>` in `SLZ.Mods` is a proxy-generation artifact, also absent from the live game. Do not reference it in a code mod. [src: ext/Marrow-ExtendedSDK-PATCH-2/SDK Extras/Assembly-CSharp/AvatarProxyMap.cs:8]

## 7. Recipes

All snippets are compile-shaped against the named assemblies; none were compiled or run in this environment. Add the appropriate `UserLibs` references (`Il2CppSLZ.Marrow.dll`, `Assembly-CSharp.dll`, `BoneLib.dll`, `LabFusion.dll`).

### 7.1 Query and select by barcode

```csharp
using BoneLib;
using Il2CppSLZ.Marrow.Warehouse;
using MelonLoader;

static bool TrySelect(string barcode)
{
    if (Player.RigManager == null || !Barcode.IsValidString(barcode)) return false;
    if (!AssetWarehouse.Instance.TryGetCrate(new Barcode(barcode), out AvatarCrate crate)) return false;
    System.Action<bool> callback = success => MelonLogger.Msg($"swap {crate.Title}: {success}");
    Player.RigManager.SwapAvatarCrate(crate.Barcode, false, callback);
    return true;
}
```

`TryGetCrate<T>` verifies the barcode is an `AvatarCrate`, not a spawnable/level. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:352]

### 7.2 Safe swap with fallback

```csharp
using BoneLib;
using Il2CppSLZ.Marrow;
using Il2CppSLZ.Marrow.Warehouse;

internal static class SafeAvatarSwap
{
    internal static void Swap(string barcode, string fallback = CommonBarcodes.Avatars.Jimmy)
    {
        RigManager rm = Player.RigManager;
        if (rm == null) return;
        System.Action<bool> onSwapped = success =>
        {
            if (!success)
                rm.SwapAvatarCrate(new Barcode(fallback), false, null);
        };
        rm.SwapAvatarCrate(new Barcode(barcode), false, onSwapped);
    }
}
```

The fallback barcode must exist; stock constants are the safest choice. The callback parameter is `Il2CppSystem.Action<bool>` (bind a `System.Action<bool>` first), but whether the native method always invokes it is `[UNVERIFIED]`; add your own coroutine/UniTask timeout if the swap gates progress.

### 7.3 Force an avatar in a level

Scene route: add `PlayerAvatarDecorator` next to the `PlayerMarker`, set `overrideAvatar` to the crate reference, and set `preventSwap` if the player must not change it. Both are public fields; the methods are version-sensitive.

```csharp
using BoneLib;
using Il2CppSLZ.Bonelab;
using Il2CppSLZ.Marrow.Warehouse;

static void Apply(PlayerAvatarDecorator decorator, string barcode)
{
    decorator.overrideAvatar = new AvatarCrateReference(barcode);
    decorator.preventSwap = true;
}
```

Immediate code route after level load:

```csharp
Hooking.OnLevelLoaded += _ =>
{
    if (Player.RigManager != null)
        Player.RigManager.SwapAvatarCrate(new Barcode("Author.Pallet.Avatar.Name"), false, null);
};
```

`OnLevelLoaded` is `Action<LevelInfo>`; the lambda parameter can be discarded. [game: BoneLib.dll › BoneLib.Hooking]

### 7.4 Random avatar

```csharp
using System.Collections.Generic;
using BoneLib;
using Il2CppSLZ.Marrow;
using Il2CppSLZ.Marrow.Warehouse;
using UnityEngine;

static void PickRandom()
{
    List<AvatarCrate> crates = AssetWarehouse.Instance.GetCrates<AvatarCrate>();
    if (Player.RigManager == null || crates == null || crates.Count == 0) return;
    Player.RigManager.SwapAvatarCrate(crates[Random.Range(0, crates.Count)].Barcode, false, null);
}
```

`GetCrates<T>(ICrateFilter<T> filter = null)` returns a new `List<T>`; pass a filter to exclude redacted/locked crates. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1055]

### 7.5 Custom avatar gun

```csharp
using BoneLib;
using Il2CppSLZ.Marrow;
using Il2CppSLZ.Marrow.Warehouse;
using UnityEngine;

static void Fire(Transform muzzle, float range, LayerMask playerMask, string barcode)
{
    if (!Physics.Raycast(muzzle.position, muzzle.forward, out RaycastHit hit, range, playerMask)) return;
    RigManager target = hit.collider.GetComponentInParent<RigManager>();
    if (target != null && target != Player.RigManager)
        target.SwapAvatarCrate(new Barcode(barcode), false, null);
}
```

This mirrors the shipped `AvatarGun`'s public field set (`playerLayerMask`, `effectiveRange`, `avatarCrates`) without touching its private `SwapAvatar`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/AvatarGun.cs:89]

### 7.6 Custom avatar pedestal

A “select this avatar” pedestal calls `SwapAvatarCrate`; an “unlock this avatar” pedestal uses `PlayerUnlocks`.

```csharp
using Il2CppSLZ.Marrow.Warehouse;

static void Use(AvatarCrateReference avatar)
{
    if (avatar == null || avatar.Crate == null) return;
    // Optional: PlayerUnlocks.IncrementUnlockForBarcode(avatar.Barcode)
    BoneLib.Player.RigManager.SwapAvatarCrate(avatar.Barcode, false, null);
}
```

`AvatarPedestal.UNLOCKAVATAR()` is the built-in unlock animation path; `selectedCrate` is a `GenericCrateReference`, not an `AvatarCrateReference`. [src: ext/Marrow-ExtendedSDK-Labworks/Scripts/Assembly-CSharp/SLZ/Bonelab/AvatarPedestal.cs:79]

### 7.7 Assign an avatar to a spawned NPC

Use an `AvatarDecorator` on the spawner/prefab rather than replacing the `Avatar` component at runtime. The decorator receives the spawned `GameObject` in `OnSpawn` and applies `_avatarCrate`. [game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.AvatarDecorator]

If you already have an NPC instance and must replace its body, the safe approach is to load the crate asset, instantiate it under the NPC's art root, and keep the NPC's physics/animator hierarchy intact; do not copy rigidbodies/colliders from the avatar prefab. This is consistent with the NPC authoring split in [18-npc-creation.md] but the exact rebind is `[UNVERIFIED]` for arbitrary NPCs.

### 7.8 Read the current avatar identity

```csharp
using BoneLib;
using Il2CppSLZ.Marrow;
using Il2CppSLZ.Marrow.Warehouse;

static string CurrentAvatarBarcode()
{
    RigManager rm = Player.RigManager;
    if (rm == null) return null;
    AvatarCrateReference reference = rm.AvatarCrate;
    return reference != null ? reference.Barcode.ID : null;
}
```

`RigManager.AvatarCrate` is public; `avatarID` also exists but prefer the crate barcode. LabFusion's `RigData.GetAvatarBarcode()` does exactly this. [game: LabFusion.dll 1.14.3 › LabFusion.Data.RigData.GetAvatarBarcode]

### 7.9 Fusion: override the local avatar

```csharp
using LabFusion.Player;

// null clears the override and restores the stored avatar.
LocalAvatar.AvatarOverride = "Author.Pallet.Avatar.Name";
```

`LocalAvatar.AvatarOverride` stores the previous barcode in `_storedAvatar`, calls `RefreshAvatar`, and restores the stored avatar when set back to null. `LocalAvatar.AvatarBarcode`, `AvatarHeight`, and `AvatarMass` are read-only snapshots. [game: LabFusion.dll 1.14.3 › LabFusion.Player.LocalAvatar]

## 8. LabFusion multiplayer avatar sync

### 8.1 Local side

`LocalAvatar` is static and tracks the local player:

| Member | Type | Meaning |
|---|---|---|
| `AvatarBarcode` | `string?` get | Last applied barcode |
| `AvatarHeight` | `float` get | Default `1.76f`; updated from `avatar.height` |
| `AvatarMass` | `float` get | Default `84f`; updated from `avatar.massTotal` |
| `AvatarOverride` | `string?` get/set | Force local barcode; null restores |
| `HeightOverride` | `float?` get/set | Scale override; triggers `RefreshAvatar` |
| `OnAvatarChanged` | `event PlayerAvatarDelegate` | Local avatar changed |

[game: LabFusion.dll 1.14.3 › LabFusion.Player.LocalAvatar]

On change, `OnCheckAvatar` builds `SerializedAvatarStats`, stores `RigData.RigAvatarStats`/`RigAvatarId`, sends `PlayerSender.SendPlayerAvatar(stats, barcode)`, updates Fusion metadata (`AvatarTitle`, `AvatarModID`), then applies override/permission/height logic. [game: LabFusion.dll 1.14.3 › LabFusion.Player.LocalAvatar.OnCheckAvatar]

Permission/override: if `AvatarOverride` is set and the current barcode differs, swap to the override; if `CheckAvatarPrivileges` fails, swap to `MarrowGameReferences.CalibrationAvatarReference`. `CheckAvatarPrivileges` allows null crates and Marrow-game pallets, otherwise compares the local permission level against `LobbyInfoManager.LobbyInfo.CustomAvatars`. `ProcessHeightOverride` clamps to `LobbyInfoManager.LobbyInfo.MaxAvatarHeight` (2–30 m) when connected, otherwise uses `HeightOverride`. [game: LabFusion.dll 1.14.3 › LabFusion.Player.LocalAvatar.CheckAvatarPrivileges]

### 8.2 Wire payload

`PlayerRepAvatarData : INetSerializable` contains exactly:

```csharp
public SerializedAvatarStats Stats;
public string Barcode;
```

`SerializedAvatarStats.Size` is `420`; it carries scale, all body Y/ellipse values, limb lengths, mass segments, and derived stats. `CopyTo(Avatar)` writes them onto a remote `Avatar`. [game: LabFusion.dll 1.14.3 › LabFusion.Network.PlayerRepAvatarData] [game: LabFusion.dll 1.14.3 › LabFusion.Data.SerializedAvatarStats]

`PlayerRepAvatarMessage.OnHandleMessage` reads the data, applies blacklist fallback, resolves the sender's `NetworkPlayer`, and calls `player.AvatarSetter.SwapAvatar(data.Stats, barcode)`. [game: LabFusion.dll 1.14.3 › LabFusion.Network.PlayerRepAvatarMessage]

### 8.3 Remote side: `RigAvatarSetter`

`RigAvatarSetter` is per-`NetworkPlayer` and owns a `RigProgressBar` for downloads.

| Member | Meaning |
|---|---|
| `AvatarStats` | Last received `SerializedAvatarStats` |
| `AvatarBarcode` | Last requested barcode |
| `ProgressBar` | Download progress UI |
| `SwapAvatar(stats, barcode)` | Store stats/barcode, mark dirty, check install |
| `Resolve(RigRefs references)` | If dirty, call `references.SwapAvatarCrate(barcode, OnSwapAvatar, OnPrepareAvatar)` |
| `OnPrepareAvatar(barcode, avatar)` | Scale the instantiated avatar: normal avatars use `stats.localScale`; calibration uses `stats.height / CalibrationAvatarHeight` |
| `OnSwapAvatar(bool success)` | On failure, swap to calibration avatar and invoke `OnAvatarChanged` |
| `OnAvatarChanged` | Event after success/fallback |

[game: LabFusion.dll 1.14.3 › LabFusion.Entities.RigAvatarSetter]

Missing-crate handling: `CheckForInstall` tests `CrateFilterer.HasCrate<AvatarCrate>(new Barcode(barcode))`. If absent and `ClientSettings.Downloading.DownloadAvatars.Value` is true, it requests the mod from the owner (`NetworkModRequester.RequestAndInstallMod`) with `MaxFileSize` from `ClientSettings.Downloading.MaxFileSize`; success sets the avatar dirty again. If the download fails, it only logs a warning; the subsequent swap fails and falls back. [game: LabFusion.dll 1.14.3 › LabFusion.Entities.RigAvatarSetter.CheckForInstall]

### 8.4 Client/server mismatch and visibility

| Scenario | Behavior |
|---|---|
| Client has the avatar crate | `RigAvatarSetter.Resolve` swaps directly |
| Client lacks the crate, downloads enabled | Requests mod from owner, reports progress, re-swaps on success |
| Client lacks the crate, downloads disabled or download fails | `SwapAvatarCrate` fails → calibration avatar fallback |
| Barcode blacklisted | `PlayerRepAvatarMessage` replaces it with `MarrowGameReferences.CalibrationAvatarReference` before swap |
| Client lacks permission for custom avatars | `LocalAvatar.CheckAvatarPrivileges` swaps local body to calibration |
| Avatar exceeds lobby max height | `LocalAvatar.ProcessHeightOverride` rescales to `MaxAvatarHeight` |
| Remote avatar is `RealHeptaAvatar` | `AvatarPatches.ValidateAvatar` returns false, so no stats are copied |

[game: LabFusion.dll 1.14.3 › LabFusion.Network.PlayerRepAvatarMessage] [game: LabFusion.dll 1.14.3 › LabFusion.Patching.AvatarPatches]

The host does not “own” a client's avatar choice: each client sends its own `PlayerRepAvatarData`, and every peer applies it to that sender's `NetworkPlayer`. A host without the crate uses the same download/fallback path.

### 8.5 Cosmetics attached to avatars

Fusion cosmetics are separate from the avatar body but indexed by avatar prefab markers:

- `AvatarCosmeticPoint : MonoBehaviour` has `public Il2CppValueField<int> cosmeticPoint` and `[RegisterTypeInIl2Cpp]`.
- `CosmeticRoot : MonoBehaviour` has `cosmeticPoint`, `hiddenInView`, `hiddenInShop`, `rawPrice`, `previewIcon`.
- `CosmeticLoader.RequiredTags` is `{ "Fusion", "Cosmetic" }`; it loads `SpawnableCrate` content tagged accordingly.
- `CosmeticItem : PointItem` keeps `Dictionary<RigManager, CosmeticInstance>` and applies `OnUpdateObjects`/`OnLateUpdate`.
- `CosmeticInstance` stores `rigManager`, `avatar`, `accessory`, `itemPoint`, and mirror copies.
- Avatar authors: place `AvatarCosmeticPoint` markers at attachment points and keep the index stable; cosmetics are positioned by `RigPoint`, not bone name. `[INFERENCE]` from `cosmeticPoint` + `CosmeticInstance.Update(RigPoint)`.

[game: LabFusion.dll 1.14.3 › LabFusion.Marrow.Integration.AvatarCosmeticPoint] [game: LabFusion.dll 1.14.3 › LabFusion.SDK.Cosmetics.CosmeticItem]

## 9. Failure table

| Symptom | Likely cause | Fix |
|---|---|---|
| `NullReferenceException` calling `Player.RigManager` / `RigManager.Cache` | Swap attempted before the player rig exists (main menu, loading screen, level transition) | Gate on `Player.RigManager != null` and `Hooking.OnLevelLoaded`; do not swap in `OnInitializeMelon` |
| `SwapAvatarCrate` returns false / callback `false` | Barcode invalid, crate absent, pallet not loaded, or asset is not an `AvatarCrate` | `Barcode.IsValidString` → `AssetWarehouse.Instance.TryGetCrate<AvatarCrate>` → check `crate.MainAsset` |
| Swap accepted but body stays old | Swap is staged on `_avatarOnDeck`/`_avatarDirty`; reading `rm.avatar` in the same frame is too early | Await the `UniTask<bool>`, use the callback, or poll `rm.avatar`/`HasInitialAvatar` |
| Callback never fires | Native coroutine faulted, object destroyed mid-load, or barcode path returned before callback | Validate first; add your own timeout/coroutine watchdog; check MelonLoader log for exceptions |
| Avatar invisible after swap | URP-incompatible materials, missing `Avatar` component, wrong `mainAsset`, or shader pink | See [12-avatar-and-rig-authoring.md] §8; fix materials/prefab, repack |
| Avatar visible but mismatched scale/proportions | Wrong crate variant, prefab root scale, or `RealHeptaAvatar` measurement copy | Use the intended size crate; do not copy `SerializedAvatarStats` onto `RealHeptaAvatar` |
| Avatar menu has no mod avatars | `includeExternalAvatars` false, pallet failed to load, crate redacted, or panel populated before warehouse ready | Enable external avatars; hook `AssetWarehouse.OnReady`/`Hooking.OnWarehouseReady`; check log for pallet load errors |
| Save selection not applied on level load | Level has `PlayerAvatarDecorator`/scene override, `loadAvatarFromSaveData` false, or the saved barcode no longer resolves | Check the decorator, `PlayerAvatarManager`, and `current_avatar`; fall back to `fallback_avatar` |
| Fusion remote avatar falls back to calibration | Client lacks crate, downloads disabled/failed, blacklist, or no custom-avatar permission | Install the avatar mod on all peers or enable avatar downloads; check `ClientSettings.Downloading.DownloadAvatars` |
| NPC avatar is in T-pose | Art `Animator`/`Avatar` not bound, NPC art hierarchy flattened, or legacy `NpcAvatar` used against a current build | Keep the NPC animation root; use a humanoid `Avatar` + current NPC prefab; see [18-npc-creation.md] |
| Avatar preview crashes / blank | `SelectItem` index outside `avatarCrates`, null `previewTransform`, or stale `cachedPreviews` after pallet unload | Guard index/page bounds; clear/reload previews after pallet changes; do not call private `SwapAvatar` |
| Mirror shows old avatar | Mirror has its own `_reflection`/`_cachedReflections`; panel uses `SwapReflectionAvatar` separately | Refresh mirrors explicitly or wait for the panel's mirror pass |

## Gotchas

- `RigManager.avatar` has a **private setter**; only `SwapAvatarCrate`, `SwapAvatar`, or the native swap path can change it. Do not try `rm.avatar = ...`.
- `RigManager.AvatarCrate` is data, not an action. Assigning it does not load or instantiate an avatar.
- `SwapAvatar(Avatar)` bypasses crate resolution and (per Fusion's manual path) does not update `AvatarCrate` or fire `onAvatarSwapped`. Use `SwapAvatarCrate` unless you are deliberately reimplementing the swap.
- `AvatarCrateReference.Crate` is null when `AssetWarehouse.ready` is false; always null-check. `Barcode.IsValidString` is syntax/size only (`.` separator, max 120 chars), not an existence check. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:139]
- Fusion's `SerializedAvatarStats` is 420 bytes of body measurements, not the mesh; a remote avatar still needs the actual crate/assets. Fusion skips `RealHeptaAvatar` when copying stats, deliberately.

## Verification notes

- `ilspycmd -l c` over all 165 `Il2CppAssemblies/*.dll` and grep for `Avatar`, `RigManager`, `NpcAvatar`, `AvatarProxy`, `ForceAvatar`, `AvatarsPanelView`, `HubModule_Avatar` — confirmed which types exist in `Il2CppSLZ.Marrow.dll` / `Assembly-CSharp.dll`, and that `NpcAvatar`/`AvatarProxyMap`/`ForceAvatar` are absent from current game assemblies.
- `ilspycmd -t` for the Marrow/VRMK, warehouse, UI, Bonelab, BoneLib, and LabFusion types named in §§1–8 — confirmed member names, types, visibility, `OnSwitchAvatarPrefix/Postfix`, stock barcodes, and Fusion's download/fallback logic.
- `grep -n` over SDK 1.2.0 `AvatarCrate.cs`, `CrateReference.cs`, `AssetWarehouse.cs`, `Crate.cs`, `GameObjectCrate.cs`, `Barcode.cs`; `nl -ba` over Extended dummies for `RigManager`, `PlayerAvatarManager`, `AvatarsPanelView`, `AvatarGun`, `AvatarDice`, `AvatarPedestal`, `PullCordDevice`, `PlayerAvatarDecorator`, `PlayerSettings` — confirmed type chain, save keys, console command `avatar`, and private/public boundaries.
- `jq` over all 88 installed pallet files (83 `*.pallet.json` + five `pallet.json`) — 41 pallets contain avatars, 154 crates (146 v2), tag counts measured; used only for the menu/tag observation, not for API claims.
- Did not run Unity, did not launch BONELAB, did not execute any code mod, did not modify installed mods or game files.

## Open questions

- Exact native body of `RigManager.SwapAvatarCrate` and the meaning of `cache`: does it call `SwitchAvatar`, rebuild colliders/body state, read vs write `_avatarCache`, and always invoke the callback on failure? Only the signature, fields, and Fusion's public-API reimplementation are visible.
- Whether `RigManager.SwapAvatar(Avatar)` fires events or updates `AvatarCrate` natively; Fusion's manual path assumes it does not.
- Which build removed `NpcAvatar`/`ForceAvatar`/`AvatarProxyMap`; current 1.744.58126 lacks them, old Extended dumps have them. Quest-specific avatar limits and Android differences in `AvatarsPanelView`/`PlayerAvatarManager` were not inspected.
- Whether `PlayerAvatarDecorator.SwapAvatar`/`OnLevelLoad` are public in the current build (interop says public, older dummy says private), and whether `AvatarPedestal.UNLOCKAVATAR` writes `PlayerUnlocks` or only plays the gacha animation.
