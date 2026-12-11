---
title: Real Mod Case Studies (Installed BONELAB Corpus)
applies_to: Marrow SDK 1.2.0 / 1.2.1, pallet JSON schema v1 and v2, BONELAB 1.744.58126
confidence: high
last_verified: 2026-12-10
---

# Real Mod Case Studies

Empirical survey of the 88 pallets installed under
`C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`.
Read-only: no mod file was modified. This doc reports *observed* values only; schema mechanics are in
`10-file-formats-and-serialization.md` and are not repeated here.

## TL;DR

- 88 folders, 88 pallet JSONs, 88 manifests, 88 catalogs (+ `.hash`). Every folder has exactly one pallet.
- Two pallet serializations coexist: **83 schema-v2** files named `<Barcode>.pallet.json` and **5 schema-v1**
  files literally named `pallet.json` (SDK `0.3.4`–`0.3.7`-preview, `o:N`/`t:N` refs and a `types` table).
- **1124 SpawnableCrates, 154 AvatarCrates, 55 LevelCrates, 1 VFXCrate, 120 DataCards** = 1454 objects total.
- 6,721 bundle files, **18.18 GiB** (18,621.1 MiB). Level scene bundles are 45.7% of all bytes in only 55 files.
- 54 of 55 level crates have an **empty `packedAssets` array**; levels ship their scene as `mainAsset` +
  a `*_levels_scenes_level/*.bundle` per level.
- Tags are crate-level only: 0 pallet-level tags, 989 of 1334 crates tagged (74.1%) across 32/88 mods,
  132 distinct tags. **No serialized `dependencies` field exists anywhere in the corpus.**
- 0 duplicate/empty barcodes, 0 missing `mainAsset`, 0 missing manifests. But: 5 legacy pallets, 7 DataCards
  typed `isa.type:"1"`, 4 core manifests point at a dead `O:/<OLD_INSTALL>/...` install, 3 mods ship 34 orphan bundles
  (28.22 MiB), 40/88 pallets report version `0.0.0`.
- Catalog `m_InternalIds` ≈ bundles + packed-asset/scene paths; catalogs range 5–2,147 KiB (11175.0 KiB total).

## 1. Corpus and method

Sampled **all 88 installed palette folders** (not a random subset). 40 representative rows are shown in the summary table; every aggregate covers all 88. Categories: `level-only` (no Spawnable/Avatar), `avatar-only`,
`spawnable-only`, `mixed`.

Parsing handled both pallet schemas:

- v2: root at `objects["1"]`, crate tokens `crate-spawnable#0`, `crate-avatar#0`, `crate-level#0`, `crate-vfx#0`,
  datacard tokens `datacard-monodisc#0`, `datacard-bonetag#0`; 7 DataCards instead use the literal token `"1"`.
- v1: root at `objects[root.ref]` (`o:1`), crate tokens mapped through `types` (`t:1`=Pallet, `t:2`=AvatarCrate,
  `t:3`=SpawnableCrate, `t:4`=LevelCrate).

Counts exclude the four game-shipped `SLZ.*.manifest` files (they have no folder in `Mods`).

## 2. Corpus summary table

Generated from `pallet.json`, `catalog_*.json`, manifests, and `os.walk` over `*.bundle`.
`Act/Date` = manifest `active` / `installedDate` day (all manifests share 2026-11-27; seconds range
18:45:21–18:45:26 UTC). `Tagged` = number of crates with ≥1 tag. `IntIDs` = `m_InternalIds` length.

| Mod folder | Pallet barcode | SDK | Ver | S | A | L | V | DC | Act/Date | Cat KiB | IntIDs | Bundles | MiB | Tagged |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `AirsoftDestroyer.PortalLab` | `AirsoftDestroyer.PortalLab` | 1.2.0 | 0.0.0 | 2 | 0 | 16 | 0 | 1 | Y/11-27 | 36.4 | 42 | 22 | 574.1 | 0 |
| `Atlas.96.CounterStrike2PoolDay` | `Atlas.96.CounterStrike2PoolDay` | 1.2.0 | 1.0 | 31 | 0 | 1 | 0 | 6 | Y/11-27 | 338.1 | 406 | 204 | 718.2 | 20 |
| `BaBaCorp.Caverntown` | `BaBaCorp.Caverntown` | 1.2.0 | 1.0.0 | 0 | 0 | 1 | 0 | 0 | Y/11-27 | 5.1 | 3 | 2 | 628.8 | 1 |
| `BaBaCorp.DMAirsoft` | `BaBaCorp.DMAirsoft` | 1.2.0 | 1.0.0 | 0 | 0 | 2 | 0 | 9 | Y/11-27 | 35.1 | 41 | 21 | 158.2 | 0 |
| `BaBaCorp.711` | `BaBaCorp.711` | 1.2.0 | 1.0.0 | 0 | 0 | 1 | 0 | 8 | Y/11-27 | 31.2 | 36 | 19 | 452.9 | 1 |
| `fiddlebones.AtmosphericHouse` | `fiddlebones.AtmosphericHouse` | 1.2.0 | 0.0.0 | 0 | 0 | 2 | 0 | 0 | Y/11-27 | 813.5 | 989 | 495 | 2251.6 | 0 |
| `XevaCore.gmconstruct` | `XevaCore.gmconstruct` | 1.2.0 | 0.0.0 | 0 | 0 | 3 | 0 | 0 | Y/11-27 | 8.3 | 7 | 4 | 215.3 | 0 |
| `OskSir.HalfLifePack` | `OskSir.HalfLifePack` | 1.2.0 | 0.0.1 | 15 | 18 | 7 | 0 | 4 | Y/11-27 | 955.3 | 1174 | 588 | 1253.7 | 32 |
| `meat.ExtendedSdkStuff` | `meat.ExtendedSdkStuff` | 1.2.0 | 0.0.0 | 1 | 3 | 2 | 0 | 0 | Y/11-27 | 20.9 | 22 | 12 | 2069.3 | 5 |
| `CyberBlue.LowPolyWeaponPack` | `CyberBlue.LowPolyWeaponPack` | 1.2.0 | 1.2.1 | 206 | 0 | 0 | 0 | 0 | Y/11-27 | 2146.7 | 2647 | 1324 | 64.4 | 194 |
| `CyberBlue.FodderFirearms` | `CyberBlue.FodderFirearms` | 1.2.0 | 0.0.81 | 153 | 0 | 1 | 0 | 0 | Y/11-27 | 1381.6 | 1656 | 829 | 73.3 | 152 |
| `Rexmeck.WeaponPackLT` | `Rexmeck.WeaponPackLT` | 1.2.0 | 0.1.5 | 147 | 0 | 0 | 0 | 0 | Y/11-27 | 1354.6 | 1633 | 745 | 855.4 | 128 |
| `HunterMvPz.HuntersWeaponPack` | `HunterMvPz.HuntersWeaponPack` | 1.2.0 | 0.3 | 70 | 0 | 0 | 0 | 0 | Y/11-27 | 779.9 | 951 | 476 | 561.4 | 5 |
| `Alrauna.AlraPack` | `Alrauna.AlraPack` | 1.2.0 | 1.5 | 16 | 0 | 0 | 0 | 0 | Y/11-27 | 54.5 | 65 | 33 | 207.2 | 3 |
| `Cappycot.M134Minigun` | `Cappycot.M134Minigun` | 1.1.0 | 1.2.5 | 3 | 0 | 0 | 0 | 0 | Y/11-27 | 13.2 | 13 | 7 | 16.1 | 2 |
| `Lakatrazz.PortalGun` | `Lakatrazz.PortalGun` | 1.2.0 | 1.1.0 | 5 | 0 | 0 | 0 | 0 | Y/11-27 | 19.4 | 21 | 11 | 48.5 | 0 |
| `notnotnotswipez.GunFord` | `notnotnotswipez.GunFord` | 1.2.0 | 0.0.0 | 3 | 0 | 0 | 0 | 0 | Y/11-27 | 13.0 | 13 | 7 | 149.7 | 0 |
| `YuriBlunt.MGRRAvatars` | `YuriBlunt.MGRRAvatars` | 1.1.0 | 0.0.0 | 8 | 14 | 0 | 0 | 0 | Y/11-27 | 72.7 | 89 | 45 | 109.8 | 22 |
| `nitwit.TF2AvatarPack` | `nitwit.TF2AvatarPack` | 1.2.0 | 1.2 | 3 | 39 | 0 | 0 | 0 | Y/11-27 | 136.1 | 169 | 85 | 151.1 | 42 |
| `Allie.AllieShinano` | `Allie.AllieShinano` | 1.2.0 | 0.0.0 | 0 | 3 | 0 | 0 | 1 | Y/11-27 | 13.1 | 13 | 9 | 74.0 | 0 |
| `Alrauna.AlraunasAvatarsLite` | `Alrauna.AlraunasAvatarsLite` | 1.2.0 | 3.0 | 0 | 6 | 0 | 0 | 0 | Y/11-27 | 22.7 | 25 | 13 | 100.1 | 6 |
| `Tundra.TundrasAvatars` | `Tundra.TundrasAvatars` | 1.2.0 | 0.0.0 | 0 | 7 | 0 | 0 | 0 | Y/11-27 | 25.4 | 29 | 15 | 243.7 | 0 |
| `meat.cm3d220242` | `meat.cm3d220242` | 1.2.0 | 0.0.1 | 0 | 8 | 0 | 0 | 0 | Y/11-27 | 29.8 | 34 | 18 | 127.5 | 0 |
| `BaBaCorp.BaBasToybox` | `BaBaCorp.BaBasToybox` | 1.2.0 | 1.0.0 | 137 | 0 | 0 | 0 | 14 | Y/11-27 | 438.6 | 549 | 305 | 466.4 | 133 |
| `BaBaCorp.MiscExplosiveDevices` | `BaBaCorp.MiscExplosiveDevices` | 1.2.0 | 1.0.0 | 82 | 0 | 0 | 0 | 1 | Y/11-27 | 268.6 | 329 | 167 | 458.4 | 44 |
| `BaBaCorp.AssortedAutomobiles` | `BaBaCorp.AssortedAutomobiles` | 1.2.0 | 1.0.0 | 7 | 0 | 0 | 0 | 0 | Y/11-27 | 26.4 | 29 | 15 | 307.5 | 6 |
| `CyberBlue.LowPolyMiscs` | `CyberBlue.LowPolyMiscs` | 1.2.0 | 0.11 | 28 | 0 | 0 | 0 | 1 | Y/11-27 | 769.7 | 940 | 471 | 48.0 | 27 |
| `Doctor.BodyMallAndMore` | `Doctor.BodyMallAndMore` | 1.2.0 | 1.0.4 | 10 | 0 | 0 | 0 | 0 | Y/11-27 | 68.9 | 81 | 41 | 33.2 | 9 |
| `doge15567.AmmoCan` | `doge15567.AmmoCan` | 1.1.0 | 1.1.6 | 6 | 0 | 0 | 0 | 3 | Y/11-27 | 35.8 | 41 | 21 | 4.3 | 5 |
| `triangle.Zpawns` | `triangle.Zpawns` | 1.2.0 | 1.4.0 | 30 | 0 | 0 | 0 | 2 | Y/11-27 | 100.8 | 125 | 63 | 73.4 | 30 |
| `Lakatrazz.FusionContent` | `Lakatrazz.FusionContent` | 1.2.0 | 1.3.0 | 17 | 0 | 2 | 0 | 33 | Y/11-27 | 153.0 | 190 | 96 | 63.5 | 17 |
| `Lakatrazz.FusionCosmetics` | `Lakatrazz.FusionCosmetics` | 1.2.0 | 1.3.0 | 71 | 0 | 0 | 0 | 0 | Y/11-27 | 230.5 | 285 | 143 | 60.3 | 71 |
| `Lakatrazz.FluidEffectsResource` | `Lakatrazz.FluidEffectsResource` | 1.2.0 | 1.0.0 | 3 | 0 | 0 | 0 | 5 | Y/11-27 | 29.2 | 33 | 17 | 6.6 | 0 |
| `HisDarkestFear.DarksAbstractionEmporium` | `HisDarkestFear.DarksAbstractionEmporium` | 1.2.0 | 0.7.6 | 21 | 0 | 1 | 0 | 3 | Y/11-27 | 98.2 | 114 | 58 | 755.7 | 18 |
| `nitwit.StressReliefCenter` | `nitwit.StressReliefCenter` | 1.2.0 | 1.1.1 | 0 | 0 | 1 | 0 | 1 | Y/11-27 | 8.6 | 7 | 4 | 209.8 | 1 |
| `BlueScream.gmconstructextended` | `BlueScream.gmconstructextended` | 1.2.0 | 2.0.1 | 0 | 0 | 1 | 0 | 0 | Y/11-27 | 5.2 | 3 | 2 | 102.8 | 0 |
| `RadioFish.GangBeasts` | `RadioFish.GangBeasts` | 1.2.0 | 0.0.0 | 0 | 0 | 2 | 0 | 0 | Y/11-27 | 8.1 | 6 | 4 | 122.7 | 0 |
| `asleeponduty.SleepyTech` | `asleeponduty.SleepyTech` | 0.3.4-1649 | 0.0.3a-Halocord | 2 | 2 | 0 | 0 | 0 | Y/11-27 | 14.9 | 16 | 8 | 204.8 | 0 |
| `Greendayle.Cygdale` | `Greendayle.Cygdale` | 0.3.5-preview | 0.0.0 | 0 | 2 | 0 | 0 | 0 | Y/11-27 | 8.9 | 8 | 4 | 13.4 | 0 |
| `Lolcrab.LolcrabAvatars` | `Lolcrab.LolcrabAvatars` | 0.3.7-1748 | 0.0.0 | 0 | 1 | 0 | 0 | 0 | Y/11-27 | 5.7 | 4 | 2 | 23.1 | 0 |

Corpus totals: 88 mods, 6,721 bundles, 18,621.1 MiB, catalog bytes 11175.0 KiB, 1124+154+55+1+120 objects.
The last three rows are schema-v1 mods: their fields live under `objects["o:1"]`, and the files are named `pallet.json`, not `<barcode>.pallet.json`.

## 3. Aggregate statistics

### 3.1 SDK and format versions

| `sdkVersion` value | Pallets | Notes |
|---|---:|---|
| `1.2.0` | 79 | current local SDK line |
| `1.1.0` | 4 | Cappycot.M134Minigun, Bugrax.Thrusters, YuriBlunt.MGRRAvatars, doge15567.AmmoCan |
| `0.3.4-1649` | 3 | v1 schema, bare `pallet.json` |
| `0.3.5-preview` | 1 | Greendayle.Cygdale (v1) |
| `0.3.7-1748` | 1 | Lolcrab.LolcrabAvatars (v1) |

Pallet JSON `version` field: **83 × 2, 5 × 1**.
Package `version` (exactly equal to the manifest `version` in all 88; 0 mismatches):
`0.0.0` ×40, `1.0.0` ×14, `0.0.1` ×4, `2.0.0` ×3, then 19 one-off strings including `0.0.3a-Halocord`,
`0.0.81`, `0.11`, `1.5`, `3.0`, `4.0.0`. Several use two-component versions or custom suffixes (`1.0`, `1.7`, `3.0`, `0.0.3a-Halocord`). `[local: AirsoftDestroyer.PortalLab/AirsoftDestroyer.PortalLab.pallet.json]` vs
`[local: AirsoftDestroyer.PortalLab.manifest]` show the identical `version:"0.0.0"` in both files.

The v1 files are not just renamed v2: `[local: Greendayle.Cygdale/pallet.json]` has
`"version": 1`, root `"ref": "o:1"`, and a `types` table with
`"fullname": "SLZ.Marrow.Warehouse.AvatarCrate, SLZ.Marrow.SDK, Version=0.0.0.0..."`. v1 pallets have **no
`dataCards` key** and no `<name>_monoscripts.bundle`. All five are avatar-centric (SleepyTech additionally has two
SpawnableCrates). Whether the 1.744 runtime still loads schema v1 is not tested here.

### 3.2 Crate-type mix

| Token | Count | Share | packedAssets observed |
|---|---:|---:|---|
| `crate-spawnable#0` (+ v1 SpawnableCrate) | 1124 | 84.3% | exactly one `PreviewMesh` each |
| `crate-avatar#0` (+ v1 AvatarCrate) | 154 | 11.5% | exactly one `PreviewMesh` each |
| `crate-level#0` | 55 | 4.1% | 54 empty; 1 `ChunkScenes` (multiscene) |
| `crate-vfx#0` | 1 | 0.1% | `PreviewMesh` |
| DataCard (`datacard-monodisc#0`, `datacard-bonetag#0`, `"1"`) | 120 | — | content assets, see below |

DataCards split: 91 `datacard-monodisc#0` (each with one `AudioClip`), 22 `datacard-bonetag#0` (no packed assets),
5 `SurfaceDataCard` and 2 `EntityPose` — those 7 are the `isa.type:"1"` cases. `SurfaceDataCard` objects carry
`PhysicsMaterial`, `PhysicsMaterialStatic`, `SurfaceData`; `EntityPose` carries `PosePreviewMesh`.

Every Spawnable/Avatar crate also has `mainAsset` (target prefab GUID) and `colliderBounds`. Avatars in this corpus
all ship zero extents (`center 0,0,0`, `extents 0,0,0`), e.g. `[local: Allie.AllieShinano/Allie.AllieShinano.pallet.json]`.

Crate-vs-DataCard examples: `[local: BaBaCorp.BaBasToybox/BaBaCorp.BaBasToybox.pallet.json]` (137 spawnables + 14
BoneTag cards), `[local: AirsoftDestroyer.PortalLab/AirsoftDestroyer.PortalLab.pallet.json]` (16 levels + 2
spawnables + 1 BoneTag), `[local: BaBaCorp.Caverntown/BaBaCorp.Caverntown.pallet.json]` (1 level, 0 cards).

### 3.3 Tags

- Pallet-root `tags` is `[]` in **all 88** files.
- 32/88 mods tag at least one crate; 989/1334 crates (74.1%) carry tags.
- 132 distinct tag strings. Top values: Gun (219), Weapon (166), Prop (157), Magazine (140), Cartridge (95), Fusion (92), Rifle (89), Cosmetic (75), Pistol (64), WPLT (57), Toy (53), Complex (45).
- Tags mix taxonomy (`Gun`, `Weapon`, `Prop`, `Magazine`, `Cartridge`, `Complex`, `NPC`, `Vehicle`), game/genre
  names (`Team Fortress 2`, `Half-Life`, `MGRR`), pack namespaces (`WPLT`, `nitwit`, `Zpawns`, `Alrauna`), and
  workflow flags (`Fusion`, `Cosmetic`, `Redacted`). Casing is author-defined (`Gun`, `FX` vs `VFX`; `Melee`,
  `Blade`, `Blunt` all coexist). `[local: CyberBlue.LowPolyWeaponPack/CyberBlue.LowPolyWeaponPack.pallet.json]`
  uses `Gun|Rifle|Shotgun`; `[local: BaBaCorp.BaBasToybox/BaBaCorp.BaBasToybox.pallet.json]` uses
  `Prop|Complex|Food|Toy|Furniture`.

### 3.4 Dependencies

No pallet, crate, or DataCard in the corpus has a `dependencies` key. Dependencies are expressed only in prose:
`[local: Lakatrazz.PortalGun/Lakatrazz.PortalGun.pallet.json]` says "Requires the Portals code mod." in the pallet
description; `Lakatrazz.FusionContent`/`FusionCosmetics` use the tag `Fusion`. `[INFERENCE]` A loader cannot resolve
these automatically; treat code-mod requirements as documentation-only until a dependency field is serialized.

### 3.5 Counts and anomalies

- **7 objects with `isa.type:"1"`** in 4 mods: `CyberBlue.LowPolyMiscs.SurfaceDataCard.PolyBlood`,
  `Fizzyhex.DistantRetreat.SurfaceDataCard.Water`, three `doge15567.AmmoCan.SurfaceDataCard.*`, and two
  `triangle.Zpawns.EntityPose.*`. All 7 **are referenced** from their pallet's `dataCards` refs; barcodes and assets
  are valid. The token is unclassifiable, not orphaned data. `[local: Fizzyhex.DistantRetreat/Fizzyhex.DistantRetreat.pallet.json]`
- **5 v1 pallets** as above; these are also the only 5 mods without `_monoscripts.bundle`.
- **Pallet barcode token counts**: 87 have 2 segments (`Author.Pallet`), 1 has 3
  (`Atlas.96.CounterStrike2PoolDay`, i.e. author `Atlas.96`). Crate barcodes simply prepend kind+title to the
  pallet prefix, so that mod's crates have 5 segments (`...Spawnable.FloatieFrog`).
- 16 mods ship `*_unitybuiltinshaders.bundle` (51 KB typical); 536 crates are `redacted:true` (40.2%), 26 unlockable.
- 1 level is `multiscene:true` with 7 chunk GUIDs:
  `[local: HisDarkestFear.DarksAbstractionEmporium/HisDarkestFear.DarksAbstractionEmporium.pallet.json]`.

### 3.6 Category profile

| Category | Mods | Median size | Mean size | Median bundles |
|---|---|---|---|---|
| spawnable-only | 25 | 48.5 MiB | 145.2 MiB | 17 |
| avatar-only | 35 | 28.0 MiB | 54.8 MiB | 3 |
| level-only | 15 | 291.1 MiB | 421.7 MiB | 4 |
| mixed | 13 | 261.9 MiB | 518.9 MiB | 45 |

Note the mean/median gap for level packs: one 629 MiB scene pulls the mean to 421.7 MiB while the median stays 291.1 MiB.
`level-only` mods are the ones that ship no preview meshes at all: 14 folders contain zero `*previewmesh*` bundles.

## 4. Case studies

### 4.1 AirsoftDestroyer.PortalLab — classic multi-level pack

2 spawnables + 16 LevelCrates + 1 BoneTag; 22 bundles, 574.1 MiB, catalog 36.4 KiB / 42 IntIDs.
Bundle layout: 16 `portallab_levels_scenes_level/*.bundle` (572.2 MiB total, ~35.8 MiB each), 2 previewmesh,
2 spawnable, 1 monoscripts (3.6 KB), 1 builtin-shaders (51 KB).
Level crates are minimal:

```json
{"barcode":"AirsoftDestroyer.PortalLab.Level.testchamber06","title":"testchamber_06",
 "packedAssets":[],"mainAsset":"5640817d12bb80f4391b05af8963390e",
 "tags":[],"multiscene":false,"isa":{"type":"crate-level#0"}}
```

The two spawnable crates cost ~1.9 MiB total yet add the preview meshes; the catalog lists 20 asset paths
(16 `Assets/NNTestChamber.unity`, 2 prefabs, 2 `PreviewMesh.mesh`) plus 22 bundle entries.
Lesson: one level = one scene bundle = tens of MiB; a 16-level pack is dominated 99.7% by scene bundles.
`[local: AirsoftDestroyer.PortalLab/AirsoftDestroyer.PortalLab.pallet.json]`

### 4.2 BaBaCorp.Caverntown — level-only, minimum viable pallet

1 LevelCrate, 0 DataCards, 2 bundles (one 3.2 KB monoscripts + one 628.8 MiB level), catalog 5.1 KiB / 3 IntIDs.
No preview mesh is shipped because there is no spawnable/avatar crate to preview; tags are absent;
version `1.0.0`. This is the smallest structural pallet in the corpus and the cleanest example of the
"level pack needs no previewmesh bundle" rule. `[local: BaBaCorp.Caverntown/BaBaCorp.Caverntown.pallet.json]`

### 4.3 CyberBlue.LowPolyWeaponPack — 206 spawnables, maximal dedupe

206 SpawnableCrates, 0 DataCards, **1,324 bundles for 64.4 MiB**, catalog 2,146.7 KiB / 2,647 IntIDs.
Layout: 206 `*_spawnables_assets_spawnable` + 206 `*_previewmesh` + 911 `deduped_assets_*` bundles
(241 audioclip, 213 material, 100 gameobject, 68 magazinedata, 61 animationclip, 54 cartridgedata, 48
projectiledata, 35 texture2d, 30 handpose, …). The dedupe setting is visible as directory naming:
every shared asset type is hoisted to its own `deduped_assets_<type>` bundle.

```json
{"barcode":"CyberBlue.LowPolyWeaponPack.Spawnable.AA12","title":"AA-12",
 "description":"<color=grey><i>\"Feel the drum beat.\"</i> ...",
 "packedAssets":[{"title":"PreviewMesh","guid":"da8a51dcfec635b468153ddb3e5aa902"}],
 "mainAsset":"7ed65dff69a890549949d9a023ed08bf","tags":["Gun","Rifle","Shotgun"],
 "colliderBounds":{"center":{...},"extents":{...}},"isa":{"type":"crate-spawnable#0"}}
```

Cost: 64.4 MiB / 206 = **0.31 MiB per spawnable** including shared audio/material/textures. 110 crates are
redacted (variants hidden from the menu). Lesson: per-asset-type dedupe is what makes a 206-item pack fit in
64 MiB; the price is 6.4 bundles per crate and a 2.1 MiB catalog.
`[local: CyberBlue.LowPolyWeaponPack/CyberBlue.LowPolyWeaponPack.pallet.json]`

### 4.4 Alrauna.AlraPack — component-level crate granularity, no dedupe

16 SpawnableCrates for 4 firearms (Uzi Pro, Makarov PB/PM, SIG MCX Spear, MPS AA-12), 33 bundles, 207.2 MiB,
catalog 54.5 KiB / 65 IntIDs. Layout is the flat 2-per-crate minimum: 16 spawnable + 16 previewmesh + 1 mono.
The pack models every runtime part as its own crate:

- `...Spawnable.IWIUziProPistol` / `IWIUziProMagazine` / `Cartridge9mm` / `Cartridge9mmCase`
- repeated for `Makarov`, `SigSauerMCXSPEAR68x51mm` + `AR1068x51mmMagazine` + `Cartridge68x51mm` + case,
  `MPSAutoAssault12Gen2` + `AA1212x70mmMagazine` + `Cartridge12x70mm` + `Cartridge12x70mmSpent`.

Only weapon crates carry tags (`Pistol`, `SMG`, `Rifle`); magazines/cartridges are untagged. Without dedupe each
weapon bundle re-includes its own textures: the MPS AA-12 bundle alone is 79.1 MiB, and the pack is
12.95 MiB/crate — ~40× the per-item cost of the deduped CyberBlue pack. Lesson: 4 crates/gun is great for
sandbox assembly but expensive unless assets are deduped. `[local: Alrauna.AlraPack/Alrauna.AlraPack.pallet.json]`

### 4.5 Rexmeck.WeaponPackLT — selective dedupe around a mesh library

147 SpawnableCrates, 745 bundles, 855.4 MiB, catalog 1,354.6 KiB / 1,633 IntIDs.
Layout: 147 spawnable + 147 previewmesh + **360 `deduped_meshs1_assets_meshs`** + 67 `deduped_materials` +
20 `deduped_shaders` + 3 `selective_dedupe_assets_assets/_weaponpack/_baseassets/policydata` + 1 mono.
Meshes dominate the bundle count, not the crates; 88 crates are redacted (weapon variants/attachments).

This is the opposite trade from Alrauna: heavy meshes (up to 24.0 MiB in one spawnable bundle) are deduped and
shared, giving 5.8 MiB per crate for 147 high-detail weapons. Lesson: when one weapon family shares a mesh set,
dedupe meshes/materials separately and keep spawnable bundles thin.
`[local: Rexmeck.WeaponPackLT/Rexmeck.WeaponPackLT.pallet.json]`

### 4.6 BaBaCorp.BaBasToybox — prop catalog with BoneTag DataCards

137 SpawnableCrates + 14 `datacard-bonetag#0`, 305 bundles, 466.4 MiB, catalog 438.6 KiB / 549 IntIDs.
Tags are the richest in the corpus (133 tagged crates): `Prop`, `Complex`, `Toy`, `Furniture`, `Food`, `NPC`,
`Gadget`, `Weapon`. DataCards are pure BoneTags (`...BoneTag.Water`, `...BoneTag.ChugJug`) with no packed assets,
declared as refs 139–152. Bundles: 152 spawnable + 152 previewmesh + 1 mono — i.e. **15 more spawnable bundles
than crates**; those 15 (building-bit walls/doors) are unreferenced by the catalog, part of the corpus's 30 orphan
bundles in this mod (13.5 MiB). Lesson: BoneTag cards let level authors reference mod-specific surface/impact tags;
but stale prefabs left in the project become dead bundle weight. `[local: BaBaCorp.BaBasToybox/BaBaCorp.BaBasToybox.pallet.json]`

### 4.7 Allie.AllieShinano — avatar variants (and an orphan variant)

3 AvatarCrates (`AllieShinano`, `AllieShinanoTallest`, `AllieShinanoDM`), 1 BoneTag, 9 bundles, 74.0 MiB,
catalog 13.1 KiB / 13 IntIDs. Layout: 4 avatar bundles + 4 previewmesh + 1 mono. The three crates are documented
as scale/use variants in their descriptions ("1.0 Scale", "1.25 Scale", "Deathmatch model. Now with LOD's!").

Bundle/file mismatch: `allieshinanotall.bundle` (12.36 MiB) exists but is absent from `m_InternalIds` and from the
pallet — an orphan older variant plus 0.17 MiB preview, 12.53 MiB dead weight (17% of the mod). Catalog instead
lists three prefabs (`ShinanoBonelab.prefab`, `ShinanoBonelab 1.25.prefab`, `ShinanoLarp2 1.prefab`) and three
preview meshes. Lesson: duplicating a body for a scale variant triples avatar bytes; build variants from one rig
if possible, and prune unexported prefabs before packing.
`[local: Allie.AllieShinano/Allie.AllieShinano.pallet.json]`, `[local: Allie.AllieShinano/catalog_Allie.AllieShinano.json]`

### 4.8 YuriBlunt.MGRRAvatars — mixed avatar + weapon pack

14 AvatarCrates + 8 SpawnableCrates, 0 DataCards, 45 bundles, 109.8 MiB, catalog 72.7 KiB / 89 IntIDs.
Layout is exactly 1:1: 14 avatar + 14 avatar-preview + 8 spawnable + 8 spawnable-preview + 1 mono. The spawnables
are a coherent weapon family (`HFBlade`, `HFMurasamaBlade`, `BloodLust`, `DystopiaSai`, `LEtrangerPolearm`,
`SwordPrologue`, plus `SundownerPhase2Animation` tagged `Prop`). Tags are consistent per family: `MGRR` on all
avatars, `MGRR Weapons|Melee|Blade` on blades. Lesson: a mixed pack stays modular when avatars and weapons are
separate crate families with distinct tag prefixes; 14 avatar skins cost 88.0 MiB of the 109.8 MiB total.
`[local: YuriBlunt.MGRRAvatars/YuriBlunt.MGRRAvatars.pallet.json]`

### 4.9 Greendayle.Cygdale — schema-v1 legacy pallet

2 AvatarCrates, 0 DataCards, 4 bundles (2 avatar + 2 preview), 13.4 MiB, catalog 8.9 KiB / 8 IntIDs, `pallet.json`.
`[local: Greendayle.Cygdale/pallet.json]` uses `"version":1`, `root.ref:"o:1"`, crate refs `o:2/o:3` typed `t:2`,
and a `types` table whose `fullname` strings name `SLZ.Marrow.Warehouse.AvatarCrate, SLZ.Marrow.SDK`.
No `dataCards` key, no monoscripts bundle, `sdkVersion:"0.3.5-preview"`.
Note the file name: `pallet.json`, not `Cygdale.pallet.json`; the sibling manifest stores that literal path and
still points at an existing file. Lesson: old-format pallets survive on disk; tooling must key off `version`/`ref`
shape, not just filename.

## 5. Real naming conventions

### 5.1 Barcode grammar

Observed production grammar is prefix-based, not a fixed 4-token tuple:

```
<PalletBarcode> "." <Kind> "." <TitleToken>
PalletBarcode = "Author.Pallet" (87/88) | "Author.Sub.Pallet" (1/88: Atlas.96.CounterStrike2PoolDay)
Kind          = Spawnable | Avatar | Level | VFX | MonoDisc | SurfaceDataCard | EntityPose | BoneTag
```

Kind token counts in the corpus: Spawnable 1124, Avatar 154, MonoDisc 91, Level 55, BoneTag 22,
SurfaceDataCard 5, EntityPose 2, VFX 1. Title tokens are PascalCase with digits and no separators
(`M134Minigun3000RPM`, `AA1212x70mmMagazine`, `PSVitaMediaPlayer`), except level tokens which are lowercase
(`testchamber00`). Empty pallet barcodes: 0. Duplicate crate barcodes: 0. Duplicate pallet barcodes: 0.

### 5.2 Sanitization effects

Titles are display strings; barcodes are generated from them. For the 1,324 v2 crates, stripping rich-text tags
and all non-alphanumerics from `title` reproduces the final barcode token in **1,204 cases (90.9%)**; the other
**120 (9.1%)** are deliberate overrides. Examples:

| Title | Barcode token | Why it differs |
|---|---|---|
| `Thruster (Medium)` | `ThrusterMED` | manual abbreviation |
| `<color=#ff1d1aff> Shotgun </color>- Auto-14` | `Auto14` | category prefix stripped |
| `Floatie \| <color=#00ff11>Frog</color>` | `FloatieFrog` | markup stripped, pipe removed |
| `testchamber_06` | `testchamber06` | underscore removed |

85 crate titles contain rich-text markup (`<color=...>`, `<i>`, `<br>`), and 992 contain spaces. Conclusion:
title is free-form presentation; barcode is sanitized/overridable and must be treated as the identity.
`[local: CyberBlue.FodderFirearms/CyberBlue.FodderFirearms.pallet.json]`, `[local: Atlas.96.CounterStrike2PoolDay/Atlas.96.CounterStrike2PoolDay.pallet.json]`

### 5.3 Sanitization side effects on identity

Because punctuation is dropped, distinct display names can converge (`AK-203` vs `AK203`); the corpus has no
collision, but the 3-pack case (`DesertEagle`/`P90` in CyberBlue + HunterMvPz + Rexmeck) shows the same *token*
reappearing under different pallet prefixes, which is safe. 16 normalized titles occur in more than one mod
(DesertEagle, P90, AK203, AKM, M4A1, P226, P320, MagMPX, MagP226, MagP320, MK23SOCOM, Cigarette, …). No cross-mod
barcode collision exists because the pallet prefix differs.

### 5.4 Tags and namespacing

Authors use tags as a flat taxonomy plus a vendor namespace (`WPLT`, `nitwit`, `Zpawns`, `Alrauna`,
`BodyMallAndMore`). `Team Fortress 2` and `MGRR Weapons` show that multi-word tags are accepted. There is no
`category:`/`vendor:` convention in the corpus; an agent should not assume one.

## 6. Scale and size lessons

### 6.1 Where the bytes go

| Bundle kind | Files | Size | Share of bytes |
|---|---|---|---|
| level scene | 55 | 8504.4 MiB | 45.7% |
| spawnable asset | 1138 | 3513.9 MiB | 18.9% |
| avatar asset | 155 | 3498.5 MiB | 18.8% |
| deduped asset | 3768 | 2333.7 MiB | 12.5% |
| other | 210 | 653.7 MiB | 3.5% |
| previewmesh | 1296 | 116.0 MiB | 0.6% |
| builtinshaders | 16 | 0.7 MiB | 0.0% |
| monoscripts | 83 | 0.2 MiB | 0.0% |

Level scenes: 55 files = 8.3 GiB; the largest single bundle in the corpus is
`fiddlebones.AtmosphericHouse/.../atmospherichouseday.bundle` at 669.0 MiB, followed by
`Atlas.96.../counterstrike2poolday.bundle` at 655.8 MiB and `BaBaCorp.Caverntown` at 628.8 MiB.
Preview meshes are cheap in aggregate (116.0 MiB, 0.6%) and monoscripts are negligible (0.2 MiB total, ≤7.5 KB each).

### 6.2 Bundle sizes by category

- Spawnable/weapon packs: median 48.5 MiB for 17 bundles; per-crate cost ranges 0.31 MiB (CyberBlue, deduped)
  to 12.95 MiB (Alrauna, flat).
- Avatar packs: median 28.0 MiB, median 3 bundles (one avatar + one preview + mono). A 2K-texture avatar is
  7–30 MiB; Tundra's 7 avatars total 243.7 MiB.
- Level packs: median 291.1 MiB but mean 421.7 MiB; a single level is 66–669 MiB.
- Mixed packs: median 261.9 MiB / 45 bundles because they combine level + avatar + weapon costs.

### 6.3 Per-crate bundle cost

The minimum is 2 bundles per exposed crate (spawnable + previewmesh), plus one pallet-level monoscripts bundle.
Observed extra bundles come from (a) dedupe directories (CyberBlue 6.4/crate, Rexmeck 5.1/crate) and (b) stale
assets (Toybox 2.2/crate but 30 orphan files). The corpus-wide bundle median is **21.6 KiB**; 4,017 of 6,721
bundles are <50 KiB and 2,463 are <10 KiB — i.e. bundle *count* is dominated by tiny deduped/asset fragments,
while *bytes* are dominated by ~55 level scenes.

### 6.4 Catalog overhead

88 catalogs total 10.9 MiB. Sizes track IntIDs: Caverntown 5.1 KiB (3 IDs) → LowPolyWeaponPack 2,146.7 KiB
(2,647 IDs). A 206-crate deduped pack spends 2.1 MiB on catalog metadata (~10.4 KiB per crate), small versus its
64 MiB payload. Catalog `m_InternalIds` = bundle entries (`PALLET_BARCODE:<pallet>:\<relpath>`)
plus packed asset/scene paths, so it doubles as a file manifest.

### 6.5 Dedupe is observable and effective

Dedupe naming (`deduped_assets_*`, `selective_dedupe_*`) appears in only 9 mods, yet those 3,768 bundles hold
2.3 GiB. 639 `deduped_assets_texture2d` bundles alone total 1.29 GiB. The contrast between CyberBlue (64 MiB / 206 items) and Alrauna (207 MiB / 16 items) is the clearest evidence that
dedupe is the dominant size lever in this corpus. `[INFERENCE]` The exact Backlot setting cannot be recovered from the installed artifacts;
only the resulting `<group>_assets_<type>` folder names are visible.

## 7. Failure and quality signals (quantified)

| Signal | Count | Evidence |
|---|---:|---|
| Pallets using legacy schema v1 (`pallet.json`, `t:`/`o:` refs) | 5 / 88 | Greendayle.Cygdale, Lolcrab.LolcrabAvatars, asleeponduty.SleepyTech, meat.doko, pj.BasedRaiser |
| Objects with unresolvable `isa.type:"1"` | 7 | 4 mods; all referenced from `dataCards` |
| Duplicate crate barcodes | 0 | 1,454 objects checked |
| Empty/invalid barcodes | 0 | — |
| Crates missing `mainAsset` | 0 | all 1,334 crates |
| Crates missing `packedAssets` key | 0 | key always present |
| LevelCrates with empty `packedAssets` | 54 / 55 | expected for single-scene levels |
| Pallets with only levels, no spawnables | 15 / 88 | 7 of those ship 0 DataCards |
| Pallets with zero crates | 0 | every pallet has ≥1 crate or DataCard |
| Missing mod manifests | 0 / 88 | one `.manifest` per folder |
| Manifests with no matching folder | 4 | `SLZ.*.manifest`, paths under dead `O:/<OLD_INSTALL>/...` |
| Folder name ≠ pallet barcode | 0 / 88 | — |
| Manifest palletPath mixing `/` and `\` | 88 / 88 | installer-written hybrid path |
| Version reported as `0.0.0` | 40 / 88 | 14 more at `1.0.0` |
| Serialized dependencies | 0 / 88 | none anywhere |
| Orphan bundle files (not in catalog) | 34 in 3 mods | 28.22 MiB, 0.15% of corpus bytes |
| packedAssets with empty GUID | 2 | `triangle.Zpawns.EntityPose.Slider025/075` PosePreviewMesh |
| Mods with `unitybuiltinshaders.bundle` | 16 / 88 | — |

Notable composite failures:

1. **Allie orphan**: 12.53 MiB of the 74.0 MiB mod is an unreferenced `allieshinanotall` avatar + preview.
2. **Toybox orphans**: 15 unreferenced spawnable bundles (`buildingbits*`) = 13.5 MiB.
3. **7 type-`1` DataCards**: structurally referenced but the type token names no SDK class; a strict loader that
   dispatches on `isa.type` rather than ref would fail to instantiate SurfaceDataCard/EntityPose.
4. **Dead core manifests**: the four game pallets point at `O:/<OLD_INSTALL>/...`, so their manifests are
   stale but harmless for mod loading.
5. **v1 pallets**: no monoscripts, no DataCards key, pre-1.0 SDK; whether they still load is untested.

## 8. Authoring lessons

### Observed facts

- Production authors keep **one pallet per mod folder**, with the pallet barcode equal to the folder name (88/88).
- Spawnables/avatars always get a `PreviewMesh` packed asset; levels normally get none.
- Level packs are single-scene; only 1 of 55 uses `multiscene`/`ChunkScenes`.
- Weapons are commonly split into gun/magazine/cartridge crates (Alrauna), and variants are hidden with
  `redacted:true` rather than omitted (CyberBlue 110, Rexmeck 88, FodderFirearms 85).
- Tags, when used, are crate-level and free-form; the root pallet never carries tags.
- Big packs that stay small use per-type dedupe; flat packs that skip dedupe are 10–40× larger per item.
- Numbered level titles are lowercased in the barcode (`testchamber_06` → `...Level.testchamber06`).

### Advice `[INFERENCE]` (derived, not observed)

- **Barcode stability**: treat the barcode as the public API. Because 9.1% of tokens are manual overrides and
  sanitization strips punctuation, set barcodes explicitly and never regenerate them after release.
- **Crate granularity**: one crate per spawnable concept; if a gun needs magazines/cartridges as separate
  spawnables, budget 4 crates/gun and dedupe shared textures. Do not mirror every mesh as a crate.
- **Preview meshes**: ship one low-poly preview per spawnable/avatar; skip for level-only packs. They cost 0.6%
  of bytes here and are what makes menu icons work.
- **Dedupe**: enable per-asset-type dedupe for packs >20 items; expect 2–6 bundles/crate and a catalog measured
  in MiB. For a single weapon or avatar, flat packing is simpler and has no measurable penalty.
- **Tags**: apply at least one taxonomy tag plus one family tag per crate (e.g. `Gun|Rifle`), avoid vendor tags
  unless the pack is a series; tags are not validated or normalized, so pick a casing and keep it.
- **Dependencies**: do not rely on a dependency field (none is serialized in this corpus); state code-mod
  requirements in the pallet description and repeat them in the README.
- **Versioning**: `0.0.0` is uninformative; use semver `MAJOR.MINOR.PATCH` and keep pallet/manifest versions equal
  (all 88 do). If you publish updates, prefer `1.0.1` over `1.0`/`1`.
- **PC/Quest separation**: not observable here — every installed mod is a single pallet; no PC/Quest pair exists
  in this corpus, so no evidence for or against split pallets.
- **Prune before packing**: diff `m_InternalIds` against files on disk; Allie/Toybox add 12–14 MiB of stale prefabs.
- **Legacy import**: if importing pre-1.0 pallet JSON, expect `types`/`o:`/`t:` and no `dataCards`; re-save with
  the 1.2.x SDK rather than hand-editing tokens.

## Verification notes

- A Python `json` + `os.walk` pass over all 88 folders parsed every `*.pallet.json` (83) and `pallet.json` (5),
  every `<folder>.manifest`, and every `catalog_*.json`; it confirmed 88/88/88 files and no empty barcodes.
- Counts/sizes: `python -c "import os; ..."` over `os.walk(MODS)` for `*.bundle` gave **6,721 files / 18,621.1 MiB**
  (18.18 GiB); path substrings split them (`levels_scenes_level/`, `previewmesh`, `deduped`,
  `avatars_assets_avatar/`, `spawnables_assets_spawnable/`, `monoscripts`, `unitybuiltinshaders`).
- Pallet parsing covered both `*.pallet.json` (83) and `pallet.json` (5, schema v1); type counts came from
  `isa.type` for v2 and the `types.fullname` table for v1 (SpawnableCrate/AvatarCrate).
- `jq` queries on individual files produced the quoted excerpts and the `isa.type:"1"` list; the 7 anomalies were
  re-checked against each pallet's `dataCards` refs (all referenced).
- Tag histogram, barcode dedupe, and title→barcode sanitization (strip `<...>` and non-alphanumerics) were computed
  over all 1,324 v2 crates and all 1,454 objects; 1,204 exact matches / 120 overrides.
- Orphan detection compared `os.path.relpath(bundle)` to every string in `m_InternalIds`; 34 files in 3 mods.
- Files were opened read-only; no mod content was modified.

## Open questions

- Does BONELAB 1.744 still instantiate schema-v1 pallets, or are the 5 legacy mods silently skipped? Not testable
  without launching the game.
- How does the runtime resolve the 7 DataCards with `isa.type:"1"` — by ref only, or by a newer type table that is
  absent from these files?
- Which Backlot dedupe setting produces `deduped_assets_<type>` vs `selective_dedupe_assets_assets/<name>`? The
  installed artifacts show the output folders but not the setting.
- Are the 4 stale `SLZ.*.manifest` files regenerated on game launch, and do they ever shadow the StreamingAssets
  pallets?
