---
title: BONELAB update history and version correlation
applies_to: BONELAB PC public branch through 1.744.58126; Marrow SDK 0.6.0–1.2.1
confidence: high for dated official announcements and recorded builds; medium for patch-to-SDK pairing; low/unknown for historical game version strings
last_verified: 2026-12-12
---

# BONELAB Update History and Version Correlation

This is the version timeline for agents: when a game update shipped, which Marrow SDK release accompanied it, and which modding facts belong to which era. Use it to decide whether a claim applies to the live game, a historical build, or a beta branch. It does not replace the source docs; it tells you which era a source belongs to.

## TL;DR

- BONELAB released **2022-09-29**. Public numbered releases found in official channels: **Patch #1 (2022-10-20)**, **Patch #2 (2022-11-21)**, then **Patch #4 (2024-06-07)**, **Patch #5 (2024-07-18)**, **Patch #6 (2024-08-27)**, and a **2024-10-31 controller-tracking hotfix**.
- No official **Patch #3** announcement exists. SteamDB shows a **`public_beta` branch labelled “patch 03”** at build **10606174** on **2023-02-22**; community wiki has only a title stub. Treat Patch 3 as a beta branch, not a confirmed public release.
- The modern SDK line correlates by date and release notes: **SDK 0.6.0 → Patch #4**, **SDK 1.1.0 → Patch #5**, **SDK 1.2.0 → Patch #6**. The Patch 4/5/6 announcement-day pairings are exact: 2024-06-06/07, 2024-07-18, and 2024-08-27.
- The live PC public branch at handoff is **build 16240753**, game **1.744.58126**, created by the **2024-10-31 hotfix**. A separate `public_hotfix` branch was updated **2026-12-08** with build **27224932**; it is not evidence of a live public release.
- **SDK 1.2.1 (2026-12-08)** is newer than the live game public branch. It adds UltEvents 3/field access/helper scripts/data holders and fixes console `assetwarehouse.load`/`reload`; its in-game pairing with the current public build is `[UNVERIFIED]`.
- Do not infer historical game version strings from build IDs. Only the live build's `1.744.58126` is directly observed; the mapping of older builds to version strings is not published.

## 1. Sources and method

Sources checked:

- Official Steam announcements for Patch 1/2/4/5/6 and the hotfix, via Steam's news feed; canonical copies in changelog.gg.
- SteamDB app, patch/build, and depot/branch pages for dates, build IDs, branches, and release date.
- Marrow SDK GitHub releases for SDK dates and release-note feature lists.
- Existing KB version pins in `01-ecosystem-and-setup.md` and the local install log for the live build.
- Community wiki only for identifying the Patch 3 stub; it is not treated as authoritative for a release date or notes.

Method: match official announcement date and title to the closest SteamDB build; pair SDK releases by date and release notes. Dates are UTC where SteamDB shows UTC, otherwise the announcement's date. A missing build ID stays missing; it is not inferred from a version number.

## 2. Official update timeline

| Release | Date | Public? | Steam build | Game version | Marrow SDK | Source |
|---|---|---:|---:|---|---|---|
| Launch | 2022-09-29 | yes | not captured | not captured | pre-0.6 | [web: https://steamdb.info/app/1592190/] |
| Patch #1 | 2022-10-20 | yes | **9764158** | not captured | no SDK release note | [web: https://steamdb.info/patchnotes/9764158/] [web: https://changelog.gg/games/bonelab-1592190/updates/2022-10-20-patch-1-4fe5] |
| Patch #2 | 2022-11-21 | yes | **9979078** | not captured | no SDK release note | [web: https://steamdb.info/patchnotes/9979078/] [web: https://changelog.gg/games/bonelab-1592190/updates/2022-11-21-patch-2-ac82] |
| Patch #3 | 2023-02-22 (branch) | **beta branch only** | **10606174** | not captured | none published | [web: https://steamdb.info/app/1592190/depots] |
| Patch #4 | 2024-06-07 | yes | not captured | not captured | **0.6.0** (2024-06-06) | [web: https://changelog.gg/games/bonelab-1592190/updates/2024-06-07-patch-4-42dd] |
| Patch #5 | 2024-07-18 | yes | **13970975** | not captured | **1.1.0** (same day) | [web: https://steamdb.info/patchnotes/13970975] |
| Patch #6 | 2024-08-27 | yes | **15443078** | not captured | **1.2.0** (same day) | [web: https://steamdb.info/patchnotes/15443078/] |
| Hotfix — controller tracking | 2024-10-31 | yes | **16240753** | **1.744.58126** | 1.2.0 | [web: https://steamdb.info/patchnotes/16240753/] |

The live public branch and game version are also evidenced by the local install:

- `MelonLoader/Latest.log` reports `Game Version: 1.744.58126`; `globalgamemanagers` contains the same version string. `[local: <BONELAB_INSTALL>/MelonLoader/Latest.log:21]`
- The live mapping of build `16240753` to `1.744.58126` is `[INFERENCE]` from SteamDB plus the local log; no official SLZ table maps build IDs to version strings.

### 2.1 Build-only and branch events

These are useful for correlating a log/build report, but they do not prove a feature change or a public patch.

| Date | Build | Status | Note |
|---|---:|---|---|
| 2023-02-03 | 10470934 | SteamDB build | no official patch note found |
| 2023-12-08 | 12911127 | SteamDB build | no official patch note found |
| 2024-01-29 | 13301498 | SteamDB build | not seen in a public branch at the time |
| 2024-04-11 | 14021532 | SteamDB build | no official patch note found |
| 2024-08-29 | 15513957 | SteamDB build after Patch 6 | no official patch note found |
| 2026-12-08 | 27224932 | **`public_hotfix` branch** | not the live `public` branch; do not call it a release |

Sources: [web: https://steamdb.info/patchnotes/10470934], [web: https://steamdb.info/patchnotes/12911127/], [web: https://steamdb.info/patchnotes/13301498], [web: https://steamdb.info/patchnotes/14021532], [web: https://steamdb.info/patchnotes/15513957], [web: https://steamdb.info/app/1592190/depots].

## 3. Live branch vs beta vs future hotfix

SteamDB's branch table is the guard against saying “the game updated” when only a test branch moved:

| Branch | Build | Updated | Meaning |
|---|---:|---|---|
| `public` | 16240753 | 2024-10-31 | live PC public build; game 1.744.58126 |
| `public_beta` | 10606174 | 2023-02-22 | labelled “patch 03”; beta branch, no confirmed public release |
| `public_hotfix` | 27224932 | 2026-12-08 | hotfix/testing branch; not the live public branch |

[web: https://steamdb.info/app/1592190/depots]

Rules for agents:
- A build ID on `public_hotfix` or `public_beta` is not evidence that players received that build.
- Check the branch, then the local `Latest.log`/`globalgamemanagers` if available.
- A new SDK release date does not itself prove a game update. SDK 1.2.1 shipped 2026-12-08, while the public game branch remained the 2024-10-31 hotfix at handoff.

## 4. What each public patch changed for modding

These summaries are limited to facts stated in the official announcement or SDK release notes; press-reported items are labelled as such and are not attributed to Stress Level Zero's notes. They are not full patch notes; follow the links for all changes.

### Patch #1 — 2022-10-20

Pre-SDK-era fixes: ammo-pouch/gun magazine conflict, volumetric corruption, controller device IDs, devtools spawnable access, progression/level selection, Hub/level trigger fixes, UI/UX. Modding-relevant: **“Bonelab version added to log”** — the version string agents now use for diagnosis began appearing in logs here. [web: https://changelog.gg/games/bonelab-1592190/updates/2022-10-20-patch-1-4fe5]

### Patch #2 — 2022-11-21

Interaction tuning, controller tracking improvements, save/inventory persistence, keycards, unlockable avatar/guns/melee/props, level reworks, PCVR variable-rate shading/radial density mask. No Marrow SDK release note tied to this patch. [web: https://changelog.gg/games/bonelab-1592190/updates/2022-11-21-patch-2-ac82]

### Patch #3 — only a public beta branch

No official Steam announcement is in the public news feed; changelog.gg lists eight updates and none is Patch 3. SteamDB records a `public_beta` branch described as “patch 03” at build 10606174, updated 2023-02-22. The community wiki page is a title-only stub with no date or notes. Do not describe Patch 3 as a shipped release or use it as a version boundary without further evidence. `[UNVERIFIED]` for contents; `[INFERENCE]` that it remained a beta branch.

### Patch #4 — 2024-06-07

The “18 months of core development” update. Official highlights:

- **SDK 0.6.0, shipped one day earlier (2024-06-06):** new zones (`Zone`, `ZoneLink`, `ZoneEvents`, `ZoneLoadLevel`, zone ambience/music/chunk loader), `ZoneCuller`/`SceneChunk`, `DataCard` (`BoneTag`, `MonoDisc`), pallet dependencies, `CrateSpawner` replacing `SpawnableCratePlacer`, preview meshes, AssetWarehouse reload, Unity 2021.3.16f1, URP/dependency update. [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/0.6.0]
- **Level-authoring features:** dynamically loaded Spawner Preview Meshes, zone rebuild, spawnable placement from the BONELAB pallet, spawn-gun sorting/filtering. [web: https://changelog.gg/games/bonelab-1592190/updates/2024-06-07-patch-4-42dd]
- **Platform/content:** player-rig improvements, mod.io subscription downloads in-game, broad performance/material work. [web: https://changelog.gg/games/bonelab-1592190/updates/2024-06-07-patch-4-42dd]

Press-reported platform work, not stated in the official notes: **Quest 3 enhancements** such as improved anisotropic filtering and foveated rendering. [web: https://www.roadtovr.com/bonelab-update-quest-3-enhancements/]

This is the boundary for the modern zone/crate/pallet authoring model. Claims about `CrateSpawner`, DataCards, or the rebuilt zone system do not apply to launch/Patch 1/2-era content without checking compatibility.

### Patch #5 — 2024-07-18

SDK **1.1.0** shipped the same day. Modding-relevant additions:

- **Impact Properties + `SurfaceDataCard`:** surfaces define impact effects and can recommend a physics material.
- **ZoneAggro:** spawned enemies in a zone are alerted to the player.
- **SpawnForce:** CrateSpawner decorator applies linear/angular velocity at spawn.
- **GridWalls / Grid Mats / GlowMats** in the Backlot; material cleanup across the game. [web: https://changelog.gg/games/bonelab-1592190/updates/2024-07-18-patch-5-1a94]
- **Avatar Surface Data:** option to set a `SurfaceDataCard` for avatars. [web: https://changelog.gg/games/bonelab-1592190/updates/2024-07-18-patch-5-1a94]
- **Mod.io Connect** auto-fills the connect URL/code; side-loaded repository JSON no longer requires the `types` dictionary. [web: https://changelog.gg/games/bonelab-1592190/updates/2024-07-18-patch-5-1a94]
- **RigManager scripts moved from Bonelab to Marrow**; player-rig arm twist now factors wrist neutral/range. [web: https://changelog.gg/games/bonelab-1592190/updates/2024-07-18-patch-5-1a94]
- SDK release note also adds `SurfaceDataPainter` and experimental Level Utilities (reflection/light probes, volumetrics). [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/1.1.0]

### Patch #6 — 2024-08-27

SDK **1.2.0** shipped the same day. Modding-relevant additions:

- **Circuitry system**: Add, Multiply, Remap, Value, FlipFlop, Xor and related nodes; circuits can be triggered from zones/tagged entities.
- **Fixtures**: buttons (1x/1.5x/2x/3x), lever, slider, switch, airlock door; fixture poses for start states.
- **EntityPose** DataCard for posing entities with circuit fixtures.
- **Asset Warehouse drag-and-drop** of spawnables/fixtures into the scene; fixtures have linked static/spawnable sides.
- **First pass of the new Plug & Socket system** (preparation for a general socket system); impact-properties manager removed.
- Avatar/bodylog favorites fix, spectator skybox fix, VFX/spawn-despawn optimization, recycle callbacks for pooled VFX.
- Patch notes state the remaining content-wide Impact Properties rollout is planned for **Patch 7** (not shipped at this handoff). [web: https://changelog.gg/games/bonelab-1592190/updates/2024-08-27-patch-6-58d3] [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/1.2.0]

The circuit/fixture authoring model belongs to Patch 6 / SDK 1.2.0+. Docs 13 and 31 assume this era.

### Hotfix — 2024-10-31

Controller-tracking fix for a SteamVR 2.8 / OpenXR-SteamVR runtime regression; OculusXR unaffected. This is the current live public branch/build 16240753, game 1.744.58126. It is not a new content patch. [web: https://changelog.gg/games/bonelab-1592190/updates/2024-10-31-hotfix-controller-tracking-7eb9]

## 5. SDK releases vs game updates

| SDK | Release date | Game pairing | SDK + paired-update highlights († = game/Backlot source, not in the SDK release body) |
|---|---|---|---|
| 0.6.0 | 2024-06-06 | Patch #4, one day later | Zones, zone links/items, chunk/culler, DataCards, pallet dependencies, CrateSpawner, Unity 2021.3.16f1, URP updates |
| 1.1.0 | 2024-07-18 | Patch #5, same day | ImpactProperties/SurfaceDataCard, ZoneAggro, SpawnForce, SurfaceDataPainter; GridWalls† and RigManager move† |
| 1.2.0 | 2024-08-27 | Patch #6, same day | Circuits, fixtures, EntityPose, warehouse drag/drop; first Plug&Socket pass† and VFX changes† |
| 1.2.1 | 2026-12-08 | **no live game update** | UltEvents 3, field access/helpers/data holders, security fixes, `assetwarehouse.load/reload` fixes |

Sources: SDK features — [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/0.6.0] [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/1.1.0] [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/1.2.0] [web: https://github.com/StressLevelZero/MarrowSDK/releases/tag/1.2.1]. Game/Backlot-only † items — [web: https://changelog.gg/games/bonelab-1592190/updates/2024-07-18-patch-5-1a94] [web: https://changelog.gg/games/bonelab-1592190/updates/2024-08-27-patch-6-58d3].

Caveats:
- The 1.1.0 pairing is explicit in the Patch 5 announcement, which names “Marrow SDK 1.1.0”; the 0.6.0 and 1.2.0 version pairings are date-only and `[INFERENCE]`. None of these is an official SLZ “SDK X = Game Patch Y” table.
- SDK 1.2.1 landing on the same day as a `public_hotfix` branch update is not proof that players received 1.2.1-compatible content. The live public branch remained 16240753.
- Patch names are marketing labels, not semantic versions. Do not sort them as semver or infer that every integer had a release.

## 6. Topic-to-update applicability matrix

Use this as a starting point, then verify the specific claim. “Related” does not mean every detail in the doc was introduced by that patch.

| KB topic | Version boundary to check | Why |
|---|---|---|
| `01-ecosystem-and-setup.md` | all | Version pins and current live build |
| `02-warehouse-crates-pallets.md` | SDK 0.6.0+ | DataCards, pallet dependencies, CrateSpawner |
| `03-runtime-systems.md` | Patch 4 / SDK 0.6.0 for zones; Patch 5/6 for additions | Zone rebuild; ZoneAggro; circuits/fixtures |
| `04-editor-build-backlot.md` | SDK 0.6.0, 1.1.0, 1.2.0 | Editor tooling and validation changed across all three |
| `05-extended-sdk.md` | Patch 2/6 forks | Extended fork targets and dummy coverage |
| `13-level-authoring-deep.md` | Patch 4 zones; Patch 5 fixtures/impact; Patch 6 circuits | Level-authoring model |
| `18-npc-creation.md` | Patch 4 rig; Patch 5 ZoneAggro | Player/NPC rig and enemy alerting |
| `23-quest-build-performance.md` | Patch 4 Quest 3 era; SDK 0.6.0 Unity/URP | Platform/perf reset |
| `24-shaders-materials-urp.md` | SDK 0.6.0 URP update; Patch 5 material cleanup | URP/version and consolidated materials |
| `25-labfusion-multiplayer.md` | Patch 6 only (Fusion 1.14.3) | Fusion pin; do not assume future patch compatibility |
| `29-weapon-attachments-ammo.md` | Patch 4 recoil; Patch 5 impacts; Patch 6 socket prep | Weapon/impact changes |
| `31-level-scripting-and-game-modes.md` | Patch 6 / SDK 1.2.0 | Circuits, fixtures, EntityPose |
| `32-audio-and-vfx.md` | Patch 5/6 | Impact properties, VFX/spawn changes |
| `33`–`35` avatar docs | Patch 5 avatar surface data; Patch 6 avatar fixes | Avatar authoring/runtime/performance era |

All matrix rows are `[INFERENCE]` mappings from the dated patch/SDK notes to doc scope; they are not claims that every sentence in the doc was introduced by that update.

## 7. What not to infer

- **Do not infer a game version from an old build ID.** Only the live `16240753 → 1.744.58126` mapping is observed; historical version strings are not published.
- **Do not treat the `public_hotfix` branch as a release.** Check SteamDB branch + live log.
- **Do not call Patch 3 a public release.** It is a beta branch with no official announcement.
- **Do not use date-only proximity for SDK/game pairing when release notes disagree.** The same-day pairs are strong; older claims are weaker.
- **Do not assume SDK 1.2.1 behavior in the live game.** The public game branch predates it.
- **Do not copy full patch notes.** Summarize and link; the announcement is the authority.

## 8. Maintenance procedure

When a game or SDK update appears:

1. Record the source date, branch, build ID, and game version (from Steam/SteamDB and `Latest.log`/`globalgamemanagers`).
2. Add a row to §2; add a build-only/branch row if it is not a numbered patch.
3. Check the SDK release/tag date and release notes; add or update §5.
4. For each affected topic, update the `applies_to`/`last_verified` fields and add a delta note to the owning doc.
5. Re-run `09-api-index/generate_sdk_index.py` if the SDK source changed; update the delta/API index.
6. Re-run the avatar/level corpus scans only if the installed content changed; record the new count/date.
7. Update `01-ecosystem-and-setup.md` if the live build/version or supported stack changed.
8. Run the citation/independent verification/privacy gates before publishing.

## Gotchas

- Changelog.gg lists 8 updates; its “Latest update 20 May 2026” is site metadata, not a BONELAB release. Do not cite it as a game update.
- Patch 4’s press coverage called it the first major update in more than a year; the official notes say “18 months of core development.” That gap is consistent with the Patch 3 beta branch, not a shipped Patch 3. [web: https://www.roadtovr.com/bonelab-update-quest-3-enhancements/]
- The 2024-08-29 build 15513957 appears after Patch 6 with no official note; it may be a small build, but do not invent content.
- A `public_hotfix` build on 2026-12-08 is not a Patch 7. Patch 7 is only a forward-looking statement in the Patch 6 notes.
- Steam news dates are publication dates; SteamDB build timestamps can differ by hours. Use the date shown, not a local timezone conversion.
- Historical build IDs are sparse: Patch 4's build ID did not expose in the sources used here. Leave it unknown rather than guessing.

## Verification notes

- Fetched Steam's `ISteamNews/GetNewsForApp` feed for app `1592190` and matched titles/dates/URLs for Patch 1/2/4/5/6 and the hotfix.
- Cross-checked changelog.gg's update index: 8 entries, no Patch 3.
- Read SteamDB app/depot pages: release date 2022-09-29; `public` build 16240753; `public_beta` “patch 03” build 10606174; `public_hotfix` build 27224932.
- Read SteamDB patch pages for builds 9764158 (Patch 1), 9979078 (Patch 2), 13970975 (Patch 5), 15443078 (Patch 6), and 16240753 (hotfix).
- Read Road to VR's 2024-06-07 Patch 4 article; its “first major update” framing and Quest 3 details are press-reported and are labelled as such, not attributed to the Steam notes.
- Cross-checked the live game version with `01` and the local install log; no Unity/game launch was performed for this doc.
- No game assets, binaries, or full patch-note copies are included.

## Open questions

- Exact game version strings for Patch 1/2/3/4/5/6 builds: not published in the sources found. `[UNVERIFIED]`
- Patch 4's Steam build ID: not recorded in the sources used here. `[UNVERIFIED]`
- Whether the 2024-08-29 build 15513957 was a public hotfix or an internal/test build. `[UNVERIFIED]`
- Whether the 2023-02-22 `public_beta` “patch 03” content ever shipped in Patch 4 or was discarded. `[UNVERIFIED]`
- What the 2026-12-08 `public_hotfix` branch contains and whether it will become a public update. `[UNVERIFIED]`
