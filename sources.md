# Sources — BONELAB Marrow ecosystem

All URLs were fetched on **2026-12-10** unless noted. Reliability key:

- **Primary** — first-party (SLZ, package registry, project source, vendor docs).
- **Secondary** — community documentation or reporting that summarizes first-party facts.
- **Stale** — accurate when written but superseded by a newer release/patch.
- **Unverified** — could not be fetched or confirmed.

## Official Stress Level Zero

### MarrowSDK repository — primary
`https://github.com/StressLevelZero/MarrowSDK`

Source, issue tracker, releases and changelog for the official SDK. Checked via GitHub API: last push **2026-12-09T03:18Z**, not archived, default branch `main`; release **1.2.1 published 2026-12-08T23:58Z**, preceded by 1.2.0 (2024-08-27) and 1.1.0 (2024-07-18). The README only redirects to the wiki; the changelog is the authoritative 1.2.1 note (UltEvents 3 upgrade, security fix, console command fixes, SampleScene GUID fix).

### MarrowSDK wiki (canonical manual) — primary, current
`https://github.com/StressLevelZero/MarrowSDK/wiki` (local clone: `C:\Users\<USER>\marrow-research\online\MarrowSDK.wiki`, 30 pages)

The official written setup and authoring manual. Used pages:

- `ProjectSetup.md` — Unity 2021.3.16f1, required modules, 3D Built-in template, SLZ scoped registry name/URL/scopes, My Registries install, "three SLZ packages", Backlot install. Last clone commit **2026-12-09** ("Updated Spawnables"), so this is post-1.2.1.
- `Home.md` — Getting Started auto-detection, Game Install Locator, External BONELAB Content Pallet.
- `PalletsAndCrates.md` — Create Pallet+, Pallet Title/Author, Create Level Crate, default scene contents, crate/datacard types.
- `Levels.md` — level anatomy, Player Marker, custom scene vs template.
- `BuildPallet.md` — Pack Pallet → Pack for PC/Quest, in-editor install button, `Author.PalletName` output, LocalLow `MODS` path, in-game Levels menu.
- `ModRepositories.md` — `repositories.txt`, WebSocket console, Developer Mode.
- `SharingPackedContent.md` — zip the `Author.PalletName` folder for mod.io distribution.

### Marrow Backlot repository — primary, stale
`https://github.com/StressLevelZero/MarrowBacklot`

Asset-only companion package. GitHub API: last push **2024-08-27T19:08Z**, release **1.2.0 published 2024-08-27T18:37Z**; no release since. The local package cache confirms the package contains only `Assets` (Circuits, CommonAssets, Grid).

### SLZ package registry — primary, live
`https://registry.stresslevelzero.com/com.stresslevelzero.marrow.sdk`
`https://registry.stresslevelzero.com/com.stresslevelzero.marrow.backlot`

Served JSON, checked 2026-12-10:

- SDK versions 1.2.1 and 1.2.0; Unity `2021.3`, `unityRelease` `16f1`; dependencies include SLZ's URP fork `com.unity.render-pipelines.universal 8148.0.7-4`, Addressables 1.21.12, static-batching 1.0.1; tarball for 1.2.1 hosted on the GitHub release.
- Backlot version 1.2.0 only (plus older 1.1.0); depends on `com.stresslevelzero.marrow.sdk` **1.2.0** exactly; tarball on the Backlot GitHub release.
- Confirms the registry, not the wiki, is the source of truth for what a new project gets today.

### Marrow Forklift distribution model — primary (SDK source + live repository)
`Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/*.cs`, `SLZ.Marrow.Forklift.ModRepositoryWorkflow`,
`ModDownloader`, `ModTargetResolver`, and `PalletManifest` in SDK 1.2.0/1.2.1; the same surface is
mirrored by the Extended SDK facsimiles and readable in `Il2CppSLZ.Marrow.dll` (1.744.58126).

`https://mods.stresslevelzero.com/repository.json` — official repository, fetched **2026-12-12**
(2,379 bytes, `version: 2`, two listings: `SLZ.DuckSeason` and `SLZ.HoverJunkers`, with `pc` and
`oculus-quest` target keys).

`https://mods.stresslevelzero.com/SLZ.HoverJunkers.Patch04/SLZ.HoverJunkers.Patch04.PC.zip` —
checked **2026-12-12** by HTTP range request (45,538,395 bytes, 17 entries, single top-level
`SLZ.HoverJunkers/`). Only `pallet.json` identity fields were read; the zip is not redistributed.

### mod.io REST API — primary, current
`https://docs.mod.io/restapiref/` — fetched **2026-12-12**. Documents the `modfile` object and the
`binary_url` caveat: when the game requires API-initiated downloads, `binary_url` carries a
verification hash and must not be cached or reused. `gameId`/`modId`/`modfileId` are the ids
`ModIOModTarget` stores. Store-side upload/review workflow is not documented here and stays
`[UNVERIFIED]`.

### BONELAB — official store/news — primary
`https://store.steampowered.com/app/1592190/`
`https://steamcommunity.com/games/1592190/announcements/detail/4182232471524699595` (Patch #6, 2024-08-27)

First-party announcement for Patch 6 (circuits, fixtures, SDK changes). Steam news API (`ISteamNews/GetNewsForApp?appid=1592190`) returns no item newer than **"Hotfix - controller tracking" (2024-10-31)**; the item before it is Patch #6 (2024-08-27). No BONELAB announcement after 2024-10-31 in the feed.

## BONELAB build/version tracking — secondary

### SteamDB — secondary
`https://steamdb.info/app/1592190/patchnotes/`
`https://steamdb.info/patchnotes/15443078/` (Patch #6, build 15443078, 2024-08-27)
`https://steamdb.info/patchnotes/16240753/` (build 16240753, 2024-10-31, no notes)

Shows the latest recorded build **16240753** (2024-10-31). `https://steamdb.info/patchnotes/15513957` (2024-08-29) returned HTTP 403 bot protection and was not used. SteamDB tracks build IDs, not the in-game version string, so it cannot by itself prove `1.744.58126` ↔ Patch 6.

### Changelog.gg — secondary
`https://changelog.gg/games/bonelab-1592190/updates`

Mirrors the same eight Steam posts with dates; latest entry "Hotfix - controller tracking", 2024-10-31. Used only to confirm no post-2024 update.

### BONEWORKS Wiki — secondary, stale
`https://boneworks.fandom.com/wiki/Patch_6`

Community summary of Patch 6 notes (circuits, fixtures, SDK drag-and-drop, bug fixes). Content matches the Steam announcement; no build/version mapping.

### Fusion wiki (Patch 6 statement) — secondary
`https://github.com/Lakatrazz/BONELAB-Fusion/wiki`

States installation requires **BONELAB Patch #6**, "currently the default version on all platforms", and that the mod will not work after a game update until updated. This is the strongest current statement that Patch 6 is still the live build; used to support the `1.744.58126` mapping `[INFERENCE]`.

## Extended Marrow SDK (community)

### `notnotnotswipez/MarrowSDKExt` — primary for Extended package
`https://github.com/notnotnotswipez/MarrowSDKExt`

Maintained SDK fork installed by git URL (`com.stresslevelzero.marrow.sdk.extended`). GitHub API: last push **2026-12-09T01:40Z**; commit `4e67145` titled "1.2.1" on **2026-12-09T01:39Z** (local clone confirms). `package.json` version **1.2.1**, Unity 2021.3, same dependency set as official SDK. Local source contains UltEvents **3.0.6** (`Scripts/UltEvents/AssemblyInfo.cs:13`), matching official 1.2.1.

### `notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED` — primary install guide
`https://github.com/notnotnotswipez/Marrow-ExtendedSDK-MAINTAINED`

Dummy-script repo dropped into `Assets`. Last commit **2026-07-24T08:31Z** (merge PR #16); README documents the exact install order, the "do not install SLZ SDK/Backlot" warning, Backlot Standalone requirement, duplicate-type errors, git safe-directory fix, and the `catalog.json`/missing-build-modules failure. This is the most accurate Extended setup source; the repo itself is not a UPM package.

### `meowsandstuff/Marrow-ExtendedSDK` — primary, archived
`https://github.com/meowsandstuff/Marrow-ExtendedSDK`

Original community extension. GitHub API: **archived**, last push 2024-01-01; local clone last commit **2023-09-10**. README documents the original install (Custom-RenderPipelineCore, Custom-URP#Bonelab, `Kairus101/MarrowSDKExt`) and the "dummy scripts only" disclaimer. Kept only for provenance; do not install.

### `notnotnotswipez/Marrow-ExtendedSDK-PATCH-2` — primary, stale
`https://github.com/notnotnotswipez/Marrow-ExtendedSDK-PATCH-2`

Fork with fixed Patch 2 scripts and PuppetMaster dummies. Last commit **2024-03-07/08**. README explicitly targets Patch 2 and warns about NPC script conflicts. Superseded by MAINTAINED.

### `volx64/Marrow-ExtendedSDK-Labworks` — primary, stale
`https://github.com/volx64/Marrow-ExtendedSDK-Labworks`

Labworks fork with a `#patch6` branch. Last commit **2024-08-27**, message "Update to Patch 6 (Mainly VoidLogic changes and newer plugins)". README calls it a temporary stand-in "until Swipez updates his"; not the recommended path.

### `EvroDeveloper/Marrow-Backlot-Standalone` — primary
`https://github.com/EvroDeveloper/Marrow-Backlot-Standalone`

Asset package (`com.stresslevelzero.marrow.backlot`, version 1.2.0, display "Marrow Backlot Standalone") for use with Extended. Last commit **2024-08-27**. README is a one-line git-URL install. Same package name as official Backlot but maintained separately.

### `Kairus101/MarrowSDKExt` — stale
`https://github.com/Kairus101/MarrowSDKExt`

Original git-URL package referenced by the 2023 Extended README. Last push **2023-01-27**. Replaced by the notnotnotswipez fork; don't use.

### Marrow NPC Toolkit (`Vergil333/marrow-npc-toolkit`) — primary, experimental
`https://github.com/Vergil333/marrow-npc-toolkit`

Unofficial Unity authoring toolkit for turning a Humanoid Marrow Avatar into a Patch 6 native-style NPC. Downloaded 2026-12-10; version **0.5.0-preview.1** (2026-08-31). Two packages: `com.vergil333.marrow-npc-toolkit` (core) and `...patch6` (declaration provider). Requires official Marrow SDK **1.2.0**, Unity 2021.3.16f1, Patch 6; explicitly **does not support the maintained Extended SDK**. Ships docs for installation, compatibility, known issues, architecture, native-provider contract, pallet packing, and spawnable-crate preparation. Only **Eve** completed the live runtime matrix; hostile pursuit is unreliable, gaze can initialize wrong, and Windows runtime proof is pending. It does not ship game/prefab/animation inputs.

### `Oragani/NPCSDK` — secondary, stale
`https://github.com/Oragani/NPCSDK`

Small README-only helper for NPC creation on top of `Marrow-ExtendedSDK-PATCH-2`; requires the PATCH-2 folder named `Marrow-ExtendedSDK-PATCH-2-main` and links to an external Google Doc guide. No source code in the repo. Useful only as historical context; do not build a new workflow on it.

### Vanilla NPC prefab evidence (local, read-only)
`N:\<BONELAB_INSTALL>\BONELAB_Steam_Windows64_Data\StreamingAssets\aa\StandaloneWindows64\bonelabcontent_spawnables_assets_spawnable\{nullbody,ford,nullbodyagent}.bundle`

Shipped UnityFS bundles containing the vanilla humanoid NPC prefabs. Parsed read-only with UnityPy 1.25.4 to produce the hierarchy and component counts in `18-npc-creation.md`. Barcodes for the same NPCs come from `...\StandaloneWindows64\SLZ.BONELAB.Content.pallet.json`.

## Runtime modding

### MelonLoader — primary
`https://github.com/LavaGang/MelonLoader`
`https://melonwiki.xyz/`

Loader source, releases, install and requirements. GitHub API releases: **v0.7.3 on 2026-05-14**, v0.7.2 on **2026-03-03**, v0.7.1 on 2025-06-21. Wiki documents installer/manual install, .NET 6 desktop runtime requirement for IL2CPP, `--no-mods`, log location. Folder constants verified in source: `https://github.com/LavaGang/MelonLoader/blob/master/MelonLoader/Utils/MelonEnvironment.cs` (`Mods`, `Plugins`, `UserLibs`, `UserData`, `MelonLoader/Logs`, `MelonLoader/Il2CppAssemblies`).

### BoneLib — primary
`https://github.com/yowchap/BoneLib`
`https://github.com/yowchap/BoneLib/wiki` (Home last edited 2025-12-24)
`https://thunderstore.io/c/bonelab/p/bonelib/BoneLib`
`https://thunderstore.io/c/bonelab/p/bonelib/BoneLib/versions`

Runtime API mod. GitHub release **v3.2.2 on 2026-08-13** (API push same timestamp); Thunderstore lists 3.2.2 (2026-08-13), 3.2.1 (2026-01-21), 3.1.4 (2025-12-22), and declares MelonLoader **0.6.6+** as its only dependency. README covers features, `UserData\MelonPreferences.cfg`, and `BONELAB_DIR` for compilation.

### LabFusion — primary
`https://github.com/Lakatrazz/BONELAB-Fusion`
`https://github.com/Lakatrazz/BONELAB-Fusion/wiki`
`https://thunderstore.io/c/bonelab/p/Lakatrazz/Fusion`

Multiplayer mod. Note: `https://github.com/LavaGang/LabFusion` is **404** — the real repository is Lakatrazz's. GitHub release **v1.14.3 on 2026-10-24**; repo last push 2026-11-07. Wiki pins Patch #6 and documents MelonLoader 0.6.6+, Steam requirement, mod.io Fusion Content/Cosmetics.

## Community guides (mod.io) — secondary

### "How to install the extended marrow sdk - Tutorial" — Sacapuntas_
`https://mod.io/g/bonelab/r/how-to-install-the-extended-marrow-sdk-tutorial`
Published **2026-01-24**, last updated ~2026-10. Two cases (existing SDK project vs clean project), removal of official SDK/Backlot, git URL, zip extraction. **Contains one wrong instruction**: step 4 of Case 2 says "use 3d URP"; the SLZ wiki and Extended README require the Built-in 3D template. Reliability otherwise good for ordering.

### "How to set up both Marrow SDK and Marrow Extended SDK?" — RobearTheModder
`https://mod.io/g/bonelab/r/how-to-set-up-both-marrow-sdk-and-marrow-extended-sdk`
Published **2026-03-24**. Short checklist; says to install the default Marrow SDK *before* Extended, which conflicts with the maintained README's "do not install the SLZ SDK" rule. Useful only as a cross-check that the git URL and zip are the two halves; prefer the README.

### "How to get BONELAB mods + code mods on PCVR (PATCH 6)" — InfinityDJ
`https://mod.io/g/bonelab/r/how-to-get-bonelab-mods-code-mods-on-pcvr-up-to-10-easy-steps`
Published **2025-05-05**. Explains the two ecosystems: mod.io content mods installed in-game vs MelonLoader code mods from Thunderstore; covers BoneLib DLL placement and BoneMenu confirmation. Patch 6-specific.

### "How to Get Fusion & CodeMods in BONELAB (STEAM ONLY)" — MemorizeGM
`https://mod.io/g/bonelab/r/how-to-get-fusion-codemods-in-bonelab-steam-only`
Published **2026-08-18**. Current step-by-step for MelonLoader → BoneLib → Fusion, including Steam "Browse local files", installer, Mods DLL copy, first launch, Fusion login. Consistent with the first-party wiki. Its Fusion link points at an unofficial fork release (0.2.1), not Lakatrazz's repo — use Thunderstore/Lakatrazz instead.

## NPC cloning and reskin sources (local, read-only)

### Donor NPC bundles — primary (local asset data)
`<BONELAB_INSTALL>\BONELAB_Steam_Windows64_Data\StreamingAssets\aa\StandaloneWindows64\bonelabcontent_spawnables_assets_spawnable\{nullbody,ford,nullbodyagent}.bundle`

Shipped UnityFS bundles for the vanilla humanoid NPCs. Parsed read-only with UnityPy 1.25.4 type-trees (no asset extraction, install untouched) for the GameObject/Transform/renderer counts, the 17-muscle order and per-muscle `props`, `SkinnedBoneRebind` bone arrays, and the audio/face inventory in `39`/`40`. Barcodes come from the sibling `SLZ.BONELAB.Content.pallet.json`. The bundles are not redistributed.

### BoneLib spawn and asset APIs — primary
BoneLib 3.1.4 decompile (`bone-HelperMethods.cs`, `Hooking`, `Page`, `Player`): `HelperMethods.SpawnCrate`, `LoadEmbeddedAssetBundle`, `LoadPersistentAsset`, `Hooking.OnWarehouseReady`, `Page.Root.CreateFunction`, `Player.HandsExist`/`RightHand`. Repo `https://github.com/yowchap/BoneLib` tracks 3.2.2; APK/DLL surface checked 2026-12-12. Used for the spawn/registration routes in doc 39 §5.

### Extended NPC scripts and the NPC toolkit — primary/secondary
`%USERPROFILE%\marrow-research\extended\MarrowSDKExt` (and MAINTAINED/PATCH-2): dummy/facsimile
scripts for `AIBrain`, `BehaviourBaseNav`, `BaseEnemyConfig`, `SpawnAISettings`, `NPCFaceAudio`,
`SkinnedBoneRebind`, `SubBehaviourSfx`, `SubBehaviourFaceanim`; bodies are stubs. The lab tool
`marrow-research/online/npc/marrow-npc-toolkit` (`NativeBehaviourValidation.cs`,
`NativeInteractionPass.cs`) supplies the `dontClearBaseConfig` writer/validator evidence. Neither
tree is redistributed.

## Local artifacts (this machine)

- `C:\Users\<USER>\Bonerlabs\ProjectSettings\ProjectVersion.txt` — `2022.3.22f1` (not the required 2021.3.16f1).
- `C:\Users\<USER>\Bonerlabs\Packages\manifest.json` — SDK 1.2.0, Backlot 1.2.0, and the SLZ scoped registry with the three scopes; `packages-lock.json` resolves `com.stresslevelzero.static-batching` 1.0.1.
- `C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.sdk@1.2.0` — SDK source used for exact API/constant citations (`SDK_VERSION`, `RUNTIME_MODS_DIRECTORY_NAME`, `BUILT_PALLETS_NAME`, hollowed methods, pack UI, preferences path, `ModBuilder`).
- `C:\Users\<USER>\Bonerlabs\Library\PackageCache\com.stresslevelzero.marrow.backlot@1.2.0\Assets` — confirms Backlot is assets only (Circuits, CommonAssets, Grid).
- `N:\<BONELAB_INSTALL>\MelonLoader\Latest.log` — `MelonLoader v0.7.2`, `Game Version: 1.744.58126`, Unity 2021.3.16f1, BoneLib 3.1.4, LabFusion 1.14.3; base path recorded as `O:\<OLD_INSTALL>\BONELAB`.
- `N:\<BONELAB_INSTALL>\BONELAB_Steam_Windows64_Data\globalgamemanagers` — baked string `1.744.58126`.
- `N:\<BONELAB_INSTALL>\Mods` — BoneLib.dll, LabFusion.dll, MThreadFBT.dll, RagdollPlayer.dll, RagdollView.dll; `UserLibs` empty.
- `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies\Assembly-CSharp.dll` — game interop assembly; a read-only `ilspycmd` decompile supplies the `RealisticEyeMovements.*` eye/head surface, the `PuppetMasta.BehaviourHead`/`SubBehaviourFaceanim` face types, and the jaw/face fields in `37-avatar-animation-and-face-tracking.md`. `LabFusion.dll` (same folder) supplies `LabFusion.Voice.JawFlapper`.
- `C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods` — downloaded/packed content mods (separate from code `Mods`).

## Unreachable / not usable

- `https://github.com/LavaGang/LabFusion` — HTTP 404 (wrong/renamed repo; use `Lakatrazz/BONELAB-Fusion`).
- `https://steamdb.info/patchnotes/15513957` — HTTP 403 / Cloudflare block; build 15513957 (2024-08-29) not analyzed.
- `https://store.steampowered.com/api/appdetails?appids=1592190` — not used; Steam's store API does not expose the in-game version string.
- No official SLZ page was found that maps build `16240753` or version `1.744.58126` to a named patch; the mapping in `01-ecosystem-and-setup.md` is marked `[INFERENCE]`.
