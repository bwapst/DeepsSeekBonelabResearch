---
title: Debugging and tooling
applies_to: Marrow SDK 1.2.0 / Extended 1.2.1 / BONELAB 1.744.58126 / MelonLoader 0.7.2
confidence: high
last_verified: 2026-12-11
---

# Debugging and tooling

Practical triage for BONELAB content, code mods, pallets, Addressables, and performance. Every quoted log line was copied from the local install. Citation roots: `[src: Scripts/...]` = SDK 1.2.0 package `C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0\`; `[src: ext/MarrowSDKExt/Scripts/...]` = `C:\Users\<USER>\marrow-research\extended\`; `[game: ...]` = `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\`; `[local: ...]` = absolute path here.

## TL;DR
- Two logs matter: Unity's `Player.log` (game + `Debug.Log`, no line numbers in IL2CPP frames) and `MelonLoader\Latest.log` (loader + mod `MelonLogger`, timestamps, mod order, SHA256).
- The local `Player.log` is **84,324,783 bytes / 1,200,573 lines** because content spams NREs and warnings. Use `rg` and `Get-Content -Tail`; never open it whole.
- First `at` line = throw site, frames below = callers. `--- End of stack trace from previous location ---` means an async continuation; `Rethrow as AggregateException` hides the real inner exception above it.
- `MelonLoader.*`, `BoneLib.*`, `LabFusion.*`, `MThread*` frames are mod code. `SLZ.Marrow.*`, `SLZ.Bonelab.*`, `Cysharp.*`, `UnityEngine.*` are game/engine. GameObjects, barcodes, crate titles, and "referenced script" lines are content.
- `DMD<Type::Method>` is MelonLoader's trampoline, not proof a mod caused the exception.
- `InvalidKeyException ... No Location found for Key=<32 hex>` means the catalog lacks that GUID. Compare the crate's `mainAsset` with the decoded `m_KeyDataString` before repacking.
- DevMode is `ws://127.0.0.1:50152/console`, enabled by in-game `Mods -> Settings -> Developer Mode`; commands include `assetwarehouse.reload <barcode>` / `aw.reload`, `level.reload`, `repo.*`. [wiki: DeveloperMode.md] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow.Editor/SLZ.Marrow/DevModeWindow.cs:23]
- `--no-mods` disables MelonLoader, same as `disable = true` in `UserData\Loader.cfg`. Use it before blaming a mod. [local: N:\<BONELAB_INSTALL>\UserData\Loader.cfg:3]
- Release `Il2Cpp*.dll` are interop stubs (`il2cpp_runtime_invoke`), not original C#. Mod DLLs are real IL and decompile cleanly.
- Top real content failures here: 480× `WeaponPackAudioSource` missing script, 329× `BLPTool.CratePreview`, 2,691× NavMesh spawn failures, 2,015× `Object Cleanup Volume ... fell through the cracks`, one crate with a `mainAsset` GUID absent from its own catalog.

## 1. Where the evidence lives
| Artifact | Path | Answers |
|---|---|---|
| Unity player log | `C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Player.log` | Init, Addressables, NREs, content warnings, shader errors |
| Previous session | `...\BONELAB\Player-prev.log` | Session before current; survives restart |
| MelonLoader log | `N:\<BONELAB_INSTALL>\MelonLoader\Latest.log` | Loader/game versions, mod list, mod stdout, bridge errors |
| Rotated logs | `...\MelonLoader\Logs\26-11-28_7-48-45.log` etc. | Last 10 sessions (`max_logs = 10`) |
| Loader config | `...\BONELAB\UserData\Loader.cfg` | `disable`, `debug_mode`, `capture_player_logs`, `harmony_log_level` |
| Mod preferences | `...\BONELAB\UserData\MelonPreferences.cfg` | Per-mod config, e.g. `[BoneLib] LoggingMode` |
| Content | `...\LocalLow\...\BONELAB\Mods\<Author>.<Pallet>\` | Pallet JSON, catalog JSON/hash, bundles, `_monoscripts.bundle` |
| Manifests | `...\BONELAB\Mods\<Barcode>.manifest` | Game-written install ledger: `active`, paths, dates |
| Addressables bootstrap | `...\BONELAB_Steam_Windows64_Data\StreamingAssets\aa\settings.json`, `StandaloneWindows64\MarrowGame.json` | Which catalogs/pallets load at startup |
| Game interop | `...\MelonLoader\Il2CppAssemblies\*.dll` | Type/member names and signatures, not behavior |
| Crash handler | `N:\<BONELAB_INSTALL>\UnityCrashHandler64.exe` | Native crash capture; dumps in `CrashReporting.crashReportFolder` |
| Mod DLLs | `N:\<BONELAB_INSTALL>\Mods\*.dll` | Real managed code for `ilspycmd` |
| UserLibs | `N:\<BONELAB_INSTALL>\UserLibs\` (empty here) | `0 UserLibs loaded.` [local: MelonLoader/Latest.log:27] |

`Player-prev.log` is 120,691 bytes and `Latest.log` 211,685 bytes. `Player.log` is not rotated by MelonLoader; it grows until Unity restarts.

## 2. Log anatomy
### 2.1 `Player.log` header and init order
First ~80 lines are engine/XR setup, ending with the MelonLoader banner:
```
Initialize engine version: 2021.3.16f1 (4016570cf34f)
GfxDevice: creating device client; threaded=1; jobified=1
    Renderer: NVIDIA GeForce RTX 2070 SUPER (ID=0x1e84)
    VRAM:     7989 MB
~   This Game has been MODIFIED using MelonLoader. DO NOT report any issues to the Game Developers!   ~
```
Then Marrow init in fixed order — each line is a checkpoint:
```
MarrowGame: Entitlement Check
MarrowGame: Addressables Init
MarrowGame: Marrow Settings Load
MarrowGame: AssetWarehouse Init
AssetWarehouse: Load Initial Pallets
AssetWarehouse: Load Game Pallets: BONELAB[...]
AssetWarehouse: Load Standalone Game Pallet SLZ.Marrow: ...\SLZ.Marrow.pallet.json
AssetWarehouse: Found catalog for pallet SLZ.Marrow: ...\catalog_SLZ.Marrow.json
AssetWarehouse: Loaded catalog ...: 0 keys
AssetWarehouse: LoadPalletsFromModsFolder: ...\BONELAB\Mods
```
[local: Player.log:61-78]

`LoadGamePallets` reads `MarrowGame.json`, loads standalone pallets first, then game pallets, then mods. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1261-1291] Missing `Marrow Settings Load` = pre-warehouse failure; missing `Load Initial Pallets` = Addressables failure; missing `LoadPalletsFromModsFolder` = wrong path or aborted init.

### 2.2 `Latest.log` header and mod list
```
[07:48:46.753] MelonLoader v0.7.2 Open-Beta
[07:48:46.757] Game Type: Il2cpp
[07:48:46.884] Game Version: 1.744.58126
[07:48:48.234] 0 UserLibs loaded.
[07:48:52.913] Melon Assembly loaded: '.\Mods\BoneLib.dll'
[07:48:52.914] SHA256 Hash: '7EA836...'
[07:48:53.362] 5 Mods loaded.
```
[local: MelonLoader/Latest.log:3-91]

`Melon Assembly loaded` + `SHA256` proves which DLL and bytes loaded; a failure before that line is a loader/assembly problem. `5 Mods loaded` counts managed mods only, not content pallets. `[Il2CppInterop] Registered mono type ...` maps managed MonoBehaviours into IL2CPP; missing registrations usually mean stripped types or a failed assembly.

### 2.3 `Player.log` vs `Latest.log`
- `MelonLogger.Msg/Error` goes to `Latest.log` and the console, not `Player.log` (with `capture_player_logs = false`). `Debug.Log` goes to `Player.log`.
- `Player.log` has no per-line timestamp on most lines; `Latest.log` uses `[HH:MM:SS.mmm]`. Correlate by message text or XR timestamps.
- Set `capture_player_logs = true` / `--melonloader.captureplayerlogs` to copy Unity logs into the loader log (useful on Quest). [local: UserData/Loader.cfg:7]
- `harmony_log_level = "IL"` (default `"Warn"`) maximizes Harmony diagnostics. [local: UserData/Loader.cfg:9]

### 2.4 Crash artifacts
- `UnityCrashHandler64.exe` ships next to the player. Native reports go under `%TMP%\<CompanyName>\<ProductName>\Crashes`; `app.info` is `Stress Level Zero` / `BONELAB`, so expect `%TMP%\Stress Level Zero\BONELAB\Crashes`. Unity assigns a unique folder per run; query `UnityEngine.Windows.CrashReporting.crashReportFolder` from code. [web: https://www.rekonops.dev/blog/unity-crash-handler-explained] [local: ...\BONELAB_Steam_Windows64_Data\app.info]
- No `.dmp` or `Crashes` folder exists in this sample, so dump inspection is `[UNVERIFIED]` here. Open one with `cdb -z crash.dmp -c ".ecxr; !analyze -v; q"`; IL2CPP line numbers normally require matching symbols.
- Fallback: `Get-WinEvent -FilterHashtable @{LogName='Application'; Id=1000} -MaxEvents 5`.
- `Player-prev.log` is the previous session, not necessarily the crashed one. Check its tail for NRE/`UnityWebRequestException` blocks.

### 2.5 Reading a stack trace
1. **First `at` = throw site.** `NullReferenceException: ... at SLZ.Bonelab.GunTrigger.Update ()` means the NRE is in `Update`, even if a mod invalidated the object.
2. **Frames below are callers.** `Poolee.OnDespawnEvent -> SafeInvoke -> RuntimeMethodInfo.Invoke` means the despawn event invoked a delegate; the fault is the delegate target, shown above as `TargetException`.
3. **`--- End of stack trace ... ---`** starts an async continuation; the next block resumed after `await`, not a deeper call.
4. **`Il2CppInterop.Runtime.Il2CppException`** wraps a native exception. The game stack is between `--- BEGIN IL2CPP STACK TRACE ---` and `--- END ... ---`; later frames are the trampoline.
5. **`DMD<Type::Method>` / `(il2cpp -> managed)`** are bridge frames: native called managed, not an ownership claim.
6. **`Rethrow as AggregateException ... (Object does not match target type.)`** wraps a reflection `TargetException` from `DelegateExtensions.SafeInvoke`; the inner exception is immediately above.
7. **Duplicate consecutive frames** usually mean inlining/rethrow at the same site; treat as one location. `[INFERENCE]`
8. **`[0x00000] in <000...>:0`** = no IL2CPP debug info: method names only. Mod frames still show `File.cs:line N`.

Real game NRE:
```
NullReferenceException: Object reference not set to an instance of an object.
  at SLZ.Marrow.Interaction.MarrowEntity.OnCullResolve (SLZ.Marrow.Zones.InactiveStatus status, System.Boolean isInactive) ...
UnityEngine.Logger:LogException(Exception, Object)
UnityEngine.Debug:LogException(Exception, Object)
SLZ.Marrow.Interaction.MarrowEntity:OnCullResolve(InactiveStatus, Boolean)
```
[local: Player.log:548-556]
The three lines after `at` are Unity's logger chain, printed in reverse. Throw site is `MarrowEntity.OnCullResolve`; logger frames are noise.

Real bridge exception:
```
[08:46:02.699] [Il2CppInterop] During invoking native->managed trampoline
Il2CppInterop.Runtime.Il2CppException: System.IndexOutOfRangeException: ...
--- BEGIN IL2CPP STACK TRACE ---
System.IndexOutOfRangeException: Index was outside the bounds of the array.
  at SLZ.Marrow.Audio.FootstepSFX.PlayStep (System.Single velocitySqr) ...
--- END IL2CPP STACK TRACE ---
   at DMD<Il2CppSLZ.Marrow.Audio.FootstepSFX::PlayStep>(FootstepSFX this, Single velocitySqr)
   at (il2cpp -> managed) PlayStep(IntPtr , Single , Il2CppMethodInfo* )
```
[local: MelonLoader/Latest.log:294-303]
Game method throws, called through the bridge. Not a mod bug unless a mod replaced the footstep arrays.

### 2.6 Classifying mod vs game vs content
| Signal | Owner | Why |
|---|---|---|
| `MelonLoader.*`, `BoneLib.*`, `LabFusion.*`, `MThread*`, `Ragdoll*` | Mod | Managed mod assemblies, line numbers available |
| `DMD<...>`, `(il2cpp -> managed)`, `Il2CppInterop` | Bridge | Transition only |
| `SLZ.Marrow.*`, `SLZ.Bonelab.*`, `SLZ.Interaction.*` | Game | Runtime IL2CPP |
| `UnityEngine.*`, `Unity.Addressables.*`, `Cysharp.*` | Engine/library | Unity, Addressables, UniTask |
| `The referenced script (...) ... is missing!` | Content | Prefab references an absent script |
| `[AssetSpawner] Could not spawn for barcode: ...` | Content | Crate/pallet/bundle resolution failed |
| `AssetWarehouse: Failed to load MainAsset from Crate(...)` | Content | Catalog/bundle missing for a crate |
| GameObject names in cleanup/inactive/NavMesh warnings | Content | Scene hierarchy from a level/spawnable |

A mod can still cause a game-frame NRE. The test is `--no-mods` or removing the suspect DLL, then repeating the action.

## 3. Log filtering cookbook
PowerShell:
```powershell
$log = "$env:LOCALAPPDATA\..\LocalLow\Stress Level Zero\BONELAB\Player.log"
Get-Content $log -Tail 200 -Wait
Select-String -Path $log -Pattern 'Exception|Error|Failed|missing' |
  ForEach-Object { $_.Line } | Group-Object | Sort-Object Count -Descending | Select-Object -First 40
```
`rg` (faster on 84 MB):
```bash
cd "C:\Users\<USER>/AppData/LocalLow/Stress Level Zero/BONELAB"
rg -n "Exception|Failed|missing|Could not" Player.log | head -50
rg -n "AssetWarehouse:" Player.log | head -120
rg -n "\[AssetSpawner\]|InvalidKeyException|Failed to load MainAsset" Player.log
rg -n "referenced script" Player.log | sed -E 's/.*script \(?//; s/\)? on this Behaviour.*//' | sort | uniq -c | sort -rn
cd "/n/<BONELAB_INSTALL>/MelonLoader"
rg -n "ERROR|Exception|Failed|TypeLoad|Harmony|Melon Assembly loaded|Mods loaded" Latest.log
rg -n "Il2CppInterop" Latest.log | tail -40
```
Exact counts in the sampled `Player.log` (`grep -Fc`):
| Count | Signature |
|---:|---|
| 2,691 | `Failed to create agent because it is not close enough to the NavMesh` |
| 2,015 | `fell through the cracks, email <SLZ_SUPPORT>` |
| 482 | `Rethrow as AggregateException` |
| 480 | `The referenced script (WeaponPackAudioSource)` |
| 406 | `The referenced script (Unknown)` |
| 340 | `"CalculatePolygonPath" can only be called on an active agent` |
| 338 | `Coroutine couldn't be started because the the game object` |
| 329 | `The referenced script (BLPTool.CratePreview)` |
| 108 | `The referenced script (NoodledEvents.LifeCycleEvtEditorRunner)` |
| 66 | `The referenced script (NoodledEvents.SerializedBowl)` |
| 61 | `Attempted to Invoke a PersistentCall which couldn't find it's method` |
| 52 | `[AssetSpawner] Could not spawn for barcode: CyberBlue.FusionFirearms.Spawnable.CartridgeLPSMGCase` |
| 50 | `Only custom filters can be played` |
| 27 | `Shader 'Universal Render Pipeline/Particles/Simple Lit'` fallback not found |
| 24 | `Jenga Block (N) Is not in a pool cannot despawn` |
| 14 | `Warning: Invalid quaternion rotation. Setting quaternion rotation to identity` |
| 8 | `Unknown valueKey: SLZ.Bonelab.final_ammo_delta` |
| 2 | `InvalidKeyException` |
| 1 | `AssetWarehouse: Failed to load MainAsset from Crate(...)` |

## 4. `ilspycmd` recipes (v11.2.0.10050)
Binary: `C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd`, not on `PATH`. Use Windows paths.
```bat
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" --version
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -l c "...\Il2CppSLZ.Marrow.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -l c "...\Assembly-CSharp.dll" | findstr /i "ConsoleCommand DebugConsole"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -t "Il2CppSLZ.Marrow.Warehouse.CrateSpawner" "...\Il2CppSLZ.Marrow.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -m "M:BoneLib.ModConsole.Msg" "N:\<BONELAB_INSTALL>\Mods\BoneLib.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -il -t "BoneLib.ModConsole" "N:\<BONELAB_INSTALL>\Mods\BoneLib.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" --list-resources "N:\<BONELAB_INSTALL>\Mods\LabFusion.dll"
"C:\Users\<USER>\.dotnet\tools\ilspycmd.cmd" -p -o "C:\temp\bonelib-src" "N:\<BONELAB_INSTALL>\Mods\BoneLib.dll"
```
Verified:
- `-l c Assembly-CSharp.dll | findstr ConsoleCommand` returns `Il2CppSLZ.Bonelab.Console.AssetWarehouseReloadConsoleCommand`, `...LevelReloadConsoleCommand`, `...RepoConsoleCommand`, `...SpawnConsoleCommand`, `...SaveConsoleCommand`, `Il2CppSLZ.Bonelab.DebugConsoleWebSocketBehavior`.
- `-t "BoneLib.ModConsole"` shows real C# (`logger.Msg(...)`), because mod DLLs are ordinary IL.
- `-m "M:BoneLib.ModConsole.Msg"` names all six overloads and prints each body; omit parameters to see overloads, include them for one.
- `-il` prints CIL with RVA/size, e.g. `.method public hidebysig static void Setup (...)`.
- `BoneLib.dll` lists 74 classes including nested/compiler-generated.

Caveats:
- **Game assemblies are interop wrappers.** `Il2CppSLZ.Marrow.dll` / `Il2Cpp*.dll` bodies call `IL2CPP.il2cpp_runtime_invoke`; fields are `NativeFieldInfoPtr_*`. Recover names/signatures/attributes, not logic.
- **`Assembly-CSharp.dll` in `Il2CppAssemblies` is also a wrapper**, despite the name. `throw new NotImplementedException()` bodies are not game behavior.
- **Mod DLLs are real.** `BoneLib.dll`, `LabFusion.dll`, `MThreadFBT.dll` decompile reliably.
- **`-m` ids are exact.** If "not found", list the type and copy parameter types; nested metadata names use `+`.
- **Resources** often hold embedded bundles/modules; `--list-resources` then `--resource <name>`.
- `-p` compiles only if all references resolve; interop projects will not compile without the reference set.

Targets by question:
| Question | Assembly | Command |
|---|---|---|
| Marrow runtime members | `Il2CppSLZ.Marrow.dll` | `-t "Il2CppSLZ.Marrow.<Type>"` |
| Bonelab gameplay members | `Assembly-CSharp.dll` | `-t "Il2CppSLZ.Bonelab.<Type>"` |
| Console commands | `Assembly-CSharp.dll` | `-l c ... \| findstr ConsoleCommand` |
| Mod API | `Mods\BoneLib.dll` | `-t "BoneLib.<Type>"` / `-m` |
| Embedded data | any mod DLL | `--list-resources` |
| Type-load failure | mod + dependency | `-t` the referenced type in both |

## 5. Bundle and prefab inspection
### 5.1 `xxd` / `strings`
```bash
cd "C:\Users\<USER>/AppData/LocalLow/Stress Level Zero/BONELAB/Mods/notnotnotswipez.Revolver"
xxd -l 64 notnotnotswipez.Revolver_monoscripts.bundle
# 00000000: 556e 6974 7946 5300 0000 0008 352e 782e  UnityFS.....5.x.
# 00000010: 7800 3230 3231 2e33 2e31 3666 3100 ...     x.2021.3.16f1.
strings -a notnotnotswipez.Revolver_monoscripts.bundle | head -40
strings -a revolver_spawnables_assets_spawnable/revolver.bundle | grep -E "^(SLZ|Assembly-CSharp|UnityEngine|BLPTool|NoodledEvents|WeaponPack)"
```
`UnityFS` + `5.x.x` + `2021.3.16f1` is a Unity 2021 bundle. `strings` spots assembly/shader names and container paths; it does not parse the bundle.

### 5.2 UnityPy 1.25.4 (installed, Python 3.14.8)
```python
import UnityPy, collections
p = r"C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods\notnotnotswipez.Revolver\revolver_spawnables_assets_spawnable\revolver.bundle"
env = UnityPy.load(p)
print(collections.Counter(o.type.name for o in env.objects))
for o in env.objects:
    if o.type.name == "GameObject":
        d = o.read_typetree(); print(d.get("m_Name"), len(d.get("m_Component", [])))
```
Verified output: `GameObject 326, Transform 326, MonoBehaviour 290, MeshRenderer 26, BoxCollider 26, MeshFilter 26, Texture2D 21, Mesh 20, AudioClip 14, Animator 7, Material 7, Shader 4, AnimationClip 4, Rigidbody 3, ConfigurableJoint 3`; container `Assets/RevolverModels/RevolverItem.prefab`.

Inspect the `<Barcode>_monoscripts.bundle` for script ownership:
```python
env = UnityPy.load(r"...\notnotnotswipez.Revolver_monoscripts.bundle")
for o in env.objects:
    if o.type.name == "MonoScript":
        d = o.read(); print(d.m_ClassName, d.m_AssemblyName, d.m_Namespace)
```
Verified: `('Gun','SLZ.Marrow.dll','SLZ.Marrow')`, `('GunTrigger','Assembly-CSharp.dll','SLZ.Bonelab')`, `('CratePreview','BLPTool.dll','BLPTool')`, `('LifeCycleEvtEditorRunner','Noodled-Events.dll','NoodledEvents')`. This is the direct explanation for missing-script warnings: the prefab carries MonoBehaviours from editor-only or unshipped assemblies.

Prefab MonoBehaviours reference the monoscripts bundle as external `m_FileID = 1`; resolving `m_Script.m_PathID` needs both files (or AssetStudio/Addressables). Listing the monoscripts bundle is enough for "which scripts does this prefab need".

### 5.3 AssetRipper / AssetStudio
- AssetRipper is **GPL-3.0**; AssetStudio is **MIT**. Check licenses before redistributing tool code; extracted game assets are a separate copyright issue. [web: https://github.com/AssetRipper/AssetRipper/blob/master/LICENSE.md] [web: https://github.com/AssetRipper/AssetRipper/blob/master/Source/Licenses/AssetStudio.md]
- Only a shortcut folder `C:\Users\<USER>\AppData\Local\AssetStudioGUI` exists here; neither GUI is installed. `[UNVERIFIED]` for local workflows.
- They export meshes/textures/prefabs and browse `CAB-*`, but do not understand Marrow barcodes, pallet JSON, or Addressables keys. Pair with §6.
- Do not re-import extracted BONELAB assets into a public pallet.

## 6. Addressables and pallet debugging
### 6.1 Startup chain
1. `StreamingAssets\aa\settings.json` declares the bootstrap catalog (`catalog_MarrowGame.json`) and provider. [local: ...\aa\settings.json]
2. `StandaloneWindows64\MarrowGame.json` is a v2 object store listing pallets:
```json
{"version":2,"root":{"ref":"1","type":"1"},
 "objects":{"1":{"gameTitle":"BONELAB",
   "gamePallets":["SLZ.BONELAB.Core","SLZ.BONELAB.Content","SLZ.Backlot"],
   "standalonePallets":["SLZ.Marrow"],"isa":{"type":"1"}}}, ...}
```
[local: ...\StreamingAssets\aa\StandaloneWindows64\MarrowGame.json]
3. `LoadGamePallets` loads standalone first, then game pallets with `customCatalog: marrowGame.GameTitle`; game pallets share `catalog_BONELAB.json`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1266-1285]
4. Per pallet: JSON -> catalog path (`catalog_<Barcode>.json`, or `catalog_<GameTitle>.json` for game pallets) -> `LoadContentCatalogAsync` -> manifest -> `AddPallet`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1346-1422]
5. Mods are discovered by game-side `LoadPalletsFromModsFolder` (log line), not the SDK folder loader.

### 6.2 Interpreting pallet load lines
| Line | Meaning | If absent/wrong |
|---|---|---|
| `AssetWarehouse: Found catalog for pallet X: <path>` | `File.Exists(catalogPath)` succeeded | Catalog filename/path wrong |
| `AssetWarehouse: Loaded catalog <path>: N keys` | Catalog locator returned | N=0 = empty/broken catalog build |
| `AssetWarehouse: Failed to open catalog for pallet X at <path>` | Addressables returned null | Corrupt catalog, version mismatch, bad dependency |
| `AssetWarehouse: Cannot load catalog from path ...` | `File.Exists` false | Missing `catalog_*.json`, wrong barcode/folder |
| `AssetWarehouse: Cannot read pallet.json at <path>` | `UnpackJsonFromFile` null | Malformed/legacy JSON, unknown `isa.type`, missing root |
| `AssetWarehouse: Cannot load pallets from folder, missing folder: <path>` | `Directory.Exists` false | Wrong `Mods` path/drive |
Branches: [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1310-1431]; `Found catalog` 1357, `Cannot read` 1336, `Failed to open` 1411, `Cannot load catalog` 1426.

### 6.3 Decode catalog keys (verified)
`m_KeyDataString` is base64; decoding exposes GUID keys and bundle paths:
```bash
cd "C:\Users\<USER>/AppData/LocalLow/Stress Level Zero/BONELAB/Mods/notnotnotswipez.Revolver"
jq -r .m_KeyDataString catalog_notnotnotswipez.Revolver.json | base64 -d | strings -n 4
# f5add3c81d3fbab40b756a4b85765a90
# 5b521e6ea3b2b734fa345be26d547dbb
# notnotnotswipez.Revolver_monoscripts_....bundle
# revolver_spawnables_assets_spawnable/revolver_....bundle
```
The pallet crates carry the same GUIDs:
```bash
jq -r '.objects[] | select(.mainAsset) | "\(.barcode) \(.mainAsset)"' notnotnotswipez.Revolver.pallet.json
# notnotnotswipez.Revolver.Spawnable.Revolver 5b521e6ea3b2b734fa345be26d547dbb
```
`MarrowAsset.LoadAssetAsync` passes `AssetGUID` to `Addressables.LoadAssetAsync<TObject>(AssetGUID)`, so an absent GUID becomes `InvalidKeyException`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:80-85]

### 6.4 Cross-check every crate in a pallet
```python
import json, glob, base64, re
pal = json.load(open(glob.glob("*.pallet.json")[0], encoding="utf-8"))
cat = json.load(open(glob.glob("catalog_*.json")[0], encoding="utf-8"))
keys = set(re.findall(rb"[0-9a-f]{32}", base64.b64decode(cat["m_KeyDataString"])))
for obj in pal["objects"].values():
    g = obj.get("mainAsset")
    if isinstance(g, str) and re.fullmatch(r"[0-9a-f]{32}", g) and g.encode() not in keys:
        print("MISSING", obj.get("barcode"), g)
```
Verified across 88 sampled pallets: exactly one broken crate, `HunterMvPz.HuntersWeaponPack.Spawnable.Mag12GShell`, `mainAsset 377021786e1987540acc4f0c22ee73da`, zero matches in `catalog_HunterMvPz.HuntersWeaponPack.json` (475 GUID keys). Spawning it throws `InvalidKeyException`. Fix: assign the actual prefab and repack, or remove the crate. [local: ...\Mods\HunterMvPz.HuntersWeaponPack\HunterMvPz.HuntersWeaponPack.pallet.json]

Real game-side failure of the same shape:
```
UnityEngine.AddressableAssets.InvalidKeyException: ... No Location found for Key=1a1052fa34dd9c64f97649608a7ea689
...
AssetWarehouse: Failed to load MainAsset from Crate(SpawnableCrate) "BONELAB Core:Muzzle Flare Plasma"
```
[local: Player.log:366711-366749]
The GUID is absent from both `catalog_BONELAB.json` and `catalog_SLZ.Marrow.json`, yet a base-game crate points at it: catalog/content mismatch, not a mod. Verify Steam files; do not assume every `BONELAB Core` crate loads here.

### 6.5 Missing/stale bundles
Check every `PALLET_BARCODE` internal id resolves:
```python
import json, glob, os
cat = json.load(open(glob.glob("catalog_*.json")[0], encoding="utf-8"))
for s in cat.get("m_InternalIds", []):
    if "PALLET_BARCODE:" not in s: continue
    rel = s.split(":", 2)[2].lstrip("\\/").replace("\\", "/")
    if rel.endswith(".bundle") and not os.path.exists(rel): print("MISSING BUNDLE", rel)
```
Verified: zero missing bundles in the sampled `Mods` tree. A missing `.bundle` is a provider failure, not `InvalidKeyException`. Stale bundles are the inverse: files no catalog lists; they are dead weight, never loaded. `catalog_*.hash` is a 32-char ASCII sidecar (`3bea15b2e369d767f00d8fbb2589407c`), not the JSON MD5 and not `m_BuildResultHash` (`a3c11e9dc142a72e67b322524ecc8649` for the same catalog). Copy it with the catalog; do not regenerate.

### 6.6 404s and repositories
- Pallet catalogs are local; normal pallets have no HTTP 404. Remote failure happens when loading mod repositories.
- `repositories.txt` lives in the game data folder (`%APPDATA%\..\LocalLow\Stress Level Zero\BONELAB\repositories.txt`); absent here = no custom repos, normal. [wiki: ModRepositories.md]
- Real failure:
```
UnityWebRequestException: Cannot connect to destination host
  at SLZ.Bonelab.UI_ModGroup.Load_Repositories () ...
```
[local: Player-prev.log:918-924]
Cause: a repo URL is unreachable/offline. Fix/remove it, or `repo.add <url>` a reachable mirror and reopen `Mods -> Settings`. [wiki: ModRepositories.md]
- A true HTTP 403/404 surfaces in the same `Load_Repositories` path or Forklift's download log; the exact status text is not in this log. `[UNVERIFIED]`

### 6.7 DevMode WebSocket commands
Enable in-game `Mods -> Settings -> Developer Mode`; in Unity use `Stress Level Zero -> Void Tools -> DevMode` and connect to `ws://127.0.0.1:50152/console` (Quest: `ws://<headset-ip>:50152/console`). [wiki: DeveloperMode.md] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow.Editor/SLZ.Marrow/DevModeWindow.cs:15-23]
| Command | Effect | Evidence |
|---|---|---|
| `assetwarehouse.reload <barcode>` | Reload one pallet (repack + copy first) | SDK button sends exactly this [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow.Editor/SLZ.Marrow/DevModeWindow.cs:109] |
| `aw.reload` | Documented alias | [wiki: DeveloperMode.md] |
| `level.reload` | Reload current level | [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow.Editor/SLZ.Marrow/DevModeWindow.cs:98] |
| `repo.add <url>` / `repo.del` / `repo.delete` / `repo.list` | Manage repos | [wiki: DeveloperMode.md] [wiki: ModRepositories.md] |
| `volume master\|music\|sfx #` | Volume | [wiki: DeveloperMode.md] |
| `help` | List commands | [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Console/HelpConsoleCommand.cs:12] |

Game classes: `Il2CppSLZ.Bonelab.DebugConsoleWebSocketBehavior`; `Il2CppSLZ.Bonelab.Console.AssetWarehouseReloadConsoleCommand`, `...AssetWarehouseLoadConsoleCommand`, `...AssetWarehouseUnloadConsoleCommand`, `...LevelReloadConsoleCommand`, `...RepoConsoleCommand`, `...SpawnConsoleCommand`, `...SaveConsoleCommand`, `...SceneListConsoleCommand`, `...AvatarConsoleCommand`, `...TeleportConsoleCommand`, `...WhereAmIConsoleCommand`, `...CheaterConsoleCommands`. [game: Assembly-CSharp.dll]
Caveats: `aw.reload` does not repack/copy; the wiki requires repack + copy into `BONELAB\MODS` first. The socket is local, plaintext, unauthenticated — do not leave Developer Mode on an untrusted network. `[INFERENCE]` The Unity window only logs replies to its own console (`Debug.Log(e.Data)`), not the game log. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow.Editor/SLZ.Marrow/DevModeWindow.cs:55]

## 7. Live debugging
### 7.1 BoneMenu debug page
BoneLib 3.1.4 has `Page`, `CreateFunction`, `CreateBool`, `CreateFloat`, `Menu.CurrentPage`.
```csharp
using BoneLib.BoneMenu;
using MelonLoader;
using UnityEngine;

public static class DebugPage
{
    public static void Create()
    {
        var page = Page.Root.CreatePage("MyMod Debug", Color.cyan);
        page.CreateFunction("Dump warehouse", Color.white, () =>
            MelonLogger.Msg($"pallets={Il2CppSLZ.Marrow.Warehouse.AssetWarehouse.Instance.PalletCount()}"));
        page.CreateBool("Verbose logging", Color.white, false, v => MelonLogger.Msg($"verbose={v}"));
    }
}
```
Verified signatures: `CreatePage(string, Color, int maxElements = 0, bool createLink = true)`, `CreateFunction(string, Color, Action)`, `CreateBool(string, Color, bool, Action<bool>)`. For a live page, keep element references and update names/values from `OnUpdate`; BoneMenu raises `OnElementChanged` on assignment. `[INFERENCE]`

### 7.2 Logging from a code mod
```csharp
public class MyMod : MelonMod
{
    public override void OnInitializeMelon()
    {
        MelonLogger.Msg("MyMod init");
        MelonLogger.Warning("config missing, using defaults");
        MelonLogger.Error("optional feature disabled");
    }
    public override void OnUpdate()
    {
        if (Time.frameCount % 300 == 0) MelonLogger.Msg($"frame={Time.frameCount} dt={Time.unscaledDeltaTime:F4}");
    }
}
```
`MelonLogger.Msg/Warning/Error` accept `(string, params object[])`. These go to `Latest.log`; use `Debug.Log` only when they must also reach `Player.log`.

### 7.3 Harmony patch verification
```csharp
using HarmonyLib;
using MelonLoader;

public class Patches
{
    public static HarmonyLib.Harmony Harmony = new("Author.MyMod");
    public static void Apply()
    {
        Harmony.PatchAll(typeof(Patches).Assembly);
        foreach (var m in Harmony.GetPatchedMethods())
            MelonLogger.Msg($"patched: {m.DeclaringType?.FullName}.{m.Name}");
    }
}
```
Verified in installed `0Harmony.dll`: `Harmony(string id)`, `PatchAll(Assembly)`, instance `GetPatchedMethods()` (not static), `UnpatchSelf()`, static `HasAnyPatches(string)`. Set `harmony_log_level = "IL"` for patch diagnostics; failures show `Patching exception in method ...` / `IL compilation error`. An applied patch that does nothing is usually a wrong overload or a method never called in that path. IL2CPP methods that are inlined may not be patchable. `[INFERENCE]` A `TypeLoadException` at init is a version mismatch, not a Harmony failure.

### 7.4 Safe mode and bisection
1. **Vanilla:** `--no-mods`, or `[loader] disable = true` in `UserData\Loader.cfg`. `MelonLoader.dll` documents the flag as "Equivalent to the '--no-mods' launch option". [local: UserData/Loader.cfg:2-3]
2. **Code-mod bisect:** move half of `Mods\*.dll` out, restart, repeat. Keep `BoneLib.dll` if the suspect depends on it.
3. **Content bisect:** move pallet **directories** and their root `.manifest` files out. Orphan manifests are deleted by `CleanupPalletManifests`; back them up if `installedDate` matters. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:187-203]
4. **Dependencies:** `0 UserLibs loaded` means no `UserLibs` assemblies. Missing dependency = `FileNotFoundException`/`TypeLoadException` during `OnInitializeMelon`.
5. **`mod_blacklist.txt` is LabFusion's server blacklist** (mod.io ID/URL ID/barcode), not a MelonLoader disable list. [local: ...\BONELAB\Fusion\mod_blacklist.txt]

### 7.5 MelonPreferences
- Global: `N:\<BONELAB_INSTALL>\UserData\MelonPreferences.cfg`; per-mod files may be under `UserData\<ModName>\<ModName>.cfg` (e.g. `Not Enough Photons\MagPerception\MagPerception.cfg` in an older log).
- TOML-like: `[Section]`, `Key = value`, quoted strings, full-precision floats (`"Render Scale" = 0.19999992847442627`).
- BoneLib's `[BoneLib] LoggingMode = "NORMAL"` gates `ModConsole.Msg(..., LoggingMode.DEBUG)`. Set it to `DEBUG` when a mod "logs nothing". [local: UserData/MelonPreferences.cfg:5]
- Delete a mod's section to reset defaults; back up first if it holds bindings.

## 8. Performance debugging
### 8.1 Content/editor
- Unity Profiler on the content project in Play Mode (CPU, GC Alloc, Rendering, Physics, Memory) measures SDK facsimiles and your prefab, not the shipped IL2CPP player.
- Frame Debugger / Rendering Statistics for draw calls, batches, SetPass calls, shadow atlas. Real log symptom: `Reduced additional punctual light shadows resolution by 2 to make 6 shadow maps fit in the 1024x1024 shadow atlas.` [local: Player.log:1037]
- Physics: count `Rigidbody`, `ConfigurableJoint`, `PuppetMaster` (ragdolls), `MarrowEntity` before packing. Ragdolls dominate here: `PuppetMaster.Update` appears 340× as a stack frame, `MuscleCollisionBroadcaster.OnCollisionEnter` 74×.
- Zone/culling NREs (`MarrowEntity.OnCullResolve`, 195×) cluster at zone boundaries; test spawns there. `[INFERENCE]`

### 8.2 Release-player counters with `ProfilerRecorder`
`ProfilerRecorder` works in release players, but only counters marked "Available" are populated. `GC Allocated In Frame` and most physics counters are **Unavailable** in release; `Draw Calls Count`, `Batches Count`, `SetPass Calls Count`, and `Triangles Count` are **Available**. Use those plus your own `Time` measurement. [web: https://docs.unity.com/en-us/engine/7000.0/script-reference/unity/profiling/profilerrecorder] [web: https://docs.unity.com/en-us/engine/6000.3/manual/analysis/profiler/counters-reference]
```csharp
using Unity.Profiling;
using UnityEngine;

public class PerfHud : MonoBehaviour
{
    ProfilerRecorder sysMem, gcMem, gcReserved, drawCalls; float acc; int frames;
    void OnEnable()
    {
        sysMem = ProfilerRecorder.StartNew(ProfilerCategory.Memory, "System Used Memory");
        gcMem = ProfilerRecorder.StartNew(ProfilerCategory.Memory, "GC Used Memory");
        gcReserved = ProfilerRecorder.StartNew(ProfilerCategory.Memory, "GC Reserved Memory");
        drawCalls = ProfilerRecorder.StartNew(ProfilerCategory.Render, "Draw Calls Count");
    }
    void OnDisable() { sysMem.Dispose(); gcMem.Dispose(); gcReserved.Dispose(); drawCalls.Dispose(); }
    void Update()
    {
        acc += Time.unscaledDeltaTime; frames++;
        if (acc < 5f) return;
        float ms = acc / frames * 1000f;
        MelonLoader.MelonLogger.Msg($"avg {ms:F2} ms ({1000f/ms:F1} fps), sys={sysMem.LastValue/1048576}MB " +
            $"gc={gcMem.LastValue/1048576}MB reserved={gcReserved.LastValue/1048576}MB draws={drawCalls.LastValue} gcCount={System.GC.CollectionCount(0)}");
        acc = 0; frames = 0;
    }
}
```
Check `recorder.Valid` before trusting values; invalid recorders return 0. On-demand object counts:
```csharp
var puppets = Object.FindObjectsOfType<Il2CppSLZ.Marrow.PuppetMasta.PuppetMaster>();
var bodies  = Object.FindObjectsOfType<Rigidbody>();
var poolees = Object.FindObjectsOfType<Il2CppSLZ.Marrow.Pool.Poolee>();
MelonLogger.Msg($"puppets={puppets.Length} rigidbodies={bodies.Length} poolees={poolees.Length}");
```
`FindObjectsOfType` is expensive; call it from a button, not every frame.

### 8.3 Log signals that matter
| Signal | Reading |
|---|---|
| `Unloading 4828 unused Assets ... Total: 808 ms (DeleteObjects: 694 ms)` | Large scene unload / asset churn. [local: Player.log:230136] |
| `[Scene Streamer] Unloaded 304 crates from memory` | Many resident crates; transition cost. [local: Player.log:230134] |
| `Loaded Objects now: 16201` | Live object count before unload; compare levels. [local: Player.log:1199470] |
| `Volumetric Areas count: 0` | No volumetric zones; if unexpected, wiring issue. [local: Player.log:576] |
| `Switched LOD Bias from 1 to 2.073123` | Dynamic LOD bias; higher = more mesh detail/GPU cost. [local: Player.log:582] |
| `Reduced additional punctual light shadows resolution by 2 ...` | Shadow atlas saturated; reduce shadow-casting lights. [local: Player.log:1037] |
| `Failed to create agent ... not close enough to the NavMesh` ×2,691 | NPC spawns off NavMesh; AI cost + log spam. [local: Player.log:8135] |
| `Object Cleanup Volume ... fell through the cracks` ×2,015 | Objects escaping zones/cleanup; leaks and spikes. [local: Player.log:1668] |

### 8.4 Quest / Android
No `adb` on this PC (`which adb` empty); commands untested here. `[UNVERIFIED]` locally.
```bash
adb devices
adb shell pm list packages | grep -i bonelab
adb logcat -c; adb logcat -s Unity
adb logcat -s VrApi,crcs
adb logcat > quest-crash.log          # then search for "backtrace:"
adb bugreport quest-bugreport.zip
adb shell dumpsys meminfo com.StressLevelZero.BONELAB
adb shell am broadcast -n com.oculus.ovrmonitormetricsservice/.SettingsBroadcastReceiver -a com.oculus.ovrmonitormetricsservice.ENABLE_OVERLAY
adb shell am broadcast -n com.oculus.ovrmonitormetricsservice/.SettingsBroadcastReceiver -a com.oculus.ovrmonitormetricsservice.ENABLE_CSV
adb pull /sdcard/Android/data/com.oculus.ovrmonitormetricsservice/files/CapturedMetrics/
```
[web: https://developers.meta.com/horizon/documentation/unity/ts-logcat/] [web: https://developers.meta.com/vr/documentation/unity/ts-ovrmetricstool]
- `-s Unity` filters Unity's tag; `-s VrApi,crcs` shows clock levels, stale frames, thermal throttling.
- OVR Metrics CSV is the best frame-rate/thermal evidence; install it **before** launching BONELAB or the install force-closes the app.
- Quest/LemonLoader log paths differ; discover with `adb shell find /sdcard/Android/data/com.StressLevelZero.BONELAB -iname "*.log"` rather than guessing.
- Android release builds cannot attach to the desktop Profiler without a development build; use logcat, OVR Metrics, and in-mod `ProfilerRecorder`. `[INFERENCE]`

## 9. Triage decision tree
```
Game does not reach the menu
+-- Latest.log absent/stops before "Melon Assembly loaded" -> loader/bootstrap; retry --no-mods; check GameAssembly/version.dll
+-- Latest.log has a suspect DLL then stops -> mod init crash; remove DLL
+-- Player.log stops after "MarrowGame: Addressables Init" -> aa/settings.json, catalog_MarrowGame.json
+-- Player.log stops after "Load Initial Pallets" -> last AssetWarehouse line (pallet/catalog)
Crashes/hangs after loading
+-- Tail Player.log / crash folder / Event Viewer; retry --no-mods; bisect pallet folders
Content missing or will not spawn
+-- Pallet loaded? rg "AssetWarehouse:.*<Barcode>"; no "Loaded catalog" -> catalog path/JSON/Addressables
+-- Manifest exists and "active": true?
+-- "[AssetSpawner] Could not spawn" -> crate/bundle/pallet; "InvalidKeyException Key=<guid>" -> run §6.4 GUID check
+-- "referenced script ... missing" -> ship/strip script; UnityPy mono list
Pink/invisible materials
+-- "Shader ... fallback ... not found" -> URP stripping/version
+-- "Could not open file archive:/CAB-...resS" -> incomplete bundle copy
+-- check material shader (URP/Lit vs Built-in)
Code mod feature no-op
+-- Latest.log: init? TypeLoad/FileNotFound? Harmony GetPatchedMethods, harmony_log_level="IL"
+-- Version mismatch: game build, BoneLib, LabFusion, dependency; test BoneLib + suspect only
Stutter/low FPS/long loads
+-- Content Profiler/Rendering Statistics/physics counts; runtime ProfilerRecorder + object counts
+-- Log unload totals, Loaded Objects, shadow atlas, NavMesh spam; Quest OVR Metrics + VrApi/crcs
```

## 10. Real error signatures
| # | Signature | Where | Cause | Fix |
|---:|---|---|---|---|
| 1 | `NullReferenceException ... at SLZ.Marrow.Interaction.MarrowEntity.OnCullResolve` | `Player.log:548` | Game culling callback hits a null entity at zone edges (195×) | Avoid zone-edge spawns; update game/mod; non-fatal |
| 2 | `InvalidKeyException ... Key=1a1052fa...` + `Failed to load MainAsset ... "BONELAB Core:Muzzle Flare Plasma"` | `Player.log:366711`, `:366749` | Catalog lacks the GUID a base-game crate references | Verify Steam files/reinstall; don't rely on that crate |
| 3 | `[AssetSpawner] Could not spawn for barcode: null.empty.barcode` (45×) | `Player.log:1030` | Content field left as empty barcode | Assign a real crate reference |
| 4 | `[AssetSpawner] Could not spawn ... CyberBlue.FusionFirearms.Spawnable.CartridgeLPSMGCase` (52×) | `Player.log:162927` | Weapon-pack ammo crate not loaded/resolvable | Install owning pallet; `aw.reload`; verify barcode |
| 5 | `The referenced script (WeaponPackAudioSource) ... missing!` (480×) | `Player.log:6468` | MonoBehaviour assembly absent at runtime | Install defining code mod, or strip component |
| 6 | `The referenced script (BLPTool.CratePreview) ... missing!` (329×) | `Player.log:817` | Editor-only `CratePreview` (`ObjectPreview`) packed into prefab | Remove editor-only components; repack |
| 7 | `The referenced script (NoodledEvents.LifeCycleEvtEditorRunner) ... missing!` (108×) | `Player.log:578680` | Noodled Events editor runner serialized into content | Install runtime assembly if supported, else remove |
| 8 | `The referenced script (Unknown) ... missing!` (406×) | `Player.log:513` | Missing script with no class name | Inspect with UnityPy; strip component |
| 9 | `Failed to call AnimationEvent Invoke of class LifeCycleEvents.` + parameter error | `Player.log:12409` | UltEvents animation event has unsupported signature | Use 0/1 supported parameter |
| 10 | `TargetException: Object does not match target type.` + AggregateException (482) | `Player.log:7037` | UltEvent delegate target wrong type after pooling/despawn | Rebind event holder on spawn; clear stale delegates |
| 11 | `Attempted to Invoke a PersistentCall which couldn't find it's method: SetRig` (`Fire`, `set_parent`) | `Player.log:27190` | Serialized UltEvent method missing/renamed, often after upgrade | Rebind; keep SDK/UltEvents versions consistent |
| 12 | `Coroutine couldn't be started ... 'Equip Audio Optic' is inactive!` (338×) | `Player.log:4172` | UltEvent fires on inactive object | Activate first or move event |
| 13 | `Failed to create agent ... not close enough to the NavMesh` (2,691×) + `CalculatePolygonPath ... active agent` | `Player.log:8135` | NPC/ragdoll spawn off baked NavMesh | Bake under spawn area; snap points; check zones |
| 14 | `Only custom filters can be played ... (WindBuffetSFX)` (50×) | `Player.log:557` | AudioSource with mixer group but no clip/filter | Assign clip or remove mixer group |
| 15 | `Object Cleanup Volume .../Trainstation_04.unity/PhysicsRig fell through the cracks` (2,015 total) | `Player.log:1668` | Content objects escape zones; leaked `PhysicsRig`, cartridges | Register with `Poolee`/`MarrowEntity`; fix zone bounds |
| 16 | `Jenga Block (15) Is not in a pool cannot despawn` (24×) | `Player.log:1140698` | Despawning an object never pool-spawned | Use `Poolee`/`AssetSpawner`; don't despawn scene objects |
| 17 | `Could not open file archive:/CAB-...resS` + `async texture load: failed` | `Player.log:26475-26476` | Bundle streamed resource missing/incomplete | Reinstall pallet wholesale; keep `*.resS`/deduped dirs |
| 18 | `Shader 'URP/Particles/Simple Lit': fallback shader '.../Unlit' not found` (27×) | `Player.log:688` | URP shader/fallback stripped or wrong pipeline | Use SLZ URP shader set; include fallback; rebuild |
| 19 | `Unknown valueKey: SLZ.Bonelab.final_ammo_delta` (7×) | `Player.log:573` | Save key absent in this build | Ignore unless progression is wrong; migrate/reset |
| 20 | `TypeLoadException: Could not load type 'LabFusion.Representation.FusionMasterList'` | `Logs/26-5-8_1-49-47.log:394` | Old mod (NoFusionBackdoor) built against removed LabFusion API | Update/remove mod; match LabFusion version |
| 21 | `[LabFusion] Failed downloading spawnable notnotnotswipez.Skateboard.Spawnable.Camcorder!` | `Latest.log` 2026-11-28 09:03 | Client lacks spawnable and download failed/denied | Install spawnable; enable downloads; host allow |
| 22 | `UnityWebRequestException: Cannot connect to destination host` at `UI_ModGroup.Load_Repositories` | `Player-prev.log:918` | Repo URL unreachable/offline | Fix/remove URL; `repo.add` working mirror |
| 23 | `Failed to remove scene from Addressables profiler for Scene(scene_BoneLab_Loading)` (8×) | `Player.log:606` | Addressables profiler bookkeeping warning | Ignore; normal on level changes |
| 24 | `Warning: Invalid quaternion rotation. Setting quaternion rotation to identity` (14×) | `Player.log:3943` | Content transform has invalid quaternion | Fix prefab transform; re-export level |
| 25 | `Rethrow as AggregateException ... (Exception has been thrown by the target of an invocation.)` (103×) | `Player.log` | Reflection-invoked event threw; inner exception above | Read preceding exception, not wrapper |

## 11. Gotchas
- The game itself emits hundreds of `MarrowEntity.OnCullResolve` and `HighlightUI.SetColors` NREs per level load. Compare a `--no-mods` session before filing a mod bug.
- `Player.log` is overwritten at launch, not appended per session. `Player-prev.log` is the only previous copy unless you archive.
- A missing catalog logs `Cannot load catalog from path` only in the `else`; `Found catalog` appears only when `File.Exists` succeeds. If neither appears for a pallet, the pallet JSON itself did not load. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1355-1357]
- `.hash` is not reproducible with MD5; copy it, don't regenerate.
- `m_KeyDataString` decoding via `strings` can miss short/non-ASCII keys; parse the key table for a definitive check. `[INFERENCE]`
- Base-game catalogs can be inconsistent after updates (the `Muzzle Flare Plasma` GUID proves it); verify Steam files before deep debugging.
- UnityPy reads assets, not IL2CPP code: it gives script references and serialized fields, not behavior.
- `ilspycmd` on interop assemblies is not source recovery: names/signatures/attributes only.
- Developer Mode is a live code-execution surface on port 50152; don't leave it on an untrusted network. `[INFERENCE]`
- Quest logs are not at PC paths; use `adb shell find` and `adb logcat`.
- `--no-mods` does not remove content pallets; BONELAB still loads `Mods/`. Move pallet folders/manifests to test vanilla content.
- `Fusion/mod_blacklist.txt` only blocks mods on a LabFusion server by mod.io ID/URL ID/barcode.

## Verification notes
- Read the project brief and `AGENTS.md`; followed deep-dive wave 2 scope and citation rules.
- Counted/quoted `Player.log` (84,324,783 bytes, 1,200,573 lines), `Player-prev.log` (120,691 bytes), `Latest.log` (211,685 bytes), and rotated `MelonLoader/Logs/*.log`; §3 counts via `grep -Fc`.
- Verified `ilspycmd` 11.2.0.10050 and exercised `-l c`, `-t`, `-m`, `-il`, `--list-resources`, `-p` help; confirmed mod DLLs are real C# and game assemblies are Il2CppInterop wrappers.
- Verified UnityPy 1.25.4 on `revolver.bundle` and `notnotnotswipez.Revolver_monoscripts.bundle`; §5.2 counts/names/assemblies are actual output. Verified bundle headers with `xxd` (`UnityFS`, `5.x.x`, `2021.3.16f1`) and `strings`.
- Verified catalog decoding with `jq -r .m_KeyDataString | base64 -d | strings`; confirmed Revolver keys match `mainAsset` GUIDs and that the `Muzzle Flare Plasma` GUID is absent from both game catalogs.
- Ran the crate-vs-catalog cross-check across all sampled pallets; found one broken crate (`HunterMvPz...Mag12GShell`) and zero missing bundle files.
- Read `MarrowGame.json` and `aa/settings.json`; confirmed pallet order and bootstrap catalog.
- Verified DevMode path/commands in Extended source and cross-checked names against `DeveloperMode.md`/`ModRepositories.md`; confirmed game-side console command types in `Assembly-CSharp.dll`.
- Verified `--no-mods`/loader options in `MelonLoader.dll` strings and `Loader.cfg`; verified `MelonPreferences.cfg` and BoneLib's logging gate.
- Verified BoneMenu signatures and `0Harmony` API by decompiling `BoneLib.dll`/`0Harmony.dll`.
- Checked crash paths against Unity/Meta docs; no local dump, so dump inspection is `[UNVERIFIED]`. No Unity Editor run, no game launch, no installed mod files modified.

## Open questions
- Exact Addressables `m_KeyDataString` binary layout is not documented here; `strings` is a heuristic. A parser would make the GUID check exact for all key types.
- Why `BONELAB Core:Muzzle Flare Plasma` points at a GUID absent from both shipped catalogs is unresolved; it may be a stripped packed asset or stale reference. Steam verification was not run.
- The `.resS` failures could not be tied to a pallet because the `CAB-*` names are absent on disk; a bundle-to-catalog ownership map would settle it.
- No `adb`, crash dump, or installed AssetRipper/AssetStudio GUI locally, so Quest logcat, dump analysis, and GUI extraction are documented but unexecuted.
