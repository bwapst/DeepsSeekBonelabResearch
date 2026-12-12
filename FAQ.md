---
title: FAQ — fastest correct answers
applies_to: Marrow SDK/Backlot/Extended, BONELAB 1.744.58126
confidence: high
last_verified: 2026-12-10
---

# FAQ

Short answers with the doc that has the detail. If an answer here conflicts with a topic doc + source, the topic doc wins.

## Setup

**Which Unity?**
`2021.3.16f1`, 3D **Built-in Render Pipeline** Core template. Not URP. See `01-ecosystem-and-setup.md`.

**How do I install the official SDK?**
Add scoped registry `SLZ` → `https://registry.stresslevelzero.com` with scopes `com.stresslevelzero`, `com.unity.render-pipelines`, `com.unity.shadergraph`; install Marrow SDK + Marrow Backlot from My Registries; set the BONELAB install path. See `01` §3.

**How do I install Extended?**
Git package `https://github.com/notnotnotswipez/MarrowSDKExt.git` + the MAINTAINED repo zip into `Assets/`; do **not** install official SDK/Backlot; use Backlot Standalone if needed. See `05-extended-sdk.md`.

**Where do content mods go?**
`%USERPROFILE%\AppData\LocalLow\Stress Level Zero\BONELAB\Mods\<Author>.<Pallet>`. Code mods go to `<game>\Mods` instead. See `07` §5/§10.

**How do I make a custom NPC without shipping game assets?**
Spawn a vanilla donor crate at runtime (Null Body, Ford, Crablet, …), keep its `AIBrain`/behaviour/ragdoll/Animator, and replace only the visual mesh (rebind to the donor's `Physics` bodies with `SkinnedBoneRebind`) and the `SubBehaviourSfx` clip banks with assets you authored. Never redistribute the donor prefab, controller, clips, or textures. See `39-custom-npcs-from-donor-ai.md` and `40-npc-model-and-audio-replacement.md`.

**How does BONELAB find or update a mod repository?**
Forklift reads `repositories.txt` (one URL per line) from the game's persistent-data directory; each repository is a `mod-repo#0` JSON whose `mod-listing#0` entries carry a pallet barcode, version, and `pc`/`oculus-quest` download targets. Updates compare the listing version with the installed pallet, so bump the pallet `version` on release. See `38-mod-distribution-and-repositories.md` §3–§7.

**How do I update a mod without restarting?**
Repack, copy the folder, then `aw.reload` in the DevMode WebSocket console (`ws://127.0.0.1:50152/console`). `level.reload` re-enters the level. See `07` §10.

## Authoring

**How do I create a pallet and level?**
Asset Warehouse → `Create Pallet+` → select pallet → `Create Level Crate`. See `07` §2.

**How do I spawn a vanilla item in my level?**
Drag the Spawnable Crate from the Asset Warehouse into the scene (creates a `CrateSpawner`), parent it under the triggering Zone, or use Manual Mode + a Zone Event calling `SpawnSpawnable()`. See `02` and `13`.

**How do I make a custom gun/NPC?**
Only with Extended SDK (or a code mod). Build the prefab from the Minimal Rifle example, keep the game component set, assign it to a `SpawnableCrate`. See `05` and `05b`.

**How do I make an avatar?**
Humanoid FBX → prefab → `SLZ.VRMK.Avatar` component (body meshes, wrist bones, eye center) → `AvatarCrate` → pack. See `12-avatar-and-rig-authoring.md`.

**Do avatars blink, move their eyes, or lip-sync?**
NPCs do: `PuppetMasta.BehaviourHead` drives `RealisticEyeMovements.EyeAndHeadAnimator` for eye look/blinks and `SubBehaviourFaceanim` for face clips. Player and custom avatars get **no** automatic face driver — the shipped game has no viseme/lip-sync/ARKit subsystem; LabFusion only flaps the jaw from voice amplitude. See `37-avatar-animation-and-face-tracking.md` §2.3, §3, §6.

**How do I wire a button to a light?**
Fixture DataCard into the scene → `EventActuator` input from the fixture's circuit → set High/Low thresholds → add the Light GameObject to Input Rose/Fell events. See `13` §4.

**How do I make a zone event?**
`GameObject → MarrowSDK → Zone Event`, add Player BoneTag as activator, wire On Zone Enter/Exit/OneShot actions. See `13` §3.

**Why does `CrateSpawner.SpawnSpawnable()` throw?**
It is hollow in the SDK by design; the game implements it. Don't call it from editor tooling. See `AGENTS.md` invariant 2.

**Why are custom spawnables "unsupported"?**
The SDK has no `SpawnPolicyData`/spawn implementation; the game owns the spawn pipeline. Extended adds the missing game-side types. See `02` "Known issue" and `05`.

## Runtime/code

**How do I get the player?**
`BoneLib.Player.RigManager`/`Head`/hands, after a level loads. Gate on `Hooking.OnLevelLoaded`; they are null in `OnInitializeMelon`. See `06` §3.

**How do I spawn a crate from code?**
Resolve with `AssetWarehouse.Instance.TryGetCrate<SpawnableCrate>(barcode, out var crate)`, then `HelperMethods.SpawnCrate(crate.Barcode.ID, pos, rot, Vector3.one)`. Pass scale explicitly. See `06` §5 and `14`.

**How do I patch a gun/health method?**
Harmony patch the **game interop** type (`Il2CppSLZ.Marrow.Gun`, `Player_Health`), not the SDK type. Annotated patches apply automatically; log success. See `06` §4 and `14`.

**How do I add a BoneMenu entry?**
`Page.Root.CreatePage("My Mod", Color.cyan)` in `OnInitializeMelon`, then `CreateFunction/CreateBool/...`. See `06` §3 and `14`.

**How do I compile a mod?**
`net6.0` class library referencing `MelonLoader\net6\*`, `Il2CppAssemblies\*`, and `Mods\BoneLib.dll`; `dotnet build`. See `06` §6 (compile-verified template).

**How do I know which game type/member exists?**
`ilspycmd -l c`/`-t Il2Cpp...` on `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies`. See `11` lookup cookbook.

## Data/debug

**How do I inspect a built pallet?**
Read `<barcode>.pallet.json` (serialized object graph), `catalog_<barcode>.json` (Addressables), and the manifest. See `10-file-formats-and-serialization.md`.

**Where are the logs?**
Unity Console (packing), `MelonLoader\Latest.log` (code mods), `%LocalLow%\Stress Level Zero\BONELAB\Player.log` (game). See `08`.

**Why did my avatar/level disappear after a patch?**
Version/serialization drift or missing dummy scripts. Re-check the SDK/Extended fork for the current patch, re-import dummies, re-pack. See `08` §4.

**What breaks when barcodes change?**
Every serialized `CrateReference`/`DataCardReference` and save/mod reference to that barcode. Treat barcodes as stable IDs. See `02` gotchas.

**Can I use the official SDK and Extended together?**
No — duplicate `SLZ.Marrow` types/assemblies. Pick one. See `05`.

**What is the one thing most agents get wrong?**
Treating the SDK as the runtime. It is an authoring facade; the game's IL2CPP assembly is the implementation. See `16-sdk-source-tour.md` §4.
