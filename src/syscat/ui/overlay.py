import logging

import AppKit
import objc
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QBoxLayout, QLabel

from ..models.metrics import Metric
from .glass import GlassWindow

log = logging.getLogger(__name__)


class OverlayWindow(GlassWindow):
    def __init__(self, config, monitor):
        self.config = config
        self.monitor = monitor
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        super().__init__(config.value.overlay.glass, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.layout_box = QBoxLayout(QBoxLayout.Direction.TopToBottom, self)
        self.layout_box.setContentsMargins(14, 12, 14, 12)
        self.labels = {}
        self.dragging = False
        self.offset = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.finish_drag)
        self.monitor.sampled.connect(self.update_readings)
        self.sync()

    def sync(self):
        c = self.config.value.overlay
        while self.layout_box.count():
            item = self.layout_box.takeAt(0)

            if item is None:
                continue

            widget = item.widget()

            if widget is not None:
                widget.deleteLater()
        self.labels.clear()
        self.layout_box.setDirection(
            QBoxLayout.Direction.TopToBottom
            if c.layout == "vertical"
            else QBoxLayout.Direction.LeftToRight
        )
        for metric in c.metrics:
            if metric in {Metric.PROCESSES, Metric.PROCESS_GPU}:
                continue
            label = QLabel(
                f"{metric.value}: {self.monitor.format_reading(self.monitor.latest.get(metric))}"
            )
            label.setStyleSheet(
                f"font-size: {int(13 * c.scale)}px; padding: 3px; background: transparent;"
            )
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.labels[metric] = label
            self.layout_box.addWidget(label)
        if not self.labels:
            self.layout_box.addWidget(QLabel("No metrics selected"))
        self.layout_box.activate()
        self.adjustSize()
        if c.enabled:
            self.monitor.subscribe("overlay", self.labels.keys())
            if not self.dragging:
                self.reposition()
            self.configure_native_window()
            self.show()
            self.configure_native_window()
        else:
            self.monitor.unsubscribe("overlay")
            if self.dragging:
                self.timer.stop()
                self.dragging = False
                self.offset = None
                self.set_input_transparent(True)
            self.hide()

    def reposition(self):
        c = self.config.value.overlay
        screens = QApplication.screens()
        screen = next(
            (s for s in screens if s.name() == c.screen), QApplication.primaryScreen()
        )
        if not screen:
            return
        g = screen.availableGeometry()
        if c.position == "custom":
            x, y = c.custom_xy
        else:
            x = (
                g.left() + 12
                if c.position.endswith("left")
                else g.right() - self.width() - 11
            )
            y = (
                g.top() + 12
                if c.position.startswith("top")
                else g.bottom() - self.height() - 11
            )
        self.move(
            max(g.left(), min(x, g.right() - self.width() + 1)),
            max(g.top(), min(y, g.bottom() - self.height() + 1)),
        )

    def update_readings(self, readings):
        old_size = self.size()
        for r in readings:
            if r.metric in self.labels:
                self.labels[r.metric].setText(
                    f"{r.metric.value}: {self.monitor.format_reading(r)}"
                )
        if not self.dragging and self.isVisible():
            self.adjustSize()
            if self.size() != old_size:
                self.reposition()

    def start_drag(self):
        if not self.isVisible():
            return
        self.dragging = True
        self.set_input_transparent(False)
        self.timer.start(15000)
        self.setToolTip("Drag the overlay; position locks after 15 seconds")

    def finish_drag(self):
        if not self.dragging:
            return
        self.dragging = False
        self.offset = None
        c = self.config.value.overlay
        screen = (
            QApplication.screenAt(self.frameGeometry().center())
            or QApplication.primaryScreen()
        )
        if screen:
            g = screen.availableGeometry()
            x, y = self.x(), self.y()
            if abs(x - g.left()) < 24:
                x = g.left() + 12
            if abs(y - g.top()) < 24:
                y = g.top() + 12
            if abs(x + self.width() - g.right()) < 24:
                x = g.right() - self.width() - 11
            if abs(y + self.height() - g.bottom()) < 24:
                y = g.bottom() - self.height() - 11
            c.custom_xy = (x, y)
            c.screen = screen.name()
        c.position = "custom"
        self.set_input_transparent(True)
        self.config.save()

    def native_window(self):
        view = objc.objc_object(c_void_p=int(self.winId()))  # pyright: ignore[reportAttributeAccessIssue]
        return view.window()

    def configure_native_window(self):
        window = self.native_window()
        if window is None:
            return
        # Do not activate or reorder the window, or modify its style mask.
        window.setHidesOnDeactivate_(False)
        window.setLevel_(max(window.level(), AppKit.NSFloatingWindowLevel))  # pyright: ignore[reportAttributeAccessIssue]
        window.setIgnoresMouseEvents_(not self.dragging)

    def apply_glass(self):
        super().apply_glass()
        if self.isVisible():
            self.configure_native_window()
            window = self.native_window()
            if window is not None:
                log.info(
                    "Overlay native state: level=%s key=%s ignores_mouse=%s glass=%s",
                    window.level(),
                    window.isKeyWindow(),
                    window.ignoresMouseEvents(),
                    self.applied,
                )

    def set_input_transparent(self, enabled: bool) -> None:
        window = self.native_window()
        if window is not None:
            window.setIgnoresMouseEvents_(enabled)

    def mousePressEvent(self, event):
        if self.dragging and event.button() == Qt.MouseButton.LeftButton:
            self.offset = event.globalPosition().toPoint() - self.pos()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.dragging and self.offset is not None:
            self.move(event.globalPosition().toPoint() - self.offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        self.offset = None
        event.accept()
