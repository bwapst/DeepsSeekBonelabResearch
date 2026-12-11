---
title: Avatar performance and installed-avatar case studies
applies_to: Marrow SDK 1.2.0 / 1.2.1, BONELAB 1.744.58126, installed PC avatar corpus 2026-12-11
confidence: high for measured corpus metrics and SDK code; medium for runtime cost model (no device profiling)
last_verified: 2026-12-11
---

# Avatar Performance and Installed-Avatar Case Studies

This is the measurement-and-budget companion to `12-avatar-and-rig-authoring.md`, `33-avatar-modding-and-import.md`,
and `34-avatar-runtime-and-selection.md`. Doc 12 owns the field tables and the editor validator; this doc owns
what installed avatars actually weigh, how those numbers map to PC/Quest costs, and what to change before shipping.

All corpus figures were measured read-only on **2026-12-11** from the installed pallets. No Unity Editor, game
launch, headset, or GPU capture was used. Device FPS/memory is therefore **not measured** and is labelled
`[INFERENCE]` throughout.

## TL;DR

- Current install: **88 pallets / 154 avatar crates / 152 distinct titles**, in **41 avatar-bearing pallets**.
  This matches doc 17's 2026-12-10 pallet/crate count; this doc adds bundle-level metrics.
- Those avatars ship **155 avatar bundles totalling 3,498.5 MiB** plus **155 preview bundles totalling 50.0 MiB**.
  Avatar payload p50 = **6.3 MiB**, p90 = **50.0 MiB**, p99 = **361.9 MiB**, max = **376.4 MiB**.
- Textures: **1,471 Texture2D**, **2,936 MiB** of block-compressed/mipmapped payload. 90.3% of bytes are
  BC1/BC3/BC7; 9.7% are uncompressed (RGBA32/RGB24/ARGB32/RGB565). **43 textures are ≥4096 px**, 521 are ≥2048 px.
- Meshes: **6.38 M vertices / 9.73 M triangles** across all Mesh objects (including every LOD and duplicate).
  34 bundles exceed 100k tris, 9 exceed 200k, 4 exceed 300k.
- Bones: max **1,166** (`Anime.Generic`), p90 = 255. **44 bundles have >128 bones, 15 >256, 2 >500**.
- Blendshapes: **73/155 bundles have any**; 19 have >500, 5 have >1000, max **2,324**. Blendshape channels, not
  polygons, explain the two worst bundle sizes: a 376.4 MiB bundle has 1,980 shapes and 574.9 MiB of serialized
  mesh data for only 128,865 vertices (all LODs).
- LODs are rare: **11/155 bundles (8 models)** contain a `LODGroup`. 92.9% ship only LOD0.
- Colliders are not an avatar cost in this corpus: **2 avatars** contain 3 colliders total; all 154 crates serialize
  zeroed `colliderBounds`.
- 18 titles explicitly encode a size class (19 including descriptions). Scale variants are **full duplicate payloads**; one 4-size anime avatar
  ships 4 × 7.37 MiB identical bundles at root scales 1.0 / 1.292 / 2.137 / 5.103.
- There is **no Android-built avatar pallet installed**, so no Quest avatar measurement exists here. Treat Quest
  numbers as budgets derived from doc 23's preset, not as observations.
- Practical gate: a PC avatar that is ≤2k textures, ≤100k LOD0 tris, ≤128 bones, ≤8 materials and has one LOD1 is
  unremarkable in this corpus. A Quest avatar at 4k textures + 300 bones + 1,000 blendshapes is not.

## 1. Method and reproducibility

### 1.1 Corpus location and scan scope

Corpus root: `[local: <MODS>]` — 88 mod folders, 88 pallet JSONs
(83 schema-v2 + 5 schema-v1), 180 directory entries including manifests. Only pallet folders are counted. The
scan is read-only and does not load the game.

Commands (from the repo root; the scanners live in `tools/` and read `BONELAB_MODS`, defaulting to `%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods`; `pip install UnityPy==1.25.4`):

```bat
python tools/scan_avatars_perf.py > avatar_perf_scan.jsonl
python tools/scan_avatar_textures.py > avatar_textures_scan.jsonl
```

Environment: Python 3.14, **UnityPy 1.25.4**. `scan_avatars_perf.py` walks every directory ending in
`_avatars_assets_avatar` and loads each `*.bundle`; `scan_avatar_textures.py` repeats the walk for texture-level
format/dimension accounting. Pallet JSON was parsed separately with `json`, including the v1 `types` table; UnityPy
was not used for pallets.

### 1.2 Metric definitions (units matter)

Percentiles in this doc are nearest-rank (the sorted value at `ceil(p/100 × n)`); linear-interpolation implementations will differ at p75/p95/p99.

| Metric | Definition in the scan | Units / caveat |
|---|---|---|
| `size_mib` | `os.path.getsize(bundle)` | MiB = 2^20 bytes; **LZ4-compressed on-disk** |
| `tex_mib` | sum of `Texture2D.m_CompleteImageSize` | block-compressed texture payload **including mip chain** |
| `mesh_mib` (case probes only) | sum of UnityPy `ObjectReader.byte_size` for `Mesh` | **serialized** mesh bytes before LZ4, includes blendshape channels |
| `verts`, `tris` | all `Mesh` objects in the bundle | LOD0 + LOD1… + duplicates are **summed**; visible LOD0 is smaller |
| `max_bones` | max `len(SkinnedMeshRenderer.m_Bones)` | per renderer, not unique skeleton bones |
| `transforms` | count of `Transform` objects | proxy for hierarchy/bone count |
| `blendshapes` | sum `len(Mesh.m_Shapes.shapes)` | shapes across every mesh; 192 shapes on 3 meshes = 576 |
| `materials`, `shaders` | `Material` count and resolved shader names | unresolved external shaders are dropped from family counts |
| `lod_groups` | count of `LODGroup` components | 0 or 1 in this corpus |
| `colliders` | Box/Sphere/Capsule/MeshCollider count | avatar prefab only, not generated game colliders |

Two systematic caveats:

1. **Addressables dedup.** Packs using `deduped_assets_*` store meshes/materials/textures outside the avatar
   bundle. `OskSir.HalfLifePack` is the extreme case: 10 of its 18 avatar bundles are 0.018–0.028 MiB dedup stubs with
   zero meshes/textures, while eight are 1.28–25.88 MiB and several contain meshes/materials/textures; the pack's
   `deduped_assets_texture2d` alone is 187.9 MiB. Aggregate payload is correct;
   per-avatar attribution in dedup packs under-reports.
2. **LOD summation.** A 4-LOD avatar's `tris` is the sum of all four levels. Section 6 gives per-level counts for
   the LOD case studies. Never compare a summed LOD avatar against a no-LOD avatar without this correction.

### 1.3 Pallet counts

| Count | Value |
|---|---|
| Pallet JSON files | **88** (83 schema-v2 `*.pallet.json` + 5 schema-v1 `pallet.json`) |
| Pallet folders with ≥1 avatar crate | **41** |
| `crate-avatar#0` objects (v2) + `t:2` avatar crates (v1) | **154** |
| Distinct avatar barcodes | **154** |
| Distinct titles | **152** (two duplicate titles) |
| Avatar bundle files | **155** (one more than crates) |
| Preview bundle files | **155** |
| SDK version stamp | 1.2.0 on 132 crates, 1.1.0 on 14 crates; 8 legacy crates (5 × 0.3.4-1649, 2 × 0.3.5-preview, 1 × 0.3.7-1748) |

The one-bundle surplus is `Allie.AllieShinano`: 3 crates but 4 avatar bundles (`…tall`, `…tallest`, `…dm`, base).
The legacy schema uses `t:2` avatar crates and `o:N` refs, so a glob for `*.pallet.json` alone silently drops 8
avatars (SleepyTech 2, Cygdale 2, Lolcrab 1, doko 1, BasedRaiser 2). Orphan bundles still consume disk and are
still loaded if the catalog references them, but are not reachable from the avatar menu.

## 2. Corpus at a glance

### 2.1 Size distribution

| Statistic | MiB |
|---|---|
| Total avatar bundle bytes | **3,498.5** |
| Total preview bundle bytes | **50.0** |
| p50 | 6.3 |
| p75 | 18.1 |
| p90 | 50.0 |
| p95 | 74.5 |
| p99 | 361.9 |
| max | 376.4 (`meat.ExtendedSdkStuff/neme1`) |

18 bundles exceed 50 MiB; 5 exceed 100 MiB. Per-avatar **bundle size is dominated by blendshape channels**, not
textures, in the worst cases (§2.3).

### 2.2 Texture distribution

| Statistic | Value |
|---|---|
| Texture2D objects | **1,471** |
| Texture payload | **2,935.9 MiB** |
| Textures ≥2048 px (either axis) | **521** |
| Textures ≥4096 px | **43** |
| Bundles with ≥1 uncompressed-format texture | **117/155** |
| Uncompressed texture bytes (all sizes) | **286.1 MiB (9.7%)** |
| BC1/BC3/BC7 bytes | **2,649.8 MiB (90.3%)** |

Formats observed: DXT1 463, BC7 455, DXT5 254, RGB24 186, RGBA32 69, DXT1-crunched 27, DXT5-crunched 14,
ARGB32 2, RGB565 1. Crunched variants are old-format leftovers and are decoded at load.

The important split is not "compressed vs not" in count but in bytes. RGBA32 and RGB24 alone account for
**281.4 MiB** of the 286.1 MiB uncompressed total; their largest instances are 2048² and 4096². `meat.cm3d220242/wakahimehitsukuver1.00` alone is
**149.3 MiB** of uncompressed face/body/costume textures.

### 2.3 Mesh, skeleton, blendshape, material counts

| Metric | Sum | p50 | p90 | Max |
|---|---|---|---|---|
| Vertices (all meshes) | 6,379,244 | 21,588 | 123,380 | 261,282 |
| Triangles (all meshes) | 9,733,078 | 29,556 | 181,529 | 334,147 |
| SkinnedMeshRenderers | 1,192 | 4 | 20 | 28 |
| Mesh submeshes | 1,575 | 7 | 20 | 81 |
| Max bones/renderer | 21,307 | 90 | 255 | 1,166 |
| Transforms | 27,689 | 126 | 327 | 1,517 |
| Materials | 1,097 | 5 | 14 | 70 |
| Blendshapes | 27,428 | 0 | 571 | 2,324 |
| AnimationClips | 269 | 0 | 1 | 87 |
| AudioClips | 1,534 | 0 | 36 | 49 |

Threshold counts:

| Threshold | Bundles |
|---|---|
| >100k triangles | 34 |
| >200k triangles | 9 |
| >300k triangles | 4 |
| >128 bones | 44 |
| >256 bones | 15 |
| >500 bones | 2 |
| >10 materials | 29 |
| >20 materials | 4 |
| any blendshapes | 73 |
| >500 blendshapes | 19 |
| >1,000 blendshapes | 5 |
| any LODGroup | 11 |
| any audio | 65 |

### 2.4 Shader families

Materials resolve to **24 distinct shader names**; the main families below are counted as avatar bundles (material slots in parentheses where they differ; an avatar can use several):

| Family | Bundles / material slots | Notes |
|---|---|---|
| `SLZ/LitMAS/*` | 58 (+7 posespace) | SLZ's avatar-oriented lit shader; cheapest safe default |
| `Universal Render Pipeline/Lit` | 32 | stock URP Lit; heavier keyword set |
| `SLZ/SLZ Unlit` | 22 | unlit toon/flat parts |
| `Universal Render Pipeline/Simple Lit` | 15 | cheap lit variant |
| `Mabel/Toon/*` (incl. `Mabel/SLZ Toon`) | 12 bundles (26 materials) | third-party toon family, several transparent/clip modes |
| `Mabel/LitMAS Plus/*` | 4 bundles (10 materials) | third-party LitMAS fork |
| `Universal Render Pipeline/Complex Lit` | 4 | clear-coat style; expensive |
| `Hidden/Poiyomi Pro` / `Hidden/lilToon*` | 4 / 2 | third-party toon shaders with hidden/local variant names |
| unresolved external shader | 17 | shader lives in a dependency bundle or was stripped |

This matters more on Quest than on PC: every distinct shader variant is a possible pipeline-state miss, and toon
families often add transparent passes. 17 unresolved references are also the first place to look for pink/invisible
materials after a broken dependency install.

## 3. What actually costs what

### 3.1 The three independent budgets

Avatar cost is not one number. The corpus separates cleanly into:

1. **Texture bandwidth/memory** — driven by pixels and format.
2. **Geometry + skinning** — driven by vertices, submeshes, bones, and LOD coverage.
3. **Blendshape memory/CPU** — driven by shape count × vertex count; invisible in triangle counts.

The `meat.ExtendedSdkStuff/neme1` row is the proof: **376.4 MiB on disk**, only 11.4 MiB of textures, 173k summed
triangles, 305 bones — and **574.9 MiB of serialized mesh** because 1,980 blendshapes are spread over 128,865
vertices. `asleeponduty.SleepyTech/hk416` is the same pattern at smaller scale: 193.0 MiB on disk, 1.3 MiB of
textures, 576 shapes (192 × 3 meshes), 288.4 MiB serialized mesh.

### 3.2 Bundle bytes are not runtime bytes

On-disk `.bundle` files are LZ4/LZ4HC-compressed Addressables bundles. An avatar's GPU texture footprint is
`m_CompleteImageSize` (block data + mips) and its vertex-buffer footprint is roughly
`vertices × (position+normal+tangent+UV+skin attributes)` — not the bundle size. Conversely, blendshape channels
are serialized per shape and mostly stay in CPU memory when weights change. Do not quote bundle size as VRAM.

`[INFERENCE]` A representative vertex with position (12 B), normal (12 B), tangent (16 B), one UV set (8 B), and
4×bone weights+indices (16 B) is ~64 B; a 100k-vertex avatar is ~6.4 MiB of vertex data before index buffers.
That is small next to a single 4096² RGBA32 texture (64 MiB + mips), which is why texture import settings dominate
naive avatar memory.

### 3.3 Menu and preview cost

Every crate has a second generated artifact: `PreviewMesh` in the hidden `PreviewMesh` packed asset
`[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:67-74]`. `GeneratePreviewMesh()` calls
`MeshCroncher.CronchMesh(mainAsset, MaxLODLevel, quality)`; when `CustomQuality` is false, quality defaults to
`0.5` `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:128-136]`
`[src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:17]`.

`MeshCroncher` does not just copy a mesh: it combines every `MeshFilter` and every `SkinnedMeshRenderer` under the
prefab, bakes skinned meshes with `BakeMesh`, strips non-selected LOD levels, then simplifies each unique mesh with
`UnityMeshSimplifier` at the requested quality `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Utilities/MeshCroncher.cs:22-24,80-99,285-315]`.
That is an editor-time cost and also why preview meshes can be much lighter than the avatar.

Measured preview payload: **155 bundles, 50.0 MiB total, p50 0.18 MiB, max 3.14 MiB** — about **1.4%** of the
avatar payload. The SDK crate inspector exposes the exact preview/full triangle and vertex ratio
`[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CratePreview.cs:26-28,58-73]`, so authors can see what the preview
mesh costs before packing.

At runtime the avatar menu also keeps live preview state: `AvatarsPanelView.previewTransform`, `previewAvatar`, and
`cachedPreviews` (`Dictionary<Barcode, Avatar>`) `[game: Assembly-CSharp.dll › Il2CppSLZ.UI.AvatarsPanelView]`.
`[UNVERIFIED]` which code path instantiates full avatars versus preview meshes; the field types prove full `Avatar`
objects are retained per browsed barcode, so menu residency grows with browsing, not just with the selected avatar.

## 4. Performance model: PC vs Quest

No FPS, GPU time, or PSS was measured. The table separates **measured static facts** from **budget guidance**
derived from doc 23's Quest preset (`HDR off, MSAA 1, no shadows, 3 lights/object, no renderer features`) and
Meta's published frame/memory limits.

### 4.1 Draw calls and materials

| Signal | Measured in corpus | Why it matters |
|---|---|---|
| Submeshes per avatar | p50 7, p90 20, max 81 | Every submesh with a distinct material is a draw submission; skinned meshes do not static-batch |
| Materials per avatar | p50 5, p90 14, max 70 | 29 avatars >10, 4 >20 |
| Distinct shader families | 7 resolved families + unresolved | Quest compiles per-variant; toon/transparent families add passes |
| Renderers per avatar | p50 4 SMR, p90 20, max 28 | Each SMR is its own skinning dispatch |

PC: SRP batcher makes repeated materials on the same shader cheap, but a **skinned** renderer still cannot be
batched with another skinned renderer. Draw calls track submeshes × eyes unless the XR path uses single-pass
instanced rendering. `[INFERENCE]` 20 submeshes is comfortable on PC and marginal on Quest once NPCs and level
geometry are added.

Quest: doc 23's review threshold is <150 batches/eye comfortable, >500 a red flag. An avatar at 20 submeshes is
~13% of the comfortable budget for one character. A 70-material avatar is not shippable for Quest without merging.

### 4.2 Texture memory and compression

| Metric | Corpus fact |
|---|---|
| Texture bytes | 2,935.9 MiB (90.3% BC, 9.7% uncompressed) |
| ≥4096 px textures | 43 |
| Worst texture payload | 149.3 MiB (`wakahimehitsukuver1.00`) |
| Worst compressed payload | 120.1 MiB (`vellechikon`/`vellechikonbig`, 28 textures) |
| Worst uncompressed-heavy | 66.0 MiB in each Nekomata bundle (2048² RGBA32 diffuse + face) |

PC uses BC1/BC3/BC7 (4–8 bpp). Quest uses ASTC (8 bpp at 4×4, 3.56 bpp at 6×6, 2 bpp at 8×8) and the SDK
requires ASTC as the Android default `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/MarrowGenericValidationRules.cs:79-84]`;
the bit-rate table is in `23-quest-build-performance.md` §6.2. Add ~33% for the full mip chain.

`[INFERENCE]` A 2048² BC7 texture is ~5.3 MiB with mips; the same texture at ASTC 6×6 is ~1.9 MiB. Quest therefore
rewards re-importing rather than shipping the PC block data. Uncompressed RGBA32 is 32 bpp on both platforms and
is the one format that can blow the Quest texture-streaming budget (512 MB on Quest Performance, 1280 MB on the
Quest 3 profile) from a single avatar.

The packer also forces `isReadable = false` on non-package textures at pack time
`[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamTool.cs:288-295]`. Any avatar workflow that reads
pixels at runtime (custom shaders, thumbnail generation) breaks after packing, independent of performance.

### 4.3 Mesh, skinning, and bones

Measured: p50 90 bones/renderer, p90 255, 44 bundles >128, 15 >256, 2 >500 (max 1,166 with 1,517 transforms).
Quest's preset uses **4 skin weights** (doc 23 §4.1). More bones do not change the per-vertex weight count, but they
do increase the bone matrix palette, hierarchy updates, and skinning bandwidth; a 1,166-bone avatar also means a
1,517-object hierarchy to instantiate and cull.

`[INFERENCE]` At 90–128 bones an avatar is unremarkable. At 300+ bones the skeleton itself is a measurable share
of spawn and per-frame cost, and at 1,166 bones the avatar is larger than many NPC rigs. The shipped 1,166-bone
avatar proves there is no hard engine rejection at that count, not that it is cheap.

### 4.4 Blendshapes

Unity keeps blendshape channel data alongside the mesh; weights only upload when they change. Memory is paid
regardless. Corpus: 73 bundles have shapes, 19 >500, 5 >1,000, max 2,324. Two concrete sizes:

| Avatar | Shapes | Serialized mesh | Vertices (all LODs) | Bundle |
|---|---|---|---|---|
| `meat.ExtendedSdkStuff/neme1` | 1,980 | 574.9 MiB | 128,865 | 376.4 MiB |
| `Allie.AllieShinano/allieshinanodm` | 2,276 | 51.0 MiB | 80,597 | 27.9 MiB |
| `asleeponduty.SleepyTech/hk416` | 576 | 288.4 MiB | 39,365 | 193.0 MiB |
| `Anime.Generic/001` | 423 | 69.4 MiB | 57,900 | 55.9 MiB |

`hk416` is the cleanest warning: 39k vertices is modest, but 192 shapes on each of three meshes produces a 193 MiB
bundle and a 141.7 MiB `body` mesh. A face-only shape set on a 5k-vertex head is cheap; full-body corrective shapes
on a 20k-vertex body are not.

### 4.5 LOD coverage

Only 11/155 bundles contain a `LODGroup`; 8 models total (Alrauna 6 bundles = 3 models × 2 scales, Allie 1, BetterBooths 1,
Extended 3). Every other avatar renders LOD0 at every distance. Measured examples:

| Avatar | LOD0 tris | LOD1 | LOD2 | LOD3 | LOD3/LOD0 |
|---|---|---|---|---|---|
| `Alrauna/alrahs` | 179,910 | 73,843 | 49,246 | 31,148 | 17% |
| `Allie/allieshinanodm` | 65,162 | 29,323 | 16,290 | 6,600 | 10% |
| `meat.ExtendedSdkStuff/neme1` | 83,614 | 54,348 | 35,325 | — | 42% (LOD2/LOD0) |
| `meat.BetterBooths/optimizednanover1` | 69,260 | 39,963 | 17,035 | 9,071 | 13% |

Alrauna's LOD1 is still 41% of LOD0, which is weak decimation; Allie's 4-level chain is the model to copy. Quest's
LOD bias is 1 and max LOD level 0, so authored transitions are honored (doc 23 §5).

### 4.6 Animator, audio, cloth, particles

| Component | Corpus |
|---|---|
| Animator | **155/155** bundles (one per avatar prefab) |
| AnimationClips | 269; 16 bundles; max 87 (`nanoshinanomeat`) |
| AudioClips | 1,534; 65 bundles; max 49 (`soldierblu`/`soldierred`) |
| Cloth / softbody | **0** |
| ParticleSystem / Canvas / Camera | **0 / 0 / 0** |
| Rigidbody | 1 (`gordonfreemanredux(hl2)` only) |

Avatars in this corpus are pure skinned meshes + animator + audio. There is no cloth or softbody to profile, and
no runtime particle cost. The audio cost is real but bounded: one sampled TF2 clip is `DecompressOnLoad`, 44.1 kHz,
0.78 s. `[INFERENCE]` if all 36–49 voice clips decode on load, that is several MiB of PCM per avatar, multiplied by
whatever the menu has cached.

### 4.7 Load time and spawn hitch

No load timings were captured. Static proxies that predict a hitch:

- On-disk bundle size (p99 362 MiB, max 376 MiB) — LZ4 decompression and Addressables dependency resolution.
- Serialized mesh bytes (max 575 MiB for `neme1`) — deserialization allocates before any frame renders.
- Bone/hierarchy size (max 1,517 transforms) — instantiation and `Animator` binding.
- `Avatar.PrecomputeAvatar(float eyeHeight)` / `RefreshBodyMeasurements()` / `UpdateBlender()` are the runtime
  entry points that rebuild measurements and the body blender after a swap
  `[game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.VRMK.Avatar]`.
- `RigManager.SwapAvatarCrate(Barcode, bool cache = false, Action<bool>)` keeps an `_avatarCache`
  (`SerializableDictionary<Barcode, Avatar>`) and an `_avatarOnDeck` field, so repeated swaps can avoid reloading
  `[game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.Marrow.RigManager]`. The first swap and uncached swaps pay full load.

`[UNVERIFIED]` Exact call order and whether `PrecomputeAvatar` runs on the main thread; the native method bodies are
not visible in the interop assembly.

## 5. Optimization recipes

Every recipe lists **what to change**, **what to measure before/after**, and **why it matters here**. Thresholds are
`[INFERENCE]` review guidance unless a measured corpus value is quoted.

### 5.1 Texture diet (highest leverage)

1. Budget by role, not by source resolution: face/eyes 2048², body 2048², hair 1024², clothing 1024², masks 256–512².
   4096² only for a hero face that fills the screen.
2. Import color as BC7 (PC) / ASTC 6×6 (Quest); normal maps BC5/ASTC; masks BC4/ASTC; **never RGBA32** for color.
   The corpus has 281 MiB of ≥512 px uncompressed textures, including a 149.3 MiB avatar.
3. Pack body+clothing into one atlas per shader family. This reduces both texture count and material count.
4. Keep mipmaps and streaming **on**; the packer will strip `isReadable` anyway
   `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/TextureStreamTool.cs:288-295]`.
5. Measure: `Texture2D.m_CompleteImageSize` sum before/after; Unity Profiler `Texture Memory`/`TextureStreaming`
   in a development build; OVR Metrics texture/fill counters on device.

Expected: 4096² RGBA32 → 2048² BC7 is a **16×** byte reduction (64 MiB → 4 MiB before mips). `wakahime` alone
would drop from 149 MiB to single-digit MiB.

### 5.2 Blendshape diet

1. Delete shapes that no BONELAB system drives (facial visemes, mocap shapes, unused ARKit/VRChat sets). A face
   with 50 useful shapes does not need 300.
2. Separate face/head meshes from body meshes so body deformation does not carry facial channels; doc 12 already
   requires `headMeshes`/`bodyMeshes` separation for correct rendering.
3. Cap full-body corrective shapes. 192 shapes × 20k vertices is the `hk416` failure mode; keep body shapes under
   ~50 unless the avatar is facially driven.
4. Measure: mesh serialized bytes and `m_Shapes.shapes` count per mesh; bundle size before/after; profiler
   `Mesh`/`Animation` memory. A useful gate: if mesh serialized bytes exceed texture bytes by 2×, shapes are the cause.

### 5.3 Geometry and LOD

1. LOD0 target 30–80k tris for a player avatar; 100–150k only for a hero model. 34 bundles exceed 100k.
2. Author 3 levels: LOD1 ≈ 50–60% tris, LOD2 ≈ 20–30%, LOD3 ≈ 8–12%. Copy Allie's chain (65k → 29k → 16k → 6.6k),
   not Alrauna's shallow LOD1 (180k → 74k = 41%).
3. Remove hidden faces under clothing/hair; merge submeshes that share a material.
4. Do not rely on the crate `MaxLODLevel`/`PreviewMeshQuality` to fix gameplay LODs: those only affect the generated
   preview mesh `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:47-58,128-136]`.
5. Measure: summed vs LOD0-only triangles (the SDK crate inspector shows preview/full ratios
   `[src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CratePreview.cs:58-73]`); Frame Debugger/Profiler `Batches`;
   OVR Metrics vertices/GPU time.

### 5.4 Bones and hierarchy

1. Keep the humanoid set + fingers + 1–2 twist bones per limb. The corpus median is 90; 128 is a comfortable cap.
2. Delete leaf/accessory bones that no skin weights reference; they inflate the 1,517-transform worst case.
3. Re-target accessory meshes to nearby bones instead of adding a bone per prop.
4. Measure: `SkinnedMeshRenderer.m_Bones` max, `Transform` count, spawn time, and profiler `Animators`/`Skinning`.

### 5.5 Materials and submeshes

1. Target ≤8 materials per avatar for PC, ≤4 for Quest. 29 avatars exceed 10; the max is 70.
2. Merge by shader family; keep one transparent/clip material if possible (transparent toon passes are overdraw).
3. Avoid `Universal Render Pipeline/Complex Lit` and per-part toon variants; prefer `SLZ/LitMAS` or a single toon
   family. 17 unresolved shader references are an install-fragility signal too.
4. Measure: material count, distinct shaders, `SetPass Calls`, Frame Debugger draw-call list.

### 5.6 Scale variants and duplicate payloads

The corpus ships scale as **separate full bundles** with different root `localScale`:

| Pack | Bundles | Root scale | Payload |
|---|---|---|---|
| Mamehinata | 4 | 1.0 / 1.292 / 2.137 / 5.103 | 4 × 7.37 MiB |
| Nekomata | 2 | 1.074 / 1.174 | 2 × 18.1 MiB |
| Alrauna | 6 (3 models × 2) | 1.0 / 1.5 | 6 × 14–19 MiB |
| Allie | 4 bundles / 3 crates | 1.0 / 1.15 / 1.25 / 1.25 | 12.4–27.9 MiB each |

Recommendation: ship **one or two** meaningful sizes, not four near-identical ones (Nekomata's two sizes differ by
~9% scale for double the disk). `Avatar.PrecomputeAvatar(float eyeHeight)` consumes an eye height derived from the
avatar `[game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.VRMK.Avatar]` `[INFERENCE]`, and separate crates remain the supported
authoring model per doc 12; the optimization is to stop at the sizes players actually use.

### 5.7 Quest profile

The SDK validates ASTC only; it does not cap bones, texture size, materials, or LODs (doc 23 §1). A practical
Quest profile `[INFERENCE]`:

| Setting | Target |
|---|---|
| Texture format | ASTC 6×6 body/face, 8×8 props; no RGBA32/RGB24 |
| Max texture | 2048² (4096² face only) |
| LOD0 tris | ≤60k; require LOD1 at ≤50% and LOD2 at ≤25% |
| Bones | ≤128; ≤4 weights |
| Materials | ≤4–6; one shader family |
| Blendshapes | ≤100 total; face-only |
| Audio | stream long clips; cap decompressed voice sets |
| Colliders | none on the visual mesh (avatar collision is game-side) |
| Bundle | <100 MiB; ideally <30 MiB |

Verify on device, not in Editor: doc 23 §7.3 lists the adb/Profiler/OVR Metrics workflow. At minimum capture
`Batches`, `SetPass Calls`, triangles, GPU time, `TOTAL PSS`, and `TextureStreamingSummary` after 5–10 minutes.

#### Before/after checklist

| Measure | Before | Pass condition |
|---|---|---|
| Avatar bundle MiB | from `scan`/file size | <100 PC, <30 Quest |
| Texture MiB | `m_CompleteImageSize` sum | <50 MiB |
| Max texture dim | scan | ≤2048 (face 4096 max) |
| LOD0 triangles | LODGroup/probe | ≤80k PC, ≤60k Quest |
| LOD1 ratio | probe | ≤60% of LOD0 |
| Bones | `m_Bones` | ≤128 |
| Blendshapes | `m_Shapes.shapes` | ≤100 |
| Materials | count | ≤8 PC, ≤4 Quest |
| Preview mesh | crate inspector | ≤10% of LOD0 tris |
| Spawn hitch | frame capture | no >1-frame stall on swap |

## 6. Case studies

Selected for coverage: shared-asset minimal, small modular, anime/high-bone, LOD-heavy, blendshape-heavy,
multi-size, and "looks small but is heavy." All metrics are from the local files; no reputation claims.

### 6.1 `OskSir.HalfLifePack` — shared-asset minimalism

- 18 avatar crates; 10 dedup stubs **0.018–0.028 MiB**, eight real bundles **1.28–25.88 MiB** (60.4 MiB total); pack **1,254.7 MiB (1.225 GiB)**.
- Example `gordonfreemanredux(hl2)`: 26 `SkinnedMeshRenderer`, **86 bones**, 141 transforms, 1 AudioClip, **0 meshes /
  0 textures / 0 materials in the avatar bundle**, root scale 1.0.
- Shared payload: `deduped_assets_texture2d` **187.9 MiB**, `deduped_assets_gameobject` **141.4 MiB**; 3,768 files
  across 140 dedup folders corpus-wide.
- Copy: one shared material/texture pool for a large character roster is the cheapest disk design in the corpus.
- Avoid: a single missing dedup bundle breaks every avatar at once, and the avatar bundles are useless in isolation.
  Attribution in per-avatar tools under-reports by orders of magnitude.

### 6.2 `nitwit.TF2AvatarPack` — small and modular

- 39 crates; avatar bundles **1.40–5.75 MiB** (median 3.66); `heavyblu` is 4.01 MiB.
- `heavyblu`: 2 SMR, **5,049 verts**, 7,188 tris, **79 bones**, 123 transforms, 3 materials, **36 AudioClips**,
  no LODGroup, DXT1/DXT5 textures (3.9 MiB, 1024–2048 px), shader `SLZ/LitMAS/LitMAS Standard`, root scale 1.0.
- Copy: low poly count, few materials, one shader family, tiny bundle; ideal PC/Quest baseline shape.
- Avoid: 36–49 audio clips per avatar (the sampled clip is `DecompressOnLoad`); a large roster multiplies decoded PCM. No LOD means LOD0 at
  every distance, but LOD0 is only ~7k tris, so the omission is tolerable.

### 6.3 `Anime.Generic/001` — high-bone anime avatar

- 55.91 MiB bundle; **57,900 verts / 79,127 tris**; **1,166 bones**, **1,517 transforms**; 12 materials; 423 shapes.
- Textures 26.7 MiB across 11 (2048² body/face, 1024² costume, etc.); preview bundle separate.
- `Face` mesh: **53.0 MiB serialized for 4,915 vertices** — blendshape channels dominate the face, not geometry.
- Root scale 1.3; no LOD.
- Copy: efficient visible geometry for a stylized anime look; 79k tris is mid-corpus.
- Avoid: 1,166 bones and 1,517 transforms. This is the corpus's bone-count outlier; spawn/skinning cost is paid even
  when the avatar is idle. Also avoid 53 MiB of face shapes unless facial tracking is the point.

### 6.4 `Alrauna.AlraunasAvatarsLite/alrahs` — proper LOD chain

- 19.39 MiB bundle; 261,282 verts / 334,147 tris summed over **4 LOD levels**; 195 bones; 4 materials; 7 shapes.
- LOD0 179,910 tris → LOD1 73,843 → LOD2 49,246 → LOD3 31,148.
- Textures 12.7 MiB (7 textures, 4096×2048 body atlas); shader family `Mabel/Toon`; root scale 1.0.
- Copy: 4-level LOD and only 4 materials for a 180k-tri character; the LOD1 still has 41% of LOD0, so decimation can
  be more aggressive on hair/body.
- Avoid: 4096 body texture for a non-hero avatar; LOD1 ratio is shallow.

### 6.5 `Allie.AllieShinano/allieshinanodm` — best LOD + shape warning

- 27.85 MiB bundle; **80,597 verts** summed; LOD0 65,162 → LOD1 29,323 → LOD2 16,290 → LOD3 6,600 tris.
- 104 bones, 15 SMRs, 3 materials, **2,276 blendshapes** (second-largest; corpus max 2,324 in `meat.BetterBooths/optimizednanover1`), 27.2 MiB textures, root scale 1.25.
- Serialized mesh **51.0 MiB**; body mesh 23.1 MiB for 9,988 verts.
- Copy: 4-level, 10%-of-LOD0 chain; only 3 materials; compact skeleton.
- Avoid: 2,276 shapes is the second-largest corpus count (max 2,324). The same pack ships four scale bundles (1.0/1.15/1.25/1.25) for three
  crates; the extra 1.15 m bundle has no crate, and two 1.25 m variants exist (tallest vs DM outfit).

### 6.6 `meat.ExtendedSdkStuff/neme1` — blendshape explosion

- **376.44 MiB** bundle — largest in the corpus.
- **128,865 verts / 173,287 tris** summed over 3 LODs; LOD0 83,614 → LOD1 54,348 → LOD2 35,325.
- **305 bones**, 327 transforms, 16 SMRs, **2 materials**, **1,980 shapes**, 11.4 MiB textures, root scale 1.0.
- Serialized mesh **574.9 MiB**; `Body` alone **203.0 MiB for 9,661 vertices**; LOD meshes 134.8/91.6 MiB.
- Copy: 2 materials and a real 3-level LOD chain for a 300-bone stylized avatar.
- Avoid: 1,980 full-body shapes. This is the single clearest case that "few polygons + small textures" does not mean
  "small avatar." Any Quest build of this would need shape reduction first, before texture work.

### 6.7 `asleeponduty.SleepyTech/hk416` — small textures, huge shapes

- **193.01 MiB** bundle; 39,365 verts / 46,218 tris; **201 bones**; 11 materials; **576 shapes**; 1.3 MiB textures
  (11 × 1024² DXT1/DXT5); no LOD; root scale 1.0.
- Serialized mesh **288.4 MiB**: body 141.7 MiB, head 94.3 MiB, hair 52.4 MiB; each mesh has **192 shapes**.
- Copy: texture discipline is excellent — 11 small DXT textures and a coherent 11-material set for a techwear look.
- Avoid: 192 shapes on body + head + hair. Shrinking textures further would save almost nothing; deleting shapes is
  the only meaningful optimization.

### 6.8 `Lightmaxifrvr.Mamehinata` — multi-size duplication

- 4 crates and 4 avatar bundles, each **7.37 MiB**; root scales **1.0 / 1.292 / 2.137 / 5.103**.
- One bundle: 35,809 verts / 56,869 tris; 99 bones; 5 materials; 253 shapes; **45.7 MiB of texture data** across
  4096² Item/Hair/Outfit + 2048² Body; no LOD; `SLZ/Anime`/toon family.
- Copy: very small mesh payload and a compact 99-bone rig; good example of a low-cost base mesh.
- Avoid: three 4096² textures on a small avatar, no LOD, and four near-identical scale bundles. The 5.103× "GIANT"
  variant is the same geometry and textures but covers far more screen, so fill/overdraw scales with the room.

### 6.9 Quest-readiness read of the corpus (no on-device test)

No `Android/` pallet folder exists under Mods, so **none of these avatars was tested on Quest here**. `[INFERENCE]`
ranking by static profile:

| Avatar | Likely Quest status | Reason |
|---|---|---|
| TF2 `heavyblu` | closest | 7k tris, 79 bones, 3 materials, 4 MiB |
| Alrauna `alrahs` | needs texture work | good LODs, but 195 bones and 4096 texture |
| Allie `dm` | needs shape/LOD work | good LODs, 2,276 shapes |
| Mamehinata | needs texture/LOD work | 3×4096 textures, no LOD |
| `neme1`, `hk416` | not viable | 288–575 MiB serialized blendshape data |
| `Anime.Generic/001` | not viable | 1,166 bones, 53 MiB face shapes |

The block is not triangle count in most cases; it is texture bytes, blendshape memory, and bone/hierarchy size.

## 7. Failure and performance signatures

| Symptom | Static fingerprint in this corpus | Likely cause | Cross-link |
|---|---|---|---|
| Hitch or freeze on avatar swap | bundle 190–376 MiB; serialized mesh 288–575 MiB; 1,500+ transforms | LZ4 decompress + mesh/blendshape deserialization + `PrecomputeAvatar` | 34 §4.4 |
| Long first load, okay afterwards | large bundle cached by `RigManager._avatarCache` after first swap | uncached Addressables load | 34 |
| Memory pressure / lowmemorykiller on Quest | 149 MiB uncompressed textures; 2,324 shapes; 4k textures | texture bytes and shape channels exceed PSS/texture budget | 23 §7 |
| Invisible or pink materials after install | 17 unresolved shader refs; Mabel/SLZ toon families | shader lives in missing dependency or stripped variant | 33, 24 |
| Overdraw / fill cost | transparent toon + 28 textures + 5.1× scale | alpha passes and screen coverage, not triangles | 24 |
| No LOD benefit at distance | 144/155 bundles lack `LODGroup` | no authored LODs; crate `MaxLODLevel` only affects preview | 12 §9.5 |
| High draw calls with few polys | 70 materials / 81 submeshes | per-part materials and submeshes | 12, 23 §5 |
| Face/hair-only avatar is huge | 53 MiB face mesh for 4,915 verts | blendshape channels on a dense head | 12 |
| Menu stutter while browsing | `cachedPreviews` retains `Avatar` per barcode; preview bundles 50 MiB total | repeated preview instantiation/retention | 30 |
| Audio memory creep after swaps | 36–49 clips per TF2 avatar; sampled clip is `DecompressOnLoad` | decoded PCM voice sets | 32 |
| Duplicate disk use | 4 × 7.37 MiB identical Mamehinata bundles; 2 × 18.1 MiB Nekomata | scale variants packed as separate full assets | 12 §9.5 |
| Avatar has no collision | all crates `colliderBounds` zero; 2 avatars only | colliders are game-generated, not authored per avatar | 12 |

## 8. Review and release checklist

Use this as a gate before packing a pallet. Every line has a measurement, not a vibe.

- [ ] **Scale** — root prefab `localScale` is intentional (1.0 for normal); separate crates only for sizes players use;
      eye height/eye bones validate in the Avatar inspector `[src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:530-590]`.
- [ ] **Bones** — humanoid set complete; `wristLf`/`wristRt` assigned; no missing required bones
      `[src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:545-590,594-603]`; max bones ≤128 (PC) / ≤128 (Quest).
- [ ] **Body/head/hair arrays** — at least one `bodyMeshes`; face/hair separated so blendshapes stay off the body
      `[src: Scripts/SLZ.Marrow.Editor/SLZ.VRMK/AvatarEditor.cs:607-625]`.
- [ ] **Shaders** — one family, no unresolved refs, no `Complex Lit`; Quest build has the shader in the pallet or
      the SLZ shader folder (`Assets/SLZShaders`); no runtime `renderer.material` clones.
- [ ] **Textures** — ≤2048² body, ≤4096² face only; BC7/DXT5 or ASTC; zero RGBA32/RGB24 color; mips/streaming on;
      total ≤50 MiB (PC) / ≤25 MiB (Quest).
- [ ] **Geometry** — LOD0 ≤80k tris (PC) / ≤60k (Quest); LOD1 ≤60% and LOD2 ≤25%; no hidden faces; submeshes merged.
- [ ] **Blendshapes** — audit every shape against a consumer; ≤100 total; face-only; mesh bytes not dominated by shapes.
- [ ] **Materials** — ≤8 (PC) / ≤4 (Quest); one transparent material maximum.
- [ ] **Colliders** — none on the visual hierarchy; `colliderBounds` zero unless the crate genuinely needs bounds;
      avatar body collision is handled by the game, not by crate bounds `[INFERENCE]`.
- [ ] **Preview** — inspector preview/full tri ratio ≤10%; preview mesh present in `packedAssets`; `PreviewMeshQuality`
      left at default unless the preview is genuinely too heavy.
- [ ] **Audio** — cap voice lines; prefer streaming/compressed for long clips; check decoded PCM for 30+ clips.
- [ ] **Multiplayer** — avatar barcode sync only; no avatar-specific networked props; LabFusion does not patch
      `Avatar`-parented entities (doc 25 §7.3). Test a swap while connected.
- [ ] **Package size** — recount the pallet folder; check for orphan bundles and duplicate scale payloads.
- [ ] **Licensing/attribution** — creator handle, source model license, texture/shader licenses recorded in the pallet
      description; no ripped assets; follow the original model's redistribution terms.

## 9. Gotchas

- **Blendshape counts are per mesh and sum across the prefab.** `hk416`'s 576 = 192 shapes × 3 meshes; quoting 576
  as "one mesh's shapes" overstates the per-mesh cost but correctly describes the avatar.
- **`mesh_mib` is serialized bytes, not GPU memory.** It includes blendshape channels and is measured before LZ4;
  a 575 MiB mesh can live in a 376 MiB bundle.
- **`tex_mib` includes mips.** A 2048² BC7 texture is ~5.3 MiB, not 4 MiB.
- **Summed triangles overcount LOD avatars.** Alrauna's 334k is 180k + 74k + 49k + 31k, not a 334k LOD0.
- **Zero colliders is normal.** The game generates avatar collision; `_colliderBounds` is for crate preview/bounds,
  and all 154 crates serialize zeros.
- **`MaxLODLevel` is not a gameplay LOD switch.** It selects which authored LOD `MeshCroncher` bakes into the
  preview mesh `[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/GameObjectCrate.cs:47-58,128-136]`.
- **Scale variants duplicate all assets.** Separate crates are required by the authoring model, but four sizes of
  one anime avatar means four full payloads; choose sizes deliberately.
- **Dedup packs make per-avatar scans lie.** `HalfLifePack` avatar bundles are 0.02 MiB; the real meshes/textures are
  in `deduped_assets_*`.
- **Crunched textures still exist.** DXT1/DXT5-crunched (41 textures) decode at load; prefer uncompressed BC7/BC3.
- **A 4k texture is not automatically wrong, but on Quest it is.** 16 MiB BC7/64 MiB RGBA32 before mips for one map;
  three of them exceed the avatar's entire sensible budget.

## 10. Verification notes

- Parsed all **88** pallets with Python `json` (83 schema-v2 `*.pallet.json` + 5 schema-v1 `pallet.json`, resolving
  `t:2` through the v1 `types` table); counted **154** avatar crates, **152** distinct titles, **41** avatar-bearing
  pallets, 132 SDK 1.2.0 + 14 SDK 1.1.0 + 8 legacy crates.
- `python tools/scan_avatars_perf.py` loaded all **155** `*_avatars_assets_avatar/*.bundle`; 0 fatal errors. Per-bundle
  metrics include size, texture count/bytes/formats/dims, mesh/vertex/triangle counts, max bones, transforms,
  materials/shaders, blendshapes, animation/audio clips, LODGroups, colliders.
- `python scan_avatar_textures.py` loaded the same 155 bundles and emitted all **1,471** textures with format,
  dimensions, and `m_CompleteImageSize`; aggregate 2,935.9 MiB, 90.3% BC / 9.7% uncompressed.
- `python` size pass over `*_avatars_assets_previewmesh`: 155 bundles, 50.0 MiB total, p50 0.18 MiB, max 3.14 MiB.
- Case probes loaded 8 specific bundles with UnityPy and read `ObjectReader.byte_size`, `m_Shapes.shapes`,
  `SkinnedMeshRenderer.m_Bones`, `LODGroup.m_LODs`, and the avatar MonoBehaviour typetree; per-LOD triangle counts
  were computed from each `LODRenderer.renderer.m_Mesh`.
- Root scales were read from the prefab Transform hierarchy via the Avatar MonoBehaviour typetree
  (`wristLf` identifies the script). Mamehinata 1.0/1.292/2.137/5.103; Nekomata 1.074/1.174; Alrauna 1.0/1.5;
  Allie 1.0/1.15/1.25/1.25.
- Read SDK source: `GameObjectCrate.cs`, `MeshCroncher.cs`, `CratePreview.cs`, `AvatarEditor.cs`,
  `MarrowGenericValidationRules.cs`, `TextureStreamTool.cs`.
- Read game interop: `Il2CppSLZ.VRMK.Avatar` (`PrecomputeAvatar`, `RefreshBodyMeasurements`, `UpdateBlender`,
  `ComputeMass`, `ComputeBaseStats`), `Il2CppSLZ.Marrow.RigManager` (`SwapAvatarCrate`, `_avatarCache`,
  `_avatarOnDeck`), `Il2CppSLZ.UI.AvatarsPanelView` (`cachedPreviews`, `previewAvatar`, `previewTransform`).
- Component census: 0 Cloth, 0 ParticleSystem, 0 Canvas, 1 Rigidbody; 155 Animators.
- No Unity Editor, game launch, asset upload, or device measurement was performed. All Quest statements are
  budget guidance from doc 23's preset and Meta's published limits.

## 11. Open questions

- Actual GPU frame time and VRAM delta of the 376 MiB `neme1` avatar on PC and Quest; only static bytes are known.
- Whether `PrecomputeAvatar` and blendshape upload are main-thread costs at swap, and how much of the 575 MiB mesh
  is resident after the swap.
- How `AvatarsPanelView.cachedPreviews` evicts (or fails to evict) when browsing dozens of avatars; the dictionary
  has no visible cap in the interop fields.
- Whether the game deduplicates identical scale-variant assets at runtime or loads each bundle separately.
- How Quest's ASTC re-import changes the measured bundles; no Android pallet is installed to compare.
- Whether `SLZ/LitMAS`, `SLZ/Anime`, and `Mabel/Toon` have equivalent Quest fallbacks or stripped variants in a
  given build; 17 unresolved shader references already show how fragile the dependency graph is.
