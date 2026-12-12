---
title: Code mod recipes — compile-verified BoneLib / Harmony / LabFusion snippets
applies_to: BONELAB 1.744.58126 (Unity 2021.3.16f1, MelonLoader 0.7.2, Il2CppInterop 1.5.1) / BoneLib 3.1.4 reported (≈3.2.1 behavior) / LabFusion 1.14.3 / Marrow SDK 1.2.x content side
confidence: high (compilation), medium (runtime behavior; no game launch performed)
last_verified: 2026-12-10
---

# Code mod recipes

Complete, compilable C# for the shipped IL2CPP game. All recipes built together in `marrow-kb\_research\recipes` against the installed assemblies; nothing was deployed to `Mods`. Read `06-code-modding-runtime.md` for the loader/Il2Cpp/BoneLib model.

## TL;DR

- Target `net6.0`, x64. Compile against `MelonLoader\Il2CppAssemblies\*.dll`, `MelonLoader\net6\*.dll`, `Mods\BoneLib.dll`; never the SDK's editor `SLZ.Marrow.dll`. [local: N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies]
- Build pages in `OnInitializeMelon`; BoneLib initializes first via `MelonPriority(-1000000)`.
- Always pass `Vector3.one` to spawns: BoneLib's `scale` default is `default(Vector3)` (zero), passed as a non-null nullable. [local: Mods/BoneLib.dll → HelperMethods.SpawnCrate]
- Harmony targets must be `Il2Cpp*` types. `Gun.OnFire` and `Player_Health.TAKEDAMAGE` are patchable (`public virtual`/`public override`). [game: Il2CppSLZ.Marrow.dll → Gun; Player_Health]
- A prefix returning `false` skips the native method; BoneLib's postfixes still run, so `OnPlayerDamageReceived` means "damage attempted".
- `Player.RigManager`/`Head`/hands are null until `PlayerMarker.OnPlayerSpawned`; gate on `OnLevelLoaded` + `Player.HandsExist`.
- `MonoDisc` is a `DataCard`, not a crate; load `AudioClip` via `MarrowAssetT<AudioClip>.LoadAsset`.
- Embedded bundles need `<EmbeddedResource ... LogicalName="...">` + `LoadEmbeddedAssetBundle` + `LoadPersistentAsset<T>`; build the bytes in Unity 2021.3.16f1 (not done here; Unity was off-limits).
- Build result: **0 warnings, 0 errors**, `MarrowRecipes.dll` 36,864 bytes, SHA-256 `8d093e656532c64f9641e5d07e35a64be4fb365c31645e57b4a98c00db930305`.

## Build environment (exact)

| Assembly | Version | Timestamp |
|---|---|---|
| `Il2CppSLZ.Marrow.dll` | 0.0.0.0 | 2026-04-22 14:46:38 |
| `Assembly-CSharp.dll` | 1.0.0.0 | 2026-04-22 14:46:38 |
| `Il2Cppmscorlib.dll` | 4.0.0.0 | 2026-04-22 14:46:38 |
| `Il2CppUniTask.dll` | 0.0.0.0 | 2026-04-22 14:46:34 |
| `MelonLoader\net6\MelonLoader.dll` | 0.7.2.0 | 2026-03-03 21:55:30 |
| `MelonLoader\net6\0Harmony.dll` | 2.10.2.0 | 2026-03-03 21:55:30 |
| `Mods\BoneLib.dll` | 3.1.4.0 | 2026-01-22 08:32:20 |
| `Mods\LabFusion.dll` | 1.14.3.0 | 2026-11-27 07:47:14 |

Toolchain: .NET SDK `10.0.401`, `net6.0`, `LangVersion latest`, `AllowUnsafeBlocks true`; decompiler `ilspycmd` 11.2.0. Game facts (`MelonLoader\Latest.log`): game `1.744.58126`, Unity `2021.3.16f1`, MelonLoader `0.7.2`, Il2CppInterop `1.5.1`. [local: N:\<BONELAB_INSTALL>\MelonLoader\Latest.log]

### Shared scratch project

`_research\recipes\Recipes.csproj` mirrors `06-code-modding-runtime.md` §6 with three additions: `Il2CppUniTask.dll` (for `AssetSpawner.SpawnAsync`), `UnityEngine.AssetBundleModule.dll` (recipe 8), and `Mods\LabFusion.dll` (recipe 11). Default compile/embedded items are disabled; sources are `src\**\*.cs` plus:

```xml
<EmbeddedResource Include="Resources\samplebundle" LogicalName="recipes.samplebundle" />
```

All references use `<Private>false</Private>`, and there is no deploy target, so the build never writes to `Mods`. `src\AssemblyInfo.cs`:

```csharp
using MelonLoader;
[assembly: MelonInfo(typeof(Recipes.ModMain), "Marrow Recipe Book", "1.0.0", "KB")]
[assembly: MelonGame("Stress Level Zero", "BONELAB")]
[assembly: MelonAdditionalDependencies("BoneLib")]
```

`ModMain.OnInitializeMelon` creates `Page.Root.CreatePage("Recipes", Color.cyan)` and calls `Recipe01_Menu.Build`, `Recipe09_Preferences.Build`, `Recipe06_LevelAwareness.Build`, `Recipe11_FusionModule.Register`, `Recipe10_Transpiler.Apply`, `Recipe05_PlayerHooks.Subscribe`, `Recipe12_Diagnostics.LogEnvironment`.

Build: `dotnet build -c Release -v minimal` → `Build succeeded. 0 Warning(s) 0 Error(s)`. No game process was started; runtime statements come from decompiled bodies, not observed play.

## Recipe 1 — BoneMenu page: function, bool, int, enum, page link, tooltip, dialog
```csharp
using BoneLib.BoneMenu;
using MelonLoader;
using UnityEngine;
namespace Recipes;
public static class Recipe01_Menu
{
    public enum Quality { Low, Medium, High }
    public static Page Build(Page root)
    {
        Page page = root.CreatePage("Menu Demo", Color.green);
        FunctionElement button = page.CreateFunction("Say hello", Color.white,
            () => MelonLogger.Msg("[Recipes] Hello from BoneMenu"));
        button.SetTooltip("A plain button; callbacks run on the Unity main thread.");
        page.CreateInt("Spawn count", Color.yellow, 1, 1, 0, 10, value =>
            MelonLogger.Msg($"[Recipes] count={value}"))
            .SetTooltip("Int elements call back on every step.");
        page.CreateBool("Enabled", Color.cyan, true, value =>
            MelonLogger.Msg($"[Recipes] enabled={value}"))
            .SetTooltip("Bool elements toggle on select.");
        page.CreateEnum("Quality", Color.magenta, Quality.Medium, value =>
            MelonLogger.Msg($"[Recipes] quality={(Quality)value}"))
            .SetTooltip("Enum elements cycle the enum values.");
        Page child = page.CreatePage("Child page", Color.blue, 16, true);
        child.CreateFunction("Back", Color.white, () => Menu.OpenPage(page));
        page.CreatePageLink(child).SetTooltip("Links navigate to an existing Page.");
        page.CreateFunction("Delete save?", Color.red, () =>
            Menu.DisplayDialog("WARNING", "Delete your save?", null,
                () => MelonLogger.Msg("[Recipes] confirmed"),
                () => MelonLogger.Msg("[Recipes] denied")));
        return page;
    }
}
```

Refs: none. Build: pass.

Runtime: `CreatePage` is idempotent by name; `CreateEnum` passes a boxed `System.Enum`; `DisplayDialog(title, message, icon = null, confirm = null, deny = null)` accepts null actions; TMP rich text works in names. Failure: missing page → built before `OnInitializeMelon` or BoneLib absent; dialog no-ops → wrong overload.

## Recipe 2 — Spawn a crate at the hand or a head raycast
```csharp
using System;
using BoneLib;
using Il2CppSLZ.Marrow.Warehouse;
using MelonLoader;
using UnityEngine;
namespace Recipes;
public static class Recipe02_SpawnCrate
{
    private const string CrateBarcode = CommonBarcodes.Guns.M1911; // any spawnable crate
    public static bool IsSpawnable(string barcode)
    {
        if (string.IsNullOrWhiteSpace(barcode) || !Barcode.IsValidString(barcode))
            return false;
        AssetWarehouse warehouse = AssetWarehouse.Instance;
        return warehouse != null &&
               warehouse.TryGetCrate<SpawnableCrate>(new Barcode(barcode), out _);
    }
    public static void SpawnAtHand()
    {
        if (!Player.HandsExist)
            return;
        Transform hand = Player.RightHand.transform;
        Spawn(CrateBarcode, hand.position + hand.forward * 0.25f, hand.rotation);
    }
    public static void SpawnAtLook()
    {
        if (Player.Head == null)
            return;
        Vector3 origin = Player.Head.position, direction = Player.Head.forward;
        if (Physics.Raycast(origin, direction, out RaycastHit hit, 25f, ~0, QueryTriggerInteraction.Ignore))
            Spawn(CrateBarcode, hit.point + hit.normal * 0.1f, Quaternion.LookRotation(hit.normal));
        else
            Spawn(CrateBarcode, origin + direction * 1.5f, Quaternion.identity);
    }
    public static void Spawn(string barcode, Vector3 position, Quaternion rotation)
    {
        if (!IsSpawnable(barcode))
        {
            MelonLogger.Warning($"[Recipes] '{barcode}' is not a spawnable crate");
            return;
        }
        try
        {
            HelperMethods.SpawnCrate(
                barcode, position, rotation,
                Vector3.one,                 // default(Vector3) would be zero scale
                ignorePolicy: false,
                spawnAction: go => MelonLogger.Msg($"[Recipes] spawned {go.name}"),
                despawnAction: go => MelonLogger.Msg($"[Recipes] despawned {go.name}"));
        }
        catch (Exception e)
        {
            MelonLogger.Error($"[Recipes] spawn failed: {e}");
        }
    }
}
```

Refs: `UnityEngine.PhysicsModule` (shared project). Build: pass.

Runtime: `Barcode.IsValidString` checks shape only; the warehouse lookup is the real existence check. `spawnAction`/`despawnAction` observe but do not own the object — keep the `Poolee` from `SpawnAsync` (recipe 3) to despawn; `Object.Destroy` bypasses the pool. `ignorePolicy: false` lets `SpawnPolicyData` reject the spawn. Failure: nothing spawns → hands not ready or barcode absent; tiny/invisible → scale omitted.

## Recipe 3 — Direct `AssetSpawner` with `Spawnable`/`SpawnPolicyData`
```csharp
using System;
using BoneLib;
using Il2CppSLZ.Marrow.Data;
using Il2CppSLZ.Marrow.Pool;
using Il2CppSLZ.Marrow.Warehouse;
using MelonLoader;
using UnityEngine;
namespace Recipes;
public static class Recipe03_AssetSpawner
{
    public static void SpawnWithPolicy(SpawnPolicyData policy)
    {
        if (!Player.Head ||
            AssetWarehouse.Instance == null ||
            !AssetWarehouse.Instance.TryGetCrate<SpawnableCrate>(
                new Barcode(CommonBarcodes.Guns.M1911), out SpawnableCrate crate))
            return;
        var spawnable = new Spawnable
        {
            crateRef = new SpawnableCrateReference(crate.Barcode),
            policyData = policy
        };
        if (!spawnable.IsValid())
            return;
        AssetSpawner.Register(spawnable); // required once per Spawnable
        System.Action<GameObject> onSpawn = go =>
            MelonLogger.Msg($"[Recipes] spawn {go.name} scale={go.transform.localScale}");
        System.Action<GameObject> onDespawn = go => MelonLogger.Msg($"[Recipes] despawn {go.name}");
        try
        {
            AssetSpawner.Spawn(
                spawnable,
                Player.Head.position + Player.Head.forward * 1.2f,
                Quaternion.identity,
                new Il2CppSystem.Nullable<Vector3>(Vector3.one * 1.5f),
                null,               // parent
                ignorePolicy: true, // bypass SpawnPolicyData limits
                groupID: null,
                spawnCallback: onSpawn,     // implicit conversion to Il2CppSystem.Action<GameObject>
                despawnCallback: onDespawn);
        }
        catch (Exception e)
        {
            MelonLogger.Error($"[Recipes] Spawn threw: {e}");
        }
    }
}
```

Refs: none. Build: pass.

Runtime: `Spawnable` is a value type — finish configuring before `Register`/`Spawn`. `scale` is `Il2CppSystem.Nullable<Vector3>`; `null` means prefab scale, a nullable zero is not null. `SpawnPolicyData` fields: `groupByCrate`, `maxSize`, `mode` (`GROW`/`REUSEOLDEST`/`REUSENEWEST`/`REUSENONE`), `skipDisable`. `AssetSpawner.SpawnAsync` returns `UniTask<Poolee>` (needs `Il2CppUniTask.dll`) when you need a despawn handle. Failure: `IsValid()` false → empty `crateRef`; CS0571 → assign callbacks to `System.Action<GameObject>` locals, don't call `op_Implicit` explicitly; callbacks never fire → the spawn was rejected before the pool.

To spawn a shipped NPC donor and reskin it, see [39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md) §3; its model/audio swap is [40-npc-model-and-audio-replacement.md](40-npc-model-and-audio-replacement.md) §7.

## Recipe 4 — Patch a gun: `Gun.OnFire` prefix/postfix, ammo, RPM, fire mode
```csharp
using System;
using HarmonyLib;
using Il2CppSLZ.Marrow;
using MelonLoader;
using UnityEngine;
namespace Recipes;
internal static class Recipe04_GunPatch
{
    public static bool DoubleRpm = false;
    public static bool ForceAutomatic = false;
    public static bool InfiniteAmmo = false;
    [HarmonyPatch(typeof(Gun), nameof(Gun.OnFire))]
    internal static class Prefix
    {
        [HarmonyPrefix]
        private static bool OnFire(Gun __instance)
        {
            try
            {
                if (__instance == null)
                    return true;
                if (DoubleRpm)
                    __instance.roundsPerMinute = Mathf.Clamp(__instance.roundsPerMinute * 2f, 60f, 3000f);
                if (ForceAutomatic)
                    __instance.fireMode = Gun.FireMode.AUTOMATIC;
                if (InfiniteAmmo && __instance._magState != null)
                    __instance._magState.Refill();
                return true; // false cancels the shot
            }
            catch (Exception e)
            {
                MelonLogger.Error($"[Recipes] OnFire prefix: {e}");
                return true;
            }
        }
    }
    [HarmonyPatch(typeof(Gun), nameof(Gun.OnFire))]
    internal static class Postfix
    {
        [HarmonyPostfix]
        private static void OnFire(Gun __instance)
        {
            try
            {
                if (__instance == null || __instance._magState == null)
                    return;
                MelonLogger.Msg($"[Recipes] {__instance.name} fired: " +
                    $"ammo={__instance._magState.AmmoCount} " +
                    $"inserted={__instance.ammoSocket != null && __instance.ammoSocket.HasMagazine} " +
                    $"rpm={__instance.roundsPerMinute} mode={__instance.fireMode}");
            }
            catch (Exception e)
            {
                MelonLogger.Error($"[Recipes] OnFire postfix: {e}");
            }
        }
    }
}
```

Refs: none. Build: pass.

Runtime: BoneLib patches the same method for `OnPreFireGun`/`OnPostFireGun`; multiple patch classes coexist, but ordering is not contractual — add `[HarmonyPriority]` if it matters. `_magState` is null without a magazine; `internalMagazine`/`defaultMagazine` are prefab `MagazineData`, not live counts. `HasMagazine` is a property. `Gun.FireMode` = `MANUAL`/`SEMIAUTOMATIC`/`AUTOMATIC`; changes are per-instance and reset on respawn. Never set RPM ≤ 0 (fire delay divides by it). Failure: patch missing → wrong type/assembly; ammo always 0 → read `MagazineData`; gun won't fire → prefix returned false.

## Recipe 5 — Player damage/death: BoneLib events vs Harmony
```csharp
using System;
using BoneLib;
using HarmonyLib;
using Il2CppSLZ.Marrow;
using MelonLoader;
using UnityEngine;
namespace Recipes;
public static class Recipe05_PlayerHooks
{
    public static bool GodMode = false;
    public static float DamageMultiplier = 1f;
    public static void Subscribe()
    {
        Hooking.OnPlayerDamageReceived += (rig, dmg) =>
            MelonLogger.Msg($"[Recipes] damage event: {dmg} on {rig?.name}");
        Hooking.OnPlayerDeathImminent += rig =>
            MelonLogger.Warning($"[Recipes] death imminent: {rig?.name}");
        Hooking.OnPlayerDeath += rig => MelonLogger.Warning($"[Recipes] died: {rig?.name}");
        Hooking.OnPlayerResurrected += rig =>
            MelonLogger.Msg($"[Recipes] resurrected: {rig?.name}");
    }
    public static Player_Health GetPlayerHealth()
    {
        RigManager rig = Player.RigManager;
        if (rig == null || rig.health == null)
            return null;
        return rig.health.Cast<Player_Health>();
    }
    [HarmonyPatch(typeof(Player_Health), nameof(Player_Health.TAKEDAMAGE))]
    internal static class TakeDamage
    {
        [HarmonyPrefix]
        private static bool Prefix(Player_Health __instance, ref float damage)
        {
            try
            {
                if (GodMode)
                    return false; // skip the original native method
                if (!Mathf.Approximately(DamageMultiplier, 1f))
                    damage = Mathf.Max(0f, damage * DamageMultiplier);
                return true;
            }
            catch (Exception e)
            {
                MelonLogger.Error($"[Recipes] TAKEDAMAGE prefix: {e}");
                return true;
            }
        }
    }
    public static void Heal(float amount)
    {
        Player_Health h = GetPlayerHealth();
        if (h != null)
            h.curr_Health = Mathf.Min(h.max_Health, h.curr_Health + Mathf.Max(0f, amount));
    }
    public static void Kill() => GetPlayerHealth()?.Death();
}
```

Refs: none. Build: pass.

Runtime: BoneLib postfixes `TAKEDAMAGE`, `ApplyKillDamage`, `Death`, `LifeSavingDamgeDealt`; `OnLevelLoaded` fires after `Player.FindObjectReferences()` succeeds. A skipped original still runs postfixes, so the damage event is an attempt, not proof of health loss. `ref float` is supported; effects compound with other mods — order by priority. `RigManager.health` is `Health`; use `.Cast<Player_Health>()`. `curr_Health` is a public field. Failure: GodMode still dies → lethal path went through `ApplyKillDamage`; invalid cast → NPC rig.

## Recipe 6 — Level awareness, level listing, level loading
```csharp
using System;
using BoneLib;
using BoneLib.BoneMenu;
using Il2CppSLZ.Marrow.SceneStreaming;
using Il2CppSLZ.Marrow.Warehouse;
using MelonLoader;
using UnityEngine;
namespace Recipes;
public static class Recipe06_LevelAwareness
{
    private static bool _subscribed;
    public static void Build(Page root)
    {
        Page page = root.CreatePage("Levels", Color.gray);
        page.CreateFunction("List levels", Color.white, ListLevels);
        page.CreateFunction("Load Void G114", Color.red,
            () => LoadLevel(CommonBarcodes.Maps.VoidG114));
        Subscribe();
    }
    public static void Subscribe()
    {
        if (_subscribed)
            return;
        _subscribed = true;
        Hooking.OnLevelLoading += info =>
            MelonLogger.Msg($"[Recipes] loading '{info.title}' ({info.barcode})");
        Hooking.OnLevelLoaded += info =>
            MelonLogger.Msg($"[Recipes] loaded '{info.title}' ({info.barcode})");
        Hooking.OnLevelUnloaded += () => MelonLogger.Msg("[Recipes] level unloaded");
        Hooking.OnWarehouseReady += () =>
            MelonLogger.Msg($"[Recipes] {AssetWarehouse.Instance.CrateCount()} crates");
    }
    public static bool PlayerReady() =>
        Player.RigManager != null && Player.Head != null && Player.HandsExist;
    public static void ListLevels()
    {
        AssetWarehouse warehouse = AssetWarehouse.Instance;
        if (warehouse == null)
            return;
        var levels = warehouse.GetCrates<LevelCrate>();
        MelonLogger.Msg($"[Recipes] {levels.Count} level crates");
        for (int i = 0; i < levels.Count && i < 25; i++)
            MelonLogger.Msg($"  [{i}] {levels[i].Title} | {levels[i].Barcode.ID}");
    }
    public static void LoadLevel(string barcode)
    {
        if (string.IsNullOrWhiteSpace(barcode) || !Barcode.IsValidString(barcode))
            return;
        if (SceneStreamer.Session != null && SceneStreamer.Session.Status == StreamStatus.LOADING)
            return;
        AssetWarehouse warehouse = AssetWarehouse.Instance;
        if (warehouse == null || !warehouse.TryGetCrate<LevelCrate>(new Barcode(barcode), out _))
        {
            MelonLogger.Warning($"[Recipes] no LevelCrate '{barcode}'");
            return;
        }
        try
        {
            SceneStreamer.Load(new LevelCrateReference(barcode), null);
        }
        catch (Exception e)
        {
            MelonLogger.Error($"[Recipes] level load failed: {e}");
        }
    }
}
```

Refs: none. Build: pass.

Runtime: `OnLevelLoaded` fires from `PlayerMarker.OnPlayerSpawned` after hands resolve; `OnLevelLoading` at loading-screen start; `OnLevelUnloaded` from `RigManager.OnDestroy`. `LevelInfo` = `title`, `barcode`, `levelReference`; game-side `StreamSession.Level` is a `LevelCrate`; `Status` is `NONE`/`LOADING`/`DONE`. `GetCrates<T>()` returns `Il2CppSystem.Collections.Generic.List<T>` — use `var`; it does not convert to `System.Collections.Generic.List<T>`. Guard repeated loads on `Status`. Failure: load never starts → spawnable barcode, not a level crate; throw before warehouse ready → gate on `OnWarehouseReady`.

## Recipe 7 — MonoDisc playback via barcode
```csharp
using System;
using BoneLib;
using Il2CppSLZ.Marrow.Warehouse;
using MelonLoader;
using UnityEngine;
namespace Recipes;
public static class Recipe07_MonoDisc
{
    public static void PlayByBarcode(string barcode)
    {
        if (string.IsNullOrWhiteSpace(barcode))
            return;
        if (AssetWarehouse.Instance == null ||
            !AssetWarehouse.Instance.TryGetDataCard<MonoDisc>(new Barcode(barcode), out MonoDisc disc) ||
            disc?.AudioClip == null)
        {
            MelonLogger.Warning($"[Recipes] no MonoDisc '{barcode}'");
            return;
        }
        System.Action<AudioClip> onLoaded = clip =>
        {
            if (clip == null)
                return;
            try
            {
                Vector3 pos = Player.Head != null ? Player.Head.position : Vector3.zero;
                Audio.PlayAtPoint(clip, pos, Audio.UI, volume: 0.8f, pitch: 1f);
                MelonLogger.Msg($"[Recipes] playing '{clip.name}' length={clip.length}");
            }
            catch (Exception e)
            {
                MelonLogger.Error($"[Recipes] playback failed: {e}");
            }
        };
        try
        {
            disc.AudioClip.LoadAsset(onLoaded);
        }
        catch (Exception e)
        {
            MelonLogger.Error($"[Recipes] LoadAsset threw: {e}");
        }
    }
}
```

Refs: none (`UnityEngine.AudioModule` is shared). Build: pass.

Runtime: `MonoDisc : DataCard`; use `TryGetDataCard<MonoDisc>`. `AudioClip` is `MarrowAssetT<AudioClip>` with `Asset`, `LoadAsset(Action<T>)`, `LoadAssetAsync()`; the callback is the only safe first use. Assign the lambda to `System.Action<AudioClip>` first so the implicit conversion to `Il2CppSystem.Action<AudioClip>` binds; a lambda cannot target the interop delegate directly. There is no guaranteed vanilla MonoDisc barcode — take one from an installed pallet. Failure: `TryGetDataCard` false → wrong barcode/pallet; silence → wrong mixer or use `Play2DOneShot(clip, Audio.UI)`.

## Recipe 8 — Embedded AssetBundle: embed, load, instantiate
```csharp
using BoneLib;
using MelonLoader;
using UnityEngine;
namespace Recipes;
public static class Recipe08_EmbeddedBundle
{
    public const string ResourceName = "recipes.samplebundle";
    private static AssetBundle _bundle;
    public static AssetBundle Load()
    {
        if (_bundle != null)
            return _bundle;
        AssetBundle bundle = HelperMethods.LoadEmbeddedAssetBundle(
            typeof(Recipe08_EmbeddedBundle).Assembly, ResourceName);
        if (bundle == null)
        {
            MelonLogger.Error($"[Recipes] embedded '{ResourceName}' not found");
            return null;
        }
        _bundle = bundle;
        return bundle;
    }
    public static GameObject LoadPrefab(string assetName)
    {
        AssetBundle bundle = Load();
        if (bundle == null)
            return null;
        GameObject prefab = bundle.LoadPersistentAsset<GameObject>(assetName);
        if (prefab == null)
            MelonLogger.Warning($"[Recipes] asset '{assetName}' not in bundle");
        return prefab;
    }
    public static void SpawnPrefab(string assetName, Vector3 position, Quaternion rotation)
    {
        GameObject prefab = LoadPrefab(assetName);
        if (prefab != null)
            UnityEngine.Object.Instantiate(prefab, position, rotation);
    }
}
```

csproj additions: `EmbeddedResource Include="Resources\samplebundle" LogicalName="recipes.samplebundle"`; `UnityEngine.AssetBundleModule.dll`. Build: pass with a placeholder resource.

Editor build (not compiled or executed here; run once in the content project):

```csharp
#if UNITY_EDITOR
using System.IO;
using UnityEditor;
using UnityEngine;
public static class BuildSampleBundle
{
    [MenuItem("Marrow/Build Sample Bundle")]
    public static void Build()
    {
        const string dir = "Assets/SampleBundle";
        Directory.CreateDirectory(dir);
        var go = new GameObject("SamplePrefab");
        go.AddComponent<BoxCollider>();
        PrefabUtility.SaveAsPrefabAsset(go, dir + "/SamplePrefab.prefab");
        Object.DestroyImmediate(go);
        BuildPipeline.BuildAssetBundles("Bundles",
            new[] { new AssetBundleBuild {
                assetBundleName = "recipes.samplebundle",
                assetNames = new[] { dir + "/SamplePrefab.prefab" } } },
            BuildAssetBundleOptions.ChunkBasedCompression,
            BuildTarget.StandaloneWindows64);
    }
}
#endif
```

Runtime: build with game Unity `2021.3.16f1`, Windows64; LZ4/uncompressed only (`LoadFromMemory` is not for LZMA). `LoadPersistentAsset<T>` sets `hideFlags = DontSave` and returns `default(T)` on a name miss. `LogicalName` is the resource key, not the file path. Never `Unload(true)` while instances exist. Bundle assets have no barcode and are not Marrow crates. Failure: null bundle → bad `LogicalName`; null asset → case-sensitive name mismatch; pink materials → shader stripped/not in bundle.

## Recipe 9 — MelonPreferences config with a BoneMenu toggle
```csharp
using BoneLib;
using BoneLib.BoneMenu;
using MelonLoader;
using UnityEngine;
namespace Recipes;
public static class Recipe09_Preferences
{
    private static MelonPreferences_Category _category;
    public static MelonPreferences_Entry<bool> Enabled;
    public static MelonPreferences_Entry<int> SpawnCount;
    public static MelonPreferences_Entry<float> SpawnScale;
    public static void EnsureCategory()
    {
        if (_category != null)
            return;
        _category = MelonPreferences.CreateCategory("MarrowRecipes", "Marrow Recipe Book");
        Enabled = _category.CreateEntry("Enabled", true, "Enable recipes");
        SpawnCount = _category.CreateEntry("SpawnCount", 1, "Spawn count");
        SpawnScale = _category.CreateEntry("SpawnScale", 1f, "Spawn scale");
    }
    public static void Build(Page root)
    {
        EnsureCategory();
        Page page = root.CreatePage("Config", Color.yellow);
        page.CreateBool("Enabled", Color.cyan, Enabled.Value, value =>
        {
            Enabled.Value = value;
            MelonPreferences.Save(); // UserData\MelonPreferences.cfg
        }).SetTooltip("Saves immediately on every change.");
        page.CreateInt("Spawn count", Color.white, SpawnCount.Value, 1, 0, 20, value =>
        {
            SpawnCount.Value = value;
            MelonPreferences.Save();
        });
        page.CreateFloat("Spawn scale", Color.white, SpawnScale.Value, 0.1f, 0.1f, 5f, value =>
        {
            SpawnScale.Value = value;
            MelonPreferences.Save();
        });
        page.CreateFunction("Reload from disk", Color.green, () =>
        {
            _category.LoadFromFile();
            MelonLogger.Msg($"[Recipes] reloaded count={SpawnCount.Value}");
        });
    }
    public static void ApplyToSpawn(Vector3 position)
    {
        EnsureCategory();
        if (!Enabled.Value)
            return;
        for (int i = 0; i < SpawnCount.Value; i++)
            Recipe02_SpawnCrate.Spawn(CommonBarcodes.Guns.M1911,
                position + new Vector3(i * 0.4f, 0f, 0f),
                Quaternion.Euler(0f, i * 30f, 0f));
    }
}
```

Refs: none. Build: pass.

Runtime: `CreateEntry<T>(identifier, default, display_name, description, is_hidden, dont_save_default, validator, oldIdentifier)`; entries are reference objects, so read `.Value` at use time. `Save()` is also called on quit; `LoadFromFile()` updates the same entry objects. Menu controls are value snapshots and do not auto-refresh on external edits. `EnsureCategory` is idempotent for the process. Failure: settings reset → local copy never saved or changed category id; file not written → killed before quit without `Save()`.

## Recipe 10 — Harmony transpiler: managed demo + why IL2CPP is different
```csharp
using System;
using System.Collections.Generic;
using System.Reflection.Emit;
using HarmonyLib;
using MelonLoader;
namespace Recipes;
public static class Recipe10_Transpiler
{
    public static bool Applied { get; private set; }
    public static int DemoAdd(int a, int b) => a + b;
    private static IEnumerable<CodeInstruction> AddOneAfterAdd(
        IEnumerable<CodeInstruction> instructions)
    {
        var output = new List<CodeInstruction>();
        foreach (CodeInstruction instruction in instructions)
        {
            output.Add(instruction);
            if (instruction.opcode == OpCodes.Add)
            {
                output.Add(new CodeInstruction(OpCodes.Ldc_I4_1));
                output.Add(new CodeInstruction(OpCodes.Add));
            }
        }
        return output;
    }
    public static void Apply()
    {
        if (Applied)
            return;
        try
        {
            var harmony = new HarmonyLib.Harmony("recipes.transpiler.demo");
            harmony.Patch(
                AccessTools.Method(typeof(Recipe10_Transpiler), nameof(DemoAdd)),
                transpiler: new HarmonyMethod(typeof(Recipe10_Transpiler), nameof(AddOneAfterAdd)));
            Applied = true;
            MelonLogger.Msg($"[Recipes] DemoAdd(2,3)={DemoAdd(2, 3)} (expected 6)");
        }
        catch (Exception e)
        {
            MelonLogger.Error($"[Recipes] transpiler demo failed: {e}");
        }
    }
}
```

Refs: none. Build: pass.

Runtime caveats, from the decompiled backend:
- `Il2CppDetourMethodPatcher.DetourTo` copies the **managed proxy method**, runs `HarmonyManipulator` over that copy, then detours the native entry to a generated trampoline. A transpiler rewrites proxy IL — marshalling + `IL2CPP.il2cpp_runtime_invoke` — not the original C++ logic. [local: MelonLoader/net6/Il2CppInterop.HarmonySupport.dll → Il2CppDetourMethodPatcher]
- `CopyOriginal` removes the virtual-dispatch lookup or method-info `ldsfld` and substitutes modified method info; `PrepareOriginal()` returns `null`. Prefix/postfix around the native invoke are reliable; "rewrite the game's arithmetic" is not.
- Field accessors are rejected explicitly: `Method ... is a field accessor, it can't be patched.`
- Native callers may have inlined small/hot methods, so the detour does not affect those call sites. Proxy IL changes on every interop regeneration, making instruction-pattern matches version-fragile.
- The `DemoAdd` patch proves transpilers work on managed methods; use it as a canary before touching a game method.

Failure: null `MethodInfo` → renamed overload; no change → pattern absent from proxy IL; crash → invalid stack.

## Recipe 11 — LabFusion module skeleton
```csharp
using System;
using LabFusion.SDK.Modules;
using MelonLoader;
namespace Recipes;
public sealed class Recipe11_FusionModule : Module
{
    public override string Name => "Marrow Recipe Module";
    public override string Author => "KB";
    public override Version Version => new Version(1, 0, 0);
    public override ConsoleColor Color => ConsoleColor.Cyan;
    protected override void OnModuleRegistered() =>
        LoggerInstance.Log("registered with LabFusion", ConsoleColor.Cyan);
    protected override void OnModuleUnregistered() =>
        LoggerInstance.Log("unregistered", ConsoleColor.Yellow);
    public static void Register()
    {
        try
        {
            ModuleManager.RegisterModule<Recipe11_FusionModule>();
            MelonLogger.Msg("[Recipes] LabFusion module registered");
        }
        catch (Exception e)
        {
            MelonLogger.Warning($"[Recipes] module not registered: {e.Message}");
        }
    }
}
```

Refs: `Mods\LabFusion.dll`. Build: pass.

Verified surface: `abstract class Module` (`abstract Name`; virtual `Author`/`Version`/`Color`; `ModuleLogger LoggerInstance`; protected virtual `OnModuleRegistered`/`OnModuleUnregistered`); `ModuleManager.RegisterModule<T>()` constructs via `Activator.CreateInstance`, logs, adds to `Modules`, then calls internal `Register()`. `FusionMod` is a `MelonMod`, version `1.14.3`.

Runtime: LabFusion must be installed; a direct reference fails earlier than the try/catch (`FileNotFoundException: LabFusion`). Add `[assembly: MelonAdditionalDependencies("LabFusion")]` if load order matters. Explicit `RegisterModule<T>()` is equivalent to Fusion's own `LoadModules(assembly)` scan; don't do both. Failure: `TypeLoadException` → wrong/missing Fusion; duplicate listing → both registration paths.

## Recipe 12 — Diagnostics: versions, mods, warehouse, exceptions
```csharp
using System;
using BoneLib;
using Il2CppSLZ.Marrow.Warehouse;
using MelonLoader;
using MelonLoader.InternalUtils;
using UnityEngine;
namespace Recipes;
public static class Recipe12_Diagnostics
{
    public static void LogEnvironment()
    {
        MelonLogger.Msg($"[Recipes] loader={typeof(MelonBase).Assembly.GetName().Version} " +
                        $"mod={typeof(ModMain).Assembly.GetName().Version} " +
                        $"game={UnityInformationHandler.GameVersion} " +
                        $"unity={Application.unityVersion} app={Application.version}");
    }
    public static void ListMelons()
    {
        MelonLogger.Msg($"[Recipes] {MelonBase.RegisteredMelons.Count} melons");
        foreach (MelonBase melon in MelonBase.RegisteredMelons)
            MelonLogger.Msg($"  {melon.Info.Name} {melon.Info.Version} by {melon.Info.Author} " +
                            $"[{System.IO.Path.GetFileName(melon.MelonAssembly.Location)}]");
    }
    public static void LogWarehouse()
    {
        try
        {
            AssetWarehouse warehouse = AssetWarehouse.Instance;
            if (warehouse == null)
            {
                MelonLogger.Warning("[Recipes] warehouse not ready");
                return;
            }
            MelonLogger.Msg($"[Recipes] crates={warehouse.CrateCount()} " +
                            $"pallets={warehouse.PalletCount()}");
        }
        catch (Exception e)
        {
            Report("LogWarehouse", e);
        }
    }
    public static void Report(string context, Exception exception)
    {
        if (exception == null)
            return;
        MelonLogger.Error($"[Recipes] {context}: {exception.GetType().Name}: {exception.Message}");
        MelonLogger.Error(exception.StackTrace ?? "<no stack trace>");
    }
}
```

Refs: none. Build: pass.

Runtime: `MelonBase.RegisteredMelons` is `ReadOnlyCollection<MelonBase>`; `FindMelon(name, author)` returns null when absent; `MelonBase.Location` is obsolete — use `melon.MelonAssembly.Location`. `AssetWarehouse.Instance` is null before Marrow boots; `CrateCount()`/`PalletCount()` are methods. `BoneLib.BuildInfo.Version` reports `3.1.4` despite ~3.2.1 behavior — logs only. Failure: early call throws → not ready; missing melons → failed `MelonInfo` preprocessing.

## Gotchas

- **SDK vs game types.** `SLZ.Marrow.Gun` (editor SDK) and `Il2CppSLZ.Marrow.Gun` (shipped) are unrelated. Patch/call only the latter. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64]
- **Scale trap / structs.** `SpawnCrate` defaults `scale` to zero; pass `Vector3.one`. `Spawnable` is a struct (configure before use); `MagazineState`/`MagazineData` are classes (live/shared).
- **`System` vs `Il2CppSystem`.** Interop uses `Il2CppSystem.Action<T>`, `Nullable<T>`, `List<T>`; avoid `using Il2CppSystem;` beside `using System;` or qualify.
- **Harmony auto-apply.** All `[HarmonyPatch]` classes apply during `MelonEvents.MelonHarmonyInit`, before `OnInitializeMelon`. BoneLib patches the same gun/damage methods; ordering needs explicit priority.
- **Readiness.** `AssetWarehouse.Instance`, `Player.RigManager`, `Head`, `HandsExist` are invalid in `OnInitializeMelon`; gate on `OnWarehouseReady`/`OnLevelLoaded`.
- **Config + deploy.** `.Value` persists on quit; call `Save()` for immediate writes. Never put loader/0Harmony/Il2Cpp assemblies in `UserLibs`. This project has no deploy target; nothing was copied to `Mods`.

## Verification notes

- Read the project brief, `06-code-modding-runtime.md`, and `_research\mod_template`; reused its net6.0 settings and reference set.
- `ilspycmd` 11.2.0 decompiles into `_research\recipes\decomp`: `Il2CppSLZ.Marrow.{Gun, Player_Health, Health, MagazineState, AmmoSocket, AssetSpawner}`; `Il2CppSLZ.Marrow.Data.{Spawnable, SpawnPolicyData}`; `Il2CppSLZ.Marrow.Warehouse.{MonoDisc, MarrowAssetT<T>, LevelCrate, LevelCrateReference, AssetWarehouse, Barcode, SpawnableCrate}`; `Il2CppSLZ.Marrow.SceneStreaming.{SceneStreamer, StreamSession, StreamStatus}`; BoneLib `{HelperMethods, Hooking, Player, Audio, SafeActions, Extensions, CommonBarcodes, LevelInfo, Menu, Page, elements}`; LabFusion `{Module, ModuleManager, ModuleLogger, FusionMod}`; loader `{MelonBase, MelonInfoAttribute, MelonPreferences}`; interop `Il2CppDetourMethodPatcher`.
- Confirmed signatures: `Gun.OnFire()` public virtual, `Gun._magState`, `ammoSocket.HasMagazine`, `fireMode`/`FireMode` values, `Player_Health.TAKEDAMAGE(float)` public override, `Health.curr_Health`/`max_Health`, `HelperMethods.SpawnCrate(...)`, `AssetSpawner.Spawn/SpawnAsync/Register/Despawn`, `MonoDisc.AudioClip` (`MarrowAssetT<AudioClip>`), `SceneStreamer.Load(LevelCrateReference, LevelCrateReference)`, `Hooking.OnLevel*`/`OnPlayerDamage*`, `Page.Create*`, `Menu.DisplayDialog`.
- Confirmed BoneLib wiring: `Hooking.InitHooks` patches `PlayerMarker.OnPlayerSpawned`, `Player_Health.TAKEDAMAGE`/`ApplyKillDamage`/`Death`/`LifeSavingDamgeDealt`, and `Gun.OnFire`; `OnLevelLoaded` requires successful `Player.FindObjectReferences()`; `HelperMethods.SpawnCrate` always `Register`s and wraps `scale` in a nullable (zero default).
- Build: `dotnet build -c Release -v minimal` in `_research\recipes` with .NET SDK 10.0.401 against the installed assemblies → `Build succeeded. 0 Warning(s) 0 Error(s)`; `MarrowRecipes.dll` 36,864 bytes, SHA-256 `8d093e656532c64f9641e5d07e35a64be4fb365c31645e57b4a98c00db930305`. No deploy target ran; `N:\<BONELAB_INSTALL>\Mods` was not modified.
- Assembly versions/timestamps via PowerShell `[Reflection.AssemblyName]::GetAssemblyName` (table above).
- `Il2CppDetourMethodPatcher` caveats quoted from `DetourTo`, `CopyOriginal`, and the field-accessor exception; `Il2CppUniTask.dll` was required to compile `SpawnAsync`.
- The code blocks as printed here were extracted into `_research\recipes\doccheck` and built separately (`DocCheck.csproj`): `Build succeeded. 0 Warning(s) 0 Error(s)`. The Unity Editor bundle script is excluded by `#if UNITY_EDITOR`.
- Not verified: no game launch, no in-game execution, no AssetBundle build (Unity not run), no LabFusion session.

## Open questions

- Whether a `TAKEDAMAGE` prefix returning `false` also suppresses BoneLib's `OnPlayerDamageReceived` postfix in every HarmonyX ordering; not observed in-game.
- Whether `AssetSpawner.Spawn(..., ignorePolicy: true)` still enforces pool-capacity limits; not exercised.

