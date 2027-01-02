#!/usr/bin/env python3
"""Production compact Island, real Qt text/layout/input; never the owner bus."""
from pathlib import Path
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from native_meyar_fontconfig import configure

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'system_files/usr/share/plasma/plasmoids/org.moos.island/contents/ui/main.qml'
UI=SOURCE.parent


def fixture(source, old=False, broken_route=False, cramped=False):
    body=source[source.index('    compactRepresentation: FocusScope {'):source.index('    fullRepresentation:')]
    body=body.replace('    compactRepresentation: FocusScope {','    FocusScope {',1)
    body=body.replace('id: compact','id: compact; objectName: "compact"',1)
    body=body.replace('id: compactAction','id: compactAction; objectName: "compactAction"',1)
    # The private tray has no embedded notifications module. Exercise the
    # actual Loader's lifetime while test_island_notices owns its contents.
    assert body.count('source: "IslandNotices.qml"') == 1
    body=body.replace('source: "IslandNotices.qml"', 'objectName: "noticeLoaderProbe"')
    if cramped:
        # The shipped142 layout left 26px for the Noto-based Meyar Arabic's 28px line. The
        # Tajawal-based Meyar Arabic (2026-11-23) paints a shorter line that fits there, so the
        # control plants a box 4px shorter than the ACTUAL painted line: the probe must still
        # report the overflow with whatever production face is installed.
        body=body.replace('Layout.maximumHeight: Math.max(0, compactShell.height)',
                          'Layout.maximumHeight: Math.max(0, compactCaption.contentHeight - 4)',1)
    if broken_route:
        prefix, action=body.split('id: compactAction;',1)
        route='Qt.openUrlExternally("moos://app/remote")'
        assert action.count(route)==1, 'negative must mutate the exercised shared action'
        body=prefix+'id: compactAction;'+action.replace(route,
                          'Qt.openUrlExternally("moos://app/store")',1)
    # Record actual production routing without launching apps or stopping any
    # privacy source. The fixture never sends an action to the owner's bus.
    body=body.replace('Qt.openUrlExternally(', 'root.recordUrl(')
    if old:
        # The actual old defect: a17px claimed line for28px Arabic painting.
        body=body.replace('id: compactCaption','id: compactCaption',1)
        start=body.index('                    PC3.Label {')
        part=body[start:].replace('anchors.fill: parent','anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; height: 17',1)
        part=part.replace('fontSizeMode: Text.VerticalFit','fontSizeMode: Text.FixedSize',1)
        body=body[:start]+part
    props=dict(stripRequested=False,desktopTextFocus=False,stripDismissed=False,active=True,voiceForeground=False,voiceActionVisible=False,voicePhase="idle",remotePresent=False,privacyPresent=False,storeJobPresent=False,moaiJobPresent=False,
        mediaPresent=True,playing=False,canControl=True,canPause=True,canPlay=True,compactFocused=False,
        compactHovered=False,contextIcon='moos-moplayer',compactTitle='',contextTitle='Full context',
        contextSource='Application and artist',artUrl='',artworkSource='',artworkBridgeFailed=False,expanded=False,
        hasTimeline=True,hasVolume=False,remoteMode='active',remoteSessions=2,privacyType='camera',privacyNodeId='0',
        progress=.4,storeJobProgress=35,moaiJobIcon='moos-moai',motionEnabled=False,motionFast=0,motionGeometry=0)
    text='''import QtQuick
import QtQuick.Layouts
import QtQuick.Window
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PC3
import org.kde.plasma.core as PlasmaCore
import org.moos.ui as MoUI
import org.moos.keyboard as MoKeyboard
import "%s"
Window { id: root; width: 230; height:110; visible:true
 readonly property var design: MoUI.Tokens
 readonly property bool rtl: Qt.locale().textDirection === Qt.RightToLeft
 property var writingContext: null
 property var player: null
 property int primaryCount: 0
 property int toggleCount: 0
 property int miraCount: 0
 property string lastRoute: ""
 function local(ar,en){return rtl?ar:en}
 function bounded(v,a,b){return Math.max(a,Math.min(b,v))}
 function decodePx(v){return v}
 function openPrimary(){primaryCount++}
 function openMoAI(){miraCount++;lastRoute="mira"}
 function openVoicePane(){lastRoute="voice"}
 function recordUrl(url){lastRoute=url;return true}
 function togglePlaying(){toggleCount++}
'''%UI.as_uri()
    for name,value in props.items():
        kind='bool' if isinstance(value,bool) else 'real' if isinstance(value,(int,float)) else 'string'
        text+='property '+kind+' '+name+': '+json.dumps(value)+'\n'
    predicate = next(line for line in source.splitlines() if 'readonly property bool showInlineTools:' in line)
    # Keep both ends of the production action. Substitute only the private
    # panel inventory and the notification applet's readback/activation.
    tray = (ROOT/'build_files/plasma_logout/control-center/qml/main.qml').read_text()
    action = tray[tray.index('    PlasmaCore.Action {\n        id: historyAction'):tray.index('    readonly property bool centerHistoryVisible:')]
    action = action.replace('id: historyAction', 'id: exportedAction')
    bridge = source[source.index('    readonly property var notificationTray:'):source.index('    Plasmoid.contextualActions:')]
    text += '''
    property int historyOpens: 0
    property bool inhibitedOrBroken: false
    property int unreadCount: 0
    property var notificationApplet: root
    property var panelApplets: []
    property bool registered: false
    property string pluginName: "org.kde.plasma.systemtray"
    signal internalActionsChanged()
    function internalAction(name) {
        return registered && name === "moosNotificationHistory" ? exportedAction : null
    }
    function openNativeApplet(name) {
        if (name === "org.kde.plasma.notifications") historyOpens++;
    }
    function attachTray() { panelApplets = [root]; }
    function detachTray() { panelApplets = []; }
    '''
    return text+action+bridge+predicate+'\n'+body+'\n}'


def media_probe():
    """Run both shipped sliders with two recording targets and no desktop bus."""
    from PySide6.QtCore import QPoint, Qt, QUrl
    from PySide6.QtWidgets import QApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtTest import QTest
    app = QApplication([])
    source = SOURCE.read_text()

    def section(start, end):
        begin = source.index(start)
        return source[begin:source.index(end, begin)]

    helpers = section("    function bounded(", "\n    }") + "\n    }"
    helpers += section("    function seekTo(", "    function toggleMuted(")
    helpers += section("    readonly property bool canSeek:", "    property real lastAudibleVolume:")
    helpers += section("    component MediaSlider:", "    compactRepresentation:")
    for slider in ("seek", "volume"):
        start = "MediaSlider {\n                    id: " + slider + "Slider"
        control = section(start, "\n                }") + "\n                }"
        control = control.replace("Layout.fillWidth: true", "x:10; y:20; width:360; height:60; focus:true")
        code = """pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.components as PC3
Window {
    id: root
    width: 380; height: 110; visible: true
    property bool expanded: true
    property bool contextPage: true
    property bool showMediaDetails: true
    property bool hasPlayer: true
    property string track: "first"
    property string artist: ""
    property string album: ""
    property string writes: ""
    function target(id) {
        return {canSeek: true, length: 100000000,
                get volume() { return 0.1; }, get position() { return 0; },
                set position(v) { root.writes += id + "seek"; },
                set volume(v) { root.writes += id + "volume"; }}
    }
    property var player: target("A")
    function switchPlayer() { player = target("B"); }
    function local(ar, en) { return en; }
""" + helpers + control + "\n}"
        engine = QQmlApplicationEngine()
        engine.loadData(code.encode(), QUrl.fromLocalFile(str(UI / "PrivateMedia.qml")))
        assert engine.rootObjects()
        win = engine.rootObjects()[0]
        assert QTest.qWaitForWindowExposed(win, 3000)
        point = QPoint(250, 50)
        QTest.mouseClick(win, Qt.LeftButton, Qt.NoModifier, point)
        assert win.property("writes") == "A" + slider
        win.switchPlayer()
        QTest.qWait(145)
        assert win.property("writes") == "A" + slider, "late write crossed player boundary"
        win.setProperty("writes", "")
        QTest.keyClick(win, Qt.Key_Right)
        QTest.qWait(120)
        assert win.property("writes") == "B" + slider, (slider, win.property("writes"))
        for cancel in ("track", "close", "player"):
            win.setProperty("writes", "")
            win.setProperty("expanded", True)
            QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, QPoint(80, 50))
            QTest.mouseMove(win, point, 15)
            QTest.qWait(130)
            assert not win.property("writes"), "submitted mid-drag"
            if cancel == "player":
                win.switchPlayer()
            elif cancel == "close":
                win.setProperty("expanded", False)
            else:
                win.setProperty("track", "second")
            QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, point)
            QTest.qWait(120)
            assert not win.property("writes"), (slider, cancel, win.property("writes"))
        win.close()
    print("ISLAND_MEDIA_PROOF")


def probe():
    from PySide6.QtCore import QObject,QPoint,QPointF,QUrl,Qt,QEvent,QCoreApplication,qInstallMessageHandler
    from PySide6.QtGui import QColor,QPalette,QKeyEvent,QFont,QFontInfo
    from PySide6.QtWidgets import QApplication
    from PySide6.QtQuick import QQuickItem,QQuickWindow
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtTest import QTest
    import configparser
    messages=[];qInstallMessageHandler(lambda k,c,m:messages.append(m))
    app=QApplication([])
    # A host without the signed Meyar defaults previously tested vendor fonts
    # and missed the installed142 overflow. Resolve actual source bytes first.
    for family in ('Meyar Sans','Meyar Arabic'):
        matched=subprocess.check_output(['fc-match','-f','%{family}|%{file}',family],text=True)
        assert matched.startswith(family+'|'+str(ROOT/'system_files/usr/share/fonts/meyar')+'/'),matched
    app.setFont(QFont('Meyar Sans',10))
    scheme='MoOSUI2BloomLight' if os.environ['PROBE_LIGHT']=='1' else 'MoOSUI2Bloom'
    colors=configparser.ConfigParser();colors.read(ROOT/'system_files/usr/share/color-schemes'/ (scheme+'.colors'))
    palette=QPalette()
    for role,key in ((QPalette.Window,'BackgroundNormal'),(QPalette.WindowText,'ForegroundNormal'),(QPalette.Text,'ForegroundNormal'),(QPalette.ButtonText,'ForegroundNormal')):
        palette.setColor(role,QColor(*map(int,colors['Colors:Window'][key].split(','))))
    app.setPalette(palette)
    engine=QQmlApplicationEngine();engine.setProperty('_kirigamiTheme','org.kde.desktop');engine.load(QUrl.fromLocalFile(sys.argv[2]))
    assert engine.rootObjects(),messages
    window=engine.rootObjects()[0];compact=window.findChild(QQuickItem,'compact');caption=window.findChild(QQuickItem,'islandCompactCaption')
    assert compact and caption
    assert QFontInfo(caption.property('font')).family()=='Meyar Sans'
    assert QTest.qWaitForWindowExposed(window,3000)
    bell=compact.findChild(QQuickItem,'islandNotificationHistory')
    assert bell and not bell.isVisible() and not window.property('historyAvailable')
    loader=compact.findChild(QQuickItem,'noticeLoaderProbe')
    assert loader and not loader.property('active')
    window.attachTray()
    assert not window.property('historyAvailable') and not loader.property('active')
    window.setProperty('registered',True)
    window.internalActionsChanged.emit()
    assert window.property('historyAvailable') and not bell.isVisible()
    assert loader.property('active')
    window.setProperty('notificationApplet',None)
    assert not loader.property('active')
    window.setProperty('notificationApplet',window)
    assert loader.property('active')
    # Qt defers RowLayout after hiding the bell. Under load a 20 ms sleep
    # still measured the previous 46 px slot instead of the rendered 77 px.
    # Wait for one frame, never for a passing dimension.
    from PySide6.QtTest import QSignalSpy
    def rendered_frame():
        swapped = QSignalSpy(window.frameSwapped)
        window.update()
        assert swapped.wait(1500), 'compact Island did not render a frame'

    rows=[];is_old=os.environ.get('PROBE_OLD')=='1'
    for height in (34,40,54):
        compact.setWidth(compact.implicitWidth());compact.setHeight(height);compact.setX(12);compact.setY(20)
        stable=compact.width()
        for context in ('search','remote','privacy','store','moai','media'):
            for key in ('remotePresent','privacyPresent','storeJobPresent','moaiJobPresent','mediaPresent'):
                window.setProperty(key,key==dict(remote='remotePresent',privacy='privacyPresent',store='storeJobPresent',moai='moaiJobPresent',media='mediaPresent').get(context,''))
            window.setProperty('active',context!='search')
            window.setProperty('voiceActionVisible',context=='search')
            window.setProperty('compactTitle','اختبار حدود النص العربية — عنوان طويل جداً في MoOS مع KDE' if window.property('rtl') else 'A long title with file names & <plain text> — MoOS KDE')
            window.setProperty('motionEnabled',os.environ['PROBE_FACTOR']=='1')
            rendered_frame()
            rect=caption.mapRectToItem(compact,caption.boundingRect())
            painted=caption.property('paintedHeight')
            if is_old:
                assert painted>caption.height()+1,'old line did not reproduce'
                print('OLD_ISLAND_INK_OVERFLOW',flush=True)
                raise AssertionError('caption painting exceeds its line box')
            if os.environ.get('PROBE_CRAMPED')=='1':
                assert height==34 and painted>caption.height()+1,'old Meyar margin did not reproduce'
                print('OLD_MEYAR_ISLAND_OVERFLOW',flush=True)
                raise AssertionError('a box shorter than the actual Meyar line clips it')
            assert compact.width()==stable==171,('moving panel slot',compact.width())
            assert caption.property('maximumLineCount')==1
            assert painted<=caption.height()+.1,('caption ink',height,context,painted,caption.height())
            assert rect.left()>=8 and rect.right()<=stable-8,rect
            assert rect.top()>=2 and rect.bottom()<=height-2,(height,context,rect)
            assert caption.width()>=50,(height,context,caption.width())
            rows.append(dict(height=height,context=context,paintedHeight=painted,box=[rect.x(),rect.y(),rect.width(),rect.height()]))
        # The real production MediaControl receives pointer, keys and a Qt
        # touch event. Its callback is isolated, so no media or privacy action
        # reaches the desktop. This is not physical Wayland touch acceptance.
        controls=[item for item in compact.childItems()]
        def descendants(item):
            for child in item.childItems():
                yield child
                yield from descendants(child)
        button=next(x for x in descendants(compact) if x.property('label') in ('تشغيل','Play') and x.isVisible())
        at=button.mapToScene(QPointF(button.width()/2,button.height()/2));point=QPoint(round(at.x()),round(at.y()))
        n=window.property('toggleCount');QTest.mouseClick(window,Qt.LeftButton,Qt.NoModifier,point);assert window.property('toggleCount')==n+1
        button.forceActiveFocus()
        for key in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space):
            n=window.property('toggleCount');QTest.keyClick(window,key);assert window.property('toggleCount')==n+1
        touch=QTest.createTouchDevice();n=window.property('toggleCount')
        QTest.touchEvent(window,touch).press(0,point,window).commit();QTest.touchEvent(window,touch).release(0,point,window).commit();QTest.qWait(10)
        assert window.property('toggleCount')==n+1
        window.setProperty('unreadCount',99)
        window.setProperty('remotePresent',True)
        window.setProperty('compactTitle','متصل' if window.property('rtl') else 'Online')
        rendered_frame()
        assert bell.isVisible() and bell.isEnabled() and '99' in bell.property('text')
        assert compact.width()==stable and caption.width()>=50,(caption.width(),height)
        box=bell.mapRectToItem(compact,bell.boundingRect())
        assert box.width()==44 and box.height()==44 and box.top()<=max(0,(height-44)/2)
        assert not box.intersects(button.mapRectToItem(compact,button.boundingRect()))
        assert not box.intersects(caption.mapRectToItem(compact,caption.boundingRect()))
        history=window.property('historyOpens')
        primary=window.property('primaryCount')
        pos=bell.mapToScene(QPointF(22,22)).toPoint()
        QTest.mouseClick(window,Qt.LeftButton,Qt.NoModifier,pos)
        bell.forceActiveFocus()
        for key in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space):
            QTest.keyClick(window,key)
        QTest.touchEvent(window,touch).press(0,pos,window).commit()
        QTest.touchEvent(window,touch).release(0,pos,window).commit()
        QTest.qWait(15)
        assert window.property('historyOpens')==history+5 and window.property('primaryCount')==primary
        window.setProperty('inhibitedOrBroken',True)
        assert not bell.isVisible() and not bell.isEnabled()
        window.setProperty('inhibitedOrBroken',False)
        window.detachTray()
        assert not bell.isVisible() and not window.property('historyAvailable')
        assert not loader.property('active')
        window.attachTray()
        assert bell.isVisible() and loader.property('active')
        window.setProperty('unreadCount',0)
        assert not bell.isVisible()
    window.setProperty('unreadCount',1)
    # Every context retains its original executor and priority while sharing
    # one physical button. A planted wrong Remote destination must fail here.
    button=compact.findChild(QQuickItem,'compactAction');assert button
    for flag in ('remotePresent','privacyPresent','storeJobPresent','moaiJobPresent','mediaPresent'):
        window.setProperty(flag,True)
    for flag,expected in (('remotePresent','moos://app/remote'),
                          ('privacyPresent','moos://privacy/stop/camera/0'),
                          ('storeJobPresent','moos://app/store'),
                          ('moaiJobPresent','mira'),('mediaPresent','media')):
        QTest.qWait(10);window.setProperty('lastRoute','');n=window.property('toggleCount')
        at=button.mapToScene(QPointF(button.width()/2,button.height()/2))
        QTest.mouseClick(window,Qt.LeftButton,Qt.NoModifier,QPoint(round(at.x()),round(at.y())))
        got='media' if window.property('toggleCount')==n+1 else window.property('lastRoute')
        if got!=expected:
            print('ISLAND_ACTION_OWNER_MISMATCH',flag,expected,got,flush=True)
            raise AssertionError('shared action changed its executor or priority')
        window.setProperty(flag,False)
    # Parent popup keys also keep the one activation and held-key guard.
    window.setProperty('active',False);window.setProperty('voiceActionVisible',True);QTest.qWait(10)
    button.forceActiveFocus()
    QTest.keyClick(window, Qt.Key_Return)
    assert window.property('lastRoute') == 'voice', 'idle keyboard microphone opens the Island voice pane'
    button.setFocus(False)
    compact.forceActiveFocus()
    for key in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space):
        n=window.property('primaryCount');QTest.keyClick(window,key)
        assert window.property('primaryCount')==n+1,('popup key',key)
        repeat=QKeyEvent(QEvent.KeyPress,key,Qt.NoModifier,'',True,2)
        QCoreApplication.sendEvent(window,repeat)
        assert window.property('primaryCount')==n+1,('held popup key',key)
    width_before = compact.width()
    window.setProperty('motionEnabled',False)
    window.setProperty('expanded',False)
    window.setProperty('desktopTextFocus',True)
    assert not bell.isVisible() and not bell.isEnabled()
    # The Loader builds the strip at its implicit width (every tool fits, contentX 0),
    # the panel layout then gives it its real width, and SystemStrip restores its
    # leading tool with Qt.callLater. In Arabic that tool sits at contentX == endOffset;
    # the Flickable's default 0 shows the LAST page. One fixed 50 ms pause sampled that
    # default under load: all 24 Arabic cases failed while every English case (leading
    # tool already at 0) passed, 2026-11-30. Poll, bounded like QTRY_COMPARE, for the
    # leading pair; the unchanged assertion below still refuses a strip that never gets
    # there (test_unaligned_arabic_strip_is_a_completed_functional_negative).
    leading = {"moosStrip_windows", "moosStrip_audio"}
    def tools_in(view):
        visible_tools = []
        for tool in descendants(view):
            if not tool.objectName().startswith("moosStrip_") or not tool.isVisible():
                continue
            left = tool.mapToItem(view, QPointF(0, 0)).x()
            right = left + tool.width()
            if right <= .1 or left >= view.width() - .1:
                continue
            assert left >= -.1 and right <= view.width() + .1, ("clipped tool", tool.objectName(), left, right)
            visible_tools.append(tool.objectName())
        return visible_tools
    def settled():
        loader = compact.findChild(QQuickItem,'islandInlineStrip')
        view = loader.findChild(QQuickItem,'moosToolsViewport') if loader and loader.property('item') else None
        if not view or view.width() <= 0 or view.property('moving'):
            return False
        try:
            return set(tools_in(view)) == leading
        except AssertionError:
            return False
    began = time.monotonic()
    while not settled() and time.monotonic() - began < 3:
        QTest.qWait(10)
    strip_settle_ms = round((time.monotonic() - began) * 1000)
    strip = compact.findChild(QQuickItem,'islandInlineStrip')
    back = button
    assert strip and strip.property('item') and back.isVisible() and compact.width() == width_before
    viewport = strip.findChild(QQuickItem, "moosToolsViewport")
    def shown_tools():
        return tools_in(viewport)
    first = shown_tools()
    if os.environ.get('PROBE_UNALIGNED')=='1':
        assert set(first) != leading, 'unaligned strip did not reproduce'
        print('UNALIGNED_ISLAND_STRIP '+json.dumps(first),flush=True)
        raise AssertionError('the Arabic strip does not start at its leading tool')
    assert set(first) == leading, first
    start = viewport.mapToScene(QPointF(viewport.width() * (.15 if window.property('rtl') else .85),
                                        viewport.height() / 2)).toPoint()
    dx = (1 if window.property('rtl') else -1) * viewport.width() * .65
    QTest.mousePress(window, Qt.LeftButton, Qt.NoModifier, start)
    for step in range(1, 9):
        QTest.mouseMove(window, start + QPoint(round(dx * step / 8), 0), 9)
    QTest.mouseRelease(window, Qt.LeftButton, Qt.NoModifier, start + QPoint(round(dx), 0))
    for _ in range(50):
        QTest.qWait(15)
        if not viewport.property("moving") and abs(viewport.property("contentX") / viewport.property("pitch") - round(viewport.property("contentX") / viewport.property("pitch"))) < .001:
            break
    after_swipe = shown_tools()
    assert len(after_swipe) == len(first) and after_swipe != first, ("strip swipe", after_swipe)
    assert back.property("iconName") == "go-down-symbolic" and not caption.isVisible()
    window.setProperty('active',True)
    QTest.qWait(25)
    assert not strip.isVisible() and caption.isVisible() and back.property("iconName") != "go-down-symbolic", "live activity must interrupt tools"
    window.setProperty('active',False)
    QTest.qWait(25)
    point = back.mapToScene(QPointF(back.width()/2,back.height()/2)).toPoint()
    QTest.touchEvent(window,touch).press(0,point,window).commit()
    QTest.touchEvent(window,touch).release(0,point,window).commit()
    QTest.qWait(30)
    assert window.property('stripDismissed') and button.isEnabled(), "touch must restore Island"
    errors=[m for m in messages if any(k in m.lower() for k in ('typeerror','referenceerror','unable to assign','cannot assign','binding loop','failed to load','is not a type'))]
    assert not errors,errors
    print('ISLAND_COMPACT_PROOF '+json.dumps(dict(samples=rows,stripSettleMs=strip_settle_ms,tablet=os.environ['KDE_KIRIGAMI_TABLET_MODE'],scale=os.environ['QT_SCALE_FACTOR'],light=os.environ['PROBE_LIGHT'],locale=os.environ['LANG'],input='mouse/key/Qt-touch')),flush=True)


class CompactIsland(unittest.TestCase):
    def setUp(self):
        if importlib.util.find_spec('PySide6') is None:self.skipTest('native Qt development runtime unavailable')

    def test_media_commits_once_and_cancels_stale_gestures(self):
        with tempfile.TemporaryDirectory(prefix="moos-media-") as tmp:
            env = dict(PATH=os.environ["PATH"], HOME=tmp, XDG_RUNTIME_DIR=tmp,
                       QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software",
                       DBUS_SESSION_BUS_ADDRESS="unix:path=" + tmp + "/no-bus",
                       DBUS_SYSTEM_BUS_ADDRESS="unix:path=" + tmp + "/no-system-bus")
            result = subprocess.run([sys.executable, __file__, "--media"], env=env,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("ISLAND_MEDIA_PROOF", result.stdout)

    def case(self, language, light, tablet, scale, factor, old=False, broken_route=False, cramped=False,
             unaligned=False):
        with tempfile.TemporaryDirectory(prefix='moos-island-compact-') as tmp:
            p=Path(tmp);env={k:v for k,v in os.environ.items() if k in ('PATH','PYTHONPATH')}
            for name in ('HOME','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME','XDG_RUNTIME_DIR'):
                path=p/name;path.mkdir(mode=0o700);env[name]=str(path)
            imports=str(ROOT/'system_files/usr/lib64/qt6/qml')
            if unaligned:
                # A private copy of the pure-QML keyboard module whose strip never restores
                # its leading tool. The first import path wins, so only this copy changes.
                module=p/'qml/org/moos/keyboard'
                shutil.copytree(ROOT/'system_files/usr/lib64/qt6/qml/org/moos/keyboard',module)
                strip_source=(module/'SystemStrip.qml').read_text()
                for line in ('        onWidthChanged: Qt.callLater(alignTools, false)\n',
                             '        onContentWidthChanged: Qt.callLater(alignTools, false)\n',
                             '        Component.onCompleted: Qt.callLater(alignTools, false)\n',
                             '; viewport.alignTools(false)'):
                    assert strip_source.count(line)==1,('negative must remove the shipped alignment',line)
                    strip_source=strip_source.replace(line,'\n' if line.endswith('\n') else '')
                (module/'SystemStrip.qml').write_text(strip_source)
                imports=str(p/'qml')+os.pathsep+imports
            env.update(DBUS_SESSION_BUS_ADDRESS='unix:path='+str(p/'no-bus'),XDG_CONFIG_DIRS=str(p/'XDG_CONFIG_HOME'),
                LANG='ar_SA.UTF-8' if language=='ar' else 'en_US.UTF-8',LANGUAGE=language,
                QT_QPA_PLATFORM='offscreen',QT_QUICK_BACKEND='software',QT_QPA_PLATFORMTHEME='kde',QML_DISABLE_DISK_CACHE='1',
                QML_IMPORT_PATH=imports,KDE_KIRIGAMI_TABLET_MODE=str(int(tablet)),
                QT_SCALE_FACTOR=str(scale),PROBE_LIGHT=str(int(light)),PROBE_FACTOR=str(factor),PROBE_OLD=str(int(old)),
                PROBE_CRAMPED=str(int(cramped)),PROBE_UNALIGNED=str(int(unaligned)))
            configure(env,p)
            (p/'XDG_CONFIG_HOME/kdeglobals').write_text('[KDE]\nAnimationDurationFactor='+str(factor)+'\n')
            qml=p/'probe.qml';qml.write_text(fixture(SOURCE.read_text(),old,broken_route,cramped))
            result=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--probe',str(qml)],env=env,capture_output=True,text=True,timeout=15)
            if broken_route:
                self.assertNotEqual(result.returncode,0)
                self.assertIn('ISLAND_ACTION_OWNER_MISMATCH',result.stdout)
            elif old:
                self.assertNotEqual(result.returncode,0)
                self.assertIn('OLD_ISLAND_INK_OVERFLOW',result.stdout)
            elif cramped:
                self.assertNotEqual(result.returncode,0)
                self.assertIn('OLD_MEYAR_ISLAND_OVERFLOW',result.stdout)
            elif unaligned:
                self.assertNotEqual(result.returncode,0)
                self.assertIn('UNALIGNED_ISLAND_STRIP',result.stdout,result.stdout+result.stderr)
            else:
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                self.assertIn('ISLAND_COMPACT_PROOF ',result.stdout)
            if os.environ.get('MOOS_COMPACT_PROOF_DIR'):
                out=Path(os.environ['MOOS_COMPACT_PROOF_DIR']);out.mkdir(parents=True,exist_ok=True)
                (out/f'{language}-light{int(light)}-tablet{int(tablet)}-scale{scale}-motion{factor}-old{int(old)}-badroute{int(broken_route)}-cramped{int(cramped)}-unaligned{int(unaligned)}.json').write_text(json.dumps(dict(exit=result.returncode,stdout=result.stdout,stderr=result.stderr),indent=2)+'\n')

    def test_actual_native_text_and_controls(self):
        for language in ('ar','en'):
            for light in (False,True):
                for tablet in (False,True):
                    for scale in (1,1.5,2.5):
                        for factor in (0,1):
                            with self.subTest(language=language,light=light,tablet=tablet,scale=scale,factor=factor):
                                self.case(language,light,tablet,scale,factor)

    def test_fixed_height_old_line_is_a_completed_functional_negative(self):
        self.case('ar',True,False,2.5,0,old=True)

    def test_wrong_shared_action_owner_is_a_completed_functional_negative(self):
        self.case('ar',True,False,2.5,0,broken_route=True)

    def test_shipped_insets_clip_actual_meyar_arabic(self):
        self.case('ar',True,False,2.5,0,cramped=True)

    def test_unaligned_arabic_strip_is_a_completed_functional_negative(self):
        # The bounded wait above must not hide a strip that never reaches its leading tool.
        self.case('ar',True,False,2.5,1,unaligned=True)

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--probe':probe()
    elif sys.argv[1:] == ['--media']: media_probe()
    else:unittest.main()
