# Avatar final audit — docs 33/34/35 and doc 12 deltas

Read-only fact audit; no Unity Editor or game launch, no audited doc edited. Date 2026-12-12.
Sources: `S:` Marrow SDK 1.2.1 tree (`C:\Users\<USER>\marrow-research\packages\sdk-1.2.1\com.stresslevelzero.marrow.sdk`);
`E:` extended repos; `D:` `_research/avpre/*.cs` (ilspycmd 11.2.0); `R:` `_research/runtime/rig_RigManager.cs`;
`F:` `_research/fusion/all.cs` (LabFusion 1.14.3); `P:` the 88 installed pallets under
`C:\Users\<USER>\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`; `C:` `_research/avatar_perf_scan.jsonl` and
`_research/avatar_textures_scan.jsonl`. Decompiled names below are shown as they appear in the interop wrapper.

## Verdict

**Not merge-ready yet: 3 P1, 3 P2, 4 P3.** All defects are localized text/number/sample fixes; none require
restructuring. Docs 12/33/34/35 agree on the core contracts (crate chain, `RigManager` state, save keys, Fusion
payload, installed-corpus totals). The blockers are two copied code patterns that do not compile against
`Il2CppSLZ.Marrow.dll`, one case study whose pack-wide bundle claim is false for 8 of 18 bundles, and several
corpus/scale numbers that contradict either the files or doc 35 itself.

| Severity | Count | Findings |
|---|---:|---|
| P0 | 0 | none |
| P1 | 3 | F1 doc 34 callback lambdas; F2 doc 33 callback lambda; F3 OskSir pack metrics |
| P2 | 3 | F4 `RedactedCrateFilter`; F5 TF2 bundle range; F6 Nekomata 1.074 |
| P3 | 4 | F7 Allie shape maximum; F8 uncompressed-bundle count; F9 shader family counts; F10 root-scale range |

## Compile-breaking and API findings

### F1 — P1 — `SwapAvatarCrate` callback lambdas do not compile (doc 34)

`34-avatar-runtime-and-selection.md:368-374` (snippet §5.4), `:425-430` (§7.1), `:446-454` (§7.2).

`RigManager.SwapAvatarCrate` third parameter is `Il2CppSystem.Action<bool>` in the interop assembly, not
`System.Action<bool>` (R:1449-1462). `Il2CppSystem.Action<T>` is a **sealed class** in `Il2Cppmscorlib.dll` with
`public static implicit operator Action(System.Action)` (decompiled); C# does not permit a lambda to target a
class through a user-defined conversion, so `success => ...` is CS1660. LabFusion's own code writes the conversion
explicitly: `Action<bool>.op_Implicit((Action<bool>)((bool success) => {...}))` (F:15896-15902). The KB already
states the rule in `06-code-modding-runtime.md:108` and `14-code-mod-recipes.md:474`.

Impact: three snippets (§5.4, §7.1, §7.2) fail as written. Doc 34’s signature table (`:87`) is
source-level and fine; the snippets are not.

Fix (bind a `System.Action<bool>` first, then pass it):

```csharp
System.Action<bool> callback = success => MelonLogger.Msg($"avatar swap: {success}");
Player.RigManager.SwapAvatarCrate(crate.Barcode, false, callback);
```

For §7.2:

```csharp
System.Action<bool> onSwapped = success =>
{
    if (!success)
        rm.SwapAvatarCrate(new Barcode(fallback), false, null);
};
rm.SwapAvatarCrate(new Barcode(barcode), false, onSwapped);
```

### F2 — P1 — Same callback error in doc 33’s smoke test

`33-avatar-modding-and-import.md:379`.

`rm.SwapAvatarCrate(barcode, cache: false, callback: ok => ...).Forget()` passes a bare lambda to the interop
`Action<bool>` parameter. Same CS1660 as F1. `.Forget()` additionally needs `using Cysharp.Threading.Tasks;` if the
fragment is meant to stand alone.

Fix:

```csharp
System.Action<bool> callback = ok => MelonLoader.MelonLogger.Msg($"avatar swap: {ok}");
rm.SwapAvatarCrate(barcode, cache: false, callback: callback).Forget();
```

### F3 — P1 — OskSir pack-wide bundle claim is false for 8 of 18 bundles

`35-avatar-performance-and-case-studies.md:483` (case study 6.1) and `:80` (§1.2).

The doc says all 18 avatar bundles are `0.02–0.03 MiB` and “contain zero meshes/textures”. Measured: 10 bundles are
0.018–0.028 MiB dedup stubs (the example `gordonfreemanredux(hl2)` = 0.03 MiB, 0 meshes/0 textures/0 materials is
correct), but 8 are 1.28–25.88 MiB and several contain meshes/materials/textures:
`combineelite` 25.88 (21 textures, 9 materials), `citizengordonfreeman` 10.76 (28 meshes, 58 materials),
`barneycalhoun` 10.44 (28 meshes, 70 materials), `hevsuit(mask)` 4.21, `male_07` 3.31, `halflife2gordonfreeman`
2.46, `gman` 1.84, `dr.wallacebreen` 1.28. Avatar payload is **60.4 MiB**, not ~0.4 MiB.

The “pack total 1.3 GiB” is also unit-wrong: the folder is **1,254.7 MiB = 1.225 GiB** (or 1.315 GB decimal).

Fix lines 483 and 80 to, e.g.: “18 avatar crates; 10 deduplicated avatars ship 0.018–0.028 MiB stubs and eight ship
1.28–25.88 MiB (60.4 MiB total); pack 1,254.7 MiB.” Keep the `gordonfreemanredux(hl2)` paragraph as the example,
not as the pack rule.

### F4 — P2 — `RedactedCrateFilter` is not a type

`34-avatar-runtime-and-selection.md:228`.

The nested filter is `NonRedactedCrateFilter` (D:CrateFilters.cs:280); there is no `RedactedCrateFilter` in
`Il2CppSLZ.Bonelab.CrateFilters`. The neighbouring names in the same sentence are real.

Fix: replace `RedactedCrateFilter` with `NonRedactedCrateFilter`.

## Corpus and metric findings

### F5 — P2 — TF2 bundle range excludes 14 of its 39 bundles

`35-avatar-performance-and-case-studies.md:494`.

“39 crates; avatar bundles 2.77–4.06 MiB” is not the pack range. Measured over the 39 bundles: **1.40–5.75 MiB**.
`heavyblu` = 4.01 MiB is correct, but 14 bundles fall outside the quoted range: below it are `spyrobot` 1.40,
`pyrored` 2.43, `medicrobot`/`medicrobotgiant` 2.54, `sniperrobot` 2.64 (2.77 is the rounded `soldierrobot` size);
above it are `engineerred` 4.19, `spyreddisguised` 4.24, `spybludisguised` 4.29, `saxtonhale` 4.64,
`medicred`/`scoutred` 5.42, `scoutblu` 5.43, `misspauling` 5.47, `medicblu` 5.75. The 2.77 and 4.06 endpoints are only
the rounded `soldierrobot` (2.769) and `spyblu` (4.059) sizes, not pack bounds.

Fix: “avatar bundles **1.40–5.75 MiB** (median 3.66); `heavyblu` is 4.01 MiB.”

### F6 — P2 — Nekomata base scale is 1.074, not 1.0

`33-avatar-modding-and-import.md:398` (and the verification note at `:591`).

UnityPy read of both prefabs: `nekomata.bundle` root scale = **1.074**, `nekomata(bigsize).bundle` = **1.174**.
Doc 35 §5.6 already states `1.074 / 1.174`; doc 33 contradicts it twice. The SMR/Transform counts (3/221) are
correct.

Fix: “Nekomata’s 1.074 and 1.174 variants both have 3 SMRs/221 Transforms.” Change `(1.0/1.174)` in the
verification note to `(1.074/1.174)`.

### F7 — P3 — Allie DM is not the corpus maximum for blendshapes

`35-avatar-performance-and-case-studies.md:524`.

“2,276 shapes is the corpus maximum” contradicts the same doc’s TL;DR and §2.3 (`max 2,324`). `C` ranks
`meat.BetterBooths/optimizednanover1` first at **2,324**, Allie DM second at **2,276**, then `neme2`/`neme1` at
1,980. §4.4’s table also omits the 2,324 row.

Fix: “2,276 shapes is the second-largest corpus count (max 2,324, `meat.BetterBooths/optimizednanover1`).” Add the
2,324 row to §4.4 if the table is meant to show extremes.

### F8 — P3 — Uncompressed-texture bundle count is 117, not 116

`35-avatar-performance-and-case-studies.md:130`.

Recomputed from `avatar_textures_scan.jsonl` with the doc’s own definition (any Texture2D whose format is
RGB24/RGBA32/ARGB32/RGB565): **117/155** bundles. The byte totals are right (286.1 MiB / 9.7%, and 281.4 MiB from
RGBA32+RGB24). Most of the 117 are 1×1 “DummyMAS” masks; only 5 bundles have an uncompressed texture ≥64 px, which
is the more useful number if the metric is meant to signal cost.

Fix: change `116/155` to `117/155`; optionally add “only 5/155 contain an uncompressed texture ≥64 px”.

### F9 — P3 — “Bundles” column mixes bundle and material counts

`35-avatar-performance-and-case-studies.md:184-185`.

The table says the numbers are “the number of avatar bundles that use them”. For `Mabel/Toon/*` the row is
`12 + 8 + 6 + 5 = 31`, but only **12** bundles use any `Mabel/Toon` shader (26 material slots). `Mabel/LitMAS Plus/*`
is 10 material slots across **4** bundles. The other rows (LitMAS 58, URP/Lit 32, Unlit 22, Simple Lit 15,
Complex Lit 4) happen to equal bundle counts.

Fix: either make the row `Mabel/Toon/* | 12 bundles (26 materials)` and `Mabel/LitMAS Plus/* | 4`, or relabel the
column “shader uses (materials)” and add a bundle-total column.

### F10 — P3 — Root-scale range is stale at 1.5

`33-avatar-modding-and-import.md:555` (also the range framing at `:37` and `:103`; verification note `:591`).

Doc 33 says “Real mods use 0.0855–1.5”. Verified prefab roots: Mamehinata **5.103** (GIANT) and **2.137** (Ford Big),
Alrauna **1.5**, Allie **1.25**, Nekomata **1.174**. Doc 35 §5.6/§6.8 already reports 5.103 and 2.137. The `:37`
sentence is scoped to the first bundle per directory (Mamehinata’s first is 1.0), so only the unscoped `:555`
range is wrong.

Fix: “Real mods use 0.0855–5.103 (Mamehinata GIANT 5.103; first-bundle sample max 1.5)”. Keep the uniformity/positive
guidance unchanged.

## Doc 12 delta verification (all corrections check out)

- Audio counts **10 / 9 / 19** are correct: 10 `AudioVarianceData` fields (S:Avatar.cs:692-701), 9 inspector rows (S:AvatarEditor.cs:346-361; `smallEffort` not drawn), 19 runtime fields (D:Avatar.game.cs audio block).
- `SetPlayerWingspan(float wingspan, float height)` and `SetPlayerInseam(float inseem, float height)` are two-float methods (D:9655, :9668; `RealHeptaAvatar` overrides both at D:RealHeptaAvatar.cs:704, :717). §1.8 is now correct.
- `HandPose` is `SLZ.Marrow` in the maintained package (`E:MarrowSDKExt/.../HandPose.cs:5`), `SLZ.Marrow.Data` only in the repo zip. The Guid split (`c8dee6…` vs `62218a…`) and the 24/30 asset counts are exact.
- Hips NegZ: `hipsEllipseNegZProp` is declared/assigned in `AvatarEditor` (S:AvatarEditor.cs:85, :177) and never drawn; `AvatarCrateEditor` has no such mapping. “Omitted custom-inspector field, default inspector correct” is accurate.
- 154 AvatarCrates / 41 folders is the full installed corpus; 146 / 36 is the v2 slice. Doc 12 states both correctly (`:458`, `:570`).
- `customQuality` / `previewMeshQuality` / `maxLODLevel` are never serialized: `Crate.Pack` writes only `mainAsset`/`tags` (S:Crate.cs:100-105), `GameObjectCrate.Pack` only `colliderBounds` (S:GameObjectCrate.cs:172-176).
- `Avatar.HandSchematic.DefaultLf` / `DefaultRt` are statics on the nested `HandSchematic` (D:Avatar.game.cs:1515, :1529), not on `Avatar`. §1.7 wording is now right.
- Eye point/override: the override supplies height (`AvatarGizmos.cs:40-50`) and is projected onto eye forward axes when eye bones exist (`:50-56`); the scene GUI uses the override position for height (`AvatarEditor.cs:656-657`). §2.3 matches.

## Verified clean (sampled)

- **SDK authoring surface**: `Avatar` fields/defaults/`Reset` (S:Avatar.cs:19-31, :692-701, :835-857); `[AddComponentMenu("MarrowSDK/Avatar")]` (:16); `SoftEllipse`/`SoftBulge`; `AvatarCrate` empty (S:AvatarCrate.cs:7); `GameObjectCrate` fields and preview/collider pipeline (S:GameObjectCrate.cs:21-90, :92-169, :172-176); `MeshCroncher` root-scale cancellation, `BakeMesh`, LOD stripping, `mesh too big` (S:MeshCroncher.cs:17-137); `CratePreview` VoidMaterial (S:CratePreview.cs:259-265).
- **Crate/pack path**: `CrateWizard` auto-detect and error strings (S:CrateWizard.cs:55-62, :195-282); asset filename `<TitleNoDots>.ac.asset` (S:Scannable.cs:281-307; S:CrateWizard.cs:174-179); `Barcode.MAX_SIZE = 120`, `IsValidString` (S:Barcode.cs:47, :139); `PalletEditor` buttons (S:PalletEditor.cs:176-184, :316-324); `PalletPackerEditor` validation gate and packed-asset generation (S:PalletPackerEditor.cs:24-31, :100-120); `ModBuilder` copy messages (S:ModBuilder.cs:81-94); `TextureStreamTool` isReadable strip (S:TextureStreamTool.cs:288-295); ASTC/XYZ/IL2CPP rules and the ASTC getter bug (S:MarrowGenericValidationRules.cs:51-85).
- **Runtime types**: `RigManager` field types/visibility (`_avatarCrate` is `AvatarCrateReference`, `avatar` private setter, `AvatarCrate` public setter, `HasInitialAvatar` private setter), `SwapAvatarCrate`, `SwapAvatar`, `SwitchAvatar` private, `GetPhysInputRig`, `SwitchBodyState`, `OnPostLateUpdate` (R:672-871, :1102-1215, :1430-1490); `RealHeptaAvatar` overrides; `AvatarExtension` (`_avatar` protected, `Awake` protected virtual, hooks public virtual); `PlayerAvatarArt` (`SLZ.Marrow`, `_openCtrlRig`, `OnSpawnStateChanged`); `Mirror` fields and `SwapReflectionAvatar`; `AvatarGrip`.
- **UI/save**: `AvatarsPanelView` field set and public methods (D:AvatarsPanelView.cs:195-315, :361-463); `PlayerAvatarManager` (`loadAvatarFromSaveData`, `_hasAvatarOverride`, `Start`, `LoadAvatarFromSaveDataAsync`, `OverrideAvatar`); `PlayerSettings` JSON keys/lines (E:PlayerSettings.cs:360, :374, :388); `PlayerUnlocks` methods; `PullCordDevice` (`apv`, `avatarCrateRefs`, `bodyLogEnabled` setter, `ForceAvatarChange`, `AddAvatarToPCD`); `HubModule_AvatarSelect`; `AvatarConsoleCommand` including `[ConsoleCommand("__builtin", "avatar", "Switch into avatar")]`.
- **BoneLib**: `Player.Avatar => RigManager.avatar`, `Player.RigManager`; `Hooking.OnSwitchAvatarPrefix/Postfix` and the `RigManager.SwitchAvatar` patches; `CommonBarcodes.Avatars.Jimmy = "SLZ.BONELAB.Content.Avatar.CharJimmy"` and the const/`All` declarations; `Page.CreatePage(string, Color, …)` / `CreateFunction(string, Color, Action)`.
- **LabFusion**: `LocalAvatar` fields/defaults (`AvatarHeight` 1.76, `AvatarMass` 84), `AvatarOverride`/`_storedAvatar` restore logic, `CheckAvatarPrivileges`, `ProcessHeightOverride`; `PlayerRepAvatarData` fields and `420 + Barcode.GetSize()`; `RigAvatarSetter` (`CheckForInstall`, `CrateFilterer.HasCrate<AvatarCrate>`, `DownloadAvatars`, `RequestAndInstallMod`, `OnPrepareAvatar` scale rules); `SerializedAvatarStats.Size = 420`; `AvatarPatches` `RealHeptaAvatar` skip; `RigRefs.SwapAvatarCrate`/`CoWaitAndSwapAvatarRoutine` ordering; `AvatarCosmeticPoint` (`Il2CppValueField<int>`), `CosmeticRoot`, `CosmeticLoader.RequiredTags`.
- **Corpus**: 88 pallet files (83 v2 + 5 v1), 41 avatar-bearing folders, 154 crates (146 v2 + 8 v1), 152 titles (two duplicates), 154 distinct barcodes; SDK stamps 132×1.2.0 / 14×1.1.0 / 8 legacy (5×0.3.4-1649, 2×0.3.5-preview, 1×0.3.7-1748); tags `Team Fortress 2` 39, `nitwit` 39, `Half-Life` 18, `MGRR` 14. `C` totals: 155 avatar bundles, 3,498.5 MiB (p50 6.3 / p75 18.1 / p90 50.0 / p95 74.5 / p99 361.9 / max 376.44), 18 >50 MiB, 5 >100 MiB; preview 155 bundles / 50.0 MiB / p50 0.18 / max 3.14; textures 1,471 / 2,935.9 MiB / 521 ≥2048 / 43 ≥4096 / 2,649.8 MiB BC / 286.1 MiB uncompressed / 281.4 MiB RGBA32+RGB24; meshes 6,379,244 verts / 9,733,078 tris; SMR 1,192; submeshes 1,575; transforms 27,689; materials 1,097; shapes 27,428 (max 2,324); audio 1,534 / 65 bundles / max 49; clips 269 / 16 bundles / max 87; LOD 11 bundles / 8 models; colliders 2 bundles / 3 colliders; threshold rows (>100k 34, >200k 9, >300k 4, >128 bones 44, >256 15, >500 2, >10 mats 29, >20 4, >500 shapes 19, >1,000 5) all reproduce.
- **Scale variants**: Mamehinata 1.0/1.2918/2.1372/5.1031, Nekomata 1.074/1.174, Alrauna 1.0/1.5, Allie 1.0/1.15/1.25/1.25 (4 bundles / 3 crates); Allie non-DM 1 SMR/114 transforms, DM 15 SMR/126 transforms/ LODGroup; OskSir `gordonfreemanredux(hl2)` 26 SMR/86 bones/141 transforms/1 AudioClip/0 meshes-tex-mats.
- **Case probes** (mesh `ObjectReader`/raw sizes): neme1 Body 203.0 MiB / 9,661 verts / 550 shapes, LOD meshes 134.8/91.6 MiB, total 574.9 MiB; hk416 body/head/hair 141.7/94.3/52.4 MiB, 192 shapes each; Anime Face 53.0 MiB / 4,915 verts; Allie DM body 23.1 MiB / 9,988 verts. All match doc 35.
- **Null Body** (spawnable bundle): 263 GameObjects, 149 MonoBehaviours, 2 Animators, 1 Unity Avatar, 4 SMR, 17 Rigidbodies, 17 ConfigurableJoints, no Avatar `bodyMeshes`/`wrist*` typetree. Doc 33 §1.2 is exact.
- **NpcAvatar** (Extended original/PATCH-2 only): 18 Rigidbody fields, 18 main joints + 3 support joints, mesh/ capsule/box colliders, 6 CylinderGrips; absent from MAINTAINED and both game assemblies. Doc 33’s counts and “authoring dummy” framing are right.

## Minor notes (not counted as findings)

- Doc 12 §6.3 step 4 writes `<Title>.ac.asset`; the packer uses `GetAssetFilenameTitle()` = `Title.Replace(".", "")` (S:Scannable.cs:286-288), so `<TitleNoDots>.ac.asset` (doc 33) is the precise form.
- Doc 33:423 cites `AvatarEditor.cs:602-612` for the wrist HelpBox; the message is at :598. Doc 12 §2.4 has the same offset citation. Harmless but easy to correct.
- Doc 35:486 “3322 files across 137 dedup folders” does not reproduce: 3,768 `*.bundle` files across 140 `deduped_*` directories (doc 17 says 3,768). The 187.9/141.4 MiB payload figures do reproduce.
- Doc 35:35 “24 titles encode an explicit size class” is not reproducible without the matching rule: a case-insensitive title scan for scale/size/tall/giant/big/small/short/human/chibi/mini gives 18 (19 including descriptions). `[UNVERIFIED]` as written.
- Doc 35 §4.2’s ASTC 6×6 ≈1.9 MiB ignores mips while the BC7 5.3 MiB includes them; mip-inclusive ASTC is ~2.37 MiB.
- Doc 34:191 lists `SetBounds` under “runtime-only/public surface”; metadata access is private (R native token `SetBounds_Private`), callable only through the interop shim. `OnSpawnStateChanged` is likewise private. The section’s access caveat at :31 covers this, but the table heading does not.

## Residual [UNVERIFIED]

- Native body/ordering of `RigManager.SwapAvatarCrate`, the `cache` branch, and whether the callback always fires; only the signature and Fusion’s reimplementation are visible.
- Whether native swaps update `_avatarCrate` before `onAvatarSwapped`; doc 34 §5.3’s “re-read `AvatarCrate`” advice in a postfix cannot be proven from metadata (Fusion updates it after `rm.avatar` changes).
- `AvatarsPanelView` grouping key: `avatarGroupDictionary` is `Dictionary<string,…>` with `selectedTag`/`filterByTag`, but the body is empty; “tags become menu categories” remains inference (pre-audit §4.2).
- Quest-specific avatar budgets, Android behavior, and Fusion cross-platform download fallback; no Android pallet.
- Runtime purpose of `_colliderBounds` on avatars; all 154 installed crates serialize zero.
- Fusion download-failure timing (warning-only path) and `AvatarGun`/`AvatarDice` coroutine selection logic.

## Merge conditions

1. Fix F1 and F2 (bind `System.Action<bool>`), F3 (OskSir numbers/units), F4 (filter name).
2. Fix F5/F6 numbers and F7–F10 if the metric tables are meant to be authoritative.
3. Optional: apply the minor-note corrections; the docs are otherwise consistent and evidence-backed.

After F1–F6, the three docs and the doc 12 deltas are merge-ready.

## Post-fix recheck

Re-read docs 33/34/35 at their current lengths (606/700/675 lines). Result: **F1–F10 all pass**, with one
non-blocking wording nit in F9 and one optional table omission in F7. No new broken C#, tables, or code fences.

| Item | Status | Evidence in current docs |
|---|---|---|
| F1 doc 34 lambdas | **PASS** | `34:372-373` (`System.Action<bool> callback` in §5.4), `:429-430` (§7.1), `:450-455` (§7.2). No bare lambda is passed to `SwapAvatarCrate`; the callback note at `:460` states the interop type. |
| F2 doc 33 lambda | **PASS** | `33:379-380` binds `System.Action<bool> callback` and passes `callback: callback`; `33:383` notes `Il2CppSystem.Action<bool>` and `using Cysharp.Threading.Tasks;` for `.Forget()`. |
| F3 OskSir | **PASS** | `35:484` 10 stubs / eight real / 1.28–25.88 / 60.4 MiB / 1,254.7 MiB (1.225 GiB); `35:82` repeats the split correctly and limits “zero meshes/textures” to the 10 stubs. The dedup-count line also now reads 3,768 files / 140 folders. |
| F4 filter name | **PASS** | `34:228` now lists `NonRedactedCrateFilter`; no `RedactedCrateFilter` remains in any of the three docs. |
| F5 TF2 range | **PASS** | `35:495` `1.40–5.75 MiB` (median 3.66), `heavyblu` 4.01; matches the 39-bundle scan. |
| F6 Nekomata | **PASS** | `33:399` `1.074 and 1.174`; `33:592` `(1.074/1.174)`. No `1.0` Nekomata claim remains. |
| F7 Allie max | **PASS** | `35:524` and `:527` call 2,276 “second-largest” with max 2,324 at `optimizednanover1`; `35:29/155/307` still state the correct max. The §4.4 table (`35:309-313`) still omits the 2,324 row; that was an optional suggestion, not a regression. |
| F8 uncompressed count | **PASS** | `35:133` `117/155`; byte totals unchanged and still correct. The optional “≥64 px = 5 bundles” note was not added; not required. |
| F9 shader table | **PASS (nit)** | `35:187-188` now label `Mabel/Toon/*` as `12 bundles (26 materials)` and `Mabel/LitMAS Plus/*` as `4 bundles (10 materials)`; header is `Bundles / material slots`. Residual: `35:176` still says the families “are counted as the number of avatar bundles that use them”, which is broader than the mixed table. One-line fix: “counted as avatar bundles (material slots in parentheses where they differ)”. |
| F10 root range | **PASS** | `33:556` and `:592` now say `0.0855–5.103 (Mamehinata GIANT 5.103; first-bundle sample max 1.5)`. `33:37` remains explicitly scoped to the first bundle per directory, so its 1.5 is not contradictory. |

Format/code sanity: code fences are balanced (33: 2, 34: 26, 35: 2); the edited snippets around
`34:368-375`, `34:425-432`, `34:444-456`, and `33:376-381` are syntactically well formed; headings and tables
around `35:130-136`, `35:176-190`, and `35:480-497` have consistent column counts. No duplicate or orphaned text
from the edits was found.

- Post-fix note: the F9 table-header wording nit was corrected after this recheck (`35` now labels “Bundles / material slots”).
