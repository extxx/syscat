from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..models.metrics import Metric
from ..native import startup
from .glass import GlassWindow


class SettingsPanel(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.config = controller.config
        self.syncing = False
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        general = QWidget()
        form = QFormLayout(general)
        self.login = QCheckBox("Launch syscat at login")
        self.login.setEnabled(startup.available())
        if not startup.available():
            self.login.setToolTip("Available in packaged .app builds")
        self.login.toggled.connect(self.change_login)
        form.addRow(self.login)
        self.theme = QComboBox()
        self.theme.addItems(["system", "light", "dark"])
        self.theme.currentTextChanged.connect(lambda v: self.change("theme", v))
        form.addRow("Dashboard theme", self.theme)

        self.ram_display = QComboBox()
        self.ram_display.addItem("Capacity (GB)", "capacity")
        self.ram_display.addItem("Percentage (%)", "percentage")
        self.ram_display.setToolTip(
            "Choose how RAM usage is displayed in the dashboard and overlay."
        )
        self.ram_display.currentIndexChanged.connect(
            lambda _: self.change(
                "ram_display",
                self.ram_display.currentData(),
            )
        )
        form.addRow("RAM display format", self.ram_display)
        self.interval = QDoubleSpinBox()
        self.interval.setRange(0.5, 10)
        self.interval.setSingleStep(0.5)
        self.interval.setSuffix(" s")
        self.interval.valueChanged.connect(lambda v: self.change("interval", v))
        form.addRow("Refresh interval", self.interval)
        form.addRow("Live history", QLabel("1 hour (while collected)"))
        tabs.addTab(general, "General")
        overlay = QWidget()
        form = QFormLayout(overlay)
        self.enabled = QCheckBox("Show overlay")
        self.enabled.toggled.connect(lambda v: self.change_overlay("enabled", v))
        form.addRow(self.enabled)
        self.glass = QCheckBox("Glass effects")
        self.glass.toggled.connect(lambda v: self.change_overlay("glass", v))
        form.addRow(self.glass)
        self.direction = QComboBox()
        self.direction.addItems(["vertical", "horizontal"])
        self.direction.currentTextChanged.connect(
            lambda v: self.change_overlay("layout", v)
        )
        form.addRow("Layout", self.direction)
        self.position = QComboBox()
        self.position.addItems(
            ["top_left", "top_right", "bottom_left", "bottom_right", "custom"]
        )
        self.position.currentTextChanged.connect(
            lambda v: self.change_overlay("position", v)
        )
        form.addRow("Position", self.position)
        self.screen_combo = QComboBox()
        self.screen_combo.currentIndexChanged.connect(
            lambda _: self.change_overlay(
                "screen", self.screen_combo.currentData() or ""
            )
        )
        form.addRow("Display", self.screen_combo)
        self.scale = QDoubleSpinBox()
        self.scale.setRange(0.7, 2)
        self.scale.setSingleStep(0.1)
        self.scale.valueChanged.connect(lambda v: self.change_overlay("scale", v))
        form.addRow("Text scale", self.scale)
        tabs.addTab(overlay, "Overlay")
        metrics = QWidget()
        v = QVBoxLayout(metrics)
        v.addWidget(QLabel("Choose metrics and drag rows to change the order."))
        self.metrics = QListWidget()
        self.metrics.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        v.addWidget(self.metrics)
        self.metrics.itemChanged.connect(lambda _: self.save_metrics(False))
        self.metrics.model().rowsMoved.connect(lambda *_: self.save_metrics(False))
        tabs.addTab(metrics, "Metrics")
        rec = QWidget()
        v = QVBoxLayout(rec)
        v.addWidget(QLabel("Metrics included in new recordings:"))
        self.record = QListWidget()
        v.addWidget(self.record)
        self.record.itemChanged.connect(lambda _: self.save_metrics(True))
        tabs.addTab(rec, "Recording")
        data = QWidget()
        v = QVBoxLayout(data)
        self.storage = QLabel()
        v.addWidget(self.storage)
        for label, handler in [
            ("Open data directory", controller.open_data),
            ("Clear saved recordings", controller.clear_recordings),
            ("Reset settings", controller.reset_settings),
            ("Delete all local data and quit", controller.delete_all),
        ]:
            button = QPushButton(label)
            button.clicked.connect(handler)
            v.addWidget(button)
        v.addStretch()
        tabs.addTab(data, "Data & Storage")
        self.config.changed.connect(self.queue_sync)
        self.sync()

    def queue_sync(self):
        # Avoid rebuilding a list while its itemChanged/rowsMoved signal is active.
        QTimer.singleShot(0, self, self.sync)

    def change(self, name, value):
        if not self.syncing:
            setattr(self.config.value, name, value)
            self.config.save()

    def change_overlay(self, name, value):
        if not self.syncing:
            setattr(self.config.value.overlay, name, value)
            self.config.save()

    def change_login(self, value):
        if self.syncing:
            return
        try:
            startup.set_login(value)
            self.change("launch_at_login", value)
        except Exception as exc:
            QMessageBox.warning(self, "Launch at login", str(exc))
            self.sync()

    def populate(self, widget, selected, allowed):
        widget.clear()
        for metric in list(dict.fromkeys([*selected, *allowed])):
            if metric not in allowed:
                continue
            item = QListWidgetItem(metric.value)
            item.setData(Qt.ItemDataRole.UserRole, metric.value)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(
                Qt.CheckState.Checked if metric in selected else Qt.CheckState.Unchecked
            )
            widget.addItem(item)

    def save_metrics(self, recording):
        if self.syncing:
            return
        widget = self.record if recording else self.metrics
        metrics = [
            Metric(widget.item(i).data(Qt.ItemDataRole.UserRole))
            for i in range(widget.count())
            if widget.item(i).checkState() == Qt.CheckState.Checked
        ]
        if recording:
            self.config.value.recording_metrics = metrics
        else:
            self.config.value.overlay.metrics = metrics
        self.config.save()

    def sync(self):
        from PySide6.QtWidgets import QApplication

        self.syncing = True
        try:
            c = self.config.value
            o = c.overlay
            self.login.setChecked(c.launch_at_login)
            self.theme.setCurrentText(c.theme)
            self.ram_display.setCurrentIndex(
                max(0, self.ram_display.findData(c.ram_display))
            )
            self.interval.setValue(c.interval)
            self.enabled.setChecked(o.enabled)
            self.glass.setChecked(o.glass)
            self.direction.setCurrentText(o.layout)
            self.position.setCurrentText(o.position)
            self.scale.setValue(o.scale)
            self.screen_combo.clear()
            self.screen_combo.addItem("Primary display", "")
            for s in QApplication.screens():
                self.screen_combo.addItem(s.name(), s.name())
            self.screen_combo.setCurrentIndex(
                max(0, self.screen_combo.findData(o.screen))
            )
            self.populate(
                self.metrics,
                o.metrics,
                [m for m in Metric if m not in {Metric.PROCESSES, Metric.PROCESS_GPU}],
            )
            self.populate(self.record, c.recording_metrics, list(Metric))
            self.storage.setText(str(self.controller.directory))
        finally:
            self.syncing = False


class SettingsWindow(GlassWindow):
    def __init__(self, controller):
        super().__init__(controller.config.value.overlay.glass, Qt.WindowType.Tool)
        self.setWindowTitle("syscat Settings")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(610, 430)
        layout = QVBoxLayout(self)
        layout.addWidget(SettingsPanel(controller))
