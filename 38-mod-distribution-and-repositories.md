---
title: Mod distribution, repositories, and install lifecycle
applies_to: Marrow SDK 1.2.0–1.2.1 authoring; BONELAB 1.744.58126 (Forklift runtime); mod.io API v1
confidence: high for SDK `Forklift.Model` and warehouse code; medium for game-side Forklift behavior (interop bodies are stubs); medium for store-side workflow
last_verified: 2026-12-12
---

# Mod distribution, repositories, and install lifecycle

This doc owns the **shipping** side of a Marrow mod: what the packer emits, how a mod repository is
shaped, how BONELAB discovers/installs/updates content, and what the manifest lifecycle means for
releases. Pallet/crate modeling is doc 02, editor windows are doc 04, the manifest/catalog **schemas**
are doc 10, the hand checklist is doc 07 §11, and Fusion content sync is doc 25. Link, don't re-derive.

## TL;DR

- Two delivery formats matter for content: **a folder/zip in `Mods/`** (`<Author>.<PalletName>/`) and a
  **Forklift repository** (JSON listing pointing at per-platform downloads, optionally mod.io-backed or
  driven by account subscriptions). Both end as the same folder on disk. Code mods are a separate DLL
  pipeline and are never part of a pallet.
- A repository is a `mod-repo#0` object store with `title`, `description`, and `mods[]` references;
  each `mod-listing#0` holds `barcode`, `title`, `description`, `author`, `version`, `thumbnailUrl`,
  and a `targets` map keyed by platform id (`pc`, `oculus-quest`) [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModListing.cs:19-51].
- Target types are `mod-target-downloadable#0` (`url`) and `mod-target-modio#0` (`gameId`, `modId`,
  `modfileId`) [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModIOModTarget.cs:14-30].
- Repositories are read from `repositories.txt`, **one URL per line**, in the game's persistent data
  directory (both documented paths are `Application.persistentDataPath` `[INFERENCE]`); dev mode
  adds/removes them live over the WebSocket console (`repo.add`, `repo.list`, `repo.del`)
  [wiki: ModRepositories.md] [wiki: DeveloperMode.md].
- The **manifest is not shipped metadata** — the game writes `<barcode>.manifest` beside the pallet
  folders (root of `Mods/`) after a successful catalog load, and re-derives `version` from `pallet.json`
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1437-1512]. Shipping your own
  manifest inside the zip does nothing except confuse diffs.
- Install identity is the **pallet barcode**, not the folder name, zip name, or repo listing title.
  Forklift refuses duplicate-barcode installs (`PalletCollisionException`, install-time `[INFERENCE]`), but
  the warehouse itself silently last-write-wins on `_palletRegistry[barcode]`
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:746-755].
- `PalletDependencies` is serialized on the `Pallet` asset only. `Pallet.Pack` never writes it, so a
  distributed pallet carries **no runtime dependency metadata** [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:172-225].

## 1. Channels: content vs code

| Channel | Artifact | Installed to | Who consumes it | Notes |
|---|---|---|---|---|
| Manual / store zip | `<Author>.<PalletName>/` folder (optionally zipped) | `<MODS>/` (PC: `LocalLow\Stress Level Zero\BONELAB\Mods`, Quest: `Android/data/com.StressLevelZero.BONELAB/files/Mods`) | `AssetWarehouse` scans `Mods/` | The baseline; works with no network, no account, no repo [wiki: BuildPallet.md]. |
| Forklift repository | `repository.json` + per-target zip URLs | same `Mods/` after download+extract | Mod browser UI → `ModDownloader` | Adds version/update display and per-platform selection [wiki: ModRepositories.md]. |
| mod.io (Forklift target or subscription) | `modfileId` resolved through the mod.io API | same `Mods/` | `ModDownloader` / `ModSubscriptionDownloader` | Repo targets are per-mod; account subscriptions auto-download. Store-side upload/review steps are `[UNVERIFIED]`; see §8. |
| Code mod (MelonLoader, incl. Thunderstore) | `*.dll` | `<BONELAB_INSTALL>/Mods` (+ refs in `UserLibs/`) | MelonLoader | Built/versioned/debugged separately; see docs 06 and 14. Wiki lists Thunderstore as a pallet host too [wiki: BuildPallet.md]. |

The two content channels are **not** exclusive: a pallet can be distributed as a raw zip and listed in a
repository pointing at that same zip. What changes is only who fetches it and whether the UI can tell
you a newer `version` exists.

## 2. What the packer produces (distribution view)

`Pack for PC` / `Pack for Quest` switch the active build target before building
[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:316-326]; the Addressables profile
variables, `DeduperTool.Dedupe`, and `ModBuilder.InstallMod` internals are owned by doc 04 §3–§4.2.
Install is a destructive replace: `ModBuilder.InstallMod` deletes the destination folder before copying
and never touches the sibling `.manifest`, so a failed new build can leave the old manifest version in
place until the next successful load [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/ModBuilder.cs:54-89].
The distribution contract is only:

- The leaf output folder is the **barcode** (`Author.PalletName`), e.g. under
  `<project>/BuiltPallets/<StandaloneWindows64|Android>/`; select that folder (not its contents) and zip
  it, so the archive has exactly one top-level directory [wiki: SharingPackedContent.md].
- Current SDK builds emit `<Barcode>.pallet.json`, `catalog_<Barcode>.json`,
  `catalog_<Barcode>.hash`, `<Barcode>_monoscripts.bundle`, and per-Addressables-group content
  subdirectories. `catalog_<Barcode>.json` and `.hash` are present in all 88 installed pallets;
  `<Barcode>_monoscripts.bundle` is emitted by current builds but is absent from the five legacy v1
  pallets on this machine (83/88), so treat it as expected, not guaranteed.
  `_unitybuiltinshaders.bundle` appears only when the pallet references built-in shaders; its absence is
  not a broken build [local: `<MODS>`, 88 pallet folders, scanned 2026-12-12].
- Dedupe folds duplicate assets into a `Deduped` Addressables group (optional `StripOptions` for models
  and partial animations) for the pallet being built; it runs per pallet, so there is no cross-pallet
  dedupe [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/DeduperTool.cs:16,23].
- Version/SDK stamping and barcode generation are §10; hand-install semantics are doc 04 §4.2.

Real shipped example (official SLZ repository, `SLZ.HoverJunkers`, PC target, 45.5 MB, 17 entries)
[web: https://mods.stresslevelzero.com/SLZ.HoverJunkers.Patch04/SLZ.HoverJunkers.Patch04.PC.zip, accessed 2026-12-12]:

```text
SLZ.HoverJunkers/
  SLZ.HoverJunkers.pallet.json
  SLZ.HoverJunkers_monoscripts.bundle
  catalog_SLZ.HoverJunkers.json
  catalog_SLZ.HoverJunkers.hash
  hoverjunkers_avatars_assets_avatar/{femalepilot,gunther,lonewolf,malepilot,robotpilot}.bundle
  hoverjunkers_avatars_assets_previewmesh/{...}.bundle
```

Points that matter:

- The zip's single top-level directory is the barcode; the URL path segment (`...Patch04/`) is unrelated
  to the folder name. Inside the pallet JSON: `barcode: SLZ.HoverJunkers`, `version: 0.0.1`,
  `sdkVersion: 0.6.0` — matching the listing's `version` [web: same zip, `SLZ.HoverJunkers.pallet.json`, accessed 2026-12-12].
  A very old `sdkVersion` still installs and loads; compatibility is not enforced at load (§10).
- Content bundles are grouped per Addressables group into subdirectories; the file set above is what a
  current build emits (see the conditional `_monoscripts.bundle` caveat).

## 3. Forklift model: distribution reading

Five `[Serializable]` `IPackable` types in `SLZ.Marrow.Forklift.Model` serialize through `SLZ.Serialize`
into the same v2 object store as pallets; the envelope, per-type field tables, `Pack`/`Unpack` bodies,
and alias registry (`mod-repo#0`, `mod-listing#0`, `mod-target#0`, `mod-target-downloadable#0`,
`mod-target-modio#0`) are owned by doc 10 §2 (envelope), §2.1 (aliases), and §8 (fields)
[src: Scripts/SLZ.Marrow/SLZ.Marrow/ObjectStore+Marrow.cs:11]. What matters for distribution:

- Repository object key `mods` is an array of `mod-listing#0` refs; each listing keys **`barcode`**
  (install identity), **`version`** (string compared with the installed pallet's `version`), and
  **`targets`** (platform-id → target ref) [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModListing.cs:19-51].
  Target keys used by SLZ and honored by the game are `pc` and `oculus-quest`; case matters
  [wiki: ModRepositories.md] [web: https://mods.stresslevelzero.com/repository.json, accessed 2026-12-12].
- A target is exactly one of two concrete types: `mod-target-downloadable#0` with a `url`, or
  `mod-target-modio#0` with `gameId`/`modId`/`modfileId` (`long`)
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/DownloadableModTarget.cs:14-20]
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModIOModTarget.cs:14-32]. The `url` must serve a
  zip; there is no checksum/signature field, so integrity is whatever TLS plus the zip gives you
  `[INFERENCE]`. Pinning `modfileId` pins an exact mod.io upload.
- `ModListing.Repository` is a **weak** back-reference: a listing deserialized alone, or whose repo was
  collected, has `Repository == null` — do not key caches on it
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModListing.cs:53-77].
- An unknown `mod-target-*` type deserializes to **`null`**, because `ModTarget.Create` maps exactly the
  two subclasses [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModTarget.cs:29-40]; a typo gives a
  listing with a null target, not an error.
- mod.io's `download.binary_url` is **dynamic** — the API docs state the returned URL can contain a
  verification hash and must not be saved/reused
  [web: https://docs.mod.io/restapiref/, accessed 2026-12-12], consistent with the game re-querying the
  modfile by id at install time `[INFERENCE]`.

### 3.1 Live official repository

Abridged real repository (official SLZ repo, fetched live; first of two listings shown)
[web: https://mods.stresslevelzero.com/repository.json, accessed 2026-12-12]:

```json
{ "version": 2, "root": { "ref": "1", "type": "mod-repo#0" },
  "objects": {
    "1": { "title": "SLZ Mods", "description": "Official SLZ Mods",
           "mods": [ { "ref": "2", "type": "mod-listing#0" },
                     { "ref": "3", "type": "mod-listing#0" } ],
           "isa": { "type": "mod-repo#0" } },
    "2": { "barcode": "SLZ.DuckSeason", "title": "Duck Season", "author": "SLZ",
           "version": "0.0.1", "thumbnailUrl": "https://mods.stresslevelzero.com/…/thumbnail.png",
           "targets": { "oculus-quest": { "ref": "4", "type": "mod-target-downloadable#0" },
                        "pc":           { "ref": "5", "type": "mod-target-downloadable#0" } },
           "isa": { "type": "mod-listing#0" } },
    "4": { "url": "…/…Quest.zip", "isa": { "type": "mod-target-downloadable#0" } },
    "5": { "url": "…/…PC.zip",    "isa": { "type": "mod-target-downloadable#0" } } } }
```

Refs are file-order dependent: the second listing is `SLZ.HoverJunkers` at `ref 3` with targets
`ref 6` (Quest) / `ref 7` (PC). Observations that affect distribution:

- `thumbnailOverride` is **absent**, not `null`. `ModTarget.Pack` adds the key unconditionally
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModTarget.cs:18], so null may round-trip as `null`
  from SDK tooling; `Unpack` reads the key only if present
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModTarget.cs:21-27], so omitting it by hand is safe.
- `mods[]` order is arbitrary; nothing sorts it at load. UI sorting is the game's job
  [game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.UI_ModGroup › ModSorterLettersAndNumbersOnly].

## 4. Repository discovery: `repositories.txt` and dev mode

- File location is the game's persistent data path: PC
  `%appdata%\..\LocalLow\Stress Level Zero\BONELAB\repositories.txt`; Quest
  `Internal shared storage\Android\data\com.StressLevelZero.BONELAB\files\repositories.txt`
  [wiki: ModRepositories.md]. That is `Application.persistentDataPath` on both platforms, i.e. the parent
  of `Mods/` `[INFERENCE]` (matches `MarrowSDK.RuntimeModsPath = persistentDataPath/Mods`
  [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:78-92]).
- One URL per line [wiki: ModRepositories.md]. The workflow method that consumes it is
  `ModRepositoryWorkflow.FetchRepositoriesAsync(string parent)` and the reader is
  `ReadValidUrlsAsync(string repositoriesList)` returning `List<(int lineNumber, Uri url)>`
  [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/ModRepositoryWorkflow.cs:88-107]
  [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.Forklift.ModRepositoryWorkflow].
  Keeping the **line number** with each URI is deliberate: parse failures can be reported per line
  `[INFERENCE]`.
- The game contains the template string
  `# Put your mod repositories in here, separated by lines.`
  [local: `<BONELAB_INSTALL>/BONELAB_Steam_Windows64_Data/il2cpp_data/Metadata/global-metadata.dat`,
  string table, 1.744.58126]. Whether it is materialised as a starter `repositories.txt` on first run is
  `[UNVERIFIED]`, and whether `#` lines are skipped rather than parsed as failing URIs is also
  `[UNVERIFIED]` — delete lines instead of commenting them out.
- A built-in official repository is hardcoded: `_officialRepository` plus the literal
  `https://mods.stresslevelzero.com/repository.json`
  [local: `<BONELAB_INSTALL>/BONELAB_Steam_Windows64_Data/il2cpp_data/Metadata/global-metadata.dat`,
  string table, 1.744.58126] [game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.UI_ModGroup]. That URL is live
  and returns the two-mod repository in §3.1. Whether it is always merged with `repositories.txt` or is
  only a first-run default is `[UNVERIFIED]`.
- Dev mode (Mods → Settings) starts a **local** WebSocket server, `ws://127.0.0.1:50152/console` on PC or
  `ws://<quest-ip>:50152/console` on Quest, and does not contact an external service by itself. Repo
  commands: `repo.add`, `repo.del`, `repo.delete`, `repo.list` [wiki: DeveloperMode.md].
- `repo.add <url>` adds the repo in memory for that session and (per wiki) persists through the same
  `repositories.txt`; the wiki loop is add → main menu → reopen the mod menu to refresh
  [wiki: ModRepositories.md]. The "Moving repositories to deletion folder." string shows the game also
  relocates/removes repository files during its own cleanup
  [local: `<BONELAB_INSTALL>/BONELAB_Steam_Windows64_Data/il2cpp_data/Metadata/global-metadata.dat`,
  string table, 1.744.58126] — don't hold the file open in an editor while the game runs.
- Fetching is deliberately parallel-but-polite: `DownloadUtils.GroupUrlsByHost` buckets URIs per host and
  `LinearizeRoundRobin` interleaves them, so N repositories on one host do not fan out N at once
  [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/DownloadUtils.cs:8-26].

### 4.1 Failure behavior

| Failure | Type | Observable behavior |
|---|---|---|
| Line is not a valid URI | `FetchError` (`ErrorCode`, `ErrorDescription`, `Index`) | Recorded per line; the rest of the file still loads [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/FetchError.cs:6-51] |
| HTTP error / timeout / DNS | `FetchError(Exception, index)` | Same; the repo is dropped from the returned array `[INFERENCE]` |
| JSON parses but is not a repository | `TryParseRepository` returns `false` | Repo skipped, no exception surfaces to the caller [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/ModRepositoryWorkflow.cs:88-93] |
| Repository references a malformed pallet payload | `InvalidPalletDataException` | Caught by the install path, not the listing path [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/InvalidPalletDataException.cs:5-18] |
| Installed barcode already belongs to a different mod | `PalletCollisionException` (has `palletBarcode`, `installedModName`, `installedModID`, `downloadedModName`, `downloadedModID`) | Install refused; the UI reports it per-mod [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/PalletCollisionException.cs:5-32] |
| Download failed mid-way | `Result<TOk,TErr>` (`IsOk`/`IsErr`, `Ok`/`Err`) | Caller branches instead of catching `[ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/Result.cs:5-43]` |

`FetchRepositoriesAsync` returns `ModRepository[]`, i.e. successes only; the error list is consumed
internally for logging/UI `[INFERENCE]`. Practical rule: **one bad line in `repositories.txt` costs you
that line, not the file.**

## 5. Target selection

`ModTargetResolver` is the platform picker (both members exist in the shipped assembly):

- `SetModTargetPreferenceOrder(params string[] targetNames)` sets a private `_targetPreferenceOrder`
  [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/Model/ModTargetResolver.cs:6-13].
- `TrySelectModTarget<TModTarget>(ModListing mod, out string targetName, out TModTarget modTarget)` walks
  that order and returns the first target of the requested type; `targetName`/`modTarget` are `null`/`default`
  and the method returns `false` when nothing matches
  [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/Model/ModTargetResolver.cs:15-21].
- Both are confirmed by signature in `Il2CppSLZ.Marrow.dll`
  [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.Forklift.ModTargetResolver].

What that means for a repository author:

- Provide **both** `pc` and `oculus-quest` targets, or a platform will show "not available" for your mod
  `[INFERENCE]` from the resolver contract.
- Target *type* is filtered too: the mod browser asks for a concrete `TModTarget`, so a `mod-target-modio#0`
  and a `mod-target-downloadable#0` are not interchangeable under one key.
- Which order the game installs by default, and whether it falls back to a non-preferred target when the
  preferred one is missing, is inside IL2CPP bodies that the interop assembly does not expose — `[UNVERIFIED]`.

## 6. Download → install → manifest

`ModDownloader.DownloadMod(ModListing listing, ModTarget target, IProgress<FileDownloadProgress> progress,
CancellationToken)` returns `UniTask<Pallet>`
[ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/ModDownloader.cs:313-317]. The shipped
assembly exposes the same async state-machine fields (locals `5__2`–`5__22`), so the sequence is
game-side evidence, not only facsimile:

| Local | Type | What it implies |
|---|---|---|
| `downloadsDir`, `filePath`, `fileStream`, `httpClient`, `response`, `downloadStream`, `buffer`, `bytesRead`, `totalRead`, `filesize` | `string`, `string`, `FileStream`, `HttpClient`, `HttpResponseMessage`, `Stream`, `byte[]`, `int`, `long`, `long?` | `DownloadableModTarget.Url` is fetched over raw HTTP and streamed into the downloader's downloads directory with progress [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.Forklift.ModDownloader+<DownloadMod>d__17] |
| `modIOTarget`, `ApiModels.ModfileObject` | `ModIOModTarget`, `SLZ.ModIO.Result<ModfileObject>` | `ModIOModTarget` path resolves the modfile via the mod.io API first |
| `zip`, `stagingDir`, `destinationDir` | `ZipArchive`, `string`, `string` | Archive is extracted into a separate `stagingDir`, then moved to `Mods/<barcode>` |
| `pallet` | `Pallet` | The extracted pallet is loaded and returned |

`MarrowSDK.InstallStagingPath = persistentDataPath/ModsStaging` is a real SDK path, but nothing ties it
to the downloader's `downloadsDir`
[src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:96-111]. The install sequence is `[INFERENCE]` from
those locals, but tightly constrained:

1. Download one archive per target into the downloader's downloads directory (`downloadsDir`).
2. Open it as a `ZipArchive`, locate the pallet JSON inside (folder name is not authoritative), extract
   into a separate staging directory (`stagingDir`), then move into `<MODS>/<barcode>`.
3. Load through `AssetWarehouse.LoadPalletFromFolderAsync`, which writes/updates the manifest.

Manifest write path (fully visible, SDK-side): `LoadPalletFromFolderAsync` → `LoadPalletAsync` derives
`catalogPath`, loads the catalog, then calls `LoadAndUpdatePalletManifest(...)`, which fills barcode/paths,
keeps or sets dates, copies `pallet.Version`, adopts the `ModListing` when one was passed (else preserves
the stored one), and writes only if the serialized JSON changed
[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1321-1435]
[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1437-1512].
- Because the downloader passes its `ModListing` into that call (`LoadPalletFromFolderAsync(..., ModListing modListing)`)
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1321], **`modListing` is present in a manifest
  only when the pallet was installed through Forklift**. All 92 manifests on this machine lack it — they
  were installed by hand [local: `<MODS>/*.manifest`, 92 files, scanned 2026-12-12].
- Manifest cleanup deletes any `*.manifest` whose barcode is absent from the loaded-manifest cache
  (`palletManifests`, filled by `CachePalletManifest`) [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:187-203].
  A normal half-finished install self-cleans on the next load, but the purge branch logs
  `palletManifest.PalletBarcode` after its null check (`:197`), so a manifest that fails to unpack can
  throw `NullReferenceException` instead of being purged.

## 7. Manifest fields, update detection, duplicates

Field/type/JSON table and the observed corpus are owned by doc 10 §4 — the distribution-relevant
reading is four rows:

| Field group | Distribution meaning |
|---|---|
| `palletBarcode` / `palletPath` / `catalogPath` | Install identity plus absolute machine paths; never ship these or compare paths across machines. |
| `version` / `modListing` | Update signal: `version` is copied from `pallet.Version` and compared with the listing's `version` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1478-1481]; `modListing` exists only on Forklift installs [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1321]. |
| `installedDate` / `updateDate` | First-sight install time and last-rewrite time; the game preserves/refreshes both, you do not [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1448-1476]. |
| `active` | `true` by default; written and copied on clone, but no SDK code branches on it [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:67-68] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:120]. |

`PalletManifest.EXTENSION_NAME = "manifest"` and the path is
`Path.Combine(MarrowSDK.RuntimeModsPath, $"{pallet.Barcode}.manifest")` — the **root** of `Mods/`, not
the pallet folder [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:70-86].

Update detection, as far as it is observable:

- The only version comparison the model supports is string equality between the listing's `version` and
  the installed pallet's `Version`. The downloader has a settable `public static bool
  STRICT_VERSION_EQUALITY_CHECK` (plus `SPAMMY_UPDATES`) in the shipped assembly
  [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.Forklift.ModDownloader]; the Extended facsimile declares it
  `const false` [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/ModDownloader.cs:258-260], the
  shipped value is not observable, so a lenient comparison branch is plausible `[INFERENCE]` and the
  exact rule stays `[UNVERIFIED]`.
- The UI computes "installed" per listing by matching listings against loaded pallets
  (`ParseRepositories(ModRepository, List<Pallet>)`, plus a `Predicate<Pallet>` closure)
  [game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.UI_ModGroup › ParseRepositories, _ParseRepositories_b__0].
  Matching is by barcode `[INFERENCE]`.
- Therefore: **bumping `version` in the listing is what makes an update appear.** Bumping content without
  bumping the listing version shows no update. Bumping the listing version while the pallet JSON still
  says the old version produces a permanent "update available" `[INFERENCE]`.
- Duplicates: the downloader refuses to install a pallet whose barcode collides with a different mod and
  reports it through `PalletCollisionException` [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/PalletCollisionException.cs:5-32].
  Past that gate the warehouse overwrites `_palletRegistry[barcode]` silently, last load wins
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:746-755]. Two folders with the same
  barcode in `Mods/` is an unsupported state; do not ship one.

Broken-version memory: `ModDownloader` keeps a `Dictionary<long,long> invalidMods` (mod id → file id) and
persists it through `AddInvalidModFile` / `RemoveInvalidModFile` / `WriteModSettings` into the mod settings
file (`MarrowSDK.ModSettingsPath = persistentDataPath/settings_mods.json`)
[ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/ModDownloader.cs:258-311]
[src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:129-139]. Practical consequence: if a release is broken,
users who already failed on it may not be re-offered the same `modfileId` — bump the file id, not just the
version string `[INFERENCE]`.

## 8. mod.io specifics

- `ModIOModTarget` is the only store-backed target. `ModIOManager` exposes `ModIOApiKey`, `ModIOGameId`,
  `IsLoggedIn`, `ModIOAPI`, `ModIOWebSocketAPI`, and login events (`BeginUserInitiatedLogin`,
  `RequestUserCodeEntry`, `CompleteUserInitiatedLogin`, `FailUserInitiatedLogin`); auth is a device/user-code
  flow (`DeviceLoginResponseContext`)
  [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/ModIOManager.cs:311-415]
  [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/ModIOManager.cs:18-22].
- The subscription path is separate from repositories: `ModSubscriptionDownloader` downloads all
  subscribed mods, filters by platform (`TryGetModObjectPlatform`), deletes unsubscribed ones, and surfaces
  `PalletCollisionException`s [game: Assembly-CSharp.dll › Il2Cpp.ModSubscriptionDownloader]. Both paths
  share `ModListing`/`ModIOModTarget`, so a repo can point at the same file subscribers get `[INFERENCE]`.

Not covered here: mod.io page setup, review times, rating/moderation policy, or how to obtain
`gameId`/`modId`/`modfileId` from the web UI. Official references: `https://docs.mod.io/` and
`https://docs.mod.io/restapiref/` (accessed 2026-12-12). Mark store-side workflow claims from
videos/tutorials `[UNVERIFIED]`.

## 9. Dependencies and load order

- Declaration is `Pallet.PalletDependencies` (`List<PalletReference>`, `[SerializeField]`, editor-facing)
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:172-180]. `PalletReference` resolves lazily via
  `AssetWarehouse.Instance.TryGetPallet` and only when `AssetWarehouse.ready`
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletReference.cs:34-44].
- `Pallet.Pack` writes barcode/title/description/unlockable/redacted/author/version/sdkVersion/internal,
  crates, dataCards, tags, changelogs — **and nothing about dependencies**
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:182-225]. Dependencies live in the `Pallet`
  ScriptableObject asset (inside the build), not in `pallet.json`.
- The only resolver is editor-side: after loading project pallets, `LoadPalletEditorDependencies` scans
  `*.manifest` under `RuntimeModsPath`, and for each declared dependency not already registered (and not
  an `SLZ.BONELAB*` id) loads the pallet from the manifest's `PalletPath`
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1156-1191], inside the
  `#if UNITY_EDITOR` block spanning 1097–1193
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1097-1193].
- Authoring: `AddGamePallets` bulk-adds the detected game's pallet barcodes, and
  `AddPalletDependencyFromFile` imports a built pallet folder and adds its barcode if absent
  [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:424-457]
  [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:459-491] — this is how you depend on
  content you do not build (the wiki's "External Pallets") [wiki: PalletsAndCrates.md].

Failure modes, stated conservatively:

- **Missing dependency at runtime:** no SDK code reads `PalletDependencies` outside the editor block, so
  the runtime cannot detect or report a missing dependency from the manifest. What actually breaks is the
  *reference itself*: a crate/pallet reference whose barcode is absent resolves to `null` at use time
  `[INFERENCE]` from `PalletReference.TryGetPallet`.
- **Cycles:** `AssetWarehouse` has no cycle detection (no visited-set or recursion guard in the dependency
  scan), and the editor path is iterative over already-registered pallets, so a two-node cycle resolves to
  "not loaded yet" rather than looping; a self-referential pallet is a no-op `[INFERENCE]`.
- **Order:** pallets are discovered with `Directory.GetFiles(..., AllDirectories)` and no sort, and the
  runtime sequence itself is doc 10 §7.1
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1305-1314]; filesystem order is not a
  contract, so **do not rely on deterministic cross-pallet load order**. Encode cross-pallet references
  as barcodes resolved at runtime, not build-time object references.

## 10. Versioning and barcode stability

- `Pallet.Version` is a free-form `string` defaulting to `"0.0.0"`; `Pallet.SDKVersion` defaults to
  `MarrowSDK.SDK_VERSION` [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:31-59].
- The packer **stamps** `SDKVersion` with the building SDK's version, overwriting whatever the asset had
  [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:139-147]. That is why the official
  `SLZ.HoverJunkers` pallet still says `sdkVersion: 0.6.0` — it was packed with 0.6.0 and never re-packed.
- Compatibility math exists (`MarrowSDK.CheckVersionCompatibility` compares major/minor, ignoring patch,
  against `MinCompatibleVersion = "0.6.0"` and the current `SDKVersion`)
  [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:23-26] [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:291-316].
  The SDK runtime never calls it. The game exposes `CheckVersionCompatibility` and
  `MinCompatibleVersion` in `Il2CppSLZ.Marrow.dll`, but callers are not visible in the interop assembly
  [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.MarrowSDK]. **No enforcement is demonstrable** — a pallet
  packed with an ancient SDK loads today `[UNVERIFIED]` for future builds.
- `Barcode.MAX_SIZE = 120`, separator `"."`, ids sanitized by stripping everything outside `[a-zA-Z0-9.]`,
  and `IsValid` only rejects null/empty/sentinel barcodes
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:44-47]
  [src: Scripts/SLZ.Marrow/SLZ.Marrow/MarrowSDK.cs:280-289]
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:120-137].
- Pallets generate their barcode from `Author` + `Title` (dots stripped from the title) and force-regenerate
  every crate barcode underneath [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Pallet.cs:156-163].
  **Renaming the pallet or its author therefore renames the install identity** — an update looks like a
  brand-new mod, references to the old barcode break, and the old folder stays behind.
- Observed version strings in 92 installed manifests: `0.0.0` ×42, `1.0.0` ×14, `0.0.1` ×4, `2.0.0` ×3,
  `1.0` ×2, `1.3.0` ×2, `1.1.0` ×2, `0.0.3` ×2, `1.5`, `3.0`, `0.0.81`, `0.11`, `1.2.5`, … — i.e. the
  default left untouched, two-part, three-part, and four-part strings all coexist
  [local: `<MODS>/*.manifest`, scanned 2026-12-12]. Nothing validates the shape.
- **Recommended convention (not enforced):** SemVer `MAJOR.MINOR.PATCH` as a three-part string, bumping
  PATCH for content-only fixes, MINOR for added crates, MAJOR for barcode-breaking changes. Two-part
  strings sort fine only because nobody parses them `[INFERENCE]`.

## 11. Release checklist and CI

This is the automated/distribution counterpart to doc 07 §11 (which owns the hands-on checklist). A
pallet release is shippable when all of these pass:

1. **Validated build.** `PalletPacker.ValidatePallet` rejects a null barcode, empty `Title`/`Author`, and
   an invalid barcode, and `PackIntoJson` then returns an empty string
   [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:13-47]
   [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletPacker.cs:65-76]; the inspector path also refuses to
   pack when `MarrowProjectValidation.ValidateProject()` fails
   [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletPackerEditor.cs:24-31]. It does **not** tolerate
   a null pallet: the null check ends at line 20 and `pallet.Barcode` is dereferenced at line 22, so
   null-check before calling. Fail the CI job, not the pack.
2. **Both platforms built.** PC `StandaloneWindows64` and Quest `Android` from clean builds into
   `BuiltPallets/<target>/<barcode>/` [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/PalletEditor.cs:316-326];
   Quest needs the Android rules (IL2CPP 70–78, ASTC 79–85)
   [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:70-85].
3. **Artifact + identity check** (scriptable, no Unity): exactly one top-level dir named `<barcode>`;
   `<barcode>.pallet.json` with matching `barcode`/`version`; `catalog_<barcode>.json` + `.hash`; no stray
   `*.manifest`, `Library/`, `Temp/`, `obj/`, or `Assets/` paths. `<barcode>` must equal the folder name, the
   listing `barcode`, and the manifest filename stem, or you have bought a future update/duplicate bug.
4. **Clean-profile test.** Install on a profile with no other mods, launch, confirm it loads with no
   `Cannot load catalog` / `Failed to update pallet manifest` errors
   [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1424-1428]
   [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1507-1511].
5. **Update test.** Install N, then N+1 from a repository; the UI must offer the update, the folder must be
   replaced (not merged), and the manifest `version` must follow `pallet.json`.
6. **Repository validation.** v2 JSON parses, every `mods[].barcode` resolves to a real zip, both platform
   keys exist per listing, and `version` matches the pallet JSON inside each zip.
7. **Licensing/attribution (not legal advice).** A pallet embeds assets, so redistribution rights are
   yours to justify: keep third-party licenses and creator credits in the description or a `LICENSE`
   file inside the zip, and do not repack someone else's pallet under your own barcode. A code mod that
   ships another project's DLL needs that project's license, not the pallet's.

## 12. Failure table

Most-likely causes for symptoms that trace back to the code paths above; each is a hypothesis to confirm
from the log and the on-disk state, not a diagnosis.

| Symptom | Likely cause | Fix |
|---|---|---|
| `AssetWarehouse: Cannot load catalog from path …` | `catalog_<barcode>.json` missing/renamed, or barcode changed without repacking | Repack; keep the folder and catalog name equal to the barcode [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:1424-1428] |
| `Cannot read pallet.json` | zip was made from the folder's *contents* instead of the folder | Re-zip the `<Barcode>/` directory itself [wiki: SharingPackedContent.md] |
| Mod installs but is invisible in the mod menu | Repo `barcode` ≠ pallet barcode, or listing version equals installed version | Align barcodes; bump listing `version` |
| Mod menu shows "update available" forever | listing `version` newer than `pallet.json` `version` | Rebuild with the matching version or fix the listing |
| Install fails with a collision error | another installed mod already owns that barcode | Uninstall the other mod or change your author/title (and accept a barcode break) [ext: MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Forklift/PalletCollisionException.cs:5-32] |
| Installed twice, one copy "wins" randomly | two folders with the same barcode; warehouse last-write-wins | Delete the extra folder [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:746-755] |
| Manifest deleted after a bad launch | `CleanupPalletManifests` purges manifests absent from the loaded-manifest cache | Expected; fix the load error, manifest regenerates. A corrupt manifest can throw in the purge log instead |
| `repositories.txt` entry disappears | game moved/rewrote the file while it was being edited | Edit with the game closed; verify with `repo.list` [wiki: DeveloperMode.md] |
| Repo loads but nothing lists | targets keyed with wrong case (`Oculus-Quest`, `quest`) | Use exactly `pc`, `oculus-quest` [wiki: ModRepositories.md] |
| Quest users see PC content | only `pc` target provided | Add an `oculus-quest` target (separate build) |
| Pallet loads but cross-pallet references are null | dependency declared in the editor but never shipped/resolved at runtime | Ship the dependency as its own mod and reference by barcode at runtime (§9) |

## Gotchas

- **The manifest is generated state, not authoring metadata.** Do not ship one; the game will overwrite it
  or purge it [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/AssetWarehouse.cs:187-203].
- **`updateDate` in JSON vs `UpdatedDate` in C#.** The pack key is `updateDate`
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:130]; any tool you write that looks for
  `updatedDate` silently reads nothing.
- **`active` is inert in the SDK.** The field exists, defaults to `true`, and is written and copied on
  clone [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:67-68]
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/PalletManifest.cs:120], but no SDK code branches on it.
  If a UI honors it, that is game-side `[UNVERIFIED]`; do not build a "disabled mod" feature on it.
- **`thumbnailOverride` may be absent, `null`, or set** — all three read fine
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModTarget.cs:21-27].
- **Weak back-references.** `ModListing.Repository` is a `WeakReference<>`
  [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModListing.cs:53-77]; caching listings across a repo
  reload can leave you with `Repository == null`.
- **Unknown target types deserialize to `null`** because `ModTarget.Create` enumerates exactly two
  concrete types [src: Scripts/SLZ.Marrow/SLZ.Marrow.Forklift.Model/ModTarget.cs:29-40]. A typo'd
  `mod-target-*` type string gives you a listing with a null target, not an error.
- **`Barcode` equality is string equality** (unless `useShortCode`), so `author.pallet` ≠ `Author.Pallet`
  and Windows will happily create both folders [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/Barcode.cs:199-220].
- **Dependencies do not travel, and a zip's URL path is not its identity.** Dependencies are editor-only
  data on the `Pallet` asset (§9), and the official repo serves `…/SLZ.HoverJunkers.Patch04/…zip` whose
  inner folder is `SLZ.HoverJunkers` [web: zip listing, accessed 2026-12-12]. Never infer a barcode from a URL.

## Verification notes

- SDK types/fields verified by reading source at 1.2.0 and diffing against 1.2.1:
  `ModListing.cs`, `PalletManifest.cs`, `Pallet.cs` are byte-identical across the two versions
  (`diff -q`, 2026-12-12).
- Forklift bodies were also read from the **Extended SDK facsimiles**
  (`MarrowSDKExt/.../Forklift/*.cs`), which reproduce the game's member names, generic signatures, and
  compiler-generated local names with bodies stubbed as `NotImplementedException`. Those bodies are not
  the game, so any claim resting only on them (e.g. the exact target fallback) is `[INFERENCE]`.
- `Il2CppSLZ.Marrow.dll` is not only `il2cpp_runtime_invoke` stubs: compiler-generated state-machine
  fields, static fields, and method signatures are readable. The download/install sequence above is
  anchored to `ModDownloader+<DownloadMod>d__17` (locals `5__2`–`5__22`), and
  `LoadAndUpdatePalletManifest`, `CheckVersionCompatibility`, `MinCompatibleVersion`, `ModsStaging`, and
  `settings_mods.json` all appear in the game assembly/metadata. No game method **body** was read, so
  branch-level behavior remains `[INFERENCE]`/`[UNVERIFIED]` where flagged.
- Game UI claims come from type/member enumeration in `Assembly-CSharp.dll`
  (`Il2CppSLZ.Bonelab.UI_ModGroup`, `UI_ModViewModel`, `Il2Cpp.ModSubscriptionDownloader`) plus string
  literals in `global-metadata.dat`. Nothing here claims observed UI behavior.
- Live network evidence: `https://mods.stresslevelzero.com/repository.json` fetched 2026-12-12 (the
  two-mod repo abridged in §3.1); the `SLZ.HoverJunkers.Patch04.PC.zip` central directory read via HTTP
  range requests (45,538,395 bytes, 17 entries, listing in §2); its `pallet.json` extracted and only the
  identity fields (`barcode`, `title`, `author`, `version`, `sdkVersion`) read.
- Local corpus: 92 `*.manifest` and 88 pallet folders under `<MODS>` — 0 duplicate barcodes, 0 filename
  mismatches, 0 manifests containing `modListing`, 4 orphan manifests (`SLZ.BONELAB.Content`,
  `SLZ.BONELAB.Core`, `SLZ.Backlot`, `SLZ.Marrow` — folders absent), all `version:2`, all `active:true`,
  all `installedDate == updateDate` [local: `<MODS>`, scanned 2026-12-12]. Snapshot, not a fixed dataset.
- No `repositories.txt` exists on this machine, so repository loading was **not** observed in a running
  game; it is documented from wiki + workflow signatures only. No Unity build or game session was run.

## Open questions

1. Does the runtime merge the built-in `_officialRepository` with `repositories.txt` unconditionally, or
   only as a first-run default? Needs a running game with a fabricated `repositories.txt` (`[UNVERIFIED]`).
2. Are `#` comment lines skipped by `ReadValidUrlsAsync`, or do they produce a `FetchError` per launch?
   The template string suggests skipping, but neither materialisation nor parser behavior is visible
   (`[UNVERIFIED]`).
3. Is update detection purely `listing.version != pallet.Version`, or does it also compare `installedDate`
   / `modfileId`? The shipped static `STRICT_VERSION_EQUALITY_CHECK` (value not observable) implies a
   lenient branch exists
   [game: Il2CppSLZ.Marrow.dll › SLZ.Marrow.Forklift.ModDownloader] (`[UNVERIFIED]`).
4. Does `ModTargetResolver` fall back to any available target when the preferred key is missing, or fail the
   listing? And is `ZipArchive` mandatory for `DownloadableModTarget.Url` (no bare-folder install)?
   (`[UNVERIFIED]`)
5. Is `PalletManifest.Active` honored by any game-side UI (e.g. a disable toggle), or is it dead state?
   (`[UNVERIFIED]`)

## Related

- Doc 02 — pallet/crate/DataCard model and `PalletDependencies` as an asset field.
- Doc 04 §3–§4.2 — build profile/`Pallet.BuildPath`, `DeduperTool`, pack pipeline, `ModBuilder.InstallMod`.
- Doc 07 §11 — the hands-on release checklist this doc's §11 automates.
- Doc 10 §2.1, §4, §7.1, §8 — envelope/type aliases, manifest schema, runtime load sequence, repository JSON fields.
- Doc 09 — API index entries for `SLZ.Marrow.Forklift.Model` and `PalletManifest`.
- Doc 06 / doc 14 — code-mod pipeline and recipes (the other distribution channel).
- Doc 23 — Quest build specifics behind `Pack for Quest`.
- Doc 25 — LabFusion content sync (not a distribution channel; do not conflate).
