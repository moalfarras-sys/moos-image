#!/usr/bin/env python3
"""Exercise the actual Island/clock views without touching the workstation bus."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ROOT / "system_files/usr/share/plasma/plasmoids"
LANE = PACKAGES / "org.moos.island/contents/ui/IslandNotices.qml"
POWER = PACKAGES / "org.moos.nova.clock/contents/ui/PanelBattery.qml"


def probe():
    from PySide6.QtCore import QPoint, QUrl, Qt, QObject
    from PySide6.QtWidgets import QApplication
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtQml import QQmlComponent, QQmlEngine, QQmlExpression
    from PySide6.QtTest import QTest

    app = QApplication([])
    engine = QQmlEngine()
    components = []
    errors = []
    engine.warnings.connect(lambda warnings: errors.extend(w.toString() for w in warnings))

    def make(text):
        c = QQmlComponent(engine)
        components.append(c)
        c.setData(text.encode(), QUrl.fromLocalFile(str(LANE)))
        assert c.isReady(), c.errorString()
        obj = c.create()
        assert obj
        return obj

    def js(obj, code):
        expression = QQmlExpression(engine.contextForObject(obj), obj, code)
        result = expression.evaluate()[0]
        assert not expression.hasError(), expression.error().toString()
        return result

    # Substitute only the external publishers. Use real bindings, delegate lifetime,
    # touch-sized geometry, mouse routing, enum types, and reduced-motion handling.
    source = LANE.read_text().replace('import plasma.applet.org.kde.plasma.notifications as Native', '')
    source = source.replace('readonly property var owner: Native.Globals', '''
    property QtObject owner: QtObject {
        property var visualParent: lane
        property bool inhibited: false
        property var notificationSettings: null
        property string represented: ""
        function isRepresentedByCenter(id) { return id === represented; }
        property QtObject popupInstantiator: QtObject {
            signal objectAdded(int index, var object)
            signal objectRemoved(int index, var object)
        }
    }
    property var samples: []
    function add(props) {
        const sample = delegate.createObject(lane, props);
        samples = samples.concat([sample]);
        owner.popupInstantiator.objectAdded(0, sample);
    }
    function removeLast() {
        const obj = samples.pop();
        owner.popupInstantiator.objectRemoved(0, obj);
        obj.destroy();
    }
    property Component delegate: Component {
        QtObject {
            id: row
            property bool moosNativeVisible: true
            property string notificationId: "test"
            property bool moosCenterHistoryVisible: lane.owner.isRepresentedByCenter(row.notificationId)
            property int type: Manager.Notifications.NotificationType
            property int urgency: Manager.Notifications.NormalUrgency
            property int effectiveTimeout: 5000
            property bool resident: false
            property bool hasReplyAction: false
            property string configureActionLabel: ""
            property bool isTransient: false
            property string desktopEntry: "sample"
            property string notifyRcName: "sample-service"
            property var actionLabels: []
            property var urls: []
            property string applicationIconName: ""
            property string applicationName: "MoOS"
            property string summary: "تجربة الجزيرة"
            property bool showPopupTimeout: true
            property var modelInterface: ({remainingTime: 2500})
        }
    }''').replace('readonly property bool motion: Kirigami.Units.longDuration > 1',
                   'property bool motion: true')
    lane = make(source)
    window = QQuickWindow()
    window.resize(171, 36)
    lane.setParentItem(window.contentItem())
    lane.setWidth(171)
    lane.setHeight(36)
    lane.setProperty('allowed', True)
    window.show()
    QTest.qWait(50)
    assert lane.property('samePanel')
    for case in ('type: 2', 'urgency: Manager.Notifications.CriticalUrgency', 'resident: true',
                 'hasReplyAction: true', 'configureActionLabel: "Options"', 'actionLabels: ["Reply"]', 'urls: ["file:///tmp/x"]',
                 'effectiveTimeout: 0', 'summary: "  "', 'moosNativeVisible: false'):
        js(lane, 'add({' + case + '})')
        assert not lane.property('showing'), case
        assert not js(lane, 'samples[0].moosCenterHistoryVisible')
        js(lane, 'removeLast()')
    for key in ('owner.inhibited', 'occupied', 'expanded', '!allowed', '!visible'):
        prop = key.lstrip('!')
        js(lane, prop + (' = false' if key.startswith('!') else ' = true'))
        js(lane, 'add({})')
        assert not lane.property('showing'), prop
        js(lane, prop + ' = !' + prop)
        assert not lane.property('showing'), 'no late takeover'
        js(lane, 'removeLast()')
    for rtl, width in ((True, 83), (False, 99), (True, 171), (False, 171)):
        lane.setWidth(width)
        lane.setProperty('rtl', rtl)
        lane.setProperty('motion', True)
        js(lane, 'add({applicationIconName: "https://invalid.test/image"})')
        assert lane.property('showing') and not lane.property('useAppIcon')
        assert js(lane, 'samples[0].moosCenterHistoryVisible')
        assert lane.property('remaining') == 0.5
        lane.setProperty('expanded', True)
        assert not lane.property('showing') and js(lane, 'samples[0].moosCenterHistoryVisible')
        lane.setProperty('expanded', False)
        js(lane, 'add({summary:"<b>Test</b>", notificationId:"second"})')
        assert js(lane, 'presented.length') == 2 and lane.property('title') == '<b>Test</b>'
        js(lane, 'removeLast()')
        assert lane.property('title') == 'تجربة الجزيرة'
        lane.setProperty('motion', False)
        QTest.qWait(35)
        assert lane.property('remaining') == 0
        label = lane.findChild(QObject, 'islandNoticeCaption')
        assert label.property('contentHeight') <= label.height()
        assert label.width() > 0 and label.x() + label.width() <= width
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(width // 2, 18))
        assert not lane.property('showing') and not js(lane, 'samples[0].moosCenterHistoryVisible')
        js(lane, 'owner.represented = "test"')
        assert js(lane, 'samples[0].moosCenterHistoryVisible'), 'native binding lost on reveal'
        js(lane, 'owner.represented = ""; removeLast()')
    js(lane, 'add({}); owner.represented = "test"')
    assert not lane.property('showing') and js(lane, 'samples[0].moosCenterHistoryVisible')
    js(lane, 'owner.represented = ""; removeLast(); add({}); samples[0].hasReplyAction = true')
    assert not lane.property('showing') and not js(lane, 'samples[0].moosCenterHistoryVisible')
    js(lane, 'removeLast()')
    js(lane, 'owner.notificationSettings = ({historyBlacklistedApplications: ["hidden"], '
             'historyBlacklistedServices: ["private"], lowPriorityHistory: false})')
    for props in ('isTransient:true', 'desktopEntry:"hidden"', 'notifyRcName:"private"',
                  'urgency:Manager.Notifications.LowUrgency'):
        js(lane, 'add({' + props + '})')
        assert not lane.property('canRead')
        js(lane, 'removeLast()')
    js(lane, 'historyRequested.connect(function(){lane.historyOpen = true; lane.expanded = true}); add({})')
    assert lane.property('canRead')
    js(lane, 'reveal()')
    assert lane.property('historyOpen') and not lane.property('showing')
    assert js(lane, 'samples[0].moosCenterHistoryVisible')
    js(lane, 'add({}); add({isTransient:true})')
    assert js(lane, 'samples[1].moosCenterHistoryVisible && !samples[2].moosCenterHistoryVisible')
    js(lane, 'historyOpen = false; expanded = false')
    assert not lane.property('showing'), 'do not replay a recently viewed notification'
    js(lane, 'removeLast(); removeLast(); removeLast()')
    QTest.qWait(30)
    assert js(lane, 'cards.length') == 0

    # Intercept only the desktop handoff. Never invoke the live Settings URI.
    power = POWER.read_text()
    assert power.count('Qt.openUrlExternally("moos://settings/energy")') == 1
    power = power.replace('Qt.openUrlExternally("moos://settings/energy")', 'gauge.opens++')
    gauge = make(power.replace('id: gauge', 'id: gauge; property int opens: 0').replace('Power.BatteryControlModel { id: battery }', '''
    property QtObject source: QtObject {
        id: battery
        property int percent: 0
        property int state: Power.BatteryControlModel.Discharging
        property bool hasCumulative: true
        property bool hasInternalBatteries: true
    }'''))
    # Load the real compact-to-clock binding in a small native item. The
    # PlasmoidItem base exposes compactRepresentationItem as a generic Item.
    clock = POWER.with_name("main.qml").read_text()
    start = clock.index("Binding {", clock.index("compactRepresentation: MouseArea"))
    binding = clock[start:clock.index("}", start) + 1]
    tooltip = make("""import QtQuick
Item {
    id: root
    property string powerDescription: ""
    property QtObject batteryGauge: QtObject { property string description: "" }
    """ + binding + "\n}")
    gauge.setParentItem(window.contentItem())
    width = gauge.implicitWidth()
    for value in (0, 9, 20, 96, 100, -1, 101):
        js(gauge, f'source.percent = {value}')
        assert gauge.property('available') == (0 <= value <= 100)
        assert gauge.implicitWidth() == width
        js(tooltip, 'batteryGauge').setProperty('description', gauge.property('description'))
        assert tooltip.property('powerDescription') == gauge.property('description')
    js(gauge, 'source.percent = 75; source.state = Power.BatteryControlModel.Charging')
    assert gauge.property('charging') and '75%' in gauge.property('description')
    lane.setVisible(False)
    gauge.setHeight(36)
    gauge.setWidth(width)
    QTest.qWait(20)
    for count, x in enumerate((2, int(width) - 2), 1):
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(x, 18))
        assert gauge.property('opens') == count
    gauge.forceActiveFocus()
    for count, key in enumerate((Qt.Key_Space, Qt.Key_Enter, Qt.Key_Return), 3):
        QTest.keyClick(window, key)
        assert gauge.property('opens') == count
    for prop in ['hasInternalBatteries', 'hasCumulative']:
        js(gauge, 'source.' + prop + ' = false')
        assert not gauge.isVisible() and not gauge.property('description')
        js(gauge, 'openPower()')
        assert not js(gauge, 'enabled') and gauge.property('opens') == 5
        js(gauge, 'source.' + prop + ' = true')
    # Actual navigation delegates, including mirrored hit areas and direct
    # keyboard activation. No user bus, global input or application launch.
    rail = make(LANE.with_name('IslandNavigation.qml').read_text().replace(
        'required property var controller', '''
        property QtObject controller: QtObject {
            property bool rtl: false
            property string selectedDetailContext: ""
            property string popupPage: "search"
            readonly property bool contextPage: popupPage === "context"
            property bool motionEnabled: false
            property bool expanded: true
            property int motionFast: 0
            property int motionGeometry: 0
            property string contextIcon: "moos-store"
            function local(ar, en) { return rtl ? ar : en; }
            function openPopupPage(p) { popupPage = p; }
            function openVoicePane() { popupPage = "voice"; }
            function openDeviceTools(opener) { popupPage = "tools"; }
        }'''))
    gauge.setVisible(False)
    lane.setVisible(False)
    rail.setParentItem(window.contentItem())
    rail.setHeight(60)
    for rtl, width in ((True, 340), (False, 484)):
        window.resize(width, 60)
        rail.setWidth(width)
        js(rail, 'controller.rtl = ' + str(rtl).lower())
        for activity in (True, False):
            js(rail, 'controller.selectedDetailContext = ' + ('"media"' if activity else '""'))
            pages = ['search', 'history', 'voice', 'tools'] + (['context'] if activity else [])
            QTest.qWait(30)
            assert rail.property('count') == len(pages)
            for index, page in enumerate(pages):
                slot = len(pages) - 1 - index if rtl else index
                x = round(4 + (slot + 0.5) * (width - 8) / len(pages))
                js(rail, 'controller.popupPage = ""')
                QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(x, 30))
                assert rail.property('page') == page, (page, rtl, x)
                js(rail, 'controller.popupPage = ""')
                QTest.keyClick(window, Qt.Key_Return)
                assert rail.property('page') == page, (page, rtl, 'Return')

    # Use the actual keyboard singleton. A native GetAll string may be
    # wrapped exactly once, never a reply tuple or a window title.
    app_kind = make("""import QtQuick
import org.moos.keyboard as Keyboard
QtObject {
    function identify(raw) {
        return Keyboard.TouchBarLogic.appKind(Keyboard.PanelState.appId(raw));
    }
}""")
    for raw, kind in [('({value:"code"})', 'code'), ('"org.kde.konsole"', 'terminal'),
                      ('({value:"org.telegram.desktop"})', 'chat'), ('"firefox"', 'browser'),
                      ('"libreoffice-writer"', 'docs'), ('({value:42})', ''),
                      ('({value:{value:"code"}})', ''), ('["code"]', ''),
                      ('"My document - code"', ''), ('null', '')]:
        assert js(app_kind, 'identify(' + raw + ')') == kind, raw

    window.close()
    assert not errors, errors
    print("ISLAND_NOTICES_OK")


class IslandNotices(unittest.TestCase):
    def test_native(self):
        try:
            import PySide6
        except ImportError:
            self.skipTest("PySide6 unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ)
            for name in ('HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'XDG_DATA_HOME', 'XDG_RUNTIME_DIR'):
                path = Path(tmp) / name
                path.mkdir(mode=0o700)
                env[name] = str(path)
            for name in ('DISPLAY', 'WAYLAND_DISPLAY'):
                env.pop(name, None)
            env.update(DBUS_SESSION_BUS_ADDRESS='unix:path=' + tmp + '/no-session',
                       DBUS_SYSTEM_BUS_ADDRESS='unix:path=' + tmp + '/no-system',
                       QML_IMPORT_PATH=str(ROOT / 'system_files/usr/lib64/qt6/qml'),
                       QT_QPA_PLATFORM='offscreen', QT_QUICK_BACKEND='software')
            result = subprocess.run([sys.executable, __file__, '--probe'], env=env,
                                    capture_output=True, timeout=20, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("ISLAND_NOTICES_OK", result.stdout)


if __name__ == '__main__':
    if '--probe' in sys.argv:
        probe()
    else:
        unittest.main()
