---
title: In-game UI, BoneMenu, HUDs and VR input
applies_to: BoneLib 3.1.4 installed (functionally 3.2.1), BoneLib 3.2.2 latest, BONELAB 1.744.58126, Unity 2021.3.16f1, Marrow SDK 1.2.x
confidence: high for decompiled BoneLib/BoneMenu and game UI types; medium for integration/UX guidance; low for Quest-specific frame costs without device profiling
last_verified: 2026-12-11
---

# In-game UI, BoneMenu, HUDs and VR input

This is the UI axis of `06-code-modding-runtime.md` and `14-code-mod-recipes.md`. It does not re-explain MelonLoader project setup, spawning, or the basic BoneMenu recipe; it covers the complete BoneMenu surface, composition/persistence/performance, the game's own UI plumbing, custom world-space uGUI HUDs, notifications, and VR pointer input.

Path convention: `[local: Mods\BoneLib.dll › Type]` means a decompiled type in the installed BoneLib assembly; `[game: Assembly-CSharp.dll › Type]` means a decompiled IL2CPP interop type.

## TL;DR
- **Use BoneMenu for settings and spawn lists.** It is a C#-only, TMP-based menu injected into the game's Preferences panel. You never create a Canvas, prefab, or input handler. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.Page]`
- **BoneMenu is not a HUD and cannot draw in the world.** For reticles, ammo counters, progress bars and toasts, create one world-space uGUI Canvas and drive it from `OnUpdate`; do not try to repurpose BoneMenu.
- **Element `.Value =` does not invoke your callback.** It only calls `OnElementChanged` (visual refresh). Callbacks fire from `Increment`/`Decrement`, boolean select, enum cycle, and the VR keyboard's submit path. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.IntElement.Value]`
- **Page-level visual properties only redraw on open.** Changing `Name`, `Logo`, `Background`, `BackgroundOpacity` or `ElementSpacing` on the current page does not update the header/background/layout until the page is reopened; `OnPageUpdated` only redraws elements. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIMenu.OnPageOpened]`
- **Notifications are BoneLib's head-title popups, not a toast system.** `Notifier.Send` queues one notification at a time, is ignored while loading, and requires a live `TutorialRig`/`HeadTitles`. `Message` is mandatory; `Title` is read only when `ShowTitleOnPopup` is true, so a null title is safe only then. `[local: Mods\BoneLib.dll › BoneLib.Notifications.Notifier]`
- **Do not replace the game's EventSystem/input module to make custom UI clickable.** BONELAB's native menus use their own cursor path (`PanelView.UpdateCursor`, `PopUpMenuView.Trigger`), not uGUI's EventSystem. A second `XRUIInputModule`/`EventSystem` can steal input from the game. `[game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.PanelView]`
- **Quest:** one small canvas, `raycastTarget=false` on every non-interactive graphic, no per-frame `LayoutGroup`/text updates, and split animated islands into child canvases. Meta's own UI guidance is canvas isolation, not one giant canvas. `[web: https://developers.meta.com/horizon/documentation/unity/unity-isdk-uiset]`

## 1. Which UI surface to use

| Need | Use | Why |
|---|---|---|
| Settings, toggles, spawn lists, admin/debug actions | **BoneMenu** | Zero scene/UI work, VR keyboard, dialogs, paging, rich text, already integrated into Preferences. |
| Persistent in-world HUD (ammo, status, timer, progress) | **World-space uGUI Canvas** | Full layout/animation control; no input module required if non-interactive. |
| In-world interactive menu/panel | **BoneMenu**, or a custom world-space Canvas with a deliberate pointer solution | BoneMenu is far cheaper; custom VR pointer input is the hard part. |
| Flat debug overlay / dev tool | uGUI screen-space or UI Toolkit screen-space | Simple and readable on monitor; not suitable for in-world VR. |
| Toast/transient message | BoneLib `Notifier`, or your HUD's own toast queue | BoneLib's notifier is head-title based and one-at-a-time; HUD toasts are independent. |
| Confirmation/alert | `Menu.DisplayDialog` | Native BoneMenu modal; do not build one unless you need non-BoneMenu UI. |

BoneMenu costs essentially nothing when closed: it is inactive UI under the game's Preferences panel. A custom world-space Canvas costs fill rate every frame it is active, plus a draw call per material/texture batch. `[INFERENCE]` based on uGUI Canvas behavior and Quest's tiled GPU; measure with OVR Metrics.

## 2. BoneMenu complete API

Everything below is in `BoneLib.BoneMenu` unless noted. The installed DLL's version string is 3.1.4 but it contains 3.2.1-era APIs; 3.2.2 is the latest release and only changes Quest pagination and `Audio.PlayAtPoint`. `[local: Mods\BoneLib.dll; web: https://github.com/yowchap/BoneLib/releases]`

### 2.1 `Menu` (static)

| Member | Signature / behavior |
|---|---|
| `CurrentPage` | `Page` get/set; setter calls `OpenPage`. |
| `ActiveDialog` | `Dialog` get-only; **not cleared** when the dialog closes. |
| `OnPageCreated` | `event Action<Page>`; declared but never invoked in this DLL. |
| `OnPageOpened`, `OnPageUpdated`, `OnPageRemoved` | `event Action<Page>`; used by the GUI and page links. |
| `Initialize()` | Public, but BoneLib calls it; do not call it from a mod. |
| `OpenPage(Page)` | Null opens `Page.Root` (only safe after init). |
| `PreviousPage()`, `NextPage()`, `OpenParentPage()` | Index-page navigation; `NextPage` has an index bug on non-indexed pages. |
| `DestroyPage(Page)` | Removes the page and links to it; `Page.Root` has a null `Parent` and throws. |
| `DisplayDialog(string title, string message, Texture2D icon = null, Action confirm = null, Action deny = null)` | Creates and opens a `Dialog` immediately. |
| `DisplayDialog(DialogData)` | Same, with primary/secondary colors. |

`[local: Mods\BoneLib.dll › BoneLib.BoneMenu.Menu]`

- `Page.Root` is set by `Menu.Initialize` during BoneLib's `OnInitializeMelon`; creating pages from your own `OnInitializeMelon` is safe because BoneLib loads first with `MelonPriority(-1000000)`. `[local: Mods\BoneLib.dll › BoneLib.Main.OnInitializeMelon]`
- `OnPageCreated` exists but `Internal_OnPageCreated` has no caller. Do not build lifecycle logic on it.
- `Menu.NextPage()` on a non-indexed page with no index pages calls `Page.NextPage()` and can index `_indexPages[-1]`; use `Menu.OpenPage(page)` for explicit navigation. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.Page.NextPage]`

### 2.2 `Page`

| Group | Members |
|---|---|
| Fields/properties | `Page Parent`; `static Page Root { get; internal set; }`; `Page this[string name]` (returns `this` on miss); `string Name`; `Color Color`; `Texture2D Logo`; `Texture2D Background` (null → `DefaultBackground`); `float BackgroundOpacity` (clamped 0..1); `float ElementSpacing` (default 60, not clamped); `Texture2D DefaultBackground`; `IReadOnlyList<Element> Elements`; `IReadOnlyList<Page> IndexPages`; `int ElementCount`; `int CurrentIndexPage` (-1 until paged child opened); `bool IsIndexedChild`; `bool Filled` (`ElementCount == maxElements`); `bool Indexed` (`maxElements != 0`). |
| Constructors | `Page()`; `Page(string name, int maxElements = 0)`; `Page(Page parent, string name, int maxElements = 0)`; `Page(string name, Color color, int maxElements = 0)`; `Page(Page parent, string name, Color color, int maxElements = 0)`. |
| Element management | `Add(Element)`, `Remove(Element)`, `Remove(Element[])`, `RemoveAll()`, `RemovePage(Page)`, `RemovePageLinks(Page)`, `RemovePages(Page[])`, `GetChildPage(string)`, `TryGetChildPage(string, out Page)`. |
| Navigation | `GetPreviousPage()`, `GetNextPage()`, `NextPage()`, `PreviousPage()`. |
| Factories | `CreatePage()`, `CreatePage(string, Color, int maxElements = 0, bool createLink = true)`, `CreateFunction(string, Color, Action)`, `CreateInt(string, Color, int start, int increment, int min, int max, Action<int>)`, `CreateFloat(string, Color, float start, float increment, float min, float max, Action<float>)`, `CreateBool(string, Color, bool start, Action<bool>)`, `CreateEnum(string, Color, Enum value, Action<Enum>)`, `CreateString(string, Color, string start, Action<string>)`, `CreatePageLink(Page)`. |

`[local: Mods\BoneLib.dll › BoneLib.BoneMenu.Page]`

| Detail | Consequence |
|---|---|
| `CreatePage` is **idempotent by name** among child links; returns the existing child and ignores new color/maxElements. | Changing a page's name/capacity requires destroying/recreating it. |
| `GetChildPage` only scans `PageLinkElement`s. | A page created with `createLink:false` is invisible to `GetChildPage`/the indexer until `CreatePageLink`. |
| `maxElements` is immutable after construction (no property). | Treat capacity as a creation-time decision. |
| `Add` with `Indexed` and `Filled` creates/locates an index child page. | Parent holds first `maxElements`; overflow pages are `IsIndexedChild`. |
| `Filled` uses `==`, not `>=`; `maxElements == 0` means unlimited. | Do not mutate `_elements` behind the API and expect sane paging. |
| `RemoveAll` calls `Remove` per element; each triggers `OnPageUpdated`. | O(n²) and n redraws if open. Build off-page, then open. |
| `RemovePage` delegates to `Menu.DestroyPage`, removing links from the parent. | Global for that page object, not one link. |
| `Name/Color/Logo/Background/BackgroundOpacity/ElementSpacing` setters call `OnPageUpdated`. | But the GUI refreshes only elements on that event; header/background/layout update on `OnPageOpened`. Reopen to see page-level changes. |

### 2.3 Elements

| Type | Public members beyond `Element` |
|---|---|
| `FunctionElement` | `Texture2D Logo`, `Action Callback`; press invokes `Callback`. |
| `PageLinkElement : FunctionElement` | `Page LinkedPage`, `void AssignPage(Page)`; constructor callback opens the page. Do not overwrite `Callback`. |
| `IntElement` | `int Value`, `MinValue`, `MaxValue`, `int IncrementValue`, `Action<int> Callback`, `Increment()`, `Decrement()`, `static event Action<Element,int> OnValueChanged`. |
| `FloatElement` | Same with `float`; `Increment()`, `Decrement()`. |
| `BoolElement` | `bool Value`, `Action<bool> Callback`; `OnElementSelected()` toggles and invokes callback. |
| `EnumElement` | `Enum Value`, `Action<Enum> Callback`, `GetNext()` cycles `Enum.GetValues`. |
| `StringElement` | `string Value`, `Action<string> Callback`; `OnElementSelected()` invokes callback with current value. |
| `Element` | `Action OnElementChanged` (public field), `ElementName`, `ElementColor`, `ElementTooltip`, `HasTooltip`, `Properties`; virtual `OnElementAdded/Hover/Selected/Deselected/Pressed/Removed`; `SetProperty(ElementProperties)`, `SetTooltip(string)`. |

`[local: Mods\BoneLib.dll › BoneLib.BoneMenu.Element; BoneLib.BoneMenu.IntElement; BoneLib.BoneMenu.BoolElement; BoneLib.BoneMenu.StringElement]`

`ElementProperties` is exactly `Default = 0`, `NoBorder = 1`, `Passwor = 2` (the typo is in the DLL; there is no `Password`). `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.ElementProperties]`

Callback semantics, verified by decompiling the GUI elements:

| Element | Fires callback | Does **not** fire it |
|---|---|---|
| Function | GUI `OnPressed` → `OnElementSelected`. | Setting `Callback`. |
| Int/Float | GUI +/- → `Increment()`/`Decrement()`. | `element.Value = x`; changing min/max/increment. |
| Bool | GUI press → `OnElementSelected` toggles + callback. | `element.Value = x`. |
| Enum | GUI press → `GetNext()` → callback. | `element.Value = x`. |
| String | VR keyboard submit → `Keyboard.SubmitOutput` sets `Value`, then `OnElementSelected` → callback. | TMP field Enter → `GUIStringElement.OnInputFieldSubmit` sets `Value` only; `element.Value = x` also no callback. |

`Element.OnElementChanged` is a public **field**, and each GUI element combines its refresh delegate into it in `AssignElement`. Assigning `element.OnElementChanged = ...` yourself overwrites BoneMenu's refresh wiring; use `SetTooltip`, `ElementName`, or `Value` to trigger a redraw. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIStringElement.AssignElement]`

### 2.4 Dialogs

`Menu.DisplayDialog` creates `Dialog(title, message, icon, confirm, deny)` and opens it. `DialogData` fields are `Title`, `Message`, `Color Primary`, `Color Secondary`, `Texture2D Icon`, `Action Confirm`, `Action Deny`. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.DialogData]`

- Confirm/deny buttons are hidden when their action is null. The close X calls `OnDeclinePressed` (deny), not confirm. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIDialog]`
- `Dialog` stores `Icon`, but `GUIDialog.Draw()` applies only title, description and primary/secondary colors; **the icon is never drawn**. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIDialog.Draw]`
- `Menu.ActiveDialog` is not cleared on close; track your own state.
- Dialogs are not queued; a second `DisplayDialog` replaces the first. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.Menu.DisplayDialog]`
- Long messages have no scroll view; keep them short.

### 2.5 Rich text, colors, icons

- Labels are TextMeshPro with rich text enabled: `<color=#RRGGBB>`, `<b>`, `<i>`, `<size=...>`, `<rotate=...>` work in `Page.Name` and element names. Pass `Color.white` when the tag controls color. `[web: https://github.com/yowchap/BoneLib/wiki/BoneMenu]`
- `Page.Color` colors header text; `ElementColor` colors the label. Assigning `Page.Logo` hides the header text and aspect-fits the texture. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIMenu.DrawHeader]`
- `Page.Background` is a `Texture2D` drawn as a `RawImage` with `SetNativeSize`; `BackgroundOpacity` multiplies alpha. `DefaultBackground` is BoneLib's embedded black-grid blur.
- `FunctionElement.Logo` is a `Texture2D`, not a `Sprite`. Dialog colors: `Primary` is background, `Secondary` is header/body gradient. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.Dialog]`
- `NotificationText` strips tags unless `richText: true`; see §5.1.

### 2.6 Paging, layout and scrolling

- `Page.Root` is constructed with `maxElements = 10`, but top-level mod pages normally use the default `0` (unlimited) and scroll.
- A page with `maxElements = 8` keeps 8 elements and creates an index child for the 9th; footer arrows show `Page: n/N`. The parent is “page 0” (`CurrentIndexPage == -1`). `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIMenu.DrawFooter]`
- `ElementSpacing` is written directly to `VerticalLayoutGroup.spacing`; default 60 fits the stock prefab. No clamp; changes take effect next open. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIMenu.SetLayout]`
- Scroll buttons set `ScrollRect.velocity = spacing * elementCount / 2`; it is a flick, not a page jump. Prefer `maxElements` 8–12 for controller navigation. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIMenu.ScrollUp]` `[INFERENCE]`
- BoneMenu inserts its page at `pages[11]` in a 12-element array; this is hard-coded against the current game Preferences layout. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.MenuBootstrap.InjectPage]`

### 2.7 Performance model

- Each element type has a `GUIPool` initial size 8; `Spawn` grows by 8 when exhausted. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIPool]`
- `GUIMenu.OnPageUpdated` for the current page calls `_drawer.Clear()` then redraws **all** elements; each redraw returns every pooled object and respawns it. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.UI.GUIMenu.OnPageUpdated]`
- Adding N elements to the open page is O(N²) pool churn plus N full redraws. Build before opening; if rebuilding, do it while the page is not current, then open once.
- `PageLinkElement` subscribes to global `Menu.OnPageUpdated` and updates its label when its linked page changes; every link adds a handler. Hundreds of links are measurable. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.PageLinkElement.AssignPage]`
- Updating an element's label/tooltip/value refreshes only that element; page-level setters (`Name`, `Logo`, `Background`, spacing) trigger the full `OnPageUpdated` redraw. Do not drive clocks/progress through BoneMenu elements; use a HUD.
- Callbacks run on the Unity main thread from UI button handlers. Do not block; start a coroutine for long work.

### 2.8 Save/preferences

BoneMenu has **no persistence**. Use `MelonPreferences`; `BoneLib.ModPref<T>` wraps `MelonPreferences_Entry<T>` with an implicit conversion to `T` and exposes `.entry`. `[local: Mods\BoneLib.dll › BoneLib.ModPref<T>]`

1. Create category/entries once, not per page open.
2. Read `entry.Value` at the point of use; do not cache a stale copy.
3. `MelonPreferences.Save()` writes immediately; calling it from every int/float increment causes disk churn. Use an explicit Apply button or debounce/quit-save.
4. After `LoadFromFile()`, entries update in place, but BoneMenu elements keep old displayed values. Set `element.Value = entry.Value` (visual only, no callback) and refresh pending state.
5. `ModPref<T>` adds no change notification.

The full settings recipe is §6.2.

## 3. The game's own UI plumbing (what BoneMenu sits inside)
### 3.1 `PanelView`

`PanelView` is the base for Preferences, Spawnables, Avatars, Levels and Item Slots. Public surface: `PopUpMenuView popUpMenu`, `bool IsActive`, `VRStandaloneInputModule module`, virtual `CloseMenu()`, `Activate()`, `Deactivate()`, `bool Trigger()`, `void UpdateCursor(Vector3 origin, Vector3 forward, bool isPressed)`, `void Clear()`. `UpdateCursor` is the native pointer contract: the panel receives ray origin/forward/pressed itself and does not use uGUI `EventSystem`/`GraphicRaycaster`. `[game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.PanelView]`

`PreferencesPanelView : PanelView` adds `GameObject[] pages`, `int defaultPage`, `void PAGESELECT(int page = -1)`, `void ALLOFF()`; `PAGESELECT` activates one page and `ALLOFF` deactivates all. `[game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.PreferencesPanelView]`

`PopUpMenuView` fields: `radialPageView`, `itemSlotsPanelView`, `preferencesPanelView`, `spawnablesPanelView`, `levelsPanelView`, `avatarsPanelView`, static `instance`, `bool isActive`; methods `Activate(Transform head, Transform root, UIControllerInput, BaseController)`, `Deactivate()`, `Trigger(bool isDown, bool isSecondaryDown = true, UIControllerInput = null)`, `BypassToPreferences()`, `Add/RemovePreferencesMenu`, `Add/RemoveSpawnMenu`, `Add/RemoveScenesMenu`, `Add/RemoveAvatarsMenu`, `Add/RemoveDevMenu(Action spawnDelegate)`. `[game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.PopUpMenuView]`

`UIRig.Instance` exposes `popUpMenu` and `uiHud`; BoneLib's `Player.UIRig` is the same component. [game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.UIRig; local: Mods\BoneLib.dll › BoneLib.Player]

The avatar panel built on this plumbing, its selection/save flow, and the runtime swap API are documented in `34-avatar-runtime-and-selection.md`.

### 3.2 Injecting a custom page (advanced)

BoneMenu instantiates its page prefab as a child of `preferencesPanelView.transform`, appends it to `pages`, and calls `PAGESELECT(index)`; Fusion appends at the end. The index is the contract (other mods cache indices), so store the index you receive, append once after `UIRig` exists, and also add a button/menu entry that calls `PAGESELECT`. This is unsupported game plumbing, not a BoneLib API. `[local: Mods\BoneLib.dll › BoneLib.BoneMenu.MenuBootstrap.InitializeReferences; game: LabFusion.dll › LabFusion.Menu.MenuCreator.InjectPage]` `[INFERENCE]`

For a normal mod, **do not inject a page**; create a BoneMenu page. It is already integrated and survives menu layout changes better.

## 4. Custom world-space UI (uGUI)

### 4.1 Canvas setup

A non-interactive HUD is one `GameObject` with `Canvas` (`RenderMode.WorldSpace`), `CanvasScaler` (`ConstantPixelSize`), a `RectTransform` sized ~640×360 and scaled `0.001` (0.64 m × 0.36 m). The full creation is in §6.5. `[game: UnityEngine.UI.dll › UnityEngine.UI.CanvasScaler; UnityEngine.UIModule.dll › UnityEngine.Canvas]`

Guidance:

- Place the canvas 0.5–0.8 m from the head and 0.1–0.2 m below eye level; scale 0.001 makes 1000 canvas units ≈ 1 m. `[INFERENCE]`
- Do **not** parent a HUD directly to `Player.Head`; it inherits head rotation and is uncomfortable. Use a soft-follow position/rotation in `OnUpdate` (recipe §6.5).
- Non-interactive HUDs need no `GraphicRaycaster`, no `EventSystem`, and no `Canvas.worldCamera`. Set `raycastTarget = false` on every `Text`/`Image`/`TMP_Text`.
- For interaction, add a `GraphicRaycaster` (or `TrackedDeviceGraphicRaycaster`) and an event camera. In VR this is where the complexity starts; see §4.4.
- Canvas `sortingOrder` only orders canvases within the same render pipeline/sorting layer; world-space canvases are also depth-tested against world geometry. A HUD 0.6 m from the head can be occluded by a held gun. Use a dedicated layer and a camera that renders it, or accept depth interaction. `[INFERENCE]`

### 4.2 Text, images, progress

- Use `Il2CppTMPro.TextMeshProUGUI`, not `UnityEngine.UI.Text`. Assign `tmp.font = TMP_Settings.defaultFontAsset` when creating at runtime; otherwise the text may be invisible. `[game: Unity.TextMeshPro.dll › Il2CppTMPro.TMP_Settings.defaultFontAsset]`
- For a progress bar, use `Image` with `type = Image.Type.Filled`, `fillMethod = Image.FillMethod.Horizontal`, `fillAmount = 0..1`; a null sprite still draws a white quad, but assigning a 1×1 sprite is deterministic. `[game: UnityEngine.UI.dll › UnityEngine.UI.Image]`
- Cache `TextMeshProUGUI` and `Image` references. Do not `GetComponent`/`Find` per frame.
- Only assign `tmp.text` when the string actually changes; TMP rebuilds its mesh on assignment. Same for `fillAmount` when unchanged.
- Set `tmp.enableWordWrapping`/overflow deliberately; long status strings can push layout or overflow the canvas. Use fixed-size rects and truncate.

### 4.3 UI Toolkit

Unity 2021.3 runtime UI Toolkit (`UIDocument` + `PanelSettings`) renders a screen-space panel or a panel to a `RenderTexture`. The 2021.3 `PanelSettings` fields include `m_TargetTexture`, `m_SortingOrder`, `m_TargetDisplay`, scale/reference resolution, and dynamic atlas settings; there is no world-space render-mode field. `[game: UnityEngine.UIElementsModule.dll › UnityEngine.UIElements.PanelSettings]`

For BONELAB: screen-space UI Toolkit is usable for a flat debug overlay, but a screen-space panel is not in the world. World-space UI Toolkit requires rendering to a `RenderTexture`, placing it on a quad, and routing pointer coordinates yourself; `UIDocument`/`PanelSettings` provide no VR pointer. BONELAB's input path is built around uGUI/`PanelView`, not UI Toolkit. `[INFERENCE]` Use uGUI for in-world UI here; use UI Toolkit only for a deliberate flat tool.

### 4.4 XR input stack available in the game assemblies

The game ships Unity XR Interaction Toolkit UI types and SLZ's cursor:

| Type | Key surface |
|---|---|
| `UnityEngine.XR.Interaction.Toolkit.UI.XRUIInputModule : UIInputModule` | `RegisterInteractor(IUIInteractor)`, `UnregisterInteractor(IUIInteractor)`, `GetInteractor(int pointerId)`, `GetTrackedDeviceModel(IUIInteractor, out TrackedDeviceModel)`, `m_MaxTrackedDeviceRaycastDistance`, `m_ActiveInputMode`, `m_EnableXRInput/MouseInput/TouchInput`, `m_RegisteredInteractors`. |
| `UnityEngine.XR.Interaction.Toolkit.UI.TrackedDeviceGraphicRaycaster : BaseRaycaster` | `Raycast(PointerEventData, List<RaycastResult>)`, `PerformRaycast(...)`, `m_IgnoreReversedGraphics`, `m_CheckFor2DOcclusion`, `m_CheckFor3DOcclusion`, `m_BlockingMask`, `m_RaycastTriggerInteraction`. |
| `UnityEngine.XR.Interaction.Toolkit.UI.IUIInteractor` | `UpdateUIModel(ref TrackedDeviceModel)`, `TryGetUIModel(out TrackedDeviceModel)`. |
| `Il2CppSLZ.Marrow.Input.XRUICursor` | `HitPoint`, `IsHit`, `UpdateUIModel(ref TrackedDeviceModel)`, `TryGetUIModel(out TrackedDeviceModel)`, `Click(bool)`; serialized `_maxRaycastDistance`, `_raycastMask`, `_lineRenderer`. |
| `Il2CppSLZ.Bonelab.VRStandaloneInputModule : VRInputModule` | The game's legacy/standalone input module; fields include `inputMode`, axes/buttons, `hasHitUIElement`. |

`[game: Unity.XR.Interaction.Toolkit.dll › ...XRUIInputModule; ...TrackedDeviceGraphicRaycaster; ...IUIInteractor]` `[game: Il2CppSLZ.Marrow.dll › Il2CppSLZ.Marrow.Input.XRUICursor]` `[game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.VRStandaloneInputModule]`

The native menus do not use this stack for their cursor: `PanelView.UpdateCursor` is a direct origin/forward/pressed call. `XRUICursor` has no callers in the scanned game IL (its methods are `CallerCount(0)`), so treating it as the game's active UI interactor is **not** supported by evidence. `[game: Il2CppSLZ.Marrow.dll › XRUICursor]` `[INFERENCE]`

Practical choices for a custom interactive canvas:

1. **Manual raycast** (most controllable for a mod): cast from a controller/head, intersect the canvas plane, test the local rect, then invoke the target `Button`/`IPointerClickHandler`. No EventSystem replacement. See the pattern below.
2. **XRI stack**: create a dedicated `EventSystem` with `XRUIInputModule` and `TrackedDeviceGraphicRaycaster`, register an `XRUICursor` or a valid `IUIInteractor`, and verify it does not steal input from the game's menu. Because `IUIInteractor` is an IL2CPP interop type and `XRUICursor` has no game callers, this path is `[UNVERIFIED]` for BONELAB specifically.
3. **BoneMenu** for anything that can be a list of buttons/settings. This avoids the input problem entirely.

Manual world-canvas click pattern (pseudo-code, not compiled here):

```csharp
Ray ray = new Ray(origin.position, origin.forward);
Plane plane = new Plane(canvas.transform.forward, canvas.transform.position);
if (!plane.Raycast(ray, out float distance)) return;
Vector3 world = ray.GetPoint(distance);
Vector3 local = canvas.transform.InverseTransformPoint(world);
Rect rect = canvas.GetComponent<RectTransform>().rect;
if (!rect.Contains(new Vector2(local.x, local.y))) return; // flat canvas only
// Find the topmost Graphic containing `world`, then Button.onClick.Invoke().
```

This ignores canvas rotation/scale if the canvas is not aligned; for a flat, camera-facing panel it is sufficient. `[INFERENCE]`

### 4.5 `XRUICursor` / interaction details

- `XRUICursor` uses `_maxRaycastDistance` and `_raycastMask` for its ray, writes `HitPoint`/`IsHit`, and updates a `TrackedDeviceModel` via `UpdateUIModel`. `Click(bool)` sets its click state. `[game: Il2CppSLZ.Marrow.dll › XRUICursor]`
- `XRUIInputModule.RegisterInteractor` is the only way to attach an interactor; `UnregisterInteractor` must be called before destroying it. `[game: Unity.XR.Interaction.Toolkit.dll › XRUIInputModule]`
- `TrackedDeviceGraphicRaycaster` is a per-Canvas raycaster; it performs 2D/3D occlusion checks against `m_BlockingMask` when enabled. For HUDs, disable occlusion; for physical panels, enable it. `[game: Unity.XR.Interaction.Toolkit.dll › TrackedDeviceGraphicRaycaster]`
- `VRStandaloneInputModule.hasHitUIElement` is a static hit flag; if you add a second module, verify this does not remain stuck true and suppress game input. `[game: Assembly-CSharp.dll › VRStandaloneInputModule]` `[INFERENCE]`

## 5. HUDs, notifications, toasts, progress

### 5.1 BoneLib notifications

`Notifier.Send(Notification)` enqueues; BoneLib's internal `OnUpdate` dequeues only when `!HelperMethods.IsLoading()` and a `RigManager` exists, and only after the previous head-title popup is no longer active. `[local: Mods\BoneLib.dll › BoneLib.Notifications.Notifier]`

`Notification` fields:

| Field | Type / default | Notes |
|---|---|---|
| `Title` | `NotificationText` (no initializer) | Set it; `Notifier` reads `.Text` when `ShowTitleOnPopup` is true. |
| `Message` | `NotificationText` (no initializer) | Set it; `Notifier` always reads `.Text`. |
| `ShowTitleOnPopup` | `bool` default false | False shows the literal `"New Notification"`, not your title. |
| `PopupLength` | `float` default `2f` | Passed to `HeadTitles.CUSTOMDISPLAY`; controls hold time. |
| `Type` | `NotificationType` default `Information` | `Information`, `Warning`, `Error`, `Success`, `CustomIcon`. |
| `CustomIcon` | `Texture2D` | Only used when `Type == CustomIcon`. |

`NotificationText` is a struct with `Text`, `Color`, `RichText`; its constructor strips `<...>` tags unless `richText: true`. There is an implicit conversion from `string`. The `Color` field is not applied by BoneLib's `Notifier` (it passes only `.Text` to `HeadTitles`), so color must be carried by rich text and `richText: true`. `[local: Mods\BoneLib.dll › BoneLib.Notifications.NotificationText; BoneLib.Notifications.Notifier.DequeueNotification]`

Failure modes:

- `Message` left null → `NullReferenceException` inside `Notifier.DequeueNotification`, not at `Send`; a null `Title` throws only when `ShowTitleOnPopup` is true.
- Called during level load → queue holds until `IsLoading()` is false; it may appear much later.
- Many rapid sends → queue grows; each waits for the previous popup's full `PopupLength`. No coalescing.
- Notification queue is a plain `Queue<T>`; call `Send` from the main thread only. `[INFERENCE]`


### 5.2 Direct game notification/tutorial APIs

For richer control, call the game types directly:

```csharp
HeadTitles t = TutorialRig.Instance.headTitles;
t.CUSTOMDISPLAY("TITLE", "Subtitle", sprite, 3f, clip, false, null, null, null, null);
t.CLOSEDISPLAY();
TutorialRig.Instance.CUSTOMTUTORIAL(TutorialRig.InputHighlight.trigger,
    TutorialRig.InputHighlight.none, TutorialRig.LocationHighlight.none_l,
    TutorialRig.LocationHighlight.none_r, TutorialRig.SpecificHand.right,
    true, "", "", 1, 4f, null, null, null, null);
```

`HeadTitles.CUSTOMDISPLAY(string incomingTitle = "", string incomingSubTitle = "", Sprite incomingSprite = null, float holdTime = 0f, AudioClip audioClip = null, bool isAvatarLevel = false, Sprite sprite_A = null, Sprite sprite_B = null, Sprite sprite_C = null, Sprite sprite_D = null)`. `TutorialRig.InputHighlight` values: `none`, `trigger`, `button_A`, `button_B`, `grip`, `joystick`, `touchpad`, `gripTrig`; `LocationHighlight` has `none_l/left_l/right_l/up_l/down_l/upDown_l/leftRight_l/all_l` and `_r` equivalents; `SpecificHand`: `none`, `both`, `either`, `left`, `right`. `[game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.HeadTitles; Il2CppSLZ.Bonelab.TutorialRig]`

`TutorialRig.Instance` can be null outside a level; check it and `headTitles` before calling. `[INFERENCE]`

### 5.3 Toasts and progress bars

There is no public BoneLib toast API. `Notifier` is a head-title popup with a queue and a minimum lifecycle; it is not a lightweight corner toast. For in-world toasts/progress:

- Build one world-space HUD Canvas (§6.5).
- Keep a `Queue<string>` and a timer; show one toast at a time, fade with `CanvasGroup` or TMP alpha.
- For progress, use one `Image` fill; update it at 10–20 Hz, not every frame, and only when the value changes by a visible epsilon.
- Do not call `UI_HUD.ProgressBar()` or `ResetLevel()`; both are private coroutines tied to the game's reset-level flow. `UI_HUD` public methods include `UIHudSetup`, `UpdateUI`, `OnHandItemSlotRemovedRight/Left`, `SHOWAMMO`, `POPUPRELOADSCENE`, `INVENTORYOPEN`, `HEADHUDFOLLOW`, `HEADHUDFOLLOWTIMED`, `DisplayAmmo`, `DisplayReloadLevel`, `OnHandItemSlotRight`, `OnHandItemSlotLeft`, `GetWeaponFromSlot`, `CheckAmmoForHeldGuns`, `IsAmmoLowByCartridge`, plus private ammo/reset coroutines. `[game: Assembly-CSharp.dll › Il2CppSLZ.Bonelab.UI_HUD]`

`UI_HUD` is not a general-purpose HUD framework; extending it is unsupported. A separate canvas avoids fighting the game's ammo/reset layout.

### 5.4 Quest considerations

- Quest's default quality preset is HDR off, MSAA 1×, no shadow maps, 512 MB texture streaming; UI still costs fill rate and draw calls. `[local: 23-quest-build-performance.md §1]`
- Minimum VR frame rate is 72 FPS = 13.9 ms/frame. `[web: https://developers.meta.com/horizon/documentation/native/android/po-perf-opt-mobile]`
- Split animated UI into child canvases so a changing element does not rebuild the whole panel; Meta's UI Set guidance recommends canvas “islands.” `[web: https://developers.meta.com/horizon/documentation/unity/unity-isdk-uiset]`
- UI sprites should be atlased and ASTC-compressed for Android; avoid large RGBA UI textures and mipmaps. `[local: 23-quest-build-performance.md §2]`
- Avoid `LayoutGroup` + `ContentSizeFitter` on frequently changing HUD text; use fixed rects and anchors. `[INFERENCE]`
- Avoid transparent full-screen quads and large blurred backgrounds; they are overdraw. Use a small backplate with alpha. `[INFERENCE]`

## 6. Recipes

The minimal page and HUD were compiled in `_research/ui/verify` against the installed assemblies; the full compilable source is `_research/ui/verify/src/UiRecipes.cs`.

### 6.1 Compile-verified minimal mod page

```csharp
using BoneLib.BoneMenu; using MelonLoader; using UnityEngine;
[assembly: MelonInfo(typeof(UiDemo.UiMod), "UI Demo", "1.0.0", "you")]
[assembly: MelonGame("Stress Level Zero", "BONELAB")]
namespace UiDemo;
public sealed class UiMod : MelonMod
{
    public override void OnInitializeMelon()
    {
        Page page = Page.Root.CreatePage("UI Demo", new Color(0.25f, 0.75f, 1f));
        page.CreateFunction("Ping", Color.white, () => LoggerInstance.Msg("ping"))
            .SetTooltip("Rich text <b>works</b> in names and tooltips.");
        Page nested = page.CreatePage("Nested <color=#ffcc00>Page</color>", Color.yellow, 8);
        nested.CreateBool("Enabled", Color.green, true,
            value => LoggerInstance.Msg($"enabled={value}"));
    }
}
```

Build: pass. Runtime: appears under Preferences → BoneMenu. Failure: missing page → built before BoneLib init or BoneLib absent; duplicate page → `CreatePage` returned the existing same-named page.

### 6.2 Settings page with explicit apply/revert

Extends `14-code-mod-recipes.md` Recipe 9 with pending state, reset, and a dialog. Avoids a disk write per increment.

```csharp
using BoneLib.BoneMenu; using MelonLoader; using UnityEngine;

internal static class SettingsPage
{
    private static MelonPreferences_Category _cat;
    private static MelonPreferences_Entry<bool> _enabled;
    private static MelonPreferences_Entry<int> _count;
    private static MelonPreferences_Entry<float> _scale;
    private static BoolElement _enabledEl;
    private static IntElement _countEl;
    private static FloatElement _scaleEl;
    private static bool _pendingEnabled;
    private static int _pendingCount;
    private static float _pendingScale;

    internal static void Build(Page root)
    {
        if (_cat != null) return;
        _cat = MelonPreferences.CreateCategory("UiVerify", "UI Verify");
        _enabled = _cat.CreateEntry("Enabled", true, "Enabled");
        _count = _cat.CreateEntry("Count", 1, "Count");
        _scale = _cat.CreateEntry("Scale", 1f, "Scale");
        Page page = root.CreatePage("Settings", new Color(0.4f, 1f, 0.4f));
        _enabledEl = page.CreateBool("Enabled", Color.green, _enabled.Value, v => _pendingEnabled = v);
        _countEl = page.CreateInt("Count", Color.cyan, _count.Value, 1, 0, 20, v => _pendingCount = v);
        _scaleEl = page.CreateFloat("Scale", Color.yellow, _scale.Value, 0.05f, 0.1f, 2f, v => _pendingScale = v);
        _enabledEl.SetTooltip("Applied only when you press Apply.");
        page.CreateFunction("Apply & save", Color.green, Apply);
        page.CreateFunction("Revert", Color.yellow, Revert);
        Revert();
    }

    private static void Apply()
    {
        _enabled.Value = _pendingEnabled; _count.Value = _pendingCount; _scale.Value = _pendingScale;
        MelonPreferences.Save();
    }

    private static void Revert()
    {
        _pendingEnabled = _enabled.Value; _pendingCount = _count.Value; _pendingScale = _scale.Value;
        SyncElements();
    }

    private static void SyncElements()
    {
        // Value setters redraw but do NOT invoke the element callback.
        _enabledEl.Value = _pendingEnabled; _countEl.Value = _pendingCount; _scaleEl.Value = _pendingScale;
    }
}
```

Build: pass. Failure: values reset on restart → `Apply` never called or wrong category ID; UI stale after external edit → call `SyncElements` after reloading entries.

### 6.3 Spawn menu with nested categories

```csharp
using BoneLib; using BoneLib.BoneMenu; using UnityEngine;

internal static class SpawnMenu
{
    internal static void Build(Page root)
    {
        Page page = root.CreatePage("Spawn", new Color(1f, 0.4f, 1f));
        Add(page.CreatePage("Guns", Color.red, 8), CommonBarcodes.Guns.All);
        Add(page.CreatePage("NPCs", Color.yellow, 8), CommonBarcodes.NPCs.All);
    }
    private static void Add(Page page, System.Collections.Generic.List<string> barcodes)
    {
        foreach (string barcode in barcodes)
        {
            string captured = barcode;
            page.CreateFunction(Label(captured), Color.white, () => Spawn(captured));
        }
    }
    private static string Label(string barcode) => barcode.Substring(barcode.LastIndexOf('.') + 1);
    private static void Spawn(string barcode)
    {
        if (Player.Head == null) return;
        HelperMethods.SpawnCrate(barcode, Player.Head.position + Player.Head.forward * 0.4f,
            Quaternion.identity, Vector3.one);
    }
}
```

Build: pass. Failure: spawn no-op → `Player.Head` null; odd labels → barcode has no `.`; placement is in front of the head, not a surface hit.

### 6.4 Notification + dialog

```csharp
using BoneLib.BoneMenu; using BoneLib.Notifications; using UnityEngine;

internal static class Messages
{
    internal static void Warn() => Notifier.Send(new Notification {
        Title = new NotificationText("UI Demo"),
        Message = new NotificationText("This is a warning.", Color.yellow, richText: true),
        ShowTitleOnPopup = true,
        PopupLength = 3f,
        Type = NotificationType.Warning
    });
    internal static void ConfirmDelete() => Menu.DisplayDialog(new DialogData {
        Title = "Delete data?",
        Message = "This cannot be undone.",
        Primary = new Color(0.25f, 0.05f, 0.05f),
        Secondary = new Color(0.45f, 0.1f, 0.1f),
        Confirm = () => MelonLoader.MelonLogger.Msg("deleted"),
        Deny = () => MelonLoader.MelonLogger.Msg("cancelled")
    });
}
```

Build: pass. Runtime: `NotificationText` strips tags unless `richText`; the `Color` field is not applied by BoneLib's notifier. Dialog icons are not drawn. Failure: NRE in `Notifier` → `Message` omitted (or `Title` omitted with `ShowTitleOnPopup`); dialog no-op → wrong overload/no actions.

### 6.5 Custom HUD core (world-space canvas)

Essential part of the compiled HUD; the verify source also has a background and toast helper. Drive `Tick` from `MelonMod.OnUpdate`; build/destroy on level load/unload.

```csharp
using Il2CppTMPro; using UnityEngine; using UnityEngine.UI;

internal static class Hud
{
    private static GameObject _root;
    private static TextMeshProUGUI _status, _toast;
    private static Image _fill;
    private static float _until;

    internal static void Build()
    {
        if (_root != null || BoneLib.Player.Head == null) return;
        _root = new GameObject("MyHud");
        Canvas canvas = _root.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.WorldSpace; canvas.sortingOrder = 100;
        _root.AddComponent<CanvasScaler>().uiScaleMode = CanvasScaler.ScaleMode.ConstantPixelSize;
        RectTransform rect = _root.GetComponent<RectTransform>();
        rect.sizeDelta = new Vector2(640f, 360f); rect.localScale = Vector3.one * 0.001f;

        _status = MakeText("Status", "HUD ready", 28, new Vector2(600f, 240f), new Vector2(20f, -20f));
        _toast = MakeText("Toast", "", 24, new Vector2(600f, 60f), new Vector2(20f, 20f));
        _toast.color = new Color(1f, 1f, 1f, 0f);
        Image bar = MakeImage("BarBackground", new Color(0.2f, 0.2f, 0.2f, 0.9f));
        RectTransform barRect = bar.rectTransform;
        barRect.anchorMin = barRect.anchorMax = new Vector2(0f, 1f);
        barRect.pivot = new Vector2(0f, 1f);
        barRect.anchoredPosition = new Vector2(20f, -280f); barRect.sizeDelta = new Vector2(600f, 16f);
        _fill = MakeImage("BarFill", new Color(0.2f, 0.9f, 0.4f, 1f));
        _fill.transform.SetParent(barRect, false);
        _fill.type = Image.Type.Filled; _fill.fillMethod = Image.FillMethod.Horizontal;
        _fill.fillAmount = 0f; Stretch(_fill.rectTransform);

        Transform head = BoneLib.Player.Head;
        Vector3 target = head.position + head.forward * 0.6f + Vector3.down * 0.12f;
        _root.transform.position = target;
        _root.transform.rotation = Quaternion.LookRotation(target - head.position);
    }

    internal static void Tick(float dt)
    {
        if (_root == null) return;
        Transform head = BoneLib.Player.Head;
        if (head == null) { _root.SetActive(false); return; }
        _root.SetActive(true);
        Vector3 target = head.position + head.forward * 0.6f + Vector3.down * 0.12f;
        float t = 1f - Mathf.Exp(-12f * Mathf.Max(dt, 0.0001f));
        _root.transform.position = Vector3.Lerp(_root.transform.position, target, t);
        Vector3 look = _root.transform.position - head.position;
        if (look.sqrMagnitude > 0.0001f)
            _root.transform.rotation = Quaternion.Slerp(_root.transform.rotation,
                Quaternion.LookRotation(look), t);
        Color c = _toast.color; c.a = Mathf.Clamp01(_until - Time.unscaledTime); _toast.color = c;
    }

    internal static void SetStatus(string text) => _status.text = text;
    internal static void SetProgress(float value) => _fill.fillAmount = Mathf.Clamp01(value);
    internal static void Toast(string text, float seconds = 3f)
    {
        _toast.text = text; _until = Time.unscaledTime + Mathf.Max(0.1f, seconds);
        Color c = _toast.color; c.a = 1f; _toast.color = c;
    }
    internal static void Destroy()
    {
        if (_root != null) Object.Destroy(_root);
        _root = null; _status = null; _toast = null; _fill = null;
    }

    // MakeText/MakeImage/Stretch are in the verified source: they add TMP/Image,
    // set raycastTarget=false, and anchor to the top-left. Omitted here for brevity.
}
```

Hook it:

```csharp
Hooking.OnLevelLoaded += _ => Hud.Build();
Hooking.OnLevelUnloaded += Hud.Destroy;
public override void OnUpdate() => Hud.Tick(Time.unscaledDeltaTime);
```

Runtime: soft-follows the head and faces it; `SetStatus`/`SetProgress`/`Toast` are safe after `Build`. Failure: invisible → `TMP_Settings.defaultFontAsset` null, scale too small, or `Player.Head` null; text backwards → reverse the `LookRotation` direction.

## 7. LabFusion menu integration

Fusion does **not** add a page to BoneMenu. It spawns its own menu prefab, appends it to `PreferencesPanelView.pages`, adds a “Fusion” button to the game's `page_OPTIONS` grid, and calls `PAGESELECT(index)`. `MenuCreator.InjectPage` appends at `pages.Length`; `MenuPageHelper.PopulatePages` wires Fusion's own pages. `[game: LabFusion.dll › LabFusion.Menu.MenuCreator; LabFusion.Menu.MenuPageHelper]`

There is no public “add a page to the Fusion menu” API. `MenuPageHelper` exposes `RootPage`, `MenuParent`, `LogOutElement`, and `PopulatePages`, but the latter is called by Fusion after spawning its content and expects the Fusion prefab's named pages. Do not call it for your own page.

For Fusion-aware UI:

- Put your settings/actions in your own **BoneMenu** page. Gate visible options with `LabFusion.Network.NetworkInfo.HasServer`, `NetworkInfo.IsHost`, or `NetworkInfo.IsConnected`. `[game: LabFusion.dll › LabFusion.Network.NetworkInfo]`
- Use BoneLib `Notifier` or Fusion's `LabFusion.UI.Popups.Notifier` for messages. Fusion's notifier has `CurrentNotification`, `GetNotificationsByTag`, `GetAllNotifications`, `Cancel`, `CancelAll`, and `Notification` fields `Title`, `Message`, `Tag`, `ShowPopup`, `PopupLength`, `Type`, `SaveToMenu`, `OnAccepted`, `OnDeclined`. It also drives `TutorialRig.headTitles`. `[game: LabFusion.dll › LabFusion.UI.Popups.Notifier; Notification]`
- Do not send the same message through both notifiers; they compete for the same head-title display and queue independently.
- Fusion's menu and BoneMenu both resize/inject into `PreferencesPanelView.pages`; if you write a custom injection, append once and store the index, and test with Fusion installed. `[INFERENCE]`

## 8. Failure table

| Symptom | Likely cause | Fix |
|---|---|---|
| BoneMenu page absent | Created before BoneLib init; BoneLib not in `Mods`; page created in `OnUpdate` before level | Create in `OnInitializeMelon`; ensure BoneLib loads first; use `Page.Root`. |
| Page exists but is a blank index page | `maxElements` too small; first N elements on parent, rest on index child | Increase `maxElements` or navigate with footer next arrow; `Menu.NextPage` misuse can throw. |
| Changing page title/logo/background does nothing | Header/background only draw in `OnPageOpened` | `Menu.OpenPage(other)` then back; or configure before first open. |
| Changing `ElementSpacing` does nothing | `SetLayout` only runs on page open | Reopen the page. |
| Dialog icon missing | `GUIDialog.Draw` never draws `Dialog.Icon` | Do not use dialog icons; put the image in the message/page. |
| Dialog confirm never runs | Passed actions to the wrong overload or confirm null | Use `DialogData.Confirm` or the 5-arg overload’s `confirmAction`. |
| `Notifier` throws NullReferenceException | `Notification.Message` left null, or `Title` null with `ShowTitleOnPopup = true` | Initialize `Message`; initialize `Title` when showing it. |
| Notification never appears | Called during loading, before player, or `TutorialRig` missing | Wait for `Hooking.OnLevelLoaded`; check `Player.RigManager != null`; avoid spamming. |
| Notification text shows literal tags | `NotificationText` created with `richText: false` (default) | Pass `richText: true`; note `Color` is ignored by BoneLib. |
| Menu label update causes stutter | Setting `ElementName`/`Value` on the open page every frame redraws all elements | Move dynamic text to a HUD; update only on change and never per frame. |
| Custom canvas invisible | No camera/render layer, scale too small, `RectTransform` size zero, or canvas disabled | Check `localScale`, `sizeDelta`, layer/culling mask, and `Canvas.enabled`. |
| Custom canvas visible but not clickable | No `GraphicRaycaster`, no EventSystem/input module, wrong layer, or pointer ray misses | Add the raycaster and a deliberate pointer path; test manual raycast before adding an input module. |
| Text missing squares/tofu | TMP font asset lacks glyphs, or `TMP_Settings.defaultFontAsset` not assigned at runtime | Assign a font with the needed glyphs; prewarm the atlas. |
| HUD jitters or moves with head | Canvas parented to `Player.Head` | Soft-follow in `OnUpdate`; do not parent to the HMD. |
| HUD renders through walls / behind gun | World-space depth testing and sorting order | Use a dedicated layer/camera or a closer panel; `sortingOrder` alone does not bypass depth. |
| Quest UI is pink/invisible | Shader variants stripped, URP material missing, or ASTC/import issue | Use URP-compatible UI shaders, include variants, test the Android build. |

## Gotchas

- Do not assign `Element.OnElementChanged`; it is a public field used by the GUI for refresh.
- `Menu.DestroyPage` on a page whose `Parent` is null (root) throws.
- `UI_HUD.ProgressBar`/`ResetLevel` are private and reset-level-specific; do not reflectively invoke them.
- The game's UI may be inactive outside a level; check `Player.UIRig`, `TutorialRig.Instance`, and `Player.Head` before building or sending.

## Verification notes

- Decompiled `Mods\BoneLib.dll` with `ilspycmd -t` for `BoneLib.BoneMenu.{Menu,Page,Element,FunctionElement,IntElement,FloatElement,BoolElement,EnumElement,StringElement,PageLinkElement,Dialog,DialogData,ElementProperties,MenuBootstrap}`, `BoneLib.BoneMenu.UI.{GUIMenu,GUIElementDrawer,GUIPool,GUIDialog,GUIStringElement,Keyboard}`, `BoneLib.Notifications.{Notification,NotificationText,NotificationType,Notifier}`, `BoneLib.Player`, `BoneLib.Hooking`, `BoneLib.CommonBarcodes`, `BoneLib.ModPref<T>`. Confirmed signatures, defaults, pool sizes, redraw behavior, callback paths, and null/queue handling cited above.
- Decompiled `Assembly-CSharp.dll` types `Il2CppSLZ.Bonelab.{PanelView,PreferencesPanelView,PopUpMenuView,UIRig,UI_HUD,HeadTitles,TutorialRig,VRStandaloneInputModule}`; `Il2CppSLZ.Marrow.Input.XRUICursor` and `Il2CppSLZ.Marrow.BaseController`; `Unity.XR.Interaction.Toolkit.dll` types `XRUIInputModule`, `TrackedDeviceGraphicRaycaster`, `IUIInteractor`, `TrackedDeviceModel`; `UnityEngine.UIElementsModule.dll` `PanelSettings`. Confirmed field/method names and the absence of a world-space PanelSettings mode.
- Decompiled `Mods\LabFusion.dll` `LabFusion.Menu.{MenuCreator,MenuPageHelper}`, `LabFusion.UI.Popups.{Notifier,Notification,NotificationText,NotificationType}`, `LabFusion.Network.NetworkInfo`; confirmed Fusion injects its own Preferences page and has no BoneMenu bridge.
- Compile check: `_research/ui/verify/UiVerify.csproj` (net6.0, references installed MelonLoader, Il2Cpp, BoneLib, LabFusion, UnityEngine.UI, Unity.TextMeshPro) built `src/UiRecipes.cs` containing the minimal page, settings page, spawn menu, BoneLib notification, `BaseController` input probe, Fusion notification, and the full HUD code. Result: `Build succeeded. 0 Warning(s) 0 Error(s)`.
- No game process was launched; runtime behavior claims are from decompiled method bodies plus the official BoneLib wiki. Quest frame-cost statements are guidance, not measured in this document.
- BoneLib wiki and Unity 2021.3 UI Toolkit render docs cross-checked: `[web: https://github.com/yowchap/BoneLib/wiki/BoneMenu]` `[web: https://docs.unity.cn/2021.3/Documentation/Manual/UIE-render-runtime-ui.html]`.

## Open questions

- Whether `XRUIInputModule` plus `XRUICursor` can be registered against BONELAB's live EventSystem without stealing native menu input was not tested; the native menu uses `PanelView.UpdateCursor` instead. Treat the XRI path as `[UNVERIFIED]` until tested on PCVR and Quest.
- The installed BoneLib reports 3.1.4 but contains 3.2.1-era APIs; 3.2.2 was not available locally for decompilation. The 3.2.2 release note only mentions Quest pagination and `Audio.PlayAtPoint`, so the page/element API is assumed unchanged. `[UNVERIFIED]`
