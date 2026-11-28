from datetime import datetime
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..models.metrics import PAGES, PERCENT, UNITS, Metric, display
from .settings import SettingsPanel

DARK = """QMainWindow, QWidget#dashboard {background:#151b23;color:#e5eaf2;} QLabel {color:#e5eaf2;} QListWidget, QTableWidget, QLineEdit, QComboBox, QDoubleSpinBox {background:#202934;color:#e5eaf2;border:1px solid #394657;} QListWidget::item {padding:9px;} QListWidget::item:selected {background:#354b65;} QPushButton {background:#2b3a4d;color:#e5eaf2;border:1px solid #43546a;border-radius:5px;padding:7px;} QHeaderView::section {background:#263343;color:#e5eaf2;padding:5px;} QCheckBox {color:#e5eaf2;}"""
LIGHT = """QMainWindow, QWidget#dashboard {background:#f0f3f7;color:#253044;} QLabel {color:#253044;} QListWidget, QTableWidget, QLineEdit, QComboBox, QDoubleSpinBox {background:#fff;color:#253044;border:1px solid #d4dbe5;} QListWidget::item {padding:9px;} QListWidget::item:selected {background:#d3e3f6;color:#182c44;} QPushButton {background:#e2e9f2;color:#253044;border:1px solid #c5d0de;border-radius:5px;padding:7px;}"""


class MetricCard(QWidget):
    def __init__(self, metric: Metric) -> None:
        super().__init__()

        self.metric_id = metric
        self.setObjectName("metricCard")

        v = QVBoxLayout(self)

        self.label = QLabel(metric.value)
        self.value = QLabel("Waiting for sample")
        self.value.setStyleSheet("font-size:22px;font-weight:600")

        v.addWidget(self.label)
        v.addWidget(self.value)

        self.graph: pg.PlotWidget | None = None
        self.curves: list[pg.PlotDataItem] = []

        if metric not in {
            Metric.PRESSURE,
            Metric.UPTIME,
            Metric.FPS,
        }:
            self.graph = pg.PlotWidget()
            self.graph.setMinimumHeight(125)
            self.graph.setMaximumHeight(170)
            self.graph.setBackground("#202934")

            self.graph.showGrid(x=False, y=True, alpha=0.18)
            self.graph.setLabel("bottom", "Minutes ago")
            self.graph.setLabel("left", UNITS.get(metric, ""))

            plot_item = self.graph.getPlotItem()

            if plot_item is None:
                raise RuntimeError("Failed to initialize plot item")

            view_box = plot_item.getViewBox()

            # Fixed one-hour history window
            view_box.setLimits(xMin=-60, xMax=0)
            view_box.setXRange(-60, 0, padding=0)
            view_box.enableAutoRange(x=False)

            # Percentage metrics have a fixed 0-100% range
            if metric in PERCENT:
                view_box.setLimits(yMin=0, yMax=100)
                view_box.setYRange(0, 100, padding=0)
                view_box.enableAutoRange(y=False)
            else:
                view_box.enableAutoRange(y=True)

            # Prevent accidental zooming and panning
            view_box.setMouseEnabled(x=False, y=False)
            self.graph.hideButtons()

            v.addWidget(self.graph)

    def refresh(self, latest, history):
        if self.metric_id == Metric.FPS:
            self.value.setText("Unavailable — no universal frame capture backend")
        else:
            self.value.setText(display(latest))
        if latest:
            self.value.setToolTip(latest.provider or "Unavailable or warming up")
        if not self.graph:
            return
        import time

        now = time.time()
        numeric = [
            r
            for r in history
            if isinstance(r.value, (int, float))
            or (
                isinstance(r.value, tuple)
                and r.value
                and isinstance(r.value[0], (int, float))
            )
        ]
        n = max(
            (len(r.value) if isinstance(r.value, tuple) else 1 for r in numeric),
            default=1,
        )
        while len(self.curves) < n:
            self.curves.append(
                self.graph.plot(
                    pen=pg.mkPen(
                        pg.intColor(len(self.curves), hues=max(8, n)), width=1.5
                    )
                )
            )
        # Explicit breaks prevent drawing a continuous line across idle periods.
        from ..services.monitoring import SLOW

        threshold = max(10, SLOW.get(self.metric_id, 0) * 2.5)
        expanded = []
        previous = None
        for reading in history:
            if previous and reading.timestamp - previous.timestamp > threshold:
                from ..models.metrics import Reading

                expanded.append(
                    Reading(
                        metric=self.metric_id,
                        timestamp=(previous.timestamp + reading.timestamp) / 2,
                    )
                )
            expanded.append(reading)
            previous = reading
        history = expanded
        x = np.array([(r.timestamp - now) / 60 for r in history], dtype=float)
        for i, curve in enumerate(self.curves):
            y = []
            for r in history:
                val = r.value
                if isinstance(val, (int, float)) and i == 0:
                    y.append(val)
                elif (
                    isinstance(val, tuple)
                    and len(val) > i
                    and isinstance(val[i], (int, float))
                ):
                    y.append(val[i])
                else:
                    y.append(float("nan"))
            curve.setData(x, np.array(y), connect="finite")


class DashboardWindow(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.monitor = controller.monitor
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("syscat — System monitor")
        self.resize(1050, 730)
        root = QWidget()
        root.setObjectName("dashboard")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(12, 12, 12, 12)
        self.sidebar = QListWidget()
        self.sidebar.setFixedWidth(165)
        self.sidebar.addItems([*PAGES, "Sessions", "Settings"])
        h.addWidget(self.sidebar)
        self.stack = QStackedWidget()
        h.addWidget(self.stack, 1)
        self.pages = {}
        self.cards = {}
        self.process_table = None
        self.session_table = None
        self.sidebar.currentTextChanged.connect(self.open_page)
        self.monitor.sampled.connect(self.on_samples)
        self.controller.config.changed.connect(self.apply_theme)
        self.controller.recording.changed.connect(self.refresh_sessions)
        self.controller.recording.committed.connect(self.refresh_sessions)
        self.apply_theme()
        self.sidebar.setCurrentRow(0)

    def apply_theme(self):
        from PySide6.QtGui import QGuiApplication

        theme = self.controller.config.value.theme
        dark = theme == "dark" or (
            theme == "system"
            and QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        )
        self.setStyleSheet(DARK if dark else LIGHT)
        for cards in self.cards.values():
            for card in cards:
                if card.graph:
                    card.graph.setBackground("#202934" if dark else "#ffffff")

    def open_page(self, name):
        if not name:
            return
        if name not in self.pages:
            if name == "Settings":
                page = SettingsPanel(self.controller)
            elif name == "Sessions":
                page = self.make_sessions()
            elif name == "Processes":
                page = self.make_processes()
            else:
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                body = QWidget()
                v = QVBoxLayout(body)
                heading = QLabel(name)
                heading.setStyleSheet("font-size:26px;font-weight:600")
                v.addWidget(heading)
                self.cards[name] = [MetricCard(m) for m in PAGES[name]]
                for card in self.cards[name]:
                    v.addWidget(card)
                v.addStretch()
                scroll.setWidget(body)
                page = scroll
            self.pages[name] = page
            self.stack.addWidget(page)
        self.stack.setCurrentWidget(self.pages[name])
        self.apply_theme()
        self.monitor.subscribe(
            "dashboard",
            PAGES.get(name, []) if self.isVisible() and not self.isMinimized() else [],
        )
        self.refresh_current()
        if name == "Sessions":
            self.refresh_sessions()

    def showEvent(self, event):
        super().showEvent(event)
        self.open_page(
            self.sidebar.currentItem().text()
            if self.sidebar.currentItem()
            else "Overview"
        )

    def hideEvent(self, event):
        self.monitor.unsubscribe("dashboard")
        super().hideEvent(event)

    def changeEvent(self, event):
        super().changeEvent(event)
        from PySide6.QtCore import QEvent

        if event.type() == QEvent.Type.WindowStateChange:
            if self.isMinimized():
                self.monitor.unsubscribe("dashboard")
            elif self.isVisible() and self.sidebar.currentItem():
                self.open_page(self.sidebar.currentItem().text())

    def closeEvent(self, event):
        self.monitor.unsubscribe("dashboard")
        self.controller.dashboard_closed(self)
        super().closeEvent(event)

    def on_samples(self, readings):
        if self.isVisible() and not self.isMinimized():
            self.refresh_current()

    def refresh_current(self):
        item = self.sidebar.currentItem()
        if not item:
            return
        name = item.text()
        for card in self.cards.get(name, []):
            card.refresh(
                self.monitor.latest.get(card.metric_id),
                self.monitor.history.get(card.metric_id),
            )
        if name == "Processes":
            self.refresh_processes()

    def make_processes(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.addWidget(QLabel("Running processes — read-only"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter name or PID")
        self.search.textChanged.connect(self.refresh_processes)
        v.addWidget(self.search)
        self.process_table = QTableWidget(0, 5)
        self.process_table.setHorizontalHeaderLabels(
            ["PID", "Process", "CPU %", "RAM MB", "GPU %"]
        )
        self.process_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.process_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        v.addWidget(self.process_table)
        return page

    def refresh_processes(self):
        if self.process_table is None:
            return
        cpu = self.monitor.latest.get(Metric.PROCESSES)
        gpu = self.monitor.latest.get(Metric.PROCESS_GPU)
        rows = (
            {p.pid: p for p in cpu.value}
            if cpu and isinstance(cpu.value, tuple)
            else {}
        )
        gpu_rows = (
            {p.pid: p for p in gpu.value}
            if gpu and isinstance(gpu.value, tuple)
            else {}
        )
        merged = []
        for pid in rows.keys() | gpu_rows.keys():
            p = rows.get(pid) or gpu_rows[pid]
            g = gpu_rows.get(pid)
            if self.search.text().lower() not in f"{p.pid} {p.name}".lower():
                continue
            merged.append((p, g))
        merged.sort(key=lambda pair: pair[0].cpu or 0, reverse=True)
        self.process_table.setRowCount(len(merged))
        for i, (p, g) in enumerate(merged):
            vals = [
                str(p.pid),
                p.name,
                *[
                    f"{x:.1f}" if x is not None else "—"
                    for x in (p.cpu, p.memory_mb, g.gpu if g else None)
                ],
            ]
            for j, value in enumerate(vals):
                self.process_table.setItem(i, j, QTableWidgetItem(value))

    def make_sessions(self):
        page = QWidget()
        v = QVBoxLayout(page)
        h = QHBoxLayout()
        self.record_button = QPushButton("Start recording")
        self.record_button.clicked.connect(self.controller.toggle_recording)
        h.addWidget(self.record_button)
        for label, suffix in [("Export CSV", ".csv"), ("Export JSON", ".json")]:
            b = QPushButton(label)
            b.clicked.connect(lambda _, s=suffix: self.export(s))
            h.addWidget(b)
        v.addLayout(h)
        self.session_table = QTableWidget(0, 3)
        self.session_table.setHorizontalHeaderLabels(["Name", "Started", "Ended"])
        self.session_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.session_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.session_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        v.addWidget(self.session_table)
        return page

    def refresh_sessions(self):
        if self.session_table is None:
            return
        active = self.controller.recording.session_id
        self.record_button.setText("Stop recording" if active else "Start recording")
        try:
            sessions = self.controller.repository.list()
        except Exception as exc:
            self.statusBar().showMessage(str(exc))
            return
        self.session_table.setRowCount(len(sessions))
        for i, s in enumerate(sessions):
            for j, value in enumerate(
                [
                    s.name,
                    datetime.fromtimestamp(s.started_at).isoformat(
                        sep=" ", timespec="seconds"
                    ),
                    datetime.fromtimestamp(s.ended_at).isoformat(
                        sep=" ", timespec="seconds"
                    )
                    if s.ended_at
                    else "Recording",
                ]
            ):
                item = QTableWidgetItem(value)
                item.setData(Qt.ItemDataRole.UserRole, s.id)
                self.session_table.setItem(i, j, item)

    def export(self, suffix):
        if self.session_table is None:
            return

        row = self.session_table.currentRow()

        if row < 0:
            return

        item = self.session_table.item(row, 0)

        if item is None:
            return

        sid = item.data(Qt.ItemDataRole.UserRole)

        if self.controller.recording.session_id == sid:
            QMessageBox.information(
                self,
                "Recording",
                "Stop this session before exporting.",
            )
            return

        dest, _ = QFileDialog.getSaveFileName(
            self,
            "Export recording",
            f"syscat-session{suffix}",
            f"{suffix[1:].upper()} (*{suffix})",
        )

        if dest:
            self.controller.export_recording(sid, Path(dest).with_suffix(suffix))
