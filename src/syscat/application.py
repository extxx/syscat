import logging
import os
import platform
import signal
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import FrameType

from PySide6.QtCore import QLockFile, QObject, QStandardPaths, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from .assets import APP_ICON
from .database.engine import DatabaseManager
from .database.repository import RecordingRepository
from .native import startup
from .native.activation import set_dock_visible
from .services.config import ConfigService
from .services.data import data_directory, delete_data
from .services.export import export_session
from .services.monitoring import MonitoringService
from .services.recording import RecordingService
from .ui.menubar import MenuBar
from .ui.overlay import OverlayWindow
from .ui.settings import SettingsWindow

log = logging.getLogger(__name__)


class Application(QObject):
    export_result = Signal(str)

    def __init__(self):
        self.console_handler: logging.StreamHandler | None = None

        qt = QApplication(sys.argv)
        super().__init__()
        self.qt = qt
        self.qt.setApplicationName("SysCat")
        self.qt.setApplicationVersion("1.0.0")
        self.qt.setQuitOnLastWindowClosed(False)
        self.qt.setWindowIcon(QIcon(str(APP_ICON)))
        self.directory = data_directory()
        self.dashboard = None
        self.settings = None
        self.closed = False
        lock_path = (
            Path(
                QStandardPaths.writableLocation(
                    QStandardPaths.StandardLocation.TempLocation
                )
            )
            / f"syscat-{os.getuid()}.lock"
        )
        self.lock = QLockFile(str(lock_path))
        self.locked = False
        self.handler = None
        self.export_result.connect(
            lambda msg: QMessageBox.information(self.dashboard, "Export", msg)
        )

        self.shutdown_requested = False

        self.signal_timer = QTimer(self)
        self.signal_timer.setInterval(100)
        self.signal_timer.timeout.connect(self.check_shutdown)

    def run(self):
        if platform.system() != "Darwin" or platform.machine() != "arm64":
            QMessageBox.critical(
                None,
                "SysCat",
                "This build targets Apple Silicon macOS. "
                "Please use another build or wait for your architecture to get support.",
            )
            return 1

        if not self.lock.tryLock(0):
            QMessageBox.information(
                None, "SysCat", "Syscat is already running. Use the menu bar icon."
            )
            return 0

        self.locked = True

        previous_sigint = signal.signal(signal.SIGINT, self.handle_signal)
        previous_sigterm = signal.signal(signal.SIGTERM, self.handle_signal)

        self.signal_timer.start()

        try:
            self.directory.mkdir(parents=True, exist_ok=True)

            logs = self.directory / "logs"
            logs.mkdir(exist_ok=True)

            # Logging
            logger = logging.getLogger()
            logger.setLevel(logging.INFO)

            formatter = logging.Formatter(
                "%(asctime)s %(levelname)s %(name)s %(message)s"
            )

            # File handler
            self.handler = RotatingFileHandler(
                logs / "syscat.log",
                maxBytes=1_000_000,
                backupCount=2,
                encoding="utf-8",
            )
            self.handler.setFormatter(formatter)
            logger.addHandler(self.handler)

            # Console handler
            if sys.stdout is not None:
                self.console_handler = logging.StreamHandler(sys.stdout)
                self.console_handler.setFormatter(formatter)
                logger.addHandler(self.console_handler)

            log.info("Starting SysCat %s", self.qt.applicationVersion())

            # Initialize configuration and database
            self.config = ConfigService(self.directory / "config.json")
            self.db = DatabaseManager(self.directory / "databases", "1.0.0")
            self.repository = RecordingRepository(self.db)

            # Initialize services
            self.monitor = MonitoringService(
                self.config.value.interval,
                ram_display=self.config.value.ram_display,
            )
            self.recording = RecordingService(self.monitor, self.repository)

            self.recording.error.connect(
                lambda message: QMessageBox.warning(
                    self.dashboard, "Recording error", message
                )
            )

            # Initialize UI
            set_dock_visible(False)
            self.overlay = OverlayWindow(self.config, self.monitor)
            self.menubar = MenuBar(self)

            # Connect application signals
            self.config.changed.connect(self.apply_config)
            self.qt.aboutToQuit.connect(self.shutdown)

            self.qt.screenAdded.connect(lambda _: self.overlay.reposition())
            self.qt.screenRemoved.connect(lambda _: self.overlay.reposition())

            log.info("syscat initialized successfully")

            return self.qt.exec()

        except Exception as exc:
            log.exception("Application failure")
            QMessageBox.critical(None, "SysCat", str(exc))
            return 1

        finally:
            self.signal_timer.stop()

            try:
                self.shutdown()
            finally:
                signal.signal(signal.SIGINT, previous_sigint)
                signal.signal(signal.SIGTERM, previous_sigterm)

    def apply_config(self):
        self.monitor.interval = self.config.value.interval
        self.monitor.ram_display = self.config.value.ram_display
        self.monitor.refresh()
        if self.overlay.use_glass != self.config.value.overlay.glass:
            old = self.overlay
            old.timer.stop()
            old.close()
            old.deleteLater()
            self.overlay = OverlayWindow(self.config, self.monitor)
        else:
            self.overlay.sync()

    def open_dashboard(self):
        from .ui.dashboard import DashboardWindow

        set_dock_visible(True)
        if self.dashboard is None:
            self.dashboard = DashboardWindow(self)
        self.dashboard.showNormal()
        self.dashboard.raise_()
        self.dashboard.activateWindow()

    def dashboard_closed(self, window):
        if self.dashboard is window:
            self.dashboard = None
        if not self.closed:
            set_dock_visible(False)

    def open_settings(self):
        if self.settings is None:
            self.settings = SettingsWindow(self)
            self.settings.destroyed.connect(self.settings_closed)
        self.settings.show()
        self.settings.raise_()
        self.settings.activateWindow()
        screen = self.settings.screen()
        if screen:
            self.settings.move(
                screen.availableGeometry().center() - self.settings.rect().center()
            )

    def settings_closed(self, *_):
        self.settings = None

    def toggle_overlay(self):
        self.config.value.overlay.enabled = not self.config.value.overlay.enabled
        self.config.save()

    def free_drag(self):
        if not self.config.value.overlay.enabled:
            self.toggle_overlay()
        self.overlay.start_drag()

    def toggle_recording(self):
        if self.recording.session_id:
            self.recording.stop()
        elif self.config.value.recording_metrics:
            self.recording.start(self.config.value.recording_metrics)
        else:
            QMessageBox.information(
                self.dashboard,
                "Recording",
                "Select recording metrics in Settings first.",
            )

    def open_data(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.directory)))

    def confirm(self, title, text):
        return (
            QMessageBox.question(
                self.dashboard or self.settings,
                title,
                text,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            == QMessageBox.StandardButton.Yes
        )

    def clear_recordings(self):
        if not self.confirm(
            "Clear recordings",
            "Delete all recordings in the current database? This cannot be undone.",
        ):
            return
        self.recording.stop()
        self.recording.submit(self.repository.clear)
        self.recording.changed.emit()

    def reset_settings(self):
        if self.confirm("Reset settings", "Restore all default settings?"):
            try:
                startup.set_login(False)
                self.config.reset()
            except Exception as exc:
                QMessageBox.warning(self.dashboard, "Reset settings", str(exc))

    def export_recording(self, sid, path):
        # Serialize database work and exports; never block GUI on a large export.
        if self.directory.resolve() in path.resolve().parents:
            QMessageBox.warning(
                self.dashboard,
                "Export",
                "Choose a destination outside syscat application data.",
            )
            return
        future = self.recording.executor.submit(
            export_session, self.repository, sid, path
        )
        future.add_done_callback(
            lambda f: self.export_result.emit(
                f"Export failed: {f.exception()}"
                if f.exception()
                else f"Saved to {path}"
            )
        )

    def delete_all(self):
        if not self.confirm(
            "Delete all local data",
            "Permanently delete syscat settings, logs, caches and ALL database versions, disable launch at login and quit? Exported files outside app data are not deleted.",
        ):
            return
        try:
            startup.set_login(False)
        except Exception as exc:
            QMessageBox.warning(self.dashboard, "Cannot remove login item", str(exc))
            return
        self.shutdown(release_lock=False)
        try:
            delete_data(self.directory)
        except Exception as exc:
            QMessageBox.critical(None, "Data deletion incomplete", str(exc))
        finally:
            if self.locked:
                self.lock.unlock()
                self.locked = False
            self.qt.quit()

    def quit(self):
        self.qt.quit()

    def shutdown(self, release_lock=True):
        if self.closed:
            return
        self.closed = True

        for name, method in [
            ("menubar", "close"),
            ("overlay", "close"),
            ("dashboard", "close"),
            ("settings", "close"),
            ("recording", "close"),
            ("monitor", "stop"),
            ("db", "close"),
        ]:
            obj = getattr(self, name, None)
            if obj is not None:
                try:
                    getattr(obj, method)()
                except Exception:
                    log.exception("Shutdown failed: %s", name)

        if self.console_handler is not None:
            logging.getLogger().removeHandler(self.console_handler)
            self.console_handler.close()
            self.console_handler = None

        if self.handler is not None:
            logging.getLogger().removeHandler(self.handler)
            self.handler.close()
            self.handler = None

        if release_lock and self.locked:
            self.lock.unlock()
            self.locked = False

    def handle_signal(self, signum: int, frame: FrameType | None) -> None:
        self.shutdown_requested = True

    def check_shutdown(self) -> None:
        if self.shutdown_requested:
            self.signal_timer.stop()
            self.qt.quit()
