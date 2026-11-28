import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QGridLayout,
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

from ..models.metrics import (
    NETWORK_METRICS,
    PAGES,
    PERCENT,
    UNITS,
    Metric,
    display,
)
from .dashboard_theme import dashboard_stylesheet
from .settings import SettingsPanel

PAGE_DESCRIPTIONS = {
    "Overview": "Real-time system performance",
    "CPU": "Processor utilization, frequency and thermals",
    "GPU": "Graphics performance and power consumption",
    "Memory": "Physical memory, swap and memory pressure",
    "Neural Engine": "Neural processing activity",
    "Network": "Live upload and download throughput",
    "Storage": "Disk capacity and transfer rates",
    "Battery": "Battery condition, power and temperature",
    "Processes": "Resource usage by running applications",
    "System": "System information and uptime",
    "Sessions": "Record and export performance statistics",
    "Settings": "Manage syscat preferences",
}


class PassivePlotWidget(pg.PlotWidget):
    def wheelEvent(self, ev):
        ev.ignore()


class MetricCard(QWidget):
    def __init__(self, metric: Metric) -> None:
        super().__init__()

        self.metric_id = metric
        self.setObjectName("metricCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.axis_unit = UNITS.get(metric, "")
        self.chart_color = "#83a8e8"

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 12)
        v.setSpacing(8)

        self.label = QLabel(metric.value)
        self.label.setObjectName("metricTitle")

        self.value = QLabel("Waiting for sample")
        self.value.setObjectName("metricValue")
        self.value.setWordWrap(True)

        v.addWidget(self.label)
        v.addWidget(self.value)

        self.graph: pg.PlotWidget | None = None
        self.curves: list[pg.PlotDataItem] = []

        if metric not in {
            Metric.PRESSURE,
            Metric.UPTIME,
            Metric.FPS,
        }:
            self.graph = PassivePlotWidget()
            self.graph.setMinimumHeight(125)
            self.graph.setMaximumHeight(170)
            self.graph.setBackground("#1b1f25")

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

    def set_theme(self, dark: bool) -> None:
        self.chart_color = "#83a8e8" if dark else "#356ebd"

        if self.metric_id in {Metric.GPU, Metric.GPU_FREQ, Metric.GPU_POWER}:
            self.chart_color = "#b0a0e8" if dark else "#7959ba"
        elif self.metric_id in {
            Metric.RAM,
            Metric.SWAP,
            Metric.DOWNLOAD,
            Metric.UPLOAD,
        }:
            self.chart_color = "#70b6ac" if dark else "#248579"
        elif self.metric_id in {Metric.CPU_TEMP, Metric.GPU_TEMP, Metric.BATTERY_TEMP}:
            self.chart_color = "#d4a36f" if dark else "#b16f31"

        if self.graph is None:
            return

        self.graph.setBackground("#1b1f25" if dark else "#ffffff")

        plot = self.graph.getPlotItem()

        if plot is not None:
            for name in ("left", "bottom"):
                axis = plot.getAxis(name)
                if axis is not None:
                    axis.setPen("#404650" if dark else "#dce1e8")
                    axis.setTextPen("#9ba4b0" if dark else "#697381")

        for i, curve in enumerate(self.curves):
            color = self.chart_color if i == 0 else pg.intColor(i)
            curve.setPen(pg.mkPen(color, width=1.7))

    def refresh(
        self,
        latest,
        history,
        unit: str | None = None,
        formatted_value: str | None = None,
    ):
        if unit is None:
            unit = UNITS.get(self.metric_id, "")

        multiplier = 1000 if self.metric_id in NETWORK_METRICS and unit == "KB/s" else 1

        if self.graph is not None and self.axis_unit != unit:
            self.graph.setLabel("left", unit)
            self.axis_unit = unit

        if self.metric_id == Metric.FPS:
            self.value.setText("Unavailable - no universal frame capture backend")
        else:
            self.value.setText(
                formatted_value
                if formatted_value is not None
                else display(latest, unit=unit)
            )

        self.value.setToolTip(
            latest.provider
            if latest and latest.provider
            else "Unavailable or warming up"
        )

        if self.graph is None:
            return

        from ..models.metrics import Reading
        from ..services.monitoring import SLOW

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
                        self.chart_color
                        if not self.curves
                        else pg.intColor(len(self.curves)),
                        width=1.7,
                    )
                )
            )

        while len(self.curves) > n:
            curve = self.curves.pop()
            self.graph.removeItem(curve)

        threshold = max(10, SLOW.get(self.metric_id, 0) * 2.5)

        expanded = []
        previous = None

        # Preserve graph gaps between inactive sampling periods.
        for reading in history:
            if previous and reading.timestamp - previous.timestamp > threshold:
                expanded.append(
                    Reading(
                        metric=self.metric_id,
                        timestamp=(previous.timestamp + reading.timestamp) / 2,
                    )
                )

            expanded.append(reading)
            previous = reading

        x = np.array(
            [(r.timestamp - now) / 60 for r in expanded],
            dtype=float,
        )

        for i, curve in enumerate(self.curves):
            y = []

            for reading in expanded:
                value = reading.value

                if isinstance(value, (int, float)) and i == 0:
                    y.append(value)

                elif (
                    isinstance(value, tuple)
                    and len(value) > i
                    and isinstance(value[i], (int, float))
                ):
                    y.append(value[i])

                else:
                    y.append(float("nan"))

            curve.setData(
                x,
                np.array(y, dtype=float) * multiplier,
                connect="finite",
            )


class DashboardWindow(QMainWindow):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.monitor = controller.monitor
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("SysCat System Monitor")
        self.card_grids: dict[str, QGridLayout] = {}
        self.card_columns: dict[str, int] = {}

        self.resize(1100, 760)
        self.setMinimumSize(740, 520)
        root = QWidget()
        root.setObjectName("dashboard")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        sidebar_panel = QWidget()
        sidebar_panel.setObjectName("sidebarPanel")
        sidebar_panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        sidebar_panel.setFixedWidth(190)

        nav = QVBoxLayout(sidebar_panel)
        nav.setContentsMargins(12, 20, 12, 16)
        nav.setSpacing(8)

        brand = QLabel("SysCat")
        brand.setObjectName("brand")
        nav.addWidget(brand)

        subtitle = QLabel("SYSTEM MONITOR")
        subtitle.setObjectName("muted")
        nav.addWidget(subtitle)
        nav.addSpacing(12)

        self.sidebar = QListWidget()
        self.sidebar.setObjectName("sidebarNav")
        self.sidebar.setSpacing(2)
        self.sidebar.addItems([*PAGES, "Sessions", "Settings"])
        nav.addWidget(self.sidebar, 1)

        version = QLabel("SysCat / v1.0.0")
        version.setObjectName("muted")
        nav.addWidget(version)

        h.addWidget(sidebar_panel)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 22, 24, 18)
        content_layout.setSpacing(20)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)

        self.page_title = QLabel("Overview")
        self.page_title.setObjectName("pageTitle")
        titles.addWidget(self.page_title)

        self.page_subtitle = QLabel(PAGE_DESCRIPTIONS["Overview"])
        self.page_subtitle.setObjectName("pageSubtitle")
        titles.addWidget(self.page_subtitle)

        header.addLayout(titles, 1)

        self.live_status = QLabel("Updated in Real Time")
        self.live_status.setObjectName("statusLabel")
        header.addWidget(
            self.live_status,
            0,
            Qt.AlignmentFlag.AlignTop,
        )

        content_layout.addLayout(header)

        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack, 1)
        h.addWidget(content, 1)
        self.pages = {}
        self.cards = {}
        self.process_table = None
        self.session_table = None
        self.sidebar.currentTextChanged.connect(self.open_page)
        self.monitor.sampled.connect(self.on_samples)
        self.controller.config.changed.connect(self.apply_theme)
        self.controller.config.changed.connect(self.refresh_current)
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
        self.setStyleSheet(dashboard_stylesheet(dark))

        for cards in self.cards.values():
            for card in cards:
                card.set_theme(dark)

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
                body.setObjectName("pageContent")
                body.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
                v = QVBoxLayout(body)
                v.setContentsMargins(0, 0, 6, 6)

                grid = QGridLayout()
                grid.setContentsMargins(0, 0, 0, 0)
                grid.setHorizontalSpacing(12)
                grid.setVerticalSpacing(12)

                self.card_grids[name] = grid
                self.cards[name] = [MetricCard(m) for m in PAGES[name]]

                v.addLayout(grid)
                v.addStretch()
                scroll.setWidget(body)
                page = scroll
            self.pages[name] = page
            self.stack.addWidget(page)
        self.page_title.setText(name)
        self.page_subtitle.setText(PAGE_DESCRIPTIONS.get(name, ""))
        self.live_status.setVisible(name in PAGES)

        self.stack.setCurrentWidget(self.pages[name])
        self.reflow_cards()
        self.apply_theme()
        self.monitor.subscribe(
            "dashboard",
            PAGES.get(name, []) if self.isVisible() and not self.isMinimized() else [],
        )
        self.refresh_current()
        if name == "Sessions":
            self.refresh_sessions()

    def reflow_cards(self) -> None:
        width = self.width()

        columns = 3 if width >= 1390 else 2 if width >= 940 else 1

        for name, grid in self.card_grids.items():
            if self.card_columns.get(name) == columns:
                continue

            cards = self.cards[name]

            for card in cards:
                grid.removeWidget(card)

            for column in range(3):
                grid.setColumnStretch(
                    column,
                    1 if column < columns else 0,
                )

            for i, card in enumerate(cards):
                grid.addWidget(
                    card,
                    i // columns,
                    i % columns,
                )

            self.card_columns[name] = columns

    def resizeEvent(self, event):
        super().resizeEvent(event)

        if hasattr(self, "card_grids"):
            self.reflow_cards()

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
            metric = card.metric_id

            card.refresh(
                self.monitor.latest.get(metric),
                self.monitor.history.get(metric),
                self.monitor.network_units.unit(metric),
                self.monitor.format_metric(metric),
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
        self.process_table.setAlternatingRowColors(True)
        self.process_table.setShowGrid(False)
        self.process_table.verticalHeader().hide()
        self.process_table.verticalHeader().setDefaultSectionSize(36)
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
        self.session_table.setAlternatingRowColors(True)
        self.session_table.setShowGrid(False)
        self.session_table.verticalHeader().hide()
        self.session_table.verticalHeader().setDefaultSectionSize(36)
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
