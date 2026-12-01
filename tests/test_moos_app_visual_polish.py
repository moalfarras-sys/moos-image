#!/usr/bin/env python3
"""Release gate for first-party QML motion, palette and custom-control UX."""

from __future__ import annotations

import pathlib
import re
import unittest
import configparser


ROOT = pathlib.Path(__file__).resolve().parents[1]
QML = ROOT / "system_files/usr/share/moos/apps/moai/main.qml"
# Mo AI's settings — the brain, the key, the phone channels, the permissions — are the Mo AI
# page of System Settings; its secret fields and switches are held here where the sheet was.
MOAI_SETTINGS = ROOT / "moos-settings-kcm/modules/ai/ui"
APPS = ROOT / "system_files/usr/share/moos/apps"
UI = ROOT / "system_files/usr/lib64/qt6/qml/org/moos/ui"
COLOR_SCHEMES = ROOT / "system_files/usr/share/color-schemes"


def qml_code(source: str) -> str:
    """Strip comments for structural counts; no contract below depends on strings."""
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", source, flags=re.S)


STORE = APPS / "store"


def store_qml_files() -> dict[str, str]:
    """Mo Store's QML/JS by file: main.qml first, then the views it was split into, by name.

    Each component file reads as the inline component it replaced (its root `Rectangle {` reads
    `component AppCard: Rectangle {`), so the contracts below, written while the Store was one
    file, keep their meaning when a view moves to a file of its own.
    """
    files = sorted((p for p in STORE.rglob("*") if p.is_file() and p.suffix in (".qml", ".js")),
                   key=lambda p: (p != STORE / "main.qml", p.relative_to(STORE).as_posix()))
    out = {}
    for path in files:
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".qml" and path != STORE / "main.qml":
            text = re.sub(r"(?m)^(?=[A-Z][\w.]*\s*\{[ \t]*$)", f"component {path.stem}: ",
                          text, count=1)
        out[path.relative_to(STORE).as_posix()] = text
    return out


def app_source(app: str) -> str:
    """An app's QML as these contracts read it: Mo Store's whole folder, any other main.qml."""
    if app == "store":
        return "\n".join(store_qml_files().values())
    return (APPS / app / "main.qml").read_text(encoding="utf-8")


def app_code(app: str) -> str:
    """app_source() without comments, stripped file by file so no `/*` spans two files."""
    if app == "store":
        return "\n".join(qml_code(text) for text in store_qml_files().values())
    return qml_code(app_source(app))


def app_section(app: str, start: str, end: str | None = None) -> str:
    """From `start` to `end` inside the one file that holds `start`, or to that file's end.

    A slice that used to stop at the next view's comment in main.qml stops where the view's own
    file does once the view has one.
    """
    texts = list(store_qml_files().values()) if app == "store" else [app_source(app)]
    for text in texts:
        if start in text:
            at = text.index(start)
            stop = text.find(end, at) if end else -1
            return text[at:stop if stop >= 0 else len(text)]
    raise AssertionError(f"{app}: {start!r} is in none of its QML files")


class MoAIVisualPolishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = QML.read_text(encoding="utf-8")
        cls.code = qml_code(cls.source)

    def test_every_hand_drawn_action_has_one_keyboard_and_at_seam(self) -> None:
        component = re.search(
            r"component\s+ActionArea\s*:\s*MouseArea\s*\{(.*?)\n\s*\}",
            self.code,
            re.S,
        )
        self.assertIsNotNone(component)
        contract = component.group(1)
        for token in (
            "activeFocusOnTab:",
            "Accessible.role:",
            "Accessible.name:",
            "Accessible.checked:",
            "Keys.onReturnPressed:",
            "Keys.onEnterPressed:",
            "Keys.onSpacePressed:",
            "signal triggered()",
        ):
            self.assertIn(token, contract)

        self.assertGreaterEqual(
            len(re.findall(r"\bActionArea\s*\{", self.code)),
            12,
            "rail, cards, picker choices and settings choices must remain "
            "keyboard/screen-reader reachable",
        )
        # Three are intentional: ActionArea's base, the brain picker's modal
        # backdrop and its click-swallowing card interior. (The settings sheet
        # and its two left with it: they are a System Settings page now.)
        # MoButton is an AbstractButton and must never add its own pointer-only
        # MouseArea.
        self.assertEqual(
            len(re.findall(r"\bMouseArea\s*\{", self.code)),
            3,
            "a raw MouseArea was added instead of the accessible ActionArea",
        )

        button = re.search(
            r"component\s+MoButton\s*:\s*MoUI\.Button\s*\{(.*?)"
            r"component\s+ActionArea",
            self.code,
            re.S,
        )
        self.assertIsNotNone(button)
        for token in (
            "destructive: btn.danger",
            "enabled: btn.enabled_",
            "motionEnabled: root.motionEnabled",
            "surfaceColor: root.surface2",
            "accentColor: root.novaBlue",
        ):
            self.assertIn(token, button.group(1))

    def test_workspace_sidebar_expands_without_breaking_compact_layout(self) -> None:
        self.assertIn("readonly property bool workspaceSidebarExpanded: width >= 1120",
                      self.source)
        self.assertIn("? root.fs(188) : root.fs(76)", self.source)
        self.assertIn("root.typePx(root.workspaceSidebarExpanded ? 12 : 9)",
                      self.source)
        self.assertIn("visible: root.workspaceSidebarExpanded", self.source)
        self.assertIn("design.motionGeometry", self.source)
        self.assertNotIn("design.motionStructure", self.source)

    def test_visual_review_can_override_direction_without_changing_the_session(self) -> None:
        self.assertIn('argv.indexOf("--layout-direction")', self.source)
        self.assertIn('value === "rtl" || value === "ltr"', self.source)
        self.assertIn("LayoutMirroring.enabled: root.moaiRtl", self.source)
        # The point of this count was never the expression — it was that the
        # SESSION direction enters the app in exactly one place, so an override
        # has a single thing to beat. That single place is now the shared
        # org.moos.ui Locale singleton rather than a per-app read of
        # Qt.application.layoutDirection, which followed an installed translator
        # instead of the locale and answered LeftToRight on Arabic sessions.
        # Same guarantee, one authority for the whole OS instead of one per app.
        self.assertEqual(self.source.count("Qt.application.layoutDirection"), 0)
        self.assertEqual(self.source.count("MoUI.Locale.rtl"), 1)

    def test_settings_secrets_and_switches_have_screen_reader_labels(self) -> None:
        # The sheet's secret fields and switches moved to the Mo AI page of System
        # Settings; the promise that a screen reader names each one moved with them.
        page = (MOAI_SETTINGS / "main.qml").read_text(encoding="utf-8")
        for object_id in ("keyField", "tokenField"):
            start = page.index(f"id: {object_id}")
            field = page[start:start + 700]
            self.assertIn("FormCard.FormPasswordFieldDelegate", page[start - 80:start])
            self.assertIn("label: root.t(", field)
            self.assertIn("Accessible.name: label", field)
        for name in ("MoaiSwitchRow", "MoaiChoiceRow"):
            row = (MOAI_SETTINGS / f"{name}.qml").read_text(encoding="utf-8")
            for token in ("Accessible.name: text", "Accessible.description: description",
                          "Accessible.checkable: true", "Accessible.onPressAction:"):
                self.assertIn(token, row, f"{name} lost {token}")
        self.assertIn('text: root.t("تحكّم البوت بجهازك", "Bot device control")', page)
        for gone in ("id: keyField", "id: tokenField", "id: tgSwitch", "id: webSwitch",
                     "botDeviceControlLabel"):
            self.assertNotIn(gone, self.source, "the Mo AI window grew a second settings form")

    def test_modal_sheets_are_named_keyboard_dismissible_dialogs(self) -> None:
        self.assertNotIn("id: settingsDialog", self.source,
                         "Mo AI's settings are a System Settings page, not a sheet in the window")
        for object_id in ("brainPickerDialog",):
            marker = f"id: {object_id}"
            start = self.code.index(marker)
            window = self.code[start:start + 900]
            with self.subTest(dialog=object_id):
                self.assertIn("focus: visible", window)
                self.assertIn("Accessible.role: Accessible.Dialog", window)
                self.assertIn("Accessible.name:", window)
                self.assertIn("Keys.onEscapePressed:", window)
                self.assertIn("forceActiveFocus()", window)

        self.assertGreaterEqual(
            self.source.count('label: root.local("إغلاق", "Close")'),
            1,
            "the modal sheet needs a visible close action; backdrop clicks and "
            "Escape are supplementary, not the only exit",
        )

    def test_ambient_light_is_shared_palette_geometry_not_fixed_rasters(self) -> None:
        self.assertNotIn("glow-cyan.png", self.source)
        self.assertNotIn("glow-violet.png", self.source)
        ambient = self.source[
            self.source.index("id: ambient"):
            self.source.index("// ── Health")
        ]
        self.assertNotIn("TidalHorizon", ambient)
        # The retired arc's palette bindings left with it; the ambient field is
        # now the still three-stop surface gradient and nothing else animates.
        self.assertIn("gradient: Gradient", ambient)
        self.assertIn("GradientStop { position: 0.55; color: root.surface0 }", ambient)
        self.assertNotIn("Animation.Infinite", ambient)
    def test_fixed_animation_durations_all_obey_reduced_motion(self) -> None:
        literal = re.findall(r"duration\s*:\s*\d+", self.code)
        self.assertFalse(
            literal,
            "fixed-duration animation bypasses the system animation setting: "
            + ", ".join(literal[:5]),
        )
        durations = re.findall(r"duration\s*:[^\n;}]+", self.code)
        self.assertGreaterEqual(len(durations), 20, "interactive motion system disappeared")
        for duration in durations:
            with self.subTest(duration=duration):
                self.assertIn(
                    "root.motionEnabled",
                    duration,
                    f"{duration} does not collapse when animations are disabled",
                )
        self.assertNotRegex(
            self.code,
            r"motionEnabled\s*\?\s*[^:\n;]+\s*:\s*0\s*\+",
            "the stagger was attached to the reduced-motion branch; `off` "
            "must evaluate to exactly zero",
        )

    def test_visible_copy_uses_one_session_language(self) -> None:
        visible_bilingual = re.findall(
            r"(?:text|label|placeholderText|goodText|badText)\s*:\s*"
            r'"[^"\n]*\|[^"\n]*"',
            self.code,
        )
        self.assertFalse(
            visible_bilingual,
            "visible text still stacks Arabic and English: "
            + ", ".join(visible_bilingual[:4]),
        )
        self.assertIn("function local(ar, en)", self.source)
        self.assertNotRegex(
            self.code,
            r"\.ar\s*\+\s*['\"][^'\"]*(?:\||·)[^'\"]*['\"]\s*\+\s*[^;\n]*\.en",
            "a model row still concatenates both languages",
        )


class FirstPartyAppMotionTests(unittest.TestCase):
    def test_every_fixed_app_transition_obeys_the_motion_setting(self) -> None:
        """Finite hover/sheet transitions must stop too, not only endless loops."""
        for app in ("welcome", "installer", "store"):
            code = app_code(app)
            durations = re.findall(r"duration\s*:[^\n;}]+", code)
            with self.subTest(app=app):
                self.assertGreater(
                    len(durations),
                    10,
                    f"{app} unexpectedly lost its designed transition system",
                )
                self.assertFalse(
                    re.findall(r"duration\s*:\s*\d+", code),
                    f"{app} has a fixed-duration transition that ignores "
                    "the user's reduced-motion setting",
                )
                for duration in durations:
                    self.assertIn(
                        "win.motionEnabled",
                        duration,
                        f"{app}: {duration} bypasses reduced motion",
                    )
                self.assertNotRegex(
                    code,
                    r"motionEnabled\s*\?\s*[^:\n;]+\s*:\s*0\s*\+",
                    f"{app}: reduced-motion false branch contains arithmetic",
                )

        welcome = (APPS / "welcome/main.qml").read_text(encoding="utf-8")
        installer = (APPS / "installer/main.qml").read_text(encoding="utf-8")
        self.assertGreaterEqual(
            len(re.findall(
                r"win\.motionEnabled\s*\?\s*2600\s*\+\s*ring\.index\s*\*\s*500\s*:\s*0",
                welcome,
            )),
            2,
        )
        # Setup now animates a reported phase change instead of looping two
        # decorative rings. The resting page must do no animation work.
        self.assertNotIn("Animation.Infinite", app_code("installer"))
        self.assertIn("win.instPhase === modelData", installer)
        self.assertRegex(installer, r"if \(pageEntrance && motionEnabled\) pageEntrance.restart\(\)")
        self.assertIn("pageEntrance.stop()", installer)
        self.assertIn("pageReveal = 1", installer)


class FirstPartyKeyboardViewportTests(unittest.TestCase):
    def test_shared_helper_keeps_focus_visible_and_page_scroll_bounded(self) -> None:
        helper = (UI / "KeyboardViewport.js").read_text(encoding="utf-8")
        for token in (
            "function revealFocus(item, requestedPadding)",
            "item.mapToItem(flick.contentItem, 0, 0)",
            "flick.contentHeight > flick.height",
            "flick.contentWidth > flick.width",
            "Math.max(yMin",
            "Math.min(yMax",
            "function pageScrollKeys(flick, event)",
            "Qt.Key_PageDown",
            "Qt.Key_PageUp",
            "event.accepted = false",
            "flick.height * 0.9",
            "event.accepted = true",
        ):
            self.assertIn(token, helper)

    def test_store_welcome_and_installer_share_one_focus_reveal_contract(self) -> None:
        # Mo Store 2: every page that scrolls — Discover, the Apps/Games grid, an app's page,
        # My apps, Updates, Settings and Search (Categories and Sources became Apps and Settings).
        expected_panes = {
            "store": (
                "discoverFlick", "appGrid", "detailFlick", "libraryList", "updatesFlick",
                "settingsFlick", "searchList",
            ),
            "welcome": ("appsFlick", "installFlick"),
            # The installer's pages scroll through one FitPage component (Dec 1: a centred
            # column slid under the header and buttons); the disk page is one of them.
            "installer": ("fitPage", "accountFlick", "zoneList"),
        }
        installer = app_source("installer")
        self.assertRegex(installer, r"FitPage \{\s*\n\s*id: diskPage\b",
                         "the disk page must scroll through the shared FitPage pane")
        for app, panes in expected_panes.items():
            source = app_source(app)
            with self.subTest(app=app):
                self.assertIn(
                    "import org.moos.ui as MoUI",
                    source,
                )
                self.assertIn(
                    "onActiveFocusItemChanged: MoUI.KeyboardViewport.revealFocus(win.activeFocusItem)",
                    source,
                )
                # The algorithm belongs to the shared design-system helper; no application
                # keeps a private copy or compatibility wrapper.
                self.assertNotIn("mapToItem(flick.contentItem", source)
                self.assertNotIn("function pageScrollKeys(", source)
                for pane in panes:
                    self.assertIn(f"id: {pane}", source)
                    self.assertIn(
                        f"Keys.onPressed: (event) => MoUI.KeyboardViewport.pageScrollKeys({pane}, event)",
                        source,
                    )

    def test_store_details_render_full_description_as_plain_scrolling_text(self) -> None:
        details = app_section("store", "id: detailFlick", "GridLayout {")
        description = details[
            details.index("text: win.localDescription(win.selectedApp)"):
        ]
        self.assertIn("contentHeight: detailBody.implicitHeight", details)
        self.assertIn("text: win.localDescription(win.selectedApp)", details)
        self.assertGreaterEqual(details.count("textFormat: Text.PlainText"), 2)
        self.assertIn("lineHeight: 1.35", description)
        self.assertNotIn("maximumLineCount", description)
        self.assertNotIn("elide: Text.Elide", description)

    def test_virtual_store_grid_is_one_arrow_navigated_tab_stop(self) -> None:
        source = app_source("store")
        card = app_section("store", "component AppCard:", "// Layered background")
        grid = app_section("store", "id: appGrid", "// Category overview")
        for token in (
            "property bool compositeFocus: false",
            "property bool compositeCurrent: false",
            "activeFocusOnTab: !card.compositeFocus",
            "visible: card.activeFocus || card.compositeCurrent",
        ):
            self.assertIn(token, card)
        for token in (
            "activeFocusOnTab: visible && count > 0",
            "keyNavigationEnabled: true",
            "Accessible.role: Accessible.List",
            "Accessible.focusable: true",
            "Accessible.focused: activeFocus",
            "Accessible.onPressAction:",
            "positionViewAtIndex(currentIndex, GridView.Contain)",
            "onCountChanged:",
            "Keys.onReturnPressed:",
            "Keys.onSpacePressed:",
            "bulkAdd.forceActiveFocus(Qt.TabFocusReason)",
            "categoryRepeater.itemAt(categoryRepeater.count - 1)",
            "compositeFocus: true",
            "gridCell.index === appGrid.currentIndex",
        ):
            self.assertIn(token, grid)
        self.assertNotIn("KeyNavigation.tab:", grid)
        self.assertIn(
            "Keys.onBacktabPressed: appGrid.forceActiveFocus(Qt.BacktabFocusReason)",
            source,
        )


class SharedQmlDesignSystemTests(unittest.TestCase):
    def test_tokens_are_the_reviewed_app_contract_and_are_adopted(self) -> None:
        tokens = (UI / "Tokens.qml").read_text(encoding="utf-8")
        expected = {
            "space1": 4, "space2": 8, "space3": 12,
            "space4": 16, "space5": 24, "space6": 32,
            "radiusSmall": 8, "radiusControl": 12,
            "radiusCard": 16, "radiusPanel": 24,
            "typeCaption": 11, "typeSecondary": 13, "typeBody": 14,
            "typeLabel": 15, "typeTitle": 20, "typeHeadline": 24,
            "typeDisplay": 32,
            "panelHeight": 54, "dialogWidth": 792,
            "dialogHeight": 576, "iconSmall": 16,
            "iconControl": 20, "iconLarge": 24,
            "shadowBlur": 15,
        }
        for role, value in expected.items():
            with self.subTest(role=role):
                self.assertRegex(
                    tokens,
                    rf"readonly property int {role}:\s*{value}\b",
                )

        # Motion is the one contract with two halves since W7: the DESIGNED duration is
        # still the reviewed number, and the role every surface reads is that duration at
        # the owner's animation speed, so a machine on a slower tier is slower everywhere
        # instead of only in the four surfaces that called scaled() by name.
        for role, value in {"motionFast": 120, "motionPress": 160,
                            "motionGeometry": 220, "motionPage": 320}.items():
            with self.subTest(role=role):
                self.assertRegex(
                    tokens,
                    rf"readonly property int {role}Reference:\s*{value}\b",
                )
                self.assertRegex(
                    tokens,
                    rf"readonly property int {role}:\s*scaled\(liveLongDuration, {role}Reference\)",
                )

        for app in ("welcome", "installer", "store", "moai"):
            source = app_source(app)
            with self.subTest(app=app):
                self.assertIn("import org.moos.ui as MoUI", source)
                self.assertIn("readonly property var design: MoUI.Tokens", source)
                self.assertIn("function typePx(px)", source)
                self.assertIn("component FocusRing: MoUI.FocusRing", source)
                self.assertGreaterEqual(source.count("design.space"), 4)
                self.assertGreaterEqual(source.count("design.radius"), 3)

    def test_all_functional_type_uses_the_role_ramp(self) -> None:
        for app in ("welcome", "installer", "store", "moai"):
            code = app_code(app)
            declarations = re.findall(r"font\.pixelSize\s*:[^\n]+", code)
            with self.subTest(app=app):
                self.assertGreater(len(declarations), 40)
                self.assertNotRegex(code, r"font\.pixelSize\s*:\s*(?:win|root)\.fs\(")
                for declaration in declarations:
                    self.assertIn(
                        "typePx(",
                        declaration,
                        f"{app} bypasses the shared type ramp: {declaration}",
                    )

    def test_shared_button_is_semantic_and_destructive_pairing_is_safe(self) -> None:
        button = (UI / "Button.qml").read_text(encoding="utf-8")
        for token in (
            "QQC2.AbstractButton",
            "activeFocusOnTab: enabled && visible",
            "Accessible.role: Accessible.Button",
            "Accessible.name: label",
            "FocusRing {",
            "restingColor: primary ? accentColor : surfaceColor",
            "foregroundColor: !enabled ? mutedTextColor",
            ": primary ? accentForegroundColor",
            ": destructive ? dangerColor",
            "border.width: control.primary ? 0 : Tokens.borderHairline",
            "implicitHeight: Math.max(compact ? Tokens.targetCompact : Tokens.targetControl,",
            "contentRow.implicitHeight + topPadding + bottomPadding",
        ):
            self.assertIn(token, button)
        self.assertNotIn("primary || destructive", button)
        self.assertNotIn("MouseArea", button)
        self.assertIn("Tokens.surfaceHoverOpacity", button)
        self.assertIn("Tokens.surfacePressedOpacity", button)
        self.assertIn("Tokens.disabledOpacity", button)

        tokens_qml = (UI / "Tokens.qml").read_text(encoding="utf-8")
        self.assertIn("readonly property int targetCompact: 40", tokens_qml)
        self.assertIn("readonly property int targetControl: 44", tokens_qml)

    def test_shared_surface_primitives_use_the_core(self) -> None:
        for component in ("Surface", "GlassSurface", "Card", "IconButton", "Separator"):
            source = (UI / f"{component}.qml").read_text(encoding="utf-8")
            with self.subTest(component=component):
                self.assertIn("Tokens.", source)
        self.assertIn("Tokens.radiusCard", (UI / "Surface.qml").read_text(encoding="utf-8"))

        # The icon themes bake per-palette inks (FollowsColorScheme=false);
        # Buttons get their exact disabled/destructive/primary foregrounds
        # only because SymbolIcon renders the symbol as a mask. Without this
        # the app-side half of that contract can silently revert.
        symbol_icon = (UI / "SymbolIcon.qml").read_text(encoding="utf-8")
        self.assertIn("isMask: true", symbol_icon)
        self.assertIn("color: foreground", symbol_icon)

        for app, component in (
            ("welcome", "DeviceSettingsButton: MoUI.Button"),
            ("store", "ActionButton: MoUI.Button"),
            ("moai", "MoButton: MoUI.Button"),
        ):
            with self.subTest(app=app):
                source = app_source(app)
                self.assertIn(component, source)
                self.assertIn("surfaceColor:", app_section(app, component))
                if app in ("store", "moai"):
                    self.assertIn("dangerColor:", app_section(app, component))

    def test_negative_ink_contrast_on_every_app_surface(self) -> None:
        """Outlined destructive controls retain WCAG AA in every MoOS palette."""
        def rgb(value: str) -> tuple[int, int, int]:
            return tuple(int(part) for part in value.split(","))  # type: ignore[return-value]

        def channel(value: int) -> float:
            normalized = value / 255.0
            return (
                normalized / 12.92
                if normalized <= 0.04045
                else ((normalized + 0.055) / 1.055) ** 2.4
            )

        def luminance(color: tuple[int, int, int]) -> float:
            return (
                0.2126 * channel(color[0])
                + 0.7152 * channel(color[1])
                + 0.0722 * channel(color[2])
            )

        def contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
            high, low = sorted((luminance(a), luminance(b)), reverse=True)
            return (high + 0.05) / (low + 0.05)

        schemes = sorted(COLOR_SCHEMES.glob("MoOSUI2*.colors"))
        self.assertGreaterEqual(len(schemes), 16)
        for path in schemes:
            config = configparser.ConfigParser(interpolation=None, strict=False)
            config.optionxform = str
            config.read(path, encoding="utf-8")
            for section in ("Colors:View", "Colors:Window"):
                negative = rgb(config[section]["ForegroundNegative"])
                for background_role in ("BackgroundNormal", "BackgroundAlternate"):
                    background = rgb(config[section][background_role])
                    ratio = contrast(negative, background)
                    with self.subTest(
                        scheme=path.name,
                        section=section,
                        background=background_role,
                    ):
                        self.assertGreaterEqual(
                            ratio,
                            4.5,
                            f"{path.name} {section} negative ink is only "
                            f"{ratio:.2f}:1 on {background_role}",
                        )


if __name__ == "__main__":
    unittest.main()
