---
title: Runtime code modding (MelonLoader / Il2CppInterop / BoneLib / Harmony)
applies_to: BONELAB 1.744.58126 (Unity 2021.3.16f1, MelonLoader 0.7.2, Il2CppInterop 1.5.1) / BoneLib 3.x / Marrow SDK 1.2.x (content side)
confidence: high
last_verified: 2026-12-10
---

# Runtime code modding

Scope: managed C# mods loaded by MelonLoader into the shipped IL2CPP game. This is a different world from Marrow SDK/Backlot authoring: here the game's native code is the truth, and the SDK's `SLZ.Marrow.dll` is **not** the assembly you compile against.

## TL;DR

- BONELAB is an **IL2CPP, x64, net6** game. Mods are managed DLLs in `Mods\`, target `net6.0`, and must carry the assembly-level `[MelonInfo]` and `[MelonGame]` attributes. [local: MelonLoader/Latest.log; local: MelonLoader/net6/MelonLoader.dll]
- Compile against generated proxies in `MelonLoader\Il2CppAssemblies\` (`Il2CppSLZ.Marrow.dll`, `Assembly-CSharp.dll`, `UnityEngine*.dll`, `Il2Cppmscorlib.dll`). Never compile against the Marrow SDK's editor `SLZ.Marrow.dll`: different namespace, hollow methods. [local: N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies]
- `UserLibs\` is the shared dependency folder: loaded before mods, added to the resolver search path and to the native DLL search path. Do not put MelonLoader/0Harmony/Il2Cpp assemblies there. [local: MelonLoader/net6/MelonLoader.dll → MelonLoader.Melons.MelonFolderHandler]
- BoneLib is the de-facto API layer: `BoneLib.Player`, `BoneLib.Hooking`, `BoneLib.BoneMenu`, `BoneLib.HelperMethods`, `BoneLib.Audio`, notifications, safe action invocation. Installed build reports 3.1.4 but contains 3.2.1-era APIs; latest release is 3.2.2. [local: Mods/BoneLib.dll; web: https://github.com/yowchap/BoneLib/releases]
- BoneMenu pages must be created after BoneLib initializes, normally in `OnInitializeMelon`: `Page.Root.CreatePage("My Mod", Color.cyan)`. BoneLib loads first because of `[assembly: MelonPriority(-1000000)]`. [local: Mods/BoneLib.dll]
- `Player.RigManager`, `Player.Head`, hands, etc. are **null until a level/player spawns**. Use `Hooking.OnLevelLoaded` (or `OnWarehouseReady` for the warehouse). [local: Mods/BoneLib.dll → BoneLib.Hooking]
- HarmonyX 2.10.2 is bundled by MelonLoader. Patching Il2Cpp methods works because `Il2CppInterop.HarmonySupport` installs a native-detour `MethodPatcher`; `[HarmonyPatch]` classes are auto-applied before `OnInitializeMelon`. [local: MelonLoader/net6/0Harmony.dll; local: MelonLoader/net6/Il2CppInterop.HarmonySupport.dll]
- Runtime content access: `AssetWarehouse.Instance.TryGetCrate<T>(barcode, out var crate)`, then `HelperMethods.SpawnCrate(...)` or `AssetSpawner.Spawn(new Spawnable {...}, ...)`. [game: Il2CppSLZ.Marrow.dll → AssetWarehouse; local: Mods/BoneLib.dll]
- Logs: `MelonLoader\Latest.log` (current) + `MelonLoader\Logs\<yy-m-d>_<h-m-s>.log`. Config: `UserData\MelonPreferences.cfg`. [local: N:\<BONELAB_INSTALL>\MelonLoader\Logs]
- Build with `dotnet build`; a complete compile-verified template is in this file. Third-party dependencies go to `UserLibs\`, your mod to `Mods\`.

## 1. Loader architecture (MelonLoader 0.7.2)

Observed install: `MelonLoader v0.7.2 Open-Beta`, runtime type `net6`, game `1.744.58126`, Unity `2021.3.16f1`. [local: MelonLoader/Latest.log]

### Directory map

| Path | Purpose | Loaded when |
|---|---|---|
| `Mods\` | `MelonMod` assemblies (`BoneLib.dll`, `LabFusion.dll`, ...) | after Plugins/UserLibs, at game start |
| `Plugins\` | `MelonPlugin` assemblies (framework-level) | before Mods |
| `UserLibs\` | third-party managed DLLs and native DLLs shared by mods | first (log: `Loading UserLibs...`) |
| `UserData\` | `MelonPreferences.cfg`, per-category files, `Loader.cfg` | preferences load early |
| `MelonLoader\Il2CppAssemblies\` | generated interop proxies (167 in this install) | generated on first launch |
| `MelonLoader\net6\` | loader itself, `0Harmony.dll`, `Il2CppInterop.*.dll` | loader runtime |
| `MelonLoader\Logs\` + `Latest.log` | loader + mod logs | always |

### Discovery and load pipeline (verified in decompiled loader)

1. `Core.Setup()` registers `MelonLoader\Il2CppAssemblies` as an assembly search directory, loads preferences, then `MelonFolderHandler.ScanForFolders()` and `LoadMelons(UserLibs)`, `LoadMelons(Plugins)`.
2. `ScanForFolders()` adds `Mods`, `Plugins`, `UserLibs` and any subfolders. Subfolders require a `manifest.json` by default (`Loader.cfg`: `disable_subfolder_manifest`, `disable_subfolder_load`).
3. `MelonPreprocessor.PreprocessFolder` reads every top-level `*.dll` with Cecil. For melon scans it **skips any DLL without a `MelonInfoAttribute`**. Duplicate assembly names are de-duplicated by highest assembly version. [local: MelonLoader/net6/MelonLoader.dll → MelonPreprocessor]
4. `MelonAssembly.LoadMelonAssembly(path)` uses `AssemblyLoadContext.Default.LoadFromAssemblyPath`, then `LoadMelons()` instantiates `MelonInfoAttribute.SystemType` (must derive from `MelonBase`). Missing/broken ctor produces `RottenMelon` and an error line `Failed to load Melon '<type>': <message>`.
5. `MelonBase.Register()` creates `LoggerInstance`/`HarmonyInstance`, runs `RegisterCallbacks()`, `OnEarlyInitializeMelon()`, then subscribes `OnInitializeMelon` to `MelonEvents.OnApplicationStart` and `OnLateInitializeMelon` to `OnApplicationLateStart`. `MelonEvents.MelonHarmonyInit` (auto-patch) runs before those events. Sorting is `TopologicalSort` by declared dependencies then ascending `Priority`; BoneLib uses `MelonPriority(-1000000)` so it registers/initializes first.

### Required assembly attributes (assembly-level only)

`MelonInfoAttribute` is `[AttributeUsage(AttributeTargets.Assembly)]` and requires the mod type: `(Type type, string name, string version, string author, string downloadLink = null)`. `MelonGameAttribute(string developer = null, string name = null)` is also assembly-level; values must match `app.info` (`Stress Level Zero` / `BONELAB`). [local: MelonLoader/net6/MelonLoader.dll]

```csharp
using MelonLoader;

[assembly: MelonInfo(typeof(MyFirstMod.ModMain), "My First Mod", "1.0.0", "YourName")]
[assembly: MelonGame("Stress Level Zero", "BONELAB")]
// optional:
// [assembly: MelonPriority(0)]                       // lower runs earlier
// [assembly: MelonAdditionalDependencies("BoneLib")] // topological sort hint
// [assembly: MelonGameVersion("1.744.58126")]        // hard version gate, blocks hotfixes too
```

`MelonInfo` version should be semver or MelonLoader logs a warning. `MelonGame(null, null)` is universal; omitting the game name matches any game from that developer.

### `MelonMod` lifecycle (virtual methods)

| Callback | Timing / use |
|---|---|
| `OnEarlyInitializeMelon` | registered, before support module; no game/Unity refs |
| `OnInitializeMelon` | after game init; safe for Unity/game types and BoneMenu |
| `OnLateInitializeMelon` | after first Unity `Start` messages |
| `OnUpdate` / `OnFixedUpdate` / `OnLateUpdate` / `OnGUI` | per-frame / physics / post-frame / IMGUI |
| `OnSceneWasLoaded/Initialized/Unloaded` | Unity scene events (not reliable for BONELAB level flow; BoneLib hooks `PlayerMarker`) |
| `OnApplicationQuit`, `OnDeinitializeMelon`, `OnPreferencesLoaded/Saved` | shutdown and config events |

`MelonMod` exposes `LoggerInstance` (`MelonLogger.Instance`) and `HarmonyInstance` (`HarmonyLib.Harmony`); `MelonLogger.Msg/Warning/Error` exist statically and per-instance. [local: MelonLoader/net6/MelonLoader.dll]

### Preferences

```csharp
var category = MelonPreferences.CreateCategory("My Mod");            // or CreateCategory(id, displayName)
var enabled  = category.CreateEntry("Enabled", true);               // MelonPreferences_Entry<bool>
enabled.Value = false;                                              // saved by MelonPreferences.Save()
```

Defaults: Toml file `UserData\MelonPreferences.cfg`; `Save()` is called on application quit; custom paths via `category.SetFilePath(path)` + `SaveToFile()`. [local: UserData/MelonPreferences.cfg; web: https://melonwiki.xyz/#/modders/preferences]

## 2. Il2CppInterop: what you compile against

IL2CPP compiles game C# to C++; MelonLoader runs Il2CppInterop's generator on first launch to emit C# proxy assemblies into `MelonLoader\Il2CppAssemblies\`. Those proxies wrap a native pointer (`Il2CppObjectBase`) and implement each method with `il2cpp_runtime_invoke`. Types are named `Il2Cpp<Original>`: `Il2CppSLZ.Marrow.RigManager`, `Il2CppSLZ.VRMK.Avatar`, `Il2CppSLZ.Bonelab.UIRig`.

| Reference | Location | Why |
|---|---|---|
| `MelonLoader.dll` | `MelonLoader\net6` | `MelonMod`, attributes, logger, preferences |
| `0Harmony.dll` | `MelonLoader\net6` | HarmonyX 2.10.2 patch API |
| `Il2Cppmscorlib.dll` | `Il2CppAssemblies` | replacement core library (`Il2CppSystem.*`) |
| `Il2CppInterop.Runtime.dll` / `Il2CppInterop.Common.dll` | `MelonLoader\net6` | pointer/`Il2CppObjectBase` runtime, injection |
| `Il2CppSystem.dll` | `Il2CppAssemblies` | `Il2CppSystem.Action`, collections, `Nullable<T>` |
| `Il2CppSLZ.Marrow.dll` | `Il2CppAssemblies` | gameplay + warehouse (`RigManager`, `Gun`, `AssetWarehouse`) |
| `Assembly-CSharp.dll` | `Il2CppAssemblies` | BONELAB-specific (`UIRig`, `TutorialRig`, `GameControl_*`) |
| `UnityEngine.dll` + modules (`CoreModule`, `AudioModule`, ...) | `Il2CppAssemblies` | Unity API |
| `BoneLib.dll` | `Mods` | optional API layer |

Notes:
- `Il2CppSLZ.Marrow.dll` (runtime game) and `SLZ.Marrow.dll` (SDK/editor) are different assemblies with different namespaces. SDK hollow methods only log `Hollowed Method: ...` and `throw new NotImplementedException()` in the editor; the game's native methods are real. A code mod that references the SDK assembly will not patch or call the shipped game code. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:64]
- Private IL2CPP members are often surfaced as public fields/properties by the generator (e.g. `RigManager._avatar`). Treat those as read-only/unsupported; the native metadata may still declare them private.
- `Il2CppSystem.Action` is not `System.Action`. Convert explicitly: `Il2CppSystem.Action.op_Implicit((System.Action)(() => ...))`; arrays: `Il2CppStructArray<byte>.op_Implicit(array)` / `Il2CppReferenceArray<T>.op_Implicit(array)`. Examples appear throughout BoneLib. [local: Mods/BoneLib.dll → BoneLib.Hooking, HelperMethods]
- IL2CPP object casts use `.Cast<T>()` on the interop object, e.g. `RigManager.ControllerRig.Cast<OpenControllerRig>()`.

### Assembly split (verified by class listing)

| Assembly | Representative types |
|---|---|
| `Il2CppSLZ.Marrow.dll` | `RigManager`, `Hand`, `Grip`, `Gun`, `Health`, `Player_Health`, `AIBrain`, `Avatar` (`SLZ.VRMK`), `AssetWarehouse`, `SpawnableCrate`, `MonoDisc`, `MarrowGame`, `AssetSpawner`, `Audio3dManager` |
| `Assembly-CSharp.dll` | `Il2CppSLZ.Bonelab.UIRig`, `TutorialRig`, `GameControl_Hub`, `GameControl_MenuVoidG114`, `PlayerAvatarDecorator`, `PlayerHealthDecorator` |

### `UserLibs` semantics (from loader code)

`ScanForFolders()` adds every UserLibs directory to `MelonAssemblyResolver` and `MelonUtils.AddNativeDLLDirectory`; `LoadMelons(ScanType.UserLibs)` preprocesses them with `isMelon: false` (so they need no `MelonInfo`) and loads every assembly found. Result: dependencies are resolved by simple name at mod load time, and native DLLs in UserLibs are findable. Use it for libraries such as `Newtonsoft.Json`, `UniTask`, or your own shared helper DLL. Never place `MelonLoader.dll`, `0Harmony.dll`, or `Il2Cpp*.dll` there: they are already provided by the loader. [local: MelonLoader/net6/MelonLoader.dll → MelonFolderHandler/AssemblyManager]

## 3. BoneLib surface (installed build)

Version facts: `Mods\BoneLib.dll` (mtime 2026-01-22) reports `BuildInfo.Version = "3.1.4"` and `AssemblyVersion 3.1.4.0`, target `.NET 6.0`. But decompilation shows `Element.SetTooltip` (3.2.0 changelog) and `Hooking.OnPlayerDeath/OnPlayerDamageReceived/...` (3.2.1 changelog), and `Audio.PlayAtPoint` still passes `0f` minimum distance (the 3.2.2 fix). Treat the installed binary as **functionally 3.2.1** despite the 3.1.4 string. Latest release: **3.2.2** (13 Aug 2026), which only fixes Quest BoneMenu pagination and `Audio.PlayAtPoint` min distance. [local: Mods/BoneLib.dll; web: https://github.com/yowchap/BoneLib/releases]

Public mod-facing classes (decompiled): `BoneLib.Player`, `Hooking`, `HelperMethods`, `Audio`, `SafeActions`, `Extensions`, `CommonBarcodes`, `ModPref<T>`, `LevelInfo`, `HandNotificationData`, `HeadNotificationData`, `BuildInfo`, `BoneLib.BoneMenu.*`, `BoneLib.Notifications.*`.

`BoneLib.ModConsole`, `BoneLib.Preferences`, `BoneLib.Main`, `BoneLib.BoneMenu.DefaultMenu`, `BoneLib.BoneMenu.MenuBootstrap` are **internal**. Use `MelonLogger` and `MelonPreferences` in your own mod.

### `BoneLib.Player` (static)

| Member | Type | Notes |
|---|---|---|
| `Avatar` | `Il2CppSLZ.VRMK.Avatar` | `RigManager.avatar` |
| `RigManager` | `Il2CppSLZ.Marrow.RigManager` | set on player spawn |
| `PhysicsRig`, `ControllerRig`, `RemapRig`, `UIRig` | `PhysicsRig`, `OpenControllerRig`, `RemapRig`, `UIRig` | null before spawn |
| `LeftHand`, `RightHand` | `Il2CppSLZ.Marrow.Hand` | |
| `LeftController`, `RightController` | `Il2CppSLZ.Marrow.BaseController` | |
| `Head`, `Chest` | `UnityEngine.Transform` | |
| `HandsExist`, `ControllersExist` | `bool` | null-safe checks |
| `GetPhysicsRig()` | `PhysicsRig` | finds if missing |
| `GetComponentInHand<T>(Hand)` | `T : Component` | parent then children |
| `GetObjectInHand(Hand)` | `GameObject` | `hand.m_CurrentAttachedGO` |
| `RotatePlayer(float degrees)` | `void` | `RemapRig.SetTwist` |

`Player.FindObjectReferences()` / `FindUIRigReferences()` are internal; they are called from BoneLib's hooks, not by mods.

### `BoneLib.Hooking` (static events + `CreateHook`)

Events (all `Action`/`Action<T>`, invoked through `SafeActions` so one bad subscriber does not kill the others):

| Event | Arg | Fires |
|---|---|---|
| `OnMarrowGameStarted` | — | `MarrowGame.RegisterOnReadyAction` |
| `OnWarehouseReady` | — | `AssetWarehouse.OnReady` |
| `OnLevelLoading` | `LevelInfo` | start of loading screen |
| `OnLevelLoaded` | `LevelInfo` | player spawned and hands resolved |
| `OnLevelUnloaded` | — | `RigManager.OnDestroy` |
| `OnUIRigCreated` | — | `UIRig.Awake` |
| `OnSwitchAvatarPrefix` / `OnSwitchAvatarPostfix` | `Avatar` | `RigManager.SwitchAvatar` |
| `OnPlayerDamageReceived` | `RigManager, float` | `Player_Health.TAKEDAMAGE` |
| `OnPlayerDeathImminent` | `RigManager` | `ApplyKillDamage` |
| `OnPlayerDeath` | `RigManager` | `Death` |
| `OnPlayerResurrected` | `RigManager` | `LifeSavingDamgeDealt` |
| `OnGrabObject` / `OnReleaseObject` | `GameObject, Hand` / `Hand` | `Hand.AttachObject` / `DetachObject` |
| `OnGripAttached` / `OnGripDetached` | `Grip, Hand` | `HandReciever.OnAttachedToHand/OnDetachedFromHand` |
| `OnPreFireGun` / `OnPostFireGun` | `Gun` | `Gun.OnFire` prefix/postfix |
| `OnNPCBrainDie`, `OnNPCBrainResurrected` | `AIBrain` | |
| `OnNPCKillStart`, `OnNPCKillEnd` | `BehaviourBaseNav` | |

`LevelInfo` is a public struct: `string title`, `string barcode`, `LevelCrateReference levelReference`.

`Hooking.CreateHook(MethodInfo original, MethodInfo hook, bool isPrefix = false)` applies a Harmony patch through the calling assembly's `MelonMod.HarmonyInstance`, or BoneLib's base Harmony; if called before BoneLib initializes it queues the patch. It uses `Assembly.GetCallingAssembly()` to select the Harmony instance, so call it from your mod assembly, not a shared helper assembly. [local: Mods/BoneLib.dll → BoneLib.Hooking.CreateHook]

### `BoneLib.BoneMenu`

`Menu` (public static): `Initialize()`, `Page CurrentPage`, `OpenPage(Page)`, `PreviousPage()`, `NextPage()`, `OpenParentPage()`, `DestroyPage(Page)`, `DisplayDialog(string title, string message, Texture2D icon = null, Action confirmAction = null, Action denyAction = null)`, `DisplayDialog(DialogData)`, `ActiveDialog`, events `OnPageCreated/OnPageOpened/OnPageUpdated/OnPageRemoved`. Root is `new Page("BoneMenu", 10)`.

`Page` (public): `static Page Root`; `Parent`, `Name`, `Color`, `Logo`, `Background`, `BackgroundOpacity`, `ElementSpacing`, indexer `this[string name]`; `Add(Element)`, `Remove(Element)`, `RemoveAll()`, `RemovePage`, `RemovePages`, `RemovePageLinks`, `GetChildPage(string)`, `TryGetChildPage(string, out Page)`, `NextPage()`, `PreviousPage()`, `CreatePage(string name, Color color, int maxElements = 0, bool createLink = true)`, and factory methods below. `CreatePage` returns the existing child if the name already exists (idempotent).

| Factory | Callback |
|---|---|
| `CreateFunction(string, Color, Action)` | parameterless button |
| `CreateInt(string, Color, int start, int increment, int min, int max, Action<int>)` | |
| `CreateFloat(string, Color, float start, float increment, float min, float max, Action<float>)` | |
| `CreateBool(string, Color, bool start, Action<bool>)` | toggles on select |
| `CreateEnum(string, Color, Enum value, Action<Enum>)` | cycles values |
| `CreateString(string, Color, string start, Action<string>)` | opens VR keyboard |
| `CreatePageLink(Page)` | navigation button |

Element objects (public sealed): `FunctionElement(name,color,Action)`, `IntElement(...)`, `FloatElement(...)`, `BoolElement(...)`, `EnumElement(...)`, `StringElement(...)`, `PageLinkElement(...)`. Common members: `ElementName`, `ElementColor`, `ElementTooltip`, `SetTooltip(string)`, `Properties` (`ElementProperties.Default|NoBorder|Passwor`), `OnElementSelected/Hover/Pressed/...` virtuals. Int/Float expose `Value`, `MinValue`, `MaxValue`, `IncrementValue`, `Increment()/Decrement()`; Bool exposes `Value`; Enum `Value`, `GetNext()`; String `Value`.

Official usage patterns (BoneLib wiki, verified against DLL): [web: BoneLib wiki BoneMenu.md]

```csharp
Page page = Page.Root.CreatePage("My Page", Color.white);
page.CreateFunction("My Function", Color.white, () => { /* ... */ });
page.CreateInt("X", Color.red, 0, 5, 0, 255, value => { /* ... */ });
page.CreateBool("Enabled", Color.white, false, value => { /* ... */ });
Menu.DisplayDialog("WARNING", "Delete data?", null, DeleteData, null);
```

Rich TextMeshPro tags work in page/element names.

### Other public helpers

| API | Signature highlights |
|---|---|
| `HelperMethods.SpawnCrate` | `(string barcode, Vector3 position, Quaternion rotation = default, Vector3 scale = default, bool ignorePolicy = false, Action<GameObject> spawnAction = null, Action<GameObject> despawnAction = null)`; also `SpawnableCrateReference` overload |
| `HelperMethods.IsLoading()` | `SceneStreamer.Session.Status == 1` |
| `HelperMethods.LoadEmbeddedAssetBundle(Assembly, string)` | loads embedded resource into `AssetBundle` |
| `HelperMethods.LoadPersistentAsset<T>(this AssetBundle, string)` | `DontDestroyOnLoad` for bundle assets |
| `HelperMethods.GetResourceBytes`, `CheckIfAssemblyLoaded`, `IsAndroid`, `GetCleanObjectName` | utilities |
| `Audio` | mixer groups `UI`, `Gunshot`, `Footsteps`, `Impact`, `NPCVocals`, `InHead`, `Ambience`, `DiegeticMusic`, `NonDiegeticMusic`, `Shell`, `BulletImpact`, `HardInteraction`, `SoftInteraction`; `SetMasterVolume/SetMusicVolume/SetSFXVolume(int)`, `SetMuffle(float)`, `Play2DOneShot(AudioClip, AudioMixerGroup, float volume=1, float pitch=1)`, `PlayAtPoint(AudioClip, Vector3, AudioMixerGroup, ...)`, `SpawnAudioPlayer` |
| `Notifier.Send(Notification)` | fields: `NotificationText Title`, `Message`, `bool ShowTitleOnPopup`, `float PopupLength = 2f`, `NotificationType Type`, `Texture2D CustomIcon`; `NotificationText(string text, Color color, bool richText = false)` |
| `SafeActions.InvokeActionSafe(action, ...)` | invokes each subscriber in try/catch, logs with the subscriber's mod logger; used by all BoneLib events |
| `Extensions` | `SetRpm(this Gun, float)`, `DealDamage(this AIBrain, float)`, `InvokeActionSafe(...)`, `GetRandom<T>(this List<T>)` |
| `ModPref<T>` | wraps `MelonPreferences_Entry<T>`, implicit conversion to `T`, `.entry` |
| `CommonBarcodes` | nested `Avatars`, `Maps`, `NPCs`, `Guns`, `Melee`, `Misc`; each has `const string` members + `List<string> All`. Example: `CommonBarcodes.Guns.M1911`, `CommonBarcodes.NPCs.Nullbody` |

Not present in BoneLib 3.x: `BoneLib.ModuleMessage` (that is `LabFusion.Network.ModuleMessage`, a custom native message for Fusion modules) and any `BoneLib.MonoDisc` wrapper (`MonoDisc` is a Marrow `DataCard` in `Il2CppSLZ.Marrow.Warehouse`). Older tutorials that mention them target BoneLib ≤2.x or Fusion, not this DLL. [local: Mods/BoneLib.dll class list; local: Mods/LabFusion.dll]

## 4. Harmony patching

MelonLoader bundles `0Harmony 2.10.2.0` (HarmonyX). Every `MelonMod` gets `HarmonyInstance`. By default all types with Harmony annotations in your assembly are applied automatically during `MelonEvents.MelonHarmonyInit`, before `OnInitializeMelon`; annotate the assembly with `[assembly: HarmonyDontPatchAll]` to opt out. [local: MelonLoader/net6/MelonLoader.dll → MelonBase.HarmonyInit]

Il2Cpp targets: `Il2CppInterop.HarmonySupport` subscribes to Harmony's `PatchManager.ResolvePatcher` and supplies `Il2CppDetourMethodPatcher`, which detours the **native method pointer**. This is why patching an interop proxy method intercepts calls made inside the game, not just calls from managed mods. It applies to native IL2CPP types; injected managed types are skipped by that resolver and use Harmony's normal managed patching, and methods without a resolvable `MethodInfo`/native body (some generics/inlined code) cannot be detoured. [local: MelonLoader/net6/Il2CppInterop.HarmonySupport.dll]

### Patch method shapes

| Kind | Attribute | Signature | Control |
|---|---|---|---|
| Prefix | `[HarmonyPrefix]` | `static bool Prefix(T __instance, ...)` | return `false` skips the original method |
| Postfix | `[HarmonyPostfix]` | `static void Postfix(T __instance, ...)` | runs after original |
| Transpiler | `[HarmonyTranspiler]` | `static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)` | rewrite IL |
| Finalizer | `[HarmonyFinalizer]` | `static Exception Finalizer(Exception __exception, ...)` | exception handling |
| Reverse patch | `[HarmonyReversePatch]` | — | call private/original logic |

Injected names: `__instance`, `__result` (by ref for value types), `__state` (prefix→postfix via `[HarmonyPrefix] out ... __state`), any argument by name, `___fieldName` for private fields. Patch classes are normally `static`; patch methods may be private or public, must be static.

Manual patching (compile-verified):

```csharp
using HarmonyLib;
// HarmonyLib.Harmony must be fully qualified: a legacy `Harmony` namespace also exists.
var harmony = new HarmonyLib.Harmony("mymod.patches");
harmony.Patch(
    AccessTools.Method(typeof(Il2CppSLZ.Marrow.Gun), "OnFire"),
    postfix: new HarmonyMethod(typeof(MyPatches), nameof(MyPatches.OnFirePostfix)));

internal static class MyPatches
{
    public static void OnFirePostfix(Il2CppSLZ.Marrow.Gun __instance) { /* ... */ }
}
```

Prefix and transpiler shapes compile against this install:

```csharp
[HarmonyPatch(typeof(Il2CppSLZ.Marrow.RigManager), nameof(Il2CppSLZ.Marrow.RigManager.SwitchAvatar))]
internal static class AvatarSwitchPatch
{
    [HarmonyPrefix]
    private static bool Prefix(Il2CppSLZ.Marrow.RigManager __instance, Il2CppSLZ.VRMK.Avatar newAvatar)
        => true; // false cancels the avatar switch
}
```

A transpiler is `static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)` with `[HarmonyTranspiler]` (verified compile; a no-op returns `instructions`).

### Hollow Marrow methods vs runtime methods

The SDK's editor assembly (`SLZ.Marrow`) contains hollow stubs, e.g. `CrateSpawner.SpawnSpawnable` logs `Hollowed Method:` then throws `NotImplementedException`. Those stubs exist only in the Unity editor package; at runtime the game's `Il2CppSLZ.Marrow` methods are implemented natively. Consequences:
- Do not Harmony-patch `SLZ.Marrow.*` (editor) targets from a runtime mod; the type identity is different and the assembly is not loaded by the game.
- Patching `Il2CppSLZ.Marrow.*` targets is the supported route, and it affects the native game method through the detour patcher.
- Calling a game method that is hollow in the SDK at editor time is fine at runtime; calling game logic from editor scripts is not.

### Risks

- Patching per-frame hot paths (`Update`, physics, `Gun.OnFire`) adds native detour overhead and can break frame pacing; keep patches narrow and branch cheaply.
- A throwing patch propagates into native code; HarmonySupport logs the exception but the game may still crash. Wrap risky work in try/catch.
- Method signatures change across game patches; a stale patch fails to resolve (`AccessTools.Method` returns null) or binds to the wrong overload. Prefer `nameof` for single overloads, and validate `MethodInfo` for overloaded methods.
- Do not patch UI/warehouse internals during initialization; wait for BoneLib's `OnWarehouseReady` / `OnLevelLoaded`.

## 5. Interacting with Marrow content at runtime

### Warehouse

| Member (`AssetWarehouse`) | Signature | Use |
|---|---|---|
| `Instance` | `static AssetWarehouse` | singleton; null before Marrow boots |
| `OnReady(Action)` | `static void` | register callback; BoneLib exposes `Hooking.OnWarehouseReady` |
| `TryGetCrate` | `bool TryGetCrate(Barcode, out Crate)` | resolve any crate |
| `TryGetCrate<T>` | `bool TryGetCrate<T>(Barcode, out T) where T : Crate` | e.g. `SpawnableCrate` |
| `HasCrate` | `bool HasCrate(Barcode)` | existence check |
| `GetCrates` / `GetCrates<T>` | `List<Crate>` / `List<T>` | enumerate, optional `ICrateFilter<T>` |
| `CrateCount`, `PalletCount` | `int` | counts |
| `GetPallets`, `ReloadPallet`, `UnloadPallet`, `UnloadCrate`, `UnloadCrateAsset`, `UnloadAllCrateAssets` | various | lifecycle |
| `LoadPalletsFromModsFolder()`, `LoadPalletsFromModsFolderAsync()` | `void` / `UniTask` | load content mods |
| `AddPallet(Pallet)`, `AddCrate(Crate)`, `AddDataCard(DataCard)`, `AddScannable(Scannable)` | `void`/`bool` | interop exposes them, but the native tokens are `..._Private_...`; not documented by SLZ and not wrapped by BoneLib. Prefer shipping a Marrow pallet; treat runtime registration as unsupported. [game: Il2CppSLZ.Marrow.dll → AssetWarehouse] |

`Barcode` is a class with `Barcode(string newId)`, `ID`, `ShortCode`, `IsValid(...)`, equality operators; `SpawnableCrateReference(string barcode)` wraps a barcode for spawning. `Scannable` exposes `Title`, `Description`, `Barcode`, `PackedAssets`; `Crate` adds `Pallet`, `Tags`, `MainAsset`, `AssetType`, `LoadAsset(Action<Object>)`, `LoadAssetAsync()`.

### Spawning

`Il2CppSLZ.Marrow.Data.Spawnable` is a struct with `SpawnableCrateReference crateRef`, `SpawnPolicyData policyData`, `IsValid()`. `Il2CppSLZ.Marrow.Pool.AssetSpawner`:

```csharp
static void Register(Spawnable spawnable);
static void Spawn(Spawnable spawnable, Vector3 position = default, Quaternion rotation = default,
    Il2CppSystem.Nullable<Vector3> scale = null, Transform parent = null, bool ignorePolicy = false,
    Il2CppSystem.Nullable<int> groupID = null,
    Il2CppSystem.Action<GameObject> spawnCallback = null, Il2CppSystem.Action<GameObject> despawnCallback = null);
static UniTask<Poolee> SpawnAsync(...); // same plus recycleCallback
static void Despawn(Poolee poolee);
```

BoneLib's helper wraps this (`Spawnable` + `Register` + `Spawn`). Its `scale` parameter defaults to `default(Vector3)` (zero) and is passed as a non-null nullable, so **pass `Vector3.one` explicitly** unless you want zero scale. [local: Mods/BoneLib.dll → HelperMethods.SpawnCrate]

```csharp
if (AssetWarehouse.Instance != null &&
    AssetWarehouse.Instance.TryGetCrate<SpawnableCrate>(new Barcode(CommonBarcodes.Guns.M1911), out var crate))
{
    HelperMethods.SpawnCrate(crate.Barcode.ID, Player.Head.position + Player.Head.forward * 0.4f,
        Quaternion.identity, Vector3.one);
}
```

### Player, avatar, entities

- Rig/player: `RigManager` (`avatar`, `physicsRig`, `ControllerRig`, `remapHeptaRig`, `health`, `inventory`, `SwitchAvatar(Avatar)`), `Hand` (`m_CurrentAttachedGO`, `AttachObject(GameObject)`, `DetachObject()`), `Grip` (`HandReciever.OnAttachedToHand/OnDetachedFromHand`), `Gun` (`OnFire()`, `roundsPerMinute`, `fireMode`), `Health.TAKEDAMAGE(float)`, `Death()`.
- BONELAB health: `Player_Health` (in `Il2CppSLZ.Marrow`) adds `OnPlayerDeath`, `OnPlayerDamageReceived` events, `ApplyKillDamage()`, `LifeSavingDamgeDealt()`, regen/death timers.
- Avatar: `Il2CppSLZ.VRMK.Avatar` via `RigManager.avatar` or `BoneLib.Player.Avatar`.
- NPCs: `AIBrain`, `BehaviourBaseNav`, `PuppetMaster`; BoneLib's `DealDamage(this AIBrain, float)` is a shortcut.
- Entities: `MarrowEntity`, `Poolee` (pooled spawn handle), `InteractableHost`; `AssetSpawner.Despawn(Poolee)` for pooled cleanup.

### MonoDisc

`Il2CppSLZ.Marrow.Warehouse.MonoDisc : DataCard` holds `MarrowAssetT<AudioClip> AudioClip`; it is a content data card, not a BoneLib API. Resolve with `TryGetDataCard<MonoDisc>(barcode, out var disc)` and load its asset through the crate asset API. [game: Il2CppSLZ.Marrow.dll → MonoDisc]

### Custom items

Runtime creation is technically exposed (`Crate.CreateCrate<T>(Pallet, string title, MarrowAsset, bool generateBarcode = true)`, `DataCard.CreateDataCard<T>(...)`), but the warehouse's add methods are private in native metadata and no SLZ/BoneLib API documents runtime registration. The robust path is a Marrow content pallet (crates/data cards) shipped as a content mod, then spawn by barcode; use BoneMenu entries as the UI for those barcodes.

## 6. Minimal mod template (compile-verified)

Verified: `dotnet build -c Release` (SDK 10.0.401, `TargetFramework net6.0`) against the installed game, 0 warnings/0 errors. It produced `MyFirstMod.dll`; the test copy was removed from `Mods\`.

`MyFirstMod.csproj`:

```xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net6.0</TargetFramework>
    <LangVersion>latest</LangVersion>
    <Nullable>disable</Nullable>
    <AllowUnsafeBlocks>true</AllowUnsafeBlocks>
    <BONELAB_DIR Condition="'$(BONELAB_DIR)' == ''">N:\<BONELAB_INSTALL></BONELAB_DIR>
  </PropertyGroup>
  <ItemGroup>
    <Reference Include="MelonLoader"><HintPath>$(BONELAB_DIR)\MelonLoader\net6\MelonLoader.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="0Harmony"><HintPath>$(BONELAB_DIR)\MelonLoader\net6\0Harmony.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="Il2Cppmscorlib"><HintPath>$(BONELAB_DIR)\MelonLoader\Il2CppAssemblies\Il2Cppmscorlib.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="Il2CppInterop.Runtime"><HintPath>$(BONELAB_DIR)\MelonLoader\net6\Il2CppInterop.Runtime.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="Il2CppInterop.Common"><HintPath>$(BONELAB_DIR)\MelonLoader\net6\Il2CppInterop.Common.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="Il2CppSystem"><HintPath>$(BONELAB_DIR)\MelonLoader\Il2CppAssemblies\Il2CppSystem.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="Il2CppSLZ.Marrow"><HintPath>$(BONELAB_DIR)\MelonLoader\Il2CppAssemblies\Il2CppSLZ.Marrow.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="Assembly-CSharp"><HintPath>$(BONELAB_DIR)\MelonLoader\Il2CppAssemblies\Assembly-CSharp.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="UnityEngine"><HintPath>$(BONELAB_DIR)\MelonLoader\Il2CppAssemblies\UnityEngine.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="UnityEngine.CoreModule"><HintPath>$(BONELAB_DIR)\MelonLoader\Il2CppAssemblies\UnityEngine.CoreModule.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="UnityEngine.AudioModule"><HintPath>$(BONELAB_DIR)\MelonLoader\Il2CppAssemblies\UnityEngine.AudioModule.dll</HintPath><Private>false</Private></Reference>
    <Reference Include="BoneLib"><HintPath>$(BONELAB_DIR)\Mods\BoneLib.dll</HintPath><Private>false</Private></Reference>
  </ItemGroup>
  <Target Name="DeployToMods" AfterTargets="Build">
    <Copy SourceFiles="$(TargetPath)" DestinationFolder="$(BONELAB_DIR)\Mods" />
  </Target>
</Project>
```

`AssemblyInfo.cs`:

```csharp
using MelonLoader;

[assembly: MelonInfo(typeof(MyFirstMod.ModMain), "My First Mod", "1.0.0", "YourName")]
[assembly: MelonGame("Stress Level Zero", "BONELAB")]
```

`ModMain.cs`:

```csharp
using BoneLib;
using BoneLib.BoneMenu;
using HarmonyLib;
using Il2CppSLZ.Marrow;
using MelonLoader;
using UnityEngine;

namespace MyFirstMod;

public class ModMain : MelonMod
{
    internal static bool LogGunshots = true;

    public override void OnInitializeMelon()
    {
        Page page = Page.Root.CreatePage("My First Mod", Color.cyan);
        page.CreateFunction("Spawn M1911", Color.white, SpawnM1911);
        page.CreateBool("Log gunshots", Color.white, true, value => LogGunshots = value);
        LoggerInstance.Msg("My First Mod initialized");
    }

    private static void SpawnM1911()
    {
        if (Player.Head == null) return;
        Vector3 position = Player.Head.position + Player.Head.forward * 0.4f;
        HelperMethods.SpawnCrate(CommonBarcodes.Guns.M1911, position, Quaternion.identity, Vector3.one);
    }
}

[HarmonyPatch(typeof(Gun), nameof(Gun.OnFire))]
internal static class GunFirePatch
{
    [HarmonyPostfix]
    private static void Postfix(Gun __instance)
    {
        if (ModMain.LogGunshots)
            MelonLogger.Msg("[MyFirstMod] " + __instance.name + " fired");
    }
}
```

Deployment: one DLL to `Mods\`; no dependencies to copy for this template. For extra NuGet/third-party libraries, set `<Private>false</Private>` and copy them to `UserLibs\` once (or use `CopyLocal` for user libraries only).

## 7. Build / deploy / test loop

1. Set `BONELAB_DIR` once (user env var or MSBuild property; BoneLib's own build uses it) and run `dotnet build -c Release`; the template copies the DLL to `Mods\`. [web: https://github.com/yowchap/BoneLib/blob/main/COMPILATION.md]
2. Dependencies to `UserLibs\`; your mod DLL to `Mods\`. Never copy `0Harmony.dll`, `MelonLoader.dll`, or `Il2Cpp*.dll`.
3. Launch via Steam (appid `1592190`, `steam_appid.txt` in the install) or, for Virtual Desktop streaming, `VD.bat` (`VirtualDesktop.Streamer.exe BONELAB_Steam_Windows64.exe`). MelonLoader injects via `version.dll`. [local: N:\<BONELAB_INSTALL>\VD.bat]
4. Watch `MelonLoader\Latest.log`; the loader prints version, game version, Unity version, `N UserLibs loaded`, `N Mods loaded`, then each mod's `[Name] ...` lines. `MelonLoader\Logs\` keeps the last 10 by default (`max_logs` in `UserData\Loader.cfg`).
5. Iterate: close game → rebuild → relaunch. There is no hot reload.

### Troubleshooting

| Log / symptom | Likely cause | Fix |
|---|---|---|
| `0 Mods loaded` while your DLL is in `Mods\` | no `[MelonInfo]`, DLL in a subfolder without `manifest.json`, or non-managed DLL | add assembly attributes; keep DLL at `Mods\` root or add manifest; check `MelonLoader\Latest.log` |
| `Failed to load Melon '<type>': ...` | `MelonInfo.SystemType` cannot be instantiated (bad ctor, wrong type) | type must be a concrete `MelonMod` subclass with a parameterless ctor |
| `FileNotFoundException: Could not load ... 'BoneLib'` / `TypeLoadException` | dependency missing from `Mods`/`UserLibs` | install/copy `BoneLib.dll` (Mods) and its deps; verify the mod's referenced version |
| `BadImageFormatException` / `TypeLoadException` for `System.*` | wrong target framework/arch (net48/netstandard/32-bit) | target `net6.0`, x64 |
| `MissingMethodException` / `MissingFieldException` right after a game update | proxies regenerated with changed signatures | relaunch once to regenerate `Il2CppAssemblies`, rebuild mod against them |
| `Harmony ... Patch ... not applied` / patch silently missing | target renamed/moved, overload ambiguity, generic/inlined method | re-check signature in the new interop DLL; use `AccessTools.Method(type, name, new[]{...})` |
| BoneMenu page absent | BoneLib not installed/loaded, or page built before BoneLib init | ensure BoneLib in `Mods`; create pages in `OnInitializeMelon` |
| Spawn succeeds but object invisible/tiny | zero scale passed to `HelperMethods.SpawnCrate` | pass `Vector3.one` |
| `Game Not Found on RemoteAPI Host` | MelonLoader's remote API has no BONELAB entry | normal; generator falls back to local dumper (observed `Cpp2IL 2022.1.0-pre-release.21`) |

## 8. Version compatibility

| Component | Installed | Notes |
|---|---|---|
| Game | `1.744.58126` (Unity `2021.3.16f1`) | reported by MelonLoader; appid 1592190 |
| MelonLoader | `0.7.2` Open-Beta | latest upstream `0.7.3`; 0.7.2 uses Il2CppInterop 1.5.1 |
| Il2CppInterop | `1.5.1+dbaf825` | generated proxies are build-specific |
| 0Harmony | `2.10.2.0` | pinned by MelonLoader; do not ship your own |
| BoneLib | `3.1.4` reported, ~3.2.1 behavior | latest `3.2.2` |
| Marrow SDK (editor/content) | 1.2.0 local / 1.2.1 registry | irrelevant to runtime mods except pallet formats |

Rules:
- After any game update, delete/regenerate `MelonLoader\Il2CppAssemblies` by launching once (or set `force_regeneration = true` in `Loader.cfg`), then rebuild the mod. Old proxies can produce `MissingMethodException` or silently wrong dispatch.
- BoneLib major/minor bumps can remove or rename APIs (`Menu.CreatePage` moved to `Page.CreatePage` in 3.0, tooltips added in 3.2.0, player damage events in 3.2.1). Pin the BoneLib version you compile against and document it.
- `BoneLib.BuildInfo.Version` is unreliable in the installed binary (see §3); detect features by type/member presence. Runtime checks: `MelonLoader.InternalUtils.UnityInformationHandler.GameVersion`, `Application.version`, `Application.unityVersion`, or `MelonBase.FindMelon("BoneLib", "The BONELAB Modding Community")?.Info.Version` (returns `MelonBase`). [local: MelonLoader/net6/MelonLoader.dll]
- `[assembly: MelonGameVersion("1.744.58126")]` is a hard gate; it also blocks hotfix builds. Prefer runtime logging/feature checks for broad compatibility.

## Gotchas

- `[MelonInfo]`/`[MelonGame]` are assembly attributes; putting them on the class does nothing.
- BoneLib's `ModConsole` and `Preferences` are internal; `ModConsole.Msg(...)` is not callable from your mod. Use `LoggerInstance`/`MelonLogger`.
- BoneLib's `SpawnCrate` sends `default(Vector3)` (zero) as a non-null spawn scale; always pass `Vector3.one` for normal size.
- Overload/name ambiguities: `new Harmony(...)` collides with the legacy `Harmony` namespace (write `HarmonyLib.Harmony` or use `HarmonyInstance`); `Audio.Play2DOneShot(null, ...)` is ambiguous between clip and clip-array (cast `(AudioClip)null`).
- All Il2Cpp string/array/delegate boundaries require conversions (`Il2CppSystem.Action.op_Implicit`, `Il2CppReferenceArray<T>.op_Implicit`); plain `System.Action` will not bind.
- BoneMenu element callbacks run on the Unity main thread from the menu UI; do not block.
- `Player.RigManager`/`Head` are null in `OnInitializeMelon`, and `AssetWarehouse` may be null/unready during early load; gate on `OnLevelLoaded`/`OnWarehouseReady`.
- Patches must target `Il2Cpp*` types from `Il2CppAssemblies`, not the SDK's editor types.
- Do not put the same assembly in both `Mods\` and `UserLibs\`; the loader deduplicates by highest assembly version and stale copies cause confusing failures.

## Verification notes

- `ls`/`find` on `N:\<BONELAB_INSTALL>`: confirmed `Mods` (BoneLib 3.1.4, LabFusion, MThreadFBT, RagdollPlayer, RagdollView), empty `UserLibs`, `MelonLoader\{net6,net35,Il2CppAssemblies,Logs,Latest.log}`, `UserData\{Loader.cfg,MelonPreferences.cfg}`, `VD.bat`, `steam_appid.txt` (1592190). `head MelonLoader/Latest.log` confirmed 0.7.2, net6, game 1.744.58126, Unity 2021.3.16f1, Il2CppInterop 1.5.1, Cpp2IL 2022.1.0-pre-release.21.
- `ilspycmd -l c` on `BoneLib.dll`, `LabFusion.dll`, `Il2CppSLZ.Marrow.dll`, `Assembly-CSharp.dll`: confirmed namespaces/classes used in the tables; confirmed no `BoneLib.ModuleMessage`/`BoneLib.MonoDisc`.
- `ilspycmd -t` on `BoneLib.Player`, `Hooking`, `Menu`, `Page`, `Element`, all element types, `HelperMethods`, `Audio`, `SafeActions`, `Extensions`, `CommonBarcodes`, `Notification`, `Notifier`, `LevelInfo`, `Preferences`, `ModConsole`, `BuildInfo`: confirmed every signature, accessibility (internal/public), and event list.
- `ilspycmd` on `MelonLoader/net6/MelonLoader.dll`: confirmed `MelonInfoAttribute` ctor and `AttributeTargets.Assembly`, lifecycle methods, `MelonPriority`, `MelonFolderHandler` load order/UserLibs behavior, `MelonPreprocessor` `MelonInfo` requirement, `HarmonyInit` auto-patching, `MelonEnvironment` paths, `UnityInformationHandler.GameVersion`; `powershell [Reflection.AssemblyName]` gave `0Harmony 2.10.2.0`.
- `ilspycmd` on `Il2CppInterop.HarmonySupport.dll`: confirmed `PatchManager.ResolvePatcher` hook and native-detour `Il2CppDetourMethodPatcher`.
- `ilspycmd` on `Il2CppSLZ.Marrow.dll`: confirmed `AssetWarehouse.Instance/TryGetCrate/HasCrate/GetCrates/Add*`, `AssetSpawner.Spawn/SpawnAsync/Register/Despawn`, `Spawnable`, `SpawnableCrateReference`, `Barcode`, `MonoDisc`, `MarrowGame.RegisterOnReadyAction`, `RigManager.SwitchAvatar`, `Hand.AttachObject/DetachObject`, `HandReciever.OnAttachedToHand`, `Gun.OnFire`, `Health.TAKEDAMAGE/Death`, `Player_Health` overrides.
- Compile verification: built `_research/mod_template` with dotnet SDK 10.0.401 (`net6.0`) against the installed assemblies; template plus scratch files exercising notifications, dialogs, `Hooking.OnLevelLoaded`, warehouse resolution, `Audio.Play2DOneShot`, `MelonPreferences`, `MelonBase.FindMelon`, `UnityInformationHandler`, manual `HarmonyLib.Harmony.Patch`, prefix and transpiler signatures — final template build succeeded 0 warnings/0 errors. The deployed test DLL was deleted from `Mods\` afterwards.
- `git clone` of BoneLib wiki confirmed `Page.Root.CreatePage`, element creation, dialogs, rich text, `LoadEmbeddedAssetBundle`/`LoadPersistentAsset`. Web: BoneLib releases (3.2.2 latest; 3.2.1 player-damage events; 3.2.0 tooltips/dialog colors/audio; 3.2.2 fixes), MelonLoader releases (0.7.3 latest), MelonLoader wiki (net6 IL2CPP, `Il2Cppmscorlib`/Interop references, preferences).

## Open questions

- Whether the installed BoneLib binary's stale `BuildInfo` string ("3.1.4") is a release-packaging mistake or an intentional compatibility marker cannot be determined from the binary alone; behavior matches 3.2.1.
- Runtime crate registration (`AssetWarehouse.AddCrate`) is present in the interop but native-private; it was not exercised in-game, so its safety is unverified.
