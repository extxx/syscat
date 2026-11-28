from string import Template


def dashboard_stylesheet(dark: bool) -> str:
    colors = (
        {
            "bg": "#111317",
            "sidebar": "#191c21",
            "surface": "#1b1f25",
            "input": "#22262d",
            "hover": "#292f38",
            "border": "#30343d",
            "text": "#edf1f6",
            "muted": "#9ba4b0",
            "selected": "#303b4c",
            "accent": "#83a8e8",
        }
        if dark
        else {
            "bg": "#f4f5f7",
            "sidebar": "#e9ecf0",
            "surface": "#ffffff",
            "input": "#f7f8fa",
            "hover": "#e8ecf2",
            "border": "#dce1e8",
            "text": "#222831",
            "muted": "#697381",
            "selected": "#dce6f7",
            "accent": "#356ebd",
        }
    )

    return Template("""
        QMainWindow, QWidget#dashboard {
            background: $bg;
            color: $text;
        }

        QWidget#pageContent {
            background: $bg;
        }

        QLabel {
            color: $text;
            background: transparent;
            font-size: 13px;
        }

        QWidget#sidebarPanel {
            background: $sidebar;
            border-right: 1px solid $border;
        }

        QLabel#brand {
            font-size: 26px;
            font-weight: 700;
        }

        QLabel#muted {
            color: $muted;
            font-size: 11px;
        }

        QLabel#pageTitle {
            font-size: 28px;
            font-weight: 650;
        }

        QLabel#pageSubtitle {
            color: $muted;
            font-size: 12px;
        }

        QLabel#statusLabel {
            color: $accent;
            background: $surface;
            border: 1px solid $border;
            border-radius: 6px;
            padding: 6px 10px;
            font-size: 10px;
            font-weight: 600;
        }

        QListWidget#sidebarNav {
            background: transparent;
            border: none;
            outline: none;
            color: $muted;
        }

        QListWidget#sidebarNav::item {
            padding: 9px 12px;
            border-radius: 6px;
        }

        QListWidget#sidebarNav::item:hover {
            background: $hover;
            color: $text;
        }

        QListWidget#sidebarNav::item:selected {
            background: $selected;
            color: $text;
        }

        QWidget#metricCard {
            background: $surface;
            border: 1px solid $border;
            border-radius: 10px;
        }

        QLabel#metricTitle {
            color: $muted;
            font-size: 12px;
            font-weight: 500;
        }

        QLabel#metricValue {
            font-size: 27px;
            font-weight: 650;
            color: $text;
        }

        QScrollArea {
            border: none;
            background: transparent;
        }

        QListWidget, QTableWidget, QLineEdit,
        QComboBox, QDoubleSpinBox {
            background: $input;
            color: $text;
            border: 1px solid $border;
            border-radius: 7px;
            selection-background-color: $selected;
            selection-color: $text;
        }

        QLineEdit, QComboBox, QDoubleSpinBox {
            padding: 7px;
        }

        QTableWidget {
            alternate-background-color: $surface;
            gridline-color: $border;
        }

        QTableWidget::item {
            padding: 6px;
        }

        QHeaderView::section {
            background: $surface;
            color: $muted;
            border: none;
            border-bottom: 1px solid $border;
            padding: 10px;
            font-weight: 600;
        }

        QPushButton {
            background: $input;
            color: $text;
            border: 1px solid $border;
            border-radius: 7px;
            padding: 9px 14px;
        }

        QPushButton:hover {
            background: $hover;
            border-color: $accent;
        }

        QPushButton:pressed {
            background: $selected;
        }

        QPushButton:disabled {
            color: $muted;
        }

        QTabWidget::pane {
            border: 1px solid $border;
            background: $surface;
            border-radius: 8px;
        }

        QTabBar::tab {
            background: $input;
            color: $muted;
            padding: 10px 14px;
        }

        QTabBar::tab:selected {
            background: $surface;
            color: $text;
            border-bottom: 2px solid $accent;
        }

        QCheckBox {
            color: $text;
            spacing: 8px;
        }

        QScrollBar:vertical {
            width: 9px;
            background: transparent;
            margin: 0;
        }

        QScrollBar::handle:vertical {
            background: $border;
            border-radius: 4px;
            min-height: 30px;
        }

        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {
            height: 0;
        }

        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {
            background: transparent;
        }
    """).substitute(colors)
