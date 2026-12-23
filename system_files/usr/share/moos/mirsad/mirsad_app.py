"""One unprivileged window, asynchronous sampling and explicit actions."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import time

from PySide6.QtCore import ClassInfo, QObject, QUrl, Signal, Slot, QTimer, Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtDBus import QDBusConnection, QDBusMessage
from PySide6.QtQml import QQmlApplicationEngine

from mirsad_linux import Sampler, file_identity, file_target, holders, signal_process

APP = "org.moos.mirsad"
HERE = Path(__file__).resolve().parent


def local(url):
    if not url.isLocalFile() or url.host() or url.hasQuery() or url.hasFragment():
        raise ValueError("not a local path")
    return Path(url.toLocalFile())


def move_file(path, identity, folder):
    # No shell, overwrite, recursive operation or permanent deletion. Let
    # KDE own trash and cross-device moves. Recheck after the open-file scan.
    if holders(path, identity)[0]:
        return "busy"
    destination = file_target(path, identity, folder)
    result = subprocess.run(["/usr/bin/kioclient", "--noninteractive", "move",
                             path.as_uri(), destination], stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode or os.path.lexists(path):
        return "failed"
    if folder is not None and (folder / path.name).stat().st_size != identity[3]:
        return "failed"
    return "moved" if folder else "trashed"


def inspect_file(url):
    path = local(url)
    identity = file_identity(path)
    matches, skipped = holders(path, identity)
    return path, identity, matches, skipped


class Monitor(QObject):
    ready = Signal("QVariantMap")
    notice = Signal(str)
    inspected = Signal(str, "QVariantList", int)
    busy = Signal(bool)
    delivered = Signal(str, object)

    def __init__(self):
        super().__init__()
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mirsad")
        self.sampler = Sampler()
        self.pending = set()
        self.rows = {}
        self.file = None
        self.requested = {}
        self.delivered.connect(self.receive, Qt.QueuedConnection)

    def submit(self, name, fn, *args):
        if name in self.pending:
            return
        self.pending.add(name)
        if name != "sample":
            self.busy.emit(True)
        future = self.pool.submit(fn, *args)
        future.add_done_callback(lambda f: self.delivered.emit(name, f))

    @Slot()
    def refresh(self):
        self.submit("sample", self.sampler.sample)

    @Slot(QUrl)
    def inspect(self, url):
        if self.pending - {"sample"}:
            return
        self.file = None
        self.inspected.emit("", [], 0)
        self.submit("inspect", inspect_file, url)

    @Slot()
    def rescan(self):
        if self.file:
            self.inspect(QUrl.fromLocalFile(str(self.file[0])))

    @Slot(str, QUrl, bool)
    def relocate(self, path, destination, trash):
        if self.pending - {"sample"} or not self.file or str(self.file[0]) != path:
            self.notice.emit("changed")
            return
        try:
            folder = None if trash else local(destination)
        except ValueError:
            self.notice.emit("failed")
            return
        self.submit("move", move_file, *self.file, folder)

    @Slot(str, bool)
    def endTask(self, key, force):
        row = self.rows.get(key)
        if not row or not row["allowed"] or self.pending - {"sample"}:
            self.notice.emit("changed")
            return
        old = self.requested.get(key)
        if (force and old is None) or (old is not None and time.monotonic() - old < 3):
            self.notice.emit("wait")
            return
        try:
            signal_process(row, force)
        except (OSError, ValueError, IndexError):
            self.notice.emit("changed")
            return
        self.requested[key] = time.monotonic()
        self.notice.emit("sent")
        QTimer.singleShot(500, self.refresh)
        QTimer.singleShot(3300, self.refresh)

    @Slot(str, object)
    def receive(self, name, future):
        self.pending.discard(name)
        if name != "sample":
            self.busy.emit(False)
        try:
            result = future.result()
        except FileExistsError:
            self.notice.emit("exists")
            return
        except (OSError, IndexError, ValueError, KeyError, subprocess.SubprocessError):
            self.notice.emit("unavailable" if name == "sample" else "failed")
            return
        if name == "sample":
            self.rows = {row["key"]: row for row in result["rows"]}
            for key, stamp in list(self.requested.items()):
                if key not in self.rows:
                    self.requested.pop(key)
                    self.notice.emit("ended")
                else:
                    self.rows[key]["force"] = time.monotonic() - stamp >= 3
            # Keep full paths on the Python side.
            result["rows"] = [{k: v for k, v in row.items() if k != "exe"}
                              for row in result["rows"]]
            self.ready.emit(result)
        elif name == "inspect":
            path, identity, matches, skipped = result
            self.file = (path, identity)
            self.inspected.emit(str(path), matches, skipped)
            self.refresh()
        else:
            if result in ("moved", "trashed"):
                self.file = None
                self.inspected.emit("", [], 0)
            self.notice.emit(result)

    @Slot()
    def details(self):
        try:
            subprocess.Popen(["/usr/bin/plasma-systemmonitor", "--page-id", "processes.page"])
        except OSError:
            self.notice.emit("failed")


@ClassInfo(**{"D-Bus Interface": APP})
class Activation(QObject):
    @Slot()
    def activate(self):
        if self.window.windowState() == Qt.WindowMinimized:
            self.window.showNormal()
        else:
            self.window.show()
        self.window.requestActivate()


def main():
    app = QGuiApplication(["moos-mirsad"])
    app.setDesktopFileName(APP)
    app.setApplicationName("Mirsad")
    app.setWindowIcon(QIcon.fromTheme("moos-mirsad"))
    bus = QDBusConnection.sessionBus()
    if bus.isConnected() and not bus.registerService(APP):
        msg = QDBusMessage.createMethodCall(APP, "/Mirsad", APP, "activate")
        return 0 if bus.call(msg, timeout=1500).type() == QDBusMessage.ReplyMessage else 1
    monitor = Monitor()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("monitor", monitor)
    engine.load(QUrl.fromLocalFile(str(HERE / "main.qml")))
    if not engine.rootObjects():
        return 1
    activation = Activation()
    activation.window = engine.rootObjects()[0]
    bus.registerObject("/Mirsad", activation, QDBusConnection.ExportAllSlots)
    monitor.refresh()
    return app.exec()
