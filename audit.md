# KB audit — docs 01–16, FAQ, AGENTS, ENTRYPOINT, 09-api-index

Audited 2026-12-10, ~15:20–15:55 local. Read-only against the KB, SDK 1.2.0/1.2.1, Backlot 1.2.0,
Extended forks, BONELAB interop assemblies, and the installed mod corpus. No KB file was modified by this
audit. `05b` and `17` appeared during the audit and are included where they intersect the audited set.

Method: extracted every `[src: path:line]` citation, resolved it against the declared root, read the cited
line(s), and content-checked 60+ of them; decompiled 25 game types/members with `ilspycmd`; re-ran the corpus
counts used by docs 10/17; checked the compile-facing recipes against the installed assemblies; and diffed
1.2.0 vs 1.2.1 where the docs make delta claims.

## Scope

Audited: `01`–`16`, `FAQ`, `AGENTS`, `ENTRYPOINT`, and `09-api-index/{README, sdk-api-1.2.0,
sdk-api-1.2.1-delta, game-runtime-types, source-map}`. `05b` and `17` were created during the audit and are
included where they intersect the set. `_BRIEF`, `sources`, and `README` were read for cross-checks. Not
audited: the generated `marrow-kb.full.md` concatenation, `09-api-index/_generated/`, and the generator script.


## Method detail

- Citation pass: regex-extracted `[src: path:line]`, resolved against the roots declared in each doc
  (`Scripts/...` under the SDK package, `ext/...` under `...\marrow-research\extended`), then read the
  cited line. Line existence was checked for every resolvable citation; 60+ claims were read in context.
- Game pass: `ilspycmd -t`/`-l c` on `Il2CppSLZ.Marrow.dll`, `Assembly-CSharp.dll`, `BoneLib.dll`,
  `LabFusion.dll`, and `MelonLoader.dll`. The 25 claims checked covered spawn/pool, warehouse, rig/hand/gun,
  health, zones/culling, entities, impact properties, and the BoneLib/LabFusion recipe surface.
- Corpus pass: `os.walk`/`json` over the 88 installed pallet folders; recomputed directory, manifest,
  pallet-JSON, catalog, hash, and bundle counts; parsed v1 and v2 pallets separately.
- Version pass: registry JSON, GitHub releases API, `ProjectVersion.txt`, `Latest.log`, and `diff -rq`
  between the 1.2.0 package cache and the clean 1.2.1 extraction.
- Recipe pass: every member referenced by `06`/`14` was checked against the installed assemblies; the
  recipes were not recompiled here. The recorded `_research/recipes` build result is plausible but not
  independently reproduced.
- Fix re-check: after the main agent's edits, re-read the changed ranges in 11 (249–266), 01 (126–133),
  `_BRIEF` (23), 05b (12–20, 29), 10 (94–95, 435, 868, 881), 03 (277–278), source-map (26–28), 17 (33),
  and README (26, 37). All claimed fixes are present in the current files.
- Constraint: the KB files changed under the audit (05b at 15:35/15:51, 10 at 15:40/15:51, 17 at 15:40);
  the final status reflects the post-fix state read at ~15:55, not the state at first read.

## Findings raised and fixed before merge

All correctness issues found in this pass were fixed by the main agent while the audit was running. The
current files were re-read after the fixes; the table records the original defect and its current status.
No Critical or Major issue remains open.

| file:line | issue found | current status |
|---|---|---|
| `11-game-runtime-internals.md:249` | The three `Player_Health` static events were described as one `void(bool)` shape. Actual: `PlayerDeath : void()`, `PlayerDamageReceived : void(float)`, `PlayerDeathImminent : void(bool)`. Subscribing with the wrong shape is a compile error. | Fixed: the section now lists all three shapes separately, shows matching subscription lambdas, and the verification note was corrected. Re-checked against `Il2CppSLZ.Marrow.Player_Health` nested delegate `Invoke` tokens. |
| `01-ecosystem-and-setup.md:126` | “Built-in template, never URP” conflicted with 07/08/12 requiring `Universal Render Pipeline/Lit` materials and 13 saying not to assume Built-in. The missing distinction is project template vs content shader pipeline. | Fixed: a dedicated paragraph now states that Built-in refers only to the template, the SDK installs SLZ’s URP fork, and content materials must be URP/Lit. 13’s note was updated to point at it. |
| `_BRIEF.md:23` | The read-first brief said the local project is Unity `2021.3.16f1`; it is `2022.3.22f1` (unsupported). Acting on the wrong number risks a project upgrade. | Fixed: the line now says `2022.3.22f1`, unsupported, official `2021.3.16f1`. |
| `05b-extended-weapon-authoring.md:12` | The citation-root table defined `src:` as the `MarrowSDKExt` package root, but every `[src:]` path began with `ext/`, which was undefined in that doc. One `[sdk: …/Barcode.cs]` citation used an ellipsis. | Fixed: `src:` now maps to `...\marrow-research\extended` and explicitly states that `[src: ext/...]` paths are relative to it; the `sdk:` ellipsis was replaced. Re-checked the 70 `[src:]` occurrences and the four `[sdk:]` paths. |
| `10-file-formats-and-serialization.md:868` | Verification notes and the open question still described five mods as “catalog-only dirs”, “9 manifests without dirs”, and “orphan catalogs without pallets/manifests”. Reality: 88 dirs all have manifests; five are schema-v1 `pallet.json`; only the four `SLZ.*` manifests lack dirs. | Fixed: §1, the verification notes, and the open question now describe 83 v2 + 5 v1 pallet JSONs, 0 dirs without a manifest, and 4 `SLZ.*` manifests without a dir. The “old/orphan” label at 435 was changed to “legacy v1”. |
| `03-runtime-systems.md:277` | The `[src:]` citation for `CircuitSocket` pointed at the empty SDK class while the sentence listed game-only members; same pattern for `ButtonController._pressClips`. | Fixed: the text now says the SDK class is empty and the game class adds those members, keeping `[src:]` for the shell and `[game:]` for the behavior. |
| `09-api-index/source-map.md:26` | Directory roles were wrong: `SLZ.Marrow.Data` claimed spawnables/avatars but holds only `AudioReverbData`; `SLZ.Marrow.Interaction` claimed grips/sockets but holds `MarrowEntity`/`MarrowBody`/`MarrowLayers`; `SLZ.Marrow.Combat` claimed attacks/damage but holds only `IAttackReceiver`. | Fixed: all three role strings now match the actual folder contents. |
| `05b-extended-weapon-authoring.md:29` | TL;DR said “7 components” while the pistol recipe and example have 8 (both `SlideVirtualController` and `HandgunVirtualController`, or `RifleVirtualController`). | Fixed: now “7 root components plus one aim/slide controller … 8 total on the example pistol”. |
| `17-real-mod-case-studies.md:33` | Said “45 representative rows … (40 rows)”; the summary table has 40. | Fixed: “40 representative rows”. |
| `README.md:26` | The file map omitted `17-real-mod-case-studies.md` even though `ENTRYPOINT` routes to it; the same page said 31 wiki pages while the clone has 30. | Fixed: 17 was added to the map and the page count is 30. |
| `01-ecosystem-and-setup.md:131` | The packing checklist said the output contains `catalog.json`; real output is `catalog_<barcode>.json` plus `catalog_<barcode>.hash`. | Fixed: the checklist now lists `<barcode>.pallet.json`, `catalog_<barcode>.json`, `catalog_<barcode>.hash`, and the bundle folders. |

## Verified samples

Citation resolution: 708 `[src:]` citations in the audited docs (excluding `_BRIEF`, `sources`, `README`, and
the generated `marrow-kb.full.md`). 601 resolve to an existing file and in-range line under the roots declared
in the docs; the remaining 107 are the `05`/`05b` `ext/`-token citations, which resolve under
`...\marrow-research\extended` (05 defines the token; 05b now defines it too). 0 citations pointed past EOF.
60+ were content-checked line-by-line, including:

- `01:17` `MarrowSDK.cs:33` (`RUNTIME_MODS_DIRECTORY_NAME = "Mods"`), `01:27` `CrateSpawner.cs:64` (`Hollowed Method: SpawnSpawnable`), `01:120` `ModBuilder.cs:36` (persistentDataPath grandparent), `01:124` `PalletEditor.cs:350` (`Install Pallet`).
- `02:12` `Scannable.cs:47` / `SpawnableCrate.cs:7` / `LevelCrate.cs:17`; `02:13` `Barcode.cs:44` + `MarrowSDK.cs:280`; `02:16` `MarrowAsset.cs:85`; `02:17` `MarrowAsset.cs:180/56` (refcount branch compiles out); `02:18` `AssetWarehouse.cs:1113/288`; `02:125` `WarehousePathResolver.cs:19`; `02:148` all seven `Has*` line numbers; `02:162-165` unload semantics at `AssetWarehouse.cs:854/884/836`; `02:336` `GetPallets` at `:946`; `02:338` `FilterCrates` at `:1041`.
- `03:15` empty SDK zone interfaces; `03:96` `MarrowLayers` values; `03:110` `TagList`; `03:211` `ZoneEvents` fields; `03:270` `EventActuator` thresholds; `03:326` `Avatar.Reset`; `03:343` `GameObjectCrate.MainGameObject`.
- `04:13` `MarrowProjectValidation`; `04:127` `AddressablesManager` destructive reset; `04:201` `ModBuilder` path; `04:247` 1.2.1 file removals (10 → 9 menus, verified by `MenuItem` count).
- `05:34` three `Custom Spawnables unsupported` changelog locations (26/51/98 in 1.2.0; 46/71/118 in 1.2.1); `05:45` 654 vs 106 `.cs`; `05:125` Backlot standalone `package.json`.
- `10` corpus counts: 88 dirs, 92 manifests, 83 `*.pallet.json` + 5 `pallet.json`, 6,721 bundles, 88 catalogs/hashes; `catalog_*.hash` is 32 lowercase hex and differs from both MD5 and `m_BuildResultHash`; all sampled roots are `pallet#0`; `isa` is the last key; 40-pallet sample had `root.ref == "1"`.
- `11`: `RigManager` (`avatar`, `_avatar`, `health`, `SwapAvatarCrate`), `Hand.AttachObject`/`m_CurrentAttachedGO`, `Grip : HandReciever`, `Gun.OnFire`/`ammoSocket`/`FireMode`, `MagazineState.AmmoCount`/`Refill`, `Player_Health.TAKEDAMAGE`/`Death`/`curr_Health`, `AssetSpawner.Spawn`/`SpawnAsync`/`Register`, `Spawnable.crateRef`/`policyData`, `SpawnPolicyData` fields and `PolicyRule`, `AssetWarehouse.Instance` (property in game) / `ready`, `MarrowGame` statics, `PlayerMarker.OnPlayerSpawned`, `ZoneCullManager` methods, `MarrowEntity.WritePose/ReadPose` (internal), `ImpactProperties.ReceiveAttack`/`SurfaceData.ParicleColorTint` typo, `AttackType` and `InactiveStates` flags.
- `12`: all 29 numeric `Avatar` landmark defaults checked against source (0 mismatches); `eyeOffset` range/default; `Reset()` autofill; `HandPose` GUIDs (`c8dee6…` in MAINTAINED/Labworks, `62218a…` in original/PATCH-2); `AvatarEditor` Hips-NegZ bug.
- `13`: template scene values (zone collider `10 × 4.932 × 10`, center `(0,-1.216,0)`, layer 29, Player BoneTag, volumetric `TexelDensity=5`); `LevelCrate` fields and `Pack` `multiscene`; `ZoneLink`/`ZoneItem` Reset behavior; `ZoneCuller`/`ZoneAggro` `RequireComponent`.
- `14`: all 12 recipes’ referenced members exist in the installed interop/BoneLib/LabFusion assemblies (`Gun.OnFire`, `_magState.AmmoCount`, `AmmoSocket.HasMagazine`, `Player_Health.TAKEDAMAGE`, `HelperMethods.SpawnCrate`, `AssetSpawner.Spawn/SpawnAsync`, `MonoDisc.AudioClip`, `SceneStreamer.Load`, `ModuleManager.RegisterModule<T>`). Not recompiled by me; the author’s `_research/recipes` build claim is consistent with the signatures checked.
- `16`: 1.2.1 `441` vs 1.2.0 `410` `.cs`; 200 Marrow + 34 UltEvents = 234 source-map files.
- `06`: template references (`MelonLoader.dll`, `0Harmony.dll`, `Il2Cppmscorlib.dll`, `Il2CppInterop.*`, `Il2CppSLZ.Marrow.dll`, `Assembly-CSharp.dll`, `UnityEngine*.dll`, `BoneLib.dll`) and the `net6.0` target; `MelonInfo`/`MelonGame` attribute shapes; `MelonPriority` on BoneLib; `HelperMethods.SpawnCrate` defaults.
- `07`/`08`: install paths and two-`Mods`-folders rule match wiki `BuildPallet.md`; `--no-mods`, `Latest.log`, and `UserLibs` guidance match the loader layout; no unsafe “edit installed game files” advice found.
- `09`: generated index counts reproduce (`320` public types, `22` namespace buckets including `(global)`, `986` Marrow classes, `2083` Assembly-CSharp classes, `1142` allowlisted); `source-map` file counts `200 + 34 = 234`.
- `15`: glossary terms match the API/source usage (`Scannable`, `Crate`, `Pallet`, `MarrowAsset`, `Poolee`, `SpawnPolicy`, `Zone`, `Circuit`, `VoidLogic`); no invented terms found.

Version/API cross-checks: registry still serves SDK 1.2.1 and Backlot 1.2.0 with Backlot’s exact `1.2.0` SDK
dependency; GitHub latest BoneLib `v3.2.2` (2026-08-13) and MelonLoader `v0.7.3` (2026-05-14); local
`Latest.log` says `1.744.58126`, Unity `2021.3.16f1`, MelonLoader `0.7.2`, Il2CppInterop `1.5.1`;
`Il2CppAssemblies` contains 167 files; 1.2.1 deletes the two `AWSpawner*` files and changes only
`AssetWarehouse.cs`/`LevelCrate.cs` in Warehouse.

## Coverage limits

- I did not compile or run the recipes; I checked every referenced member against the installed assemblies and trusted the author’s recorded `dotnet build` result. No Unity Editor and no game launch.
- I sampled 60+ of 708 source citations; I did not open every cited line. Citation-line *existence* was checked programmatically for all resolvable ones.
- Native IL2CPP method bodies are stubs; all behavioral claims marked `[INFERENCE]`/`[UNVERIFIED]` (zone dispatch order, spawn-policy bookkeeping, `ignorePolicy` pooling, warehouse init ordering, `MarrowQuery` empty semantics) were not independently observed.
- Web-only version/date claims were spot-checked against the registry and GitHub API, not exhaustively re-fetched. Wiki page contents were read where cited.
- `14`’s claim that `Barcode.IsValidString` “checks shape only” could not be validated: the SDK implementation (`Barcode.cs:139-153`) only rejects null/empty/`EMPTY`/legacy GUID and does not check shape, while the game-side native body is not recoverable from interop. Not treated as a finding.
- Completeness gaps not raised as findings: no end-to-end Quest authoring/asset-pipeline guide (ASTC, texture streaming, shader stripping) beyond scattered notes; no save-data/progression authoring guide despite the `SaveData` type inventory in 11; `05b` explicitly has no shipped NPC prefab, so its NPC hierarchy is inference.

## Post-fix status (main agent)

The main agent applied fixes for every finding above while the audit ran:

- 11: delegate shapes corrected to `PlayerDeath : void()`, `PlayerDamageReceived : void(float)`, `PlayerDeathImminent : void(bool)`, with subscription examples and a corrected verification note.
- 01: render-pipeline paragraph added (Built-in template only; SDK installs SLZ URP; content uses URP/Lit); `catalog_<barcode>.json` checklist fixed; 13 cross-reference updated.
- `_BRIEF.md`: local project version corrected to 2022.3.22f1 (unsupported).
- 05b: `src:` root now defines the `ext/` mapping; `[sdk: …]` ellipsis fixed; root-component count corrected to 7 + aim/slide controller (8 on the pistol).
- 10: legacy v1 dirs/manifests corrected throughout §1, verification notes, and open questions; “orphan” labels replaced.
- 03: `CircuitSocket`/`ButtonController` citations now distinguish the SDK shell from game-added members.
- 09 source-map: Combat/Data/Interaction roles regenerated to match folder contents.
- 17: “45 rows” corrected to 40; README adds 17 and says 30 wiki pages.

Re-read of the current files confirms these edits are present: 11's three shapes and usage lambdas, 01's
“Render pipeline, precisely” paragraph and `catalog_<barcode>.json` line, `_BRIEF`'s 2022.3.22f1 line, 05b's
`src:`/`ext/` table and 8-component wording, 10's 88/83+5/92 verification line, 03's SDK-shell wording,
source-map's Data/Interaction/Combat rows, 17's 40-row sentence, and README's 17 row and 30-page count.
Remaining Critical/Major issues: none. The residual items are minor or unverifiable and are listed
only under Coverage limits.

Verdict: pass after fixes.
