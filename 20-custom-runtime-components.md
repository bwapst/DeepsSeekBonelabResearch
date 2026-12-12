---
title: Custom runtime components and the code/content boundary
applies_to: Marrow SDK 1.2.0 / 1.2.1 / Extended 1.2.1 / BONELAB 1.744.58126 / MelonLoader 0.7.2 / Il2CppInterop 1.5.1
confidence: medium
last_verified: 2026-12-11
---

# Custom runtime components and the code/content boundary

**Citation roots**
- `src:` = official SDK 1.2.0 package `C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0` (paths relative to that root).
- `ext:` = `C:\Users\<USER>\marrow-research\extended\MarrowSDKExt` (the Extended git package, v1.2.1).
- `maint:` = `C:\Users\<USER>\marrow-research\extended\Marrow-ExtendedSDK-MAINTAINED` (the zip dropped into `Assets/`).
- `game:` = `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies` (Il2CppInterop-generated proxies; original type names recoverable via `[OriginalName]`).
- `local:` = this machine's installs: game `N:\<BONELAB_INSTALL>`, content `C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`.
- `wiki:` / `web:` = official wiki clone / online sources.

## TL;DR

- **Content pallets carry assets and metadata, not executable code.** A `MonoScript` in a bundle is a type *name* (assembly + namespace + class), not a DLL. Unity 2021.3 resolves native IL2CPP classes only; a managed MelonLoader type is invisible unless it is **class-injected into IL2CPP before the bundle object is instantiated**. [web: https://docs.unity.com/en-us/engine/7000.0/manual/assets-and-media/assets-managing-runtime/assetbundles-section/asset-bundles-dependencies] [web: https://github.com/BepInEx/Il2CppInterop/blob/master/Documentation/Injected-Components-In-Asset-Bundles.md]
- **Custom MonoBehaviours from mod DLLs can work, but only with class injection.** The strongest installed evidence is LabFusion: `LabFusion.Marrow.Integration.*` components are `[RegisterTypeInIl2Cpp]`, and **21 of 83** installed pallets reference them. [local: Mods/LabFusion.dll] [local: UnityPy scan of `*_monoscripts.bundle`]
- **The usual content pipeline cannot put a custom component on a pallet.** A pallet built without a matching runtime type loads, but the component appears as `Missing (Mono Script)`; the rest of the prefab still loads. [INFERENCE, consistent with Unity's missing-script behavior]
- **Authoring identity must match the runtime identity**: namespace and class name exactly, and (for native, non-injected types) the assembly name recorded by the authoring project must equal the game's original assembly (`SLZ.Marrow.dll` or `Assembly-CSharp.dll`). [web: Unity AssetBundle dependency docs, "Script type representation in AssetBundles"]
- **Injected types get more leeway on assembly name** because Il2CppInterop registers the injected class under `(namespace, name, image)` for every IL2CPP image and hooks `il2cpp_class_from_name`. LabFusion's pallets record `Assembly-CSharp.dll` while the runtime classes live in `LabFusion.dll`. [local: MelonLoader/net6/Il2CppInterop.Runtime.dll → ClassInjector/InjectorHelpers/Class_FromName_Hook]
- **Serialized fields on injected components are fragile.** Il2CppInterop only exports fields typed `Il2CppValueField<T>`, `Il2CppReferenceField<T>` or `Il2CppStringField`; plain fields/properties are not serialized. LabFusion's `CosmeticRoot` is a working example (`cosmeticPoint: 5` in the bundle ↔ `Il2CppValueField<int> cosmeticPoint`). [local: Lakatrazz.FusionCosmetics/*.bundle] [local: i2c decompile, `ClassInjector.IsFieldEligible`]
- **For most mods the correct pattern is: content pallet for assets + code mod for behavior, linked by barcode.** The code mod resolves a `SpawnableCrate` and spawns/loads it; it does not need a custom component on the prefab. See §8.
- **Runtime registration exists but is a side door.** `AssetWarehouse.AddPallet/AddCrate/AddDataCard/AddScannable` are native-private (`..._Private_...` method tokens) even though the Il2CppInterop wrapper is public; `LoadPalletFromFolderAsync` is the supported public path and is used by LabFusion. [game: Il2CppSLZ.Marrow.dll → AssetWarehouse] [local: Mods/LabFusion.dll → ModForklift]
- **No installed pallet uses a mod-defined DataCard/Scannable type.** Of 83 v2 pallet JSONs, only four carry a `types` table, and all reference game types (`SurfaceDataCard` or `EntityPose`). Custom warehouse types need runtime code, not just a DLL. [local: pallet JSON scan]

## 1. Two runtimes, one type name

| Thing | Where it lives | What it is |
|---|---|---|
| BONELAB game logic | `GameAssembly.dll` + IL2CPP metadata; proxies in `Il2CppAssemblies` | AOT-compiled C++; no JIT, no `Assembly.Load` of arbitrary mod code into the IL2CPP domain |
| Game types | `Il2CppSLZ.Marrow.dll`, `Assembly-CSharp.dll`, `Il2CppSLZ.Marrow.VoidLogic.*`, Unity assemblies | Native IL2CPP classes; original names recoverable via `[OriginalName("SLZ.Marrow.dll", "", "Type")]` |
| Content pallet | `Mods\<Author>.<Pallet>\` | Addressables bundles + `*.pallet.json` + catalog + manifest; assets and type-name metadata |
| Code mod | game-install `Mods\*.dll` | Managed .NET 6 assembly loaded by MelonLoader; runs beside IL2CPP through Il2CppInterop proxies |
| Injected type | runtime-created IL2CPP class (`InjectedMonoTypes`) | Managed class registered into the IL2CPP domain with `ClassInjector` / `[RegisterTypeInIl2Cpp]` |

The two worlds meet at exactly three points:
1. **A managed mod calls an IL2CPP method** through a generated proxy (normal code mod).
2. **IL2CPP calls a managed method** through a Harmony detour or a class-injected object's method pointer.
3. **Unity deserializes a bundle object whose `MonoScript` names a class**; the class must already exist in IL2CPP or in the injected lookup.

A pallet is a *description* of objects and type names. It is not a code-delivery mechanism. The SDK's `Pallet`/`Crate`/`DataCard` objects themselves are ScriptableObjects packed as JSON; the assets they reference are Addressables entries. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:182] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:70]

> **Version note:** the SDK source in `src:` is the *editor/authoring facsimile*. In a player build the game's native `SLZ.Marrow` implementation runs instead. Signatures match closely, but do not infer native behavior from an empty/hollow SDK body. Seven SDK methods are hollow placeholders (`CrateSpawner.SpawnSpawnable`, `SpawnForce.ApplyForce`, `MarrowSettings.*PackedAssets`, etc.). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateSpawner.cs:62] [game: Il2CppSLZ.Marrow.dll → CrateSpawner.SpawnSpawnable]

## 2. Works / does not work / unknown

Use this as the decision table. "Works" means there is installed evidence or a verified API path; "unknown" means no controlled test exists here.

| Goal | Verdict | What must be true / evidence |
|---|---|---|
| Pallet prefab uses a **game** MonoBehaviour (`Gun`, `Poolee`, `SimpleGripEvents`, `InteractableIcon`, …) | **Works** | The game type exists in IL2CPP. The editor project needs a matching dummy ScriptableObject/type shape to attach it. 1,127 of 2,101 MonoScripts in installed pallets name `SLZ.Marrow.dll`; 498 name `Assembly-CSharp.dll`. [local: `*_monoscripts.bundle` scan] |
| Pallet prefab uses a **custom MonoBehaviour from an installed code mod** | **Works, with injection** | The mod must register the type in IL2CPP before the prefab is instantiated; the authoring dummy must have the same namespace/class. 21 installed pallets reference `LabFusion.Marrow.Integration.*`. [local: LabFusion + pallet scan] |
| Same, but the mod only ships a managed DLL and never calls `ClassInjector`/uses `[RegisterTypeInIl2Cpp]` | **Does not work** | Unity cannot instantiate a managed type in IL2CPP; the component is `Missing (Mono Script)`. This is the default for a custom script dropped into `Assets/`. [web: Il2CppInterop Injected Components doc] |
| Custom injected component with **serialized public fields** | **Partial** | Only `Il2CppValueField<T>`, `Il2CppReferenceField<T>`, `Il2CppStringField` are exported as native fields. Plain `int`/`float`/`UnityEngine.Object` fields are not. `CosmeticRoot` proves wrapper fields serialize. [local: i2c `ClassInjector.IsFieldEligible`] [local: Lakatrazz.FusionCosmetics bundle] |
| Custom injected component on **Quest/Android** | **Unknown** | No Android test here. Injection is an Il2CppInterop runtime feature, not a content feature; content pallets themselves are cross-platform. [UNVERIFIED] |
| Custom **DataCard/Scannable subclass** in a pallet JSON | **Does not work by default / unknown** | Pallet JSON `types` entries are resolved with `Type.GetType(AssemblyQualifiedName)`; a managed-only DataCard type is not an IL2CPP type, and `ScriptableObject.CreateInstance(type)` on it is not a native class. No installed pallet uses one. [src: Plugins/Serialize/SLZ.Serialize.dll, `ObjectStore.LoadTypes`] [local: pallet JSON scan] |
| Custom **ScriptableObject asset** in a pallet | **Not first-class** | Only game-defined DataCard fields (e.g. `MonoDisc.AudioClip`, `SurfaceDataCard.PhysicsMaterial`) are packed via `PackedAsset`. A user SO with no game field cannot be referenced by a pallet. Use an embedded bundle or JSON instead. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MonoDisc.cs:29] |
| Code mod **loads a content prefab by barcode** | **Works** | `TryGetCrate<SpawnableCrate>` + `crate.MainAsset.LoadAssetAsync<GameObject>()` (Addressables GUID). [game: AssetWarehouse; MarrowAsset] |
| Code mod **adds a pallet at runtime** | **Works** | `AssetWarehouse.Instance.LoadPalletFromFolderAsync(path, true, null, modListing)` after `AssetWarehouse.ready`; LabFusion's `ModForklift` does this. [local: Mods/LabFusion.dll → LabFusion.Downloading.ModForklift] |
| Code mod calls `AddPallet`/`AddCrate` directly | **Partial / unsupported** | Native tokens are `Private`; the Il2CppInterop wrapper is public, and `il2cpp_runtime_invoke` does not enforce visibility. It does **not** load catalogs or assets. No installed mod uses it. [game: AssetWarehouse method tokens] |
| `Blueprint`/`BillOfMaterials` as an in-game assembly system | **Works** | Game types exist; content authoring requires Extended dummies. `BlueprintSpawner.SpawnBlueprint` + `SpawnData` + `VoidLogicConnection` + BOM keys. [game: Il2CppSLZ.Marrow.dll → Blueprints] |
| `LateReference`/`ExportTable` for cross-scene links | **Works for game types; custom subclasses unknown** | Game types exist in `SLZ.Marrow.dll` and `Assembly-CSharp.dll`; no installed pallet uses them. [game: LateReferences] |
| Flasks/Marrow Cauldron end-to-end custom code in pallets | **Worked historically; not recommended** | Archived community pipeline: compiles scripts to a DLL, loads via `Marrow_Cauldron`, injects with `FieldInjector`. Last wiki activity 2023; package 1.0.2; not installed here. [web: https://github.com/maranarasauce/MarrowSDK/wiki/] |

## 3. Assembly identity in pallet bundles

### 3.1 What the bundle records

Unity's `MonoScript` object records **assembly, namespace, and class as strings**. When a `MonoBehaviour` is serialized, Unity records the `MonoScript` GUID/LFID; the MonoScript in turn records the class identity. Building a bundle includes MonoScript objects for every MonoBehaviour/ ScriptableObject in the build. Changing the script file's assembly, namespace, or class name requires rebuilding the bundles. [web: https://docs.unity.com/en-us/engine/7000.0/manual/assets-and-media/assets-managing-runtime/assetbundles-section/asset-bundles-dependencies]

Marrow/Addressables deliberately puts those MonoScripts in a separate `<content>_monoscripts.bundle` (`Addressables` `MonoScriptBundleNaming = Custom`, custom name = pallet barcode). [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AddressablesManager.cs:184] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AddressablesManager.cs:190]

Empirical scan of the 83 installed pallets that have a monoscript bundle (2,101 MonoScripts):

| Recorded assembly | Count | Meaning |
|---|---:|---|
| `SLZ.Marrow.dll` | 1,127 | game Marrow runtime types |
| `Assembly-CSharp.dll` | 498 | game Bonelab/gameplay types **and** custom authoring scripts in `Assets/` |
| `UltEvents.dll` | 138 | UltEvents |
| `Unity.RenderPipelines.Universal.Runtime.dll` | 129 | URP |
| `Unity.RenderPipelines.Core.Runtime.dll` | 44 | URP core |
| `UnityEngine.UI.dll` / `Unity.TextMeshPro.dll` | 34 / 31 | UI |
| `Whinarn.UnityMeshSimplifier.Runtime.dll` | 24 | mesh simplifier |
| `BakeryRuntimeAssembly.dll` | 18 | Bakery |
| `BLPTool.dll` | 13 | third-party authoring tool (`CratePreview`) |
| `Noodled-Events.dll` | 11 | third-party UltEvents authoring tool |
| `uSource.dll` | 2 | third-party Source importer (`EntInfo`, `DebugMaterial`) |
| other | 32 | RootMotion (8), NavMeshComponents (7), XR Interaction Toolkit (6), MeshCombineStudio (4), sc.terrain.painter (3), LightingTools (2), ProBuilder (1), CFXR (1) |

Reproduce with UnityPy:

```python
import UnityPy
env = UnityPy.load(r"...\Mods\<Author>.<Pallet>\<Author>.<Pallet>_monoscripts.bundle")
for o in env.objects:
    if o.type.name == "MonoScript":
        s = o.read()
        print(s.m_AssemblyName, "|", s.m_Namespace, "|", s.m_ClassName)
```

Concrete examples from installed content:
- `SLZ.Marrow.Warehouse.CrateSpawner` → `SLZ.Marrow.dll` [local: BaBaCorp.AssortedAutomobiles `_monoscripts.bundle`]
- `SLZ.Bonelab.SimpleGripEvents` → `Assembly-CSharp.dll` [local: same]
- `LabFusion.Marrow.Integration.RPCString` → `Assembly-CSharp.dll` **even though the runtime class is in `LabFusion.dll`** [local: same]
- `CratePreview` → `BLPTool.dll` (authoring tool; DLL is not installed in the game) [local: same]

### 3.2 The three sources of “the same type”

| Source | Editor assembly | Assembly string a bundle records | Runtime counterpart | How it binds |
|---|---|---|---|---|
| Game `SLZ.Marrow` type | `SLZ.Marrow.dll` (SDK/Extended asmdef) | `SLZ.Marrow.dll` | game `SLZ.Marrow.dll` | direct native lookup; namespace+class must match |
| Game `Assembly-CSharp` type | `Assembly-CSharp.dll` (scripts under `Assets/` with no asmdef) | `Assembly-CSharp.dll` | game `Assembly-CSharp.dll` | direct native lookup |
| Extended zip dummies | `Assembly-CSharp` | `Assembly-CSharp.dll` | game `Assembly-CSharp.dll` | direct native lookup; this is the whole point of the zip |
| Mod-injected type | authoring dummy (usually `Assembly-CSharp`) | authoring assembly string | runtime class in `InjectedMonoTypes` image | `Class::FromName` fallback across all images; in practice works |

Two independent identities are involved:

1. **Editor GUID** in prefab YAML (`m_Script: {fileID: 11500000, guid: ...}`). This only matters inside the authoring project. A missing GUID produces `Missing (Mono Script)` in the Inspector and loses the type when packing. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Gun.cs.meta:2] (example of the `.meta` GUID)
2. **Runtime type identity** recorded by the MonoScript: assembly + namespace + class. This is what the player uses.

The `SLZ.Marrow` asmdef is named exactly `"SLZ.Marrow"` so its output is `SLZ.Marrow.dll`, matching the game. [src: Scripts/SLZ.Marrow/SLZ.Marrow.asmdef:2] Extended zip scripts sit outside any asmdef and compile into `Assembly-CSharp`, matching the game's `Assembly-CSharp.dll`. [maint: Scripts/Assembly-CSharp/SLZ/Bonelab/SimpleGripEvents.cs:5]

The official SDK package has **no** `Assembly-CSharp` game dummies: a search for `Player_Health.cs`, `AIBrain.cs`, `SimpleGripEvents.cs` under the SDK package returns nothing. That is why official-SDK projects can reference `SLZ.Marrow.*` components but not `SLZ.Bonelab.*`/`SLZ.Interaction.*` components; Extended's zip supplies those shapes. [verified by `find`; see `05-extended-sdk.md`]

### 3.3 Does the assembly name have to match?

- **Native (non-injected) type: yes.** The runtime resolves the original assembly image. A bundle that records `MyAuthoringAsm.dll` cannot bind a game type in `SLZ.Marrow.dll`, even if namespace/class match. [INFERENCE from Unity's “assembly, namespace and class” type representation + absence of any cross-assembly fallback for native types]
- **Injected type: effectively no, if namespace+class match.** Il2CppInterop's `ClassInjector` places the class in an `InjectedMonoTypes` image, then `InjectorHelpers.AddTypeToLookup` adds `(namespace, name, image)` for **all** `IL2CPP.GetIl2CppImages()` unless `[ClassInjectionAssemblyTarget]` is present. The `Class::FromName` hook falls back to that lookup when native resolution fails. [local: MelonLoader/net6/Il2CppInterop.Runtime.dll decompile → `InjectorHelpers.AddTypeToLookup`, `Class_FromName_Hook.Hook`]
- **Still keep namespace and class exact.** The lookup key is exactly `(namespace, name)`. Renaming either one breaks binding. [local: same]
- **The assembly string is still a useful signal.** A MonoScript naming `BLPTool.dll` or `Noodled-Events.dll` means the authoring project had a tool assembly the game does not have; those components are almost certainly missing at runtime. [local: scan results + installed DLL list]

> Do not try to fix binding with `Assembly.Load` in a mod. In an IL2CPP player, arbitrary managed assemblies are not part of the IL2CPP domain; Unity cannot construct their types. The supported bridge is class injection, not assembly loading. [web: https://github.com/BepInEx/Il2CppInterop/blob/master/Documentation/Class-Injection.md] [INFERENCE for the Unity 2021.3 player; no JIT]

## 4. Binding a custom MonoBehaviour

### 4.1 The contract

A pallet prefab can reference a custom component **if and only if** all of these are true:

1. **The runtime type is an IL2CPP class before first instantiation.** Register it in `OnInitializeMelon`/`OnApplicationStart` (or use `[RegisterTypeInIl2Cpp]`, which MelonLoader scans automatically). `ClassInjector.RegisterTypeInIl2Cpp<T>()` must run before the bundle object is created. [web: Il2CppInterop Class-Injection.md]
2. **The type derives from an IL2CPP class** (`MonoBehaviour`, `ScriptableObject`, etc.) and is not generic/sealed in a way `ClassInjector` rejects. [local: i2c `ClassInjector.RegisterTypeInIl2Cpp` checks]
3. **A matching authoring dummy exists** with the same namespace and class name and is attached to the prefab. Put it under `Assets/` with no asmdef so it compiles into `Assembly-CSharp` (the safe default).
4. **The dummy is not stripped**: it is a real `.cs` asset with a `.meta` GUID, so the prefab and `_monoscripts.bundle` contain it. A `.cs` file with no `.meta`/not imported will not survive packing.
5. **Serialized fields are declared as Il2CppInterop field wrappers at runtime**, and as ordinary public fields of the corresponding Unity type in the dummy. Only wrapper fields are exported to the native class. [local: i2c `IsFieldEligible`]
6. **The class has an `(IntPtr)` constructor** (`public MySpin(IntPtr ptr) : base(ptr) { }`) for IL2CPP-created instances. [web: Class-Injection.md “Extended case”]
7. **The code mod is installed and loaded** by MelonLoader from the game-install `Mods/` folder; dependencies are in `UserLibs/`. [local: MelonLoader 0.7.2 pipeline; see `06-code-modding-runtime.md`]
8. **The game build matches** the `Il2CppAssemblies` the mod was compiled against; a game update can change native layouts/signatures.

### 4.2 Working pattern (LabFusion-style)

Runtime mod (net6, references `Il2CppSLZ.Marrow`, `Il2CppInterop.Runtime`, `MelonLoader`, `UnityEngine.CoreModule`):

```csharp
using System;
using Il2CppInterop.Runtime.InteropTypes.Fields;
using MelonLoader;
using UnityEngine;

[RegisterTypeInIl2Cpp]                       // MelonLoader scans mod assemblies
public class MySpin : MonoBehaviour
{
    // Reflected as a native float field named "degreesPerSecond".
    public Il2CppValueField<float> degreesPerSecond;

    public MySpin(IntPtr ptr) : base(ptr) { }

    private void Update()
    {
        transform.Rotate(0f, degreesPerSecond.Value * Time.deltaTime, 0f);
    }
}
```

Authoring dummy in the Unity project, `Assets/MySpin.cs` (no asmdef → `Assembly-CSharp`):

```csharp
using UnityEngine;

public class MySpin : MonoBehaviour
{
    public float degreesPerSecond = 90f; // same name/type as the native field
}
```

Why this works:
- The runtime class is injected at startup; Unity resolves `(namespace="", name="MySpin")` through the `Class::FromName` fallback even though the bundle records `Assembly-CSharp.dll` and the class is really in `MyMod.dll`/`InjectedMonoTypes`. [local: i2c hooks]
- `Il2CppValueField<float>` is an eligible field; `ClassInjector` creates a native `float` field with the same name; Unity's serialized float binds. This is exactly how LabFusion's `CosmeticRoot` stores `cosmeticPoint`, `hiddenInView`, `rawPrice`, `previewIcon`. [local: `Lakatrazz.FusionCosmetics` bundle; `LabFusion.Marrow.Integration.CosmeticRoot`]
- `Il2CppStringField` works for strings; `Il2CppReferenceField<T>` works for `Il2CppObjectBase`-derived references (e.g. `Texture2D`, `Transform`, `GameObject`). [local: i2c field types]

### 4.3 What does **not** serialize

- Plain `public int`, `public float`, `public string`, `public GameObject` fields in the runtime class: not eligible; they are not exported to IL2CPP. [local: `IsFieldEligible` returns false for non-generic types except `Il2CppStringField`]
- Properties, events, static methods: not visible to IL2CPP reflection; mark managed-only members with `[HideFromIl2Cpp]`. [web: Class-Injection.md “Current limitations”]
- Private `[SerializeField]` fields on the runtime class: not exported. The authoring dummy can still have them, but the values will not reach the native object. [local: `IsFieldEligible` uses declared fields; only wrappers pass]
- Fields whose type is a mod-defined managed class: not supported unless that class is also injectable and the field is a wrapper over an IL2CPP-compatible type. [web: Injected Components doc; `FieldInjector` README notes ordering/dependency caveats]

### 4.4 FieldInjector and Marrow Cauldron (legacy escape hatch)

`FieldInjector` (WNP78) predates the `Il2CppValueField` approach. It injects classes and rewrites field metadata so ordinary serialized fields deserialize; the README explicitly says to add a dummy Unity script, then call `FieldInjector.SerialisationHandler.Inject<MyScript>()` in `OnApplicationStart`. It warns that `[SerializeField]` does not work and that fields must be `public`; supported types include primitives, Unity structs, Unity/game object references, and (experimentally) custom structs/enums. [web: https://github.com/WNP78/FieldInjector] [web: https://thunderstore.io/c/bonelab/p/WNP78/FieldInjector/]

`Marrow_Cauldron` / Flasks is an end-to-end community pipeline: mark scripts with `[Elixir]`, create a Flask Label, pack a Flask crate, and `Marrow_Cauldron` compiles/loads the code and uses FieldInjector under the hood. It replaces the Marrow SDK (so it conflicts with Extended), targets Unity 2021.3.5f1, and the wiki/repo is archived (last activity 2023; Thunderstore 1.0.2). Treat it as historical, not a foundation for a 2026 mod. [web: https://mod.io/g/bonelab/r/bonelab-flask-sdk-basics] [web: https://thunderstore.io/c/bonelab/p/Maranara/Marrow_Cauldron/]

**None of FieldInjector/Cauldron is installed in this BONELAB install**: the game `Mods/` folder contains only `BoneLib.dll`, `LabFusion.dll`, `MThreadFBT.dll`, `RagdollPlayer.dll`, `RagdollView.dll`; `UserLibs/` is empty. Any claim that FieldInjector-style field injection works on build `1.744.58126` is unverified here. [local: directory listings]

### 4.5 Production evidence: LabFusion

- `LabFusion.Marrow.Integration.RPCString` and friends are `[RegisterTypeInIl2Cpp]` managed MonoBehaviours. [local: Mods/LabFusion.dll decompile]
- 21 installed pallets reference `LabFusion.Marrow.Integration.*` (or `LabFusion.Marrow.Proxies.*`), including `BaBaCorp.711` (`RPCString`, `VoiceProxy`, `BitTransactor`, `AnimatorSyncer`), `BaBaCorp.AssortedAutomobiles` (`RPCString`, `Desyncer`), and `Lakatrazz.FusionContent` (45 proxy/integration scripts). [local: `*_monoscripts.bundle` scan]
- Bundle MonoScripts record `Assembly-CSharp.dll` for those types, while the runtime classes live in `LabFusion.dll`. The class-injection lookup bridges that gap. [local: same scan; LabFusion decompile]
- `Lakatrazz.FusionContent` and `FusionCosmetics` are version `1.3.0`; LabFusion requires `new Version(current.Version) >= new Version(1, 3, 0)` via `FusionPalletReferences`. [local: `Lakatrazz.FusionContent.pallet.json`; LabFusion decompile]

This is enough to say **component binding of injected mod types works in production**, but it does not prove every Unity 2021.3 code path or every field layout. Mark field-level claims accordingly.

## 5. Registration APIs

### 5.1 `AssetWarehouse` (game API)

Access the singleton only after boot: `Instance` is null until `InitAsync` sets it; `ready` flips at the end of init. `OnReady(Action)` invokes immediately if ready, otherwise queues. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:126]

| Member | Signature | Accessibility / notes |
|---|---|---|
| `Instance` | `static AssetWarehouse` | public; null before init |
| `ready` | `static bool` | public; gate all lookups |
| `OnReady` | `static void OnReady(Action)` | public; safe startup hook |
| `InitAsync` | `UniTask InitAsync()` | public; idempotent via private `initialized` |
| `TryGetPallet` / `TryGetCrate` / `TryGetCrate<T>` / `TryGetDataCard` / `TryGetScannable` | `bool (Barcode, out T)` | public; return false when `ready == false` |
| `GetPallets` / `GetCrates` / `GetCrates<T>` / `GetDataCards` | `List<...>` | public; allocate new lists |
| `GetPalletManifests` | `List<PalletManifest>` | public; manifest has `PalletPath`, `CatalogPath`, `Version`, `Pallet` |
| `LoadPalletFromFolderAsync` | `UniTask<bool> (string palletPath, bool updateCatalog = false, string customCatalog = null, ModListing modListing = null)` | public; reads `<barcode>.pallet.json` + `catalog_<barcode>.json` |
| `LoadPalletAsync` | `UniTask<bool> (Pallet, string palletPath, bool, string, ModListing, bool loadDataCards = true)` | public; lower-level |
| `LoadPalletsFromFolderAsync` | `UniTask (string path)` | public; scans a directory for `*.pallet.json` |
| `LoadPalletsFromModsFolderAsync` / `LoadPalletsFromModsFolder` | `UniTask` / `void` | game-only; not in SDK source |
| `ReloadPallet` / `UnloadPallet` / `DeletePallet` | `void (Barcode/Pallet)` | public; `DeletePallet` deletes the mod folder on disk |
| `AddPallet` / `AddCrate` / `AddDataCard` / `AddScannable` | `void` / `bool` | native tokens `..._Private_...`; wrapper public; see below |

Evidence for accessibility: decompiled `Il2CppSLZ.Marrow.dll` contains `NativeMethodInfoPtr_AddPallet_Private_Void_Pallet_0`, `..._AddCrate_Private_...`, `..._AddScannable_Private_...`, while `LoadPalletFromFolderAsync` is `..._Public_...`. The generated C# wrapper still declares `public unsafe void AddPallet(Pallet pallet)`, because Il2CppInterop emits public wrappers and calls `il2cpp_runtime_invoke` with the method pointer; visibility is not enforced at that boundary. [game: Il2CppSLZ.Marrow.dll → AssetWarehouse method tokens; wrapper body] [INFERENCE on `il2cpp_runtime_invoke` visibility]

`LoadPalletFromFolderAsync` behavior (SDK implementation, editor side):
1. Unpacks `<barcode>.pallet.json` (`PalletPacker.UnpackJsonFromFile`).
2. Derives `catalog_<barcode>.json`, checks it exists.
3. `Addressables.LoadContentCatalogAsync(catalogPath, true)`.
4. `LoadAndUpdatePalletManifest`, optional `LoadPalletDataCards`, then `AddPallet`.
5. Returns false on missing catalog, missing path, or unpack failure. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1321] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1341]

What `Add*` actually does in the SDK:
- `AddPallet` calls `AddScannable(pallet)`, stores in `_palletRegistry`, loops `pallet.Crates` → `AddCrate`, loops `pallet.DataCards` → `AddDataCard`, assigns `crate.Pallet` if null, fires `OnPalletAdded`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:746]
- `AddCrate` calls `AddScannable`, `AddTags`, stores in `_crateRegistry`, fires `OnCrateAdded`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:774]
- `AddDataCard` stores in `_dataCardRegistry`, fires `OnDataCardAdded`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:796]
- `AddScannable` only validates the barcode and assigns `_inventoryRegistry[item.Barcode] = item`; **it does not check for duplicates** (a duplicate barcode silently replaces the registry entry). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:809]
- None of these load a catalog, manifest, packed assets, or `MainAsset`. Registration alone does not make an asset loadable.
- In a player build, `DestroyRuntimeCreatedScannable` is empty (the `#else` branch); runtime-created ScriptableObjects are not destroyed on unload. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:694]

Runtime-created crate shape (compiles against the public wrappers, **not runtime-tested here**):

```csharp
// after AssetWarehouse.ready
var pallet = Pallet.CreatePallet("My Runtime Pallet", "Me", generateBarcode: false);
pallet.Barcode = new Barcode("Me.RuntimePallet");

var crate = (SpawnableCrate)Crate.CreateCrate(
    typeof(SpawnableCrate), pallet, "My Item",
    new MarrowAsset(gameAssetGuid), generateBarcode: false);

crate.Barcode = new Barcode("Me.RuntimePallet.Spawnable.MyItem");
crate.Pallet = pallet;
AssetWarehouse.Instance.AddCrate(crate);
```

Caveats:
- `Crate.CreateCrate` accepts **exact** `SpawnableCrate`/`LevelCrate`/`AvatarCrate`/`VFXCrate`; custom subclasses are rejected. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:126]
- `DataCard.CreateDataCard` uses `ScriptableObject.CreateInstance(type)`; a managed-only custom type cannot be instantiated natively. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCard.cs:122]
- The `MarrowAsset` GUID must be a key in an already-loaded Addressables catalog; otherwise `LoadAssetAsync` fails/returns null. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:80]
- `AddPallet` is not a substitute for `LoadPalletAsync`: no manifest, no catalog, no data-card assets.

**Why content pallets are preferred:** a pallet install gives you the catalog, manifest, barcode/version, packed assets, Addressables locator, unload path, and mod-manager discoverability. `AddPallet` gives you a dictionary entry only.

### 5.2 `AssetSpawner`, `Poolee`, `SpawnPolicy`

`SLZ.Marrow.Data.Spawnable` is a struct with `SpawnableCrateReference crateRef` and `SpawnPolicyData policyData`; `IsValid()`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:8]

`AssetSpawner` (game API; Extended supplies the authoring facade):

| Member | Signature | Notes |
|---|---|---|
| `Register` | `static void Register(Spawnable)` | pre-registers the pool; BoneLib always calls it before `Spawn` |
| `RegisterAsync` | `static UniTask RegisterAsync(Barcode)` | resolve + register |
| `InstantiateForWarmupAsync` | `static UniTask InstantiateForWarmupAsync(Spawnable)` | warm the pool |
| `Spawn` | `static void Spawn(Spawnable, Vector3, Quaternion, Vector3?, Transform, bool, int?, Action<GameObject>, Action<GameObject>)` | callbacks are spawn/despawn |
| `SpawnAsync` | `static UniTask<Poolee> SpawnAsync(...)` | plus `recycleCallback` |
| `Despawn` / `Clear` | `static void (Poolee)` | pooled cleanup |
| `GetNewID` | `static ulong` | id source |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:30] [game: Il2CppSLZ.Marrow.dll → AssetSpawner method tokens]

BoneLib's helper is the canonical usage: construct `Spawnable { crateRef = new SpawnableCrateReference(barcode) }`, call `AssetSpawner.Register(val)`, then `AssetSpawner.Spawn(val, position, rotation, new Nullable<Vector3>(scale), null, ignorePolicy, new Nullable<int>(), spawnAction, despawnAction)`. [local: Mods/BoneLib.dll → BoneLib.HelperMethods.SpawnCrate]

`SpawnPolicyData` fields: `groupByCrate`, `maxSize`, `mode` (`GROW`, `REUSEOLDEST`, `REUSENEWEST`, `REUSENONE`), `skipDisable`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:8]

`Poolee` public surface: `SpawnableCrate`, `ID`, `IsInPool`, `Despawn()`, `RegisterPoolable(IPoolable)`, `DeregisterPoolable(IPoolable)`, and delegate fields `OnSpawnDelegate`, `OnDespawnDelegate`, `OnRecycleDelegate`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Poolee.cs:21] [game: Il2CppSLZ.Marrow.dll → Poolee]

Installed code can attach behavior **after** spawn without injection:
- subscribe to `Poolee.OnSpawnDelegate` / `OnDespawnDelegate` (managed `Action<GameObject>` delegates), or
- Harmony-patch `Poolee.OnSpawn`/`OnDespawnEvent` (internal native methods).
- Implementing `IPoolable` in a managed class and calling `RegisterPoolable` is **not** the same as a native `IPoolable`; `IPoolable` is an IL2CPP interface. Prefer delegates/Harmony unless the class is injected with interfaces. [INFERENCE from IL2CPP interface semantics]

`SpawnEvents` is the content-side base class (`Awake`, `OnPoolInitialize`, `OnPoolSpawn`, `OnPoolDeInitialize`), but it is a MonoBehaviour; a custom subclass on a prefab needs injection just like any other custom component. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:8]

A worked use of `AssetSpawner`/`Poolee` to clone a shipped NPC and keep its AI is in [39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md) §3, §5; its mesh/audio replacement is [40-npc-model-and-audio-replacement.md](40-npc-model-and-audio-replacement.md).

### 5.3 `Blueprint` / `BlueprintSpawner` / `BillOfMaterials`

This is Marrow's data-driven “spawn these crates and wire them together” system. It is the right replacement for a custom spawner MonoBehaviour.

| Type | Fields / members | Meaning |
|---|---|---|
| `Blueprint : DataCard` | `SpawnData[] spawnables`, `VoidLogicConnection voidLogicConnection` | a data card listing crates and their local transforms |
| `SpawnData` (struct) | `SpawnableCrateReference crateRef`, `SimpleTransform transform` | one spawn entry |
| `BlueprintSpawner : MonoBehaviour` | `Blueprint Blueprint`, `SpawnBlueprint(bool ignoreCondition = false)`, `SpawnBlueprintAsync(bool)`, `Func<bool> ShouldSpawn` | instantiates the blueprint |
| `BillOfMaterials : MonoBehaviour, IBillOfMaterials` | `KeyedComponents Components`, `Dictionary<string, Component> AllComponents`, explicit `IBillOfMaterials.Resolve(string key)` | keyed component lookup on a spawned object; cast to the interface to call `Resolve` |
| `VoidLogicConnection : IConnection` | `VoidLogicEdge[] edges`, `Restore(...)` | reconnects VoidLogic ports after spawn |
| `VoidLogicPort` (struct) | `uint spawnableIndex`, `string spawnableKey`, `uint portIndex`, `bool useInlinePower`, `float inlinePowerValue` | endpoint description |
| `VoidLogicEdge` (struct) | `VoidLogicPort from`, `VoidLogicPort to` | one connection |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/Blueprint.cs:17] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/SpawnData.cs:8] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/BlueprintSpawner.cs:52] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/BillOfMaterials.cs:8] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/VoidLogicPort.cs:6]

Flow (from signatures and field names): `SpawnBlueprint` calls `DoSpawn` for each `SpawnData` via `AssetSpawner`, collects `(SpawnData, Poolee)` pairs, builds a `Dictionary<Poolee, IBillOfMaterials>` from spawned objects, then calls `voidLogicConnection.Restore(spawner, spawns, bomCache)`. `Restore` resolves `spawnableIndex`/`spawnableKey` to a spawned object and `portIndex` to a VoidLogic port, then applies the edge or inline power. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/BlueprintSpawner.cs:61] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Blueprints/VoidLogicConnection.cs:9] [INFERENCE on the exact restore order; method names/fields are verified]

Practical use:
- **Content-only:** create a `Blueprint` data card, add `SpawnData` entries, place a `BlueprintSpawner` in a level, assign the blueprint. Put a `BillOfMaterials` on each spawned prefab with keyed components; VoidLogic edges can target keys/ports. No custom code required.
- **Code mod:** `ScriptableObject.CreateInstance<Blueprint>()`, populate `spawnables` with `SpawnData { crateRef = new SpawnableCrateReference(barcode), transform = ... }`, create a GameObject with `BlueprintSpawner`, assign `Blueprint`, call `SpawnBlueprint`. This uses game types only; no injection.
- **Authoring requirement:** the official SDK package contains none of these types; use Extended (package dummies + zip). Code mods can use them at runtime regardless.

### 5.4 `LateReference` / `ExportTable` / `LateReferenceManager`

Purpose: references that cannot be direct Unity references, primarily **across scenes** (a scene object referring to an object in another scene/chunk). The reference stores type names + a unique ID string, and an `ExportTable` maps IDs to objects after load. [INFERENCE from the field/method design; no installed pallet uses it]

| Type | Surface |
|---|---|
| `LateReference` (abstract, `ISerializationCallbackReceiver`) | `StaticType`, `DynamicType`, `UniqueId`, `ReferenceLinked`, `InternalObject`, `OnBeforeSerialize()`, `OnAfterDeserialize()`, `LateReferenceDidLink(ExportTable, Object)`, `GetStaticType()` |
| `LateReference<T> : LateReference` | `T Object`, `UltEvent<ExportTable, LateReference> OnLateReferenceLinked` |
| `ExportTable : MonoBehaviour` | private `ExportDictionary _exports`; `IReadOnlyDictionary<string, Object> Exports` |
| `SceneExportTable : ExportTable` | requires `LinkLateReferenceSubscriptions`; `[ExecuteAlways]`; `Awake`/`Reset`/`OnDestroy` |
| `LateReferenceManager` (static) | `TryGetIdForObject`, `TryGetObject<T>`, `FindSuitableExportTableForObject`, `Register`, `AddSubscription<T>`, `LinkSubscribedLateReferences`, `VacuumLinks`, `LoadTable`, `UnloadTable` |
| `LinkLateReferenceSubscriptions : MonoBehaviour` | `[ExecuteAlways]`; `Awake` triggers linking |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/LateReferences/LateReference.cs:8] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/LateReferences/ExportTable.cs:6] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/LateReferences/LateReferenceManager.cs:18]

Rules:
- Use it only when a direct reference cannot survive the scene boundary. For objects inside one prefab, use direct references.
- `LateReference` is an **abstract plain class**, not a `UnityEngine.Object`. A custom `LateReference<T>` subclass in a mod DLL must be serialized by Unity inside a MonoBehaviour; that requires the type to exist in IL2CPP too. `ClassInjector` can inject plain classes in principle, but this is **not tested** and not the supported path. Prefer the game-defined concrete subclasses. [UNVERIFIED]
- The concrete `IgnoreColliders*` types live in `Assembly-CSharp.dll`, while the core `LateReference`/`ExportTable` types live in `SLZ.Marrow.dll`. Namespace alone does not tell you the assembly. [game: class lists; `[OriginalName]`]

## 6. Custom data and assets

### 6.1 What a pallet can carry

| Carrier | What it is | Packed how |
|---|---|---|
| `Pallet` | ScriptableObject; barcode/title/author/version, `Crates`, `DataCards`, tags, changelog | `Pallet.Pack` → `*.pallet.json` |
| `Crate` | ScriptableObject reference to one main asset (`MarrowAsset`) | `Crate.Pack` adds `mainAsset` GUID |
| `DataCard` | ScriptableObject for non-spawnable data; `IsBundledDataCard()` decides whether its own asset is bundled | `DataCard.Pack` adds `dataCardAsset` GUID |
| `PackedAsset` list | Extra assets owned by a scannable: preview mesh, audio clip, physics material, persistent/chunk scenes | `Scannable.PackJsonPackedAssets` writes `{title, guid, subAssets}` |
| `MarrowAsset` / `MarrowAssetT<T>` | GUID reference; loads via `Addressables.LoadAssetAsync<T>(AssetGUID)` | field is serialized as GUID in JSON |
| `MarrowMonoScript` | `MarrowAsset` typed for `MonoScript` (editor `AssetType`); used by `Fixture.Decorators` | GUID in JSON; the MonoScript asset is in the monoscripts bundle |

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:182] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Crate.cs:105] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/DataCard.cs:93] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:198] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MarrowAsset.cs:24] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Fixture.cs:30]

`PackedAsset` fields are `title`, `marrowAsset`, `subAssets`, `assetType`, and a private `assetFieldName`; the JSON only stores `title`, `guid`, and optional `subAssets` GUIDs. `ImportPackedAssets` methods reconstruct typed `MarrowAssetT<T>` fields from those GUIDs. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PackedAsset.cs:9] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Scannable.cs:208]

Examples:
- `MonoDisc` packs `AudioClip` as `PackedAsset("AudioClip", ...)`. A code mod can `TryGetDataCard<MonoDisc>` and load `disc.AudioClip.LoadAssetAsync()`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MonoDisc.cs:29]
- `GameObjectCrate` packs `PreviewMesh`; `LevelCrate` packs `PersistentScenes`/`ChunkScenes`; `SurfaceDataCard` packs physics materials; `EntityPose` packs a preview mesh and a spawnable reference. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:74] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/LevelCrate.cs:157] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:43]
- `Fixture` exposes `MarrowMonoScript` decorators (a list of MonoScript GUIDs). Whether/how the game applies them is game-side; this is the only first-class content field that points at MonoScript assets. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Fixture.cs:31] [INFERENCE on application behavior]

### 6.2 The pallet `types` table

`*.pallet.json` has an optional top-level `types` object. It is only emitted for types that are not in `WithMarrowDefaults()`'s built-in table. Each entry is `{"type":"<localId>", "fullname":"<AssemblyQualifiedName>"}`; `ObjectStore.LoadTypes` calls `Type.GetType(fullname)` to resolve it. [src: Plugins/Serialize/SLZ.Serialize.dll → `ObjectStore.MakeTypeInfo`, `LoadTypes`] [src: Scripts/SLZ.Marrow/SLZ.Marrow/ObjectStore+Marrow.cs:11]

Built-in IDs include `crate#0`, `crate-spawnable#0`, `crate-level#0`, `crate-avatar#0`, `crate-vfx#0`, `datacard#0`, `datacard-bonetag#0`, `datacard-monodisc#0`, `pallet#0`, `pallet-manifest#0`, `mod-listing#0`, `mod-repo#0`, `mod-target#0`. Custom/game types not in that table (e.g. `SurfaceDataCard`, `EntityPose`) get a `fullname` entry. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ObjectStore+Marrow.cs:11]

Installed evidence: only 4 of 83 v2 pallets have a `types` table:
- `SLZ.Marrow.Warehouse.SurfaceDataCard` in `CyberBlue.LowPolyMiscs`, `doge15567.AmmoCan` and `Fizzyhex.DistantRetreat`.
- `SLZ.Marrow.Warehouse.EntityPose` in `triangle.Zpawns`.

All of these are **game** types, not mod types. No installed pallet references a user-defined DataCard/Scannable. [local: pallet JSON scan]

Failure chain for an unresolved custom type: `LoadTypes` prints `Did not find type for: ...` (to `Console.Error`, not necessarily the Unity log); `TryCreateFromReference` returns false; `Pallet.Unpack` can throw when it dereferences the missing crate; `PalletPacker.UnpackJson` catches and returns `null`, so the **whole pallet** fails to load. [src: Plugins/Serialize/SLZ.Serialize.dll → `LoadTypes`; Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:281; Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:124] [INFERENCE on the throw/whole-pallet failure]

### 6.3 Custom ScriptableObjects: what actually works

| Need | Recommended mechanism |
|---|---|
| Per-item tunable values consumed by your code mod | JSON/`TextAsset` embedded in the mod DLL, or a `MonoDisc`/game DataCard field you can read; do **not** invent a custom DataCard type in a pallet |
| Audio, preview mesh, physics material, level scenes | game DataCards + `PackedAsset` (`MonoDisc`, `GameObjectCrate`, `SurfaceDataCard`, `LevelCrate`) |
| A prefab with custom behavior | custom MonoBehaviour on the prefab + injected type (§4), or no custom component at all: code mod resolves the crate by barcode and attaches behavior after spawn |
| A new warehouse crate type | not supported by content alone; requires a runtime type (Flasks/Cauldron-style) and a custom editor; out of scope for normal mods |
| A MonoScript reference for a fixture/decorator | `MarrowMonoScript` GUID in `Fixture.Decorators`; runtime type must exist in IL2CPP |

A user `ScriptableObject` asset placed in the Unity project is **not** automatically included in the pallet. It is only included if a game-defined crate/DataCard field points at it via a `MarrowAsset` (and that field's `ExportPackedAssets` is implemented in game code). A pallet is not a generic asset container for arbitrary SOs. [INFERENCE from the packing code: only fields listed by `ExportPackedAssets` are packed]

## 7. Combined code+content mod loop

### 7.1 Layout

```text
<Unity project>                         <code project>
  Assets/                                 MyMod.csproj (net6.0)
    MyContent/                              references:
      MySpin.cs        (authoring dummy)       Il2CppAssemblies/Il2CppSLZ.Marrow.dll
      MyPrefab.prefab                          Il2CppAssemblies/Assembly-CSharp.dll
      MyPallet.asset                           Il2CppInterop.Runtime.dll
      MyCrate.asset                            MelonLoader.dll
    _MarrowAssets/...                          BoneLib.dll (optional)
  Packages/ (SDK or Extended)
```

The authoring dummy and the runtime class share a namespace/class name but are compiled into different assemblies. They never load together. Keep the field names/types in sync manually; there is no compiler link between them.

### 7.2 Build/deploy sequence

1. **Author** the prefab/level in Unity. Use the official SDK for `SLZ.Marrow.*` types; use Extended for `Assembly-CSharp` game types, `Blueprint`, `BillOfMaterials`, `AssetSpawner`/`Poolee` authoring shapes, etc.
2. **Attach** game components normally. Attach custom components only if you have the matching runtime mod and a dummy. Remove editor-only helpers (`CratePreview`, Noodled-Events runners, uSource import components) before packing.
3. **Pack:** Pallet Inspector → `Pack Pallet` → `Pack for PC` (or Quest). Output: `BuiltPallets\StandaloneWindows64\<Barcode>\`. [wiki: BuildPallet.md] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:493]
4. **Install content:** copy the `<Author>.<Pallet>` folder to `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods\`. This is `Application.persistentDataPath/Mods` (`MarrowSDK.RuntimeModsPath`), **not** the game install. [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:71] [wiki: BuildPallet.md]
5. **Build code:** `dotnet build -c Release`; copy `MyMod.dll` to the **game install** `Mods\` (`N:\<BONELAB_INSTALL>\Mods`); copy shared dependencies to `UserLibs\`. [local: MelonLoader directory layout; `06-code-modding-runtime.md`]
6. **Launch** and read `MelonLoader\Latest.log`:
   - mod load/injection errors: `Failed to load Melon`, `ClassInjector`, `TypeLoadException`;
   - warehouse: `AssetWarehouse`, `Loaded Pallet`, `Failed to open catalog`;
   - missing scripts: `The referenced script ... is missing`.
7. **Test:** spawn the item/level in game, not just Unity play mode. Unity play mode uses editor assemblies and will not reproduce IL2CPP type binding.

### 7.3 Load order

```text
MelonLoader starts
  → UserLibs loaded
  → Mods/*.dll loaded; [RegisterTypeInIl2Cpp] assemblies scanned
  → mod OnInitializeMelon / OnApplicationStart  ← inject custom types here
  → game boots; AssetWarehouse.InitAsync
      → LoadInitialPalletsAsync (Mods/* pallets)
      → ready = true; OnReady callbacks
  → content prefabs instantiated on demand (level load / spawn)
```

Rules:
- Inject **before** any content object that uses the type is instantiated. Startup is early enough for normal pallets.
- Do not lazy-inject on first use; the first prefab may already have been loaded.
- If you add a pallet from code, do it in `OnReady`, not `OnInitializeMelon` (warehouse may not exist yet).
- If you ship a pallet in the content `Mods/` folder, the game loads it automatically; no code call is needed.

### 7.4 Versioning

- `Pallet.Version` is a free-form string (`"0.0.0"` default; many installed mods never change it). `Pallet.SDKVersion` is rewritten to the SDK version at pack time. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:33] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:48] [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:141]
- `PalletManifest.Version`, `.PalletPath`, `.CatalogPath`, `.Pallet` are queryable at runtime. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:28]
- **There is no packed dependency metadata.** `Pallet.PalletDependencies` is a public serialized property (`Pallet.cs:172-180`) and is exposed by the game wrapper, but `Pallet.Pack` does not write it to `*.pallet.json`; a pallet still cannot declare “requires LabFusion 3.x” at runtime. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:173] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:182]
- Do version negotiation in code, LabFusion-style:

```csharp
if (AssetWarehouse.Instance.TryGetPallet(new Barcode("Author.Content"), out var pallet)
    && System.Version.TryParse(pallet.Version, out var v)
    && v >= new System.Version(1, 3, 0))
{
    // compatible
}
```

[local: Mods/LabFusion.dll → `FusionPalletReferences.ValidatePallet`]

- Barcodes are the stable contract. Do not change a crate barcode after release; code mods and saved spawns reference it.
- Type names and serialized field names are also contracts. `[FormerlySerializedAs]` does **not** work at runtime (Unity's serialization table says runtime support is “Not supported”); renaming a field loses its value in existing bundles. [web: https://docs.unity3d.com/2021.3/Documentation/Manual/script-Serialization.html]

## 8. Failure modes

| Symptom | Likely cause | Fix / check |
|---|---|---|
| `Missing (Mono Script)` on a custom component; log `The referenced script on this Behaviour is missing!` | Type not in IL2CPP; code mod absent; no class injection; namespace/class mismatch | Install the code mod; add `[RegisterTypeInIl2Cpp]`; match namespace/class exactly; verify bundle MonoScript assembly/namespace/class |
| Custom component exists but every field is zero/default | Runtime field is a plain field/property, not `Il2CppValueField`/`Il2CppReferenceField`/`Il2CppStringField`; or dummy field name/type differs | Change the runtime field to a wrapper; make the dummy field the same name and a compatible Unity type |
| `ClassInjector: Type with FullName <X> is already injected` | Two mods (or two loads) inject the same type | Inject once; use a unique namespace; remove duplicate DLLs |
| `TypeLoadException` / `Failed to load Melon` | Missing dependency assembly; wrong target framework; API mismatch | Put dependencies in `UserLibs`; target net6.0; rebuild against current `Il2CppAssemblies` |
| Duplicate assembly / wrong version loaded | Two mods ship different versions of the same dependency in `Mods` | MelonLoader de-dupes by highest assembly version; move shared deps to `UserLibs` and use one version [local: MelonLoader `MelonPreprocessor`] |
| Pallet not listed in game | Catalog missing/corrupt; `pallet.json` unreadable; `types` table unresolved | Check `catalog_<barcode>.json` exists; read `Latest.log`; remove custom DataCard types; re-pack |
| `AssetWarehouse: Cannot add item <title>, invalid barcode` | Empty/invalid barcode on a runtime-created scannable | Set a valid barcode before `AddScannable`/`AddCrate`; use `Barcode.IsValid` |
| Crate resolves but spawn/load fails | `MainAsset` GUID not in a loaded Addressables catalog; asset bundle dependency missing | Load the pallet catalog; verify the GUID in the pallet JSON; check Addressables errors |
| `NullReferenceException` in injected `Awake`/`Update` | Field wrapper not initialized; missing `(IntPtr)` ctor; serialized reference null | Add `public MyType(IntPtr p) : base(p) {}`; initialize defaults; null-check reference fields |
| Crash or corrupted behavior after a game update | Native type layout/signature changed; content fields renamed | Rebuild the mod against the new `Il2CppAssemblies`; re-pack content with matching dummies; test with/without old saves |
| Entire pallet fails to unpack after adding a custom DataCard | `Type.GetType` cannot resolve the managed type; `Pallet.Unpack` throws; `UnpackJson` returns null | Do not use custom DataCard types; use game DataCards/packed assets or a code-side data file |
| Log spam from `CratePreview`/`NoodledEvents`/`uSource` components | Editor-only tool components left on prefabs; their assemblies are not installed | Remove those components before packing; re-pack |

## 9. Case studies from the installed corpus

### 9.1 LabFusion + FusionContent/FusionCosmetics (canonical code+content split)

- Code: `LabFusion.dll` (game-install `Mods/`), classes `LabFusion.Marrow.Integration.*` with `[RegisterTypeInIl2Cpp]`. [local: Mods/LabFusion.dll]
- Content: separate pallets `Lakatrazz.FusionContent` (19 crates, 33 data cards, 64 MB) and `Lakatrazz.FusionCosmetics`. They are **not** inside the DLL; they are normal content mods in the LocalLow `Mods/` folder. [local: pallet JSON]
- The content pallets use LabFusion's injected components (`RPCString`, `Desyncer`, `GamemodeMarker`, `CosmeticRoot`, `InfoBoard`, etc.). [local: `*_monoscripts.bundle`]
- Version gate: pallets are `1.3.0`; LabFusion enforces `>= 1.3.0` at runtime. [local: `FusionPalletReferences`]
- This proves the split works at scale: the DLL carries behavior, the pallet carries content and barcode/version data, and the only shared contract is namespace/class/fields.

### 9.2 `BaBaCorp.AssortedAutomobiles` (optional code integration)

- 4 `RPCString` and 2 `Desyncer` components on vehicle prefabs; both from `LabFusion.Marrow.Integration`, recorded as `Assembly-CSharp.dll`. [local: `BaBaCorp.AssortedAutomobiles/assortedautomobiles_spawnables_assets_spawnable` + monoscripts bundle]
- The pallet JSON has **no** dependency field and version `0.0.0`; nothing tells a user that LabFusion is required. [local: pallet JSON]
- Without LabFusion these components are missing; the rest of the vehicle (physics, grips, `Atv`, `MarrowJoint`, SFX) still loads. This is the “soft dependency via missing components” pattern. [INFERENCE from Unity missing-script behavior + component inventory]

### 9.3 `Lakatrazz.FusionContent` (content-only companion)

- 64 MB, 19 crates, 33 data cards, `sdkVersion 1.2.0`, `version 1.3.0`; includes levels, monodiscs, spawnables. [local: pallet JSON]
- 45 MonoScripts from `LabFusion.Marrow.Proxies` / `LabFusion.Marrow.Integration` are referenced; this is a content pallet that is useless without the code mod but still installs as a normal pallet. [local: monoscripts scan]

### 9.4 Editor-tool components left on prefabs

- `BLPTool.dll` `CratePreview` appears in 13 MonoScripts across 12 installed pallets; `Noodled-Events.dll` types appear in 11 (two pallets); `uSource.dll` types in 2 (one pallet). [local: monoscripts scan]
- None of those DLLs is in the game `Mods/` or `UserLibs/` on this install. The prefabs therefore carry components that cannot bind; they are inert/missing. This is a common authoring accident, not a supported feature. [local: directory listing; INFERENCE]
- Lesson: strip editor-only helper components before packing; they add MonoScript entries and log noise, and they make the pallet look like it depends on tools it does not.

### 9.5 No custom DataCards in the wild

- 83 v2 pallets, only four `types` tables, all game types (`SurfaceDataCard`, `EntityPose`). [local: pallet JSON scan]
- No `BLPTool`/`Noodled`/`uSource`-style custom **warehouse** type appears. The ecosystem uses custom **MonoBehaviours** (injected) or game DataCards, not custom crate/data-card classes.
- This is the practical answer to “can I ship a custom ScriptableObject type in a pallet?”: not in the normal pipeline.

## 10. Rules of thumb

1. **Prefer no custom component.** If the behavior can live in the code mod (resolve barcode → spawn → attach behavior at runtime), do that. It avoids the entire type-binding problem.
2. **If you need a custom component, ship the code mod with it.** A pallet alone cannot carry the type.
3. **Author the dummy in `Assembly-CSharp`** (no asmdef) unless you have a specific reason. It matches the default injection lookup and avoids assembly-name drift.
4. **Use `Il2CppValueField`/`Il2CppReferenceField`/`Il2CppStringField` for serialized fields**, and mirror them with plain public fields in the dummy.
5. **Never rename** the namespace, class, barcode, or serialized field names after release. `[FormerlySerializedAs]` will not save runtime data.
6. **Inject at startup**, before content instantiation; never lazily.
7. **Use `LoadPalletFromFolderAsync`/`LoadPalletAsync`** for runtime pallets, not `AddPallet` (no catalog/manifest).
8. **Keep the code DLL and content pallet versioned together**; validate `Pallet.Version` in code (there is no dependency metadata).
9. **Test without the code mod** as well: optional components should degrade to missing scripts, not crash the prefab.
10. **Quest:** content pallets work, but MelonLoader code mods are a PC install here; assume custom components are missing on standalone Quest unless you have a Quest-side injection path. [INFERENCE / UNVERIFIED]

## Verification notes

- Read the official SDK 1.2.0 sources: `Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/{AssetWarehouse,Pallet,Crate,DataCard,Scannable,MarrowAsset,PackedAsset,PalletPacker,Fixture,MonoDisc,CrateSpawner}.cs`; `Scripts/SLZ.Marrow/SLZ.Marrow/ObjectStore+Marrow.cs`; `Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/AddressablesManager.cs`; `Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs`.
- Decompiled `SLZ.Marrow.dll` and `Assembly-CSharp.dll` with `ilspycmd` from `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies`; confirmed method tokens (`AddPallet_Private_...`, `LoadPalletFromFolderAsync_Public_...`), type namespaces, and `[OriginalName]` assembly mapping.
- Decompiled `MelonLoader/net6/Il2CppInterop.Runtime.dll`: `ClassInjector.RegisterTypeInIl2Cpp`, `InjectorHelpers.AddTypeToLookup`, `Class_FromName_Hook.Hook`, `IsFieldEligible`, and the `Il2CppValueField`/`Il2CppReferenceField`/`Il2CppStringField` types.
- Decompiled installed `BoneLib.dll` (`HelperMethods.SpawnCrate`, `Hooking.OnWarehouseReady`) and `LabFusion.dll` (`ModForklift`, `FusionPalletReferences`, `LabFusion.Marrow.Integration.*`).
- Parsed all 83 `*_monoscripts.bundle` files with UnityPy 1.25.4: 2,101 MonoScripts; assembly counts as tabled; 21 pallets reference `LabFusion.*`; `CratePreview`/`Noodled-Events`/`uSource` entries as tabled.
- Parsed all 88 installed pallet folders: 83 v2 `*.pallet.json`; only `CyberBlue.LowPolyMiscs`, `doge15567.AmmoCan` (`SurfaceDataCard`) and `triangle.Zpawns` (`EntityPose`) carry a `types` table.
- Inspected `CosmeticRoot` serialized values from `Lakatrazz.FusionCosmetics` (`cosmeticPoint: 5`, `hiddenInView: 1`, `rawPrice: 300`, `previewIcon` PPtr) and confirmed the runtime class uses `Il2CppValueField<int>`/`Il2CppReferenceField<Texture2D>`.
- Confirmed `Lakatrazz.FusionContent`/`FusionCosmetics` pallet version `1.3.0` and LabFusion's `MinimumContentVersion = new Version(1, 3, 0)`.
- Checked the game-install `Mods/` and `UserLibs/`: only BoneLib, LabFusion, MThreadFBT, RagdollPlayer, RagdollView; no FieldInjector/Cauldron; empty `UserLibs`.
- Online sources fetched: Unity 7000.0 AssetBundle dependency docs (script type representation), Unity 2021.3 script serialization manual, Il2CppInterop `Class-Injection.md` and `Injected-Components-In-Asset-Bundles.md`, FieldInjector README, Marrow_Cauldron/Flasks pages.

## Open questions

- Does Unity 2021.3's bundle loader resolve an injected class through `il2cpp_class_from_name` in **all** paths (prefab instantiation, scene load, Addressables)? LabFusion's 21 pallets are strong evidence, but no controlled test was run here.
- Do injected components bind on **Quest/Android** BONELAB? No Android install/test here.
- Are `AssetWarehouse.AddPallet`/`AddCrate` safe and stable in the shipping build, or only incidental wrapper visibility? No installed mod uses them; LabFusion uses `LoadPalletFromFolderAsync`.
- Can a custom `DataCard`/`ScriptableObject` type be made resolvable via `ObjectStore.LoadTypes` + class injection? `Type.GetType` in the native `SLZ.Serialize` path may not see managed assemblies; the corpus shows no attempts.
- Why does `VoiceProxy`'s bundle carry `DefaultChannel`/`FalloffMinDistance` fields that do not exist on the current runtime class? Likely authoring/runtime drift; field values may be ignored. Confirm with a controlled LabFusion version test.
- Does `Fixture.Decorators` actually instantiate decorator components at runtime, and does it work for injected mod types? Fixture field is verified; application behavior is game-side and untested.
- Can a custom `LateReference<T>` subclass be serialized in a pallet (plain class, not `UnityEngine.Object`), or must only game-defined subclasses be used? No evidence.
- Is `LoadPalletsFromModsFolderAsync` called automatically during boot, or only by the mods menu? The game-side body is not in SDK source; this affects whether a hand-dropped pallet appears without a restart.
- Does FieldInjector (2.1.1) still work on build `1.744.58126` / MelonLoader 0.7.2? Not installed; README's last compatibility note is Patch 4/5-era.
