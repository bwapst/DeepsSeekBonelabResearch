---
title: Audio and VFX authoring (BONELAB / Marrow)
applies_to: Marrow SDK 1.2.0 / 1.2.1, Extended 1.2.1, Backlot 1.2.0, BONELAB 1.744.58126
confidence: high for type/field/API facts; medium for runtime routing behaviour (IL2CPP interop exposes signatures, native bodies are opaque)
last_verified: 2026-12-11
---

# Audio and VFX

Scope: audio **data cards**, the runtime audio graph (`Audio3dManager`, `Audio2dManager`, `AudioPlayer`, `ManagedAudioPlayer`), zone music/ambience, impact & surface audio, gun/NPC/vehicle SFX, and VFX (`VFXCrate`, `VFXSpawnable`/`VFXSpawnPolicy`, pooled effects, decals, `ParticleTint`, `SpawnEffects`). Level/zone wiring basics: `13-level-authoring-deep.md`; gun prefabs: `05b-extended-weapon-authoring.md`; NPCs: `18-npc-creation.md`; vehicles: `21-vehicles-physics-destruction.md`; Quest budget: `23-quest-build-performance.md`.

Path conventions: `src:` citations are relative to the SDK package root `com.stresslevelzero.marrow.sdk@1.2.0`, unless they start with `ext/`, in which case they are relative to `marrow-research/extended`. Game citations name an assembly under `N:\<BONELAB_INSTALL>\MelonLoader\Il2CppAssemblies` (decompiled IL2CPP interop) followed by the type, written as `game:` plus `Il2CppSLZ.Marrow.dll` and the type name.

## TL;DR

- Audio is **data-card based**: `MonoDisc` (one bundled clip, used by music/ambience zones), `AudioVarianceData` (plain `AudioClip[]`), `SoundFx` (game datacard, random no-repeat), `AudioReverbData` (14 mixer params). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MonoDisc.cs:8-12]
- **No authored mixer group.** Content never assigns `AudioMixerGroup`; the code path picks one of 13 static groups on `Audio3dManager` (gunshot, impact, bulletImpact, shells, npcVocals, …). [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.Audio.Audio3dManager]
- Non-hand-placed playback goes through **pooled `AudioPlayer` objects** spawned by `ManagedAudioPlayer`/`Audio3dManager.PlayAtPoint`. Defaults: `spatialBlend = 0.98`, `minDistance = 1`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/ManagedAudioPlayer.cs:257]
- Zone audio is three components: `ZoneMusic` (cue/stop/loop/intro), `ZoneAmbience` (endless loop + reverb), game-only `Zone3dSound` (positional, continuous/one-shot/on-enter). [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneMusic.cs:12-45] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/Zone3dSound.cs:12-133]
- VFX are **ordinary Spawnables in a `VFXCrate`**. Pool size and spawn-dedupe live in `Spawnable.policyData` (`SpawnPolicyData`/`VFXSpawnPolicyData`), *not* on the prefab. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:8-14] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/VFXSpawnPolicyData.cs:6-18]
- Decals are **procedural mesh decals** built by `SLZ.VFX.DecalProjector` from game-side `SLZ.Data.SurfaceData`, not URP's Decal Projector; `maxDecalVerts = 80` per decal. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/VFX/DecalProjector.cs:17-119] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Data/SurfaceData.cs:39-45]
- SDK `SurfaceDataCard` carries only physics material + penetration + MPa. Visuals live in the game's `SurfaceData` asset, which content cannot author — reuse base-game cards. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:10-22] [game: Il2CppSLZ.Marrow.dll — SLZ.Data.SurfaceData]
- Impact VFX prefabs use `ParticleTint` (`SetMeshAndPlay`, `SetParticlesFromBodiesAndPlay`, `TintParticles`, `PlaySFX`) and are spawned with the victim's rigidbody velocity. [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.ParticleTint]
- On Quest, **do not stream music from compressed bundles**; use Decompress On Load + Load In Background. The SDK project's default real voice count is 32. [web: https://developer.android.com/develop/xr/unity/performance/audio] [local: Bonerlabs/ProjectSettings/AudioManager.asset:9-11]

## 0. Assembly boundary

| Type | Lives in | Authorable from content? |
|---|---|---|
| `MonoDisc`, `SurfaceDataCard`, `VFXCrate`, `AudioReverbData`, `AudioVarianceData` | SDK source (`SLZ.Marrow`, `SLZ.Data`) | yes |
| `ZoneMusic`, `ZoneAmbience`, `SpawnDecorator`, `ImpactProperties` (base fields) | SDK source (`SLZ.Marrow.Zones`, `SLZ.Marrow`) | yes |
| `VFXSpawnable`, `VFXSpawnPolicyData`, `Spawnable`, `SpawnPolicyData` | Extended dummy scripts mirroring game `SLZ.Marrow.Data` | yes — these are the serialized shapes the game binds |
| `SoundFx`, `Zone3dSound`, `Audio3dManager`, `Audio2dManager`, `AudioPlayer`, `ManagedAudioPlayer`, `FootstepSFX`, `ImpactSFX`, `ImpactSfxManager`, `GunSFX`, `ShellSFX`, `ParticleTint`, `DecalProjector`, `SpawnEffects` | game only (`Il2CppSLZ.Marrow.dll`) | prefab fields yes; code only via mods |
| `SurfaceData`, `DecalAtlasData` | game only | not creatable by content; base-game assets only |

Rule: a type in the SDK source tree can be created from the Pallet inspector; a game-only type must be referenced as a base-game asset or added from the Extended SDK's dummy `Assembly-CSharp` scripts.

## 1. Audio data cards

### 1.1 `MonoDisc` (SDK, bundled datacard)

`MonoDisc : DataCard` with one field, `MarrowAssetT<AudioClip> AudioClip` (serialized `_audioClip`). It is a **bundled** datacard (`IsBundledDataCard() => true`), packs the clip under key `"AudioClip"`, and `GeneratePackedAssets` is editor-only. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MonoDisc.cs:8-36]

Real packed shape:

```json
"4": { "barcode": "BaBaCorp.MidnightPenthouse.MonoDisc.MidnightCityAmbience",
       "title": "Midnight City Ambience",
       "packedAssets": [ { "title": "AudioClip", "guid": "95d43c46..." } ],
       "dataCardAsset": "581e64e8c5200a449b305f8c79eca350",
       "isa": { "type": "datacard-monodisc#0" } }
```

[local: AppData/LocalLow/Stress Level Zero/BONELAB/Mods/BaBaCorp.MidnightPenthouse/BaBaCorp.MidnightPenthouse.pallet.json:100-113]

Create via **Pallet inspector → Add Mono Disc** or `DataCardCreatorEditor.ShowWindowMonoDisc`. [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/DataCardCreatorEditor.cs:41-65] Across the 83 installed pallets there are 182 `datacard-monodisc#0` entries — this is how music ships. [local: AppData/LocalLow/Stress Level Zero/BONELAB/Mods — all `*.pallet.json`]

### 1.2 `AudioVarianceData` (plain ScriptableObject)

```csharp
[CreateAssetMenu(fileName = "AudioVarianceData", menuName = "MarrowSDK/Audio Variance Data", order = 2)]
public class AudioVarianceData : ScriptableObject { public AudioClip[] audioClips; }
```

[src: Scripts/SLZ.Marrow/SLZ.Data/AudioVarianceData.cs:7-10]

Used where the runtime randomizes variants: avatar body sounds, `ShellSFX.impact/eject/ejectSlowmo`, `FootstepSFX.walkOverride/runOverride`. It is **not** a `DataCard`, so it is not in the warehouse and cannot be referenced by a crate field — only by prefab/avatar fields. [wiki: Avatars.md]

### 1.3 `SoundFx` (game-side datacard)

`SoundFx : DataCard` is the warehouse-addressable counterpart:

| Member | Type | Notes |
|---|---|---|
| `_audioClips` | `MarrowAssetT<AudioClip>[]` | serialized variation list |
| `AudioClips` | property | public accessor |
| `_audioClipsCachedRandom` | private | shuffle-bag cache for no-repeat picks [INFERENCE: field name] |
| `GetRandomAudioClip(bool noRepeats = true)` | `MarrowAssetT<AudioClip>` | sync pick |
| `LoadRandomAudioClip(bool noRepeats = true)` | `UniTask<AudioClip>` | loads the pick |
| `ImportPackedAssets`/`ExportPackedAssets` | overrides | packs clips |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Warehouse/SoundFx.cs:11-121]

There is **no `SoundFx` in SDK 1.2.0** (verified: not in the package scripts), so a base-SDK pallet uses `MonoDisc` or a prefab `AudioSource` instead.

### 1.4 `AudioReverbData`

`ScriptableObject` (`Create → StressLevelZero → Audio Reverb Data`) holding `ReverbData[] reverbData` of `{ string paramName; float paramValue; float minRange; float maxRange; }`. Defaults: `DryLevel 0`, `Room -10000`, `RoomHF 0`, `DecayTime 1`, `DecayHFRatio 0.5`, `Reflections -10000`, `ReflectDelay 0.02`, `Reverb 0`, `ReverbDelay 0.04`, `Diffusion 100`, `Density 100`, `HFReference 5000`, `RoomLF 5000`, `LFReference 250`, each with its own clamp. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Data/AudioReverbData.cs:5-42]

Consumed by `ZoneAmbience.reverbSettings` and by `Audio2dManager.FadeToNewReverb(AudioReverbData)`, which cross-fades `prevReverbObj → reverbObj` (`_CoFadeReverbData`). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio2dManager.cs:302-304] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio2dManager.cs:386]

## 2. The runtime audio graph

### 2.1 `Audio3dManager` — mixer-group source of truth

One scene singleton. Groups are **static properties filled at level load**: `LoadMixers()` awaits an Addressables `AudioMixer`, then `SETMIXERS()` assigns them. No serialized mixer field exists. [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.Audio.Audio3dManager]

| Static group | Typical use |
|---|---|
| `softInteraction` / `hardInteraction` | light vs heavy prop contacts |
| `impact` / `bulletImpact` | body/melee vs bullet surface hits |
| `gunShot` / `shells` | muzzle blast / ejected casings |
| `footsteps` / `npcVocals` | `FootstepSFX`, `SubBehaviourSfx` |
| `ambience` | zone ambience |
| `diegeticMusic` / `nonDiegeticMusic` | zone music vs menu/exit music |
| `inHead` / `ui` | in-ear cues / UI clicks |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio3dManager.cs:180-347]

Volume controls: static `audio_Master`, `audio_Music`, `audio_SFX` (the values the Developer Mode `volume` console command drives). `SetLowPassFilter(float lpf)` muffles the master chain. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio3dManager.cs:349-384] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio3dManager.cs:454] [wiki: DeveloperMode.md]

Static playback helpers (fire-and-forget):

```csharp
public static void PlayAtPoint(AudioClip clip, Vector3 position, AudioMixerGroup mixerGroup,
    float volume = 1f, float pitch = 1f, float? pitchRng = null,
    float? minDistance = null, float? spatialBlend = null);
public static void PlayAtPoint(AudioClip[] clips, ...);                     // random pick
public static void PlayAtPoint(AudioClip clip, AudioClip clipHalfMo, ...);  // slow-mo pair
public static void PlayAtLocalPoint(AudioClip clip, Transform parent, Vector3 localPosition, ...);
public static void Play2dOneShot(AudioClip clip, AudioMixerGroup mixerGroup,
    float? volume = null, float? pitch = null);
public static void SpawnAudioPlayer(Vector3 position = default, Action<GameObject> callback = null);
```

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio3dManager.cs:392-450]

The `clipHalfMo` overloads take parallel "half-motion" variants; the engine swaps them under slow motion. [INFERENCE: parameter name + the game's slow-mo system; no readable body]

### 2.2 `Audio2dManager` — music/ambience/reverb bus

Two `AmbAndMusic` channels (`_curAmb`, `_curMus`) plus an override channel:

| Method | Effect |
|---|---|
| `CueMusic(clip, targetVol, fadeIn = 1f, fadeOut = 2f, loop = true)` | cross-fade music in |
| `CueMusicLoopWithIntro(clipIntro, clipLoop, targetVol, fadeIn, fadeOut, loopTransitionFade)` | intro then loop |
| `CueAmbience(clip, targetVol = .1f, fadeIn = 3f, fadeOut = 3f)` | fade ambience in |
| `CueOverrideMusic(clip, targetVol, fadeIn, fadeOut, loop = true, timedRelease = true)` | combat sting / one-shot override |
| `StopMusic(float fadeOut = 3f)` / `StopSpecificMusic(clip, timecode, fadeOut)` | fade out |
| `FadeToNewReverb(AudioReverbData)` / `GetParamVal(string, float)` | reverb cross-fade / clamped mixer param |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio2dManager.cs:262-386]

Serialized: `ambAndMusics: AmbAndMusic[]`, `mixer: AudioMixer`, `prevReverbObj`, `reverbObj`. `AmbAndMusic = { AudioSource ambMus; AudioClip clip; bool isFading; float fadeTarget; float fadePerSec; }` with `FadeIn/FadeOut/AttenuateCurrent`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio2dManager.cs:262-304] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/AmbAndMusic.cs:7-35] `MusicAmbience2dSFX` is the obsolete predecessor (`[Obsolete(..., true)]`). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/MusicAmbience2dSFX.cs:12-14]

Both managers register as Marrow plugins (`Audio2dPlugin`, `Audio3dPlugin` implement `IMarrowPluginLevelCallbacks`), so they live for a level, not a scene. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio2dPlugin.cs:9] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/Audio3dPlugin.cs:9]

### 2.3 `AudioPlayer` — the pooled emitter prefab

`AudioPlayer : SpawnEvents` with `[SerializeField] AudioSource _source`. `Awake()` caches six defaults (`_defaultMixerGroup`, `_defaultVolume`, `_defaultLoop`, `_defaultPitch`, `_defaultMinDistance`, `_defaultSpatialBlend`) and `OnPoolDeInitialize()` restores them, so a pooled player never leaks the previous shot's settings. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/AudioPlayer.cs:8-50]

```csharp
public void Play(AudioClip clip, AudioMixerGroup mixerGroup = null, float? volume = null,
                 bool? isLooping = null, float? pitch = null, float? minDistance = null,
                 float? spatialBlend = null);
public void Play(AudioClip[] clips, ...);      // random pick
public void Attenuate(float? volume = null, float? pitch = null, float? minDistance = null);
public void Stop();  public void SetSpatialBlend(float blend);  public AudioSource source { get; }
```

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/AudioPlayer.cs:59-75]

`Play(clips)` randomizes pitch inside `_lowPitchRange = 0.88f` / `_highPitchRange = 1.12f` when no explicit pitch is given. [INFERENCE: the two constants exist in this class; the scheduler applies them] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/AudioPlayer.cs:31-33]

Because it is a `SpawnEvents`, it is spawned/despawned by a `Poolee` and receives `OnPoolInitialize/OnPoolSpawn/OnPoolDeInitialize` — custom audio/VFX prefabs should follow the same lifecycle (§7.2). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:8-45]

### 2.4 `ManagedAudioPlayer` — component-friendly facade

A `[Serializable]` class stored as a field on your component (`_gunshotMap`, `_mapSkid`, `_mapImpact`, `_mapMovement`). It lazily spawns and reuses one `AudioPlayer`:

| Member | Notes |
|---|---|
| `volume`, `pitch`, `minDistance`, `localPosition` | live setters on the current player |
| `isPlaying`, `clip` | read-only |
| `PlayAtPoint(clip \| clips, position, mixerGroup, volume = 1f, pitch = 1f, pitchRng = null, minDistance = 1f, spatialBlend = 0.98f)` | one-shot |
| `PlayAtPoint(clips, clipsHalfMo, ...)` | slow-mo pair |
| `LoopAtPoint(clip, position, mixerGroup, volume = 1f, pitch = 1f, minDistance = 1f, spatialBlend = 0.98f)` | looping |
| `PlayAtLocalPoint(...)` / `LoopAtLocalPoint(...)` | parented to a `Transform` |
| `Stop()` | stop and release |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/ManagedAudioPlayer.cs:169-289]

**`minDistance = 1`, `spatialBlend = 0.98`** are the defaults — a 3D source is at full volume only inside 1 m. Pass a larger `minDistance` for distant/ambient emitters.

### 2.5 BoneLib `Audio` (code mods)

`BoneLib.Audio` exposes the groups (`Audio.Gunshot`, `Audio.Impact`, `Audio.BulletImpact`, `Audio.Shell`, `Audio.NPCVocals`, `Audio.Footsteps`, `Audio.Ambience`, `Audio.UI`, `Audio.InHead`, `Audio.DiegeticMusic`, `Audio.NonDiegeticMusic`, `Audio.SoftInteraction`, `Audio.HardInteraction`), plus `SetMasterVolume/SetMusicVolume/SetSFXVolume(int)`, `SetMuffle(float)`, `Play2DOneShot`, `PlayAtPoint`, `SpawnAudioPlayer`. [game: BoneLib.dll — BoneLib.Audio]

Gotcha: `Audio.PlayAtPoint(clip, pos, group, volume, pitch, spatialBlend)` forwards `pitchRng = 0` **and `minDistance = 0`**, so rolloff starts at the emitter and the clip is quieter than the same call through `ManagedAudioPlayer` (1 m). For authoritative distance work call `Audio3dManager.PlayAtPoint` or `Audio.SpawnAudioPlayer`. [game: BoneLib.dll — BoneLib.Audio.PlayAtPoint]

## 3. Spatialization, attenuation, loops

| Situation | Use |
|---|---|
| World one-shot (impact, shell, gunshot) | `PlayAtPoint` (spatialBlend .98) |
| Attached one-shot (gun slide, grip) | `PlayAtLocalPoint` with the gun transform |
| UI / in-head | `Play2dOneShot` or `spatialBlend = 0` |
| Loop on an object (skid, motor, DOT) | `LoopAtPoint`/`LoopAtLocalPoint` then `Stop()` |
| Zone loop | `ZoneAmbience` (endless) or `Zone3dSound` `CONTINUOUS` |
| Music with intro | `ZoneMusic` (`clipIntro` + `loop`) |
| Distance fade on an approaching source | `AudioPlayer.Attenuate(volume, pitch, minDistance)` or `player.minDistance = …` |

There is no authored rolloff mode in content: the pooled `AudioPlayer` prefab's `AudioSource` decides it, so treat engine defaults as fixed. [UNVERIFIED: the factory prefab is not in the SDK package]

## 4. Zone audio

### 4.1 `ZoneMusic` (`ZoneLinkItem`)

| Field | Type | Default | Meaning |
|---|---|---|---|
| `clipMain` | `AudioClip` | null | raw clip (was `clipToCue`) |
| `track` | `DataCardReference<MonoDisc>` | null | warehouse clip |
| `volume` | float 0–1 | `.2` | keep < .3 for headroom |
| `playOnEnter` / `stopOnEnter` / `stopOnExit` | bool | `true`/`false`/`false` | actions on zone enter/exit |
| `fadeInTime` / `fadeOutTime` | float .1–10 | `1` / `3` | seconds |
| `onlyTriggerOnce` | bool | `true` | gates **all** actions once (was `onlyPlayOnce`) |
| `loop` | bool | `false` | loop until re-cued |
| `clipIntro` / `introTrack` | `AudioClip` / `MonoDisc` | null | one-shot intro before main |

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneMusic.cs:12-45]

Runtime: `PlayMusic(float fadeTime)`, `StopMusic(float fadeTime)`. [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.Zones.ZoneMusic] Music keeps playing after you leave unless another zone has Stop On Enter/Exit; the same track in several zones continues uninterrupted; a `onlyTriggerOnce` stop zone stops only once and can leave music stuck on. [wiki: ZoneMusic.md]

### 4.2 `ZoneAmbience` (`ZoneLinkItem`)

| Field | Type | Default | Meaning |
|---|---|---|---|
| `clipMain` | `AudioClip` | null | raw loop |
| `ambientTrack` | `DataCardReference<MonoDisc>` | null | warehouse loop |
| `volume` | float 0–1 | `.1` | tooltip: .05–.25 recommended |
| `fadeInTime` / `fadeOutTime` | float .25–10 | `3` / `3` | seconds |
| `reverbSettings` | `AudioReverbData` | `SLZ_Outside` in the template | reverb cross-fade |

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneAmbience.cs:13-31]

Runtime: `GetAllValues()`, `GetParamVal(string, float)`, `SetAllValues()`. Ambience loops forever and changes only when another ZoneAmbience fires; a Volume-0 zone with a valid track is the supported silence. Reverb here **replaces** Unity `AudioReverbZone`s — never add both. [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.Zones.ZoneAmbience] [wiki: ZoneAmbience.md]

### 4.3 `Zone3dSound` (game-only)

| Field | Type | Notes |
|---|---|---|
| `soundMode` | `SoundMode` | `CONTINUOUS`, `ONE_SHOT`, `PLAY_ON_ENTER` |
| `targetTran` | `Transform[]` | random emission point |
| `clips` | `AudioClip[]` | randomized in PLAY_ON_ENTER |
| `primaryVolume` / `secondaryVolume` | float 0–1 | volume in primary/secondary zone state |
| `pitch`, `fadeSpeed` (.1–4), `sourceRadius` (.1–10), `waitTime` | float | `waitTime` 0 disables random delays |
| `PlaySound()`, `StopSound()`, `SetSecondaryVolume(float)`, `audioPlayer` | API | `audioPlayer` is the live emitter |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Zones/Zone3dSound.cs:12-168]

Use it for a positional fountain/hum that reacts to zone state; `ZoneAmbience` is for a non-positional bed.

## 5. Impact and surface audio/visuals

### 5.1 `SurfaceDataCard` (SDK) and `ImpactProperties`

| Field | Default | Notes |
|---|---|---|
| `PenetrationResistance` | `0.9` (.001–1) | higher = harder to penetrate |
| `megaPascal` | `100` | surface stiffness for damage/penetration |
| `PhysicsMaterial` / `PhysicsMaterialStatic` | — | dynamic (non-kinematic) / static colliders |

[src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:10-22]

SDK `ImpactProperties` stores `DataCardReference<SurfaceDataCard> SurfaceDataCard` and `DecalType decalType` (`None = -1`, `Collider = 0`); in the editor it recursively assigns the card's physics materials to every non-trigger collider, choosing static vs dynamic per child, and stamps prefab overrides. [src: Scripts/SLZ.Marrow/SLZ.Marrow/ImpactProperties.cs:19-73]

Game extras: `surfaceData`, `megaPascalModifier`, `_cachedSurfaceData`, `GetMegaPascals()`, `GetPenetrationResistance()`, `GetMaterialFromAttack(AttackType)`, `SetupSurfaceData()`, `ReceiveAttack(Attack)`. `ImpactPropertiesManager` is an **empty marker** in both game and Extended dummies. [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.ImpactProperties]

You can author resistance/MPa/physics material from content; the *visual* hit effect and decal come from `SurfaceData` (`impactEffectSpawnable`, `bulletDecalSpawnable`, `BulletDecal[]`, `BluntDecal[]`), present only on base-game cards. [game: Il2CppSLZ.Marrow.dll — SLZ.Data.SurfaceData]

### 5.2 `ImpactSFX`

| Field | Type | Notes |
|---|---|---|
| `impactSoft` / `impactHard` | `AudioClip[]` | split by `velocityClipSplit` |
| `destruction` / `jointBreak` | `AudioClip[]` | destruction / joint break |
| `altImpactColliders` / `altImpact` | `Collider[]` / `AudioClip[]` | per-collider clip bank |
| `pitchMod`, `minVelocity`, `velocityClipSplit`, `jointBreakVolume` | float | pitch, velocity gate, split, volume |
| `bluntAttack` / `bluntDamageMult` | bool/float | route melee as blunt |
| `manager` | `ImpactSfxManager` | cooldown arbiter |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ImpactSFX.cs:10-37]

Methods: `ImpactSound(Collision)`, `JointBreakFx(AudioClip[])`, `DestructionEvent(float volume = 1f)`, `SetPitchMultiplier(float)`, `ReceiveAttack(Attack)`, event `Action<Collision, float> OnSignificantCollision`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ImpactSFX.cs:65-107]

`ImpactSfxManager` holds `ImpactSFX[] impactSfxes`; `CheckImpact(float impulse, ImpactSFX)` is gated by `_impactCooldownTime`/`_lastImpactImpulse`, i.e. a **scene-level rate limiter** — give a noisy prop one. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ImpactSfxManager.cs:5-23]

### 5.3 `FootstepSFX`

`volumeMult`, `walkConcrete[]`, `runConcrete[]`, `walkOverride`/`runOverride` (`AudioVarianceData`), private `source`; `PlayStep(float velocitySqr)` picks walk vs run from squared velocity. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/FootstepSFX.cs:6-24] NPC/avatar footsteps use the avatar's `AudioVarianceData` slots instead (`12`, `Avatars.md`).

## 6. Gun, NPC, vehicle SFX

### 6.1 `GunSFX` and `ShellSFX`

`GunSFX` has 12 `AudioClip[]` banks — `fire`, `fireSlow`, `grab`, `secondGrip`, `slidePull`, `slideRelease`, `magazineInsert`, `magazineDrop`, `dryFire`, `dryFireSlow`, `slideLockFire`, `slideLockFireSlow` — plus private `ManagedAudioPlayer _gunshotMap`. Engine-called: `GunError()`, `GunShot()`, `Grab(Vector3)`, `SecondGrip(Vector3)`, `SlidePull()`, `SlideRelease()`, `MagazineInsert()`, `MagazineDrop()`, `SlideLock()`, `DryFire()`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/GunSFX.cs:6-79]

`ShellSFX` (on the cartridge prefab) holds `impact`, `eject`, `ejectSlowmo` (`AudioVarianceData`), with `_velToVol = 0.28f`, `_isHeavy`, `_isPlastic`; `ShellEject()`, `ImpactSound(Collision)`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/ShellSFX.cs:7-39]

Gun wiring (game): `Gun.gunSFX`, `muzzleFlareSpawnable : Spawnable`, `spawnableCartridge : Spawnable`, `shellSpawnTransform`, `shellOrientationTransform`, `defaultCartridge`, `chamberedCartridge`. Call chain `Fire() → OnFire() → SpawnFlareAsync()`; casing path `EjectCartridge()`/`SpawnCartridge(Spawnable)` → `FirearmCartridge` (`shellSfx`, `renderers`, `startSpeed`, `startAxisSpeed`). [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.Gun, SLZ.Marrow.FirearmCartridge] Code-mod hook: `GunManager.Instance.RegisterGunFireCallback(Action<Gun>)` (guard `GunManager.HasInstance`), or per-gun `gun.onFireDelegate += handler`.

### 6.2 NPC voice — `SubBehaviourSfx`

The NPC audio profile (what the Extended NPC wizard writes as "Audio Profile"). Banks in order: `agro`, `unAgro`, `painSmall`, `painBig`, `death`, `jumpCharge`, `jump`, `smallEffort`, `mediumEffort`, `largeEffort`, `attack1`, `attackLand1`, `attack2`, `impactHead`, `impactSpine`, `impactLimb` are `AudioClip[]`; `dotLoop1`, `agroMovementLoop`, and `movementLoop` are single `AudioClip` fields. Plus `pitchMultiplier`, `impactSource: AudioSource`, and private `_mouthSource`, `_loopSource`, `_mapMovement`, `_mapDotLoop`, `_impactCooldownTime`, `_lastImpactImpulse`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourSfx.cs:8-53]

Mouth sounds go through `npcVocals`; `impactSource` is a real `AudioSource` on the head/spine (3D by scene setup, not by the managed player); DOT and movement loops are managed and must be started/stopped by the behaviour, not animation events. Replacing these banks on a cloned donor NPC is covered in [40-npc-model-and-audio-replacement.md](40-npc-model-and-audio-replacement.md) §6; the clone route is [39-custom-npcs-from-donor-ai.md](39-custom-npcs-from-donor-ai.md).

### 6.3 Vehicles

`Atv` keeps `AudioClip skidPavement` and private `ManagedAudioPlayer _mapSkid`; `UpdateSkid(float skidSpeed, float pressure, Vector3 localPosition)` drives it. There is **no mixer field** on the current type (older decompiles had `AudioMixerGroup outputMixer`). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Atv.cs:52-54] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Atv.cs:80]

## 7. VFX system

### 7.1 `VFXCrate`, `VFXCrateReference`, `VFXSpawnable`

`VFXCrate : SpawnableCrate` with no extra fields — a **classification**, not a behaviour. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/VFXCrate.cs:7] `VFXCrateReference : CrateReferenceT<VFXCrate>` is the typed reference used by effect fields. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/CrateReference.cs:189-201] Create via **Create → Marrow Crate → VFX Crate** (`CrateWizard`/`CreateCrateEditorWindow` `CrateType.VFX_CRATE`). [src: Scripts/SLZ.Marrow.Editor/SLZ.MarrowEditor/CrateWizard.cs:102-143]

```csharp
[Serializable] public struct VFXSpawnable {
    public VFXCrateReference crateRef;
    public VFXSpawnPolicyData policyData;
    public bool IsValid();
}
```

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/VFXSpawnable.cs:8-17]

Real pallet evidence — a VFX crate whose only packed asset is a preview mesh (the particle prefab lives in the bundle):

```json
"3": { "barcode": "BaBaCorp.MidnightPenthouse.VFX.BallPitParticle",
       "title": "Ball Pit Particle", "redacted": true,
       "packedAssets": [ { "title": "PreviewMesh", "guid": "d934f8fd..." } ],
       "mainAsset": "b882c616...", "isa": { "type": "crate-vfx#0" } }
```

[local: .../Mods/BaBaCorp.MidnightPenthouse/BaBaCorp.MidnightPenthouse.pallet.json:70-98]

### 7.2 Pooling and spawn policy (the "VFX not pooled" fix)

| Type | Role |
|---|---|
| `Spawnable` (`crateRef`, `policyData`) | generic spawn request |
| `SpawnPolicyData` (`groupByCrate`, `maxSize`, `mode`, `skipDisable`) | pool sizing; `PolicyRule` = `GROW`, `REUSEOLDEST`, `REUSENEWEST`, `REUSENONE` |
| `VFXSpawnPolicyData : SpawnPolicyData` (`spawnFrequency`, `spawnDistance`, `spawnStackDistance`, `spawnStackCount`) | VFX dedupe |
| `Pool`/`Poolee` | instances; `Despawn()`, `ID`, `IsInPool`, `OnSpawn/OnDespawn/OnRecycleDelegate` |
| `AssetSpawner` | static entry: `Spawn(Spawnable, pos, rot, scale, parent, ignorePolicy, groupID, spawnCb, despawnCb)`, `SpawnAsync(...)`, `Despawn(Poolee)`, `Clear(Poolee)` |
| `SpawnEvents : IPoolable` | prefab hook: `OnPoolInitialize`, `OnPoolSpawn`, `OnPoolDeInitialize`, `Despawn()`, `ValidateComponent()` |
| `DespawnDelay : SpawnEvents` | `secondsUntilDisable` auto-despawn for one-shots |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/Spawnable.cs:8-14] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/SpawnPolicyData.cs:6-26] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Poolee.cs:21-117] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:11-57] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:8-45] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/DespawnDelay.cs:3-10]

`VFXSpawnPolicy` keeps `_timeOfLastSpawn`, `_lastSpawn`, the `VFXSpawnPolicyData`, and overrides `Spawn(Pool, position, rotation, scale, parent)`. Semantics from the tooltips: `spawnFrequency` = seconds between spawns (0 disables), `spawnDistance` = min distance between active spawns (0 disables), `spawnStackDistance`/`spawnStackCount` = max spawns per cluster. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/VFXSpawnPolicy.cs:11-72] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/VFXSpawnPolicyData.cs:6-18]

Authoring rule: the dedupe/pool policy is per effect **reference** — the `policyData` you put in `Gun.muzzleFlareSpawnable` or `SurfaceData.impactEffectSpawnable`, not a property of the prefab. Null means the default grow-only policy, the classic cause of a hundred live particle systems after a firefight. [INFERENCE: `Spawnable.IsValid` + `AssetSpawner` policy parameters; native body opaque]

Pooled prefab contract: the effect root must be a `Poolee` (spawned via `AssetSpawner`), attach a `SpawnEvents` derivative for lifecycle, and return via `DespawnDelay` or `SpawnEvents.Despawn()` instead of `Destroy`. `SpawnEvents` has an inspector **Validate** button that fills private `_poolee` from the parent. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:41-72]

### 7.3 Gun VFX

- Muzzle flash: `Gun.muzzleFlareSpawnable : Spawnable` (VFX crate + `VFXSpawnPolicyData`), spawned by `SpawnFlareAsync()` on `Fire()`. [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.Gun]
- Shells: `Gun.spawnableCartridge : Spawnable` (`FirearmCartridge` with `shellSfx`, `startSpeed`, `startAxisSpeed`), spawned at `shellSpawnTransform` with `shellOrientationTransform` as the eject axis; the cartridge plays `ShellSFX` and despawns. [game: ... — SLZ.Marrow.FirearmCartridge]
- Tracers/beams are not a distinct type: either the projectile spawnable's own particles or a `ParticleTint` prefab.

### 7.4 Impact VFX and decals

Game-side `SurfaceData` is the dispatch table:

| Field | Type |
|---|---|
| `impactEffectSpawnable` | `Spawnable` — sparks/smoke |
| `bulletDecalSpawnable` | `Spawnable` — the `DecalProjector` prefab |
| `BulletDecal` / `BluntDecal` | `MaterialLevel[]` — `{ Material material; float size; DecalAtlasData atlasData; bool useVertexColor; }` |
| `ParicleColorTint` | `Color` (HDR) — tint passed to the effect |
| `physicMaterial`, `PenetrationResistance`, `megaPascal`, `isFlammable`, `fireResistance` | physics/penetration |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Data/SurfaceData.cs:9-45]

`SLZ.VFX.DecalProjector : SpawnEvents` builds a conformed mesh decal over the hit collider:

| Field | Notes |
|---|---|
| `targetCollider` | collider to conform against |
| `decalMaterial`, `vertexColor`, `decalSize`, `offset`, `raycastDistance` | visual setup |
| `projectionMethod` | `GridRaycastProjection` (`gridResolution` 1–8) or `RadialRaycastProjection` (`radialSegments` 3–16, `radialSubdivisions` 1–5) |
| `atlasData`, `atlasSelection`, `randomizeSelection` | `DecalAtlasData` sub-rect pick |
| `maxDecalVerts` | `80` — hard cap per decal mesh |

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/VFX/DecalProjector.cs:17-119]

API: `SetColliderColorAndCreate(Collider, Color)` and `SetVariablesAndCreate(SurfaceData.MaterialLevel, Collider, Color)` set material/atlas/tint then build the mesh. Being a `SpawnEvents`, a decal is pooled and reclaimed — never instantiate decal quads by hand. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/VFX/DecalProjector.cs:159-172] `DecalAtlasData` = `List<AtlasInfo> data` (`atlasMin`/`atlasMax` UV) + `atlasTexture`. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Data/DecalAtlasData.cs:8-20]

### 7.5 `ParticleTint` — the impact-VFX prefab contract

```csharp
void PlaySystems();  void PlaySFX();
void TintParticles(Color tint);
void SetParticleBurstCount(int count); void ScaleParticleBurstCount(float scale);
void ResetParticleBurstCount(); void ScaleParticleSphere(float radius);
void SetForceField(ParticleSystemForceField field, float lifeTime);
void SetTargetMesh(Mesh mesh); void SetTargetMesh(Mesh mesh, Vector3 scale);
void SetTargetMeshRenderer(MeshRenderer r); void SetTargetSkinnedMesh(SkinnedMeshRenderer r);
void SetMeshAndPlay(Color tint, Mesh mesh, float volumeSize, Vector3 scale,
                    Vector3? velocity = null, Vector3? angularVelocity = null, Vector3? centerOfMass = null);
void SetMeshAndPlay(Color tint, SkinnedMeshRenderer mesh, float volumeSize, Vector3 scale,
                    Vector3? velocity = null);
void SetParticlesFromBodiesAndPlay(Color tint, RBInfo[] bodies, Vector3 scale);
```

Fields: `ParticleSystems: ParticleSystem[]`, `Renderers: Renderer[]`, `audioSource: AudioSource`, `burstCount: int[]`, `_startMinMaxCurves: ParticleSystem.MinMaxCurve[]`. [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.ParticleTint]

Opaque-body deductions: bursts are emitted on the victim mesh surface (`RandomPointInBounds/Box/Sphere/Ellipsoid/Triangle`, `AngularVelocityFromRigidbodyInfo`, `EmitParticleWithVelocity`), and `GetVolumeSurface(Vector3 size)` converts bounds size into the sound-volume scalar. [INFERENCE: private method names + parameters]

A hit-VFX prefab therefore needs: `Poolee` root, `ParticleTint` with systems/renderers wired, an `AudioSource` on the same object, and `SpawnEvents`/`DespawnDelay` for the return to pool.

### 7.6 `SpawnEffects` — spawn/despawn decoration

```csharp
static void CallSpawnEffect(MarrowEntity e);    // public
static void CallDespawnEffect(MarrowEntity e);  // public
// private implementation details:
static UniTaskVoid FireSFXAsync(MarrowEntity e, MarrowAssetT<AudioClip> clip, float volume);
static UniTaskVoid FireEffectAsync(MarrowEntity e, Spawnable effect, Color? color = null);
static float GetVolumeSurface(Vector3 size);
```

[src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/VFX/SpawnEffects.cs:11-36]

`FireEffectAsync` carries `_transform`, `_ThisCrate`, `_rbInfos`, `_velocity`, `_angularVelocity`, `_com`, `_pos`: it spawns the effect and copies each `RBInfo`'s `worldCenterOfMass`, `velocity`, `angularVelocity`, `bounds`, so debris VFX inherits the source's motion. [game: Il2CppSLZ.Marrow.dll — SLZ.Marrow.VFX.SpawnEffects]

For content prefabs the equivalent "spawn VFX when this crate spawns" helper is `SpawnDecorator` (`[RequireComponent(typeof(CrateSpawner))]`, `ISpawnListenable`); the Extended `VFXDecorator` adds `spawnableCrateReference`, `despawnOnJointBreak`, `SpawnSpawnable(GameObject attachObj)`. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/SpawnDecorator.cs:7-12] [src: ext/Marrow-ExtendedSDK-MAINTAINED/Scripts/Assembly-CSharp/VFXDecorator.cs:5-13]

## 8. Recipes

### R1 — Custom gunshot + muzzle flash (content)

1. Import clips; use raw `AudioClip[]` in `GunSFX` (MonoDisc only if you need a warehouse reference).
2. Fill `fire`/`fireSlow` and the mechanical banks (`slide*`, `mag*`, `dryFire*`, `grab`, `secondGrip`) with 3–5 variants. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/GunSFX.cs:8-30]
3. Build the flash prefab: root + `Poolee`, short additive particles, `SpawnEvents`/`DespawnDelay(≈ .15 s)`.
4. Add a **VFX Crate**; create a **VFX Spawn Policy Data** (`maxSize 8`, `mode REUSEOLDEST`, `spawnFrequency ≈ .05`, `spawnDistance ≈ .3`, `spawnStackCount 2`, `spawnStackDistance ≈ .5`).
5. On `Gun`: `muzzleFlareSpawnable = { crateRef = <vfx crate>, policyData = <policy> }`, set `firePointTransform`.
6. Cartridge prefab: `FirearmCartridge` + `ShellSFX` (`impact/eject/ejectSlowmo`); assign `Gun.spawnableCartridge`, `shellSpawnTransform`, `shellOrientationTransform`, plus a small `SpawnPolicyData` (`maxSize ≈ 32`, `REUSEOLDEST`).
7. Verify in-game: flash visible in slow motion, casings eject along the orientation transform, live flash count ≤ `maxSize`.

### R2 — Impact surface

1. Create `SurfaceDataCard`; set `PenetrationResistance`, `megaPascal`, **both** physics materials. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/SurfaceDataCard.cs:10-22]
2. Add `ImpactProperties` on the collider/Rigidbody root; assign the card; `decalType = Collider` (or `None` to suppress decals only).
3. Prefer reusing a base-game card whose `SurfaceData` already has `impactEffectSpawnable` + `bulletDecalSpawnable`; a fresh SDK card has no visual payload. [game: ... — SLZ.Data.SurfaceData]
4. Add `ImpactSFX` for collision audio and an `ImpactSfxManager` on the prop/level root for throttling.
5. Verify: decals conform to the collider, melee plays blunt clips, rapid hits do not machine-gun.

### R3 — Ambience zone with reverb

1. Select the `ZoneLink` → **Zone Music and Ambience Utils → Add Zone Ambience Child**. [wiki: ZoneAmbience.md]
2. Set `ambientTrack` (MonoDisc) or `clipMain`; `volume` .05–.25; fades ≥ 1 s.
3. Assign `reverbSettings` (`SLZ_Outside` outdoors, a room reverb indoors). Do **not** add `AudioReverbZone`.
4. Author silence with a second ZoneAmbience on a valid track and `volume = 0`.
5. Verify: loop fades in on entry, crossfades at the boundary, reverb changes without a pop.

### R4 — NPC voice set

1. Enable Small Pain / Big Pain / Death and supply clips in the audio profile; walk and run footsteps must be supplied together. [wiki: Avatars.md] (wizard details: `18-npc-creation.md`)
2. For prefab-level control edit `SubBehaviourSfx` banks (§6.2). [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/PuppetMasta/SubBehaviourSfx.cs:10-46]
3. Set `pitchMultiplier` ≈ 0.9–1.1 for body-size variety; keep `impactSource` assigned to the head/spine source.
4. Verify: aggro/pain/death through `npcVocals`, positional impacts, loops stop on death/despawn.

### R5 — Pooled hit VFX (code mod)

```csharp
using SLZ.Marrow;        // ParticleTint
using SLZ.Marrow.Data;   // Spawnable, SpawnPolicyData
using SLZ.Marrow.Pool;   // AssetSpawner, Poolee
using UnityEngine;

public static class HitFx
{
    public static async void Play(Spawnable effect, Vector3 pos, Quaternion rot, Color tint)
    {
        Poolee p = await AssetSpawner.SpawnAsync(effect, pos, rot);
        if (p == null) return;
        var pt = p.GetComponentInChildren<ParticleTint>(true);
        if (pt != null) { pt.TintParticles(tint); pt.PlaySystems(); pt.PlaySFX(); }
        p.Despawn();   // never Destroy()
    }
}
```

`AssetSpawner.SpawnAsync(Spawnable, pos, rot, scale, parent, ignorePolicy, groupID, spawnCallback, despawnCallback, recycleCallback)` and `Poolee.Despawn()` are the real signatures. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/AssetSpawner.cs:44-57] [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/Poolee.cs:91] Prefer a `DespawnDelay` on the prefab over despawning immediately.

### R6 — Monster/vehicle loop

```csharp
using SLZ.Marrow.Audio;
using UnityEngine;

public class MotorLoop : MonoBehaviour
{
    [SerializeField] AudioClip loopClip;
    [SerializeField] Transform emitPoint;
    ManagedAudioPlayer _map = new ManagedAudioPlayer();

    void Start() => _map.LoopAtPoint(loopClip, emitPoint.position, Audio3dManager.hardInteraction,
                                     volume: .6f, pitch: 1f, minDistance: 3f);
    void Update() { _map.pitch = Mathf.Lerp(.8f, 1.2f, speed01); }
    void OnDisable() => _map.Stop();
    float speed01 => 0f; // your speed source
}
```

`LoopAtPoint(clip, position, mixerGroup, volume = 1f, pitch = 1f, minDistance = 1f, spatialBlend = .98f)` plus the live `pitch`/`volume`/`minDistance` setters are the supported knobs. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Audio/ManagedAudioPlayer.cs:169-289]

## 9. Quest budget (audio + VFX)

- Content ships in **compressed Addressables bundles**. Google's XR guidance: *avoid streaming from compressed Asset Bundles (even LZ4) for music — decompression overhead causes spikey CPU*, and set **Load In Background** + **Decompress On Load** for clips needed immediately. [web: https://developer.android.com/develop/xr/unity/performance/audio]
- Practical: long music/ambience → Vorbis, Decompress On Load (or Streaming only for uncompressed bundles); short SFX (`impact`, `shells`, footsteps) → Decompress On Load, mono, 22–44 kHz; no 48 kHz stereo for a 3D one-shot.
- Limit simultaneous 3D voices. The SDK project default is `m_RealVoiceCount: 32`, `m_VirtualVoiceCount: 512`, DSP buffer 1024, `Rolloff Scale 1`, `Doppler Factor 1`. [local: Bonerlabs/ProjectSettings/AudioManager.asset:7-14]
- Every one-shot spawns a pooled `AudioPlayer`, so a high fire rate can spawn dozens per second — cap with `SpawnPolicyData.maxSize` + `REUSEOLDEST` on the audio/VFX `Spawnable`.
- Particle/light budget on Quest: render scale 1.0, no main/additional light shadows, 3 additional lights per object, particle raycast budget 512 — see `23-quest-build-performance.md`. [local: .../com.unity.render-pipelines.universal@8148.0.7-4/Presets/QualitySettings/PipelineAsset - Quest.asset]
- Decals are CPU-generated meshes (`NativeArray<DecalVertex>` scratch buffers, `maxDecalVerts = 80` each), so a pool of 32–64 with `REUSEOLDEST` is sane; unbounded decals on automatic weapons is not. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/VFX/DecalProjector.cs:119-158]
- The Quest forward renderer has **no renderer features**, so URP decals/post FX are unavailable; keep effect readability in particle/material. (`24`)

## 10. Failure table

| Symptom | Cause | Fix |
|---|---|---|
| Zone music/ambience silent | both `clipMain` and the MonoDisc field empty, or `volume = 0` | fill one clip field; check `volume > 0`; check the MonoDisc packs an `AudioClip` |
| Music never stops | `onlyTriggerOnce` already fired on the stop zone; no zone has `stopOnEnter/stopOnExit` | set `onlyTriggerOnce = false`, or call `ZoneMusic.StopMusic(fade)` |
| Ambience bleeds into the next area | ZoneAmbience loops forever by design | add a ZoneAmbience in the next zone (volume 0 for silence) |
| Audio pops at zone change | fade times near 0 | `fadeInTime/fadeOutTime` ≥ .25 (ambience) / .1 (music) |
| No distance falloff / audible through walls | played 2D (`spatialBlend = 0`) or with `minDistance = 0` (BoneLib `Audio.PlayAtPoint`) | `PlayAtPoint` with `spatialBlend ≈ .98`, `minDistance ≥ 1` |
| Same gunshot every shot | one clip in `GunSFX.fire` | 3–5 variants; pitch randomization only applies when pitch is not forced |
| Slow-mo gunfire wrong | only `fire` filled | fill `fireSlow`/`dryFireSlow`/`slideLockFireSlow`; use `clipHalfMo` overloads |
| Sound continues after despawn | `AudioSource` on a non-pooled object, or a `ManagedAudioPlayer` never stopped | stop in `OnDisable`/`OnPoolDeInitialize`; use the pooled `AudioPlayer` |
| `ImpactSFX` silent | `minVelocity` above actual impact speed, or no manager so another `ImpactSFX` consumed the impulse | lower `minVelocity`, set `velocityClipSplit`, add `ImpactSfxManager` |
| Hit plays audio but no decal | card has no game `SurfaceData` (SDK-authored card) or `decalType = None` | reuse a base-game card; `decalType = Collider` |
| Decal stretched/on wrong face | wrong `projectionMethod`/`decalSize`/`raycastDistance` | grid projection for flat surfaces, radial for organic; raise `raycastDistance` |
| VFX leaks instances | `policyData` null (grow policy) or the prefab `Destroy()`s itself | assign `SpawnPolicyData` (`maxSize`, `REUSEOLDEST`) and use `DespawnDelay`/`Despawn()` |
| Muzzle flash invisible | effect not a `VFXCrate`, no particle renderer, or it self-destructs before the first frame | rebuild as VFX crate, add `ParticleTint`, verify the pool |
| Hit VFX at world origin | spawned at the crate transform, not the contact point; `SetMeshAndPlay` never called | spawn at hit point/normal and call `SetMeshAndPlay(...)` with the victim mesh |
| Shells eject from the wrong place | `shellSpawnTransform`/`shellOrientationTransform` unset | assign both; tune cartridge `startSpeed`/`startAxisSpeed` |
| NPC silent | audio profile disabled, empty banks, `pitchMultiplier = 0` | enable pain/death, fill banks, `pitchMultiplier ≈ 1` |
| Quest stutter in combat | streaming compressed music + many simultaneous 3D one-shots | Decompress On Load + Load In Background; cap voices/pools |

## 11. Gotchas

- **Two clip fields per zone component.** `ZoneMusic` has `clipMain` and `track`; `ZoneAmbience` has `clipMain` and `ambientTrack`. Which wins when both are set is undocumented — fill exactly one. [UNVERIFIED — no priority check in the readable surface]
- **`MonoDisc` is bundled, `AudioVarianceData` is not.** Only `MonoDisc`/`SoundFx` are warehouse datacards; an `AudioVarianceData` reaches the build as a prefab dependency. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Warehouse/MonoDisc.cs:14-17]
- **No mixer field anywhere in content.** Do not author an `AudioMixer`; the 13 groups are filled from the game's mixer at level load. [game: ... — SLZ.Marrow.Audio.Audio3dManager]
- **`Audio3dManager` statics are per-level.** Reading `Audio3dManager.gunShot` before a level loads yields null; guard code mods that cache groups. [INFERENCE: `LoadMixers` is async, driven by the level plugin]
- **`Zone3dSound` and `SoundFx` do not exist in SDK 1.2.0/1.2.1**, so a pure-SDK pallet cannot add them; they need the Extended dummy scripts or a code mod.
- **`ParticleTint.burstCount` is parallel to `ParticleSystems`**; `SetParticleBurstCount` indexes it, so a missing entry is skipped/throws. [INFERENCE: array field + per-system API]
- **`DecalProjector.maxDecalVerts = 80`** is a const: a decal on a dense/curved collider looks clipped rather than failing loudly. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/VFX/DecalProjector.cs:119]
- **`SpawnEvents` needs its `_poolee`**, which `ValidateComponent()` fills from the parent; a prefab copied without validation silently never despawns. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/Marrow/Pool/SpawnEvents.cs:41-45]
- **VFX crates are commonly `redacted: true`** in shipped pallets (preview-only, hidden from the spawn menu). Redaction does not affect spawning by reference. [local: .../BaBaCorp.MidnightPenthouse.pallet.json:75]
- **`SLZ.VFX.DecalProjector` is not URP's `DecalProjector`**; importing the URP component will not produce game decals. [src: ext/MarrowSDKExt/Scripts/SLZ.Marrow/SLZ/VFX/DecalProjector.cs:17]
- Headroom is a rule: ambience .05–.25, music < .3, so gunshots/impacts sit above them without clipping. [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneAmbience.cs:20-22] [src: Scripts/SLZ.Marrow/SLZ.Marrow.Zones/ZoneMusic.cs:20-22]

## Verification notes

- Read full SDK sources: `MonoDisc.cs`, `AudioVarianceData.cs`, `AudioReverbData.cs`, `ZoneMusic.cs`, `ZoneAmbience.cs`, `VFXCrate.cs`, `SurfaceDataCard.cs`, `ImpactProperties.cs`, `CrateReference.cs`, `SpawnDecorator.cs`; editor `CrateWizard.cs`, `CreateCrateEditorWindow.cs`, `DataCardCreatorEditor.cs`.
- Read Extended dummy scripts (field/API shapes identical to the game's serialized types): `Marrow/Audio/{Audio3dManager,Audio2dManager,AudioPlayer,ManagedAudioPlayer,FootstepSFX,AmbAndMusic,MusicAmbience2dSFX}.cs`, `Marrow/Pool/{Poolee,AssetSpawner,SpawnPolicy,VFXSpawnPolicy,SpawnEvents,DespawnDelay}.cs`, `Marrow/Data/{Spawnable,VFXSpawnable,SpawnPolicyData,VFXSpawnPolicyData}.cs`, `Marrow/Warehouse/SoundFx.cs`, `Marrow/Zones/Zone3dSound.cs`, `Marrow/VFX/SpawnEffects.cs`, `Marrow/{GunSFX,ShellSFX,ImpactSFX,ImpactSfxManager,Atv}.cs`, `Marrow/PuppetMasta/SubBehaviourSfx.cs`, `Data/SurfaceData.cs`, `Marrow/Data/DecalAtlasData.cs`, `VFX/DecalProjector.cs`.
- Decompiled `Il2CppSLZ.Marrow.dll` (ilspycmd 11.2.0) and confirmed game member sets for: `Audio.{Audio3dManager,Audio2dManager,AudioPlayer,FootstepSFX}`, `Pool.{SpawnEvents,Poolee,VFXSpawnPolicy}`, `Data.{VFXSpawnable,VFXSpawnPolicyData,DecalAtlasData,Spawnable}`, `Warehouse.{SoundFx,SurfaceDataCard,VFXCrate}`, `Zones.{ZoneMusic,ZoneAmbience,Zone3dSound}`, `{Gun,GunSFX,ShellSFX,FirearmCartridge,ImpactSFX,ImpactSfxManager,ParticleTint,ImpactProperties}`, `VFX.{SpawnEffects,RBInfo}`, `SLZ.VFX.DecalProjector`, `SLZ.Data.SurfaceData`.
- Confirmed absent from SDK 1.2.0 scripts: `SoundFx`, `VFXSpawnPolicy`, `VFXSpawnPolicyData`, `Zone3dSound`, `Audio3dManager`, `Audio2dManager`, `ParticleTint`, `DecalProjector`, `SurfaceData`.
- Decompiled `BoneLib.dll` (installed 2026-01-22 build) and read `BoneLib.Audio.PlayAtPoint`'s call into `Audio3dManager.PlayAtPoint` (pitchRng 0, minDistance 0).
- Pallet evidence: `BaBaCorp.MidnightPenthouse.pallet.json` (one `crate-vfx#0`, five `datacard-monodisc#0`, packed `AudioClip` GUIDs, `dataCardAsset` GUIDs); type counts across 83 installed pallets (`datacard-monodisc#0` ×182, `crate-vfx#0` ×2).
- Unity audio defaults from the local SDK project's `ProjectSettings/AudioManager.asset`.
- No Unity run and no in-game audio capture; behaviour that depends on native method bodies is marked `[INFERENCE]`.

## Open questions

- Whether `ZoneMusic.clipMain` or `track` wins when both are assigned (same for `ZoneAmbience.clipMain`/`ambientTrack`) — native body unreadable.
- Whether `SoundFx.IsBundledDataCard()` returns `false` in the shipped build (the dummy says `false`, `MonoDisc` says `true`).
- The exact meaning/trigger of the `clipHalfMo` pairs (slow-motion variant inferred from the name).
