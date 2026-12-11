---
title: Complex mod architecture — combining content, code, Extended types and multiplayer
applies_to: BONELAB 1.744.58126 / Marrow SDK 1.2.0-1.2.1 / Extended 1.2.1 / MelonLoader 0.7.2 / LabFusion 1.14.3
confidence: medium-high (boundaries and contracts), medium (recommended patterns)
last_verified: 2026-12-10
---

# Complex mod architecture

A complex BONELAB mod is usually not "a pallet" or "a DLL"; it is a **content payload + a runtime code payload + a compatibility contract**. This page is the synthesis: how the pieces fit, which combinations are supported, and where the sharp edges are. Topic docs cover each layer in detail.

## TL;DR

- Four layers: **game runtime** (IL2CPP), **Marrow content** (pallets/crates/assets), **runtime code** (MelonLoader/BoneLib/Harmony), **authoring facade** (SDK/Extended dummies).
- Content-only mods are the supported baseline. Code-only mods are the flexible baseline. Combined mods are possible but rely on serialization/type-binding rules that are not officially documented; verify every assumption in-game.
- Barcodes are the stable ABI between content and code. Treat them like database primary keys.
- Extended supplies the *type shapes* for game-only components; it does not add runtime behavior. Code mods supply behavior.
- Do not put a custom MonoBehaviour on a pallet unless you can prove the type exists at runtime (loaded mod assembly, matching identity). Otherwise the prefab loads with a missing script.
- Keep content and code independently versioned, but ship a compatibility manifest: game build, SDK/Extended version, pallet barcode/version, code mod version, required dependencies.
- Multiplayer and Quest are separate compatibility axes. Test them explicitly; a single-player PC pass proves neither.

## 1. The four layers

| Layer | What it is | Shipped as | Who executes |
|---|---|---|---|
| Game runtime | BONELAB's IL2CPP assemblies (`SLZ.Marrow.dll`, `Assembly-CSharp.dll`, etc.) | Game install | Game |
| Marrow content | Pallets, crates, data cards, scenes, prefabs, bundles | `<barcode>/` folder in the content `Mods` dir | Game's Marrow runtime |
| Runtime code | MelonLoader mod DLLs (BoneLib, Harmony patches, custom components) | DLL in the game-root `Mods` dir | MelonLoader/.NET |
| Authoring facade | SDK/Extended C# classes used in Unity to author/serialize content | Unity project only | Editor (never in the pallet) |

Key consequence: the SDK/Extended code is **not** in the shipped pallet. The pallet contains serialized references to types; the game resolves those types against its own assemblies (and, for custom types, potentially loaded mod assemblies). See `16-sdk-source-tour.md` §4 and `20-custom-runtime-components.md`.

## 2. Decision matrix

| Requirement | Content-only | Code-only | Content + code | Extended content | Multiplayer |
|---|---|---|---|---|---|
| New level/avatar/prop reusing vanilla behavior | ✅ | — | — | — | Content on all clients |
| New item with existing game components | ✅ (base SDK limitation applies to *new spawnables*) | — | — | ✅ | Content sync |
| Custom weapon/ammo | ❌ | Possible but hard | ✅ + Extended types | ✅ | Content + optional sync |
| Custom NPC | ❌ | Possible but hard | ✅ + Extended/toolkit | ✅ (toolkit or manual) | Host authority |
| New runtime behavior/UI/keybind | ❌ | ✅ | ✅ | — | Code on all clients |
| Custom MonoBehaviour on a prefab | Unverified | ✅ if type is loaded | ✅ if binding works | — | Both |
| Vehicle/destructible | ❌ | — | ✅ + Extended types | ✅ | Host authority |
| Save/progression integration | — | ✅ | ✅ | — | Per-client save |
| Quest build | ✅ | ✅ | ✅ | ✅ | Separate test |

## 3. Reference architectures

### A. Content-only (supported baseline)

```
Pallet (barcode)
├─ LevelCrate → scene(s)
├─ SpawnableCrate(s) → prefabs using vanilla/Extended game components
├─ AvatarCrate(s)
└─ DataCards (BoneTag, MonoDisc, SurfaceData, Fixture, EntityPose)
```

- Build with official SDK + Backlot.
- Custom *new* spawnables require Extended or a code mod; reusing existing spawnables is fine.
- No code shipped; no MelonLoader dependency.
- Test: packed pallet in a clean profile.

### B. Code-only

```
Mod DLL (MelonLoader)
├─ MelonInfo/MelonGame
├─ Harmony patches against Il2Cpp* game types
├─ BoneMenu UI
└─ optional LabFusion module
```

- No pallet; content is vanilla or generated at runtime.
- Best for behavior, UI, keybinds, patches, tools.
- Test: `MelonLoader/Latest.log`, in-game behavior.

### C. Combined content + code (the complex case)

```
Pallet (content ABI)                 Code mod (runtime ABI)
├─ barcode namespace                 ├─ assembly/type names
├─ prefabs/scenes                    ├─ Harmony patches
├─ data cards                        ├─ custom components (if binding works)
└─ version + game build              └─ version + game build
                 \                 /
                  compatibility manifest
```

- Content defines what exists; code defines what it does.
- Shared contract: barcodes, type names, serialized field names, game build.
- The code mod can spawn content by barcode, patch vanilla behavior, or attach behavior to spawned objects.
- Keep the code mod optional if the content can function without it; otherwise declare it as a hard dependency.

### D. Extended custom content (gun/NPC/vehicle)

```
Extended package + zip
├─ game-type facsimiles (Gun, AIBrain, Atv, ObjectDestructible, …)
└─ data/plugin assets
        ↓ author
SpawnableCrate → prefab with game components → pallet
```

- Extended is authoring-only; it does not execute.
- The game supplies behavior for the real types.
- Version-pin Extended + game patch; dummy schemas drift.

### E. Multiplayer module (LabFusion)

```
LabFusion module DLL
├─ Module registration
├─ Messages / sync extenders
├─ NetworkAssetSpawner / scene sync
└─ authority rules
```

- Content must be installed on clients; code modules must be installed where required.
- Host authority for physics/NPCs; test late join, scene change, respawn.
- See `25-labfusion-multiplayer.md`.

## 4. The content/code contract

### 4.1 Barcodes

- `Pallet.Barcode.ID` = `Author.Pallet`; crate barcodes embed it.
- Serialized references store barcode strings, not object pointers.
- Renaming a pallet/crate or force-regenerating barcodes breaks scenes, prefabs, saves, and code lookups.
- Use a stable namespace per mod: `Author.ModName.<CrateKind>.<Title>` (SDK-derived).
- Code should resolve by barcode and fail gracefully if absent.

### 4.2 Type identity

- Content serializes script references by assembly/namespace/class (see `16`/`20`).
- Official/Extended facsimiles reproduce the game's original names.
- Custom types are different: a prefab can only reference a custom type if that type exists in a loaded assembly at runtime with the expected identity. This is **not** an officially supported content pipeline; test it.
- If a custom type is missing, the prefab loads with a missing script (component data may be lost on re-save).

### 4.3 Serialized fields

- Field names/types are part of the contract. Renaming a field or changing its type breaks existing content.
- Keep a versioned copy of prefabs/config assets; do not silently migrate.
- For custom components, use `[FormerlySerializedAs]` only if you control both versions and the runtime type supports it.

### 4.4 Dependencies

- Pallet dependencies are `PalletReference`s; declare them for content that requires another pallet.
- Code dependencies are DLLs in `Mods`/`UserLibs`; declare versions in your README/UI.
- A combined mod should state: game build, SDK/Extended version, pallet barcode/version, code version, required mods.

## 5. Load and lifecycle order

Observed/expected order (see `01`, `06`, `11`):

1. MelonLoader loads `UserLibs`, `Plugins`, then `Mods`; BoneLib has a low `MelonPriority` and initializes early.
2. `AssetWarehouse` initializes; internal game pallets load, then `Mods`-folder pallets via manifests/catalogs.
3. `MarrowGame` ready callbacks fire; BoneLib exposes `OnWarehouseReady`.
4. A level loads; `PlayerMarker`/scene streaming spawns the player; BoneLib fires `OnLevelLoaded`.
5. Scene `CrateSpawner`s/encounters spawn content; pooled entities initialize.
6. Despawn/recycle; scene unload; warehouse unload.

Implications:

- Do not resolve barcodes or touch the player in `OnInitializeMelon`; gate on warehouse/level readiness.
- Do not assume a pallet is loaded before your code runs; register `OnReady` callbacks.
- Do not hold references across scene unload without clearing them.

## 6. Packaging and release

| Artifact | Where it goes | Versioning |
|---|---|---|
| Pallet folder (`<barcode>/`) | `%LocalLow%\Stress Level Zero\BONELAB\Mods` | pallet `version`, barcode stable |
| Code DLLs | `<game>\Mods` | assembly version, README |
| Shared libraries | `<game>\UserLibs` | dependency version |
| Quest pallet | Quest `files/Mods` | separate platform build |
| LabFusion module | `Mods` | match Fusion version |

Release checklist:

- [ ] Content builds/packs on PC and Quest as claimed.
- [ ] Code builds against the current `Il2CppAssemblies`.
- [ ] Barcodes/types/field names frozen for the release.
- [ ] Clean-profile install tested (content + code + dependencies).
- [ ] Without the code mod, content fails gracefully (or is documented as required).
- [ ] Without the content, code fails gracefully.
- [ ] Multiplayer test on host + client + late join.
- [ ] Logs contain no `Missing (Mono Script)`/`TypeLoadException`/catalog errors.
- [ ] README states game build, SDK/Extended version, dependencies, known issues.

## 7. Testing ladder

1. **Static**: citations/API checks, prefab field names, no missing scripts in Editor.
2. **Editor**: layout/validation; does not prove runtime behavior.
3. **Packed local, single-player PC**: content loads, spawns, behaves.
4. **Clean profile**: dependencies and install layout.
5. **Quest**: Android pack, on-device behavior/performance.
6. **Multiplayer**: host/client/late join/desync.
7. **Update simulation**: new game patch/SDK build; expect breakage and revalidate dummies.

## 8. Anti-patterns

- Putting code in a pallet and expecting it to ship.
- Treating the SDK as the runtime (calling hollow methods; assuming zones/circuits run in Editor).
- Custom MonoBehaviour on a prefab without proving runtime type availability.
- Regenerating barcodes after release.
- Hardcoding absolute paths or machine-specific install locations in content/code.
- Mixing official SDK and Extended in one project.
- Mixing `SLZ.Marrow.PuppetMasta.*` and `PuppetMasta.*` PuppetMaster types.
- Shipping without testing the pack on a clean profile.
- Assuming PC success proves Quest/multiplayer success.

## 9. Compatibility manifest template

```json
{
  "mod": "Author.ModName",
  "version": "1.2.0",
  "gameBuild": "1.744.58126",
  "sdk": "1.2.0",
  "extended": "1.2.1",
  "palletBarcode": "Author.ModName",
  "palletVersion": "1.2.0",
  "codeAssembly": "Author.ModName.dll",
  "codeVersion": "1.2.0",
  "dependencies": ["BoneLib>=3.1.4", "LabFusion==1.14.3"],
  "platforms": ["pc", "quest"]
}
```

## Verification notes

- Layer boundaries and lifecycle: `16-sdk-source-tour.md`, `01-ecosystem-and-setup.md`, `06-code-modding-runtime.md`, `11-game-runtime-internals.md`.
- Barcode/reference semantics: `02-warehouse-crates-pallets.md`.
- Type-binding evidence: `05`/`16`/`20`; custom-type binding is explicitly marked unverified where applicable.
- No Unity/in-game test was performed for this synthesis; it is an architecture guide, not a runtime proof.

## Open questions

- Whether a pallet prefab can reliably bind to a custom MonoBehaviour in a MelonLoader mod assembly (type identity/load order/IL2CPP). See `20-custom-runtime-components.md`.
- Exact LabFusion authority rules for custom spawned content. See `25-labfusion-multiplayer.md`.
- Whether Marrow's runtime validates pallet script references or silently drops missing scripts.
