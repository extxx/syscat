from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QPushButton,
    QSystemTrayIcon,
    QVBoxLayout,
)

from ..assets import MENUBAR_ICON
from .glass import GlassWindow


def cat_icon() -> QIcon:
    icon = QIcon(str(MENUBAR_ICON))
    icon.setIsMask(True)
    return icon


class MenuBar:
    def __init__(self, controller):
        self.controller = controller
        self.popup = None
        self.tray = QSystemTrayIcon(cat_icon(), controller.qt)
        self.tray.setToolTip("SysCat")
        self.tray.activated.connect(self.activate)
        self.tray.show()

    def activate(self, reason):
        if reason not in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.Context,
        ):
            return
        if self.popup and self.popup.isVisible():
            self.popup.close()
            return
        if self.popup:
            self.popup.deleteLater()
        self.popup = GlassWindow(
            self.controller.config.value.overlay.glass,
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint,
        )
        v = QVBoxLayout(self.popup)
        v.setContentsMargins(12, 12, 12, 12)
        v.addWidget(QLabel("SysCat"))
        c = self.controller
        actions = [
            ("Open Dashboard", c.open_dashboard),
            (
                "Hide Overlay" if c.config.value.overlay.enabled else "Show Overlay",
                c.toggle_overlay,
            ),
            ("Free Drag Mode (15 seconds)", c.free_drag),
            (
                "Stop Recording" if c.recording.session_id else "Start Recording",
                c.toggle_recording,
            ),
            ("Settings…", c.open_settings),
            ("Quit syscat", c.quit),
        ]
        for label, handler in actions:
            b = QPushButton(label)
            b.clicked.connect(lambda _, h=handler: self.perform(h))
            v.addWidget(b)
        self.popup.adjustSize()
        g = self.tray.geometry()
        screen = QApplication.screenAt(g.center()) or QApplication.primaryScreen()
        if screen:
            a = screen.availableGeometry()
            x = g.right() - self.popup.width()
            y = max(g.bottom() + 4, a.top())
            self.popup.move(max(a.left(), min(x, a.right() - self.popup.width())), y)
        self.popup.show()

    def perform(self, handler):
        if self.popup:
            self.popup.close()
        handler()

    def close(self):
        if self.popup:
            self.popup.close()
        self.tray.hide()
