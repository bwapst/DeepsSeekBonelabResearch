# Audit — doc 38 `38-mod-distribution-and-repositories.md`

Independent verification (read-only; doc 38 not edited). Wave: `2026-12-12-mod-distribution`.
Auditor did not write doc 38. Date: 2026-12-12. Mode: FULL (SDK source + game interop + installed corpus + live network).

## Verdict

**Recheck (post-fix, 2026-12-12): PASS — publishable.** Doc 38 was revised to 542 lines (F1–F14 applied,
plus a de-duplication pass deferring build/install to doc 04 §3–§4.2 and the JSON schemas/field tables to
doc 10 §2.1, §4, §7.1, §8). All fourteen findings are fixed as specified. The trimmed sections link to
owners that actually contain the removed detail, the live-repository example now matches the fetched file
ref-for-ref, and the new `[game:]` citations resolve to real type names (verified against
`[ObfuscatedName]` metadata). Two P3 residue items remain and neither blocks publication:

| Severity | Count (after fix) | Meaning here |
|---|---:|---|
| P0 | 0 | fabricated observation, invented member, broken recipe |
| P1 | 0 | wrong name/schema/location that would mislead implementation |
| P2 | 0 | factual overclaims contradicted by source or corpus |
| P3 | 2 | one citation range, one claim whose owner loses the supporting detail |

Pre-fix state, kept for the record: P0 0, P1 0, P2 3, P3 11 — all resolved (F1–F14 below, now marked FIXED).

## Recheck of applied fixes

| Finding | Where it now lives | Verified against | Status |
|---|---|---|---|
| F1 monoscripts not universal | §2 "Current SDK builds emit …" | `MODS` scan 88 folders: catalog json/hash 88/88, monoscripts 83/88, the five = legacy v1 (`sdkVersion` 0.3.4–0.3.7) | FIXED |
| F2 downloads dir vs staging | §6 table + sequence + `InstallStagingPath` caveat | `Il2CppSLZ.Marrow.dll ModDownloader+<DownloadMod>d__17`: `<downloadsDir>5__2` ≠ `<stagingDir>5__21` | FIXED |
| F3 starter file overclaim | §4 template-string bullet + Open Q2 | metadata string exists; no `repositories.txt`/`settings_mods.json` in install | FIXED |
| F4 dedupe characterisation | §2 dedupe bullet | `DeduperTool.cs:16` (`StripOptions`), `:23` (`Dedupe(buildPath, loadPath, stripOptions)`), `"Deduped"` group | FIXED |
| F5 non-zip payload parenthetical | §3 "`url` must serve a zip" | zip-only evidence retained; Open Q4 still asks the question | FIXED |
| F6 abridged JSON refs | §3.1 | live file: `2`=DuckSeason (4 Quest / 5 PC), `3`=HoverJunkers (6/7); snippet and note now match exactly | FIXED |
| F7 cleanup key + null NRE | §6 bullets, §12 row | `AssetWarehouse.cs:187–203`, `:1543`; `:197` dereference after null check | FIXED |
| F8 "no SDK code reads Active" | §7 table, Gotchas | `PalletManifest.cs:120`,`:133` read it; nothing branches | FIXED |
| F9 STRICT flag is not a const | §7 + Open Q3 | game exposes settable `static bool`; facsimile `const false` | FIXED |
| F10 editor guard cite | §9 | opens `1097`, closes `1193` | FIXED |
| F11 ValidatePallet null-pallet caveat | §11.1 | `PalletPacker.cs:16–20` then `:22` dereference | FIXED |
| F12 ASTC-only cite | §11.2 "IL2CPP 70–78, ASTC 79–85" | `MarrowGenericValidationRules.cs:70–84` | FIXED |
| F13 metadata placeholder path | §4 (3 occurrences) | `BONELAB_Steam_Windows64_Data/il2cpp_data/Metadata/global-metadata.dat` exists | FIXED |
| F14 game evidence under-used | §4, §5, §6, §7, §10, Open Q3, Verification notes | `[ObfuscatedName("SLZ.Marrow.Forklift.ModDownloader+<DownloadMod>d__17")]` at line 812 of the decompile; `Il2CppSLZ.Marrow.MarrowSDK`, `.ModRepositoryWorkflow`, `.ModTargetResolver` all present | FIXED |

De-duplication check (no lost distribution finding, no remaining overlap):

| Section | Now defers to | Owner actually contains it? | Overlap |
|---|---|---|---|
| §2 build path / dedupe / `InstallMod` | doc 04 §3–§4.2 | yes — `04:110–115` profile values, `:126`,`:153` dedupe, `:200` `InstallMod` | none; §2 is ~15 lines of packaging contract |
| §3 field tables / aliases / envelope | doc 10 §2.1, §8 | yes — `10:137–176` aliases, `:640–675` Forklift field tables, `:676–726` example | §3.1 keeps the live official repo, which doc 10 does not have |
| §7 manifest schema | doc 10 §4 | yes — `10:358–427` (incl. §4.1 writer, §4.3 cleanup) | none; §7 keeps only update semantics |
| §9 load order | doc 10 §7.1 | yes — `10:578–613` game path | none |
| doc 25 Fusion | not touched | — | none |

Validator after the fix: `python _research/validate_citations.py` → `OK: all checked citations resolve`,
**1926 citations across 50 docs** (doc 38 is 542 lines).

### Residual P3 after the fix

**R1 — §11 item 5 ("folder must be replaced (not merged)") lost its evidence when §2 defers `InstallMod`
to doc 04.** `ModBuilder.InstallMod` still deletes the destination folder before copying
(`ModBuilder.cs:62–63`, `Directory.Delete(destModFolderPath, true)`), and it never touches the sibling
`.manifest` at `Mods/` root — but doc 04 §4.2 (`04:200`) only says "copies the folder recursively", so the
destructive-install detail now exists in neither doc. Correction: either add one clause back to §2
("`InstallMod` deletes `<MODS>/<barcode>` before copying, so reinstall removes stale files and leaves the
sibling `.manifest` untouched [src: …/ModBuilder.cs:54–89]") or have doc 04 §4.2 add it; keep §11.5 as-is.
Related nuance dropped in the same trim: a stale `<barcode>.manifest` survives a reinstalled-but-failed
pallet until the next successful load, which is why the manifest can briefly claim a version no longer on
disk. Optional, but it is the one distribution consequence the recheck could not find anywhere else.

**R2 — §7 `installedDate` / `updateDate` row cites `AssetWarehouse.cs:1463-1476`, which starts after the
installed-date block.** First-sight/preserve logic is `1448–1461`; `updateDate` defaulting/refresh is
`1463–1476`. Correction: cite `1448–1476` (as doc 10 §4.1 already does), or split the row's citations.

Everything else in the post-fix doc passed re-verification unchanged: barcode/version/SDKVersion rules,
dependency non-shipping, editor-only resolver, 92/88 corpus aggregates and version histogram, official
repo URL and zip identity fields, `PalletCollisionException` vs `_palletRegistry` overwrite, and the
`[UNVERIFIED]` set. Publication gates remain vocabulary-only: routing/bundle/privacy are integrator-owned.

## Verification matrix (original audit; line refs are pre-fix)

Evidence shorthand: `SDK` = `…/marrow.sdk@1.2.0/Scripts`; `GAME` = `Il2CppSLZ.Marrow.dll` (1.744.58126);
`EXT` = `%USERPROFILE%\marrow-research\extended\MarrowSDKExt`; `MODS` = installed `…\LocalLow\Stress Level Zero\BONELAB\Mods`.

| # | Claim (doc line) | Evidence | Result |
|---|---|---|---|
| 1 | `ModRepository` fields/keys `title` 18, `description` 23, `mods` 28; Pack/Unpack 30–71 (L20–22, 108–110) | `SDK/…Forklift.Model/ModRepository.cs` exact at those lines; `Pack` skips null mods, `Unpack` sets `mod.Repository = this` | PASS |
| 2 | `ModListing` keys `barcode` 19, `title` 24, `description` 29, `author` 34, `version` 39 (`"0.0.1"`), `thumbnailUrl` 44, `targets` 48; `targetNames` 51; weak `Repository` 53–77 (L31–68) | `ModListing.cs` exact; `using ModTargetName = String;` at 11; `Pack` 93–113 writes `Barcode.ID` | PASS |
| 3 | `GetTargetListing<T>` returns null on type mismatch (79–91); `StringModTargetListingDictionary` only under `UNITY_2021_3_OR_NEWER` (163–168) | `ModListing.cs` exact | PASS |
| 4 | `ModTarget.ThumbnailOverride`/`thumbnailOverride`; `Create(Type)` maps exactly two subclasses, else null (L136–158) | `ModTarget.cs` 14, 16–27, 29–42 | PASS |
| 5 | `DownloadableModTarget.Url`/`url` (14–20); `ModIOModTarget` `gameId`/`modId`/`modfileId` as `long` (14–32) | `DownloadableModTarget.cs`, `ModIOModTarget.cs`; class is `sealed` (not claimed otherwise) | PASS |
| 6 | Aliases `mod-repo#0`, `mod-listing#0`, `mod-target#0`, `mod-target-downloadable#0`, `mod-target-modio#0` (L216–224) | `SDK/SLZ.Marrow/SLZ.Marrow/ObjectStore+Marrow.cs:11` — all five present | PASS |
| 7 | Repository is v2 object store; envelope like pallets (L207–212) | `PalletPacker.cs:120–138`, `157–166`; live `repository.json` is `version:2`, `root{ref,type}`, `objects` | PASS |
| 8 | Live repo shape: 2 listings, targets `pc` + `oculus-quest`, `mod-target-downloadable#0`, `thumbnailUrl`, no `thumbnailOverride` (L218–247) | `https://mods.stresslevelzero.com/repository.json` fetched 2026-12-12, 2379 bytes; keys exactly as claimed; `thumbnailOverride` absent | PASS (refs differ — see F6) |
| 9 | HoverJunkers zip: 45.5 MB, 17 entries, single top-level `SLZ.HoverJunkers/`, `pallet.json` = `barcode SLZ.HoverJunkers`, `version 0.0.1`, `sdkVersion 0.6.0` (L73–90) | Downloaded zip: 45,538,395 bytes, 17 entries, exact tree; nested JSON fields exact | PASS |
| 10 | Build path = `Pallet.BuildPath` profile = `[PalletBuildPath]/[activeBuildTarget]/[PalletBarcode]`; `PalletBuildPath` → `BUILT_PALLETS_NAME` (L60–66) | `Editor/AA/Presets/AddressableAssetSettings.preset:286` (`~PALLETBARCODE~`), `:310` (`[SLZ.Marrow.MarrowSDK.BUILT_PALLETS_NAME]`), `:318` (build path), `:570`,`:582` names; `AddressablesManager.cs:337–345`, `:153` applies preset | PASS |
| 11 | Pack for PC/Quest switch build target before pack (L56–58) | `PalletEditor.cs:316–326` buttons; `:519–524` `SwitchActiveBuildTarget`, `:535` restores | PASS |
| 12 | `ModBuilder.InstallMod` deletes destination and re-copies; does not touch sibling `.manifest` (L103–111) | `ModBuilder.cs:54–89` — `Directory.Delete(dest, true)` then copy; manifest lives at `Mods/` root, so never copied | PASS |
| 13 | Manifest is game-generated at `RuntimeModsPath/<barcode>.manifest`, JSON `updateDate`, Unix-ms strings, `version` re-derived from `pallet.json` (L24–32, 339–348, 355–370) | `PalletManifest.cs:70–86` (`EXTENSION_NAME`, `Path.Combine(RuntimeModsPath, $"{barcode}.manifest")`), `:71–80` (`ToUnixTimeMilliseconds().ToString()`), `:130` `updateDate`; `AssetWarehouse.cs:1437–1512` (dates 1448–1476, version 1478–1481, modListing 1483–1495, conditional write 1497–1503) | PASS |
| 14 | `modListing` present only for Forklift installs; all 92 local manifests lack it (L345–348) | `AssetWarehouse.cs:1321` signature; corpus scan: 92 manifests, `modListing` count 0 | PASS |
| 15 | `active` written, not consumed; copied on clone (L365, 541–545) | `PalletManifest.cs:67–68`, `:120`, `:133`; only references to `.Active` in SDK are `CopyTo`/`Pack` | PASS (wording — F8) |
| 16 | 92 manifests / 88 folders; 4 orphans `SLZ.BONELAB.Content|Core`, `SLZ.Backlot`, `SLZ.Marrow`; 0 duplicate barcodes; 0 name mismatches; all `version:2`; all `active:true`; `installedDate == updateDate` (L347, 520–530, 546–552) | Independent scan of `MODS`: 92/88, orphans identical, 0/0, 92 v2, 92 active, 92 equal | PASS |
| 17 | Version histogram `0.0.0`×42, `1.0.0`×14, `0.0.1`×4, `2.0.0`×3, `1.0`×2, `1.3.0`×2, `1.1.0`×2, `0.0.3`×2, `1.5`, `3.0`, `0.0.81`, `0.11`, `1.2.5` (L531–537) | Independent scan reproduces every listed count (plus `1.1.1`×2, `1.7`, `0.0.3a-Halocord`, …) | PASS |
| 18 | `PalletDependencies` is `[SerializeField]` field 172–180; `Pack` 182–225 writes crates/dataCards/tags/changelogs and **no** dependency key (L413–421) | `Pallet.cs:172–180`, `:182–225`; grep for `PalletDependencies` across SDK: only declaration (172–180), editor writes (`PalletEditor.cs:434/441/467/478`), one reader `AssetWarehouse.cs:1175` inside `#if UNITY_EDITOR` 1097–1193. No runtime consumer. | PASS |
| 19 | `PalletReference` resolves only when `AssetWarehouse.ready` (34–44), lazy via `TryGetPallet` (L415–417) | `PalletReference.cs:34–44` exact | PASS |
| 20 | Dependency resolver is editor-only: scans `*.manifest` under `RuntimeModsPath`, skips `SLZ.BONELAB*`, loads from `PalletPath` (L422–429) | `AssetWarehouse.cs:1156–1191`, guarded by `#if UNITY_EDITOR` opened at 1097 | PASS (cite — F10) |
| 21 | No deterministic cross-pallet load order; `Directory.GetFiles(..., AllDirectories)` unsorted (L430–434) | `AssetWarehouse.cs:1305–1314`, `:191` | PASS |
| 22 | `SDKVersion` stamped by packer over asset value; official pallet keeps `0.6.0` (L455–461) | `PalletPackerEditor.cs:139–147` (`if (pallet.SDKVersion != MarrowSDK.SDK_VERSION) { … }`); zip confirms `sdkVersion 0.6.0` | PASS |
| 23 | `CheckVersionCompatibility` compares major/minor ignoring patch against `MinCompatibleVersion` (0.6.0) and `SDKVersion`; no SDK caller; symbol once in game metadata (L462–468) | `MarrowSDK.cs:291–316`, `MIN_COMPATIBLE_VERSION` 25, `MinCompatibleVersion` property 55; SDK grep: definition + internal recursive call only; game metadata count 1 | PASS |
| 24 | `Barcode.MAX_SIZE = 120`, `separator = "."`, `SanitizeID` strips `[^a-zA-Z0-9.]`, `IsValid` rejects null/empty/`EMPTY`/`EMPTY_OLD`; equality by `ID` unless `useShortCode` (L469–479, 559–563) | `Barcode.cs:44–47`, `120–137`, `199–220`; `MarrowSDK.cs:280–289` | PASS |
| 25 | Pallet barcode = `Author` + `Title` with dots stripped; crates force-regenerated (L472–476) | `Pallet.cs:156–163` | PASS |
| 26 | `ValidatePallet` gates `PackIntoJson` (L488–493) | `PalletPacker.cs:13–47`, `65–76` | PASS (null-pallet caveat — F11) |
| 27 | `MarrowProjectValidation.ValidateProject()` blocks inspector pack (L491–493) | `PalletPackerEditor.cs:24–31` | PASS |
| 28 | Quest rules IL2CPP/ASTC (L494–497) | `MarrowGenericValidationRules.cs:70–84` (IL2CPP 70–78, API 4.6 72–79, ASTC 79–84) | PASS (cite — F12) |
| 29 | `ModRepositoryWorkflow.FetchRepositoriesAsync(string parent)` → `ModRepository[]`; `ReadValidUrlsAsync(string)` → `List<(int lineNumber, Uri url)>`; `TryParseRepository` bool (L252–257, 289–296) | `EXT/…/ModRepositoryWorkflow.cs:88–107`; `GAME` `ModRepositoryWorkflow` exposes `TryParseRepository`, `FetchRepositoriesAsync`, `ReadValidUrlsAsync` with the same shapes | PASS |
| 30 | `repositories.txt` paths (LocalLow on PC; Android data on Quest); persistent-data parent of `Mods/`; no such file on this machine (L240–251, 586) | `wiki/ModRepositories.md:19–24`; `MarrowSDK.cs:71–92`; `MODS/..` has no `repositories.txt` (or `settings_mods.json`) | PASS |
| 31 | Dev-mode console commands `repo.add`, `repo.del`, `repo.delete`, `repo.list`; `ws://…:50152/console`; local only (L267–279) | `wiki/DeveloperMode.md:11–12, 27–30`; `wiki/ModRepositories.md:33–34` | PASS |
| 32 | Official repo: `_officialRepository` field + literal URL (L262–266) | `GAME` `UI_ModGroup` fields `_officialRepository`, `_otherRepositories`; metadata strings `officialRepository`, URL ×2, `repositories.txt` ×2 | PASS (merge unresolved) |
| 33 | Starter-file comment string (L258) | Metadata contains `# Put your mod repositories in here, separated by lines.`; **no** evidence a file is shipped | FAIL (F3) |
| 34 | `DownloadUtils.GroupUrlsByHost` + `LinearizeRoundRobin` per-host bucketing (L281–286) | `EXT/…/DownloadUtils.cs:8–26`; `GAME` `DownloadUtils` has `ParseIntoUrls`, `GroupUrlsByHost`, `LinearizeRoundRobin`, `FillItems` | PASS |
| 35 | `FetchError{ErrorCode,ErrorDescription,Index}`; `Result{Ok,Err,IsOk,IsErr}`; `PalletCollisionException` five fields; `InvalidPalletDataException` (L289–306, 381–383) | EXT files at cited lines; `GAME` has all four types | PASS |
| 36 | `ModTargetResolver.SetModTargetPreferenceOrder` + `TrySelectModTarget<T>` (L307–315) | `EXT/…/Model/ModTargetResolver.cs:6–21`; `GAME` same two members (plus `[Optional]` overload artifact) | PASS |
| 37 | `DownloadMod` → `UniTask<Pallet>`, progress, CancellationToken (L318–320) | `EXT ModDownloader.cs:313–317`; `GAME` `DownloadMod(ModListing, ModTarget, IProgress<FileDownloadProgress>, CancellationToken)` returns `UniTask<Pallet>` | PASS |
| 38 | Download internals: `HttpClient`, response, stream→file with buffer/bytesRead/totalRead/filesize; mod.io resolves `ModfileObject` first; `ZipArchive`, staging, destination (L322–332) | `EXT ModDownloader.cs:178–214`; `GAME ModDownloader+<DownloadMod>d__17` exposes `<downloadsDir>5__2`, `<fileStream>5__3`, `<filePath>5__4`, `<modIOTarget>5__5`, `<httpClient>5__6`, `<response>5__7`, `<filesize>5__10`, `<downloadStream>5__11`, `<buffer>5__14`, `<bytesRead>5__15`, `<totalRead>5__16`, `<zip>5__19`, `<pallet>5__20`, `<stagingDir>5__21`, `<destinationDir>5__22`; `ZipArchive` helper `(ZipArchive, string stagingDir, string palletRootPath)` | PASS (staging wording — F2) |
| 39 | `MarrowSDK.InstallStagingPath = persistentDataPath/ModsStaging`; `ModSettingsPath = …/settings_mods.json` (L330–331, 399–402) | `MarrowSDK.cs:34`, `96–111`, `129–139`; metadata strings `ModsStaging`, `settings_mods.json` | PASS |
| 40 | `invalidMods` mod→file map with add/remove/write settings (L393–403) | `EXT ModDownloader.cs:258–311`; `GAME` static property `invalidMods` + `GetInvalidMods`/`AddInvalidModFile`/`RemoveInvalidModFile`/`WriteModSettings` | PASS |
| 41 | Collision gate (`PalletCollisionException`) vs silent last-write-wins `_palletRegistry[barcode]` (L383–388, 547–552) | `PalletCollisionException.cs:5–32`; `AssetWarehouse.cs:746–755` (`_palletRegistry[pallet.Barcode] = pallet`) | PASS |
| 42 | UI matching: `ParseRepositories(ModRepository, List<Pallet>)`, `_ParseRepositories_b__0(Pallet)`, `ModSorterLettersAndNumbersOnly`; subscription path `Il2Cpp.ModSubscriptionDownloader` (L374–378, 406–411) | `GAME Assembly-CSharp.dll` `UI_ModGroup`: `ParseRepositories`, `_ParseRepositories_b__0`, `ModSorterLettersAndNumbersOnly`; `Il2Cpp.ModSubscriptionDownloader` with `_DownloadAllSubscribedMods_d__30` | PASS |
| 43 | mod.io `binary_url` dynamic/hash caveat (L184–190) | `docs.mod.io/restapiref/`: "If the game requires mod downloads to be initiated via the API, the binary_url returned will contain a verification hash … Saving and reusing the binary_url won't work … given it's dynamic nature." | PASS |
| 44 | 1.2.0 vs 1.2.1 identical for `ModListing.cs`, `PalletManifest.cs`, `Pallet.cs` (L597–599) | `diff -q` for all three: identical | PASS |
| 45 | Citations resolve; wiki pages exist; no PII; no third-party full JSON (L1–607) | `validate_citations.py`: 1951 citations / 50 docs, all resolve; all five wiki pages present; only placeholders (`<MODS>`, `<BONELAB_INSTALL>`, `%USERPROFILE%`) and the two public SLZ URLs; repository JSON abridged, zip not redistributed | PASS (local placeholder — F13) |

## Findings as originally filed (exact corrections; all fixed in the recheck above)

### P2

**F1 (FIXED 2026-12-12) — L92–94: "`<Barcode>_monoscripts.bundle` … always present" is contradicted by the local corpus.**
Scan of the 88 installed pallet folders: `catalog_<Barcode>.json` 88/88, `catalog_<Barcode>.hash` 88/88, but
`<Barcode>_monoscripts.bundle` only 83/88. The five without it are the legacy v1-layout pallets
(`asleeponduty.SleepyTech`, `Greendayle.Cygdale`, `Lolcrab.LolcrabAvatars`, `meat.doko`, `pj.BasedRaiser`;
`pallet.json` + `sdkVersion 0.3.4-1649`…`0.3.7-1748`), already documented in doc 10 §3 (legacy v1).
Correction: "`catalog_<Barcode>.json` and `catalog_<Barcode>.hash` are always present (88/88 installed
pallets). `<Barcode>_monoscripts.bundle` is emitted by current SDK builds but is absent from the five
legacy v1 pallets on this machine, so treat it as expected, not guaranteed."

**F2 (FIXED 2026-12-12) — L334: "Download one archive per target to a temp file under staging."**
The game's `ModDownloader+<DownloadMod>d__17` state machine has two distinct string locals —
`<downloadsDir>5__2` (created before `fileStream`/`filePath`) and `<stagingDir>5__21` (created after
`<zip>5__19`) — so the download destination is a downloads directory, not the extraction staging dir.
`MarrowSDK.InstallStagingPath` remains real, but nothing ties it to `downloadsDir`.
Correction: "1. Download one archive per target into the downloader's downloads directory (`downloadsDir`).
2. Open it as a `ZipArchive`, extract into a separate staging directory (`stagingDir`; the SDK's own
staging path is `MarrowSDK.InstallStagingPath = persistentDataPath/ModsStaging`), then move into
`<MODS>/<barcode>`."

**F3 (FIXED 2026-12-12) — L258–259: "The game ships a starter file whose first line is …" is not established.**
The string exists verbatim in `global-metadata.dat` (1 occurrence), but a metadata string does not prove a
file is written or shipped, and no `repositories.txt` (nor `settings_mods.json`) exists in this install.
Correction: "The game contains the template string `# Put your mod repositories in here, separated by
lines.` [local: …/global-metadata.dat, string table, 1.744.58126]; whether it is materialised as a starter
`repositories.txt` on first run is `[UNVERIFIED]`. Whether `#` lines are skipped is also `[UNVERIFIED]` —
delete lines instead of commenting them out."

### P3

**F4 (FIXED 2026-12-12) — L98–101: dedupe characterisation unsupported.** `DeduperTool.Dedupe(string buildPath, string
loadPath, StripOptions stripOptions = StripOptions.PartialAnimations)` builds/removes an Addressables
`"Deduped"` group and strips `Models`/`PartialAnimations`; nothing in the signature or enum is
shader/texture-specific. Correction: "`DeduperTool.Dedupe` resolves duplicate assets into a `Deduped`
Addressables group (optional `StripOptions` for models/partial animations) for the pallet being built;
it runs per pallet, so there is no cross-pallet dedupe."

**F5 (FIXED 2026-12-12) — L178: "(or a folder the extractor can handle)".** The download path is `ZipArchive`-based on both
facsimile and game evidence, and the doc's own Open Question 4 says bare-folder install is `[UNVERIFIED]`.
Delete the parenthetical, or move it to Open Question 4.

**F6 (FIXED 2026-12-12) — L218–236: abridged JSON renumbers refs.** In the live file `ref 2` = `SLZ.DuckSeason`, `ref 3` =
`SLZ.HoverJunkers` (targets 6/7 belong to HoverJunkers, 4/5 to DuckSeason); the snippet shows
HoverJunkers as `ref 2` and as `mods[0]`. Correction: either switch the shown listing to
`SLZ.DuckSeason` (ref 2, targets 4/5) or keep HoverJunkers at `ref 3` with `mods: [{"ref":"2"},
{"ref":"3"}]`, and note refs are file-order dependent.

**F7 (FIXED 2026-12-12) — L349–351: cleanup compares against `palletManifests`, not `_palletRegistry`; corrupt manifests throw.**
`CleanupPalletManifests` deletes when `palletManifest == null || !palletManifests.ContainsKey(...)`
(`AssetWarehouse.cs:187–203`), and `palletManifests` is the loaded-manifest cache filled by
`CachePalletManifest` (`:1543`). Line 197 then logs `palletManifest.PalletBarcode` inside that same branch,
so a manifest that fails to unpack (`TryUnpackManifestJsonFromFile` returns true for an existing file but
`UnpackManifestJson` can yield `null`) raises `NullReferenceException` instead of being purged.
Correction: "…whose barcode is absent from the loaded-manifest cache (`palletManifests`). A malformed
manifest can throw in the purge log before deletion, so a corrupt manifest is not guaranteed to self-clean."

**F8 (FIXED 2026-12-12) — L365 and L541–545: "no SDK code reads it".** `PalletManifest.CopyTo` (`:120`) and `Pack` (`:133`)
do read `Active`; nothing branches on it. Correction: "written and copied, but no SDK code branches on it."

**F9 (FIXED 2026-12-12) — L374: `STRICT_VERSION_EQUALITY_CHECK` is not a constant in the game.** The facsimile declares
`private const bool = false` (`EXT ModDownloader.cs:260`), but `Il2CppSLZ.Marrow.dll` exposes a settable
`public static bool STRICT_VERSION_EQUALITY_CHECK` (and `SPAMMY_UPDATES`). Correction: "the downloader has
a static `STRICT_VERSION_EQUALITY_CHECK` flag (declared `const false` in the facsimile; the shipped value is
not observable), which suggests a lenient comparison branch." Keep the existing `[UNVERIFIED]`.

**F10 (FIXED 2026-12-12) — L429: the `#if UNITY_EDITOR` citation points at the closing directive.** `AssetWarehouse.cs:1097`
opens the guard, `:1193` is `#endif`; `LoadPalletEditorDependencies` (1156–1191) is inside it. Cite
`1097–1193` (or `1156–1193`) instead of `1193` alone.

**F11 (FIXED 2026-12-12) — L488–490: "non-null pallet … or `PackIntoJson` returns an empty string" is not what the code does.**
`ValidatePallet` logs "pallet is null", then dereferences `pallet.Barcode` at line 22 — a null pallet throws
`NullReferenceException`; `PackIntoJson` never sees it. Correction: "`ValidatePallet` rejects a null
barcode, empty `Title`/`Author` and an invalid barcode, and `PackIntoJson` then returns `""`. It does **not**
tolerate a null pallet: the null check at `PalletPacker.cs:16–20` is followed by `pallet.Barcode` at line 22,
so null-check before calling."

**F12 (FIXED 2026-12-12) — L497: cite covers only the ASTC rule.** `MarrowGenericValidationRules.cs:79–85` is the ASTC rule
(and its fix message); the IL2CPP rule is at 70–78. Cite `70–85`.

**F13 (FIXED 2026-12-12) — `[local: <BONELAB_INSTALL>/…/global-metadata.dat]` (4×, L259, 264, 269, 468): placeholder, not a
path.** The real installation-relative path is
`<BONELAB_INSTALL>/BONELAB_Steam_Windows64_Data/il2cpp_data/Metadata/global-metadata.dat`. Keep it
machine-neutral but complete so the claim is reproducible; no personal path is exposed either way.

**F14 (FIXED 2026-12-12) — Verification notes (L600–612) understate the game evidence and overstate the facsimile dependency.**
`Il2CppSLZ.Marrow.dll` is not only `il2cpp_runtime_invoke` stubs: compiler-generated state-machine fields,
static fields and method signatures are readable, and `LoadAndUpdatePalletManifest`,
`CheckVersionCompatibility`, `MinCompatibleVersion`, `ModsStaging`, `settings_mods.json` all appear in the
game metadata. Suggest promoting the download/install and version-enforcement claims from `[ext:]` to
`[game: Il2CppSLZ.Marrow.dll › Forklift.ModDownloader+<DownloadMod>d__17]` / `› Forklift.ModTargetResolver`
so the strongest claims are not marked facsimile-only, and narrowing "Every behavioural claim from them is
`[INFERENCE]`" to the claims that genuinely have no game-side evidence.

## Unresolved (correctly left `[UNVERIFIED]` by the doc)

1. Whether `_officialRepository` is always merged with `repositories.txt`, or is a first-run default
   (`_officialRepository` + `_otherRepositories` fields exist; merge logic is in an IL2CPP body).
2. Whether `#` comment lines are skipped by `ReadValidUrlsAsync` (parser body not visible).
3. Update detection inputs beyond `listing.version != pallet.Version` (`STRICT_VERSION_EQUALITY_CHECK`,
   `installedDate`, `modfileId`); shipped flag value not observable.
4. `ModTargetResolver` fallback when the preferred target key is missing; whether a non-zip (`DownloadableModTarget.Url`)
   payload can be installed.
5. Whether `PalletManifest.Active` is honoured by game UI.
6. mod.io store-side workflow (upload/review/`gameId`/`modId`/`modfileId` acquisition) — correctly excluded.
7. `repo.add` persistence semantics (wiki says the file can be updated directly; it does not state that
   `repo.add` rewrites it).

## Checks run

- `python _research/validate_citations.py` → `OK: all checked citations resolve`, 1951 citations across 50 docs (doc 38 contributes 90 `[src:]`).
- `diff -q` 1.2.0 vs 1.2.1 for `ModListing.cs`, `PalletManifest.cs`, `Pallet.cs` → identical.
- `ilspycmd` on `Il2CppSLZ.Marrow.dll`: `ModDownloader`, `DownloadUtils`, `ModTargetResolver`,
  `ModRepositoryWorkflow`, `ModIOManager`, `PalletCollisionException`, `FetchError`, `Result<T,E>`,
  `InvalidPalletDataException`, `Model.*`; plus `Assembly-CSharp.dll` `UI_ModGroup`,
  `Il2Cpp.ModSubscriptionDownloader`.
- Live HTTP: `repository.json` (2379 B) and `SLZ.HoverJunkers.Patch04.PC.zip` (45,538,395 B, 17 entries,
  pallet identity fields read only).
- `grep -a` in `global-metadata.dat` (1.744.58126): starter string, "Moving repositories to deletion folder.",
  URL ×2, `officialRepository`, `repositories.txt` ×2, `ModsStaging` ×2, `settings_mods.json`,
  `CheckVersionCompatibility` ×1, `MinCompatibleVersion` ×1, `<downloadsDir>5__2`, `LoadAndUpdatePalletManifest` ×1;
  `LoadPalletEditorDependencies` 0 (editor-only, consistent).
- Read-only corpus scan of `MODS`: 92 manifests / 88 folders / 4 orphan manifests / 0 duplicates /
  0 filename mismatches / 92 v2 / 92 `active:true` / 92 `installedDate==updateDate` / 0 `modListing`;
  structural scan 88/88 catalog json+hash, 83/88 monoscripts, 15/88 `_unitybuiltinshaders.bundle`.
- No Unity build, no BONELAB launch, no file in the install modified.

### Recheck pass (2026-12-12)

- `python _research/validate_citations.py` → `OK`, 1926 citations / 50 docs; doc 38 is 542 lines.
- `grep` of doc 38 for each F-item's replacement text; all fourteen present at the cited sections.
- Read doc 04 §3–§4.2 (`04:110–115`, `126`, `153`, `200`) and doc 10 §2.1/§4/§7.1/§8
  (`10:137–176`, `358–427`, `578–613`, `640–726`) to confirm the deferred detail exists at the new owner.
- Decompile spot-checks for F14 naming: `[ObfuscatedName("SLZ.Marrow.Forklift.ModDownloader+<DownloadMod>d__17")]`
  (decompile line 812) and `Class Il2CppSLZ.Marrow.MarrowSDK` in `-l c` output; `ModRepositoryWorkflow`,
  `ModTargetResolver` already listed.
- `grep` live `repository.json` re-read: `2`=SLZ.DuckSeason (4 Quest / 5 PC), `3`=SLZ.HoverJunkers (6/7),
  `mods` refs `2`,`3` — matches §3.1 exactly.
- Doc 38 re-read end to end; no doc edits made in this pass.
